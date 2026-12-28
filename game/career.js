// Fan and board confidence, the manager's career and the job market; and the view of any other live match.

// ------------------------------------------------------------------------------------------ gauges
function gauge(v, label, title) {
  const col = v >= 62 ? "#2f9a55" : v >= 45 ? "#608d27" : v >= 30 ? "#b47007" : "#d2452f";
  const a = Math.PI * (1 - v / 100), x = 60 + 46 * Math.cos(a), y = 58 - 46 * Math.sin(a);
  return `<div class="gauge" title="${esc(title)}"><svg viewBox="0 0 120 70" width="110">
     <path d="M14,58 A46,46 0 0 1 106,58" fill="none" stroke="#e6e9e5" stroke-width="11" stroke-linecap="round"/>
     <path d="M14,58 A46,46 0 0 1 ${x.toFixed(1)},${y.toFixed(1)}" fill="none" stroke="${col}" stroke-width="11" stroke-linecap="round"/>
     <text x="60" y="54" text-anchor="middle" font-size="22" font-weight="800" fill="#1b1f1c">${v}</text></svg>
     <div class="glabel" style="color:${col}">${label}</div></div>`;
}
function sparkline(hist) {
  if (!hist || hist.length < 2) return "";
  const W = 300, H = 60, n = hist.length;
  const pts = k => hist.map((h, i) => `${(i / (n - 1) * W).toFixed(1)},${(H - h[k] / 100 * H).toFixed(1)}`).join(" ");
  return `<svg class="spark" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none"><line x1="0" x2="${W}" y1="${H - 12}" y2="${H - 12}" stroke="#f1c9bf" stroke-dasharray="3 3"/>
    <polyline points="${pts(1)}" fill="none" stroke="#1b5fa8" stroke-width="2"/><polyline points="${pts(2)}" fill="none" stroke="#e0732c" stroke-width="2"/></svg>
    <div class="muted small"><span style="color:#1b5fa8">━ board</span> &nbsp; <span style="color:#e0732c">━ fans</span> &nbsp; last ${n} matches · dashed line: the sack</div>`;
}
function confCard() {
  const c = S.conf, m = S.manager;
  if (!c) return "";
  return `<div class="card conf"><h3>Confidence</h3>
    <div class="gauges"><div><div class="gname">Board <span class="muted">(diretoria)</span></div>${gauge(c.board, c.board_label, "Board confidence: falls with results below expectation, missed objectives and debt. Below " + c.sack_level + " you are sacked.")}</div>
      <div><div class="gname">Fans <span class="muted">(torcida)</span></div>${gauge(c.fans, c.fans_label, "Fan confidence: results against what was expected, heavy wins and defeats, titles, star signings and sales.")}</div></div>
    ${c.warn ? `<p class="warnline">The board is unhappy. Below ${c.sack_level} you will be sacked.</p>` : ""}
    <h3 style="margin-top:12px">Board's objectives ${S.year}</h3>
    <table class="objs">${c.objectives.map(o => `<tr><td>${esc(o.name)}</td><td><b>${esc(o.label)}</b>${o.expected ? `<div class="muted small">${ordinal(o.expected)} of ${o.n} by exposure</div>` : ""}${o.soft ? '<div class="muted small">optional: the board hardly minds</div>' : ""}</td>
      <td class="num">${o.cup ? (o.where ? esc(o.where) : '<span class="muted">not started</span>') : o.final ? `finished ${o.final}` : o.pos ? `now ${o.pos}` : '<span class="muted">not started</span>'}</td>
      <td>${o.cup ? (o.met === true ? '<span class="ok">goal met</span>' : o.met === false ? `<span class="${o.soft ? "muted" : "bad"}">goal missed</span>` : "") : o.ok === true ? '<span class="ok">on track</span>' : o.ok === false ? '<span class="bad">behind</span>' : ""}</td></tr>`).join("") || '<tr><td class="muted">No league this season.</td></tr>'}</table>
    ${sparkline(c.history)}
    <p class="muted small">Manager prestige <b>${m.prestige}</b> · record here ${m.record[0]}W ${m.record[1]}D ${m.record[2]}L
      ${m.offers ? ` · <a href="#" onclick="show('jobs');return false"><b>${m.offers} job offer${m.offers > 1 ? "s" : ""}</b></a>` : ""}</p></div>`;
}

