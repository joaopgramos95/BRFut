// U20 tab: the U20 side (fm/u20.py): who plays its matches, its squad (academy juniors and first-team players under
// 20), its line-up (the Lineup screen on the U20 endpoints), its matches, the
// tables of the U20 competitions and its trophies.
let U20_SUB = "side";

async function viewU20(sub, comp) {
  if (sub) U20_SUB = sub;
  const d = await api("/api/u20");
  const tabs = [["side", "Side"], ["lineup", "Line-up"], ["matches", "Matches"], ["tables", "Tables"], ["nations", "National teams"], ["reserves", "Reserves"], ["honours", "Trophies"]];
  view.innerHTML = `<div class="card u20-head"><div class="row" style="justify-content:space-between;align-items:center">
      <h3 style="margin:0">${d.club.badge ? `<img class="crest" src="${d.club.badge}" alt="">` : ""}${esc(d.club.name)} U20</h3>
      <span class="muted small">U20 coach <b>${esc(d.coach)}</b> · academy ${d.academy} of ${d.academy_max}</span></div>
      <div class="subtabs">${tabs.map(([k, l]) => `<button data-u20="${k}" class="${k === U20_SUB ? "on" : ""}">${l}</button>`).join("")}</div></div>
    <div id="u20-body"></div>`;
  view.querySelectorAll("[data-u20]").forEach(b => b.onclick = () => viewU20(b.dataset.u20));
  const body = $("#u20-body");
  if (U20_SUB === "lineup") { LU_U20 = true; LU_NAT = false; LU_HOST = body; await viewLineup(); return; }
  if (U20_SUB === "matches") return u20Matches(body, d);
  if (U20_SUB === "tables") return viewTables(comp, null, body);
  if (U20_SUB === "nations") return u20Nations(body);
  if (U20_SUB === "reserves") return u20Reserves(body);
  if (U20_SUB === "honours") return u20Honours(body);
  u20Side(body, d);
}

function u20Side(body, d) {
  const n = d.next;
  const nextTxt = n ? `<b>${fmtDate(n.date)}</b> · ${leagueLogo(n.comp)}${esc(n.comp_name)} · ${club(n.home)} v ${club(n.away)}
      <div class="muted small">${n.i_play ? "You play it: the Next match button stops on it." : n.clash ? `Your first team plays that day: ${esc(d.coach)} takes the U20 match.` : `${esc(d.coach)} plays it.`}</div>`
    : '<span class="muted">No U20 match left this season.</span>';
  const POL = { never: "never: juniors only", fringe: "only those outside the first team's regulars", any: "anyone under 20" };
  const status = p => p.injured ? `<span class="chip inj">inj ${p.injured}d</span>` : p.susp ? '<span class="chip inj">susp.</span>' : p.why ? `<span class="muted small">${esc(p.why)}</span>` : "";
  body.innerHTML = `<div class="grid u20-grid">
    <div class="card"><h3>Matches</h3>
      <label class="u20-opt"><input type="radio" name="u20m" value="1" ${d.manage ? "checked" : ""}> I play the U20 matches myself
        ${hint("Live, like the first team's; not on days the first team plays.")}</label>
      <label class="u20-opt"><input type="radio" name="u20m" value="0" ${d.manage ? "" : "checked"}> The U20 coach, ${esc(d.coach)}, plays them</label>
      <label class="u20-opt">First-team players under 20 in the U20 side <select id="u20-pros">${d.policies.map(k => `<option value="${k}" ${k === d.use_pros ? "selected" : ""}>${POL[k]}</option>`).join("")}</select></label>
      ${hint(`A first-team player who plays for the U20 side spends energy and can get injured like in any match: a U20 match on the eve of a first-team one costs him.
        Nobody plays both on the same day, nor a U20 match when tired (energy under 70). Your own U20 line-up may pick any of them.`)}
      <h3 style="margin-top:14px">First-team competitions your U20 side plays${hint(U20_COMPS_HINT)}</h3>
      <div class="row lu-fixed comp-checks">${u20CompTicks(d.pro_comps)}</div>${d.pro_next ? `<div class="small">Next: ${esc(d.pro_next.comp)}, ${fmtDate(d.pro_next.date)}</div>` : ""}
      <h3 style="margin-top:14px">Next U20 match</h3><div>${nextTxt}</div></div>
    <div class="card"><h3>Competitions${hint("The U20 sides play their own national league, cup and (in Brazil) state championship, and the best of last season's U20 leagues meet in continental cups, for the same trophies as the first teams.")}</h3>${d.comps.length ? `<table class="mtable">${d.comps.map(c => `<tr>
        <td><div class="u20-cup">${trophySvg(c.kind === "continental" ? "big" : c.kind === "league" ? "plate" : c.kind === "state" ? "shield" : "cup", 30, c.champion ? "gold" : "silver", c.parent)}</div></td>
        <td>${leagueLogo(c.id)}<a href="#" data-table="${esc(c.id)}">${esc(c.name)}</a>${c.champion ? `<div class="muted small">Champion: ${esc(c.champion.name)}</div>` : ""}</td>
        <td class="num">${esc(c.where)}</td></tr>`).join("")}</table>` : '<p class="muted">Your U20 side plays in no competition this season.</p>'}</div>
    <div class="card" style="grid-column:1/-1"><h3>Squad · ${d.squad.length} players</h3>
      <table class="mtable"><tr><th>Pos</th><th>Player</th><th></th><th class="num">Age</th><th class="num">Ovr</th><th class="num">Pot</th><th>Energy</th><th></th>
        <th class="num" title="U20 appearances">Apps</th><th class="num">Goals</th><th class="num">Ast</th><th class="num" title="average match rating">Avg</th></tr>
      ${d.squad.map(p => `<tr><td><span class="pos ${p.line}">${p.pos}</span></td><td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a></td>
        <td>${p.src === "pro" ? '<span class="chip">first team</span>' : ""}</td><td class="num">${p.age ?? ""}</td><td class="num"><b>${p.rating}</b></td>
        <td class="num muted">${p.potential ?? ""}</td><td><span class="ebar"><i style="width:${p.energy}%"></i></span></td><td>${status(p)}</td>
        <td class="num">${p.apps || ""}</td><td class="num">${p.goals || ""}</td><td class="num">${p.assists || ""}</td><td class="num">${p.avg ?? ""}</td></tr>`).join("")}</table></div></div>`;
  body.querySelectorAll('input[name="u20m"]').forEach(r => r.onchange = async () => {
    await api("/api/u20/settings", { manage: r.value === "1" }); S = await api("/api/state"); $("#btn-next").textContent = nextLabel(); viewU20(); });
  body.querySelectorAll("[data-u20-comp]").forEach(c => c.onchange = async () => { await api("/api/lineup2/plan", { u20comps: u20CompsOn() }); viewU20(); });
  $("#u20-pros").onchange = async e => { await api("/api/u20/settings", { use_pros: e.target.value }); viewU20(); };
  body.querySelectorAll("[data-table]").forEach(a => a.onclick = e => { e.preventDefault(); TABLE_YEAR = null; viewU20("tables", a.dataset.table); });
}

