// Clubs tab: look any club up (browse by country and league, or search) and see its page and players.

let CLUB_BACK = null;          // the club list the user came from, to return to it
let CL_Q = "";                 // the player searched here, and his list (playersearch.js)
const CL_LIST = { sort: "rating", up: false, page: 1, per: 25 };

async function viewClubs() {
  view.innerHTML = `<div class="card"><h3>Players</h3><div class="row"><input id="pl-q" placeholder="Any player in the game" value="${esc(CL_Q)}" style="min-width:260px"><button id="pl-go">Search</button></div><div id="pl-hits"></div></div>
    <div class="card"><h3>Clubs${hint("Any club in the game: browse this season's leagues or search by name. Click a club, a player for his card.")}</h3><div id="cl-picker"></div></div>`;
  const load = playerTable($("#pl-hits"), CL_LIST, { params: () => ({ q: CL_Q, mine: 1 }), cols: () => ["name", "pos", "age", "rating", "potential", "club", "value", "wage", "until"] });
  const ps = () => { CL_Q = $("#pl-q").value.trim(); if (CL_Q) load(1); else $("#pl-hits").innerHTML = ""; };
  $("#pl-go").onclick = ps; typeSearch($("#pl-q"), ps);
  if (CL_Q) load(CL_LIST.page);
  await clubPicker($("#cl-picker"), c => { CLUB_BACK = true; openClub(c.id); }, "View", { keep: true, map: "clubs" });
  view.insertAdjacentHTML("beforeend", `<div class="card"><h3>Fan bases${hint("Every club's supporters, out of 5. Size: how many fans a home match can draw (a bigger ground does not make more of them); it grows with the last five seasons' results and falls slowly in bad times, more slowly the more loyal the fans. Loyalty: how faithfully they stay; it does not change for now.")}</h3><div id="fans-box"><p class="muted">Loading…</p></div></div>`);
  fanRanking($("#fans-box"), { country: S.club ? S.club.country : "", limit: 20 });
}

// fan bases (fm/fans.py): size and loyalty out of 5, as stars to the half
const fanStars = x => { const h = Math.round(x * 2) / 2; return "★".repeat(Math.floor(h)) + (h % 1 ? "½" : "") + '<span class="muted">' + "☆".repeat(5 - Math.ceil(h)) + "</span>"; };
const fanTrend = t => t > 0.004 ? ' <span class="good">▲</span>' : t < -0.004 ? ' <span class="warnline">▼</span>' : "";
const fanTip = f => `size ${f.size.toFixed(2)} of 5: an ordinary home match draws about ${f.crowd.toLocaleString("en")} today (loyal fans fill their share of the ground while they trust the club); the size follows the last five seasons' results, falling slowly when the fans are loyal`;

// the fan-base ranking (fm/fans.py): the world's clubs or one country's, by size, loyalty, crowd or this year's move
const FAN_SORTS = [["fans", "Supporters"], ["size", "Fan base size"], ["loyalty", "Loyalty"], ["crowd", "Ordinary crowd"], ["rising", "Rising most"], ["falling", "Falling most"]];

