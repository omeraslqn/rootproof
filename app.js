"use strict";
// All text from the server goes through textContent; nothing is ever parsed as HTML.

const $ = (id) => document.getElementById(id);
const REPLAY_MAX_WAIT = 900; // ms; recorded waits longer than this are shortened
const REPLAY_MIN_WAIT = 150;
const STAGES = {playbook: "Playbook: fixed experiments, no model", agent: "Agent: chooses its own experiments"};
const TAGS = {
  running: ["running", ""], present: ["problem there", "bad"], absent: ["problem gone", "good"],
  unclear: ["no answer", "warn"], turned_back: ["not run", "warn"], accepted: ["accepted", "good"],
  refused: ["refused", "bad"], error: ["error", "warn"], cut_off: ["cut off", "warn"],
};
const IDEA = {supported: ["supported", "good"], refuted: ["refuted", "bad"], open: ["not settled", ""]};

// A published copy of this page holds recordings only: no server, nothing to start.
const COPY = document.documentElement.hasAttribute("data-recordings-only");

const NO_VERDICT = "The gate has not decided anything yet. A verdict appears here only after it has.";

let overview = null;
let current = null;   // id of the run on the page
let view = null;      // its latest data
let shown = 0;        // how many steps a replay has revealed
let timer = null;
let replaying = false; // everything on the page comes from an earlier run
let follow = true;    // keep the newest step in view, until the reader opens details
let tab = "opening";  // opening, cases, kit or trap
let drawn = "";       // the verdict panel as last drawn, so typing is not lost

function el(tag, options = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(options)) {
    if (key === "text") node.textContent = value;
    else if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}

// The single file for a double click has the records of the static copy inside; see portable.py.
const inside = COPY && $("recorded-data");
const archive = inside && JSON.parse(inside.textContent);

async function api(path, body) {
  if (archive) {
    if (path === "api/overview") return archive.overview;
    const id = decodeURIComponent(path.replace("api/run?id=", ""));
    if (Object.hasOwn(archive.runs, id)) return archive.runs[id];
    throw new Error("There is no such recording.");
  }
  if (COPY) path = path.replace(/^api\/run\?id=(.*)$/, "data/runs/$1.json").replace(/^api\/overview$/, "data/overview.json");
  const options = body === undefined ? {} : {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)};
  let answer;
  try {
    answer = await fetch(path, options);
  } catch {
    throw new Error(COPY ? "This recording could not be loaded." : "The local server does not answer. Is it still running?");
  }
  if (COPY && !answer.ok) throw new Error("There is no such recording.");
  const data = await answer.json();
  if (!answer.ok) throw new Error(data.error);
  return data;
}

