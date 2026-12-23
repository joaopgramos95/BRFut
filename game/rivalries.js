// The Rivalries tab (Around the world): two clubs, one on each side of an X; their rivalry and its highlights.
let RIV = { a: null, b: null };          // the two clubs ({id, name, badge, ...}), kept between visits

async function viewRivalries() {
  if (!RIV.a && S && S.club) RIV.a = S.club;
  view.innerHTML = `<div class="card riv-head"><h3>Rivalries${hint("Pick a club on each side to see how strong their rivalry is nowadays and its highlights in your save.")}</h3>
    <div class="riv-vs">
      <div class="riv-side" id="riv-a"></div>
      <div class="riv-x">X</div>
      <div class="riv-side" id="riv-b"></div>
    </div></div><div id="riv-body"></div>`;
  rivField("a"); rivField("b");
  await rivLoad();
}

// one side: the chosen club (click to change) or a search box with its hits
function rivField(side) {
  const box = $("#riv-" + side), c = RIV[side];
  if (c) {
    box.innerHTML = `<button class="riv-pick" title="Change">${c.badge ? `<img src="${c.badge}" alt="">` : `<span class="nobadge"></span>`}
      <b>${esc(c.name)}</b><span class="muted small">${esc([c.state, c.country].filter(Boolean).join(" · "))}</span><span class="small riv-change">change</span></button>`;
    box.querySelector("button").onclick = () => { RIV[side] = null; rivField(side); box.querySelector("input").focus(); rivLoad(); };
    return;
  }
  box.innerHTML = `<input class="riv-q" placeholder="Search a club…" autocomplete="off"><div class="riv-hits"></div>`;
  const q = box.querySelector("input"), hits = box.querySelector(".riv-hits");
  let timer = null, ask = 0;
  const search = async () => {
    const t = q.value.trim();
    if (t.length < 2) { hits.innerHTML = ""; return; }
    const n = ++ask;
    const list = await api("/api/clubs?q=" + encodeURIComponent(t));
    if (n !== ask) return;
    hits.innerHTML = list.length ? list.slice(0, 8).map(h => `<button data-id="${esc(h.id)}"><img src="${clubBadge(h.id)}" alt="">
      <span>${esc(h.name)}</span><span class="muted small">${esc([h.state, h.country].filter(Boolean).join(" · "))}</span></button>`).join("")
      : `<p class="muted small">No club matches “${esc(t)}”.</p>`;
    hits.querySelectorAll("button").forEach(b => b.onclick = () => {
      const h = list.find(x => x.id === b.dataset.id);
      rivSet(side, { id: h.id, name: h.name, country: h.country, state: h.state, badge: `${clubBadge(h.id)}` });
    });
  };
  q.oninput = () => { clearTimeout(timer); timer = setTimeout(search, 220); };
  q.onkeydown = e => { if (e.key === "Enter") { clearTimeout(timer); search(); } };
}

function rivSet(side, c) { RIV[side] = c; rivField(side); rivLoad(); }

async function rivLoad() {
  const body = $("#riv-body");
  if (!body) return;
  const a = RIV.a || RIV.b, b = RIV.a ? RIV.b : null;
  if (!a) { body.innerHTML = ""; return; }
  body.innerHTML = `<p class="muted">Loading…</p>`;
  const d = await api("/api/rivalry?a=" + encodeURIComponent(a.id) + (b ? "&b=" + encodeURIComponent(b.id) : ""));
  const fresh = (side, c) => { if (c && RIV[side] && RIV[side].id === c.id) { RIV[side] = { ...RIV[side], ...c }; rivField(side); } };
  fresh(RIV.a ? "a" : "b", d.a); if (b) fresh("b", d.b);
  if (!b) { body.innerHTML = rivOnly(d, RIV.a ? "b" : "a"); rivWire(body, d, false); return; }
  body.innerHTML = rivPair(d); rivWire(body, d, true);
}

const rivBar = r => `<span class="rivbar"><i style="width:${r * 10}%"></i></span>`;
const rivList = (list, side) => list.length ? `<div class="rivals">${list.map(x => `<div class="rival">
    <a href="#" class="riv-go" data-side="${side}" data-id="${esc(x.club.id)}">${crest(x.club)}${esc(x.club.name)}</a>
    <span class="small muted">${x.name ? esc(x.name) : ""}</span>${rivBar(x.rating)}<b class="small">${x.rating.toFixed(1)}</b></div>`).join("")}</div>`
  : `<p class="muted small">No rivalry on record.</p>`;