async function fanRanking(box, opt = {}) {
  const country = opt.country || "", sort = opt.sort || "fans";
  const q = [country ? "country=" + encodeURIComponent(country) : "", "sort=" + sort].filter(Boolean).join("&");
  const d = await api("/api/fans?" + q);
  if (!box.isConnected) return;
  const limit = opt.limit || 0, mineAt = d.rows.findIndex(r => r.id === d.me);
  const shown = limit ? d.rows.slice(0, limit) : d.rows;
  const row = (r, i) => `<tr class="${r.id === d.me ? "me" : ""}"><td class="muted">${i + 1}</td>
      <td>${r.badge ? `<img src="${r.badge}" class="mini-crest" alt="">` : ""}<a href="#" data-club="${esc(r.id)}">${esc(r.name)}</a></td>
      <td class="muted small">${country ? "" : esc(r.country)}</td>
      <td class="num"><a href="#" data-where="${esc(r.id)}" title="where they are">${fmtFans(r.fans)}</a></td>
      <td class="stars" title="${r.size.toFixed(2)} of 5">${fanStars(r.size)}${fanTrend(r.trend)}</td><td class="stars">${fanStars(r.loyalty)}</td>
      <td class="num">${r.crowd.toLocaleString("en")}</td><td class="num muted small">${r.trend ? (r.trend > 0 ? "+" : "") + r.trend.toFixed(2) : ""}</td></tr>`;
  box.innerHTML = `<div class="row" style="gap:8px;flex-wrap:wrap">
      <select data-f="country"><option value="">The world (${d.countries.length} countries)</option>${d.countries.map(c => `<option ${c === country ? "selected" : ""}>${esc(c)}</option>`).join("")}</select>
      <select data-f="sort">${FAN_SORTS.map(([k, l]) => `<option value="${k}" ${k === sort ? "selected" : ""}>${l}</option>`).join("")}</select>
      ${mineAt >= 0 ? `<button class="linkbtn" data-f="me">Your club: ${ordinal(mineAt + 1)}</button>` : ""}</div>
    <table class="mtable fans-table"><tr><th>#</th><th>Club</th><th></th><th class="num">Supporters</th><th>Fan base</th><th>Loyalty</th><th class="num">Ordinary crowd</th><th class="num" title="change in size at the last season's end">Last move</th></tr>
      ${shown.map(row).join("")}${limit && mineAt >= limit ? `<tr><td colspan="8" class="muted">…</td></tr>` + row(d.rows[mineAt], mineAt) : ""}</table>
    ${limit && d.rows.length > limit ? `<p><button class="linkbtn" data-f="all">The whole ranking (${d.rows.length} clubs) ›</button></p>` : ""}`;
  const again = o => fanRanking(box, { ...opt, country, sort, ...o });
  box.querySelector('[data-f="country"]').onchange = e => again({ country: e.target.value });
  box.querySelector('[data-f="sort"]').onchange = e => again({ sort: e.target.value });
  const me = box.querySelector('[data-f="me"]');
  if (me) me.onclick = () => { if (limit && mineAt >= limit) return again({ limit: 0 }); box.querySelector("tr.me")?.scrollIntoView({ block: "center" }); };
  const all = box.querySelector('[data-f="all"]');
  if (all) all.onclick = () => { FAN_VIEW = { country, sort }; show("fans"); };
  box.querySelectorAll("[data-club]").forEach(a => a.onclick = e => { e.preventDefault(); CLUB_BACK = true; openClub(a.dataset.club); });
  box.querySelectorAll("[data-where]").forEach(a => a.onclick = e => {
    e.preventDefault();
    const w = $("#fans-where");
    if (w) { fanWhere(w, a.dataset.where); w.scrollIntoView({ block: "start", behavior: "smooth" }); }
    else { FAN_VIEW = { country, sort, club: a.dataset.where }; show("fans"); }
  });
}

// supporters (fm/fans.py): how many, and where
const fmtFans = n => n >= 1e6 ? (n / 1e6).toFixed(n >= 1e7 ? 1 : 2) + " million" : n >= 1e4 ? Math.round(n / 1e3) + ",000" : n.toLocaleString("en");
// Brazil's states as tiles, roughly where they are on the map (column, row)
const BR_TILES = { RR: [2, 0], AP: [4, 0], AM: [1, 1], PA: [3, 1], MA: [5, 1], CE: [6, 1], RN: [7, 1], AC: [0, 2], RO: [1, 2],
  MT: [2, 2], TO: [4, 2], PI: [5, 2], PB: [7, 2], GO: [3, 3], DF: [4, 3], BA: [5, 3], PE: [6, 3], AL: [7, 3], MS: [2, 4],
  MG: [4, 4], ES: [5, 4], SE: [6, 4], SP: [3, 5], RJ: [4, 5], PR: [3, 6], SC: [3, 7], RS: [2, 7] };
