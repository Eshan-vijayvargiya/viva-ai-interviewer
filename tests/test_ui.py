"""Integration tests for the page in a real browser (Chromium), with the API faked so they run offline:
a typed interview from start to report, a spoken answer recorded from a fake microphone, Hindi, errors,
and the look and feel.  Needs:  pip install pytest playwright  and  playwright install chromium"""
import functools
import http.server
import json
import threading
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
DOCS = Path(__file__).resolve().parents[1] / "docs"

ROLES = [{"id": "data_analyst", "en": "Data Analyst", "hi": "डेटा एनालिस्ट", "questions": 14},
         {"id": "ai_engineer", "en": "AI / ML Engineer", "hi": "एआई / एमएल इंजीनियर", "questions": 13}]
PLAN = ["intro_about", "da_joins", "beh_conflict"]
START = {"kind": "question", "qid": "intro_about", "plan": PLAN,
         "say": "Hello, I'm Viva. Tell me a little about yourself and what draws you to this role."}
TURNS = [{"kind": "followup", "qid": "intro_about", "say": "Which tool did you use for the dashboard?"},
         {"kind": "question", "qid": "da_joins", "say": "Thanks. Explain the difference between an INNER JOIN and a LEFT JOIN."},
         {"kind": "question", "qid": "beh_conflict", "say": "Got it. Tell me about a time you disagreed with a teammate."},
         {"kind": "end", "qid": None, "say": "That's the end of the interview. Your report is being prepared now."}]
SCORE = {"scores": {"relevance": 4, "depth": 3, "structure": 4, "clarity": 4}, "overall": 75, "covered": ["a point"],
         "missed": ["NULL handling"], "feedback": "Clear <b>answer</b>.", "better": "Add an example.", "scored": True}
REPORT = {"overall": 75, "verdict": "Strong", "skills": {"relevance": 4, "depth": 3, "structure": 4, "clarity": 4},
          "delivery": {"wpm": 140, "pace": "steady", "fillers": 3, "fillers_per_min": 2.1, "longest_pause": 3.2},
          "summary": "A solid interview.", "strengths": ["Clear examples"], "improve": ["Mention NULLs"]}


JD_QS = [{"id": f"jd_t{i}", "type": "technical", "en": f"JD technical question {i} about Snowflake SQL?", "hi": "सवाल?",
          "points": ["a", "b", "c"]} for i in (1, 2, 3)] + \
        [{"id": "jd_c1", "type": "case", "en": "Delivery times in Pune rose 12%. How would you investigate?", "hi": "सवाल?",
          "points": ["a", "b", "c"]}]
JD = {"title": "Senior Data Analyst", "company": "Swiggy", "level": "experienced", "role": "data_analyst",
      "skills": ["SQL", "Snowflake", "A/B testing"], "summary": "Owns delivery-time analytics for city teams.", "questions": JD_QS}
JD_TEXT = "Senior Data Analyst at Swiggy. Own delivery dashboards, SQL on Snowflake, A/B tests. " * 3


@pytest.fixture(scope="module")
def site():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(DOCS))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
        except Exception as e:
            pytest.skip(f"Chromium not available: {e}")
        yield b
        b.close()


class FakeAPI:
    def __init__(self, turns=None, start=None):
        self.turns_left = list(turns if turns is not None else TURNS)
        self.start = start or START
        self.starts, self.turns, self.scores, self.reports, self.transcribes, self.jds = [], [], [], [], [], []
        self.jd_reply = JD

    def __call__(self, route):
        req, url = route.request, route.request.url
        if "/api/" not in url:
            return route.continue_() if url.startswith("http://127.0.0.1") else route.abort()
        if url.endswith("/api/health"):
            return route.fulfill(json={"ok": True, "ai": True, "roles": [r["id"] for r in ROLES]})
        if url.endswith("/api/roles"):
            return route.fulfill(json=ROLES)
        if url.endswith("/api/start"):
            self.starts.append(json.loads(req.post_data))
            return self._reply(route, self.start)
        if url.endswith("/api/turn"):
            self.turns.append(json.loads(req.post_data))
            return self._reply(route, self.turns_left.pop(0))
        if url.endswith("/api/score"):
            self.scores.append(json.loads(req.post_data))
            return route.fulfill(json=SCORE)
        if url.endswith("/api/report"):
            self.reports.append(json.loads(req.post_data))
            return route.fulfill(json=REPORT)
        if url.endswith("/api/jd"):
            self.jds.append(req.post_data_buffer or b"")
            return self._reply(route, self.jd_reply)
        if url.endswith("/api/transcribe"):
            self.transcribes.append(len(req.post_data_buffer or b""))
            return route.fulfill(json={"text": "Um, I used SQL and Power BI for the regional managers.",
                                       "metrics": {"words": 10, "seconds": 5, "wpm": 120, "filler_count": 1, "longest_pause": 0}})
        return route.fulfill(status=404, json={})

    @staticmethod
    def _reply(route, a):
        if isinstance(a, tuple):
            return route.fulfill(status=a[0], json={"detail": a[1]})
        return route.fulfill(json=a)


