"""Delivery analytics for one spoken answer: words per minute, filler words and pauses.
Works from the transcript and Whisper's segment timestamps, so it needs no extra audio processing."""
import re

WORD = re.compile(r"[\wऀ-ॿ'’]+")

# Only words that are almost always fillers. "like", "so" and "actually" are left out on purpose:
# in "I like SQL, so I learned it" they are ordinary words, and counting them would punish good answers.
FILLERS = {
    "um": r"\bu+m+\b",
    "uh": r"\bu+h+\b",
    "er": r"\ber+m*\b",
    "hmm": r"\bh+m+\b",
    "you know": r"\byou know\b",
    "i mean": r"\bi mean\b",
    "basically": r"\bbasically\b",
    "literally": r"\bliterally\b",
    "matlab": r"(?:\bmatlab\b|मतलब)",
}

PAUSE_SECONDS = 2.0


def word_count(text):
    return len(WORD.findall(text or ""))


def fillers(text):
    t = (text or "").lower()
    found = {name: len(re.findall(pattern, t)) for name, pattern in FILLERS.items()}
    return {k: v for k, v in found.items() if v}


def wpm(words, seconds):
    if not seconds or seconds < 3:
        return None
    return int(round(words / seconds * 60))


def pace_label(rate):
    if rate is None:
        return None
    return "slow" if rate < 100 else "steady" if rate <= 165 else "fast"


def pauses(segments):
    """Silences of 2 s or more between Whisper segments, plus how long the speaker took to start."""
    segs = sorted(segments or [], key=lambda s: s["start"])
    gaps = [round(b["start"] - a["end"], 1) for a, b in zip(segs, segs[1:]) if b["start"] - a["end"] >= PAUSE_SECONDS]
    return {"count": len(gaps), "longest": max(gaps, default=0.0), "think_time": round(segs[0]["start"], 1) if segs else 0.0}


def analyse(text, seconds=None, segments=None):
    words, f = word_count(text), fillers(text)
    rate, p = wpm(words, seconds), pauses(segments)
    count = sum(f.values())
    return {"words": words, "seconds": round(seconds, 1) if seconds else None, "wpm": rate, "pace": pace_label(rate),
            "fillers": f, "filler_count": count,
            "fillers_per_min": round(count / seconds * 60, 1) if seconds and seconds >= 3 else None,
            "pauses": p["count"], "longest_pause": p["longest"], "think_time": p["think_time"]}