// ------------------------------------------------------------------------------------------ jobs
let JOBS_FILTER = { country: "", reach: true };
async function viewJobs(msg) {
  const J = await api("/api/jobs");
  const m = J.manager;
  const countries = [...new Set(J.vacancies.map(v => v.country))].sort();
  const vac = J.vacancies.filter(v => (!JOBS_FILTER.country || v.country === JOBS_FILTER.country) && (!JOBS_FILTER.reach || v.within_reach));
  const row = (v, btns) => `<tr><td>${crest(v)}</td><td><b>${esc(v.name)}</b><div class="muted small">${esc(v.league || "no league")} · ${esc(v.country)}${v.state ? " · " + esc(v.state) : ""}</div></td>
     <td class="num">${v.strength}</td><td class="num ${m.prestige >= v.need ? "ok" : "bad"}">${v.need}</td><td>${btns}</td></tr>`;
  view.innerHTML = `<div class="jobs">
   <div class="card"><h3>Your career</h3>
     <div class="row"><div class="big">${m.prestige}</div><div class="muted">manager prestige<br>clubs ask for a prestige of about their squad strength minus 7</div></div>
     <p>${J.employed ? `Manager of ${club(J.club)} since ${m.since} · ${m.record[0]}W ${m.record[1]}D ${m.record[2]}L
        <button class="danger" id="resign" style="margin-left:10px">Resign</button>` : `<b>Unemployed</b> since ${m.unemployed_since || "?"}. Wait for offers or apply below.`}</p>
     ${m.titles.length ? `<p>Titles: ${m.titles.map(t => `${t.year} ${esc(t.comp)}`).join(" · ")}</p>` : ""}
     ${m.career.length ? `<table><tr><th>Club</th><th>From</th><th>To</th><th>Record</th><th>Left</th></tr>${m.career.slice().reverse().map(c => `<tr><td>${esc(c.name)}</td><td>${c.from}</td><td>${c.to}</td><td>${c.record[0]}-${c.record[1]}-${c.record[2]}</td><td>${esc(c.reason)}</td></tr>`).join("")}</table>` : ""}
     <p><button data-mgr="me">Your full record ▸</button></p>
     ${msg ? `<p class="msg">${esc(msg)}</p>` : ""}</div>
   ${natCard(J.national)}
   <div class="card"><h3>Job offers${hint("Clubs that lose their manager and rate you may call. An offer you decline is not repeated for three months.")}</h3>${J.offers.length ? `<table>${J.offers.map(o => row(o, `<span class="muted small">${o.days_left} days left</span>
       <button class="primary" data-accept="${esc(o.id)}">Accept</button> <button data-decline="${esc(o.id)}">Decline</button>`)).join("")}</table>` : '<p class="muted">No offers at the moment.</p>'}
     ${J.applications.length ? `<h3 style="margin-top:14px">Applications waiting for an answer</h3>${J.applications.map(a => `<div>${club(a)} <span class="muted small">sent ${a.sent}</span></div>`).join("")}` : ""}</div>
   <div class="card" style="grid-column:1/-1"><h3>Clubs you would like to manage (${J.interest.length})${hint("They know you are interested. When the job falls vacant they offer it to you if you have the prestige they ask for, or write to tell you it is open so that you can apply; either way the calendar stops for it.")}</h3>
     ${J.interest.length ? `<table>${J.interest.map(v => row(v, (v.offered ? '<span class="chip">offer made</span> ' : v.vacant ? '<span class="chip gold">vacant now</span> ' : "")
        + `<button data-uninterest="${esc(v.id)}">Stop following</button>`)).join("")}</table>` : ""}
     <details id="jf-add"><summary>Add a club…</summary><div id="jf-picker"></div></details></div>
   <div class="card" style="grid-column:1/-1"><div class="row" style="justify-content:space-between"><h3 style="margin:0">Clubs looking for a manager (${J.vacancies.length})</h3>
     <div class="row"><select id="jf-country"><option value="">All countries</option>${countries.map(c => `<option ${c === JOBS_FILTER.country ? "selected" : ""}>${esc(c)}</option>`).join("")}</select>
       <label class="muted"><input type="checkbox" id="jf-reach" ${JOBS_FILTER.reach ? "checked" : ""}> only within reach</label></div></div>
     <table><tr><th></th><th>Club</th><th class="num">Strength</th><th class="num">Prestige asked</th><th></th></tr>
     ${vac.map(v => row(v, v.left ? '<span class="chip">you left recently</span>' : v.offered ? '<span class="chip">offer made</span>' : v.rejected ? '<span class="chip">turned you down</span>' : v.applied ? '<span class="chip">applied</span>' : `<button data-apply="${esc(v.id)}">Apply</button>`)).join("") || '<tr><td colspan="5" class="muted">None right now.</td></tr>'}</table></div></div>`;
  view.querySelectorAll("[data-apply]").forEach(b => b.onclick = async () => viewJobs((await api("/api/jobs/apply", { club: b.dataset.apply })).msg));
  view.querySelectorAll("[data-decline]").forEach(b => b.onclick = async () => viewJobs((await api("/api/jobs/decline", { club: b.dataset.decline })).msg));
  view.querySelectorAll("[data-accept]").forEach(b => b.onclick = async () => {
    const r = await api("/api/jobs/accept", { club: b.dataset.accept }); LU = null; SQUAD_CACHE = null; TAB = "club"; await refresh(); });
  const rs = $("#resign"); if (rs) rs.onclick = async () => { if (!confirm("Resign? The board and fans will remember.")) return;
    const r = await api("/api/jobs/resign", {}); TAB = "jobs"; await refresh(); };
  view.querySelectorAll("[data-uninterest]").forEach(b => b.onclick = async () => viewJobs((await api("/api/jobs/interest", { club: b.dataset.uninterest, on: false })).msg));
  $("#jf-add").ontoggle = () => { if ($("#jf-add").open && !$("#jf-picker").innerHTML) clubPicker($("#jf-picker"),
      async c => viewJobs((await api("/api/jobs/interest", { club: c.id, on: true })).msg), "Follow"); };
  wireNat(J.national);
  $("#jf-country").onchange = e => { JOBS_FILTER.country = e.target.value; viewJobs(); };
  $("#jf-reach").onchange = e => { JOBS_FILTER.reach = e.target.checked; viewJobs(); };
}
// ------------------------------------------------------------------------------------------ the national team
// A national team job comes with or without a club (fm/natjob.py): its offers, the squad for the next window
// (26 of the nation's players; the assistant fills the rest), the formation and style, resigning.
async function viewCallups(msg) {
  const { national } = await api("/api/jobs");
  if (TAB !== "natcall" || document.body.classList.contains("athome")) return;
  view.innerHTML = `<div class="page-title"><h1>Call-ups</h1></div>${natCard(national, true)}`;
  wireNat(national, true);
  if (msg) toast(msg);
}
function natCard(N, selection = false) {
  if (!N) return "";
  const offers = N.offers.length ? `<table>${N.offers.map(o => `<tr><td class="flag">${flagImg(o.flag)}</td><td><b>${esc(o.name)}</b>
      <div class="muted small">strength ${o.strength} · asks a prestige of ${o.need} · open until ${fmtD(o.expires)}</div></td>
      <td><button class="primary" data-nat-accept="${esc(o.id)}">Accept</button> <button data-nat-decline="${esc(o.id)}">Decline</button></td></tr>`).join("")}</table>` : "";
  const T = N.team;
  if (!T) return `<div class="card" style="grid-column:1/-1"><h3>National team${hint("Now and then a federation changes coach; one whose job is open and that rates you (it asks for a prestige of about its strength minus 7) may call. You can coach a nation and a club at the same time.")}</h3>${offers ||
    '<p class="muted">You do not manage a national team.</p>'}</div>`;
  if (!selection) return `<div class="card nat-card" style="grid-column:1/-1">
    <div class="row"><h3>${flagImg(T.flag)} ${esc(T.name)} · <span>National team</span></h3>
    <button class="primary" onclick="show('natcall')">Pick the squad</button>
    <button class="danger" id="nat-resign" ${T.in_window ? "disabled" : ""}>Resign</button></div>
    ${offers ? `<h4>Other offers</h4>${offers}` : ""}</div>`;
  const n = T.pool.filter(p => p.picked).length;
  return `<div class="card nat-card" style="grid-column:1/-1"><div class="row" style="justify-content:space-between">
      <h3 style="margin:0"><span class="flag">${flagImg(T.flag)}</span> ${esc(T.name)} <span class="muted small">national team</span></h3>
      <button onclick="show('natlineup')" ${S.unemployed ? "hidden" : ""}>Lineup</button></div>
    <p>World ranking <b>#${T.rank}</b> (Elo ${T.elo}, strength ${T.strength}) · in charge since ${fmtD(T.since)} · ${T.record[0]}W ${T.record[1]}D ${T.record[2]}L
      ${T.titles.length ? `<br><span class="muted small">Titles: ${T.titles.map(t => `${t.year} ${esc(t.comp)}`).join(" · ")}</span>` : ""}</p>
    <p>${T.next ? `Next: <b>${esc(T.next.name)}</b> from ${fmtD(T.next.date)} · call-up ${fmtD(T.next.callup)}.` : '<span class="muted">No tournament ahead for now.</span>'}
      ${T.tournaments.length ? `<span class="muted small">Entered: ${T.tournaments.map(t => esc(t.name) + (t.alive ? "" : " (out)")).join(" · ")}</span>` : ""}</p>
    <div class="row"><label>Formation <select id="nat-form"><option value="">the assistant's</option>${T.formations.map(f => `<option ${f === T.tactic.formation ? "selected" : ""}>${f}</option>`).join("")}</select></label>
      <label>Style <select id="nat-style"><option value="">the assistant's</option>${T.styles.map(s => `<option value="${s.id}" ${s.id === T.tactic.style ? "selected" : ""}>${esc(s.en)}</option>`).join("")}</select></label></div>
    <h4 style="margin:12px 0 4px">Squad for the next call-up · <span id="nat-n">${n}</span>/${T.squad_max} picked${hint(`Tick up to ${T.squad_max}. At the call-up the assistant fills the places you leave and replaces anyone injured for more than ten days.`)}</h4>
    <div class="row"><button class="primary" id="nat-save">Save squad</button><button id="nat-ast">Start from the assistant's picks</button><button id="nat-clr" class="linkbtn">Clear</button></div>
    <div class="subtabs"><button data-natv="best" class="${NAT_VIEW === "all" ? "" : "on"}">Best players</button><button data-natv="all" class="${NAT_VIEW === "all" ? "on" : ""}">All players · ${(T.everyone || T.pool.length).toLocaleString("en")}</button></div>
    <div id="nat-all" ${NAT_VIEW === "all" ? "" : "hidden"}></div>
    <div class="nat-pool" id="nat-best" ${NAT_VIEW === "all" ? "hidden" : ""}>${natPool(T)}</div>
    </div>`;
}
// The best players of the nation and those picked from the search, by line.
function natPool(T) {
  const lines = { GK: "Goalkeepers", DF: "Defenders", MF: "Midfielders", FW: "Forwards" };
  return Object.entries(lines).map(([l, lbl]) => `<div><h4>${lbl}</h4><table>${T.pool.filter(p => p.line === l).map(p => `<tr>
      <td><input type="checkbox" data-np="${esc(p.id)}" ${p.picked ? "checked" : ""}></td><td><span class="pos ${l}">${p.pos}</span></td>
      <td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a><div class="muted small">${esc(p.club || "free agent")} · ${p.age ?? "?"}</div></td>
      <td class="num"><b>${p.rating}</b></td><td>${p.injured ? `<span class="chip inj">inj ${p.injured}d</span>` : ""}</td></tr>`).join("")}</table></div>`).join("");
}
// Every player of the nation, wherever he plays: name, position, age, overall, the country of his club.
let NAT_VIEW = "best", NAT_F = {}, NAT_OPTS = null;
const NAT_LIST = { sort: "rating", up: false, page: 1, per: 25 };
async function natSearch(el, pick) {
  if (!NAT_OPTS) { NAT_OPTS = await api("/api/players/options"); if (!el.isConnected) return; }
  const f = NAT_F, v = k => esc(f[k] ?? "");
  const num = (k, tip) => `<input type="number" data-nf="${k}" value="${v(k)}" placeholder="${tip}">`;
  const lands = NAT_OPTS.countries.map(c => [I18N.t(c), c]).sort((a, b) => a[0].localeCompare(b[0], I18N.lang));
  el.innerHTML = `<div class="row" style="margin-top:10px"><input data-nf="q" placeholder="Player name" value="${v("q")}" style="min-width:240px"><button id="nat-fclr" class="linkbtn">Clear filters</button></div>
    <div class="tr-filters"><label>Position <select data-nf="pos">${trOpts(TR_POS, f.pos)}</select></label>
      <label class="f-rng">Age ${num("amin", "min")}–${num("amax", "max")}</label><label class="f-rng">Overall ${num("omin", "min")}–${num("omax", "max")}</label>
      <label>Club's country <select data-nf="country"><option value="">any</option>${lands.map(([, c]) => `<option value="${esc(c)}" ${c === f.country ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></label></div>
    <div id="nat-found"></div>`;
  const load = playerTable($("#nat-found"), NAT_LIST, { path: "/api/natjob/players", pick, cols: () => ["name", "pos", "age", "rating", "potential", "club", "fit"],
    params: () => Object.fromEntries(Object.entries(f).filter(([, x]) => x !== "")) });
  const go = () => { el.querySelectorAll("[data-nf]").forEach(i => { f[i.dataset.nf] = i.value.trim(); }); load(1); };
  el.querySelectorAll("[data-nf]").forEach(i => { if (i.tagName === "INPUT") typeSearch(i, go); else i.onchange = go; });
  $("#nat-fclr").onclick = () => { NAT_F = {}; NAT_LIST.page = 1; natSearch(el, pick); };
  load(NAT_LIST.page);
}
function wireNat(N, selection = false) {
  if (!N) return;
  const go = async (path, body) => {
    const r = await api(path, body);
    if (selection && TAB === "natcall") return viewCallups(r.msg);
    if (!selection && TAB === "jobs") return viewJobs(r.msg);
  };
  view.querySelectorAll("[data-nat-accept]").forEach(b => b.onclick = () => go("/api/natjob/accept", { team: b.dataset.natAccept }));
  view.querySelectorAll("[data-nat-decline]").forEach(b => b.onclick = () => go("/api/natjob/decline", { team: b.dataset.natDecline }));
  const T = N.team; if (!T) return;
  if ($("#nat-resign")) $("#nat-resign").onclick = () => { if (confirm(`Resign as ${T.name}'s manager?`)) go("/api/natjob/resign", {}); };
  if (!selection) return;
  const chosen = new Set(T.pool.filter(p => p.picked).map(p => p.id));          // picked in either list
  const pick = { has: id => chosen.has(id), full: () => chosen.size >= T.squad_max, set: (p, on) => {
    on ? chosen.add(p.id) : chosen.delete(p.id);
    if (on && !T.pool.some(x => x.id === p.id)) { T.pool.push({ ...p, club: p.club ? p.club.name : null }); T.pool.sort((a, b) => b.rating - a.rating); }
    best(); } };
  const best = () => {
    T.pool.forEach(p => { p.picked = chosen.has(p.id); });
    $("#nat-best").innerHTML = natPool(T);
    $("#nat-n").textContent = chosen.size;
    $("#nat-best").querySelectorAll("[data-np]").forEach(c => { c.disabled = !c.checked && pick.full();
      c.onchange = () => { c.checked ? chosen.add(c.dataset.np) : chosen.delete(c.dataset.np); best(); }; });
  };
  const show = v => {
    NAT_VIEW = v;
    view.querySelectorAll("[data-natv]").forEach(b => b.classList.toggle("on", b.dataset.natv === v));
    $("#nat-best").hidden = v === "all"; $("#nat-all").hidden = v !== "all";
    if (v === "all") natSearch($("#nat-all"), pick);
  };
  view.querySelectorAll("[data-natv]").forEach(b => b.onclick = () => show(b.dataset.natv));
  best(); if (NAT_VIEW === "all") show("all");
  $("#nat-save").onclick = () => go("/api/natjob/squad", { ids: T.pool.filter(p => chosen.has(p.id)).map(p => p.id) });
  const fill = ids => { chosen.clear(); ids.forEach(i => chosen.add(i)); best(); if (NAT_VIEW === "all") show("all"); };
  $("#nat-ast").onclick = () => fill(T.assistant);
  $("#nat-clr").onclick = () => fill([]);
  const tac = () => api("/api/natjob/tactic", { formation: $("#nat-form").value, style: $("#nat-style").value }).then(r => toast(r.msg));
  $("#nat-form").onchange = tac; $("#nat-style").onchange = tac;
}

function unemployedView() {
  $("#clubhead").innerHTML = `<span class="cname">Unemployed</span>`;
  $("#date").textContent = S.date;
  const n = S.next;                        // the national team he still coaches
  $("#btn-next").textContent = n && n.date === S.date ? "Next match ▸" : "Wait a week ▸";
  document.querySelectorAll("#tabs button").forEach(b => b.disabled = !["jobs", "natcall", "inbox", "history", "trophies", "awards", "mycareer", "challenge"].includes(b.dataset.tab));
  updateMsgBadge(S.messages || 0);
  if (TAB === "inbox") { markTab("inbox"); return viewInbox(); }
  TAB = "jobs";
  document.querySelectorAll("#tabs button").forEach(b => b.classList.toggle("on", b.dataset.tab === "jobs"));
  viewJobs().then(() => {
    view.insertAdjacentHTML("afterbegin", `<div class="grid" style="margin-bottom:16px"><section class="card home-inbox" id="home-inbox"></section>
      <div class="card advance-card"><h3>Advance the calendar${hint("The world goes on: clubs sack managers and call. The calendar stops when a message needs a decision.")}</h3>
      <div class="cal-to"><label>Advance to <input type="date" id="un-date" min="${nextDay(S.date)}"></label><button id="un-go">Go ▸</button></div></div></div>`);
    homeInbox($("#home-inbox"));
    if (n) {
      view.insertAdjacentHTML("afterbegin", `<div class="card" style="margin-bottom:16px"><h3>Your national team · next match</h3>
        <div class="muted">${leagueLogo(n.comp)}${esc(n.comp_name)} · ${fmtDate(n.date)}</div>${fixtureRound(n)}
        <div class="un-nat-vs">${club(n.home)}<span class="muted">v</span>${club(n.away)}</div>
        <button class="primary" id="un-nat">${n.date === S.date ? "Go to the match ▸" : "Advance to the match ▸"}</button></div>`);
      $("#un-nat").onclick = () => goToMatch();
    }
    $("#un-go").onclick = () => { const v = $("#un-date").value; if (!v) return toast("Pick a date first."); advanceToDate(v, false); };
    view.insertAdjacentHTML("beforeend", `<div class="card" style="margin-top:16px"><h3>News</h3>${S.news.map(x => `<div>${esc(x)}</div>`).join("")}</div>`);
  });
}

// ------------------------------------------------------------------------------------------ another live match
let WATCH = null;
async function openWatch(i) {
  WATCH = i;
  const d = await api("/api/live/game?i=" + i);
  drawWatch(d);
}
function closeWatch() { WATCH = null; const o = $("#watch"); if (o) o.remove(); }
function drawWatch(d) {
  let ov = $("#watch");
  if (!ov) {
    ov = document.createElement("div"); ov.id = "watch"; ov.className = "cardov";
    ov.onclick = ev => { if (ev.target === ov || ev.target.classList.contains("pc-x")) closeWatch(); };
    document.body.appendChild(ov);
  }
  const [h, a] = d.sides, st = d.stats;
  const team = s => `<div><div class="row" style="justify-content:space-between">${teamBar(s.club)}<span class="muted">${s.formation}</span></div>
      <div class="pitchwrap">${pitchHtml(s.on, s.on.map(p => p.role), s.formation, s.club.kit, "w", { w: 28, drag: false })}
      <div class="benchcol"><div class="benchlbl">Bench</div>${s.bench.map(p => token(p, s.club.kit, { w: 24 })).join("")}</div></div>
      ${s.off.length ? `<div class="muted small" style="margin-top:4px">Off: ${s.off.map(p => esc(p.short) + (p.red ? " (red)" : p.hurt ? " (injured)" : "")).join(", ")}</div>` : ""}</div>`;
  ov.innerHTML = `<div class="pcard-wrap watchbox"><button class="pc-x" title="close">×</button>
    <div class="watchhead"><div class="muted">${[esc(d.comp) + esc(stageTxt(d)), esc(d.stadium), d.crowd ? d.crowd.toLocaleString("en") + " fans" : ""].filter(Boolean).join(" · ")}</div>
      <div class="fteams">${teamBar(h.club, "big")}<div class="fscorebox">${firstLeg(d.first, d.first_txt)}<div class="fscore">${h.goals} × ${a.goals}</div></div>${teamBar(a.club, "big")}</div>
      <div class="muted">${d.minute}' · possession ${st.possession}% – ${100 - st.possession}% · shots ${st.shots[0]}–${st.shots[1]} · on target ${st.on_target[0]}–${st.on_target[1]} · xG ${st.xg[0]}–${st.xg[1]}</div></div>
    <div class="watchgrid">${team(h)}
      <div class="evlist">${d.events.map(e => `<div class="${e[1] === h.club.id ? "h" : "a"}">${evText(e)}${e[2] === "sub" ? ` ${ic("sub")} <span data-raw>${esc(e[4])}</span>` : ""}</div>`).join("") || '<span class="muted">No events yet.</span>'}</div>
      ${team(a)}</div></div>`;
}
