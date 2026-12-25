// Individual prizes (fm/awards.py): the Prizes page (Office), a prize's past winners, and the pieces the other pages use:
// the prizes on a player's or a manager's card, on My Career and beside a competition's table.
const AW_ICON = { best: "ball", marks: "ball", fans: "people", goals: "boot", goalsbr: "boot", shoe: "boot", shoebr: "boot", assists: "target",
  glove: "glove", zamora: "glove", gk: "glove", young: "sprout", df: "medal", mf: "medal", fw: "medal", final: "medal", coach: "briefcase", xi: "pitch", xi442: "pitch" };
const awName = x => x.own ? `<span data-raw>${esc(x.n)}</span>` : `<span>${esc(x.n)}</span>`;
const awWho = e => e.id === "ME" ? `<b data-raw>${esc(e.name)}</b>` : /^M\d+$/.test(e.id) ? `<a class="pname" href="#" data-mgr="${esc(e.id)}" data-raw>${esc(e.name)}</a>`
  : e.gone ? `<span data-raw>${esc(e.name)}</span>` : `<a class="pname" data-card="${esc(e.id)}" data-tab="titles" data-raw>${esc(e.name)}</a>`;
const awVal = (e, unit) => e.v == null ? "" : ` <span class="aw-v">${unit === "goals" ? `${e.v} goal${e.v === 1 ? "" : "s"}` : unit === "assists" ? `${e.v} assist${e.v === 1 ? "" : "s"}`
  : unit === "sheets" ? `${e.v} clean sheet${e.v === 1 ? "" : "s"}` : unit === "ratio" ? `${e.v.toFixed(2)} conceded per match` : unit === "mark" ? `average mark ${e.v.toFixed(2)}` : `${+e.v} points`}</span>`;

function awRow(x, past) {
  const xi = x.w === "xi" || x.w === "xi442";
  const head = `<div class="aw-n">${past ? `<button class="linkbtn" data-past="${esc(x.n)}" data-by="${esc(x.by)}" title="Every winner">${awName(x)}</button>` : awName(x)}${x.by ? ` <span class="muted small" data-raw>${esc(x.by)}</span>` : ""}</div>`;
  if (xi) return `<div class="aw-row aw-xi"><span class="aw-i">${ic(AW_ICON[x.w])}</span><div>${head}<div class="aw-team">${x.win.map(e =>
    `<div class="${e.mine ? "aw-mine" : ""}"><span class="muted small aw-pos">${esc(e.v)}</span>${e.club ? crest(e.club) : ""}${awWho(e)}</div>`).join("")}</div></div></div>`;
  return `<div class="aw-row"><span class="aw-i">${ic(AW_ICON[x.w] || "medal")}</span><div>${head}
    ${x.win.map(e => `<div class="aw-w ${e.mine ? "aw-mine" : ""}">${awWho(e)}${e.club ? ` ${club(e.club)}` : ""}${awVal(e, x.unit)}</div>`).join("")}
    ${x.next.length ? `<div class="muted small aw-next">${x.next.map((e, i) => `${x.win.length + i + 1}. ${awWho(e)}${e.v != null ? ` (${+e.v})` : ""}`).join(" · ")}</div>` : ""}</div></div>`;
}

let AW_YEAR = null, AW_REGION = null, AW_PART = "comps";
async function viewAwards() {
  const q = new URLSearchParams();
  if (AW_YEAR) q.set("year", AW_YEAR);
  if (AW_REGION) q.set("region", AW_REGION);
  const d = await api("/api/awards?" + q);
  if (TAB !== "awards" || document.body.classList.contains("athome")) return;
  const card = c => `<section class="card aw-card" data-comp="${esc(c.id)}"><h3>${esc(c.name)}${c.open ? ' <span class="chip">under way: who leads</span>' : ""}</h3>
    ${c.list.map(x => awRow(x, !c.open)).join("") || '<p class="muted">Nobody yet.</p>'}</section>`;
  view.innerHTML = `<div class="page-title"><h1>Individual prizes</h1><span>Since 2027</span></div>
    <div class="card aw-bar"><div class="row"><div class="subtabs aw-parts"><button data-part="comps">By competition</button><button data-part="year">Prizes of the year</button></div>
      <select id="aw-year" aria-label="Season">${d.years.map(y => `<option ${y === d.year ? "selected" : ""}>${y}</option>`).join("")}</select>
      <select id="aw-region" aria-label="Country">${d.regions.map(r => `<option value="${esc(r)}" ${r === d.region ? "selected" : ""}>${esc(r)}</option>`).join("")}</select>
      <span class="muted small">Click a prize to see everyone who won it.</span></div>
      ${d.est ? '<p class="muted small">These prizes were worked out later, from the results this save keeps: the goals are exact, the votes are an estimate.</p>' : ""}</div>
    <div class="aw-grid" data-in="comps">${d.comps.map(card).join("") || '<section class="card"><p class="muted">The prizes appear as the competitions end.</p></section>'}</div>
    <div data-in="year">${d.world.length ? `<section class="card aw-card aw-world" data-comp="YEAR">${d.world.map(x => awRow(x, true)).join("")}</section>`
      : '<section class="card"><p class="muted">The Ballon d\'Or is given on 27 October, The Best on 16 December, and most of the others on 30 December.</p></section>'}</div>`;
  const part = k => {
    AW_PART = k;
    view.querySelectorAll("[data-part]").forEach(b => b.classList.toggle("on", b.dataset.part === k));
    view.querySelectorAll("[data-in]").forEach(x => x.hidden = x.dataset.in !== k);
    $("#aw-region").hidden = k !== "comps";
  };
  view.querySelectorAll("[data-part]").forEach(b => b.onclick = () => part(b.dataset.part));
  part(AW_PART);
  $("#aw-year").onchange = e => { AW_YEAR = e.target.value; viewAwards(); };
  $("#aw-region").onchange = e => { AW_REGION = e.target.value; viewAwards(); };
  view.querySelectorAll("[data-past]").forEach(b => b.onclick = () => awPast(b.closest("[data-comp]").dataset.comp, b.dataset.past, b.dataset.by, b.querySelector("span").hasAttribute("data-raw")));
}

