// The living history (fm/history.py): Office › History — the user's historic matches, his clubs and how they remember
// him, notable matches around the world — the report of any of those matches, and the history card before a match.

const STANDING_TXT = { legend: "Legend", icon: "Club icon", "fondly remembered": "Fondly remembered", mixed: "Mixed feelings", unloved: "Unloved" };
const HM = {};

function histRow(m, i) {
  HM[m.id] = m;
  const res = m.res ? `<span class="hres ${m.res}">${m.res}</span>` : "";
  const pens = m.pens ? ` <span class="muted small">(${m.pens[0]}–${m.pens[1]} p)</span>` : "";
  return `<div class="hmatch" data-hm="${esc(m.id)}">
    <div class="hm-top"><span class="muted small">${fmtDate(m.date)} · ${esc(m.comp)}${m.round ? " · " + esc(m.round) : ""}</span>${res}</div>
    <div class="hm-score">${club(m.home)} <b>${m.hg}–${m.ag}</b>${pens} ${club(m.away)}</div>
    ${m.tags.length ? `<div class="hm-tags">${m.tags.slice(0, 3).map(t => `<span>${esc(t)}</span>`).join("")}</div>` : ""}</div>`;
}

let HIST_TAB = "matches", HIST_CLUB = null;
const TIER_TXT = { Legend: "Legend", Icon: "Icon", Hero: "Hero" };

function legendRow(x) {
  return `<div class="legend-row"><span class="tier ${x.tier}">${TIER_TXT[x.tier]}</span>
    <a class="pname" data-card="${esc(x.pid)}">${esc(x.name)}</a> <span class="muted small">${esc(x.pos)} · ${x.from}–${x.to}${x.here ? " · still here" : x.retired ? " · retired" : ""}</span>
    <span class="lg-num" title="${x.estimated ? "appearances before the history was kept are estimated" : ""}">${x.estimated ? "≈" : ""}${x.apps} apps · ${x.goals} goals${x.titles ? ` · ${x.titles} titles` : ""}</span></div>`;
}

async function viewHistory() {
  const tabs = [["matches", "Matches"], ["fame", "Hall of fame"], ["teams", "Great teams"], ["managers", "Managers"], ["transfers", "Transfers"], ["proteges", "Protégés"], ["legends", "Legends"]];
  view.innerHTML = `<div class="hist-tabs">${tabs.map(([k, t]) => `<button data-ht="${k}" class="${HIST_TAB === k ? "on" : ""}">${t}</button>`).join("")}</div>
    <div id="hist-body"><p class="muted">Opening the archive…</p></div>`;
  view.querySelectorAll("[data-ht]").forEach(b => b.onclick = () => { HIST_TAB = b.dataset.ht; viewHistory(); });
  const body = $("#hist-body");
  if (HIST_TAB === "fame") return histFame(body);
  if (HIST_TAB === "transfers") return histTransfers(body);
  if (HIST_TAB === "teams") return histTeams(body);
  if (HIST_TAB === "managers") return histManagers(body);
  if (HIST_TAB === "proteges") return histProteges(body);
  if (HIST_TAB === "legends") return histLegends(body);
  const d = await api("/api/history");
  const spell = s => `<div class="spell ${s.current ? "cur" : ""}">
    <div class="sp-top">${club(s.club)}<span class="muted small">${s.from.slice(0, 4)}–${s.to ? s.to.slice(0, 4) : "now"}</span>
      <span class="sp-rec" title="won–drawn–lost">${s.record[0]}–${s.record[1]}–${s.record[2]}</span>
      ${s.current ? '<span class="muted small">your club</span>' : `<span class="stand ${s.standing.replace(/ /g, "-")}">${STANDING_TXT[s.standing] || esc(s.standing)}</span>`}</div>
    <div class="muted small">${s.titles.length ? `${ic("trophy")} ` + s.titles.map(esc).join(" · ") : "no titles"}${s.left ? ` · you ${esc(s.left)}` : ""}</div></div>`;
  body.innerHTML = `<div class="grid hist-grid">
    <div class="card"><h3>Historic matches <span class="muted small">· ${d.count} matches in your record</span></h3>
      ${d.mine.length ? d.mine.map(histRow).join("") : '<p class="muted">Nothing memorable yet. Win a final, come back from two down, crush a rival…</p>'}</div>
    <div>
      <div class="card"><h3>Your clubs and how they remember you</h3>
        ${d.spells.slice().reverse().map(spell).join("")}</div>
      <div class="card"><h3>Around the world${hint("Matches other clubs will talk about for years.")}</h3>
        ${d.world.length ? d.world.map(histRow).join("") : '<p class="muted">Nothing yet.</p>'}</div>
    </div></div>`;
  wireHist(body);
}

