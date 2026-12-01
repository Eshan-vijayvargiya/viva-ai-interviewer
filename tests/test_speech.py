"""Unit tests: delivery analytics from a transcript and Whisper's timestamps (pace, filler words, pauses)."""
import speech


def test_counts_words_in_english_and_hindi():
    assert speech.word_count("I cleaned the data, then built a dashboard.") == 8
    assert speech.word_count("मैंने डेटा साफ़ किया") == 4
    assert speech.word_count("  ") == 0


def test_counts_real_fillers_but_not_ordinary_words():
    f = speech.fillers("Um, so I, uh, basically used SQL. Ummm, you know, I like Python and I mean it.")
    assert f == {"um": 2, "uh": 1, "basically": 1, "you know": 1, "i mean": 1}
    assert speech.fillers("I like SQL, so I learned it.") == {}           # "like" and "so" are normal words here


def test_hindi_fillers_count_in_both_scripts():
    assert speech.fillers("matlab maine woh project kiya, मतलब simple tha") == {"matlab": 2}


def test_pace_needs_a_few_seconds_and_gets_a_label():
    assert speech.wpm(150, 60) == 150 and speech.wpm(5, 2) is None
    assert [speech.pace_label(w) for w in (80, 130, 190, None)] == ["slow", "steady", "fast", None]


def test_pauses_are_gaps_of_two_seconds_or_more_between_segments():
    segs = [{"start": 1.2, "end": 5.0}, {"start": 5.4, "end": 9.0}, {"start": 12.5, "end": 15.0}, {"start": 15.1, "end": 20}]
    assert speech.pauses(segs) == {"count": 1, "longest": 3.5, "think_time": 1.2}
    assert speech.pauses([]) == {"count": 0, "longest": 0.0, "think_time": 0.0}


def test_analyse_puts_it_all_together():
    text = "Um, I built a churn model in Python and, uh, explained it to the business team clearly."
    m = speech.analyse(text, 8.0, [{"start": 0.5, "end": 8.0}])
    assert m["words"] == 17 and m["seconds"] == 8.0 and m["wpm"] == 128 and m["pace"] == "steady"
    assert m["filler_count"] == 2 and m["fillers_per_min"] == 15.0 and m["pauses"] == 0
    assert speech.analyse("typed answer here", None, None)["wpm"] is None       # typed answers have no delivery data