def open_page(browser, site, api, init=""):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, permissions=["microphone"])
    page = ctx.new_page()
    page.add_init_script("window.VIVA_RETRY_MS = 60; window.VIVA_SILENCE_MS = 60000; " + init)
    page.route("**/*", api)
    page.goto(f"{site}/index.html?api={site}")
    page.wait_for_selector("#roles button[data-role]")
    return page


def begin(page, role="data_analyst", mode="type", lang="en"):
    page.click(f'#roles button[data-role="{role}"]')
    page.click(f'#mode button[data-mode="{mode}"]')
    page.click(f'#lang button[data-lang="{lang}"]')
    page.click('#length button[data-length="quick"]')
    page.click("#start")


def type_answer(page, text):
    page.wait_for_selector("#typed:not([disabled])")
    page.fill("#typed", text)
    page.click("#send")


def test_roles_come_from_the_api_and_the_interview_starts(browser, site):
    api = FakeAPI()
    page = open_page(browser, site, api)
    assert page.locator("#roles button[data-role]").count() == 2
    begin(page)
    page.wait_for_function("document.querySelector('#question').textContent.includes('Tell me a little')")
    assert api.starts[0] == {"role": "data_analyst", "level": "fresher", "lang": "en", "length": "quick"}
    assert page.locator("#progress li").count() == 3
    assert page.get_attribute("#room", "data-state") == "live"
    page.close()


def test_a_typed_interview_with_a_follow_up_ends_in_a_report(browser, site):
    api = FakeAPI()
    page = open_page(browser, site, api)
    begin(page)
    type_answer(page, "I studied data science and built a Power BI dashboard for a retailer.")
    page.wait_for_function("document.querySelector('#question').textContent.includes('Which tool')")
    type_answer(page, "Power BI with SQL underneath.")
    page.wait_for_function("document.querySelector('#question').textContent.includes('INNER JOIN')")
    type_answer(page, "An inner join keeps matches; a left join keeps all left rows.")
    page.wait_for_function("document.querySelector('#question').textContent.includes('disagreed')")
    type_answer(page, "We disagreed on a metric, I showed data, and we agreed.")
    page.wait_for_selector("#report .ring", timeout=8000)
    assert page.get_attribute("#room", "data-state") == "report"
    assert page.text_content("#report .ring b") == "75" and "Strong" in page.text_content("#report")
    assert page.locator("#report .answer-card").count() == 3
    assert "<b>" in page.text_content("#report .answer-card")            # AI text shown as text, never HTML
    first = next(s for s in api.scores if s["qid"] == "intro_about")
    assert "Follow-up answer: Power BI with SQL underneath." in first["answer"]
    assert [len(t["turns"]) for t in api.turns] == [1, 2, 3, 4] and api.turns[1]["turns"][1]["followup"] is True
    assert len(api.reports[0]["items"]) == 3
    page.close()


def test_a_spoken_answer_is_recorded_and_transcribed(browser, site):
    api = FakeAPI()
    page = open_page(browser, site, api)
    begin(page, mode="voice")
    page.wait_for_function("document.querySelector('#stage-text').textContent.includes('Listening')", timeout=6000)
    page.wait_for_timeout(1500)
    page.click("#done")
    page.wait_for_selector("#thread .msg.you", timeout=6000)
    assert "I used SQL and Power BI" in page.text_content("#thread .msg.you")
    assert api.transcribes and api.transcribes[0] > 200
    page.wait_for_function("document.querySelector('#question').textContent.includes('Which tool')")
    page.close()


def test_hindi_interviews_send_the_language(browser, site):
    api = FakeAPI(start={**START, "say": "नमस्ते, मैं विवा हूँ। अपने बारे में थोड़ा बताइए।"})
    page = open_page(browser, site, api)
    begin(page, lang="hi")
    page.wait_for_function("document.querySelector('#question').textContent.includes('बताइए')")
    assert api.starts[0]["lang"] == "hi"
    page.close()


def test_a_hiccup_is_retried_quietly_and_busy_is_explained(browser, site):
    api = FakeAPI(turns=[(502, "The AI service didn't answer."), TURNS[0]])
    page = open_page(browser, site, api)
    begin(page)
    type_answer(page, "I studied data science and built dashboards.")
    page.wait_for_function("document.querySelector('#question').textContent.includes('Which tool')")
    assert not page.is_visible("#error")
    busy = FakeAPI(start=(503, "The copilot is busy right now. Please try again in about 20 seconds."))
    page2 = open_page(browser, site, busy)
    begin(page2)
    page2.wait_for_selector("#error:visible")
    assert "20 seconds" in page2.text_content("#error")
    page.close(); page2.close()