async function histFame(body) {
  const d = await api("/api/history/fame"), r = d.records || {};
  const stat = (v, l) => `<div class="fame-stat"><b>${v}</b><span>${l}</span></div>`;
  const mrow = (label, m) => m ? `<tr><td class="muted">${label}</td><td><a href="#" data-hm="${esc(m.id)}">${esc(m.home)} ${m.score} ${esc(m.away)}</a>
    <span class="muted small">${esc(m.comp)} · ${fmtDate(m.date)}</span></td></tr>` : "";
  const run = (label, x) => x ? `<tr><td class="muted">${label}</td><td><b>${x.n} matches</b> <span class="muted small">${esc(x.club)} · ${fmtDate(x.from)} – ${fmtDate(x.to)}</span></td></tr>` : "";
  const bs = r.best_season, ts = r.top_season_scorer;
  body.innerHTML = r.played ? `<div class="card fame-top">
      ${stat(r.played, "matches")}${stat(`${r.won}–${r.drawn}–${r.lost}`, "won–drawn–lost")}${stat(Math.round(100 * r.won / r.played) + "%", "wins")}
      ${stat(`${r.goals_for}–${r.goals_against}`, "goals")}${stat(d.titles, "titles")}${stat(r.hat_tricks, "hat-tricks")}</div>
    <div class="grid hist-grid">
      <div class="card"><h3>Records</h3><table class="fame-table">
        ${mrow("Biggest win", r.biggest_win)}${mrow("Heaviest defeat", r.heaviest_defeat)}
        ${run("Longest winning run", r.winning_run)}${run("Longest unbeaten run", r.unbeaten_run)}
        ${bs ? `<tr><td class="muted">Best season</td><td><b>${esc(bs.club)} ${bs.year}</b> <span class="muted small">${bs.w}–${bs.d}–${bs.l}, ${bs.gf}–${bs.ga}, ${bs.ppg} points a match</span></td></tr>` : ""}
        ${ts ? `<tr><td class="muted">Most goals in a season</td><td><b>${esc(ts.name)}</b> <span class="muted small">${ts.goals} for ${esc(ts.club)} in ${ts.year}</span></td></tr>` : ""}
      </table><p class="muted small">Since ${fmtDate(r.since)}. A new job starts a new run.</p></div>
      <div class="card"><h3>Your greatest players</h3><table class="mtable">
        <tr class="muted small"><th></th><th class="num">goals for you</th><th class="num" title="seasons as a regular, as far as the players' records reach back">seasons</th><th>at</th></tr>
        ${d.greatest.map((p, i) => `<tr><td>${i + 1}. ${p.pid ? `<a class="pname" data-card="${esc(p.pid)}">${esc(p.name)}</a>` : esc(p.name)} <span class="muted small">${esc(p.pos)}</span>${p.with_you ? ' <span class="chip">with you</span>' : ""}</td>
          <td class="num">${p.goals}</td><td class="num">${p.regular || ""}</td><td class="muted small">${p.clubs.map(esc).join(", ")}</td></tr>`).join("")}</table></div>
      <div class="card best-signings"><h3>Best signings</h3><table class="mtable">
        ${d.signings.map(s => `<tr><td><a class="pname" data-card="${esc(s.pid)}">${esc(s.name)}</a> <span class="muted small">${esc(s.pos)}</span></td>
          <td class="muted small">${esc(s.from)} → ${esc(s.club)}, ${s.year}</td><td class="num muted small">${s.fee ? "€" + (s.fee / 1e6).toFixed(1) + "m" : ""}</td><td class="num">${s.seasons} season${s.seasons > 1 ? "s" : ""}</td></tr>`).join("") || '<tr><td class="muted">None yet.</td></tr>'}</table></div>
    </div>` : '<p class="muted">Your record starts with your first match.</p>';
  wireHist(body);
}

async function histProteges(body) {
  const d = await api("/api/history/proteges");
  body.innerHTML = `<div class="card"><h3>Your protégés${hint("Players who came through the academy, or made their debut, while you were in charge. They remember you.")}</h3>
    <table class="mtable">${d.proteges.map(p => `<tr><td><a class="pname" data-card="${esc(p.pid)}">${esc(p.name)}</a> <span class="muted small">${esc(p.pos)}, ${p.age}</span></td>
      <td class="num"><b class="${attrClass(p.rating)}">${p.rating}</b></td>
      <td class="muted small">${p.how === "debut" ? "debut" : "academy"} · ${esc(p.club_then)} ${p.year}</td>
      <td>${p.with_you ? '<span class="chip">with you</span>' : esc(p.now)}</td><td class="num muted small">${p.caps ? p.caps + " caps" : ""}</td></tr>`).join("")
      || '<tr><td class="muted">None yet: give the kids a chance.</td></tr>'}</table></div>`;
}

