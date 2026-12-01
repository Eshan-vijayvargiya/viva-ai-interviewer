"""Unit tests: the question bank is complete in both languages and every question has a scoring rubric."""
import re

import questions

DEVANAGARI = re.compile(r"[ऀ-ॿ]")


def test_every_question_has_english_hindi_and_a_rubric():
    ids = [q["id"] for q in questions.QUESTIONS]
    assert len(ids) == len(set(ids))
    for q in questions.QUESTIONS:
        assert q["type"] in ("intro", "technical", "behavioural", "case")
        assert q["en"].endswith("?") or q["en"].endswith(".")
        assert DEVANAGARI.search(q["hi"]), q["id"]
        assert len(q["points"]) >= 3, q["id"]


def test_every_role_has_enough_questions_of_each_kind():
    for role in questions.ROLES:
        pool = questions.for_role(role)
        kinds = [q["type"] for q in pool]
        assert kinds.count("intro") >= 1 and kinds.count("technical") >= 4
        assert kinds.count("behavioural") >= 3 and kinds.count("case") >= 2


def test_plan_mixes_question_types_without_repeats():
    full = questions.plan("data_analyst", "full", seed=7)
    kinds = [questions.get(q)["type"] for q in full]
    assert kinds == ["intro", "technical", "technical", "behavioural", "case"] and len(set(full)) == 5
    assert [questions.get(q)["type"] for q in questions.plan("ai_engineer", "quick", seed=1)] == ["intro", "technical", "behavioural"]
    assert questions.plan("data_analyst", "full", seed=7) == full                      # same seed, same interview
    assert any(questions.plan("data_analyst", "full", seed=s) != full for s in range(2, 8))   # practice varies


def test_unknown_role_or_question_is_refused():
    import pytest
    with pytest.raises(KeyError):
        questions.plan("astronaut", "full")
    with pytest.raises(KeyError):
        questions.get("nope")
