// Around the competitions: the team of the week and the month's awards (fm/roundup.py), the draw ceremony, transfer
// deadline day (fm/deadline.py); and on the U20 tab, the U20 national teams (fm/u20nat.py) and the reserve league
// (fm/resleague.py).
async function viewRoundup(comp) {
  const d = await api("/api/roundup" + (comp ? "?comp=" + encodeURIComponent(comp) : ""));
  const pick = d.comps.length ? `<label>Competition <select id="ru-c">${d.comps.map(c => `<option value="${esc(c.id)}" ${c.id === d.comp ? "selected" : ""}>${esc(c.name)}${c.country ? ` · ${esc(c.country)}` : ""}</option>`).join("")}</select></label>` : "";
  const xi = t => { const line = p => LINE_OF[p.pos] || p.pos, rows = ["FW", "MF", "DF", "GK"].map(l => t.xi.filter(p => line(p) === l));
    return `<div class="totw">${miniLines()}${rows.map(r => `<div class="totw-l">${r.map(p => `<div class="totw-p">${crest(p.club)}<b>${(+p.mark).toFixed(1)}</b><a class="pname" data-card="${esc(p.id)}">${esc(shortName(p.name))}</a><small class="muted">${p.goals ? `${ic("ball")} ${p.goals} ` : ""}${p.assists ? `${ic("boot")} ${p.assists}` : ""}</small></div>`).join("")}</div>`).join("")}</div>`; };
  const mon = (y, m) => new Date(y, m - 1, 15).toLocaleDateString({ pt: "pt-BR", es: "es" }[I18N.lang] || "en-GB", { month: "long", year: "numeric" });
  view.innerHTML = `<div class="page-title"><h1>Week and month</h1><div class="spacer"></div>${pick}</div>
    ${d.teams.length ? `<div class="grid2"><div class="card"><h3>Team of the week</h3><label class="small">Week to <select id="ru-w">${d.teams.map((t, i) => `<option value="${i}">${fmtD(t.date)}</option>`).join("")}</select></label><div id="ru-xi">${xi(d.teams[0])}</div></div>` : '<div class="grid2"><div class="card"><h3>Team of the week</h3><p class="muted">Chosen every Monday, once a competition is under way.</p></div>'}
      <div class="card"><h3>Awards of the month</h3>${d.won.length ? d.won.slice(0, 12).map(w => `<h4 data-raw>${mon(w.year, w.month)}</h4><table class="mtable">${w.rows.map(r => `<tr><td class="muted">${r.label}</td><td>${r.kind === "manager" ? `<b data-raw>${esc(r.name)}</b>` : `<a class="pname" data-card="${esc(r.id)}">${esc(r.name)}</a>`}</td><td>${club(r.club)}</td></tr>`).join("")}</table>`).join("") : '<p class="muted">Given on the first day of each month.</p>'}</div></div>`;
  if ($("#ru-c")) $("#ru-c").onchange = e => viewRoundup(e.target.value);
  if ($("#ru-w")) $("#ru-w").onchange = e => { $("#ru-xi").innerHTML = xi(d.teams[+e.target.value]); };
}

