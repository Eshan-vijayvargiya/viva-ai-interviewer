// Viva page: scroll effects, the interview room (speak, listen, transcribe, follow up), scoring and the report.
import { SilenceDetector, rms, pickVoice, sentences, speakMs, combine, esc, fmtTime } from "./lib.js";
import { reportHTML } from "./report.js";

const API = window.VIVA_API || "";
const $ = s => document.querySelector(s);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;

// ================= depth and motion =================
const layers = [...document.querySelectorAll("[data-depth]")], bands = [...document.querySelectorAll("[data-band]")];
let mx = 0, my = 0, ticking = false;
function paint() {
  ticking = false;
  layers.forEach(el => {
    const d = Number(el.dataset.depth);
    el.style.transform = `translate3d(${(mx * d * -36).toFixed(1)}px, ${(scrollY * d + my * d * -24).toFixed(1)}px, 0) var(--turn, rotate(0deg))`;
  });
  bands.forEach(img => {
    const r = img.parentElement.getBoundingClientRect();
    img.style.transform = `translate3d(0, ${((r.top + r.height / 2 - innerHeight / 2) * -Number(img.dataset.band)).toFixed(1)}px, 0)`;
  });
}
const queue = () => { if (!ticking) { ticking = true; requestAnimationFrame(paint); } };
if (!reduce) {
  addEventListener("scroll", queue, { passive: true });
  addEventListener("pointermove", e => { mx = e.clientX / innerWidth - .5; my = e.clientY / innerHeight - .5; queue(); }, { passive: true });
  paint();
}

const steps = document.querySelectorAll(".step");
const stepWatch = new IntersectionObserver(entries => entries.forEach(e => {
  if (!e.isIntersecting) return;
  steps.forEach(s => s.classList.toggle("active", s === e.target));
  document.querySelectorAll(".how-photo img").forEach(img => img.classList.toggle("active", img.dataset.step === e.target.dataset.step));
}), { rootMargin: "-45% 0px -45% 0px" });
steps.forEach(s => stepWatch.observe(s));

function tilt(el) {
  const max = Number(el.dataset.tilt || 8);
  el.addEventListener("pointermove", e => {
    const r = el.getBoundingClientRect(), px = (e.clientX - r.left) / r.width, py = (e.clientY - r.top) / r.height;
    el.classList.add("tilting");
    el.style.setProperty("--gx", `${(px * 100).toFixed(1)}%`); el.style.setProperty("--gy", `${(py * 100).toFixed(1)}%`);
    const turn = `perspective(1000px) rotateX(${((.5 - py) * max).toFixed(2)}deg) rotateY(${((px - .5) * max).toFixed(2)}deg)`;
    if (el.dataset.depth) el.style.setProperty("--turn", turn); else el.style.transform = turn;
  });
  el.addEventListener("pointerleave", () => { el.classList.remove("tilting"); el.style.transform = ""; el.style.removeProperty("--turn"); });
}
function magnet(b) {
  b.addEventListener("pointermove", e => {
    const r = b.getBoundingClientRect();
    b.style.translate = `${((e.clientX - r.left - r.width / 2) * .16).toFixed(1)}px ${((e.clientY - r.top - r.height / 2) * .22).toFixed(1)}px`;
  });
  b.addEventListener("pointerleave", () => { b.style.translate = ""; });
}
document.addEventListener("pointerdown", e => {
  const b = e.target.closest(".btn, .choice");
  if (!b) return;
  const r = b.getBoundingClientRect(), dot = document.createElement("span");
  dot.className = "ripple"; dot.style.left = `${e.clientX - r.left}px`; dot.style.top = `${e.clientY - r.top}px`;
  b.appendChild(dot); setTimeout(() => dot.remove(), 750);
});
const revealer = new IntersectionObserver(entries => entries.forEach(e => {
  if (e.isIntersecting) { e.target.classList.add("in"); revealer.unobserve(e.target); }
}), { rootMargin: "0px 0px -8% 0px" });
function decorate(root = document) {
  root.querySelectorAll(".reveal:not(.in)").forEach(el => reduce ? el.classList.add("in") : revealer.observe(el));
  if (!reduce && matchMedia("(hover: hover)").matches) {
    root.querySelectorAll(".tilt:not([data-fx])").forEach(el => { el.dataset.fx = 1; tilt(el); });
    root.querySelectorAll(".btn:not([data-fx])").forEach(el => { el.dataset.fx = 1; magnet(el); });
  }
}
decorate();

