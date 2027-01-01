// The inbox (Office › Inbox, and its card on Home): messages from the staff, the board, other clubs and your agent,
// in the manner of Brasfoot's messages and EA FC's career inbox. Messages that ask for a decision (a bid, a loan
// offer, a buy option, a job offer, a vacancy at a club you follow) carry their buttons here; advancing the calendar
// stops on the day a new one arrives (fm/messages.py).

const MSG_CATS = [["", "All"], ["action", "Needs a decision"], ["transfers", "Transfers"], ["medical", "Medical"], ["squad", "Squad"],
  ["jobs", "Jobs"], ["board", "Board"], ["competitions", "Competitions"], ["international", "International"],
  ["scouting", "Scouting"], ["academy", "Academy"], ["finance", "Finance"], ["club", "Club"], ["history", "History"]];
const MSG_ICON = { transfers: ic("sub"), medical: ic("injury"), squad: ic("people"), jobs: ic("briefcase"), board: ic("board"), competitions: ic("trophy"), international: ic("globe"),
  scouting: ic("scout"), academy: ic("sprout"), finance: ic("coin"), club: ic("stadium"), history: ic("book") };
let MSG_FILTER = "", MSG_OPEN = null;

const msgDate = d => dShort(d) + " " + d.slice(0, 4);
// The server shortens generated subjects in English. Recover the source for old messages too.
function msgSummary(m) {
  if (!m.subject?.endsWith("…") || !m.text?.startsWith(m.subject.slice(0, -1))) return esc(m.subject);
  const colon = m.text.indexOf(":");
  const source = colon > 0 && colon < 60 ? m.text.slice(0, colon) : m.text;
  return `<span data-ctx="inbox-summary">${esc(source)}</span>`;
}
const msgLine = (m, sel) => `<button class="msg-row ${m.read ? "" : "unread"} ${sel ? "on" : ""}" data-m="${m.id}">
    <span class="msg-i">${MSG_ICON[m.cat] || ic("dot")}</span>
    <span class="msg-sub"><b>${msgSummary(m)}</b><small>${esc(m.sender)}${m.open ? ' · <span class="msg-act">needs a decision</span>' : ""}</small></span>
    <time>${dShort(m.date)}</time></button>`;

// messages that lead somewhere, without waiting for a decision
const MSG_GO = { draw: ["Watch the draw", a => drawShow(a.ref)], totw: ["See the team", a => { markTab("roundup"); TAB = "roundup"; return viewRoundup(a.ref); }],
  cups: ["Choose who plays the cups", () => show("calendar")],
  u20nat: ["U20 national teams", () => { U20_SUB = "nations"; show("u20"); }] };
function msgActions(m) {
  if (!m.action || m.action.kind === "talks") return "";
  if (MSG_GO[m.action.kind]) return `<div class="msg-btns"><button class="primary" data-x="go">${MSG_GO[m.action.kind][0]}</button></div>`;
  if (!m.open) return `<p class="muted small">${["vacancy", "job_offer", "nat_offer"].includes(m.action.kind) ? "This job is no longer open to you." : m.action.kind === "room" ? "You have dealt with this." : m.action.kind === "deadline" ? "That day is over." : m.action.kind === "nat_squad" ? "The squad has been called up." : "This offer has been dealt with or has expired."}</p>`;
  const k = m.action.kind, o = m.offer || {};
  if (k === "bid") return `${o.extras_text ? `<p class="small"><span>Plus:</span> <span>${esc(o.extras_text)}</span></p>` : ""}<div class="msg-btns"><button class="primary" data-x="accept">Accept ${money(o.fee)}</button>
      ${o.round ? "" : `<button data-x="counter">Counter-offer…</button>`}<button data-x="reject">Turn down</button></div>`;
  if (k === "loan") return `<div class="msg-btns"><button class="primary" data-x="accept">Accept the loan</button>
      <button data-x="counter">Counter-offer…</button>${o.option ? `<button data-x="loan-only">A loan only, no ${o.obligation ? "obligation" : "option"} to buy</button>` : ""}<button data-x="reject">Turn down</button></div>`;
  if (k === "option") return `<div class="msg-btns"><button class="primary" data-x="accept">Buy him for ${money(o.fee)}</button><button data-x="reject">Let him go back</button></div>`;
  if (k === "room") return `<div class="msg-btns">${(m.choices || []).map(x => caseBtn(m.action.ref, x)).join("")}</div>`;
  if (k === "deadline") return `<div class="msg-btns"><button class="primary" data-x="deadline">Follow the last day</button><button data-x="deadline-skip">Let it go by</button></div>`;
  if (k === "job_offer") return `<div class="msg-btns"><button class="primary" data-x="job-accept">Accept the job</button><button data-x="job-decline">Decline</button></div>`;
  if (k === "vacancy") return `<div class="msg-btns"><button class="primary" data-x="job-apply">Apply for the job</button></div>`;
  if (k === "nat_offer") return `<div class="msg-btns"><button class="primary" data-x="nat-accept">Accept the job</button><button data-x="nat-decline">Decline</button></div>`;
  if (k === "nat_squad") return `<div class="msg-btns"><button class="primary" data-x="nat-squad">Pick the squad</button></div>`;
  return "";
}