async function awPast(comp, n, by, own) {
  const d = await api("/api/awards/past?" + new URLSearchParams({ comp, n, by }));
  const ov = document.createElement("div");
  ov.className = "cardov";
  ov.innerHTML = `<div class="pcard-wrap matchpop aw-past"><button class="pc-x" title="close">×</button><div class="card"><h3>${awName({ n, own })}</h3>
    <p class="muted small">${d.comp ? esc(d.comp) : ""}${d.comp && by ? " · " : ""}<span data-raw>${esc(by)}</span></p>
    <table class="mtable">${d.years.map(y => `<tr><td><b>${y.year}</b></td><td>${y.xi ? `<span class="small">${y.win.map(awWho).join(", ")}</span>`
      : y.win.map(e => `<div class="${e.mine ? "aw-mine" : ""}">${awWho(e)}${e.club ? ` ${club(e.club)}` : ""}${awVal(e, y.unit)}</div>`).join("")}</td></tr>`).join("")}</table></div></div>`;
  document.body.appendChild(ov);
  ov.addEventListener("click", ev => { if (ev.target === ov || ev.target.closest(".pc-x, [data-card], [data-mgr], [data-club]")) ov.remove(); });
}

// a player's or a manager's prizes: each once, with its years ([{year, club, n, own, comp}])
function awardShelf(list) {
  if (!list || !list.length) return "";
  const by = new Map();
  list.forEach(a => { const k = a.n + "|" + a.comp; if (!by.has(k)) by.set(k, { ...a, years: [] }); by.get(k).years.push(a.year); });
  return `<div class="cr-tlist aw-shelf">${[...by.values()].sort((a, b) => b.fame * b.years.length - a.fame * a.years.length).map(a => `<div class="cr-title"><span class="aw-i">${ic("medal")}</span>
    <div><b>${awName(a)}</b>${a.years.length > 1 ? ` <span class="chip gold">${a.years.length}×</span>` : ""}<div class="muted small">${a.comp ? `<span>${esc(a.comp)}</span> · ` : ""}${a.years.sort((x, y) => x - y).join(", ")}</div></div></div>`).join("")}</div>`;
}
// the prizes of one season and club, under its row in the career (the greatest first)
const awardsIn = (list, year, clubId) => {
  const l = (list || []).filter(a => a.year === year && a.club === clubId);
  return l.length ? `<div class="cr-won aw-won small">${ic("medal")} <span>${l.map(a => awName(a) + (a.own ? "" : ` <span class="muted">(<span>${esc(a.comp)}</span>)</span>`)).join(" · ")}</span></div>` : "";
};
// a competition's prizes, beside its table: the winners alone
const awardsCard = (list, year, region) => !list || !list.length ? "" : `<div class="card lead aw-side"><h3>Individual prizes</h3><table>${list.filter(x => !x.w.startsWith("xi")).map(x =>
    `<tr><td><div class="small muted">${awName(x)}</div>${x.win.map(e => `<div class="${e.mine ? "aw-mine" : ""}">${awWho(e)} ${e.club ? crest(e.club) : ""}</div>`).join("")}</td></tr>`).join("")}</table>
  <button class="linkbtn small" onclick="AW_PART='comps';AW_YEAR=${+year};AW_REGION='${esc(region || "")}';show('awards')">All the prizes ▸</button></div>`;
