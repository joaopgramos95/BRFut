// The careers: the Career and Titles pages of a player's card (fm/careers.py), and the same tables for managers
// (fm/managers.py), laid out as Brasfoot does: the career total first, then a row per club, the counts under icons.
const CR_COLS = [["apps", "pitch", "Matches"], ["goals", "ball", "Goals"], ["assists", "boot", "Assists"], ["yellow", "yellow", "Yellow cards"],
  ["red", "red", "Red cards"], ["injuries", "injury", "Injuries"]];
const crSecond = ' <span class="chip">B team</span>';
const crYouth = ' <span class="chip">youth</span>';
const crUnknown = '<span class="cr-unk">unknown</span>';
const crYears = c => !c.from && !c.to ? crUnknown : c.open ? `${c.from || c.to}–${crUnknown}` : !c.from ? `${crUnknown}–${c.to}` : c.from === c.to ? `${c.from}` : `${c.from}–${c.to}`;
const crSpan = ([a, b]) => !a ? `<span>until ${b}</span>` : `<span>${a === b ? a : `${a}–${b}`}</span>`;
const crGap = s => `<tr class="cr-gap"><td>${crSpan([s.from, s.to])}</td><td colspan="8">${crUnknown}</td></tr>`;
const crClub = (id, names, name) => { const c = names[id];
  return !c && name ? `<span class="cr-club"><span data-raw>${esc(name)}</span></span>` : c ? `<span class="cr-club" ${c.nation ? "" : `data-club="${esc(id)}"`}>${crest(c)}<span data-raw>${esc(c.name)}</span></span>` : '<span class="muted">?</span>'; };
// the matches: ~ where rebuilt from the season's minutes, + where some seasons are no longer known, – where none is
// before the game only matches, goals and sometimes assists are known: the other counts are "at least" there (+)
const crPart = (r, k) => k === "goals" ? r.gpart : k === "assists" ? r.apart : r.more;
const crNum = (r, k) => k !== "apps" && r[k] == null ? '<span class="muted">–</span>'
  : k !== "apps" ? (r[k] ? `${r[k]}${crPart(r, k) ? "+" : ""}` : `<span class="muted">${crPart(r, k) ? "–" : 0}</span>`)
  : r.apps == null ? '<span class="muted">–</span>' : `${r.est ? '<span class="muted">~</span>' : ""}${r.apps}${r.part ? "+" : ""}`;
const crCells = r => CR_COLS.map(([k]) => `<td class="num">${crNum(r, k)}</td>`).join("");
const crCup = (n, more) => `<td class="num">${n ? `<b class="cr-cups">${ic("trophy")} ${n}${more ? "+" : ""}</b>` : `<span class="muted">${more ? "–" : 0}</span>`}</td>`;
const crHead = (first, last) => `<tr class="cr-icons">${first}${CR_COLS.map(([k, i, l]) => `<th class="num cr-${k}" title="${l}">${ic(i)}</th>`).join("")}${last}</tr>`;

function careerPage(d) {
  if (!d.seasons.length && !d.before.length) return `<p class="muted">No official matches yet.</p>`;
  const cups = `<th class="num" title="Titles">${ic("trophy")}</th>`;
  return `<div class="cr-scroll"><table class="mtable cr-table">${crHead("<th>Club</th><th>Years</th>", cups)}
      <tr class="cr-total"><td colspan="2">Career total</td>${crCells(d.total)}${crCup(d.total.titles, d.total.more)}</tr>
      ${d.clubs.map(c => c.unknown ? `<tr class="cr-gap"><td>${crUnknown}</td><td class="small" colspan="8">${c.unknown.map(crSpan).join(", ")}</td></tr>`
        : `<tr><td>${crClub(c.club, d.names, c.name)}${c.youth ? crYouth : ""}</td><td class="small nowrap">${crYears(c)}</td>${crCells(c)}${crCup(c.titles, c.more)}</tr>`).join("")}
      ${d.nation ? `<tr><td><span class="cr-club">${flagOf(d)}<span>${esc(d.nation.name)}</span></span></td><td class="small muted">National team</td>
        <td class="num">${d.nation.caps}</td><td class="num">${d.nation.goals}</td><td colspan="4"></td>${crCup(d.titles.filter(t => t.club === d.nation.id).length, d.nation.more)}</tr>` : ""}</table></div>
    <h4>Season by season</h4>
    <div class="cr-scroll"><table class="mtable cr-table cr-seasons">${crHead("<th>Year</th><th>Club</th>", `<th class="num" title="Average rating">${ic("star")}</th>`)}
      ${d.seasons.map(s => s.unknown ? crGap(s) : `<tr><td><b>${s.year}</b></td><td>${crClub(s.club, d.names)}${s.loan ? ' <span class="chip">loan</span>' : ""}
        ${s.titles.map(t => `<div class="cr-won small">${ic("trophy")} <span>${esc(t)}</span></div>`).join("")}${awardsIn(d.awards, s.year, s.club)}</td>${crCells(s)}<td class="num">${s.rating ? s.rating.toFixed(2) : '<span class="muted">–</span>'}</td></tr>`).join("")}
      ${d.before.map(s => s.unknown ? crGap(s)
        : `<tr><td><b>${crYears(s)}</b></td><td>${crClub(s.club, d.names, s.name)}${s.youth ? crYouth : s.second ? crSecond : ""}${s.loan ? ' <span class="chip">loan</span>' : ""}</td>${crCells(s)}<td class="num"><span class="muted">–</span></td></tr>`).join("")}</table></div>
    ${d.before.some(s => !s.unknown) ? `<p class="muted small">${d.before.some(s => s.ogol) ? "The years before 2027 come from ogol.com.br: matches, goals and assists in all competitions, and no titles. A + means that part of the number is not known."
      : "The years before 2027 come from Wikidata: league matches and goals only, and no titles. A + means that part of the number is not known."}</p>` : ""}
    ${d.total.est ? `<p class="muted small">The seasons before ${d.from} were put together from the results this save keeps: the matches with ~ are approximate, and – means they are no longer known.</p>` : ""}
    ${d.manager ? `<p><button class="linkbtn" data-mgr="${esc(d.manager)}">His career as a manager ▸</button></p>` : ""}`;
}
const flagOf = d => { const n = d.names[d.nation.id]; return n && n.flag ? `<span class="flag">${flagImg(n.flag)}</span>` : ""; };