// ================= talking to the API =================
async function call(path, body) {
  const opts = body instanceof FormData ? { method: "POST", body }
    : body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {};
  const send = () => fetch(API + path, { ...opts, cache: "no-store" }).catch(() => null);
  let r = await send();
  if (!r || r.status === 502) { await sleep(1200); r = await send(); }            // one quiet retry for a hiccup
  if (!r) throw new Error("Couldn't reach the interviewer. Check your connection and try again.");
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : `Something went wrong (${r.status}). Please try again.`);
  return j;
}

// The free server sleeps when idle and takes about a minute to wake, so keep checking until it answers.
async function health(tries = 0) {
  const s = $("#status"), wait = window.VIVA_RETRY_MS || 5000;
  try {
    const h = await call("/api/health");
    s.textContent = h.ai ? "Interviewer online" : "AI key missing";
    s.className = "status" + (h.ai ? " on" : "");
  } catch {
    s.textContent = "Waking the interviewer, about a minute";
    setTimeout(() => health(tries + 1), tries < 18 ? wait : wait * 3);
  }
}

// ================= setup =================
const opts = { role: null, level: "fresher", lang: "en", length: "full", mode: "voice", source: "role", jd: null };
function choose(group, key, value) {
  document.querySelectorAll(`#${group} .choice`).forEach(b => b.classList.toggle("is-on", b.dataset[key] === value));
  opts[key] = value;
}
["level", "lang", "length", "mode"].forEach(g => $(`#${g}`).addEventListener("click", e => {
  const b = e.target.closest(".choice"); if (b) choose(g, g, b.dataset[g]);
}));
$("#roles").addEventListener("click", e => { const b = e.target.closest(".choice"); if (b) choose("roles", "role", b.dataset.role); });

// ---------- practise for a job description instead of a standard role ----------
function setSource(src) {
  choose("source", "source", src);
  $("#role-field").hidden = src === "jd";
  $("#jd-panel").hidden = src !== "jd";
}
$("#source").addEventListener("click", e => { const b = e.target.closest(".choice"); if (b) setSource(b.dataset.source); });
document.querySelector("[data-pick-jd]").addEventListener("click", () => {
  setSource("jd");
  $("#room").scrollIntoView({ behavior: reduce ? "auto" : "smooth" });
});
const jdTitle = a => a.company ? `${a.title} at ${a.company}` : a.title;
async function readJD(form) {
  hideError();
  const btn = $("#jd-read"), label = btn.querySelector("span");
  btn.disabled = true; label.textContent = "Reading…";
  try {
    const a = await call("/api/jd", form);
    opts.jd = a;
    choose("level", "level", a.level);
    if ($(`#roles [data-role="${a.role}"]`)) choose("roles", "role", a.role); else opts.role = a.role;
    const roleName = $(`#roles [data-role="${a.role}"] b`)?.textContent || a.role;
    $("#jd-result").innerHTML = `<h4>Viva read it as</h4><h3>${esc(jdTitle(a))}</h3>` +
      (a.summary ? `<p>${esc(a.summary)}</p>` : "") +
      (a.skills.length ? `<div class="chips">${a.skills.map(s => `<span>${esc(s)}</span>`).join("")}</div>` : "") +
      `<p class="muted">Viva wrote ${a.questions.length} questions from it. Each interview uses some of them, plus an opener and a ` +
      `question about how you work, scored like a ${esc(roleName)} interview.</p>`;
    $("#jd-result").hidden = false;
  } catch (e) {
    opts.jd = null; $("#jd-result").hidden = true;
    showError(e.message);
  } finally {
    btn.disabled = false; label.textContent = "Read the job description";
  }
}
$("#jd-file").addEventListener("change", () => {
  const f = $("#jd-file").files[0];
  if (!f) return;
  $("#jd-file-name").textContent = f.name;
  const form = new FormData(); form.append("file", f, f.name);
  readJD(form);
  $("#jd-file").value = "";
});
$("#jd-read").addEventListener("click", () => {
  const text = $("#jd-text").value.trim();
  if (!text) return showError("Paste the job description first, or upload it as a file.");
  const form = new FormData(); form.append("text", text);
  readJD(form);
});
document.querySelectorAll("[data-pick]").forEach(b => b.addEventListener("click", () => {
  if ($(`#roles [data-role="${b.dataset.pick}"]`)) choose("roles", "role", b.dataset.pick);
  $("#room").scrollIntoView({ behavior: reduce ? "auto" : "smooth" });
}));