// one club chosen: its rivals, to fill the other side
function rivOnly(d, other) {
  const bornRow = x => `<div class="rival riv-bornrow"><a href="#" class="riv-pair" data-a="${esc(x.a.id)}" data-b="${esc(x.b.id)}">${crest(x.a)}${esc(x.a.name)} <span class="muted">×</span> ${crest(x.b)}${esc(x.b.name)}</a>
    <span class="small muted">${esc(x.summary)}</span>${rivBar(x.rating)}<b class="small">${x.rating.toFixed(1)}</b></div>`;
  return `<div class="card"><h3>${esc(d.a.name)}'s rivals${hint("Pick one, or search any club on the other side.")}</h3>
    ${rivList(d.rivals[0], other)}
    ${(d.born || []).length ? `<h3 class="riv-bornh">${ic("fire")} Born in your save${hint(`Clubs ${esc(d.a.name)} kept meeting when it mattered: finals, knockout ties, title races. They fade when the meetings stop.`)}</h3><div class="rivals">${d.born.map(bornRow).join("")}</div>` : ""}</div>
    ${(d.born_world || []).length ? `<div class="card"><h3>${ic("fire")} Rivalries born in your save, around the world</h3><div class="rivals">${d.born_world.map(bornRow).join("")}</div></div>` : ""}`;
}

function rivPair(d) {
  const A = d.a, B = d.b, r = d.rivalry, rec = d.record;
  const pct = (n) => rec.played ? Math.round(100 * n / rec.played) : 0;
  const score = m => `${m.hg} – ${m.ag}${m.pens ? ` <span class="muted small">(${m.pens[0]}–${m.pens[1]} pens)</span>` : ""}`;
  const line = m => `<tr><td class="muted small">${fmtDate(m.date)}</td><td class="small">${esc(m.comp_name)}${m.round ? ` · ${esc(m.round)}` : ""}</td>
    <td>${club(m.home)}</td><td class="num"><a href="#" class="riv-m" data-k="${esc(m.date + m.home.id)}">${score(m)}</a></td><td>${club(m.away)}</td></tr>`;
  const head = `<div class="card riv-card">
    ${r ? `<div class="riv-level"><div class="riv-score"><b>${r.rating.toFixed(1)}</b><span>/10</span></div>
        <div><div class="riv-name">${r.name ? esc(r.name) : "A rivalry"}</div><div class="muted">${esc(r.feel[0].toUpperCase() + r.feel.slice(1))} rivalry nowadays</div>
        <div class="riv-meter">${rivBar(r.rating)}</div>
        ${d.born ? `<div class="riv-born">${ic("fire")} ${r.base ? `Rated ${r.base.toFixed(1)} before your save; heated since by` : "Born in your save:"} ${esc(d.born.summary)}. Last: ${esc(d.born.events[d.born.events.length - 1])}.</div>` : ""}</div></div>`
      : `<div class="riv-level"><div class="riv-score none"><b>—</b></div><div><div class="riv-name">No rivalry</div>
        <div class="muted">${esc(A.name)} and ${esc(B.name)} are not rivals${d.same_country ? "" : " (they are from different countries)"}.</div></div></div>`}
    ${d.summary ? (I18N.add(d.summary, d.summary_by || {}), "") + `<p class="riv-summary">${esc(d.summary)}</p>` : r ? `<p class="muted small">The story of this rivalry is still to be written.</p>` : ""}</div>`;
  if (!rec.played) {
    return head + `<div class="card"><h3>In your save</h3><p class="muted">They have not met in a competitive match since ${d.since}.</p></div>` + rivBoth(d);
  }
  const rows = [];
  rows.push(`<div class="riv-record">
      <div><b>${rec.won[0]}</b><span>${esc(A.name)} wins</span></div><div><b>${rec.drawn}</b><span>draws</span></div><div><b>${rec.won[1]}</b><span>${esc(B.name)} wins</span></div></div>
    <div class="riv-split"><i style="width:${pct(rec.won[0])}%" class="a"></i><i style="width:${pct(rec.drawn)}%" class="d"></i><i style="width:${pct(rec.won[1])}%" class="b"></i></div>
    <p class="muted small">${rec.played} competitive ${rec.played === 1 ? "match" : "matches"} since ${d.since} · goals ${rec.goals[0]}–${rec.goals[1]}${d.first ? ` · first meeting ${fmtDate(d.first.date)} (${esc(d.first.comp_name)})` : ""}</p>`);
  const inline = m => `${esc(m.home.name)} <a href="#" class="riv-m" data-k="${esc(m.date + m.home.id)}">${score(m)}</a> ${esc(m.away.name)}
    <span class="muted small">${esc(m.comp_name)}${m.round ? ` · ${esc(m.round)}` : ""}, ${fmtDate(m.date)}</span>`;
  const hl = [];
  d.biggest.forEach((x, i) => { if (x) hl.push(`<li><b>Biggest win for ${esc((i ? B : A).name)}</b>: ${inline(x.match)}</li>`); });
  if (d.highest) hl.push(`<li><b>Most goals in one meeting</b> (${d.highest.goals}): ${inline(d.highest.match)}</li>`);
  const finals = d.ties.filter(t => t.final), ties = d.ties.filter(t => !t.final);
  const tieTxt = t => `${t.year} ${esc(t.comp)}, ${esc(t.round.toLowerCase())}: ${t.winner ? `<b>${esc((t.winner === A.id ? A : B).name)}</b> ${t.final ? "won" : "went through"}` : "level"}
    ${t.legs > 1 ? `(${t.agg[0]}–${t.agg[1]} on aggregate${t.pens ? `, ${t.pens[0]}–${t.pens[1]} on penalties` : ""})` : `(${t.agg[0]}–${t.agg[1]}${t.pens ? `, ${t.pens[0]}–${t.pens[1]} on penalties` : ""})`}`;
  if (finals.length) hl.push(`<li><b>Finals</b>: ${finals.map(tieTxt).join("; ")}</li>`);
  if (ties.length) hl.push(`<li><b>Knockout ties</b>: ${ties.map(tieTxt).join("; ")}</li>`);
  const done = d.leagues.filter(x => x.done);
  if (done.length) hl.push(`<li><b>League seasons together</b>: ${done.length}; ${esc(A.name)} finished above ${d.above[0]} ${d.above[0] === 1 ? "time" : "times"}, ${esc(B.name)} ${d.above[1]}.
    <span class="muted small">${done.slice(-6).map(x => `${x.year}: ${x.pos[0]}${ord(x.pos[0])} v ${x.pos[1]}${ord(x.pos[1])}`).join(" · ")}</span></li>`);
  if (d.scorers.length) hl.push(`<li><b>Top scorers in the fixture</b>: ${d.scorers.map(s => `${esc(s.name)} <span class="muted small">(${esc((s.club === A.id ? A : B).name)})</span> ${s.goals}`).join(", ")}</li>`);
  return head + `<div class="card"><h3>In your save</h3>${rows.join("")}</div>
    ${hl.length ? `<div class="card"><h3>Highlights</h3><ul class="riv-hl">${hl.join("")}</ul></div>` : ""}
    <div class="card"><h3>Last meetings</h3><table>${d.last.map(line).join("")}</table></div>` + rivBoth(d);
}