// ------------------------------------------------------------------ the draw: the balls come out one by one
async function drawShow(key) {
  const d = await api("/api/draw?key=" + encodeURIComponent(key));
  if (!d.ok) return toast(d.msg);
  const ov = document.createElement("div");
  ov.className = "cardov drawov";
  const seq = d.groups ? [...Array(Math.max(...d.groups.map(g => g.length))).keys()].flatMap(k => d.groups.map((g, i) => [g[k], i, k])).filter(x => x[0]) : d.ties.flatMap((t, i) => [[t.home, i, 0], [t.away, i, 1]]);
  const ball = (c, i, k) => `<div class="dr-slot" data-d="${i}:${k}"></div>`;
  ov.innerHTML = `<div class="card draw" role="dialog" aria-label="Draw"><button class="pc-x" title="close">×</button><div class="overline">The draw</div><h2>${esc(d.name)}</h2>${d.round ? `<p class="muted">${d.round}${d.legs === 2 ? " · <span>two legs</span>" : ""}</p>` : ""}
    <div class="dr-ball" aria-live="polite"><span>?</span></div>
    <div class="${d.groups ? "dr-groups" : "dr-ties"}">${d.groups ? d.groups.map((g, i) => `<div><b>Group ${String.fromCharCode(65 + i)}</b>${g.map((c, k) => ball(c, i, k)).join("")}</div>`).join("") : d.ties.map((t, i) => `<div class="dr-tie">${ball(t.home, i, 0)}<em>v</em>${ball(t.away, i, 1)}</div>`).join("")}</div>
    <p class="row"><button id="dr-all">Show it all</button><button class="primary" id="dr-end" hidden>Close</button></p></div>`;
  document.body.appendChild(ov);
  const close = () => ov.remove();
  ov.onclick = e => { if (e.target === ov || e.target.classList.contains("pc-x")) close(); };
  ov.querySelector("#dr-end").onclick = close;
  const put = ([c, i, k]) => { const s = ov.querySelector(`[data-d="${i}:${k}"]`); s.innerHTML = club(c); s.classList.add("in"); s.classList.toggle("mine", !!c.mine); };
  let fast = matchMedia("(prefers-reduced-motion: reduce)").matches;
  ov.querySelector("#dr-all").onclick = () => { fast = true; };
  const wait = ms => new Promise(r => setTimeout(r, ms)), show = ov.querySelector(".dr-ball"), beat = seq.length > 24 ? 260 : seq.length > 12 ? 520 : 900;
  for (const x of seq) {
    if (!ov.isConnected) return;
    if (!fast) { show.innerHTML = "<span>?</span>"; show.classList.remove("open"); await wait(beat * (x[0].mine ? 1.4 : .5)); show.innerHTML = x[0].badge ? `<img src="${x[0].badge}" alt="">` : `<span data-raw>${esc(x[0].name.slice(0, 3))}</span>`; show.classList.add("open"); await wait(beat * .5); }
    put(x);
  }
  show.hidden = true; ov.querySelector("#dr-all").hidden = true; ov.querySelector("#dr-end").hidden = false; ov.querySelector("#dr-end").focus();
}

// ------------------------------------------------------------------ deadline day, hour by hour
async function viewDeadline() {
  const d = await api("/api/deadline");
  markTab(null);
  if (d.none) { TAB = "club"; return show("club"); }
  const left = d.last - d.hour, hh = h => String(h % 24).padStart(2, "0") + ":00";
  const line = t => `<div class="dl-row ${t.mine ? "mine" : ""}"><time>${hh(t.h)}</time><div><b><a class="pname" data-card="${esc(t.pid)}">${esc(t.name)}</a></b> <span class="muted small">${t.rating ? Math.round(t.rating) : ""}</span><div class="small"><span data-raw>${esc(t.from)}</span> → <span data-raw>${esc(t.to)}</span></div></div><b class="num">${t.fee ? money(t.fee) : `<span>${t.kind === "loan" ? "loan" : "free"}</span>`}</b></div>`;
  view.innerHTML = `<div class="deadline"><div class="card dl-head"><div class="overline">Transfer deadline day</div><div class="dl-clock">${hh(d.hour)}</div><p>${d.over ? "The window has closed." : left === 1 ? "The last hour." : `${left} hours left`}</p>
      <div class="row center"><button class="primary big" id="dl-hour" ${d.over ? "hidden" : ""}>Next hour ▸</button><button id="dl-end">${d.over ? "Continue ▸" : "Skip to the end"}</button><button id="dl-find">Find players</button></div></div>
    <div class="grid2"><div class="card"><h3>Offers for your players</h3>${d.offers.length ? d.offers.map(o => `<div class="offer dd-o"><div><b data-raw>${esc(o.club)}</b> <span>${o.kind === "loan" ? "ask to borrow" : "bid for"}</span> <a class="pname" data-card="${esc(o.pid)}">${esc(o.name)}</a> ${o.fee ? `<b>${money(o.fee)}</b>` : ""}</div><div class="row"><button class="primary" data-da="accept" data-id="${o.id}">Accept</button><button data-da="counter" data-id="${o.id}" data-kind="${o.kind}" data-fee="${o.fee || 0}" data-share="${o.share || 0}">Counter…</button><button data-da="reject" data-id="${o.id}">Reject</button></div></div>`).join("") : '<p class="muted">The phone is quiet.</p>'}
        <h3 style="margin-top:14px">Your open talks</h3>${d.talks.length ? d.talks.map(t => `<div class="offer dd-o"><div><b data-raw>${esc(t.name)}</b> <span class="muted small">${t.stage === "club" ? "with the club" : "personal terms"}</span></div><button data-nego="${esc(t.pid)}" data-k="${t.kind}">Continue</button></div>`).join("") : '<p class="muted">None.</p>'}</div>
      <div class="card"><h3>Done deals · ${money(d.spent)}</h3><div class="dl-list">${d.ticker.map(line).join("") || '<p class="muted">No deals yet today.</p>'}</div></div></div></div>`;
  $("#dl-hour").onclick = async () => { const r = await busy("An hour goes by…", () => api("/api/deadline/hour", {})); if (r && r.new) toast(r.new > 1 ? `${r.new} new offers for your players` : "A new offer for one of your players"); viewDeadline(); };
  $("#dl-end").onclick = async () => { if (!d.over) { await busy("The last hours…", () => api("/api/deadline/finish", {})); return viewDeadline(); } await refresh(); show("club"); };
  $("#dl-find").onclick = () => { TR_TAB = "find"; show("market"); };
  view.querySelectorAll("[data-nego]").forEach(b => b.onclick = () => openNego(b.dataset.nego, b.dataset.k));
  view.querySelectorAll("[data-da]").forEach(b => b.onclick = async () => { const o = b.dataset; let body = { id: o.id, action: o.da };
    if (o.da === "counter") { const x = await counterBox({ kind: o.kind, fee: +o.fee, share: +o.share }); if (!x) return; body = { ...body, ...x }; }
    const r = await api("/api/inbox", body); toast(r.msg); viewDeadline(); });
}

