"""Shared test setup: the backend on the import path and a scripted stand-in for the AI model."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


class ScriptedLLM:
    """Stands in for Groq: returns pre-written replies in order and records every prompt it was sent."""

    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def __call__(self, messages, **kw):
        self.seen.append({"messages": [dict(m) for m in messages], **kw})
        r = self.replies.pop(0) if self.replies else "{}"
        if isinstance(r, Exception):
            raise r
        return r if isinstance(r, str) else json.dumps(r)