def test_report_can_be_downloaded_as_pdf(browser, site):
    api = FakeAPI(turns=[TURNS[3]], start={**START, "plan": ["intro_about"]})
    page = open_page(browser, site, api, init="window.print = () => { window.__printed = true; };")
    begin(page)
    type_answer(page, "I studied data science and built dashboards for two retailers in Ahmedabad.")
    page.wait_for_selector("#report .ring", timeout=8000)
    page.click("#download")
    assert page.evaluate("window.__printed === true")
    page.close()


# ---------- look and feel ----------
def test_light_gold_and_white_premium_look(browser, site):
    page = open_page(browser, site, FakeAPI())
    text = page.inner_text("body")
    assert "Unsplash" not in text and "Photo" not in text
    bg = page.evaluate("getComputedStyle(document.body).backgroundColor")
    r, g, b = [int(x) for x in bg[bg.index("(") + 1:bg.index(")")].split(",")[:3]]
    assert min(r, g, b) >= 240                                            # a light page
    assert "gradient" in page.evaluate("getComputedStyle(document.querySelector('#start')).backgroundImage")
    assert "blur" in page.evaluate("getComputedStyle(document.querySelector('.console')).backdropFilter")
    page.close()


def test_cards_tilt_in_3d_and_buttons_ripple(browser, site):
    page = open_page(browser, site, FakeAPI())
    page.locator(".console").scroll_into_view_if_needed()
    box = page.locator(".console").bounding_box()
    page.mouse.move(box["x"] + box["width"] * 0.85, box["y"] + 40)
    page.wait_for_timeout(250)
    assert "matrix3d" in page.evaluate("getComputedStyle(document.querySelector('.console')).transform")
    page.click('#roles button[data-role="data_analyst"]')
    assert page.locator('#roles button[data-role="data_analyst"] .ripple').count() >= 1
    page.close()


def test_status_waits_for_a_sleeping_server_then_turns_online(browser, site):
    class Sleepy(FakeAPI):
        naps = 3

        def __call__(self, route):
            if route.request.url.endswith("/api/health") and self.naps > 0:
                self.naps -= 1
                return route.abort()
            return super().__call__(route)

    page = open_page(browser, site, Sleepy())
    page.wait_for_function("document.getElementById('status').textContent.includes('online')", timeout=5000)
    page.close()


# ---------- a job description instead of a standard role ----------
def test_a_pasted_jd_is_read_and_the_interview_uses_its_questions(browser, site):
    api = FakeAPI()
    page = open_page(browser, site, api)
    page.click('#source button[data-source="jd"]')
    assert page.is_visible("#jd-panel") and not page.is_visible("#roles")
    page.fill("#jd-text", JD_TEXT)
    page.click("#jd-read")
    page.wait_for_selector("#jd-result:visible")
    result = page.text_content("#jd-result")
    assert "Senior Data Analyst" in result and "Swiggy" in result and "Snowflake" in result and "4 questions" in result
    assert "is-on" in page.get_attribute('#level button[data-level="experienced"]', "class")    # experience picked from the JD
    assert b"Snowflake" in api.jds[0]
    page.click('#mode button[data-mode="type"]')
    page.click("#start")
    page.wait_for_function("document.querySelector('#question').textContent.includes('Tell me a little')")
    s = api.starts[0]
    assert s["role"] == "data_analyst" and s["level"] == "experienced" and s["title"] == "Senior Data Analyst at Swiggy"
    assert [q["id"] for q in s["custom"]] == ["jd_t1", "jd_t2", "jd_t3", "jd_c1"]
    type_answer(page, "I studied data science and built a Power BI dashboard for a retailer.")
    page.wait_for_function("document.querySelector('#question').textContent.includes('Which tool')")
    assert api.turns[0]["custom"] == s["custom"]
    page.close()


def test_a_jd_file_can_be_uploaded(browser, site):
    api = FakeAPI()
    page = open_page(browser, site, api)
    page.click('#source button[data-source="jd"]')
    page.set_input_files("#jd-file", files=[{"name": "swiggy-jd.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4 fake"}])
    page.wait_for_selector("#jd-result:visible")
    assert b"swiggy-jd.pdf" in api.jds[0] and "swiggy-jd.pdf" in page.text_content("#jd-file-name")
    page.close()


def test_jd_problems_are_explained_and_start_waits_for_a_jd(browser, site):
    api = FakeAPI()
    api.jd_reply = (400, "That's too short to be a job description. Paste the whole thing.")
    page = open_page(browser, site, api)
    page.click('#source button[data-source="jd"]')
    page.click("#start")
    page.wait_for_selector("#error:visible")
    assert "job description" in page.text_content("#error") and api.starts == []
    page.fill("#jd-text", "data analyst")
    page.click("#jd-read")
    page.wait_for_function("document.querySelector('#error p').textContent.includes('too short')")
    page.close()


def test_the_roles_section_offers_the_jd_option_too(browser, site):
    page = open_page(browser, site, FakeAPI())
    page.click("[data-pick-jd]")
    page.wait_for_selector("#jd-panel:visible")
    page.close()
