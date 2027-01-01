// International tab (national tournaments, national ranking, call-ups) and Trophies tab (cabinets and champions).

const fmtDate = d => d ? new Date(d + "T12:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : "";

// The year already appears beside the title on the honours shelves.
function honourName({comp, year}) {
  return comp.endsWith(" " + year) ? comp.slice(0, -String(year).length - 1) : comp;
}

async function viewWorld() {
  const d = await api("/api/intl");
  const tour = t => `<div class="tour ${t.status}"><div class="tour-icon">${trophySvg(t.shape, 50, t.status === "finished" ? "gold" : "silver", t.name)}</div>
    <div class="tour-body"><div class="tour-name">${leagueLogo(t.id, "mid")}${esc(t.name)}</div>
      <div class="muted small">${t.host ? esc(t.host) + " · " : ""}${t.teams} teams · ${fmtDate(t.start)} – ${fmtDate(t.end)}</div>
      ${t.winner ? `<div>Champions: <b>${club(t.winner)}</b></div>` : `<div class="chip ${t.status === "live" ? "live" : ""}">${t.status === "live" ? "being played" : "upcoming"}</div>`}
      ${t.my_players.length ? `<div class="small">Your players: ${t.my_players.map(esc).join(", ")}</div>` : ""}
      <div><a href="#" data-t="${esc(t.id)}">Groups and results ›</a></div></div></div>`;
  view.innerHTML = `<div class="grid">
    <div class="card" style="grid-column:span 2"><h3>International tournaments${hint(`European club football stops every year from ${d.break[0]} to ${d.break[1]}; elsewhere clubs play on through mid-year, stopping only for the Club World Cup and their confederation's international windows. Players called up miss their clubs' matches.`)}</h3>
      <div class="tours">${d.tournaments.map(tour).join("") || '<p class="muted">None this season.</p>'}</div></div>
    <div class="card"><h3>Your players on international duty</h3>
      ${d.duty.length ? `<table>${d.duty.map(x => `<tr><td>${esc(x.player)}</td><td>${flagImg(x.flag)} ${esc(x.nation)}</td><td class="muted small">${esc(x.tournament)}<br>until ${fmtDate(x.to)}</td></tr>`).join("")}</table>` : '<p class="muted">Nobody right now.</p>'}
      ${d.caps.length ? `<h3 style="margin-top:12px">Caps this career</h3><table><tr><th>Player</th><th class="num">Caps</th><th class="num">Goals</th></tr>${d.caps.map(c => `<tr><td>${esc(c.player)}</td><td class="num">${c.caps}</td><td class="num">${c.goals}</td></tr>`).join("")}</table>` : ""}</div>
    <div class="card scroll"><h3>National ranking</h3><table><tr><th>#</th><th>Team</th><th></th><th class="num">Elo</th><th class="num">Titles</th></tr>
      ${d.ranking.map(n => `<tr><td>${n.rank}</td><td>${club(n)}</td><td class="muted small">${esc(n.conf)}</td><td class="num">${n.elo}</td><td class="num">${n.titles || ""}</td></tr>`).join("")}</table></div>
  </div>`;
  view.querySelectorAll("a[data-t]").forEach(a => a.onclick = e => { e.preventDefault(); TAB = "tables"; markTab("tables"); TABLE_YEAR = null; viewTables(a.dataset.t); });
}

function markTab(tab) { document.querySelectorAll("#tabs button").forEach(b => b.classList.toggle("on", b.dataset.tab === tab)); }

async function viewTrophies() {
  const d = await api("/api/trophies");
  if (TAB !== "trophies" || document.body.classList.contains("athome")) return;
  const cabinet = (name, items, empty) => `<section class="cabinet">
    <header><h2>${esc(name)}</h2><span>${items.length} title${items.length === 1 ? "" : "s"}</span></header>
    <div class="awards">${items.map(t => `<article class="award">
      <div class="award-art">${trophySvg(t.shape,106,"gold",t.comp)}</div>
      <div><strong>${t.year}</strong><b>${leagueLogo(t.id)}${esc(honourName(t))}</b>${t.club ? esc(t.club) : ""}${t.note ? `<div>${esc(t.note)}</div>` : ""}</div>
    </article>`).join("") || `<div class="no-award">${trophySvg("cup",82,"silver")}<span>${empty}</span></div>`}</div></section>`;
  const winners = e => `<div class="champs"><div class="champs-head">${trophySvg(e.shape,54,"gold",e.id)}${leagueLogo(e.id, "mid")}<div><b>${esc(trophyBook[e.id]?.[0]?.startsWith(e.name + " ") ? trophyBook[e.id][0] : e.name)}</b>
    <div class="muted small">${e.country ? esc(e.country)+" · " : ""}${e.winners.length} ${e.id === "X-INTERTOTO" ? "winner" : "edition"}${e.winners.length === 1 ? "" : "s"}</div></div></div>
    <table>${e.winners.map(w => `<tr><td>${w.year}</td><td><b>${w.winner ? club(w.winner) : "?"}</b></td><td class="muted small">${w.runner_up ? "beat " + esc(w.runner_up.name) : ""}${w.host ? `<div>Host · ${esc(w.host)}</div>` : ""}</td></tr>`).join("")}</table></div>`;
  const countries = [...new Set(d.domestic.map(e => e.country))].sort();
  const sections = [["domestic","Leagues & cups"],["club_intl","World & continental"],["national","National teams"]].filter(([k]) => d[k].length);
  view.innerHTML = `<div class="page-title"><h1>Trophy cabinet</h1><span>Since 2027</span></div>
    <div class="cabinets">${cabinet("Manager honours",d.manager,"Your first title will appear here.")}
    ${d.club_name ? cabinet(d.club_name, d.club, "No club titles in this career yet.") : ""}</div>
    <section class="honours"><div class="archive-head"><h2>Champions</h2>
      ${sections.map(([k,label]) => `<button data-section="${k}">${label}</button>`).join("")}
      ${countries.length ? `<select aria-label="Country" id="tcountry">${countries.map(c => `<option value="${esc(c)}" ${c === S.club?.country ? "selected" : ""}>${esc(c || "Other")}</option>`).join("")}</select>` : ""}
      <select id="tlevel" aria-label="Competition level"></select>
      <select id="tcup" aria-label="Competition"></select>
    </div><div class="champs-grid" id="winners"></div></section>`;
  const level = (key,e) => {
    if (key === "domestic") {
      if (e.shape === "shield" || /^BRA-[A-Z]{2}-\d/.test(e.id) || e.id === "X-STATES") return "State competitions";
      if (/^(BRA-(RIO|PAULISTA|FGF|SSE|NE|NORTE|COESTE|VERDE)|X-(INICIO|SULMINAS|RIOSP|CITY-))/.test(e.id)) return "Regional competitions";
      return e.shape === "plate" ? "National leagues" : "National cups";
    }
    if (e.shape === "globe" || e.category === "world" || /^(W-)?(WORLDCUP|CLUBWC|CONFED)$/.test(e.id)) return "World competitions";
    if (e.id === "FINALISSIMA") return "Intercontinental";
    return "Continental competitions";
  };
  const options = (select, title, list) => {
    select.replaceChildren(new Option(title, ""), ...list.map(([v,t]) => new Option(t,v)));
  };
  const change = (key, reset = true) => {
    view.querySelectorAll("[data-section]").forEach(b => b.setAttribute("aria-pressed", b.dataset.section === key));
    if ($("#tcountry")) $("#tcountry").hidden = key !== "domestic";
    const pool = (d[key] || []).filter(e => key !== "domestic" || e.country === $("#tcountry")?.value);
    const levels = [...new Set(pool.map(e => level(key,e)))];
    if (reset) options($("#tlevel"), "All levels", levels.map(l => [l,l]));
    const filtered = pool.filter(e => !$("#tlevel").value || level(key,e) === $("#tlevel").value);
    options($("#tcup"), "All competitions", filtered.map(e => [e.id, e.name]));
    $("#tcup").hidden = $("#tlevel").hidden = !pool.length;
    const render = () => {
      $("#winners").innerHTML = filtered.filter(e => !$("#tcup").value || e.id === $("#tcup").value).map(winners).join("")
        || '<p class="muted">Results appear as competitions finish.</p>';
    };
    $("#tlevel").onchange = () => change(key,false);
    $("#tcup").onchange = render;
    render();
  };
  view.querySelectorAll("[data-section]").forEach(b => b.onclick = () => change(b.dataset.section));
  if ($("#tcountry")) $("#tcountry").onchange = () => change("domestic");
  change(sections[0]?.[0]);
}

// ---------------------------------------------------------------- My Career: every club managed
async function viewMyCareer() {
  const d = await api("/api/mycareer");
  const t = d.totals;
  const dLong = s => new Date(s + "T12:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  const span = days => days >= 365 ? `${(days / 365.25).toFixed(1)} years` : days >= 60 ? `${Math.round(days / 30.4)} months` : `${days} days`;
  const rec = r => `<b>${r[0]}</b>W <b>${r[1]}</b>D <b>${r[2]}</b>L`;
  const res = c => c.result === "winners" || c.result.startsWith("1st of") ? `<b class="pos-good">${esc(c.result)}</b>` : esc(c.result);
  const spell = s => `<div class="card mc-spell ${s.current ? "mc-now" : ""}">
    <div class="row" style="gap:12px">${s.club.badge ? `<img src="${s.club.badge}" class="hcrest" alt="">` : '<span class="nobadge"></span>'}
      <div><h3 style="margin:0">${esc(s.name)}${s.current ? ' <span class="chip">current</span>' : ""}</h3>
        <div class="muted small">${esc(s.country || "")} · ${dLong(s.from)} – ${s.to ? dLong(s.to) : "today"} · ${span(s.days)}</div></div>
      <div class="spacer"></div>
      <div class="mc-stats"><span>${s.games} games</span><span>${rec(s.record)}</span>${s.win_pct != null ? `<span><b>${s.win_pct}%</b> won</span>` : ""}
        ${s.gf || s.ga ? `<span>goals <b>${s.gf}</b>–<b>${s.ga}</b></span>` : ""}</div></div>
    ${s.titles.length ? `<div class="shelf mc-shelf">${s.titles.map(x => `<div class="trophy">${trophySvg(x.shape, 68, "gold", x.comp)}<div class="tname small">${esc(honourName(x))}</div><div class="muted small">${x.year}</div></div>`).join("")}</div>` : ""}
    <table class="mc-seasons"><tr><th>Season</th><th>Competitions</th><th class="num">W-D-L</th><th class="num">Goals</th><th>Best win</th></tr>
      ${s.seasons.map(se => `<tr><td>${se.year}${se.partial ? ' <span class="muted small">(part)</span>' : ""}</td>
        <td>${se.comps.map(c => `${esc(c.comp)}: ${res(c)}`).join("<br>")}</td>
        <td class="num">${se.wdl.join("-")}</td><td class="num">${se.gf}–${se.ga}</td>
        <td class="small">${se.best_win ? `${se.best_win.score} ${se.best_win.home ? "v" : "at"} ${esc(se.best_win.opp)}` : ""}</td></tr>`).join("") ||
        '<tr><td colspan="5" class="muted">No archived matches for this spell.</td></tr>'}</table>
    ${s.current ? "" : `<div class="muted small">${s.reason ? "Ended: " + esc(s.reason) + " · " : ""}${s.board != null ? `board ${s.board} · fans ${s.fans} when you left` : ""}</div>`}</div>`;
  view.innerHTML = `<div class="card"><h3>My career</h3>
      <div class="mc-stats big"><span>Prestige <b>${d.prestige}</b></span><span><b>${t.clubs}</b> club${t.clubs === 1 ? "" : "s"} since ${t.since ? t.since.slice(0, 4) : "?"}</span>
        <span><b>${t.games}</b> games</span><span>${rec(t.record)}</span>${t.win_pct != null ? `<span><b>${t.win_pct}%</b> won</span>` : ""}
        <span><b>${t.titles}</b> title${t.titles === 1 ? "" : "s"}</span></div></div>
    ${d.awards && d.awards.length ? `<div class="card"><h3>Individual prizes</h3>${awardShelf(d.awards)}</div>` : ""}
    ${d.spells.map(spell).join("")}`;
}

// ---------------------------------------------------------------- competition pages: brackets, zones, results
const FX = {};          // fixtures shown in a bracket, by key, for their match reports

function matchOverlay(fx) {
  const ov = document.createElement("div");
  ov.className = "cardov";
  ov.innerHTML = `<div class="pcard-wrap matchpop"><button class="pc-x" title="close">×</button>${matchHtml(fx)}</div>`;
  document.body.appendChild(ov);
  ov.onclick = ev => { if (ev.target === ov || ev.target.classList.contains("pc-x")) ov.remove(); };
}

const dShort = d => d ? new Date(d + "T12:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short" }) : "";

function tieBox(t, cid, r, k, final, series) {
  const legs = t.legs || [];
  const two = legs.length > 1;
  const goals = (f, id) => f.played ? (f.home.id === id ? f.hg : f.ag) : null;
  // a best-of-three: games won (a level game is won on penalties), not goals
  const wonGame = (f, id) => f.played && (f.hg !== f.ag ? (f.hg > f.ag) === (f.home.id === id)
    : f.pens && (f.pens[0] > f.pens[1]) === (f.home.id === id));
  const agg = id => legs.every(f => !f.played) ? "" : series ? legs.filter(f => wonGame(f, id)).length
    : legs.reduce((s, f) => s + (goals(f, id) ?? 0), 0);
  const last = legs[legs.length - 1];
  const pens = !series && last && last.pens ? (last.home.id === t.a.id ? last.pens : [last.pens[1], last.pens[0]]) : null;
  const row = (team, side) => {
    const won = t.winner === team.id, lost = t.winner && !won;
    const legCells = two ? legs.map((f, i) => { const key = `${cid}:${r}:${k}:${i}`; FX[key] = f;
      return `<a href="#" class="lg ${f.played ? "" : "todo"}" data-fx="${key}" title="${f.played ? "match report" + (f.pens ? ` (penalties ${f.pens[0]}-${f.pens[1]})` : "") : dShort(f.date)}">${f.played ? goals(f, team.id) + (series && f.pens && wonGame(f, team.id) ? "<sup>p</sup>" : "") : "·"}</a>`; }).join("") : "";
    const main = two ? `<b class="agg">${agg(team.id)}</b>` : (() => { const f = legs[0]; if (!f) return `<b class="agg"></b>`;
      const key = `${cid}:${r}:${k}:0`; FX[key] = f; return `<a href="#" class="agg" data-fx="${key}">${f.played ? goals(f, team.id) : ""}</a>`; })();
    return `<div class="trow ${won ? "win" : ""} ${lost ? "out" : ""}"><span class="tn">${club(team)}</span>${legCells}${main}
      ${pens ? `<span class="pens">${side === 0 ? pens[0] : pens[1]}</span>` : ""}</div>`;
  };
  const foot = legs.length ? (legs.some(f => !f.played) ? legs.map(f => dShort(f.date)).join(" · ") : (pens ? "on penalties" : series ? "best of three" : two ? "aggregate" : ""))
    : "";
  return `<div class="tbox ${final ? "final" : ""}">${row(t.a, 0)}${row(t.b, 1)}${foot ? `<div class="tfoot">${foot}</div>` : ""}</div>`;
}

function tbdBox(days) {
  return `<div class="tbox tbd"><div class="trow"><span class="tn muted">to be decided</span></div><div class="trow"><span class="tn muted">to be decided</span></div>
    <div class="tfoot">${days.map(dShort).join(" · ")}</div></div>`;
}

function koHtml(s, cid) {
  const first = s.prelim ? 1 : 0;
  let html = `<h3 style="margin-top:16px">${esc(s.name)}</h3>`;
  if (s.prelim) {
    const r0 = s.rounds[0] || [];
    html += `<h4>${esc(s.round_names[0])} <span class="muted small">${s.round_days[0].map(dShort).join(" · ")}</span></h4>
      <div class="playoffs">${r0.length ? r0.map((t, k) => tieBox(t, cid, 0, k)).join("") : Array.from({ length: s.ties_per_round[0] }, () => tbdBox(s.round_days[0])).join("")}</div>`;
  }
  const cols = [];
  for (let r = first; r < s.round_names.length; r++) {
    const drawn = s.rounds[r];
    const final = r === s.round_names.length - 1;
    const boxes = drawn ? drawn.map((t, k) => tieBox(t, cid, r, k, final, s.series && s.series[r])).join("")
      : Array.from({ length: s.ties_per_round[r] }, () => tbdBox(s.round_days[r])).join("");
    cols.push(`<div class="bcol"><div class="bhead">${esc(s.round_names[r])}<div class="muted small">${s.round_days[r].map(dShort).join(" · ")}</div></div><div class="bties">${boxes}</div></div>`);
  }
  cols.push(`<div class="bcol champ"><div class="bhead">Champion</div><div class="bties"><div class="champbox">${trophySvg(/CLUBWC|INTERCONTINENTAL|WORLDCUP/.test(cid) ? "globe" : "big", 82, s.champion ? "gold" : "silver", cid)}
    <div>${s.champion ? `<b>${club(s.champion)}</b>` : '<span class="muted">to be decided</span>'}</div></div></div></div>`);
  return html + `<div class="bracket">${cols.join("")}</div>`;
}

function resultsHtml(s, cid, sk) {
  if (!s.matchdays || !s.matchdays.length) return "";
  const played = s.matchdays.filter(m => m.games.some(g => g.played));
  const cur = played.length ? played[played.length - 1].round : 1;
  return `<div class="results" data-sk="${sk}"><h4>Results <select class="mdsel">${s.matchdays.map(m => `<option value="${m.round}" ${m.round === cur ? "selected" : ""}>Matchday ${m.round} · ${dShort(m.date)}</option>`).join("")}</select></h4>
    <div class="mdgames"></div></div>`;
}

function wireResults(t, cid) {
  view.querySelectorAll(".results").forEach(box => {
    const s = t.stages[+box.dataset.sk];
    const draw = () => {
      const md = s.matchdays.find(m => m.round === +box.querySelector(".mdsel").value);
      box.querySelector(".mdgames").innerHTML = md.games.map(g => `<div class="tie"><span>${club(g.home)}</span>
        <span class="num">${g.played ? `<a href="#" data-gi="${g.i}">${g.hg} – ${g.ag}</a>` : `<span class="muted small">${dShort(g.date)}</span>`}</span><span>${club(g.away)}</span></div>`).join("");
      box.querySelectorAll("a[data-gi]").forEach(a => a.onclick = async e => { e.preventDefault();
        matchOverlay(await api(`/api/fixture?comp=${encodeURIComponent(cid)}&i=${a.dataset.gi}` + (TABLE_YEAR ? `&year=${TABLE_YEAR}` : ""))); });
    };
    box.querySelector(".mdsel").onchange = draw; draw();
  });
  view.querySelectorAll("a[data-fx]").forEach(a => a.onclick = e => { e.preventDefault(); const f = FX[a.dataset.fx]; if (f && f.played) matchOverlay(f); });
}