// titles by club: each competition once, with its years
function careerTitles(titles, names) {
  if (!titles.length) return `<p class="muted">No titles yet.</p>`;
  const by = new Map();
  titles.forEach(t => { if (!by.has(t.club)) by.set(t.club, new Map()); const m = by.get(t.club); m.set(t.comp, [...(m.get(t.comp) || []), t.year]); });
  return [...by].map(([club, comps]) => `<div class="cr-tclub"><h4>${crClub(club, names)} <b class="cr-cups">${ic("trophy")} ${[...comps.values()].reduce((a, y) => a + y.length, 0)}</b></h4>
    <div class="cr-tlist">${[...comps].sort((a, b) => b[1].length - a[1].length).map(([comp, ys]) => `<div class="cr-title">${trophySvg("cup", 34, "gold", comp)}
      <div><b>${esc(comp)}</b>${ys.length > 1 ? ` <span class="chip gold">${ys.length}×</span>` : ""}<div class="muted small">${ys.slice().sort((a, b) => a - b).join(", ")}</div></div></div>`).join("")}</div></div>`).join("");
}

// the tabs of a player's card (openCard, live.js)
function cardTabs(ov, id, first) {
  let data = null;
  const show = async tab => {
    ov.querySelectorAll(".pc-tabs button").forEach(b => b.classList.toggle("on", b.dataset.pct === tab));
    ov.querySelectorAll(".pc-page").forEach(x => x.hidden = x.dataset.page !== tab);
    if (tab === "attributes") return;
    if (tab === "person") return personPage(ov.querySelector('.pc-page[data-page="person"]'), id, ov);
    const box = ov.querySelector(`.pc-page[data-page="${tab}"]`);
    if (!data) { box.innerHTML = '<p class="muted">Loading…</p>'; data = await api("/api/player/career?id=" + encodeURIComponent(id)); }
    if (data.error) return void (box.innerHTML = '<p class="muted">No official matches yet.</p>');
    box.innerHTML = tab === "career" ? careerPage(data) : (data.awards && data.awards.length ? `<h4>Individual prizes</h4>${awardShelf(data.awards)}<h4>Titles</h4>` : "") + careerTitles(data.titles, data.names);
  };
  ov.querySelectorAll(".pc-tabs button").forEach(b => b.onclick = () => show(b.dataset.pct));
  ov.addEventListener("click", ev => { if (ev.target.closest(".cr-club[data-club], [data-mgr]")) ov.remove(); });
  if (first && first !== "attributes") show(first);
}

// a manager's jobs and the titles in each (mgrCard, history.js)
function mgrCareer(d) {
  const T = d.totals, pct = r => { const n = r[0] + r[1] + r[2]; return n ? Math.round(100 * (r[0] + r[1] / 3) / n) + "%" : "–"; };
  const cells = r => `<td class="num">${r[0] + r[1] + r[2]}</td><td class="num">${r[0]}</td><td class="num">${r[1]}</td><td class="num">${r[2]}</td><td class="num">${pct(r)}</td>`;
  if (!d.career.length) return '<p class="muted">No jobs yet.</p>';
  return `<div class="cr-scroll"><table class="mtable cr-table"><tr><th>Club</th><th>From – to</th><th class="num">Matches</th><th class="num" title="Matches won">W</th><th class="num" title="Matches drawn">D</th>
      <th class="num" title="Matches lost">L</th><th class="num" title="points won, of all those played for">Points</th><th class="num" title="Titles">${ic("trophy")}</th></tr>
    <tr class="cr-total"><td colspan="2">Career total</td>${cells(T.rec)}${crCup(T.titles)}</tr>
    ${d.career.map(c => `<tr><td>${d.badges[c.club] ? crClub(c.club, d.badges) : esc(c.name)}</td>
      <td class="small"><span class="nowrap">${mgrDate(c.from)} – ${c.to ? mgrDate(c.to) : "now"}</span>${c.reason ? `<div class="muted">${esc(c.reason)}</div>` : ""}</td>${cells(c.rec)}${crCup(c.won.length)}</tr>`).join("")}</table></div>`;
}
