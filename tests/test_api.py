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


# ---------- interviews from a job description ----------
JD_TEXT = ("Senior Data Analyst, Swiggy (Bengaluru). 2+ years of experience. You will own the delivery-time dashboards, "
           "write complex SQL on Snowflake, run A/B tests on checkout changes, and present insights to the city "
           "operations teams. Must have: SQL, Python, Tableau, statistics, stakeholder communication.")
JD_REPLY = {"is_jd": True, "title": "Senior Data Analyst", "company": "Swiggy", "level": "experienced", "role": "data_analyst",
            "skills": ["SQL", "A/B testing"], "summary": "Delivery analytics.",
            "questions": [{"type": "technical", "en": f"Technical question number {i} about SQL on Snowflake?",
                           "hi": f"स्नोफ्लेक पर SQL सवाल {i}?", "points": ["a", "b", "c"]} for i in (1, 2, 3)] +
                         [{"type": "case", "en": f"Scenario number {i}: delivery times rose in Pune. What now?",
                           "hi": f"स्थिति {i}: पुणे में डिलीवरी टाइम बढ़ा?", "points": ["a", "b", "c"]} for i in (1, 2)]}


def test_a_pasted_or_uploaded_jd_becomes_an_interview(api):
    client, script, _ = api
    script.replies = [JD_REPLY]
    a = client.post("/api/jd", data={"text": JD_TEXT}).json()
    assert a["title"] == "Senior Data Analyst" and a["role"] == "data_analyst" and len(a["questions"]) == 5
    script.replies = [JD_REPLY]
    up = client.post("/api/jd", files={"file": ("jd.txt", JD_TEXT.encode(), "text/plain")})
    assert up.status_code == 200 and up.json()["company"] == "Swiggy"

    s = client.post("/api/start", json={"role": a["role"], "level": a["level"], "lang": "en", "length": "full",
                                        "custom": a["questions"], "title": "Senior Data Analyst at Swiggy"}).json()
    assert "Senior Data Analyst at Swiggy" in s["say"] and any(q.startswith("jd_t") for q in s["plan"])
    jd_q = next(q for q in s["plan"] if q.startswith("jd_t"))
    long = "I would use a window function with percentile per city and check the nulls first. " * 3
    script.replies = [{"followup": False, "say": "Okay."}]
    state = {"role": "data_analyst", "level": "experienced", "lang": "en", "plan": s["plan"], "custom": a["questions"],
             "turns": [{"qid": jd_q, "question": "q", "answer": long, "followup": False}]}
    assert client.post("/api/turn", json=state).status_code == 200
    script.replies = [{"scores": {"relevance": 4, "depth": 4, "structure": 4, "clarity": 4}, "feedback": "ok"}]
    r = client.post("/api/score", json={"role": "data_analyst", "level": "experienced", "lang": "en", "qid": jd_q,
                                        "answer": long, "custom": a["questions"]}).json()
    assert r["overall"] == 80
    script.replies = [{"summary": "Good.", "strengths": ["x"], "improve": ["y"]}]
    rep = client.post("/api/report", json={"role": "data_analyst", "level": "experienced", "lang": "en", "custom": a["questions"],
                                           "items": [{"qid": jd_q, "result": r, "metrics": {}}]})
    assert rep.status_code == 200 and rep.json()["overall"] == 80


def test_bad_jds_are_refused_with_a_clear_reason(api):
    client, script, _ = api
    short = client.post("/api/jd", data={"text": "data analyst"})
    assert short.status_code == 400 and "too short" in short.json()["detail"]
    assert client.post("/api/jd", files={"file": ("cat.png", b"x" * 500, "image/png")}).status_code == 400
    assert client.post("/api/jd", files={"file": ("big.pdf", b"x" * (3 * 1024 * 1024), "application/pdf")}).status_code == 413
    assert client.post("/api/jd", data={}).status_code == 400
    script.replies = [{"is_jd": False}]
    r = client.post("/api/jd", data={"text": "A recipe for paneer butter masala. " * 10})
    assert r.status_code == 400 and "doesn't look like a job description" in r.json()["detail"]
    bad_custom = [{"id": "jd_t1", "type": "technical", "en": "x" * 900, "hi": "y", "points": ["a", "b"]}]
    assert client.post("/api/start", json={"role": "data_analyst", "custom": bad_custom}).status_code == 422
