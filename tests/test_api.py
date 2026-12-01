"""Integration tests: the HTTP API with the interviewer, scorer, speech analytics and question bank wired together.
Only the AI calls are scripted. Needs:  pip install -r backend/requirements.txt pytest httpx"""
import importlib

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
pytest.importorskip("multipart")
from fastapi.testclient import TestClient  # noqa: E402

import llm  # noqa: E402
import questions  # noqa: E402
from conftest import ScriptedLLM  # noqa: E402

LONG = ("I built a sales dashboard in Power BI for four regional managers, cleaned two years of data in SQL, "
        "and found that late deliveries drove most returns, which cut returns by twelve percent in a quarter.")
SCORE = {"scores": {"relevance": 4, "depth": 4, "structure": 3, "clarity": 4}, "covered": [], "missed": [],
         "feedback": "Good example.", "better": "Add the size of the impact."}


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    import main
    main = importlib.reload(main)
    script = ScriptedLLM()
    heard = {}

    def hear(audio, name, mime, lang):
        heard.update(bytes=len(audio), name=name, lang=lang)
        return {"text": "Um, I used SQL and, uh, Power BI to build it for the managers.", "duration": 6.0,
                "segments": [{"start": 0.8, "end": 3.0}, {"start": 5.5, "end": 6.0}]}

    monkeypatch.setattr(main, "model", script)
    monkeypatch.setattr(main, "hear", hear)
    with TestClient(main.app) as client:
        yield client, script, heard


def test_health_and_roles(api):
    client, _, _ = api
    h = client.get("/api/health").json()
    assert h["ok"] and h["ai"] and "data_analyst" in h["roles"]
    roles = client.get("/api/roles").json()
    assert {r["id"] for r in roles} == {"data_analyst", "data_scientist", "ai_engineer", "business_analyst"}
    assert all(r["questions"] >= 10 and r["hi"] for r in roles)


def test_a_whole_short_interview(api):
    client, script, _ = api
    s = client.post("/api/start", json={"role": "data_analyst", "level": "fresher", "lang": "en", "length": "quick"}).json()
    assert s["kind"] == "question" and len(s["plan"]) == 3 and "Viva" in s["say"]
    assert s["text"] == questions.get(s["qid"])["en"]               # the plain question, for the report
    state = {"role": "data_analyst", "level": "fresher", "lang": "en", "plan": s["plan"],
             "turns": [{"qid": s["qid"], "question": "q", "answer": LONG, "followup": False}]}
    script.replies = [{"followup": True, "say": "How did you prove late deliveries caused the returns?"}]
    t = client.post("/api/turn", json=state).json()
    assert t == {"kind": "followup", "qid": s["qid"], "say": "How did you prove late deliveries caused the returns?"}
    state["turns"].append({"qid": s["qid"], "question": t["say"], "answer": "I compared stores.", "followup": True})
    nxt = client.post("/api/turn", json=state).json()
    assert nxt["kind"] == "question" and nxt["text"] == questions.get(s["plan"][1])["en"]

    script.replies = [SCORE]
    r = client.post("/api/score", json={"role": "data_analyst", "level": "fresher", "lang": "en", "qid": s["qid"],
                                        "answer": LONG}).json()
    assert r["overall"] == 75 and r["feedback"] == "Good example."

    script.replies = [{"summary": "Good start.", "strengths": ["Examples"], "improve": ["Quantify more"]}]
    rep = client.post("/api/report", json={"role": "data_analyst", "level": "fresher", "lang": "en",
                                           "items": [{"qid": s["qid"], "result": r, "metrics": {"wpm": 140, "seconds": 50}}]}).json()
    assert rep["overall"] == 75 and rep["summary"] == "Good start." and rep["delivery"]["wpm"] == 140


def test_transcribe_returns_text_and_delivery_metrics(api):
    client, _, heard = api
    r = client.post("/api/transcribe", data={"lang": "hi"},
                    files={"file": ("answer.webm", b"x" * 2000, "audio/webm")}).json()
    assert r["text"].startswith("Um, I used SQL") and heard == {"bytes": 2000, "name": "answer.webm", "lang": "hi"}
    m = r["metrics"]
    assert m["filler_count"] == 2 and m["wpm"] == 140 and m["pauses"] == 1 and m["think_time"] == 0.8


def test_bad_requests_are_refused_clearly(api):
    client, _, _ = api
    assert client.post("/api/start", json={"role": "astronaut", "level": "fresher", "lang": "en"}).status_code == 400
    bad_plan = {"role": "data_analyst", "level": "fresher", "lang": "en", "plan": ["nope"],
                "turns": [{"qid": "nope", "question": "q", "answer": "a", "followup": False}]}
    assert client.post("/api/turn", json=bad_plan).status_code == 400
    big = client.post("/api/transcribe", data={"lang": "en"}, files={"file": ("a.webm", b"x" * (9 * 1024 * 1024), "audio/webm")})
    assert big.status_code == 413
    empty = client.post("/api/transcribe", data={"lang": "en"}, files={"file": ("a.webm", b"", "audio/webm")})
    assert empty.status_code == 400
    assert client.post("/api/score", json={"role": "data_analyst", "level": "fresher", "lang": "en", "qid": "da_joins",
                                           "answer": "x" * 5000}).status_code == 422


def test_busy_and_failures_give_short_safe_messages(api):
    client, script, _ = api
    body = {"role": "data_analyst", "level": "fresher", "lang": "en", "qid": "da_joins", "answer": LONG}
    script.replies = [llm.Busy(30), llm.Busy(30)]
    r = client.post("/api/score", json=body)
    assert r.status_code == 503 and "30 seconds" in r.json()["detail"]
    script.replies = [llm.Unavailable("500 org_123"), llm.Unavailable("500 org_123")]
    r = client.post("/api/score", json=body)
    assert r.status_code == 502 and "org_" not in r.text


def test_too_many_requests_are_slowed_down(api, monkeypatch):
    client, _, _ = api
    import main
    monkeypatch.setattr(main, "PER_MINUTE", 3)
    codes = [client.post("/api/score", json={"role": "data_analyst", "level": "fresher", "lang": "en",
                                             "qid": "da_joins", "answer": ""}).status_code for _ in range(5)]
    assert codes[:3] == [200] * 3 and codes[-1] == 429


def test_the_site_on_github_pages_may_call_the_api(api):
    client, _, _ = api
    r = client.options("/api/start", headers={"Origin": "https://eshan-vijayvargiya.github.io",
                                              "Access-Control-Request-Method": "POST"})
    assert r.headers.get("access-control-allow-origin") in ("*", "https://eshan-vijayvargiya.github.io")