// ------------------------------------------------------------------ the U20 tab: national teams, the reserve league
async function u20Nations(body) {
  const d = await api("/api/u20nat");
  const nat = n => `<span class="club">${n.code ? flagImg(n.code) : ""} <span>${esc(n.name)}</span></span>`;
  const one = t => t.soon ? `<div class="card"><h3>${esc(t.name)}</h3><p>Starts on <b>${fmtDate(t.start)}</b></p></div>` : `<div class="card"><h3>${esc(t.name)}</h3>${t.champion ? `<p>Champions: <b>${nat(t.champion)}</b></p>` : ""}
      ${t.mine.length ? `<p class="small">Yours there: ${t.mine.map(p => `<a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a>${p.goals ? ` (${ic("ball")} ${p.goals})` : ""}`).join(", ")}</p>` : ""}
      ${[...t.stages].reverse().map(s => s.groups ? `<details ${t.stages.length === 1 ? "open" : ""}><summary>${s.name}</summary><div class="un-groups">${s.groups.map((g, i) => `<table class="mtable"><tr><th>Group ${String.fromCharCode(65 + i)}</th><th class="num">P</th><th class="num">GD</th><th class="num">Pts</th></tr>${g.map(r => `<tr><td>${nat(r)}</td><td class="num">${r.p}</td><td class="num">${r.gd}</td><td class="num"><b>${r.pts}</b></td></tr>`).join("")}</table>`).join("")}</div></details>`
        : s.rounds.filter(r => r.length).reverse().map(r => `<table class="mtable">${r.map(f => `<tr><td class="muted small">${fmtD(f.date)}</td><td>${nat(f.home)}</td><td class="num">${f.score ? `${f.score[0]} – ${f.score[1]}${f.pens ? ` <span class="muted small">(${f.pens[0]}–${f.pens[1]} p)</span>` : ""}` : "v"}</td><td>${nat(f.away)}</td></tr>`).join("")}</table>`).join("")).join("")}
      ${t.scorers.length ? `<h4>Top scorers</h4><table class="mtable">${t.scorers.map(s => `<tr><td><a class="pname" data-card="${esc(s.id)}">${esc(s.name)}</a></td><td>${nat(s.nation)}</td><td class="num"><b>${s.goals}</b></td></tr>`).join("")}</table>` : ""}
      <details><summary>Squads</summary>${t.squads.map(q => `<details><summary>${nat(q.nation)} <span class="muted small">${q.strength}</span></summary><table class="mtable">${q.players.map(p => `<tr><td><span class="pos ${LINE_OF[p.pos] || ""}">${p.pos}</span></td><td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a></td><td>${p.club ? club(p.club) : ""}</td><td class="num">${p.age ?? ""}</td><td class="num"><b>${p.rating}</b></td></tr>`).join("")}</table></details>`).join("")}</details></div>`;
  body.innerHTML = `<div class="card"><h3>U20 national teams${hint("Every two years the continents play their U20 championships, and the best of them the U20 World Cup. Players of 20 or younger, from any club, are called up: they come back with experience, and tired.")}</h3>
      <label>When they call my players <select id="un-rel">${[["all", "let everybody go"], ["juniors", "only the academy juniors"], ["none", "keep them all here"]].map(([k, l]) => `<option value="${k}" ${k === d.release ? "selected" : ""}>${l}</option>`).join("")}</select></label></div>
    ${d.caps.length ? `<div class="card"><h3>Your U20 internationals</h3><table class="mtable"><tr><th>Player</th><th></th><th class="num">Matches</th><th class="num">Goals</th></tr>${d.caps.map(c => `<tr><td><a class="pname" data-card="${esc(c.id)}">${esc(c.name)}</a></td><td>${nat(c.nation)}</td><td class="num">${c.caps}</td><td class="num">${c.goals}</td></tr>`).join("")}</table></div>` : ""}
    ${d.list.map(one).join("") || '<div class="card"><p class="muted">No U20 tournament this year.</p></div>'}
    ${d.past.length ? `<div class="card"><h3>Champions</h3><table class="mtable">${d.past.map(x => `<tr><td>${x.year}</td><td><span>${esc(x.name)}</span></td><td><b>${esc(x.winner)}</b></td></tr>`).join("")}</table></div>` : ""}`;
  body.querySelector("#un-rel").onchange = async e => { const r = await api("/api/u20nat", { release: e.target.value }); if (r.msg) toast(r.msg); };
}