async function histLegends(body) {
  const d = await api("/api/history/legends" + (HIST_CLUB ? "?club=" + encodeURIComponent(HIST_CLUB) : ""));
  body.innerHTML = `<div class="card"><div class="row" style="justify-content:space-between;align-items:center"><h3>Legends of ${d.club ? esc(d.club.name) : ""}${hint(`The players who made this club's history since ${d.since}: appearances, goals, seasons as a regular and titles won. Before this season, appearances are estimated (≈).`)}</h3>
      <select id="hl-club">${d.options.map(o => `<option value="${esc(o.id)}" ${d.club && o.id === d.club.id ? "selected" : ""}>${esc(o.name)}</option>`).join("")}</select></div>
    ${d.legends.length ? d.legends.map(legendRow).join("") : '<p class="muted">No legends yet.</p>'}</div>`;
  $("#hl-club").onchange = e => { HIST_CLUB = e.target.value; histLegends(body); };
}

function wireHist(root) {
  root.querySelectorAll("[data-hm]").forEach(el => el.onclick = ev => {
    if (ev.target.closest("[data-club]")) return;
    ev.preventDefault();
    histReport(el.dataset.hm);
  });
}

async function histReport(id) {
  const m = await api("/api/history/match?id=" + encodeURIComponent(id));
  if (m.error) return toast(m.error);
  const ev = { goal: ic("ball"), red: ic("red") };
  const st = m.stats || {};
  const side = k => (m.players[k] || []).map(p => `<tr><td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a></td><td class="num muted">${p.min}'</td><td class="num">${p.rating ?? ""}</td></tr>`).join("");
  const ov = document.createElement("div");
  ov.className = "cardov";
  ov.innerHTML = `<div class="pcard-wrap matchpop"><button class="pc-x" title="close">×</button><div class="card">
    <h3>${esc(m.comp)}${m.round ? " · " + esc(m.round) : ""} · ${fmtDate(m.date)}</h3>
    <div class="match-head"><div class="club">${m.home.badge ? `<img src="${m.home.badge}">` : m.home.flag ? `<span class="flag">${flagImg(m.home.flag)}</span> ` : ""}${esc(m.home.name)}</div>
      <div class="score">${m.hg} – ${m.ag}${m.pens ? `<div class="muted" style="font-size:13px">pens ${m.pens[0]}–${m.pens[1]}</div>` : ""}</div>
      <div class="club">${esc(m.away.name)}${m.away.badge ? `<img src="${m.away.badge}">` : m.away.flag ? ` <span class="flag">${flagImg(m.away.flag)}</span>` : ""}</div></div>
    ${m.tags.length ? `<div class="hm-tags center">${m.tags.map(t => `<span>${esc(t)}</span>`).join("")}</div>` : ""}
    ${m.derby ? `<div class="derby-line center">${derbyChip(m.derby)}</div>` : ""}
    ${st.possession != null ? `<p class="muted" style="text-align:center">Possession ${Math.round(st.possession * 100)}% – ${100 - Math.round(st.possession * 100)}%${st.xg ? ` · xG ${st.xg[0]} – ${st.xg[1]}` : ""}${st.shots ? ` · shots ${st.shots[0]}–${st.shots[1]}` : ""}</p>` : ""}
    <ul class="events">${m.events.map(e => `<li>${esc(e[0])}' ${ev[e[2]] || ""} <b>${esc(e[3])}</b> <span class="muted">${esc(e[1] === 0 ? m.home.name : m.away.name)}</span></li>`).join("")}</ul>
    ${m.live && (m.players[0].length || m.players[1].length) ? `<div class="grid hist-sides"><table class="mtable">${side(0)}</table><table class="mtable">${side(1)}</table></div>`
      : '<p class="muted small" style="text-align:center">From the archive: the line-ups of this match were not kept.</p>'}
  </div></div>`;
  document.body.appendChild(ov);
  ov.onclick = ev => { if (ev.target === ov || ev.target.classList.contains("pc-x")) ov.remove(); };
}

// the card on the pre-match screen: a former club, the head-to-head, the most memorable meeting
function histPrematch(h) {
  if (!h) return "";
  const f = h.former, r = h.h2h;
  return `<div class="card hist-pm"><h3>History</h3>
    ${f ? `<p><b>Your former club.</b> ${esc(f.line)}. You ${esc(f.left)}. <span class="stand ${f.standing.replace(/ /g, "-")}">${STANDING_TXT[f.standing]}</span></p>` : ""}
    ${r.played ? `<p>Your record against ${esc(h.opp.name)}: <b>${r.won}W ${r.drawn}D ${r.lost}L</b> in ${r.played} match${r.played > 1 ? "es" : ""}.</p>` : `<p class="muted">You have never faced ${esc(h.opp.name)}.</p>`}
    ${h.manager ? `<p class="mg-line">${h.manager.rival ? ic("swords") + " " : ic("tie") + " "}<span data-raw>${esc(I18N.t(h.manager.text)).replace(esc(h.manager.name), `<a href="#" data-mgr="${esc(h.manager.id)}">${esc(h.manager.name)}</a>`)}</span>${h.manager.play ? `<br><span class="muted small">${esc(h.manager.play)}</span>` : ""}</p>` : ""}
    ${h.grudge ? `<p class="riv-born">${ic("fire")} <b>A rivalry born in your save</b> (${h.grudge.rating.toFixed(1)}/10): ${esc(h.grudge.summary)}. Last time it mattered: ${esc(h.grudge.events[h.grudge.events.length - 1])}. Expect a full house.</p>` : ""}
    ${(h.faces || []).map(x => `<p class="hist-face">★ ${esc(x)}</p>`).join("")}
    ${h.last ? `<div class="muted small">Last meeting</div>${histRow(h.last)}` : ""}
    ${h.best && (!h.last || h.best.id !== h.last.id) ? `<div class="muted small">The one they remember</div>${histRow(h.best)}` : ""}</div>`;
}


// ------------------------------------------------------------------------------------------ the transfer butterfly
let BF_TAB = "sold";
const meur = x => { x = x || 0; return x >= 1e6 ? "€" + (x / 1e6).toFixed(1).replace(/\.0$/, "") + "M" : x >= 1e3 ? "€" + Math.round(x / 1e3) + "K" : x ? "€" + Math.round(x) : "free"; };
const bfMonth = d => { if (!d) return ""; const t = new Date(d + "T12:00:00"); return t.toLocaleString("en", { month: "short", year: "numeric" }); };
const bfWhen = m => m.approx ? `end of ${m.date.slice(0, 4)}` : bfMonth(m.date);
const bfFee = m => m.approx ? '<span class="muted">fee unknown</span>' : m.kind === "academy" ? "academy" : ["released", "contract ended"].includes(m.kind) ? "released" : meur(m.fee);
const BF_CHIP = { "The one that got away": "bad", "Scouting coup": "gold", "Good business": "good", "Sold at the right time": "info", "Bargain": "star" };
const bfChips = r => r.verdicts.map(v => `<span class="chip ${BF_CHIP[v] || ""}">${esc(v)}</span>`).join(" ");
const bfRating = r => {
  const then = r.leave && r.leave.rating, now = r.now && !r.now.retired ? r.now.rating : null, pk = r.peak ? r.peak[0] : null;
  const parts = [];
  if (then) parts.push(`<span class="muted small">then</span> <b>${Math.round(then)}</b>`);
  if (now != null) parts.push(`<span class="muted small">now</span> <b class="${attrClass(now)}">${Math.round(now)}</b>`);
  if (pk && (now == null || pk > now + 0.4)) parts.push(`<span class="muted small">peak</span> <b>${Math.round(pk)}</b>`);
  return parts.join(" · ") || '<span class="muted">—</span>';
};

function bfDetail(r) {
  const moves = [];
  if (r.arrive) moves.push(`<li>${bfWhen(r.arrive) || "—"}: ${r.arrive.kind === "academy" ? `came through the academy at ${esc(r.club)}` : `joined ${esc(r.club)} from ${esc(r.arrive.from)} (${bfFee(r.arrive)})`}</li>`);
  if (r.leave) moves.push(`<li>${bfWhen(r.leave)}: left ${esc(r.club)} for ${esc(r.leave.to)} (${bfFee(r.leave)})</li>`);
  r.after.forEach(m => moves.push(`<li>${bfWhen(m)}: ${m.to ? `${esc(m.from)} → ${esc(m.to)}` : `released by ${esc(m.from)}`} (${bfFee(m)})</li>`));
  const fy = r.for_you;
  const forYou = fy ? `${fy.estimated ? "≈" : ""}${fy.apps} matches, ${fy.goals} goals for ${esc(r.club)}${fy.regular ? `, ${fy.regular} season${fy.regular > 1 ? "s" : ""} as a regular` : ""}${fy.titles ? `, ${fy.titles} title${fy.titles > 1 ? "s" : ""}` : ""}.` : "";
  const seasons = r.seasons_after.map(s => `${s.year}: ${s.role} at ${esc(s.club)}`).join(" · ");
  const titles = r.titles_after.map(t => `${esc(t.comp)} ${t.year} (${esc(t.club)})`).join(" · ");
  const net = r.net == null ? "" : `<p><b>Your return:</b> ${r.net >= 0 ? "+" : "−"}${meur(Math.abs(r.net))}${r.arrive && r.leave ? ` (paid ${meur(r.arrive.fee)}, received ${meur(r.leave.fee)})` : ""}. There are no sell-on clauses in the game.</p>`;
  const later = r.later_top ? `<p><b>Biggest fee since:</b> ${meur(r.later_top)}${r.leave && !r.leave.approx && r.leave.fee ? `, ${(r.later_top / r.leave.fee).toFixed(1)} times what you got` : ""}.</p>` : "";
  return `<div class="bf-detail"><ul class="bf-moves">${moves.join("")}</ul>
    ${forYou ? `<p><b>For you:</b> ${forYou}</p>` : ""}${net}${later}
    ${seasons ? `<p><b>Since leaving:</b> ${seasons}</p>` : ""}
    ${titles ? `<p><b>Titles since leaving:</b> ${ic("trophy")} ${titles}</p>` : ""}
    ${r.peak ? `<p class="muted small">Best rating on record: ${Math.round(r.peak[0])} (${r.peak[1]}${r.peak[2] ? ", " + esc(r.peak[2]) : ""}).</p>` : ""}</div>`;
}

function bfRow(r, i, sold) {
  const who = `<a class="pname" data-card="${esc(r.pid)}">${esc(r.name)}</a> <span class="muted small">${esc(r.pos)}${r.age ? ", " + r.age : ""}</span>`;
  let deal, since;
  if (sold) {
    deal = `<div>${esc(r.club)} → ${esc(r.leave.to || "free agency")}, ${bfFee(r.leave)}</div><div class="muted small">${bfWhen(r.leave)}${r.arrive ? ` · ${r.arrive.kind === "academy" ? "academy" : "signed for " + (r.arrive.approx ? "?" : meur(r.arrive.fee))}` : ""}</div>`;
    const last = r.after[r.after.length - 1];
    since = r.after.length ? `<div>${r.after.filter(m => m.to).slice(-2).map(m => `→ ${esc(m.to)} ${m.fee ? meur(m.fee) : ""}`).join(" ")}</div><div class="muted small">${r.after.length} move${r.after.length > 1 ? "s" : ""} since</div>`
      : `<div class="muted">${r.now ? (r.now.retired ? "retired" : esc(r.now.club || "free agent")) : ""}</div>`;
  } else {
    const fy = r.for_you;
    deal = `<div>from ${esc(r.arrive.from)}, ${bfFee(r.arrive)}</div><div class="muted small">${esc(r.club)} · ${bfWhen(r.arrive)}${fy ? ` · ${fy.estimated ? "≈" : ""}${fy.apps} apps, ${fy.goals} goals` : ""}</div>`;
    since = r.leave ? `<div>sold to ${esc(r.leave.to || "free agency")}, ${bfFee(r.leave)}</div><div class="muted small">${bfWhen(r.leave)}</div>`
      : `<div class="muted">${r.now && r.now.with_you ? '<span class="chip">with you</span>' : esc((r.now && r.now.club) || "")}</div>`;
  }
  return `<tr class="bf-row" data-bf="${i}"><td>${who}</td><td>${deal}</td><td>${since}</td><td class="nowrap">${bfRating(r)}</td><td>${bfChips(r)}</td></tr>
    <tr class="bf-more" data-bfm="${i}" hidden><td colspan="5">${bfDetail(r)}</td></tr>`;
}

async function histTransfers(body) {
  const d = await api("/api/history/transfers");
  const s = d.summary, sold = BF_TAB === "sold", rows = sold ? d.sold : d.signed;
  body.innerHTML = `<div class="card">
    <div class="fame-top">
      <div class="fame-stat"><b>${meur(s.spent)}</b><span>spent on ${s.signed} signings</span></div>
      <div class="fame-stat"><b>${meur(s.received)}</b><span>received for ${s.sold} departures</span></div>
      <div class="fame-stat"><b class="${s.net >= 0 ? "pos" : "neg"}">${s.net >= 0 ? "+" : "−"}${meur(Math.abs(s.net))}</b><span>net</span></div>
      <div class="fame-stat"><b>${s.got_away}</b><span>that got away</span></div>
      <div class="fame-stat"><b>${s.coups}</b><span>scouting coups</span></div></div>
    <div class="hist-tabs bf-tabs"><button data-bft="sold" class="${sold ? "on" : ""}">Sold and let go</button><button data-bft="signed" class="${sold ? "" : "on"}">Signed</button></div>
    <p class="small">${hint(`${sold ? "Every player who left your clubs while you were in charge, and what became of him." : "Every player you brought in, and what he did."} Click a row for his story.
      Fees are known from ${d.since_fees ? bfMonth(d.since_fees) : "the start of the full record"}; earlier moves come from the players' season records.`)} <span class="muted">${sold ? "Every player who left your clubs" : "Every player you brought in"}</span></p>
    <div class="scrollx"><table class="mtable bf-table">
      <tr class="muted small"><th>Player</th><th>${sold ? "Your sale" : "Your signing"}</th><th>${sold ? "Since" : "Left"}</th><th>Rating</th><th></th></tr>
      ${rows.map((r, i) => bfRow(r, i, sold)).join("") || `<tr><td colspan="5" class="muted">None yet.</td></tr>`}</table></div></div>`;
  body.querySelectorAll("[data-bft]").forEach(b => b.onclick = () => { BF_TAB = b.dataset.bft; histTransfers(body); });
  body.querySelectorAll(".bf-row").forEach(tr => tr.onclick = e => {
    if (e.target.closest("[data-card]")) return;
    const m = body.querySelector(`[data-bfm="${tr.dataset.bf}"]`); m.hidden = !m.hidden; tr.classList.toggle("open", !m.hidden);
  });
  wireHist(body);
}


// ------------------------------------------------------------------------------------------ great teams
let TEAM_OPEN = null;
function teamCard(e) {
  const by = {}; e.titles.forEach(t => (by[t.year] = by[t.year] || []).push(t.comp));
  return `<div class="team-card ${TEAM_OPEN === e.id ? "on" : ""}" data-team="${esc(e.id)}">
    <div class="team-top"><img class="crest" src="${clubBadge(e.club)}" alt=""><b>${esc(e.name)}</b>${e.yours ? ' <span class="chip">under you</span>' : ""}</div>
    <div class="muted small">${ic("trophy")} ${e.titles.length} title${e.titles.length > 1 ? "s" : ""}: ${Object.entries(by).map(([y, cs]) => `${y} ${cs.map(esc).join(", ")}`).join(" · ")}</div></div>`;
}

function teamLine(x) {
  return `<div class="tm-p"><a class="pname" data-card="${esc(x.pid)}">${esc(x.name)}</a>
    <span class="muted small">${x.seasons} season${x.seasons === 1 ? "" : "s"}${x.rating_then ? ` · ${Math.round(x.rating_then)} then` : ""}${x.rating_now ? ` · ${Math.round(x.rating_now)} now` : ""}</span>
    <span class="small">${x.with_you ? '<span class="chip">with you</span>' : esc(x.now)}</span></div>`;
}

function teamPage(d) {
  if (d.error) return `<p class="muted">${esc(d.error)}</p>`;
  const r = d.record, pct = r.played ? Math.round(100 * r.won / r.played) : 0;
  const lines = d.eleven ? ["FW", "MF", "DF", "GK"].map(k => `<div class="tm-line"><span class="tm-pos">${k}</span><div>${(d.eleven[k] || []).map(teamLine).join("")}</div></div>`).join("") : "";
  const c = d.compare;
  return `<div class="card team-page">
    <h3>${esc(d.name)}</h3>
    <p class="muted">${d.manager ? `<span>Under ${esc(d.manager)}.</span> ` : ""}<span data-raw>${esc({
      pt: `${r.played} jogos: ${r.won} vitórias, ${r.drawn} empates, ${r.lost} derrotas (${pct}%), gols ${r.gf}–${r.ga}.`,
      es: `${r.played} partidos: ${r.won} ganados, ${r.drawn} empatados, ${r.lost} perdidos (${pct}%), goles ${r.gf}–${r.ga}.`
    }[I18N.lang] || `${r.played} matches: ${r.won} won, ${r.drawn} drawn, ${r.lost} lost (${pct}%), goals ${r.gf}–${r.ga}.`)}</span>
      ${d.internationals ? `<span>${d.internationals} of its ${d.members} players have played for their country.</span>` : ""}</p>
    <div class="grid tm-grid">
      <div><h4>The eleven ${d.shape ? `<span class="muted small">· ${esc(d.shape)}, the most-used players</span>` : ""}</h4>
        ${d.lineups_known ? lines : '<p class="muted small">The line-ups of these seasons were not recorded: the players\' records reach back seven seasons.</p>'}
        ${d.bench.length ? `<h4>Next men in</h4>${d.bench.map(teamLine).join("")}` : ""}
        ${d.lineups_known && !d.ratings_known ? '<p class="muted small">Ratings at the time are kept from now on; "now" is today\'s rating.</p>' : ""}</div>
      <div>
        <h4>Season by season</h4><table class="mtable">${d.seasons.map(s => `<tr><td>${s.year}</td><td class="small">${s.finish ? `${s.finish.pos}${ord(s.finish.pos)} in ${esc(s.finish.comp)}` : ""}</td><td class="small">${s.titles.length ? `${ic("trophy")} ` + s.titles.map(esc).join(", ") : ""}</td></tr>`).join("")}</table>
        ${d.mainstay ? `<h4>The mainstay</h4><p><a class="pname" data-card="${esc(d.mainstay.pid)}">${esc(d.mainstay.name)}</a> <span class="muted small">${d.mainstay.regular} season${d.mainstay.regular === 1 ? "" : "s"} as a regular · now ${d.mainstay.with_you ? "with you" : esc(d.mainstay.now)}</span></p>` : ""}
        ${d.scorers.length ? `<h4>Top scorers</h4><p>${d.scorers.map(s => `${esc(s.name)} <b>${s.goals}</b>`).join(" · ")}</p>` : ""}
        ${c ? `<h4>Your ${esc(c.now.club)} of ${c.now.year} against them</h4><table class="mtable tm-cmp">
          <tr class="muted small"><th></th><th>then</th><th>now</th></tr>
          <tr><td>points a match</td><td>${c.then.ppg}</td><td><b>${c.now.ppg}</b></td></tr>
          <tr><td>goals scored a match</td><td>${c.then.gf}</td><td><b>${c.now.gf}</b></td></tr>
          <tr><td>goals conceded a match</td><td>${c.then.ga}</td><td><b>${c.now.ga}</b></td></tr>
          <tr><td>titles a season</td><td>${c.then.titles_per_season}</td><td class="muted small">${c.now.played} matches played</td></tr></table>` : ""}
      </div></div></div>`;
}

async function histTeams(body) {
  const d = await api("/api/history/teams");
  body.innerHTML = `<div class="grid hist-grid">
    <div class="card"><h3>Your great teams${hint("Sides that won big under you. Click one for its page.")}</h3>
      ${d.mine.length ? d.mine.map(teamCard).join("") : '<p class="muted">None yet: win something that matters.</p>'}</div>
    <div class="card"><h3>Great teams around the world${hint("The golden generations of your save.")}</h3>
      ${d.world.map(teamCard).join("") || '<p class="muted">None yet.</p>'}</div></div>
    <div id="team-page"></div>`;
  const open = async id => {
    TEAM_OPEN = id;
    body.querySelectorAll(".team-card").forEach(c => c.classList.toggle("on", c.dataset.team === id));
    const box = $("#team-page");
    box.innerHTML = '<p class="muted">Opening the archive…</p>';
    box.innerHTML = teamPage(await api("/api/history/team?id=" + encodeURIComponent(id)));
    wireHist(box);
    box.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  body.querySelectorAll(".team-card").forEach(c => c.onclick = () => open(c.dataset.team));
  if (TEAM_OPEN) open(TEAM_OPEN);
}


// ------------------------------------------------------------------------------------------ managers (fm/managers.py)
const mgrDate = s => s ? new Date(s.slice(0, 10) + "T12:00:00").toLocaleDateString("en-GB", { month: "short", year: "numeric" }) : "";
const mgrRec = r => `<b>${r.won}</b>W <b>${r.drawn}</b>D <b>${r.lost}</b>L`;
const mgrMeet = (x, clubs) => {
  const res = x.gf > x.ga || (x.gf === x.ga && x.pens && x.pens[0] > x.pens[1]) ? "good" : x.gf < x.ga || (x.gf === x.ga && x.pens && x.pens[0] < x.pens[1]) ? "bad" : "";
  return `<tr><td class="muted small">${esc(x.date)}</td><td class="small">${esc(x.comp)}${x.round ? " · " + esc(x.round) : ""}</td>
    <td class="small nowrap"><b class="mg-${res}">${x.gf}–${x.ga}</b>${x.pens ? ` <span class="muted">(${x.pens[0]}–${x.pens[1]} p)</span>` : ""} <span class="muted">v</span> ${esc(clubs[x.his] || "")}</td></tr>`;
};

async function mgrCard(id) {
  const d = await api("/api/manager?id=" + encodeURIComponent(id));
  if (d.error) return toast(d.error);
  const r = d.record;
  const ov = document.createElement("div");
  ov.className = "cardov";
  ov.innerHTML = `<div class="pcard-wrap matchpop mgpop"><button class="pc-x" title="close">×</button><div class="card">
    <h3>${esc(d.name)}</h3>
    <p class="muted">${esc(d.nat || "")}${d.age ? `, ${d.age}` : ""}${d.former_player ? ` · a former player${d.pid ? ` (<a class="pname" data-card="${esc(d.pid)}" data-tab="career">his playing career</a>)` : ""}` : ""}${d.me ? "" : " ·"}
      ${d.retired ? `retired in ${d.retired}` : d.club ? `manager of <a href="#" data-club="${esc(d.club)}">${esc(d.club_name)}</a>` : "out of work"} · ${d.me ? "prestige" : "standing"} ${Math.round(d.rep)}</p>
    ${d.play ? `<p class="small mg-play">${ic("ball")} ${esc(d.play.text)}${d.play.quality ? ` <span class="muted">As a coach: ${esc(d.play.quality)}.</span>` : ""}</p>` : ""}
    ${r.played ? `<div class="mg-h2h"><div class="muted small">Against you</div>
      <div class="big">${mgrRec(r)} <span class="muted small">in ${r.played} meeting${r.played > 1 ? "s" : ""}${r.finals ? ` · ${r.finals} final${r.finals > 1 ? "s" : ""} (${r.finals_won} yours)` : ""}${r.races ? ` · ${r.races} title race${r.races > 1 ? "s" : ""}` : ""}</span></div>
      ${d.rating >= 4 && r.played >= 3 ? `<div class="riv-born">${ic("swords")} A managerial rivalry: ${d.rating.toFixed(1)}/10</div>` : ""}</div>` : d.me ? "" : '<p class="muted">You have never met.</p>'}
    <h4>Career</h4>${mgrCareer(d)}
    ${d.awards && d.awards.length ? `<h4>Individual prizes</h4>${awardShelf(d.awards)}` : ""}
    <div class="grid mg-grid"><div><h4>Titles</h4>${careerTitles(d.titles, { ...Object.fromEntries(Object.entries(d.clubs).map(([k, n]) => [k, { id: k, name: n, nation: k.startsWith("NAT:") }])), ...d.badges })}</div>
      <div>${d.meetings.length ? `<h4>Your meetings</h4><table class="mtable">${d.meetings.slice(0, 30).map(x => mgrMeet(x, d.clubs)).join("")}</table>` : ""}
      ${d.races.length ? `<h4>Title races</h4><p class="small">${d.races.map(x => `${x.year} ${esc(x.comp)}: ${x.won ? "you won it" : "he won it"} by ${x.gap} point${x.gap === 1 ? "" : "s"}`).join("<br>")}</p>` : ""}</div></div>
  </div></div>`;
  document.body.appendChild(ov);
  ov.onclick = ev => {
    const c = ev.target.closest("[data-club]");
    if (c) { ev.preventDefault(); ov.remove(); return openClub(c.dataset.club); }
    if (ev.target === ov || ev.target.classList.contains("pc-x")) ov.remove();
  };
}

document.addEventListener("click", ev => {
  const a = ev.target.closest("[data-mgr]");
  if (!a) return;
  ev.preventDefault();
  mgrCard(a.dataset.mgr);
});

let MG_SUB = "rivalries", MG_COUNTRY = { rivalries: null, ranking: null };

async function histManagers(body) {
  body.innerHTML = `<div class="card"><div class="subtabs" style="margin-top:0">${[["rivalries", "Rivalries"], ["ranking", "Manager Ranking"]].map(([k, l]) =>
    `<button data-mgs="${k}" class="${MG_SUB === k ? "on" : ""}">${l}</button>`).join("")}</div><div id="mg-sub"><p class="muted">Counting…</p></div></div>`;
  body.querySelectorAll("[data-mgs]").forEach(b => b.onclick = () => { MG_SUB = b.dataset.mgs; histManagers(body); });
  const box = $("#mg-sub");
  return MG_SUB === "ranking" ? mgRanking(box) : mgRivalries(box);
}

const mgWho = s => s.me ? `<a href="#" data-mgr="me"><b>${esc(s.name)}</b></a> <span class="muted small">(you)</span>` : `<a href="#" data-mgr="${esc(s.id)}">${esc(s.name)}</a>`;
const mgWhere = s => s.retired ? '<span class="muted">retired</span>' : s.club_name ? esc(s.club_name) : '<span class="muted">out of work</span>';
const mgCountrySel = (d, worldLabel) => `<select class="mg-country">${[["world", worldLabel], ...d.countries.map(c => [c, c])].map(([v, l]) =>
  `<option value="${esc(v)}" ${d.country === v ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;

async function mgRivalries(box) {
  const [mine, d] = await Promise.all([api("/api/managers/rivals"), api("/api/managers/rivalries?country=" + encodeURIComponent(MG_COUNTRY.rivalries || "world"))]);
  const row = x => `<tr><td><a href="#" data-mgr="${esc(x.id)}">${esc(x.name)}</a> <span class="muted small">${esc(x.nat || "")}</span></td>
    <td class="small">${x.retired ? `<span class="muted">retired</span>` : x.club_name ? esc(x.club_name) : '<span class="muted">out of work</span>'}</td>
    <td class="small">${mgrRec(x.record)} <span class="muted">· ${x.record.played}</span>${x.record.finals ? ` · ${x.record.finals} final${x.record.finals > 1 ? "s" : ""}` : ""}</td>
    <td class="num"><div class="riv-bar"><span style="width:${x.rating * 10}%"></span></div></td><td class="num"><b>${x.rating.toFixed(1)}</b></td></tr>`;
  const pair = x => `<tr class="${x.a.me || x.b.me ? "mg-mine" : ""}"><td>${mgWho(x.a)}<br><span class="muted small">${mgWhere(x.a)}</span></td>
    <td class="small nowrap"><b>${x.won}</b>–<b>${x.drawn}</b>–<b>${x.lost}</b> <span class="muted">· ${x.played}${x.finals ? ` · ${x.finals} final${x.finals > 1 ? "s" : ""}` : ""}${x.races ? ` · ${x.races} race${x.races > 1 ? "s" : ""}` : ""}</span></td>
    <td>${mgWho(x.b)}<br><span class="muted small">${mgWhere(x.b)}</span></td>
    <td class="num"><div class="riv-bar"><span style="width:${x.rating * 10}%"></span></div></td><td class="num"><b>${x.rating.toFixed(1)}</b></td></tr>`;
  box.innerHTML = `<h3>Your managerial rivals${hint("The managers you keep meeting: every match counts, a knockout tie more, a final most, a title race too. It cools when you stop meeting. Their record follows them from club to club.")}</h3>
    <input id="mg-q" placeholder="Look up any manager…" style="max-width:320px"><div id="mg-res"></div>
    <table class="mtable mg-table">${mine.rivals.map(row).join("") || '<tr><td class="muted">No meetings yet.</td></tr>'}</table>
    <h3 style="margin-top:22px">All managerial rivalries${hint("Every pair of managers whose meetings have built a rivalry (4/10 or more, at least three meetings), told the same way as yours: wins–draws–losses from the first manager's side, a shoot-out counted as a win. Their clubs are today's; they may have met elsewhere.")}</h3>
    <p class="muted small">${mgCountrySel(d, "The whole world")} ${d.total} rivalr${d.total === 1 ? "y" : "ies"}${d.total > d.rows.length ? `, the ${d.rows.length} hottest shown` : ""}</p>
    <table class="mtable mg-table">${d.rows.map(pair).join("") || '<tr><td class="muted">No rivalries yet.</td></tr>'}</table>`;
  box.querySelector(".mg-country").onchange = ev => { MG_COUNTRY.rivalries = ev.target.value; mgRivalries(box); };
  let t = null;
  $("#mg-q").oninput = ev => {
    clearTimeout(t);
    t = setTimeout(async () => {
      const q = ev.target.value.trim();
      if (q.length < 2) { $("#mg-res").innerHTML = ""; return; }
      const r = await api("/api/managers/search?q=" + encodeURIComponent(q));
      $("#mg-res").innerHTML = r.results.map(x => `<div class="small"><a href="#" data-mgr="${esc(x.id)}">${esc(x.name)}</a> <span class="muted">${x.retired ? "retired" : esc(x.club_name || "out of work")}</span></div>`).join("");
    }, 200);
  };
}

const mgOrd = n => n + (n % 100 >= 11 && n % 100 <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" })[n % 10] || "th");

async function mgRanking(box) {
  let c = MG_COUNTRY.ranking;
  const d = await api("/api/managers/ranking?country=" + encodeURIComponent(c || ""));
  if (!c && d.mine && d.country !== d.mine) return (MG_COUNTRY.ranking = d.mine, mgRanking(box));
  const P = d.points.titles;
  const rules = `Brasfoot's ranking: points for results plus a bonus for each title, ties broken by titles. Titles: world ${P.world}, continental cup (Libertadores, Champions League…) ${P.continental}, second continental cup (Sul-Americana, Europa League…) ${P.second}, national league ${P.league}, national cup ${P.cup}, state championship ${P.state}, supercup or Recopa ${P.super}, Intertoto ${P.intertoto} for the overall winner and ${P.intertoto2} for each of the other winners, city cup: Rio de Janeiro, Brasília, Buenos Aires, London, Asunción, Montevideo 10, Madrid 9, the others 6 (one group of 4 then a final: 4), state second division ${P.state2}, a stage title 3 to 5 by prestige (Taça Guanabara, Apertura, Clausura 5; Taça Rio, Shield, Premiers' Plate 4; Intermedio, interior titles 3). Results: a win is worth 4 in continental and world competitions, 3 in a first division or a national cup, 2 in a second division, 1 elsewhere, one more away from home (at most 5); an away draw 1 where a win is worth 2 or more. Every result since the save began counts for the manager in charge that day. The world ranking leaves out the state championships (and their stage titles), as Brasfoot's does.`;
  const tl = x => x.list.map(t => `${t.year} ${t.comp} (${t.club_name}): +${t.pts}`).join("\n");
  const row = x => `<tr class="${x.me ? "mg-mine" : ""}"><td class="num muted">${x.rank}</td><td>${mgWho(x)} <span class="muted small">${esc(x.nat || "")}</span></td>
    <td class="small">${x.club_name ? esc(x.club_name) : '<span class="muted">out of work</span>'}</td>
    <td class="small nowrap">${x.rec[0]}W ${x.rec[1]}D ${x.rec[2]}L</td>
    <td class="small nowrap" title="${esc(tl(x))}">${x.titles ? `${ic("trophy")} ${x.titles}` : '<span class="muted">–</span>'}</td>
    <td class="num small muted" title="from results · from titles">${x.match} + ${x.title_pts}</td><td class="num"><b>${x.pts}</b></td></tr>`;
  const me = d.me;
  box.innerHTML = `<h3>Manager Ranking${hint(rules)}</h3>
    <p class="muted small">${mgCountrySel(d, "World ranking (no state championships)")} ${d.total} managers${me ? ` · you are <b>${mgOrd(me.rank)}</b> with ${me.pts} points` : ""}</p>
    <table class="mtable mg-table mg-rank"><tr class="muted small"><th>#</th><th>Manager</th><th>Club</th><th>Record</th><th>Titles</th><th class="num">Results + titles</th><th class="num">Points</th></tr>
    ${d.rows.map(row).join("")}${me && me.rank > d.rows.length ? `<tr><td colspan="7" class="muted">…</td></tr>${row(me)}` : ""}</table>
    ${d.total > d.rows.length ? `<p class="muted small">The first ${d.rows.length} shown.</p>` : ""}`;
  box.querySelector(".mg-country").onchange = ev => { MG_COUNTRY.ranking = ev.target.value; mgRanking(box); };
}
