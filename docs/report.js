// Builds the end-of-interview report. Everything the AI wrote is escaped: it is shown as text, never as HTML.
import { esc } from "./lib.js";

const SKILLS = { relevance: "Relevance", depth: "Depth", structure: "Structure", clarity: "Clarity" };
const PACE = { slow: "a little slow", steady: "a steady pace", fast: "a little fast" };

function delivery(d) {
  if (!d || !d.wpm) return `<p class="muted">You typed your answers, so there's no speaking data this time.</p>`;
  return `<div class="stats">
    <div><b>${d.wpm}</b><span>words a minute, ${esc(PACE[d.pace] || d.pace)}</span></div>
    <div><b>${d.fillers}</b><span>filler words${d.fillers_per_min != null ? `, ${d.fillers_per_min} a minute` : ""}</span></div>
    <div><b>${d.longest_pause}s</b><span>longest pause</span></div></div>`;
}

const list = (title, items, cls) => items && items.length
  ? `<div class="${cls}"><h4>${title}</h4><ul>${items.map(i => `<li>${esc(i)}</li>`).join("")}</ul></div>` : "";

function answerCard(item, n) {
  const r = item.result || {};
  const scores = Object.entries(SKILLS).map(([k, label]) => `<span class="pill">${label} <b>${r.scores?.[k] ?? 0}</b>/5</span>`).join("");
  return `<details class="answer-card"${n === 0 ? " open" : ""}>
    <summary><span class="qn">Question ${n + 1}</span><span class="qt">${esc(item.question)}</span><span class="qs">${r.overall ?? 0}</span></summary>
    <div class="pills">${scores}</div>
    <p>${esc(r.feedback)}</p>
    ${list("Covered", r.covered, "covered")}${list("Missed", r.missed, "missed")}
    ${r.better ? `<div class="better"><h4>A stronger answer</h4><p>${esc(r.better)}</p></div>` : ""}
  </details>`;
}

export function reportHTML(rep, items) {
  const bars = Object.entries(SKILLS).map(([k, label]) => {
    const v = rep.skills?.[k] ?? 0;
    return `<div class="bar-row"><span>${label}</span><i style="--v:${(v / 5).toFixed(3)}"></i><b>${v}</b></div>`;
  }).join("");
  return `<div class="report-top">
      <div class="ring" style="--p:${rep.overall}"><b>${rep.overall}</b><span>out of 100</span></div>
      <div class="verdict"><h3>${esc(rep.verdict)}</h3><p>${esc(rep.summary)}</p></div>
    </div>
    <div class="report-grid">
      <div class="panel"><h4>Skills</h4>${bars}</div>
      <div class="panel"><h4>Delivery</h4>${delivery(rep.delivery)}</div>
    </div>
    <div class="report-grid">${list("Strengths", rep.strengths, "panel")}${list("Work on next", rep.improve, "panel")}</div>
    <h4 class="answers-title">Your answers</h4>
    ${items.map(answerCard).join("")}`;
}