async function fanWhere(box, id) {
  const d = await api("/api/fans/regions" + (id ? "?club=" + encodeURIComponent(id) : ""));
  if (!box.isConnected) return;
  const bar = r => `<tr><td>${esc(r.name)}</td><td class="fw-bar"><i style="width:${Math.min(100, r.pct / Math.max(1, (d.home[0] || r).pct) * 100)}%"></i></td>
      <td class="num">${r.pct >= 0.1 ? r.pct.toFixed(1) : "<0.1"}%</td><td class="num muted small">${fmtFans(r.fans)}</td></tr>`;
  const homePct = d.total ? 100 * d.home_total / d.total : 0;
  let map = "";
  if (d.by_state) {
    const pct = Object.fromEntries(d.home.map(r => [r.code, r.pct]));
    const top = Math.max(...d.home.map(r => r.pct), 1);
    map = `<div class="br-tiles">${Object.entries(BR_TILES).map(([uf, [x, y]]) => {
      const p = pct[uf] || 0, a = p ? 0.12 + 0.88 * Math.sqrt(p / top) : 0;
      return `<div class="br-tile" style="grid-column:${x + 1};grid-row:${y + 1};background:rgba(30,110,70,${a.toFixed(2)});color:${a > 0.55 ? "#fff" : "inherit"}" title="${esc((d.home.find(r => r.code === uf) || { name: uf }).name)}: ${p.toFixed(1)}%"><b>${uf}</b><span>${p >= 0.1 ? p.toFixed(p >= 10 ? 0 : 1) : p ? "<0.1" : "–"}</span></div>`;
    }).join("")}</div>`;
  }
  box.innerHTML = `<div class="fw-head">${d.badge ? `<img src="${d.badge}" alt="">` : ""}<div><h3>${esc(d.name)} · ${fmtFans(d.total)} supporters</h3>
      <div class="muted small">${homePct.toFixed(1)}% in ${esc(d.country)}, ${(100 - homePct).toFixed(1)}% abroad. Estimates from real surveys; the count grows and shrinks with the fan base's size, everywhere alike.</div></div></div>
    <div class="fw-grid">${map}
      <div><h4>${d.by_state ? "By state" : esc(d.country)}</h4><table class="mtable fw-table">${d.home.map(bar).join("")}</table></div>
      ${d.abroad.length ? `<div><h4>Abroad · ${fmtFans(d.abroad_total)}</h4><table class="mtable fw-table">${d.abroad.map(bar).join("")}</table></div>` : ""}</div>`;
}

let FAN_VIEW = null;           // the ranking's filters when the page opens (from the Clubs tab's card)
async function viewFanRanking() {
  const f = S.fans;
  view.innerHTML = `<div class="page-title"><h1>Fan bases</h1><span>${f ? `${esc(S.club.name)}: ${ordinal(f.world_rank)} of ${f.clubs} in the world, ${ordinal(f.rank)} in ${esc(f.country)}` : ""}</span></div>
    <div class="card" id="fans-where"><p class="muted">Loading…</p></div>
    <div class="card"><p class="muted small">Supporters: how many people follow each club, at home and abroad (click a number to see where). Size: how far the club's pull reaches; it follows the last five seasons' results, growing faster at small clubs and falling slowly, the more slowly the more loyal the fans. Loyalty: what fills the ground; while the fans trust the club, the loyal take their share of it whatever the match (all of it at loyalty 5). Ordinary crowd: an ordinary home match today (about ${(f ? f.crowd : 0).toLocaleString("en")} for yours). Loyalty does not change for now.</p>
    <div id="fans-page"><p class="muted">Loading…</p></div></div>`;
  const opt = FAN_VIEW || {};
  FAN_VIEW = null;
  fanWhere($("#fans-where"), opt.club || (S.club ? S.club.id : ""));
  fanRanking($("#fans-page"), opt);
}

function openClub(id) {
  if (!id || String(id).startsWith("NAT:")) return;
  TAB = "clubs"; markTab("clubs");
  clubPage(id);
}

const ordinal = n => n + ((n % 100 >= 11 && n % 100 <= 13) ? "th" : ({ 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th"));
const LINE_TITLE = { GK: "Goalkeepers", DF: "Defenders", MF: "Midfielders", FW: "Forwards" };
const resChip = r => `<span class="res ${r}">${r}</span>`;
const millions = x => x == null ? "" : x >= 1e6 ? "€" + (x / 1e6).toFixed(x >= 1e8 ? 0 : 1) + "M" : "€" + Math.round(x / 1e3) + "k";

// The club's trophies: its real titles, and those won in this career (fm/honours.py)
const HON_GROUP = { world: "World titles", continental: "Continental titles", national: "National titles", regional: "State and regional titles" };
let CLUB_TAB = "", CLUB_SEEN = "";
function clubTrophies(h) {
  const seasons = e => {                    // the ten latest; a click shows the others
    const all = [...e.won.slice().reverse().map(y => `<i>${y}</i>`), ...e.years.slice().reverse().map(esc)];
    return all.length < 13 ? all.join(" · ") : `${all.slice(0, 10).join(" · ")}<button data-hon>+${all.length - 10}</button><span hidden> · ${all.slice(10).join(" · ")}</span>`;
  };
  const item = e => `<article class="award">
      <div class="award-art">${trophySvg(e.shape, 92, e.shape === "cup" ? "silver" : "gold", e.id || e.name)}</div>
      <div><strong class="hon-n">${e.count}</strong><b>${leagueLogo(e.id)}<span data-raw>${esc(e.name)}</span></b>${e.also ? `<div class="hon-also">incl. <span data-raw>${esc(e.also)}</span></div>` : ""}
        <div class="hon-years" data-raw>${seasons(e)}</div></div>
    </article>`;
  if (!h.total) return `<section class="cabinet"><div class="no-award">${trophySvg("cup", 82, "silver")}<span>No trophies yet.</span></div></section>`;
  return `<div class="hon">${h.career ? `<p class="muted hon-key"><i>${h.career}</i> won in this career</p>` : ""}${h.groups.map(g => `<section class="cabinet">
    <header><h2>${HON_GROUP[g.id]}</h2><span>${g.count} title${g.count === 1 ? "" : "s"}</span></header>
    <div class="awards">${g.items.map(item).join("")}</div></section>`).join("")}</div>`;
}

async function clubPage(id) {
  if (LV) { pause(); document.body.classList.remove("inlive"); LV = null; PANEL = false; }
  view.innerHTML = '<p class="muted">Loading…</p>';
  const d = await api("/api/clubpage?id=" + encodeURIComponent(id));
  if (CLUB_SEEN !== id) { CLUB_SEEN = id; CLUB_TAB = ""; }
  const kit = d.kits && (d.kits.home || Object.values(d.kits)[0]);
  const lines = ["GK", "DF", "MF", "FW"];
  const comp = e => `<div class="cl-comp">${leagueLogo(e.id)}<b>${esc(e.name)}</b>${e.group ? ` <span class="muted small">${esc(e.group)}</span>` : ""}
      <span class="muted">${e.place ? `${ordinal(e.place)} of ${e.of} · ${e.pts} pts in ${e.played}` : ""}</span>
      ${e.champion ? '<span class="chip gold">champions</span>' : ""}</div>`;
  const fx = f => `<tr><td class="muted small">${dShort(f.date)}</td><td class="muted small">${esc(f.comp)}</td><td class="muted small" data-ctx="ha">${f.home ? "H" : "A"}</td>
      <td>${club(f.opp)}</td><td class="num">${f.res ? `<b>${f.gf}–${f.ga}</b> ${resChip(f.res)}` : ""}</td></tr>`;
  const row = p => `<tr><td><span class="pos ${p.line}" title="${[p.pos, ...p.alts].join(" / ")}">${p.pos}</span></td>
      <td class="num muted">${p.num ?? ""}</td><td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a>${p.injured ? ` <span class="chip inj" title="${esc(p.injury || "injured")}">inj ${p.injured}d</span>` : ""}
        ${p.alts.length ? `<span class="muted small"> ${p.alts.join(" ")}</span>` : ""}</td>
      <td title="${esc(p.nat || "")}">${flagImg(p.flag)} <span class="muted small">${esc(p.nat || "")}</span></td>
      <td class="num">${p.age ?? ""}</td><td class="num"><b class="${attrClass(p.rating)}">${p.rating}</b></td><td class="num muted">${p.potential}</td>
      <td class="num">${p.apps}</td><td class="num">${p.goals}</td><td class="num">${p.assists}</td><td class="num">${millions(p.value)}</td>
      ${d.mine ? "" : `<td class="num">${millions(p.ask)}</td><td><button data-buy="${esc(p.id)}" data-ask="${p.ask}">Offer</button></td>`}</tr>`;
  view.innerHTML = `<div class="card cl-head">
      <div class="row" style="gap:16px;align-items:center">
        ${d.badge ? `<img src="${d.badge}" class="cl-crest" alt="">` : ""}
        <div><h2 style="margin:0">${esc(d.name)}${d.mine ? ' <span class="chip">your club</span>' : ""}</h2>
          <div class="muted">${esc([d.city, d.state, d.country].filter(Boolean).join(" · "))}${d.stadium ? ` · ${esc(d.stadium)}` : ""}${d.capacity ? ` (${d.capacity.toLocaleString("en")})` : ""}</div>
          <div class="cl-stats"><span>Strength <b>${d.strength}</b></span><span>Exposure <b>${d.exposure}</b></span>
            ${d.fans ? `<span>Supporters <a href="#" onclick="event.preventDefault();FAN_VIEW={club:'${esc(d.id || "")}'};show('fans')"><b>${fmtFans(d.fans.supporters)}</b></a></span>
              <span title="${esc(fanTip(d.fans))}">Fan base <b class="stars">${fanStars(d.fans.size)}</b> <span class="muted small">${ordinal(d.fans.rank)} in ${esc(d.fans.country)}${fanTrend(d.fans.trend)}</span></span>
              <span title="how faithfully the fans stay in bad times">Loyalty <b class="stars">${fanStars(d.fans.loyalty)}</b></span>` : ""}
            <span>Squad <b>${d.summary.players}</b></span><span>Average age <b>${d.summary.avg_age ?? "?"}</b></span>
            <span>Foreign players <b>${d.summary.foreign}</b></span><span>Squad value <b>${millions(d.summary.value)}</b></span>
            ${d.mine ? "" : d.manager ? `<span>Manager <a href="#" data-mgr="${esc(d.manager.id)}"><b>${esc(d.manager.name)}</b></a>${d.manager.style ? ` <span class="muted small">(${esc(d.manager.style)})</span>` : ""}</span>` : "<span>Manager <b>vacant</b></span>"}
            ${d.supplier ? `<span>Kit <b>${esc(d.supplier)}</b></span>` : ""}${d.master ? `<span>Sponsor <b>${esc(d.master)}</b></span>` : ""}</div></div>
        <div class="spacer"></div><div class="cl-actions">${d.mine ? "" : d.interest
          ? `<button id="cl-interest" data-on="0" title="They know you would like the job: when it is vacant they offer it or let you know">★ You follow this job · stop</button>`
          : `<button id="cl-interest" data-on="1" title="Let them know: when their job is vacant they offer it to you, or tell you so that you can apply">☆ I'd like to manage this club</button>`}
          ${d.vacant && !d.mine ? `<button class="linkbtn" onclick="show('jobs')">Their job is open: Jobs ›</button>` : ""}
          ${CLUB_BACK ? `<button class="linkbtn" id="cl-back">‹ Back to the list</button>` : ""}</div></div>
      ${d.honours ? `<div class="subtabs"><button data-cltab="">Overview</button><button data-cltab="trophies">Trophies${d.honours.total ? ` (${d.honours.total})` : ""}</button></div>` : ""}</div>
    ${d.honours ? `<div data-clview="trophies">${clubTrophies(d.honours)}</div>` : ""}
    <div data-clview="">
    <div class="grid">
      <div class="card">${kit ? `<div class="cl-kit">${renderKit(kit, kitSponsors(d))}</div>` : ""}</div>
      <div class="card"><h3>This season</h3>${d.comps.map(comp).join("") || '<p class="muted">No competitions.</p>'}
        ${d.rivals && d.rivals.length ? `<h3 style="margin-top:12px">Rivals</h3><div class="rivals">${d.rivals.map(r => `<div class="rival">${club({ id: r.id, name: r.name, badge: r.badge })}
          <span class="muted small">${r.derby ? esc(r.derby) + " · " : ""}${r.feel}</span><span class="rivbar" title="rivalry ${r.rating}/10"><i style="width:${r.rating * 10}%"></i></span><b class="num">${r.rating.toFixed(1)}</b></div>`).join("")}</div>` : ""}
        ${d.next.length ? `<h3 style="margin-top:12px">Next</h3><table>${d.next.map(fx).join("")}</table>` : ""}
        ${d.legends && d.legends.length ? `<h3 style="margin-top:12px">Legends</h3>${d.legends.map(legendRow).join("")}` : ""}</div>
      <div class="card"><h3>Recent results</h3>${d.recent.length ? `<table>${d.recent.map(fx).join("")}</table>` : '<p class="muted">No matches yet.</p>'}</div>
    </div>
    <div class="card"><h3>Squad</h3><div class="scrollx"><table class="cl-squad">
      <tr><th>Pos</th><th class="num">No.</th><th>Player</th><th>Nationality</th><th class="num">Age</th><th class="num">Ovr</th><th class="num" title="potential">Pot</th>
        <th class="num" title="appearances this season">Apps</th><th class="num">Gls</th><th class="num">Ast</th><th class="num">Value</th>${d.mine ? "" : '<th class="num">Asking</th><th></th>'}</tr>
      ${lines.map(l => { const ps = d.squad.filter(p => p.line === l); return ps.length ? `<tr class="cl-line"><td colspan="13">${LINE_TITLE[l]} · ${ps.length}</td></tr>` + ps.map(row).join("") : ""; }).join("")}
    </table></div></div></div>`;
  const tab = t => { CLUB_TAB = t;
    view.querySelectorAll("[data-cltab]").forEach(b => b.classList.toggle("on", b.dataset.cltab === t));
    view.querySelectorAll("[data-clview]").forEach(b => b.hidden = b.dataset.clview !== t); };
  view.querySelectorAll("[data-cltab]").forEach(b => b.onclick = () => tab(b.dataset.cltab));
  view.querySelectorAll("[data-hon]").forEach(b => b.onclick = () => { b.nextElementSibling.hidden = false; b.remove(); });
  tab(d.honours ? CLUB_TAB : "");
  if (CLUB_BACK) $("#cl-back").onclick = () => viewClubs();
  if ($("#cl-interest")) $("#cl-interest").onclick = async e => {
    const r = await api("/api/jobs/interest", { club: id, on: e.target.dataset.on === "1" }); toast(r.msg); clubPage(id); };
  view.querySelectorAll("button[data-buy]").forEach(b => b.onclick = () => openNego(b.dataset.buy));
}

// any club name anywhere (tables, fixtures, results, brackets) opens that club's page
document.addEventListener("click", ev => {
  const t = ev.target.closest(".club[data-club]");
  if (!t || ev.target.closest("a, button, select, input") || document.body.classList.contains("athome")) return;
  if (ev.target.closest(".cardov")) document.querySelectorAll(".cardov").forEach(o => o.remove());
  CLUB_BACK = null;
  openClub(t.dataset.club);
});