async function msgAct(m, x) {
  const a = m.action, o = m.offer || {};
  let r;
  if (x === "job-accept") {
    r = await api("/api/jobs/accept", { club: a.ref }); LU = null; SQUAD_CACHE = null; MSG_OPEN = null;
    toast(r.msg); TAB = "club"; return refresh();
  }
  if (x === "go") { MSG_OPEN = null; return MSG_GO[a.kind][1](a); }
  if (x === "deadline") { MSG_OPEN = null; return viewDeadline(); }
  if (x === "deadline-skip") { await busy("The last hours…", () => api("/api/deadline/finish", {})); return refresh(); }
  if (x === "nat-squad") { MSG_OPEN = null; return show("natcall"); }
  if (x === "nat-accept") r = await api("/api/natjob/accept", { team: a.ref });
  else if (x === "nat-decline") r = await api("/api/natjob/decline", { team: a.ref });
  else if (x === "job-decline") r = await api("/api/jobs/decline", { club: a.ref });
  else if (x === "job-apply") r = await api("/api/jobs/apply", { club: a.ref });
  else {
    let more = {};
    if (x === "counter") { more = await counterBox({ ...o, kind: a.kind, club: m.club && m.club.id }); if (!more) return; }
    if (x === "loan-only") more = { amount: o.share, loan_only: true };
    r = await api("/api/inbox", { id: a.ref, action: x === "loan-only" ? "counter" : x, ...more });
  }
  if (r && r.msg) toast(r.msg);
  await refresh();
}

async function viewInbox(openId) {
  const d = await api("/api/messages");
  if (openId != null) MSG_OPEN = +openId;
  const list = d.messages.filter(m => !MSG_FILTER || (MSG_FILTER === "action" ? m.open : m.cat === MSG_FILTER));
  let cur = list.find(m => m.id === MSG_OPEN) || d.messages.find(m => m.id === MSG_OPEN) || null;
  if (!cur && list.length && window.innerWidth > 760) cur = list.find(m => m.open) || list[0];
  if (cur && !cur.read) { cur.read = true; d.unread--; api("/api/messages/read", { ids: [cur.id] }).then(() => updateMsgBadge(d.unread)); }
  MSG_OPEN = cur ? cur.id : null;
  const cats = MSG_CATS.filter(([k]) => !k || k === "action" || d.messages.some(m => m.cat === k));
  view.innerHTML = `<div class="page-title"><h1>Inbox</h1><span>${d.unread ? `${d.unread} unread` : "all read"}${d.open ? ` · ${d.open} need${d.open > 1 ? "" : "s"} a decision` : ""}</span>
      <div class="spacer"></div><button class="linkbtn" id="msg-all">Mark all as read</button></div>
    <div class="msg-cats">${cats.map(([k, l]) => `<button data-c="${k}" class="${k === MSG_FILTER ? "on" : ""}">${l}${k === "action" && d.open ? ` <span class="badge">${d.open}</span>` : ""}</button>`).join("")}</div>
    <div class="msg-wrap card"><div class="msg-list">${list.map(m => msgLine(m, cur && m.id === cur.id)).join("") || '<p class="muted" style="padding:12px">No messages here.</p>'}</div>
      <div class="msg-read">${cur ? `<div class="msg-head"><span class="msg-i big">${MSG_ICON[cur.cat] || ic("dot")}</span><div><h2>${msgSummary(cur)}</h2>
          <div class="muted small">From <b>${esc(cur.sender)}</b> · ${fmtDate(cur.date)}</div></div></div>
          ${cur.club ? `<div class="msg-club">${club(cur.club)}</div>` : ""}
          <p class="msg-text" data-ctx="inbox-body">${esc(cur.text)}</p>${msgActions(cur)}
          ${cur.action && cur.action.pid ? `<p><a class="pname" data-card="${esc(cur.action.pid)}">Open the player's card</a> · <a href="#" id="msg-tr">Transfers › Offers</a></p>` : ""}`
        : '<p class="muted">Pick a message.</p>'}</div></div>`;
  view.querySelectorAll("[data-c]").forEach(b => b.onclick = () => { MSG_FILTER = b.dataset.c; MSG_OPEN = null; viewInbox(); });
  view.querySelectorAll("[data-m]").forEach(b => b.onclick = () => viewInbox(b.dataset.m));
  view.querySelectorAll("[data-x]").forEach(b => b.onclick = () => msgAct(cur, b.dataset.x));
  wireCases(view, () => refresh());
  $("#msg-all").onclick = async () => { await api("/api/messages/read", { all: true }); updateMsgBadge(); viewInbox(); };
  if ($("#msg-tr")) $("#msg-tr").onclick = e => { e.preventDefault(); show("market"); };
}

// the badge on Office › Inbox: unread messages (and the "needs a decision" mark)
async function updateMsgBadge(n) {
  if (n == null || typeof n === "object") { try { const s = await api("/api/state"); n = s.messages; S.messages = n; S.actions = s.actions; } catch (e) { return; } }
  const b = document.querySelector('#tabs [data-tab="inbox"]');
  if (b) b.innerHTML = "Inbox" + (n ? ` <span class="badge">${n}</span>` : "");
}

// the card on Home: the latest messages, those waiting for a decision first
async function homeInbox(el) {
  if (!el) return;
  const d = await api("/api/messages");
  const open = d.messages.filter(m => m.open), rest = d.messages.filter(m => !m.open).slice(0, Math.max(3, 6 - open.length));
  el.innerHTML = `<header><h3>Inbox${d.unread ? ` <span class="badge">${d.unread}</span>` : ""}</h3><button class="text-action" onclick="show('inbox')">All messages ›</button></header>
    <div class="msg-list compact">${[...open, ...rest].map(m => msgLine(m, false)).join("") || '<p class="muted">No messages yet.</p>'}</div>`;
  el.querySelectorAll("[data-m]").forEach(b => b.onclick = () => { MSG_FILTER = ""; TAB = "inbox"; markTab("inbox"); viewInbox(b.dataset.m); });
}

// after advancing: tell the manager why the calendar stopped
function stoppedNote(r) {
  if (r && r.stopped) toast(`The calendar stopped: ${r.stopped.subject}`);
}