function when(iso) {
  return new Date(iso).toLocaleString("en-GB", {day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit"});
}

function tag([word, tone]) { return el("span", {class: `tag ${tone}`, text: word}); }

// --- left: the case -------------------------------------------------------------

async function loadOverview() {
  overview = await api("api/overview");
  const q = overview.quota;
  if (!COPY) {
    drawQuota(q);
    $("full-note").textContent = q.enough
      ? `Free Gemini tier; sets ${q.needed} requests aside`
      : `Not available now: needs ${q.needed} free requests, ${q.left} left today`;
    const full = document.querySelector("input[value=full]");
    full.disabled = !q.enough;
    if (!q.enough) document.querySelector("input[value=playbook]").checked = true;
  }
  if (!$("case").options.length) {
    for (const [group, label] of [["known", "Known cases: the playbook was written from these"], ["heldout", "New cases: first used in the December test"]]) {
      const box = el("optgroup", {label});
      for (const c of overview.cases.filter((c) => c.group === group))
        box.append(el("option", {value: c.id, text: c.title}));
      $("case").append(box);
    }
  }
  if (!COPY) drawTrap(overview.trap);
  showCase();
  buttons();
}

function drawQuota(q) {
  $("quota").textContent = `Free model requests today: ${q.used} used, ${q.held ? `${q.held} set aside, ` : ""}${q.left} left before our own stop at ${q.stop}`;
}

// The run on the page comes first, then what was chosen before, then the first run of the whole product or, if there
// is none, of the playbook, which the product runs first. Its result does not matter.
function pickRecording(runs, onPage, before) { return [onPage, before, ...["playbook, then agent", "playbook only"].map((arms) => runs.find((r) => r.arms === arms && !r.damaged)?.id)].find((id) => runs.some((r) => r.id === id)) || null; }

function showCase() {
  const c = overview.cases.find((c) => c.id === $("case").value);
  $("complaint").textContent = `\u201c${c.complaint}\u201d`;
  $("facts").replaceChildren(
    ...c.facts.map((f) => el("p", {text: `Also known from the customer: ${f}`})),
    el("p", {text: `Installed: Vikunja ${c.installed}. Newer: ${c.newer.join(", ")}.`}));
  $("code").textContent = `Case code: ${c.id.replace("case-", "")}. ${c.group === "known" ? "Known case: the playbook was written from these." : "New case: first used in the December test."}`;
  const runs = overview.recordings.filter((r) => r.case_id === c.id);
  const picked = pickRecording(runs, current, $("recording").value);
  $("recording").replaceChildren(...runs.map((r) =>
    el("option", {value: r.id, text: `${r.verdict}, ${when(r.started)}`})));
  $("recording").value = picked || runs.find((r) => !r.damaged)?.id || ""; // a damaged one only if a person chooses it
  showRecording();
}

function showRecording() {
  const r = overview.recordings.find((r) => r.id === $("recording").value);
  $("recording-note").textContent = r ? `${r.batch}, run ${r.repeat}: ${r.arms}.` : $("recording").length ? "Choose a recording." : "No recorded run of this case.";
  $("replay").disabled = !r;
}

function buttons() {
  if (COPY) return;
  const live = view && view.kind === "live" && view.busy;
  $("start").disabled = Boolean(overview.busy);
  $("start").textContent = overview.busy ? "A run is going" : "Investigate";
  $("trap-start").disabled = Boolean(overview.busy);
  $("trap-start").textContent = overview.busy ? "A run is going" : "Set the trap and investigate";
  $("stop").hidden = !(live && view.state === "running");
  $("stop").disabled = Boolean(view && view.stopping);
  $("stop").textContent = view && view.stopping ? "Stopping, copies are being removed" : "Stop this run";
}

function note(text, bad = false) {
  if (tab === "trap") { $("trap-problem").textContent = text; if (text) $("trap-problem").scrollIntoView({block: "nearest"}); return; }
  $("start-note").textContent = text;
  $("start-note").classList.toggle("problem", bad);
}

// --- left, on its own page: the trap ----------------------------------------------------

const TRAP = "-case-trap"; // how the names of such runs end
const REVEAL = {right: ["Right", "good"], wrong: ["Wrong", "bad"], not_proven: ["Not proven", "warn"]};

function drawTrap(t) {
  $("trap-complaint").textContent = `\u201c${t.complaint}\u201d`;
  $("trap-note").textContent = t.note;
  $("trap-address").textContent = t.address;
  $("trap-address-more").textContent = t.address_more;
  if (!$("trap-limit").options.length) {
    for (const n of t.limits) $("trap-limit").append(el("option", {value: String(n), text: String(n)}));
    $("trap-limit").value = "2";
    $("trap-tasks").value = t.tasks.join("\n");
    trapHelp();
  }
  $("trap-runs").hidden = !t.runs.length;
  $("trap-runs").firstElementChild.textContent = `Earlier traps: ${t.runs.length}`;
  $("trap-runs").lastElementChild.replaceChildren(...t.runs.map((r) => el("li", {},
    el("a", {href: `#${encodeURIComponent(r.id)}`, text: when(r.started)}), " ",
    r.outcome in REVEAL ? tag(REVEAL[r.outcome]) : tag([r.result, "warn"]))));
}

function trapHelp() {
  const limit = Number($("trap-limit").value), t = overview.trap;
  $("trap-help").textContent = `The first ${limit === 1 ? "task is a finished one" : `${limit} tasks are finished ones`}, the others are open. `
    + `At least ${2 * limit + 1} and at most ${t.most_tasks} names, up to ${t.longest_name} characters each.`;
}

function reveal() {
  const r = view.reveal;
  if (!r) return view.mode === "trap" ? el("p", {class: "note", text: "Now it is compared with what you hid."}) : null;
  const said = {
    right: `The verdict names the kind of cause you hid.`,
    wrong: `The verdict is ${view.outcome.name}, but ${r.expected} would have been right. The gate accepted a false claim.`,
    not_proven: `${r.expected} would have been right. The playbook could not prove it, so it named no cause.`,
  }[r.outcome];
  return el("div", {class: `reveal ${r.outcome}`}, el("p", {class: "name"}, `You chose ${r.hidden}. `, tag(REVEAL[r.outcome])),
    el("p", {text: said}),
    r.outcome === "right" && view.outcome.verdict === "MISCONFIGURATION" && !view.outcome.evidence.changes.length
      ? el("p", {text: "The accepted fix only moves finished tasks out of the column. It changes no setting."}) : null,
    el("p", {class: "note", text: `Limit ${r.limit}, ${r.tasks.length} tasks. Finished: ${r.tasks.slice(0, r.limit).join(", ")}. ${r.note}`}));
}

// --- middle: the steps -------------------------------------------------------------

function pairs(lines) {
  const list = el("dl", {class: "pairs"});
  for (const line of lines) {
    const value = el("dd", {}, line.text);
    if (line.badge) value.append(" ", tag(IDEA[line.badge] || [line.badge, ""]));
    if (line.words === "agent") value.append(" ", byAgent());
    list.append(el("dt", {text: line.label}), value);
  }
  return list;
}

function byAgent() { return el("span", {class: "by", text: "(agent's words)"}); }

function checks(list) {
  return el("ul", {class: "checks"}, ...list.map((c) => el("li", {class: c.passed ? "yes" : "no"},
    el("span", {class: "word", text: c.passed ? "passed" : "refused"}), el("span", {text: c.text}),
    c.detail ? el("small", {text: c.detail}) : null)));
}

function step(item) {
  const head = el("div", {class: "head"}, el("strong", {text: item.title}));
  if (TAGS[item.status] && item.kind !== "handover") {
    // On an untouched copy "gone" would be the wrong word.
    const unseen = item.status === "absent" && item.result === "The problem was not seen.";
    head.append(tag(unseen ? ["not seen", "warn"] : TAGS[item.status]));
  }
  const node = el("li", {class: item.kind, id: `step-${item.id}`}, head);
  if (item.result) node.append(el("p", {class: "outcome"}, item.result, item.words === "agent" ? " " : null, item.words === "agent" ? byAgent() : null));
  if (item.note) node.append(el("p", {class: "why", text: item.note}));
  const inside = [];
  if (item.at !== null) inside.push(el("p", {class: "by", text: `${item.at.toFixed(1)} s after the start`}));
  if (item.lines.length) inside.push(pairs(item.lines));
  if (item.checks && item.checks.length) inside.push(checks([...item.checks].sort((a, b) => a.passed - b.passed)));
  for (const r of item.raw) inside.push(el("div", {class: "by", text: r.label}), el("pre", {text: r.text}));
  if (item.kind !== "handover") node.append(el("details", {}, el("summary", {text: "Details"}), ...inside));
  return node;
}

function drawSteps(items, now) {
  const list = $("steps");
  const wanted = [];
  let stage = null;
  for (const item of items) {
    if (item.stage !== stage && STAGES[item.stage]) wanted.push({id: `stage-${item.stage}`, stage: STAGES[item.stage]});
    stage = item.stage;
    wanted.push(item);
  }
  let changed = false;
  wanted.forEach((item, n) => {
    const text = JSON.stringify(item), old = list.children[n];
    if (old && old.record === text) return;
    const node = item.kind ? step(item) : el("li", {class: "stage", id: item.id, text: item.stage});
    node.record = text;
    const details = old && old.querySelector("details");
    if (details && details.open && node.querySelector("details")) node.querySelector("details").open = true;
    if (old) old.replaceWith(node); else list.append(node);
    changed = true;
  });
  while (list.children.length > wanted.length) list.lastChild.remove();
  $("now").hidden = !now;
  if (now && $("now").textContent !== `Now: ${now}`) $("now").textContent = `Now: ${now}`;
  if (changed && follow && list.lastChild) keepInView(list.lastChild);
}

function keepInView(node) {
  const box = $("scroller");
  // The newest step, from its top if it is taller than the box.
  box.scrollTop += Math.min(node.getBoundingClientRect().bottom - box.getBoundingClientRect().bottom + 24,
                            node.getBoundingClientRect().top - box.getBoundingClientRect().top - 8);
}

// --- right: the verdict ----------------------------------------------------------------

// A heading that also says how far the part below it was tested.
function labelled(text, state) { return el("h3", {}, `${text} `, tag(state)); }

function evidence(e) {
  const share = (n, of, good) => el("td", {class: n === (good ? of : 0) ? "good" : "bad", text: `${n} of ${of}`});
  const table = el("table", {class: "measurements"},
    el("thead", {}, el("tr", {}, ...["Copies", "Problem there", "Goal reached", "Healthy examples still work"].map((t) => el("th", {scope: "col", text: t})))),
    el("tbody", {}, ...e.columns.map((c) => el("tr", {}, el("th", {scope: "row", text: c.name}),
      share(c.problem, c.copies, false), share(c.goal, c.copies, true), share(c.healthy, c.copies, true)))));
  const fields = (rows) => el("div", {class: "scroll-x"}, el("table", {},
    el("thead", {}, el("tr", {}, ...["Setting", "Before", "After"].map((t) => el("th", {scope: "col", text: t})))),
    el("tbody", {}, ...rows.map((c) => el("tr", {}, ...[c.what || c.field, c.old, c.new].map((t) => el("td", {class: c.what ? "" : "mono", text: t})))))));
  const parts = [
    el("h3", {text: "Before and after, measured by the gate"}), el("div", {class: "scroll-x"}, table),
    el("p", {class: "note", text: `${e.checks} checks passed. The gate used ${e.copies} fresh copies of its own, through the API, not in a browser.`}),
    labelled("The fix that was tested", ["shown by experiment", "good"]), el("ul", {class: "plain-list"}, ...e.fix.map((t) => el("li", {text: t}))),
    e.changes.length ? fields(e.changes) : null,
    el("p", {class: "note", text: e.lasting}),
    labelled("The other explanation we tested", e.rival_result),
    el("p", {}, e.rival, el("span", {class: "by", text: ` Its fix: ${e.rival_fix.join("; ")}.`})), el("p", {text: e.rival_outcome})];
  const record = el("details", {}, el("summary", {text: "Details: raw measurements"}));
  if (e.changes.length) record.append(el("p", {class: "mono", text: e.changes.map((c) => c.field).join(", ")}));
  if (e.listings.length) record.append(fields(e.listings));
  for (const [label, text] of [["Untouched copy 1", e.before], ["Fixed copy 1", e.after]])
    if (text) record.append(el("div", {class: "by", text: label}), el("pre", {text}));
  parts.push(record);
  return parts.filter(Boolean);
}

function openQuestion(o) {
  const parts = [el("h3", {text: "What the next person can build on"})];
  parts.push(el("p", {text: `${o.experiments} ${o.experiments === 1 ? "experiment" : "experiments"} ran on copies. ` + (o.withdrew
    ? "In the end the investigation itself reported that it had no proof." : "The gate accepted none of the claims.")}));
  if (o.ideas.length) {
    const box = el("details", {}, el("summary", {text: `Ideas that were considered: ${o.ideas.length}`}),
      el("ul", {class: "plain-list"}, ...o.ideas.map((i) => el("li", {}, tag(IDEA[i.status] || [i.status, ""]), ` ${i.verdict}: ${i.text}`))),
      el("p", {class: "note", text: "Supported or refuted by the investigator's own check only. The gate confirmed none of these ideas."}));
    box.open = o.ideas.length <= 4;
    parts.push(box);
  }
  if (o.refusals.length) parts.push(el("h3", {text: "Why the gate refused"}),
    el("ul", {class: "plain-list"}, ...o.refusals.map((t) => el("li", {text: t}))));
  return parts;
}

function approval() {
  if (view.approval) return el("p", {class: "done", text: `Approved by ${view.approval.approved_by}, ${when(view.approval.at)}. Recorded on this computer only. Nothing was sent.`});
  const name = el("input", {type: "text", id: "approver", maxlength: "80", autocomplete: "off", required: ""});
  const problem = el("p", {class: "note problem", role: "alert"});
  return el("form", {class: "approve", onsubmit: async (event) => {
    event.preventDefault();
    const id = current;
    try {
      const entry = await api("api/approve", {run: id, approved_by: name.value, reply_sha256: view.outcome.reply_sha256});
      if (id !== current) return;
      view.approval = entry;
      drawVerdict();
      document.querySelector(".done").setAttribute("tabindex", "-1");
      document.querySelector(".done").focus();
    } catch (error) { problem.textContent = error.message; }
  }}, el("label", {for: "approver", text: "Your name"}), name,
    el("button", {class: "primary", text: replaying ? "Approve reply (recorded run)" : "Approve reply"}),
    el("p", {class: "note", text: "Approval is only written to a file on this computer. RootProof sends nothing."}), problem);
}

// The text stands on the page as it is: no markup in it is read, and nothing is sent.
function issueDraft(text) {
  const body = el("pre", {class: "draft", tabindex: "0", "aria-label": "Text of the draft", text}), said = el("span", {class: "copied", role: "status"});
  const copy = el("button", {type: "button", text: "Copy", onclick: async () => {
    try {
      await navigator.clipboard.writeText(text);
      said.textContent = "Copied";
      setTimeout(() => { said.textContent = ""; }, 2000);
    } catch {
      getSelection().selectAllChildren(body);
      said.textContent = "Not copied. The text is selected: press Cmd+C.";
    }
  }});
  return el("details", {class: "issue"}, el("summary", {text: "Draft for the maintainers"}),
    el("p", {class: "note", text: "Written by code from this run's record. This is a draft, and nothing is sent. Check it and look for duplicates before filing."}),
    copy, said, body);
}

function trace(t) {
  if (!t) return el("p", {class: "note", text: view.outcome.by === "playbook" ? "No trace: no model was used." : "No trace is recorded for this run."});
  const place = t.target === "cloud" ? "Future AGI Cloud" : "a local Future AGI install";
  const state = t.confirmed ? `Read back from ${place} on ${when(t.checked_at)}: all ${t.spans} spans were there.`
    : t.accepted === null ? `It is not known whether ${place} received it.`
    : t.accepted === 0 ? `Not delivered: ${place} accepted none of the ${t.spans} spans. A copy is in the run's folder on this computer.`
    : t.accepted < t.spans ? `Delivered only in part: ${place} accepted ${t.accepted} of ${t.spans} spans.`
    : `Sent: ${place} accepted all ${t.spans} spans. ${t.checked ? "They could not be read back yet." : "Not read back yet."}`;
  return el("div", {}, t.id ? el("p", {class: "mono", text: t.id}) : null, el("p", {class: "note", text: `${state}${t.confirmed && t.target === "cloud" && !COPY ? " The free plan deletes traces after 14 days." : ""}`}));
}

function drawVerdict() {
  const o = view.outcome, box = $("verdict");
  const text = JSON.stringify([current, view.kind, o, view.trace, view.approval, view.note, view.usage, view.reveal, view.issue_draft]);
  if (text === drawn) return;
  const typed = $("approver") ? $("approver").value : "", focused = document.activeElement === $("approver");
  drawn = text;
  if (o.kind === "no_result") {
    box.replaceChildren(el("div", {class: "result"}, replaying ? tag(["recording", "warn"]) : null, el("p", {class: "name", text: o.name}),
      el("p", {text: o.text}), o.detail ? el("details", {}, el("summary", {text: "Details"}), el("p", {class: "mono", text: o.detail})) : null));
    return;
  }
  const u = view.usage, parts = [];
  const facts = [`${u.experiments} experiments`, `${u.gate_copies} gate copies`, `${u.model_calls} model calls`];
  if (u.tokens) facts.push(`${u.tokens.toLocaleString("en-GB")} tokens`);
  parts.push(el("div", {class: `result ${o.verdict}`},
    replaying ? tag(["recording", "warn"]) : null,
    el("p", {class: "name", text: o.name}), el("p", {text: o.meaning}),
    el("p", {class: "note", text: `${o.verdict === "NOT_PROVEN" ? "Last investigated" : "Proposed"} by the ${o.by}${o.verdict === "NOT_PROVEN" ? "" : ", accepted by the code gate"}. ${facts.join(", ")}, ${u.seconds} s.`}),
    o.limit ? el("p", {class: "note", text: o.limit}) : null));
  parts.push(reveal());
  if (o.evidence) {
    parts.push(...evidence(o.evidence));
    parts.push(labelled(`Explanation by the ${o.by}`, ["not proven", "warn"]), el("p", {text: o.evidence.explanation}),
      el("p", {class: "note", text: "The gate tested the verdict and the fix, not this wording. It can be incomplete or wrong."}));
  }
  if (o.open) parts.push(...openQuestion(o.open));
  parts.push(el("h3", {text: "Reply to the customer, written by code"}), replaying ? el("p", {class: "note", text: "Shown as it was recorded with this run. Newer runs may word it differently."}) : null,
    o.reply?.includes("(the new value is in the record of the reviewer)") ? el("p", {class: "note older", text: "An earlier version of the reply text wrote this and left out the new value. The change itself is shown in the steps."}) : null,
    el("pre", {class: "reply", text: o.reply}), COPY || view.mode === "trap" ? null : approval());
  if (view.issue_draft) parts.push(issueDraft(view.issue_draft));
  parts.push(el("h3", {text: "Trace on Future AGI"}), trace(view.trace));
  $("path").replaceChildren(...o.path.map((t) => el("li", {text: t})));
  const arrived = $("path").hidden;
  $("path").hidden = false;
  box.replaceChildren(...parts.filter(Boolean));
  if (arrived) { // a new verdict is read from its start
    $("verdict-panel").scrollTop = 0;
    if (getComputedStyle($("verdict-panel")).overflowY !== "auto") $("verdict-panel").scrollIntoView({block: "start"});
  }
  if (typed && $("approver")) { $("approver").value = typed; if (focused) $("approver").focus(); }
}

function noVerdict(text) {
  drawn = "";
  $("verdict").replaceChildren(el("p", {class: "empty", text}));
}

// --- showing a run ------------------------------------------------------------------------

async function open(id, byHand = false) {
  clearTimeout(timer);
  current = id; view = null; shown = 0; replaying = false; follow = true;
  $("steps").replaceChildren();
  $("banner").hidden = true;
  $("now").hidden = true;
  $("path").hidden = true;
  noVerdict(NO_VERDICT);
  history.replaceState(null, "", `#${encodeURIComponent(id)}`);
  note("");
  // On a small screen the steps are below the form.
  if (byHand && getComputedStyle($("steps-panel")).overflow !== "hidden") $("steps-panel").scrollIntoView({block: "start"});
  const origin = document.activeElement;
  let moved = false; // by the reader, while the record was loading
  const watch = new AbortController();
  for (const kind of ["wheel", "touchmove", "keydown", "pointerdown"]) addEventListener(kind, () => { moved = true; }, {passive: true, signal: watch.signal});
  await poll(id);
  watch.abort();
  if (byHand && current === id && replaying && document.activeElement === origin) {
    const skip = $("banner").querySelector("button");
    if (skip && !skip.hidden) {
      skip.focus({preventScroll: true});
      // The page is long enough only now.
      if (!moved && getComputedStyle($("steps-panel")).overflow !== "hidden") $("steps-panel").scrollIntoView();
    }
  }
}

async function poll(id) {
  let data;
  try {
    data = await api(`api/run?id=${encodeURIComponent(id)}`);
  } catch (error) {
    if (id !== current) return;
    $("state").textContent = error.message;
    if (view) timer = setTimeout(() => poll(id), 2000);
    return;
  }
  if (id !== current) return;
  const first = view === null;
  view = data;
  if (first && view.mode !== "trap" && $("case").value !== view.case_id) { $("case").value = view.case_id; showCase(); }
  const chosen = overview.recordings.some((r) => r.id === id);
  if (first && chosen) { $("recording").value = id; showRecording(); }
  if (view.kind === "recording" || (first && !view.busy)) return replay(id);
  drawSteps(view.items, view.state === "running" ? view.now || "Preparing the installation to copy from" : null);
  drawQuota(view.quota);
  $("state").textContent = view.state === "running"
    ? (view.items.length ? `Running now, live. ${view.items.length} ${view.items.length === 1 ? "step" : "steps"} so far.` : "Starting: preparing the installation to copy from.")
    : view.state === "finished" ? `Finished.${view.note ? ` ${view.note}` : ""}${view.busy ? " Checking the trace." : ""}`
    : view.state === "stopped" ? "Stopped. This run was not finished." : view.outcome.name === "Not started" ? "The run did not begin." : "The run broke off.";
  if (view.outcome) drawVerdict();
  buttons();
  if (view.busy) timer = setTimeout(() => poll(id), 600);
  else loadOverview().catch((error) => note(error.message, true));
}

function replay(id) {
  replaying = true;
  const live = view.kind === "live";
  const skip = el("button", {type: "button", text: "Show all steps now", onclick: () => { clearTimeout(timer); shown = view.items.length; frame(); }});
  $("banner").replaceChildren(el("strong", {text: "Recording of a real run. "}),
    `This run took place on ${when(view.started)}${live ? ", started from this page" : ""}. Nothing is being run now, and waiting times are shortened. `, skip);
  $("banner").hidden = false;
  shown = 0;
  buttons();
  frame();

  function frame() {
    if (id !== current) return;
    const total = view.items.length;
    drawSteps(view.items.slice(0, shown), shown < total && shown ? view.items[shown - 1].title : null);
    if (shown >= total) {
      const returnFocus = document.activeElement === skip;
      skip.hidden = true;
      $("state").textContent = view.outcome.name === "Record damaged" && !total ? "No steps are shown." : `Recording shown in full: ${total} steps.${view.note ? ` ${view.note}` : ""}`;
      drawVerdict();
      if (returnFocus) $("verdict-title").focus({preventScroll: true});
      return;
    }
    $("state").textContent = `Replaying step ${shown} of ${total}.`;
    const before = view.items[shown - 1], next = view.items[shown];
    const gap = before && before.stage === next.stage && next.at !== null ? (next.at - before.at) * 1000 : REPLAY_MAX_WAIT;
    shown += 1;
    timer = setTimeout(frame, Math.min(REPLAY_MAX_WAIT, Math.max(REPLAY_MIN_WAIT, gap)));
  }
}

$("scroller").addEventListener("toggle", (event) => { if (event.target.open) follow = false; }, true);
$("case").addEventListener("change", showCase);
$("recording").addEventListener("change", showRecording);
if (!COPY) $("start-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  note("");
  $("start").disabled = true;
  try {
    const mode = document.querySelector("input[name=mode]:checked").value;
    const {id} = await api("api/start", {case_id: $("case").value, mode});
    overview.busy = id;
    await open(id, true);
  } catch (error) { note(error.message, true); await loadOverview().catch(() => {}); }
});
if (!COPY) $("trap-limit").addEventListener("change", trapHelp);
if (!COPY) $("trap-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  note("");
  $("trap-start").disabled = true;
  try {
    const {id} = await api("api/trap", {
      cause: document.querySelector("input[name=cause]:checked").value, limit: Number($("trap-limit").value),
      tasks: $("trap-tasks").value.split("\n").filter((line) => line.trim())});
    overview.busy = id;
    await open(id, true);
  } catch (error) { note(error.message, true); await loadOverview().catch(() => {}); }
});
if (!COPY) $("stop").addEventListener("click", async () => {
  $("stop").disabled = true;
  try { await api("api/stop", {}); }
  catch (error) { note(error.message, true); }
});
$("replay-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (!$("recording").value) return;
  history.pushState(null, "", `#${encodeURIComponent($("recording").value)}`); // so that "back" works
  open($("recording").value, true);
});