async function loadRoles() {
  try {
    const roles = await call("/api/roles");
    $("#roles").innerHTML = roles.map(r => `<button type="button" class="choice" data-role="${esc(r.id)}"><b>${esc(r.en)}</b>` +
      `<small>${r.questions} questions in the bank</small></button>`).join("");
    choose("roles", "role", opts.role || roles[0].id);
  } catch { setTimeout(loadRoles, window.VIVA_RETRY_MS || 5000); }
}

// ================= the interview =================
let S = null;                        // the interview in progress
const room = $("#room"), orb = $("#orb");

function stage(state, text) { orb.dataset.state = state; if (text != null) $("#stage-text").textContent = text; }
function showError(msg, retry) {
  const box = $("#error"); box.hidden = false; box.querySelector("p").textContent = msg;
  $("#retry").hidden = !retry; $("#retry").onclick = () => { hideError(); retry(); };
}
function hideError() { $("#error").hidden = true; }

const FILLER = /\b(u+m+|u+h+|hmm+|er+m*|you know|i mean|basically|literally|matlab)\b/gi;
function addMsg(who, text, metrics) {
  let html = esc(text);
  if (who === "you") html = html.replace(FILLER, "<mark>$1</mark>");
  if (who === "you" && metrics?.wpm) html += `<span class="meta">${metrics.wpm} words a minute, ${metrics.filler_count} filler words</span>`;
  $("#thread").insertAdjacentHTML("beforeend", `<div class="msg ${who}">${html}</div>`);
  $("#thread").scrollTop = $("#thread").scrollHeight;
}
function renderProgress() {
  const i = S.plan.indexOf(S.current?.qid);
  $("#progress").innerHTML = S.plan.map((q, n) => `<li class="${n < i || (i === -1 && S.current?.kind === "end") ? "done" : n === i ? "now" : ""}"></li>`).join("");
}
function typing(on) {
  $("#typed").disabled = $("#send").disabled = !on;
  if (on) { $("#typed").value = ""; $("#typed").focus(); stage("idle", "Your turn: type your answer"); }
}

async function start() {
  hideError();
  const jd = opts.source === "jd" ? opts.jd : null;
  if (opts.source === "jd" && !jd) return showError("Upload or paste a job description first, then press Read the job description.");
  if (!opts.role) return showError("Pick a role first.");
  $("#start").disabled = true;
  try {
    const body = { role: jd ? jd.role : opts.role, level: opts.level, lang: opts.lang, length: opts.length };
    if (jd) Object.assign(body, { custom: jd.questions, title: jdTitle(jd) });
    const s = await call("/api/start", body);
    S = { ...opts, role: body.role, custom: jd ? jd.questions : undefined, title: jd ? jdTitle(jd) : "",
          plan: s.plan, turns: [], current: null, texts: {}, results: {}, pending: {} };
    S.texts[s.qid] = s.text || s.say;
    $("#thread").innerHTML = "";
    $("#live").classList.toggle("typing", S.mode === "type");
    room.dataset.state = "live";
    room.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
    await ask(s);
  } catch (e) {
    showError(e.message, start);
  } finally {
    $("#start").disabled = false;
  }
}

async function ask(turn) {
  const me = S;
  S.current = turn;
  renderProgress();
  $("#question").textContent = turn.say;
  addMsg("viva", turn.say);
  typing(false);
  await speak(turn.say);
  if (S !== me || S.current !== turn) return;          // the interview ended while Viva was speaking
  if (S.mode === "voice") listen(); else typing(true);
}

