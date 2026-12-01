// Pure helpers used by the page (and unit-tested in Node): silence detection, voice choice, speech timing,
// merging an answer with its follow-up, escaping and time formatting.

export const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
export const fmtTime = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

export function rms(samples) {
  let sum = 0;
  for (const v of samples) sum += v * v;
  return samples.length ? Math.sqrt(sum / samples.length) : 0;
}

// Ends a recording after a stretch of silence, but only once the person has actually started talking.
// It first listens to the room for a moment, so a noisy room needs a louder voice to count as speech.
export class SilenceDetector {
  constructor({ silenceMs = 2500, minSpeechMs = 250, calibrateMs = 500, floor = 0.012 } = {}) {
    Object.assign(this, { silenceMs, minSpeechMs, calibrateMs, floor });
    this.start = null; this.noise = []; this.threshold = null;
    this.speechSince = null; this.lastLoud = null; this.heard = false;
  }
  push(level, t) {
    if (this.start === null) this.start = t;
    if (t - this.start < this.calibrateMs) { this.noise.push(level); return null; }
    if (this.threshold === null) {
      const avg = this.noise.reduce((a, b) => a + b, 0) / (this.noise.length || 1);
      this.threshold = Math.max(this.floor, avg * 3);
    }
    if (level > this.threshold) {
      if (this.speechSince === null) this.speechSince = t;
      this.lastLoud = t;
      if (t - this.speechSince >= this.minSpeechMs) this.heard = true;
      return null;
    }
    if (!this.heard) this.speechSince = null;
    return this.heard && t - this.lastLoud >= this.silenceMs ? "stop" : null;
  }
}

// The most natural-sounding installed voice for the language (Edge's "Natural" voices are excellent).
export function pickVoice(voices, lang) {
  const code = lang === "hi" ? "hi" : "en";
  const fits = (voices || []).filter(v => (v.lang || "").toLowerCase().startsWith(code));
  if (!fits.length) return null;
  const score = v => (/natural|online|neural/i.test(v.name) ? 3 : 0) + (/-IN$/i.test(v.lang) ? 2 : 0) + (/google/i.test(v.name) ? 1 : 0);
  return fits.reduce((best, v) => (score(v) > score(best) ? v : best));
}

// Speaking sentence by sentence avoids browsers cutting off long speech.
export const sentences = text => (String(text).match(/[^.!?।]+[.!?।]+|[^.!?।]+$/g) || []).map(s => s.trim()).filter(Boolean);
export const speakMs = text => Math.round(String(text).split(/\s+/).filter(Boolean).length / 2.5 * 1000 + 600);

// A main answer and its follow-up are scored as one answer, with their delivery numbers merged.
export function combine(turns, qid) {
  const mine = turns.filter(t => t.qid === qid);
  const main = mine.filter(t => !t.followup).map(t => t.answer).join(" ");
  const extra = mine.filter(t => t.followup).map(t => t.answer).join(" ");
  const ms = mine.map(t => t.metrics).filter(Boolean);
  const words = ms.reduce((a, m) => a + (m.words || 0), 0);
  const timed = ms.filter(m => m.seconds);
  const seconds = timed.length ? Math.round(timed.reduce((a, m) => a + m.seconds, 0) * 10) / 10 : null;
  return {
    answer: extra ? `${main}\n\nFollow-up answer: ${extra}` : main,
    metrics: { words, seconds, wpm: seconds ? Math.round(words / seconds * 60) : null,
               filler_count: ms.reduce((a, m) => a + (m.filler_count || 0), 0),
               longest_pause: ms.reduce((a, m) => Math.max(a, m.longest_pause || 0), 0) },
  };
}