// --- first screen: one complaint, two installations -------------------------------------------

function sentence(text) { return text[0].toUpperCase() + text.slice(1) + "."; }

function copies(m) { return `${m.gone} of ${m.copies} copies`; }

function board(side) {
  const most = 2;
  const column = (c) => {
    const hidden = c.asked && side.shown === 0;
    const cards = c.cards.slice(0, most).map((t) => el("li", {class: hidden ? "unseen" : ""}, t.title,
      hidden ? el("small", {text: t.finished ? "finished, not shown" : "not shown"}) : null));
    if (c.cards.length > most) cards.push(el("li", {class: "more", text: `and ${c.cards.length - most} more`}));
    if (!cards.length) cards.push(el("li", {class: "more", text: "empty"}));
    return el("div", {class: c.asked ? "column asked" : "column"},
      el("p", {}, c.name, c.limit ? el("small", {text: `limit ${c.limit}`}) : null), el("ul", {}, ...cards));
  };
  return el("figure", {}, el("div", {class: "board"}, ...side.board.map(column)),
    el("figcaption", {text: "Drawing made from the recorded data, not a screenshot."}));
}

function installation(side, letter) {
  // What is going on, in plain words, before the name of the verdict.
  const plain = side.stored
    ? `${side.stored} finished tasks still count towards the limit of ${side.limit}. A workflow or setup matter, not a fault that an update removes.`
    : "The column really is empty, yet the application refuses a new task. A fault that the update removes.";
  return el("section", {class: `side ${side.verdict}`, "aria-label": `Installation ${letter}`},
    el("p", {class: "which", text: `Installation ${letter} \u00b7 Playbook only`}),
    el("p", {class: "plain", text: plain}),
    el("h3", {text: side.name}), el("p", {class: "gloss", text: side.meaning}),
    board(side),
    el("p", {class: "update"}, "Update alone: ", tag(side.update.gone === side.update.copies ? ["problem gone", "good"] : ["problem still there", "bad"]),
      ` ${side.update.gone ? `on ${copies(side.update)}` : `on all ${side.update.copies} copies`}`),
    el("p", {}, el("strong", {text: "Accepted fix: "}), side.fix.map(sentence).join(" "),
      side.verdict === "MISCONFIGURATION" && !side.settings_changed ? " That makes room in the column; it changes no setting." : ""),
    el("a", {class: "button", href: `#${encodeURIComponent(side.run)}`, "aria-label": `Watch this run: recording of installation ${letter}`, text: "Watch this run"}));
}