const ord = n => (n % 100 >= 11 && n % 100 <= 13) ? "th" : ({ 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th");

function rivBoth(d) {
  return `<div class="grid riv-both"><div class="card"><h3>${esc(d.a.name)}'s rivals</h3>${rivList(d.rivals[0], "b")}</div>
    <div class="card"><h3>${esc(d.b.name)}'s rivals</h3>${rivList(d.rivals[1], "a")}</div></div>`;
}

function rivWire(body, d, pair) {
  const known = [...d.rivals[0], ...d.rivals[1]].map(r => r.club);
  body.querySelectorAll(".riv-pair").forEach(x => x.onclick = e => {
    e.preventDefault();
    const all = [...(d.born || []), ...(d.born_world || [])];
    const p = all.find(q => q.a.id === x.dataset.a && q.b.id === x.dataset.b);
    if (!p) return;
    const side = c => ({ id: c.id, name: c.name, country: c.country, state: c.state, badge: c.badge });
    RIV.a = side(p.a); rivField("a"); rivSet("b", side(p.b));
  });
  body.querySelectorAll(".riv-go").forEach(x => x.onclick = e => {
    e.preventDefault();
    const c = known.find(k => k.id === x.dataset.id);
    if (c) rivSet(x.dataset.side, { id: c.id, name: c.name, country: c.country, state: c.state, badge: c.badge });
  });
  if (!pair) return;
  const all = [...d.last, ...d.biggest.filter(Boolean).map(x => x.match), ...(d.highest ? [d.highest.match] : [])];
  body.querySelectorAll(".riv-m").forEach(x => x.onclick = e => {
    e.preventDefault();
    const m = all.find(m => m.date + m.home.id === x.dataset.k);
    if (!m) return;
    view.innerHTML = matchHtml(m) + `<p><button id="riv-back">Back to Rivalries</button></p>`;
    $("#riv-back").onclick = () => viewRivalries();
  });
}
