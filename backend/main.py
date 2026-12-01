"""Viva API: a voice mock interviewer. The browser records each answer, this server turns it into text with
Whisper, measures the delivery, lets the interviewer decide on a follow-up, scores the answer against a rubric
and writes the final report. Run:  uvicorn main:app --reload"""
import logging
import os
import random
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import interview
import jd
import llm
import questions
import scoring
import speech

log = logging.getLogger("viva")
API_KEY = os.environ.get("GROQ_API_KEY", "")
PER_MINUTE = 40                      # an interview needs about three calls per answer
MAX_AUDIO = 8 * 1024 * 1024          # about eight minutes of compressed speech
MAX_JD_FILE = 2 * 1024 * 1024
HITS = defaultdict(deque)

Lang = Literal["en", "hi"]
Level = Literal["fresher", "experienced"]


def model(messages, max_tokens=900):
    return llm.chat(messages, API_KEY, max_tokens=max_tokens)


def hear(audio, name, mime, lang):
    return llm.transcribe(audio, name, mime, API_KEY, lang)


@asynccontextmanager
async def lifespan(app):
    logging.basicConfig(level=logging.INFO)
    yield

app = FastAPI(title="Viva API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])


class CustomQ(BaseModel):
    """A question written from the user's job description (see /api/jd)."""
    id: str = Field(pattern=r"^jd_[tc][1-3]$")
    type: Literal["technical", "case"]
    en: str = Field(min_length=5, max_length=300)
    hi: str = Field(min_length=1, max_length=400)
    points: list[str] = Field(min_length=2, max_length=6)


Custom = list[CustomQ] | None


class StartIn(BaseModel):
    role: str = Field(max_length=40)
    level: Level = "fresher"
    lang: Lang = "en"
    length: Literal["quick", "full"] = "full"
    custom: Custom = Field(None, max_length=5)
    title: str = Field("", max_length=120)


class Turn(BaseModel):
    qid: str = Field(max_length=40)
    question: str = Field("", max_length=600)
    answer: str = Field("", max_length=4000)
    followup: bool = False


class TurnIn(BaseModel):
    role: str = Field(max_length=40)
    level: Level = "fresher"
    lang: Lang = "en"
    plan: list[str] = Field(min_length=1, max_length=6)
    turns: list[Turn] = Field(default_factory=list, max_length=14)
    custom: Custom = Field(None, max_length=5)


class ScoreIn(BaseModel):
    role: str = Field(max_length=40)
    level: Level = "fresher"
    lang: Lang = "en"
    qid: str = Field(max_length=40)
    answer: str = Field("", max_length=4000)
    custom: Custom = Field(None, max_length=5)


class Item(BaseModel):
    qid: str = Field(max_length=40)
    result: dict
    metrics: dict = Field(default_factory=dict)


class ReportIn(BaseModel):
    role: str = Field(max_length=40)
    level: Level = "fresher"
    lang: Lang = "en"
    items: list[Item] = Field(min_length=1, max_length=6)
    custom: Custom = Field(None, max_length=5)


def _custom(c):
    return [q.model_dump() for q in c] if c else None


def _limit(request: Request):
    who, now = request.client.host if request.client else "?", time.time()
    q = HITS[who]
    while q and now - q[0] > 60:
        q.popleft()
    q.append(now)
    if len(q) > PER_MINUTE:
        raise HTTPException(429, "That's a lot of requests in a minute. Wait a moment and try again.")
    if not API_KEY:
        raise HTTPException(503, "The owner hasn't added a GROQ_API_KEY yet.")


def _role(role):
    if role not in questions.ROLES:
        raise HTTPException(400, "Unknown role. Pick one of: " + ", ".join(questions.ROLES))
    return questions.ROLES[role]["en"]


def _qid(qid, role, custom=None):
    try:
        q = questions.get(qid, custom)
    except KeyError:
        raise HTTPException(400, "Unknown question.") from None
    if "roles" in q and role not in q["roles"]:
        raise HTTPException(400, "That question isn't part of this role's interview.")
    return q


def _call(fn, *args):
    try:
        return fn(*args)
    except llm.Busy as e:
        raise HTTPException(503, str(e))
    except (HTTPException, jd.NotAJD):
        raise
    except Exception:
        log.exception("AI call failed")          # the real cause goes to the server log only
        raise HTTPException(502, "The AI service didn't answer. Please try again in a moment.")


@app.get("/api/health")
def health():
    return {"ok": True, "ai": bool(API_KEY), "roles": list(questions.ROLES), "models": llm.MODELS, "stt": llm.STT_MODELS}


@app.get("/api/roles")
def roles():
    return [{"id": r, **names, "questions": len(questions.for_role(r))} for r, names in questions.ROLES.items()]


@app.post("/api/start")
def start(body: StartIn):
    _role(body.role)
    custom = _custom(body.custom)
    out = interview.start(body.role, body.level, body.lang, body.length, seed=random.randrange(10**9),
                          custom=custom, title=body.title)
    return {**out, "text": questions.text(out["qid"], body.lang, custom)}


@app.post("/api/turn")
def turn(body: TurnIn, request: Request):
    _role(body.role)
    custom = _custom(body.custom)
    for qid in body.plan + [t.qid for t in body.turns]:
        _qid(qid, body.role, custom)
    _limit(request)
    out = _call(interview.next_turn, {**body.model_dump(), "custom": custom}, model)
    if out["kind"] == "question":
        out["text"] = questions.text(out["qid"], body.lang, custom)  # the plain question, without "Thanks." in front
    return out


@app.post("/api/transcribe")
async def transcribe(request: Request, file: UploadFile = File(...), lang: Lang = Form("en")):
    audio = await file.read(MAX_AUDIO + 1)
    if len(audio) > MAX_AUDIO:
        raise HTTPException(413, "That recording is too long. Keep each answer under about five minutes.")
    if len(audio) < 200:
        raise HTTPException(400, "The recording was empty. Check that your microphone is on and try again.")
    _limit(request)
    heard = _call(hear, audio, file.filename or "answer.webm", file.content_type or "audio/webm", lang)
    return {"text": heard["text"], "metrics": speech.analyse(heard["text"], heard.get("duration"), heard.get("segments"))}


@app.post("/api/score")
def score(body: ScoreIn, request: Request):
    role = _role(body.role)
    q = _qid(body.qid, body.role, _custom(body.custom))
    _limit(request)
    return _call(scoring.score, q, body.answer, role, body.level, body.lang, model)


@app.post("/api/report")
def report(body: ReportIn, request: Request):
    role = _role(body.role)
    custom = _custom(body.custom)
    items = [{"question": _qid(i.qid, body.role, custom)["en"], "result": i.result, "metrics": i.metrics} for i in body.items]
    for i in items:
        r = i["result"]
        if not isinstance(r.get("scores"), dict) or not all(s in r["scores"] for s in scoring.SKILLS):
            raise HTTPException(400, "Each item needs the scores from /api/score.")
        r["scores"] = {s: max(0, min(5, int(r["scores"][s]))) for s in scoring.SKILLS}
        r["overall"] = scoring.overall(r["scores"])
    _limit(request)
    return _call(scoring.report, items, role, body.level, body.lang, model)


@app.post("/api/jd")
async def read_jd(request: Request, file: UploadFile | None = File(None), text: str = Form("")):
    """Reads a job description (an upload or pasted text) and returns the role, skills and tailored questions."""
    try:
        if file is not None and file.filename:
            data = await file.read(MAX_JD_FILE + 1)
            if len(data) > MAX_JD_FILE:
                raise HTTPException(413, "That file is too big. Upload a job description under 2 MB, or paste the text.")
            text = jd.extract(data, file.filename)
        if not text.strip():
            raise HTTPException(400, "Upload the job description or paste its text.")
        if len(jd.clean(text)) < jd.MIN_CHARS:
            raise jd.NotAJD("That's too short to be a job description. Paste the whole thing, with responsibilities and skills.")
        _limit(request)
        return _call(jd.analyse, text, model)
    except jd.NotAJD as e:
        raise HTTPException(400, str(e)) from None