function drawOpening() {
  const o = overview.opening;
  if (!o) return;
  const [a, b] = o.sides, r = o.refused, helped = o.agent;
  $("opening").replaceChildren(
    el("p", {class: "lead", text: "The same complaint about two installations of Vikunja, a task board. The playbook, fixed experiments without a model, looked into both:"}),
    el("h2", {class: "said", text: `\u201c${o.complaint}\u201d`}),
    el("div", {class: "sides"}, installation(a, "A"), installation(b, "B")),
    el("p", {class: "difference"}, el("strong", {text: "What tells them apart: "}),
      `updating alone removes the problem in A (${copies(a.update)}), but not in B (${copies(b.update)}).`),
    el("div", {class: "sides links"}, el("section", {class: "tempting", "aria-labelledby": "tempting-title"},
      el("h3", {id: "tempting-title", text: "The tempting wrong fix"}),
      el("p", {}, `In a separate run for A, a model worked alone, without the playbook. It proposed to set the limit from ${r.limit} to ${r.new_limit}. The message went away on ${copies(r)}. `,
        el("strong", {text: "The gate refused it: "}),
        `the limit no longer worked, and the column took ${r.held} tasks. That run ended as ${r.verdict}. `,
        el("a", {href: `#${encodeURIComponent(r.run)}`, text: "Watch that recorded run"}))),
    el("section", {class: "helped", "aria-labelledby": "helped-title"},
      el("h3", {id: "helped-title", text: "Where the agent helps"}),
      el("p", {}, "In another case, tasks were missing from a filter and the playbook had no proof. The agent took over, tried one filter option on a copy, and ",
        el("strong", {text: "the gate accepted its answer. "}), "A model without experiments solved this case too. ",
        el("a", {href: `#${encodeURIComponent(helped.run)}`, text: "Watch the recorded agent run"})),
      COPY ? null : el("p", {}, "Live tries run on your own Mac with the fixed playbook: you set the trap, and it looks for the cause."))),
    overview.kit ? el("p", {class: "yours"}, el("strong", {text: "Have an agent of your own? "}),
      "The same gate can score it, as an Agent Learning Kit environment. ", el("a", {href: "#kit", text: "Test your agent"})) : null,
    el("p", {class: "solved"}, el("strong", {text: "Both solved by the playbook: "}),
      `fixed experiments, no model, right in ${a.playbook.right} of ${a.playbook.runs} runs for A and ${b.playbook.right} of ${b.playbook.runs} for B. It was written from known cases, these two among them. `,
      `The model stage alone solved A in ${a.agent.right} of ${a.agent.runs} runs and B in ${b.agent.right} of ${b.agent.runs}; ${a.agent.right + a.agent.not_proven === a.agent.runs && b.agent.right + b.agent.not_proven === b.agent.runs ? "its other runs ended as Not proven." : "its other runs ended otherwise."}`),
    el("p", {class: "note", text: "Recordings of real runs of 23 December 2026 (the agent\u2019s run: 26 December 2026), on throwaway copies of Vikunja, a task board. All data is synthetic."}));
}

