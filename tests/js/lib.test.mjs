// Unit tests for the browser's pure helpers: silence detection, voice choice, sentence splitting,
// merging an answer with its follow-up, and the report renderer.  Run:  node --test tests/js/
import test from "node:test";
import assert from "node:assert/strict";
import { rms, SilenceDetector, pickVoice, sentences, speakMs, combine, esc, fmtTime } from "../../docs/lib.js";
import { reportHTML } from "../../docs/report.js";

test("rms of silence is zero and of a full square wave is one", () => {
  assert.equal(rms(new Float32Array(64)), 0);
  assert.equal(rms(Float32Array.from({ length: 64 }, (_, i) => (i % 2 ? 1 : -1))), 1);
});

test("silence detector waits for speech, then stops after enough quiet", () => {
  const d = new SilenceDetector({ silenceMs: 1000, minSpeechMs: 200, calibrateMs: 100 });
  const feed = (level, from, to) => { let out = null; for (let t = from; t < to; t += 20) out = d.push(level, t) || out; return out; };
  assert.equal(feed(0.005, 0, 100), null);                 // learning the room's noise
  assert.equal(feed(0.004, 100, 3000), null);              // quiet before speaking never stops the recording
  assert.equal(d.heard, false);
  assert.equal(feed(0.2, 3000, 3600), null);               // speaking
  assert.equal(d.heard, true);
  assert.equal(feed(0.004, 3600, 4400), null);             // a short thinking pause is fine
  assert.equal(feed(0.2, 4400, 4600), null);
  assert.equal(feed(0.004, 4600, 5700), "stop");           // a long silence ends the answer
});

test("a noisy room raises the threshold so background hum isn't speech", () => {
  const d = new SilenceDetector({ silenceMs: 500, minSpeechMs: 200, calibrateMs: 100 });
  for (let t = 0; t < 100; t += 20) d.push(0.05, t);
  for (let t = 100; t < 1500; t += 20) d.push(0.06, t);
  assert.equal(d.heard, false);
});

test("voice choice prefers natural voices in the right language", () => {
  const voices = [{ name: "Microsoft David", lang: "en-US" }, { name: "Microsoft Swara Online (Natural) - Hindi (India)", lang: "hi-IN" },
                  { name: "Microsoft Neerja Online (Natural) - English (India)", lang: "en-IN" }, { name: "Google हिन्दी", lang: "hi-IN" }];
  assert.match(pickVoice(voices, "en").name, /Neerja/);
  assert.match(pickVoice(voices, "hi").name, /Swara/);
  assert.equal(pickVoice([], "en"), null);
  assert.equal(pickVoice([{ name: "X", lang: "fr-FR" }], "hi"), null);
});

test("long text is split into sentences for speaking, in both languages", () => {
  assert.deepEqual(sentences("Hello there. How are you? Fine!"), ["Hello there.", "How are you?", "Fine!"]);
  assert.deepEqual(sentences("नमस्ते। आप कैसे हैं?"), ["नमस्ते।", "आप कैसे हैं?"]);
  assert.ok(speakMs("one two three four five") > 1500);
});

test("an answer and its follow-up are scored together with merged delivery numbers", () => {
  const turns = [{ qid: "a", answer: "First part.", followup: false, metrics: { words: 120, seconds: 60, filler_count: 3, longest_pause: 2.5 } },
                 { qid: "a", answer: "More detail.", followup: true, metrics: { words: 60, seconds: 30, filler_count: 1, longest_pause: 4.1 } },
                 { qid: "b", answer: "Other.", followup: false, metrics: null }];
  const c = combine(turns, "a");
  assert.equal(c.answer, "First part.\n\nFollow-up answer: More detail.");
  assert.deepEqual(c.metrics, { words: 180, seconds: 90, wpm: 120, filler_count: 4, longest_pause: 4.1 });
  assert.deepEqual(combine(turns, "b").metrics, { words: 0, seconds: null, wpm: null, filler_count: 0, longest_pause: 0 });
});

test("escaping and time format", () => {
  assert.equal(esc(`<b>"x"&'y'</b>`), "&lt;b&gt;&quot;x&quot;&amp;&#39;y&#39;&lt;/b&gt;");
  assert.equal(fmtTime(75), "1:15");
});

test("the report shows score, skills, delivery and each answer, and never renders model text as HTML", () => {
  const html = reportHTML({
    overall: 72, verdict: "Promising", summary: "Good <b>start</b>.", skills: { relevance: 4, depth: 3, structure: 3.5, clarity: 4 },
    delivery: { wpm: 150, pace: "steady", fillers: 6, fillers_per_min: 3, longest_pause: 4 },
    strengths: ["Clear examples"], improve: ["Quantify results"],
  }, [{ question: "Explain joins.", result: { overall: 80, scores: { relevance: 4, depth: 4, structure: 4, clarity: 4 },
        covered: ["inner"], missed: ["NULLs"], feedback: "Nice.", better: "Add NULLs." } }]);
  assert.match(html, /72/); assert.match(html, /Promising/); assert.match(html, /150/);
  assert.match(html, /Explain joins\./); assert.match(html, /NULLs/);
  assert.ok(!html.includes("<b>start</b>") && html.includes("&lt;b&gt;start"));
});
