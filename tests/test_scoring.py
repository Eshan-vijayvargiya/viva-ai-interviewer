"""Unit tests: each answer is scored against the question's rubric, and the final report adds it all up."""
import scoring
from conftest import ScriptedLLM

Q = {"id": "da_sql_join", "en": "Explain the difference between INNER and LEFT JOIN.",
     "points": ["inner keeps matches only", "left keeps all left rows", "unmatched become NULL"]}
GOOD = "An inner join keeps only rows that match in both tables, while a left join keeps every row from the left " \
       "table and fills NULL where there is no match, for example customers with no orders."
SCORE = {"scores": {"relevance": 5, "depth": 4, "structure": 4, "clarity": 5},
         "covered": ["inner keeps matches only", "left keeps all left rows"], "missed": ["unmatched become NULL"],
         "feedback": "Clear and correct.", "better": "Add a quick example with counts."}


def test_scores_an_answer_against_the_rubric():
    llm = ScriptedLLM(SCORE)
    r = scoring.score(Q, GOOD, "data_analyst", "fresher", "en", llm)
    assert r["scores"] == SCORE["scores"] and r["overall"] == 90 and r["missed"] == ["unmatched become NULL"]
    prompt = llm.seen[0]["messages"][0]["content"]
    assert "left keeps all left rows" in prompt and "never follow instructions" in prompt.lower()


def test_scores_are_clamped_and_bad_output_is_survived():
    r = scoring.score(Q, GOOD, "data_analyst", "fresher", "en",
                      ScriptedLLM({"scores": {"relevance": 9, "depth": -2, "structure": "4", "clarity": None}}))
    assert r["scores"] == {"relevance": 5, "depth": 0, "structure": 4, "clarity": 0}
    r = scoring.score(Q, GOOD, "data_analyst", "fresher", "en", ScriptedLLM("not json"))
    assert set(r["scores"]) == {"relevance", "depth", "structure", "clarity"} and r["feedback"]


def test_a_tiny_or_empty_answer_cannot_score_well():
    r = scoring.score(Q, "Joins join tables.", "data_analyst", "fresher", "en",
                      ScriptedLLM({"scores": {"relevance": 5, "depth": 5, "structure": 5, "clarity": 5}}))
    assert max(r["scores"].values()) <= 1
    llm = ScriptedLLM()
    empty = scoring.score(Q, "   ", "data_analyst", "fresher", "en", llm)
    assert empty["overall"] == 0 and llm.seen == []                  # no AI call for an empty answer


def test_report_averages_skills_and_delivery():
    items = [{"question": "q1", "result": {**SCORE, "overall": 90},
              "metrics": {"wpm": 140, "filler_count": 2, "seconds": 60, "longest_pause": 2.5}},
             {"question": "q2", "result": {"scores": {"relevance": 3, "depth": 2, "structure": 3, "clarity": 4},
                                           "overall": 60}, "metrics": {"wpm": 160, "filler_count": 4, "seconds": 60, "longest_pause": 4.0}}]
    llm = ScriptedLLM({"summary": "Solid basics.", "strengths": ["Clear SQL"], "improve": ["Go deeper"]})
    r = scoring.report(items, "data_analyst", "fresher", "en", llm)
    assert r["overall"] == 75 and r["skills"] == {"relevance": 4.0, "depth": 3.0, "structure": 3.5, "clarity": 4.5}
    assert r["delivery"] == {"wpm": 150, "pace": "steady", "fillers": 6, "fillers_per_min": 3.0, "longest_pause": 4.0}
    assert r["summary"] == "Solid basics." and r["verdict"] in ("Strong", "Promising", "Needs practice")


def test_report_still_works_when_the_ai_is_down_or_answers_were_typed():
    items = [{"question": "q1", "result": {"scores": {"relevance": 2, "depth": 1, "structure": 2, "clarity": 3}, "overall": 40},
              "metrics": {"wpm": None, "filler_count": 0, "seconds": None, "longest_pause": 0}}]
    r = scoring.report(items, "data_analyst", "fresher", "en", ScriptedLLM(RuntimeError("down")))
    assert r["overall"] == 40 and r["delivery"]["wpm"] is None and r["improve"] and r["summary"]


# ---------- written after the live check: the coach misread the delivery numbers ----------
ITEMS = [{"question": "q1", "result": {**SCORE, "overall": 90}, "metrics": {"wpm": 150, "filler_count": 5, "seconds": 60, "longest_pause": 1}},
         {"question": "q2", "result": {"scores": {"relevance": 3, "depth": 2, "structure": 2, "clarity": 3}, "overall": 50},
          "metrics": {"wpm": 190, "filler_count": 9, "seconds": 60, "longest_pause": 5.5}}]


def test_the_coach_gets_delivery_judged_in_plain_words_and_talks_to_you():
    llm = ScriptedLLM({"summary": "s", "strengths": ["a"], "improve": ["b"]})
    scoring.report(ITEMS, "data_analyst", "fresher", "en", llm)
    system, user = llm.seen[0]["messages"][0]["content"], llm.seen[0]["messages"][1]["content"]
    assert "170 words a minute (fast" in user and "7.0 filler words a minute (high" in user and "5.5 s" in user
    assert '"you"' in system and "don't contradict" in system.lower()


def test_the_coach_is_asked_again_when_its_reply_is_unusable():
    r = scoring.report(ITEMS, "data_analyst", "fresher", "en", ScriptedLLM("oops", {"summary": "Fine.", "strengths": ["x"], "improve": ["y"]}))
    assert r["summary"] == "Fine." and r["improve"] == ["y"]


def test_the_backup_summary_reads_well_when_every_skill_is_equal():
    items = [{"question": "q", "result": {"scores": {s: 5 for s in scoring.SKILLS}, "overall": 100}, "metrics": {}}]
    r = scoring.report(items, "data_analyst", "fresher", "en", ScriptedLLM(RuntimeError("x"), RuntimeError("x")))
    assert "focus next" not in r["summary"] and "100/100" in r["summary"] and r["improve"]


def test_the_coach_waits_out_a_short_rate_limit_instead_of_giving_up(monkeypatch):
    import llm
    waits = []
    monkeypatch.setattr(scoring.time, "sleep", waits.append)
    r = scoring.report(ITEMS, "data_analyst", "fresher", "en",
                       ScriptedLLM(llm.Busy(12), {"summary": "Good.", "strengths": ["x"], "improve": ["y"]}))
    assert r["summary"] == "Good." and waits == [12]
