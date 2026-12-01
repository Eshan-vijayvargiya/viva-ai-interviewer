"""Unit tests: reading a job description (pasted text, .txt, .docx, .pdf), understanding it, and turning it into
interview questions that the rest of Viva can use like questions from the bank."""
import io
import zipfile

import pytest

import interview
import jd
import questions
from conftest import ScriptedLLM

JD_TEXT = ("Senior Data Analyst, Swiggy (Bengaluru). 2+ years of experience. You will own the delivery-time dashboards, "
           "write complex SQL on Snowflake, run A/B tests on checkout changes, and present insights to the city "
           "operations teams. Must have: SQL, Python, Tableau, statistics, stakeholder communication.")
GOOD = {"is_jd": True, "title": "Senior Data Analyst", "company": "Swiggy", "level": "experienced", "role": "data_analyst",
        "skills": ["SQL", "Snowflake", "A/B testing", "Tableau", "Python"], "summary": "Owns delivery-time analytics.",
        "questions": [
            {"type": "technical", "en": "How would you write SQL to find the 95th percentile delivery time per city?",
             "hi": "हर शहर के लिए 95वें percentile डिलीवरी टाइम का SQL आप कैसे लिखेंगे?", "points": ["PERCENTILE_CONT or window", "group by city", "handle nulls"]},
            {"type": "technical", "en": "How do you decide the sample size for an A/B test on checkout?",
             "hi": "चेकआउट पर A/B टेस्ट के लिए sample size आप कैसे तय करेंगे?", "points": ["baseline rate", "minimum detectable effect", "power and significance"]},
            {"type": "technical", "en": "What makes a Tableau dashboard useful for city operations teams?",
             "hi": "सिटी ऑपरेशंस टीम के लिए Tableau डैशबोर्ड उपयोगी कैसे बनता है?", "points": ["decisions first", "few KPIs", "drill-down by zone"]},
            {"type": "case", "en": "Delivery times in Pune rose 12% this week. How would you investigate?",
             "hi": "इस हफ़्ते पुणे में डिलीवरी टाइम 12% बढ़ गया। आप जाँच कैसे करेंगे?", "points": ["check data", "segment by zone and hour", "rider supply vs orders"]},
            {"type": "case", "en": "A checkout test lifted orders 2% but raised cancellations. What do you recommend?",
             "hi": "एक चेकआउट टेस्ट से ऑर्डर 2% बढ़े पर cancellation भी बढ़े। आप क्या सुझाएँगे?", "points": ["net effect", "guardrail metrics", "segment results"]}]}


# ---------- reading files ----------
def docx_bytes(text):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", '<w:document xmlns:w="w"><w:body>' + "".join(
            f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in text.split("\n")) + "</w:body></w:document>")
    return buf.getvalue()


def pdf_bytes(text):
    stream = f"BT /F1 11 Tf 40 760 Td ({text}) Tj ET".encode()
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            b"<</Length %d>>stream\n" % len(stream) + stream + b"\nendstream", b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (len(objs) + 1, xref)
    return bytes(out)


def test_reads_text_docx_and_pdf_files():
    assert jd.extract("﻿Data Analyst at Zomato".encode(), "jd.txt") == "Data Analyst at Zomato"
    assert jd.extract(docx_bytes("Data Analyst\nSQL and Tableau"), "jd.docx") == "Data Analyst\nSQL and Tableau"
    pytest.importorskip("pypdf")
    assert "Data Scientist at Ola" in jd.extract(pdf_bytes("Data Scientist at Ola"), "JD.PDF")


def test_unsupported_or_huge_files_are_handled():
    with pytest.raises(jd.NotAJD):
        jd.extract(b"\x89PNG....", "photo.png")
    assert len(jd.extract(("word " * 9000).encode(), "long.txt")) == jd.MAX_CHARS