function u20Matches(body, d) {
  body.innerHTML = `<div class="card scroll"><h3>U20 matches · ${S.year}</h3>${d.fixtures.length ? `<table>${d.fixtures.map((f, i) =>
    `<tr><td>${f.date}</td><td class="muted">${leagueLogo(f.comp)}${esc(f.comp_name)}</td><td>${club(f.home)}</td>
     <td class="num">${f.played ? `<a href="#" data-i="${i}">${f.hg} – ${f.ag}${f.pens ? ` <span class="muted small">(${f.pens[0]}–${f.pens[1]} p)</span>` : ""}</a>` : "v"}</td><td>${club(f.away)}</td></tr>`).join("")}</table>`
    : '<p class="muted">No U20 matches this season.</p>'}</div>`;
  body.querySelectorAll("a[data-i]").forEach(a => a.onclick = e => { e.preventDefault(); showMatch(d.fixtures[+a.dataset.i]); });
}

async function u20Honours(body) {
  const h = await api("/api/u20/honours");
  body.innerHTML = `<div class="card"><h3>Your U20 trophies</h3>${h.club.length ? `<div class="shelf youth-shelf">${h.club.map(t => `<div class="trophy">${trophySvg(t.shape, 68, "gold", t.parent)}
      <div class="tname small">${esc(t.comp)}</div><div class="muted small">${t.year}</div></div>`).join("")}</div>`
    : '<p class="muted">No U20 title yet.</p>'}</div>
    <div class="card"><h3>U20 champions</h3>${h.comps.length ? `<table class="mtable">${h.comps.map(e => `<tr><td><div class="u20-cup">${trophySvg(e.shape, 30, "gold", e.parent)}</div></td>
      <td>${leagueLogo(e.id)}<b>${esc(e.name)}</b></td><td>${e.winners.slice(0, 4).map(w => `<span class="small">${w.year}: ${w.winner ? esc(w.winner.name) : "?"}</span>`).join(" · ")}</td></tr>`).join("")}</table>`
    : '<p class="muted">No U20 competition has finished yet.</p>'}</div>`;
}

async function u20Delegate() {
  const r = await busy("The U20 coach takes the match…", () => api("/api/u20/delegate", {}));
  if (!r) return;
  if (!r.ok) { toast(r.msg); return; }
  LU_HOST = null; PM = null; LU_U20 = false;
  await refresh();
  TAB = "club"; markTab(null); showMatch(r.match);
}