const rsName = (d, id) => (d.names && d.names[id]) || id;
async function u20Reserves(body) {
  const d = await api("/api/reserves");
  const send = async b => { const r = await api("/api/reserves", b); if (r.msg) toast(r.msg); u20Reserves(body); };
  body.innerHTML = `<div class="card"><h3>${d.name ? esc(d.name) : "Reserve league"}${hint("The reserve sides of your league's clubs, on Mondays. Players who do not play for the first team keep sharp and grow there; a player who played or will play within two days rests.")}</h3>
      <label class="chk"><input type="checkbox" id="rs-on" ${d.on ? "checked" : ""}> My club takes part</label>
      <label>Who plays <select id="rs-who">${[["short", "whoever has played little, the young ones first"], ["young", "only the young ones"]].map(([k, l]) => `<option value="${k}" ${k === d.who ? "selected" : ""}>${l}</option>`).join("")}</select></label>
      ${d.next ? `<p>Next: <b>${fmtDate(d.next.date)}</b> · ${club(d.next.home)} v ${club(d.next.away)}</p>` : ""}${d.last ? `<p>Last: ${club(d.last.home)} <b>${d.last.score[0]} – ${d.last.score[1]}</b> ${club(d.last.away)}</p>` : ""}</div>
    ${d.table.length ? `<div class="grid2"><div class="card"><h3>Table</h3><table class="mtable"><tr><th></th><th>Club</th><th class="num">P</th><th class="num">W</th><th class="num">D</th><th class="num">L</th><th class="num">GD</th><th class="num">Pts</th></tr>${d.table.map((r, i) => `<tr class="${r.mine ? "me" : ""}"><td>${i + 1}</td><td>${club(r.club)}</td><td class="num">${r.p}</td><td class="num">${r.w}</td><td class="num">${r.d}</td><td class="num">${r.l}</td><td class="num">${r.gf - r.ga}</td><td class="num"><b>${r.pts}</b></td></tr>`).join("")}</table></div>
      <div class="card"><h3>Your reserves</h3>${d.stats.length ? `<table class="mtable"><tr><th>Player</th><th class="num">Matches</th><th class="num">Goals</th><th class="num">Assists</th><th class="num">Avg</th></tr>${d.stats.map(p => `<tr><td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a></td><td class="num">${p.apps}</td><td class="num">${p.goals || ""}</td><td class="num">${p.assists || ""}</td><td class="num">${p.avg.toFixed(2)}</td></tr>`).join("")}</table>` : '<p class="muted">No matches yet.</p>'}</div></div>` : '<div class="card"><p class="muted">The season runs from February to November.</p></div>'}
    ${d.past.length ? `<div class="card"><h3>Champions</h3><table class="mtable">${d.past.map(x => `<tr><td>${x.year}</td><td><b data-raw>${esc(rsName(d, x.winner))}</b></td></tr>`).join("")}</table></div>` : ""}`;
  $("#rs-on").onchange = e => send({ on: e.target.checked });
  $("#rs-who").onchange = e => send({ who: e.target.value });
}