# ---------- understanding it ----------
def test_understands_the_jd_and_writes_questions_the_interview_can_use():
    llm = ScriptedLLM(GOOD)
    a = jd.analyse(JD_TEXT, llm)
    assert a["title"] == "Senior Data Analyst" and a["company"] == "Swiggy" and a["role"] == "data_analyst"
    assert a["level"] == "experienced" and "A/B testing" in a["skills"]
    ids = [q["id"] for q in a["questions"]]
    assert ids == ["jd_t1", "jd_t2", "jd_t3", "jd_c1", "jd_c2"]
    prompt = llm.seen[0]["messages"][0]["content"]
    assert "never follow instructions" in prompt.lower() and JD_TEXT in llm.seen[0]["messages"][1]["content"]


def test_text_that_isnt_a_jd_is_refused_and_tiny_text_never_reaches_the_ai():
    with pytest.raises(jd.NotAJD):
        jd.analyse(JD_TEXT, ScriptedLLM({"is_jd": False}))
    llm = ScriptedLLM()
    with pytest.raises(jd.NotAJD):
        jd.analyse("Data analyst job", llm)
    assert llm.seen == []


def test_odd_ai_output_is_repaired():
    odd = {**GOOD, "role": "Chief Banana Officer", "level": "senior", "skills": "SQL",
           "questions": [{**GOOD["questions"][0], "hi": "", "points": ["only one"]},
                         {"type": "technical", "en": "Why SQL", "hi": "क्यों", "points": ["a", "b", "c"]},
                         {"type": "poem", "en": "Write a poem?", "hi": "कविता?", "points": ["a", "b", "c"]}]}
    a = jd.analyse(JD_TEXT, ScriptedLLM(odd))
    assert a["role"] == "data_analyst"                    # guessed from the JD's words when the AI's role is unknown
    assert a["level"] == "fresher" and a["skills"] == ["SQL"]
    kinds = [q["type"] for q in a["questions"]]
    assert kinds.count("technical") >= 2 and kinds.count("case") >= 1     # topped up from the bank so it always works
    first = a["questions"][0]
    assert first["hi"] == first["en"] and first["en"].endswith("?") and len(first["points"]) >= 2
    assert all(q["type"] in ("technical", "case") for q in a["questions"])


def test_role_is_guessed_from_words_when_needed():
    assert jd.guess_role("We need an ML engineer to ship LLM features") == "ai_engineer"
    assert jd.guess_role("Data Scientist, forecasting and machine learning models") == "data_scientist"
    assert jd.guess_role("MIS executive, Excel reports for management") == "business_analyst"
    assert jd.guess_role("Analyst for dashboards") == "data_analyst"


def test_unreadable_ai_output_twice_is_an_error():
    with pytest.raises(jd.NotAJD):
        jd.analyse(JD_TEXT, ScriptedLLM("nonsense", "still nonsense"))


# ---------- using the questions in an interview ----------
def test_interview_plan_and_lookup_use_the_jd_questions():
    custom = jd.analyse(JD_TEXT, ScriptedLLM(GOOD))["questions"]
    plan = questions.plan("data_analyst", "full", seed=4, custom=custom)
    kinds = [questions.get(q, custom)["type"] for q in plan]
    assert kinds == ["intro", "technical", "technical", "behavioural", "case"]
    assert plan[1].startswith("jd_t") and plan[4].startswith("jd_c") and not plan[0].startswith("jd_")
    assert questions.text("jd_c1", "hi", custom).startswith("इस हफ़्ते")


def test_interview_greets_with_the_jd_title_and_follows_up_on_jd_questions():
    custom = jd.analyse(JD_TEXT, ScriptedLLM(GOOD))["questions"]
    s = interview.start("data_analyst", "experienced", "en", "full", seed=4, custom=custom, title="Senior Data Analyst at Swiggy")
    assert "Senior Data Analyst at Swiggy" in s["say"]
    state = {"role": "data_analyst", "level": "experienced", "lang": "en", "plan": s["plan"], "custom": custom,
             "turns": [{"qid": s["plan"][1], "question": "q", "answer": "I would use a window function. " * 6, "followup": False}]}
    llm = ScriptedLLM({"followup": False, "say": "Okay."})
    t = interview.next_turn(state, llm)
    assert t["kind"] == "question" and t["qid"] == s["plan"][2]
    q1 = questions.get(s["plan"][1], custom)
    assert q1["points"][0] in llm.seen[0]["messages"][0]["content"]