async function answer(text, metrics) {
  const t = S.current;
  S.turns.push({ qid: t.qid, question: t.say, answer: text, followup: t.kind === "followup", metrics });
  addMsg("you", text, metrics);
  await nextTurn(t);
}

async function nextTurn(prev) {
  const me = S;
  stage("thinking", "Thinking…");
  hideError();
  try {
    const next = await call("/api/turn", { role: S.role, level: S.level, lang: S.lang, plan: S.plan, custom: S.custom,
      turns: S.turns.map(({ metrics, ...t }) => t) });
    if (S !== me) return;
    if (next.kind !== "followup") scoreLater(prev.qid);
    if (next.qid && !S.texts[next.qid]) S.texts[next.qid] = next.text || next.say;
    if (next.kind === "end") {
      S.current = next; renderProgress();
      $("#question").textContent = next.say; addMsg("viva", next.say);
      await speak(next.say);
      return finish();
    }
    await ask(next);
  } catch (e) {
    showError(e.message, () => nextTurn(prev));
    stage("idle", "Paused");
  }
}

// Each finished question is scored in the background while the interview carries on.
function scoreLater(qid) {
  if (!S || S.pending[qid] || !S.turns.some(t => t.qid === qid)) return;
  const me = S, { answer, metrics } = combine(S.turns, qid);
  S.pending[qid] = (async () => {
    for (let i = 0; i < 3; i++) {
      try {
        me.results[qid] = { result: await call("/api/score", { role: me.role, level: me.level, lang: me.lang, qid, answer,
          custom: me.custom }), metrics };
        return;
      } catch { await sleep(i ? 9000 : 4000); }        // usually "busy": the free plan's per-minute limit
    }
  })();
}

async function finish() {
  const me = S;
  stopRecording(true); hush();
  typing(false);
  stage("thinking", "Preparing your report…");
  S.plan.forEach(scoreLater);
  await Promise.all(Object.values(S.pending));
  if (S !== me) return;
  const items = S.plan.filter(q => S.results[q]).map(q => ({ qid: q, ...S.results[q] }));
  if (!items.length) { reset(); return showError("There were no answers to score yet. Start again when you're ready."); }
  try {
    const rep = await call("/api/report", { role: S.role, level: S.level, lang: S.lang, custom: S.custom,
      items: items.map(i => ({ qid: i.qid, result: i.result, metrics: i.metrics || {} })) });
    $("#report").innerHTML = (S.title ? `<p class="report-for">Interview for ${esc(S.title)}</p>` : "") +
      reportHTML(rep, items.map(i => ({ question: S.texts[i.qid] || "", result: i.result })));
    room.dataset.state = "report";
    room.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  } catch (e) {
    showError(e.message, finish);
  }
}

function reset() { stopRecording(true); hush(); S = null; room.dataset.state = "setup"; stage("idle", "Ready"); }

// ================= Viva's voice (the browser's speech synthesis) =================
let muted = false, speaking = false, voiceList = null;
async function voices() {
  if (!("speechSynthesis" in window)) return [];
  if (voiceList?.length) return voiceList;
  let v = speechSynthesis.getVoices();
  if (!v.length && voiceList === null) {
    await new Promise(r => { speechSynthesis.onvoiceschanged = r; setTimeout(r, 900); });
    v = speechSynthesis.getVoices();
  }
  return (voiceList = v);
}
async function speak(text) {
  if (muted) return;
  const voice = pickVoice(await voices(), S?.lang);
  if (!voice) { stage("idle", S?.lang === "hi" ? "No Hindi voice on this device: read the question" : "Read the question above"); return; }
  speaking = true; stage("speaking", "Viva is speaking");
  speechSynthesis.cancel();
  for (const part of sentences(text)) {
    if (!speaking) break;
    await new Promise(done => {
      const u = new SpeechSynthesisUtterance(part);
      u.voice = voice; u.lang = voice.lang; u.rate = 1;
      u.onend = u.onerror = done;
      speechSynthesis.speak(u);
      setTimeout(done, speakMs(part) + 2500);
    });
  }
  speaking = false; stage("idle");
}
function hush() { speaking = false; if ("speechSynthesis" in window) speechSynthesis.cancel(); }