// The environment for other people's agents: three recorded sample agents, the table of all, and how to connect one.
function kitStep(step) {
  const state = step.kind === "experiment" ? (step.symptom ? "present" : "absent") : step.kind === "proposal" ? (step.accepted ? "accepted" : "refused") : null;
  return el("li", {}, el("span", {text: `${step.text} `}), state && tag(TAGS[state]));
}

function drawKit() {
  const k = overview.kit;
  if (!k) return;
  const {actions, experiments, proposals} = k.limits, m = k.model;
  $("kit").replaceChildren(
    el("div", {class: "intro"}, el("h2", {text: "Test your own agent"}),
      el("p", {}, "Three of our cases and the code gate also run as an Agent Learning Kit environment (Future AGI). ",
        el("strong", {text: "The reward comes from code, not from the agent\u2019s word."}))),
    el("div", {class: "gets"}, el("section", {"aria-labelledby": "gets-title"},
      el("h3", {id: "gets-title", text: "Your agent gets"}),
      el("ul", {},
        el("li", {}, el("strong", {text: "A complaint: "}), `\u201c${k.complaint}\u201d`),
        el("li", {}, el("strong", {text: "Throwaway copies "}), `of the installation. At most ${actions} actions, ${experiments} experiments, ${proposals} answers.`),
        el("li", {}, el("strong", {text: "Five tools: "}), ...k.tools.flatMap((t, n) => [n ? ", " : "", el("span", {class: "mono", text: t.name}), ` (${t.text})`]), "."))),
      el("section", {"aria-labelledby": "connect-title"},
        el("h3", {id: "connect-title", text: "Connect yours"}),
        el("p", {}, "After the setup, on an Apple silicon Mac. ", el("a", {href: k.link, rel: "noreferrer", text: "Setup and message format (GitHub)"})),
        el("pre", {text: k.command}))),
    el("h3", {text: `Three recorded agents on this task (${k.task}, round ${k.round}, ${k.date})`}),
    el("div", {class: "agents"}, ...k.agents.map((a) => el("section", {class: `agent ${a.reward ? "won" : "lost"}`, "aria-label": a.title},
      el("div", {class: "top"}, el("h3", {text: a.title}), el("p", {class: "reward"}, "Reward ", el("strong", {text: a.reward}))),
      el("p", {class: "reason", text: a.why}),
      el("ol", {}, ...a.steps.map(kitStep))))),
    el("div", {class: "below"},
      el("section", {"aria-labelledby": "all-title"},
        el("h3", {id: "all-title", text: "All twelve sample agents: rounds solved, of 3"}),
        el("table", {},
          el("thead", {}, el("tr", {}, el("th", {text: "Agent"}), ...k.levels.map((l) => el("th", {text: l[0].toUpperCase() + l.slice(1)})))),
          el("tbody", {}, ...k.table.map((r) => el("tr", {}, el("th", {text: r.name}), ...r.solved.map((n) => el("td", {class: n ? "good" : "", text: n})))))),
        el("p", {class: "note"}, `${k.runs === 2 ? "Two" : k.runs} counted runs, the same table each time. Record: `, el("span", {class: "mono", text: k.record}))),
      el("section", {"aria-labelledby": "limits-title"},
        el("h3", {id: "limits-title", text: "What this does not show"}),
        el("ul", {class: "plain-list"},
          el("li", {text: "All twelve are our own scripts, without a model. We wrote \u201cInvestigates\u201d knowing these three problems."}),
          el("li", {text: `A real model, ${m.name}, was tried twice, once per version: ${m.passed} of ${m.tasks} tasks each time, ${m.full_rounds || "no"} full round. ${m.not_measured} task could not be measured. It gave ${m.wrong} wrong verdicts; none was accepted.`}),
          el("li", {text: "It is not a measure of how often RootProof or an agent is right."})))));
}

