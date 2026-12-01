"""End-to-end test against the DEPLOYED API with the real AI. Skipped unless you set the URL:
    set VIVA_API_URL=https://viva-ai-interviewer-api.onrender.com      (Windows)
    py -m pytest tests/test_e2e_live.py -v
Uses about 8 Groq requests."""
import os
import time

import pytest

requests = pytest.importorskip("requests")
BASE = os.environ.get("VIVA_API_URL", "").rstrip("/")
pytestmark = pytest.mark.skipif(not BASE, reason="set VIVA_API_URL to run the live test")
VAGUE = "I know SQL well and I have used joins in my projects."
GOOD = ("An inner join returns only the rows that match in both tables. A left join returns every row from the left table, "
        "and where there's no match the right table's columns are NULL. For example, customers left joined to orders "
        "keeps customers who never ordered, which is how I'd find inactive customers.")


def post(path, body):
    r = requests.post(f"{BASE}{path}", json=body, timeout=120)
    assert r.status_code == 200, r.text
    time.sleep(3)                                     # stay inside the free plan's per-minute limit
    return r.json()


def test_server_is_up():
    h = requests.get(f"{BASE}/api/health", timeout=90).json()
    assert h["ok"] and h["ai"] and "data_analyst" in h["roles"]


def test_a_vague_answer_gets_a_follow_up_and_a_good_one_scores_well():
    s = post("/api/start", {"role": "data_analyst", "level": "fresher", "lang": "en", "length": "full"})
    state = {"role": "data_analyst", "level": "fresher", "lang": "en", "plan": s["plan"],
             "turns": [{"qid": s["qid"], "question": s["say"], "answer": VAGUE, "followup": False}]}
    t = post("/api/turn", state)
    assert t["kind"] == "followup" and len(t["say"]) > 10
    good = post("/api/score", {"role": "data_analyst", "level": "fresher", "lang": "en", "qid": "da_joins", "answer": GOOD})
    weak = post("/api/score", {"role": "data_analyst", "level": "fresher", "lang": "en", "qid": "da_joins", "answer": VAGUE})
    assert good["overall"] >= 70 and weak["overall"] < good["overall"] and good["feedback"]
    rep = post("/api/report", {"role": "data_analyst", "level": "fresher", "lang": "en",
                               "items": [{"qid": "da_joins", "result": good, "metrics": {"wpm": 140, "seconds": 40, "filler_count": 2}}]})
    assert rep["overall"] == good["overall"] and rep["summary"] and rep["improve"]


def test_hindi_interview_starts_in_hindi():
    s = post("/api/start", {"role": "ai_engineer", "level": "fresher", "lang": "hi", "length": "quick"})
    assert any("ऀ" <= ch <= "ॿ" for ch in s["say"])