// ================= listening (microphone, silence detection, recording) =================
let stream = null, audio = null, analyser = null, rec = null, raf = 0, discard = false;
async function mic() {
  if (stream) return;
  stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
  audio = new (window.AudioContext || window.webkitAudioContext)();
  analyser = audio.createAnalyser(); analyser.fftSize = 1024;
  audio.createMediaStreamSource(stream).connect(analyser);
}

async function listen() {
  const me = S;
  try { await mic(); } catch {
    S.mode = "type"; $("#live").classList.add("typing"); typing(true);
    return showError("Viva couldn't use your microphone, so you can type your answers instead. To speak, allow the microphone and start again.");
  }
  if (audio.state === "suspended") await audio.resume();
  const mime = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"].find(m => window.MediaRecorder?.isTypeSupported?.(m)) || "";
  const chunks = [];
  rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
  rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
  const stopped = new Promise(r => { rec.onstop = r; });
  discard = false;
  rec.start(250);
  const detector = new SilenceDetector({ silenceMs: window.VIVA_SILENCE_MS || 2600 });
  const began = performance.now(), buf = new Float32Array(analyser.fftSize);
  stage("listening", "Listening… 0:00");
  $("#done").disabled = false;
  const tick = () => {
    if (!rec || rec.state !== "recording") return;
    analyser.getFloatTimeDomainData(buf);
    const level = rms(buf), secs = (performance.now() - began) / 1000;
    orb.style.setProperty("--level", Math.min(1, level * 6).toFixed(3));
    $("#stage-text").textContent = `Listening… ${fmtTime(secs)}` + (!detector.heard && secs > 12 ? ". I can't hear you yet" : "");
    if (detector.push(level, performance.now()) === "stop" || secs > 180) return stopRecording();
    raf = requestAnimationFrame(tick);
  };
  raf = requestAnimationFrame(tick);
  await stopped;
  if (discard || S !== me) return;
  const blob = new Blob(chunks, { type: rec.mimeType || "audio/webm" });
  if (blob.size < 200) { addMsg("viva", "I didn't hear anything. Please answer again."); return listen(); }
  await transcribe(blob);
}

function stopRecording(drop = false) {
  cancelAnimationFrame(raf);
  orb.style.setProperty("--level", 0);
  $("#done").disabled = true;
  if (rec && rec.state === "recording") { discard = drop; rec.stop(); }
}

async function transcribe(blob) {
  const me = S;
  stage("thinking", "Transcribing…");
  const form = new FormData();
  form.append("file", blob, blob.type.includes("mp4") ? "answer.m4a" : "answer.webm");
  form.append("lang", S.lang);
  try {
    const r = await call("/api/transcribe", form);
    if (S !== me) return;
    if ((r.text || "").trim().split(/\s+/).filter(Boolean).length < 2) {
      addMsg("viva", "I didn't catch that. Please answer again.");
      return listen();
    }
    await answer(r.text.trim(), r.metrics);
  } catch (e) {
    showError(e.message, () => transcribe(blob));
    stage("idle", "Paused");
  }
}

// ================= controls =================
$("#start").addEventListener("click", start);
$("#send").addEventListener("click", () => {
  const text = $("#typed").value.trim();
  if (!text || !S) return;
  typing(false);
  answer(text, null);
});
$("#typed").addEventListener("keydown", e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $("#send").click(); });
$("#done").addEventListener("click", () => { if (speaking) hush(); else stopRecording(); });
$("#repeat").addEventListener("click", async () => {
  if (!S?.current) return;
  const wasListening = rec && rec.state === "recording";
  if (wasListening) stopRecording(true);
  await speak(S.current.say);
  if (wasListening) listen();
});
$("#mute").addEventListener("click", () => {
  muted = !muted; if (muted) hush();
  $("#mute").setAttribute("aria-pressed", String(muted));
  $("#mute span").textContent = muted ? "Unmute voice" : "Mute voice";
});
$("#end").addEventListener("click", () => {
  if (!S) return;
  if (S.turns.length) finish(); else reset();
});
$("#download").addEventListener("click", () => window.print());
$("#again").addEventListener("click", () => { reset(); $("#room").scrollIntoView({ behavior: reduce ? "auto" : "smooth" }); });

health(); loadRoles();