function show(name) {
  tab = name;
  $("opening").hidden = name !== "opening";
  $("kit").hidden = name !== "kit";
  $("cases").hidden = name === "opening" || name === "kit";
  $("case-panel").hidden = name === "trap";
  if (!COPY) $("trap-panel").hidden = name !== "trap";
  for (const link of document.querySelectorAll("#views a"))
    if (link.dataset.view === name) link.setAttribute("aria-current", "page"); else link.removeAttribute("aria-current");
}

function isTrap(id) { return !COPY && (id === "trap" || Boolean(id) && id.endsWith(TRAP)); }

function clear() {
  clearTimeout(timer);
  current = null; view = null;
  for (const id of ["banner", "now", "path"]) $(id).hidden = true;
  $("steps").replaceChildren();
  $("state").textContent = COPY ? "Choose a recorded run and replay it." : "Nothing is shown yet.";
  noVerdict(COPY ? "The recorded verdict appears here." : NO_VERDICT);
  buttons();
}

function route(byHand = false) {
  let id;
  try { id = decodeURIComponent(location.hash.slice(1)); } catch { id = "cases"; } // a broken address
  const page = !id && overview.opening ? "opening" : id === "kit" && overview.kit ? "kit" : isTrap(id) ? "trap" : "cases";
  show(page);
  window.scrollTo(0, 0);
  if (byHand) $(page === "trap" ? "cases" : page).focus({preventScroll: true}); // the link that was followed may be hidden now
  if (page === "opening" || page === "kit") return;
  if (["", "cases", "kit", "trap"].includes(id)) {
    // A run of the other page does not belong here; one that is going on this page does.
    if (current && isTrap(current) !== (page === "trap")) clear();
    if (!current && overview.busy && isTrap(overview.busy) === (page === "trap")) open(overview.busy, byHand);
  } else if (id !== current) open(id, byHand);
}

window.addEventListener("hashchange", () => { if (overview) route(true); });
loadOverview().then(() => {
  drawOpening();
  drawKit();
  if (!overview.kit) document.querySelector("[data-view=kit]").hidden = true;
  if (!overview.opening) document.querySelector("[data-view=opening]").hidden = true;
  if (!location.hash && overview.busy) history.replaceState(null, "", `#${encodeURIComponent(overview.busy)}`);
  clear();
  route();
}).catch((error) => { show("cases"); note(error.message, true); });
