// Office › Money (fm/budgets.py, fm/clauses.py): the two budgets, bank loans, financial fair play, the season's
// accounts and what is owed on players. Management › Members (fm/members.py) and Partners (fm/partners.py); Office ›
// Vision (fm/vision.py); and, on the Stadium tab, the pitch (fm/weather.py) and a new ground (fm/stadium.py).
let MN_LOAN = 0;
async function viewMoney() {
  const d = await api("/api/money");
  if (d.none) return;
  const f = d.ffp, y = d.season, pct = x => Math.round(100 * x) + "%";
  const OWE = { later: "rest of the fee", addon: "add-on", sell_on: "share of his next transfer", buyback: "buy-back clause" };
  const oweTxt = o => o.kind === "sell_on" ? `${o.pct}%` : money(o.amount);
  const cat = d.cats.map(k => [k, y[k]]).filter(x => x[1]);
  view.innerHTML = `<div class="page-title"><h1>Money</h1><span>${eur(d.money)}</span></div>
    <div class="grid">
      <div class="card"><h3>Budgets${hint("The board splits the club's money at the start of the season and again in July. Selling players puts most of the fee back into the transfer budget. You can move money between the two: a euro of yearly wages costs what it costs until the end of the contracts.")}</h3>
        <table class="mtable"><tr><td>For transfers</td><td class="num"><b class="${d.transfer < 0 ? "neg" : ""}">${money(d.transfer)}</b></td></tr>
          <tr><td>For wages, a year</td><td class="num"><b>${money(d.wage_budget)}</b></td></tr><tr><td class="muted">Wages today</td><td class="num">${money(d.wages)}</td></tr>
          <tr><td class="muted">Room for new wages</td><td class="num ${d.wage_left < 0 ? "neg" : "ok"}">${money(d.wage_left)}</td></tr></table>
        <div class="row"><label>Move <input id="mn-x" size="8" placeholder="2M"></label><button data-shift="1">to wages</button><button data-shift="-1">to transfers</button></div>
        <p><button id="mn-ask" ${d.asked ? "disabled" : ""}>Ask the board for more</button> ${d.asked ? '<span class="muted small">They have answered for this half of the season.</span>' : ""}</p></div>
      <div class="card"><h3>Bank loans${hint("The bank lends by the club's yearly income and what it owes already. The instalment leaves the account every month; you can pay a loan back early.")}</h3>
        ${d.loans.length ? `<table class="mtable"><tr><th>Owed</th><th class="num">A month</th><th class="num">Rate</th><th></th></tr>${d.loans.map(l => `<tr><td>${money(l.left)}${l.purpose === "stadium" ? ' <span class="chip">stadium</span>' : ""}</td><td class="num">${money(l.pay)}</td><td class="num">${(l.rate * (l.rate < 1 ? 100 : 1)).toFixed(1)}%</td><td><button data-repay="${l.id}">Pay it back</button></td></tr>`).join("")}</table>` : '<p class="muted">The club owes nothing.</p>'}
        <p>The bank would lend up to <b>${money(d.limit)}</b></p>
        ${d.limit > 0 ? `<div class="row"><label>Amount <input id="mn-loan" size="8" placeholder="${money(d.limit / 2).slice(1)}"></label><button id="mn-quote">See the conditions</button></div><div id="mn-quotes"></div>` : ""}</div>
      ${!f.on ? "" : `<div class="card"><h3>Financial fair play${hint("Wages, the yearly cost of the players bought and the staff must stay under a share of the club's income. The accounts are checked at the end of the season: a warning first, then fines, then a season without paying transfer fees.")}</h3>
        ${f.limit == null ? `<p>${pct(f.share)} <span class="muted">of income</span></p><p class="muted">There is no such rule in your league.</p>` : `<p class="big ${f.share > f.limit ? "neg" : ""}">${pct(f.share)} <span class="muted small">of income · limit ${pct(f.limit)}</span></p>${f.known ? "" : `<p class="muted small">An estimate: the club's real accounts are looked at after a full year.</p>`}<div class="meter"><i style="width:${Math.min(100, 100 * f.share / f.limit)}%;${f.share > f.limit ? "background:var(--warn)" : ""}"></i></div>`}
        ${f.breaches ? `<p class="warnline">Breaches so far: <b>${f.breaches}</b></p>` : ""}${f.ban ? `<p class="warnline">No transfer fees may be paid until ${fmtD(f.ban)}</p>` : ""}</div>`}
    </div>
    <div class="grid"><div class="card"><h3>Accounts ${S.year}</h3>${cat.length ? `<table class="mtable">${cat.map(([k, v]) => `<tr><td>${mnCat(k)}</td><td class="num ${v < 0 ? "neg" : "ok"}">${v > 0 ? "+" : ""}${money(v)}</td></tr>`).join("")}</table>` : '<p class="muted">The first month has not closed yet.</p>'}</div>
      <div class="card"><h3>Month by month</h3>${d.accounts.length ? `<div class="scrollx"><table class="mtable"><tr><th>Month</th><th class="num">In</th><th class="num">Out</th><th class="num">In the account</th></tr>${[...d.accounts].reverse().slice(0, 14).map(a => mnMonth(a)).join("")}</table></div>` : '<p class="muted">The first month has not closed yet.</p>'}</div></div>
    <div class="card"><h3>Owed on players</h3>${d.book.length ? `<table class="mtable">${d.book.map(o => `<tr><td><a class="pname" data-card="${esc(o.pid)}">${esc(o.name)}</a></td><td><span>${OWE[o.kind] || esc(o.kind)}</span></td><td>${o.mine ? "from" : "to"} <span data-raw>${esc(o.club)}</span></td><td class="muted small">${o.date ? fmtD(o.date) : ""}</td>
      <td class="num ${o.kind === "buyback" ? "" : o.mine ? "ok" : "neg"}">${oweTxt(o)}</td><td>${o.can ? `<button data-bb="${esc(o.pid)}">Buy him back</button>` : ""}</td></tr>`).join("")}</table>` : '<p class="muted">Nothing.</p>'}</div>`;
  const send = async (path, body) => { const r = await api(path, body); toast(r.msg); if (r.ok) { S = await api("/api/state"); viewMoney(); } };
  view.querySelectorAll("[data-shift]").forEach(b => b.onclick = () => { const v = parseMoney($("#mn-x").value); if (v) send("/api/money/shift", { amount: v * +b.dataset.shift }); });
  $("#mn-ask").onclick = () => send("/api/money/ask", {});
  view.querySelectorAll("[data-repay]").forEach(b => b.onclick = () => send("/api/money/repay", { id: +b.dataset.repay }));
  view.querySelectorAll("[data-bb]").forEach(b => b.onclick = () => send("/api/money/buyback", { pid: b.dataset.bb }));
  if ($("#mn-quote")) $("#mn-quote").onclick = async () => {
    const v = parseMoney($("#mn-loan").value || $("#mn-loan").placeholder); if (!v) return;
    const q = await api("/api/money/quote?amount=" + v);
    $("#mn-quotes").innerHTML = `<table class="mtable">${q.rows.map(r => `<tr><td>${r.years} years</td><td class="num">${(r.rate * (r.rate < 1 ? 100 : 1)).toFixed(1)}%</td><td class="num">${money(r.monthly)}/month</td><td class="num muted">${money(r.total)} in all</td><td><button class="primary" data-borrow="${r.years}">Borrow ${money(v)}</button></td></tr>`).join("")}</table>`;
    view.querySelectorAll("[data-borrow]").forEach(b => b.onclick = () => send("/api/money/borrow", { amount: v, years: +b.dataset.borrow }));
  };
}
const MN_CATS = { tickets: "Gates", members: "Members and season tickets", sponsors: "Sponsors", shirts: "Shirt sales", sales: "Players sold", other_in: "Prizes, television and the rest",
  wages: "Players' wages", signings: "Players signed", bank: "Bank loans", overhead: "Commercial operating costs (20%)", other_out: "Everything else" };
const mnCat = k => MN_CATS[k] || k;
function mnMonth(a) {
  const v = Object.keys(MN_CATS).map(k => a[k] || 0), up = v.filter(x => x > 0).reduce((p, x) => p + x, 0), down = v.filter(x => x < 0).reduce((p, x) => p + x, 0);
  return `<tr><td>${fmtD(a.date)}</td><td class="num ok">${money(up)}</td><td class="num neg">${money(down)}</td><td class="num"><b>${money(a.money)}</b></td></tr>`;
}

// ------------------------------------------------------------------ Management › Members
async function viewMembers() {
  const d = await api("/api/members");
  if (d.none) return;
  const n = x => Math.round(x).toLocaleString("en"), p = d.prices, arrow = (now, to) => to > now * 1.03 ? '<span class="ok">▲</span>' : to < now * .97 ? '<span class="neg">▼</span>' : "";
  view.innerHTML = `<div class="page-title"><h1>Members</h1><span>${n(d.total)} members · ${n(d.holders)} season tickets</span></div>
    <div class="grid"><div class="card"><h3>Season tickets${hint("Sold before the season: a seat at every home league match. Money at once, a fuller ground, but less at the gate on the day.")}</h3><p class="big">${n(d.holders)} <span class="muted small">of ${n(d.capacity)} seats</span></p>
        <p>Price a season <b>${eur(p.season)}</b> <span class="muted small">usual for a club like yours: ${eur(d.usual.season)}</span></p><p class="muted">Worth ${eur(d.season_income)} a season${d.sale ? "" : ". A new price counts from the next season's sale"}</p>
        <label>€ <input type="number" id="mb-season" min="1" step="1" value="${Math.round(p.season)}" style="width:100px"></label></div>
      <div class="card" style="grid-column:span 2"><h3>Members' plans${hint("The supporters' programme: a monthly fee for benefits. Cheap plans bring many people, dear ones fewer. Results, the fan base and the mood of the supporters decide how many are interested; they join and leave week by week.")}</h3>
        <div class="scrollx"><table class="mtable"><tr><th>Plan</th><th class="num">Members</th><th class="num">€ a month</th><th class="num">Usual</th><th class="num">Income a month</th></tr>${d.plans.map((l, i) => `<tr><td><b>${l}</b><div class="muted small">${d.what[i]}</div></td><td class="num"><b>${n(d.n[i])}</b> ${arrow(d.n[i], d.targets[i])}</td>
          <td class="num"><input type="number" data-plan="${i}" min="0.5" step="0.5" value="${p.plans[i]}" style="width:86px"></td><td class="num muted">${d.usual.plans[i]}</td><td class="num">${eur(d.n[i] * p.plans[i])}</td></tr>`).join("")}</table></div>
        <p>Every month: <b>${eur(d.monthly)}</b></p></div></div>
    <p><button class="primary" id="mb-set">Set these prices</button> <button id="mb-usual">Back to the usual prices</button></p>
    ${d.log.length > 1 ? `<div class="card"><h3>Members over time</h3>${sparkBars(d.log.map(x => [mbWhen(x), mbN(x)]))}</div>` : ""}`;
  const send = async body => { const r = await api("/api/members", body); toast(r.msg || "Prices set."); viewMembers(); };
  $("#mb-set").onclick = () => send({ season: +$("#mb-season").value, plans: [...view.querySelectorAll("[data-plan]")].map(x => +x.value) });
  $("#mb-usual").onclick = () => send({ season: null, plans: null });
}
const mbWhen = x => x.date, mbN = x => x.n.reduce((a, b) => a + b, 0);
const sparkBars = rows => { const top = Math.max(1, ...rows.map(r => r[1])); return `<div class="sbars">${rows.map(([l, v]) => `<div title="${esc(l)}: ${Math.round(v).toLocaleString("en")}"><i style="height:${Math.max(2, 100 * v / top)}%"></i><small>${esc(String(l).slice(2, 7))}</small></div>`).join("")}</div>`; };

// ------------------------------------------------------------------ Management › Partners
async function viewPartners() {
  const d = await api("/api/partners");
  if (d.none) return;
  const kid = p => `<a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a> <span class="muted small">${p.pos} · ${p.age} · ${p.rating}</span>`;
  const up = x => x.kind === "big", ODDS = { good: "likely to accept", fair: "may accept", poor: "unlikely" };
  const sugg = (l, k) => l && l.length ? `<h4>${k === "big" ? "Bigger clubs" : "Smaller clubs"}</h4><table class="mtable">${l.map(c => `<tr><td>${club({ id: c.club, name: c.name, badge: `/img/badge?club=${encodeURIComponent(c.club)}` })}</td><td class="muted small"><span>${esc(c.country)}</span></td><td class="num">${c.strength}</td>
      <td class="small">${k === "big" ? "they pay you" : "you pay"} <b>${money(c.sum)}</b>/yr</td><td class="small muted">${ODDS[c.odds]}</td><td>${c.asked ? '<span class="muted small">asked this year</span>' : `<button data-prop="${esc(c.club)}">Propose</button>`}</td></tr>`).join("")}</table>` : "";
  view.innerHTML = `<div class="page-title"><h1>Partner clubs</h1></div>
    <div class="card"><p>${hint("A bigger club lends you youngsters it cannot use and gets the first look at yours; a smaller one gives your youngsters matches and lets you buy its talents for less. A partnership lasts some seasons, and good results keep both sides happy.")} A smaller partner gives your youngsters matches. A bigger one lends you its own.</p></div>
    ${d.list.length ? d.list.map(x => `<div class="card"><h3>${up(x) ? "Bigger partner" : "Smaller partner"}</h3><div class="row"><b>${club({ id: x.club, name: x.name, badge: `/img/badge?club=${encodeURIComponent(x.club)}` })}</b> <span class="muted"><span>${esc(x.country)}</span> · strength ${x.strength} · until ${x.until} · ${up(x) ? "they pay you" : "you pay"} ${money(x.sum)}/yr</span><div class="spacer"></div><button class="linkbtn" data-pend="${esc(x.club)}">End the partnership</button></div>
      ${x.talents.length ? `<p class="small">Their talents: ${x.talents.map(kid).join(", ")}</p>` : ""}</div>`).join("") : '<div class="card"><p class="muted">No partners yet.</p></div>'}
    <div class="card"><h3>Propose a partnership</h3><div class="partner-suggestions"><div>${sugg(d.suggest.small, "small")}</div><div>${sugg(d.suggest.big, "big")}</div></div>
      <div class="row" style="margin-top:8px"><input id="pt-q" placeholder="Another club"><button id="pt-s">Search</button></div><div id="pt-r"></div></div>
    ${d.kids.length ? `<div class="card"><h3>Youngsters you could lend</h3><table class="mtable">${d.kids.map(p => `<tr><td>${kid(p)}</td><td>${p.to.map(([c, n]) => `<button data-lendk="${esc(p.id)}" data-to="${esc(c)}">${esc(n)}</button>`).join(" ")}</td></tr>`).join("")}</table></div>` : ""}`;
  const send = async (path, body) => { const r = await api(path, body); toast(r.msg); viewPartners(); };
  const wire = root => root.querySelectorAll("[data-prop]").forEach(b => b.onclick = () => send("/api/partners/propose", { club: b.dataset.prop }));
  wire(view);
  view.querySelectorAll("[data-pend]").forEach(b => b.onclick = () => send("/api/partners/end", { club: b.dataset.pend }));
  view.querySelectorAll("[data-lendk]").forEach(b => b.onclick = () => send("/api/partners/lend", { pid: b.dataset.lendk, club: b.dataset.to }));
  $("#pt-s").onclick = async () => { const q = $("#pt-q").value.trim(); if (q.length < 2) return; const r = await api("/api/search?q=" + encodeURIComponent(q)); const l = (Array.isArray(r) ? r : r.clubs || []).slice(0, 12);
    $("#pt-r").innerHTML = l.length ? `<table class="mtable">${l.map(c => `<tr><td>${club(c)}</td><td class="muted small"><span>${esc(c.country || "")}</span></td><td><button data-prop="${esc(c.id)}">Propose</button></td></tr>`).join("")}</table>` : '<p class="muted">No club found.</p>'; wire($("#pt-r")); };
}

// ------------------------------------------------------------------ Office › Vision
async function viewVision() {
  const d = await api("/api/vision");
  if (d.none) return;
  const ST = { open: "", met: '<span class="chip ok">done</span>', failed: '<span class="chip inj">missed</span>', dropped: '<span class="chip">set aside</span>' };
  const WG = { required: '<span class="chip gold">essential</span>', preferred: '<span class="chip">important</span>', welcome: '<span class="chip">welcome</span>' };
  view.innerHTML = `<div class="page-title"><h1>Vision</h1><span>${d.from}–${d.to}</span></div>
    <div class="card vision"><h2>${d.theme}</h2><p>${d.line}</p><p>The board's trust: <b>${d.board}</b> / 100</p><div class="meter"><i style="width:${d.board}%"></i></div></div>
    <div class="card"><h3>The plan${hint("Set when you take the club, for several seasons. Aims that weigh more move the board more when they are met or missed. Once in a plan you may ask for one aim to be set aside: the board will want something back in trust.")}</h3><table class="mtable">${d.aims.map(a => `<tr><td><b>${esc(a.text)}</b><div class="muted small">${a.each ? "every season" : ""}</div></td>
      <td>${WG[a.weight] || a.weight}</td><td class="num">${esc(a.now || "")}</td><td>${ST[a.state] ?? ""}${a.state === "open" ? (a.ok ? '<span class="chip ok">on course</span>' : '<span class="chip">not yet</span>') : ""}</td>
      <td>${a.state === "open" && !d.asked ? `<button class="linkbtn" data-vdrop="${a.id}">Ask to set it aside</button>` : ""}</td></tr>`).join("")}</table></div>
    ${d.log.length ? `<div class="card"><h3>So far</h3>${d.log.filter(x => x[1].length).map(x => `<div class="small"><b>${x[0]}</b> ${x[1].map(t => `<div>${esc(t)}</div>`).join("")}</div>`).join("") || '<p class="muted">Nothing to settle yet.</p>'}</div>` : ""}`;
  view.querySelectorAll("[data-vdrop]").forEach(b => b.onclick = async () => { const r = await api("/api/vision/drop", { id: +b.dataset.vdrop }); toast(r.msg); viewVision(); });
}

// ------------------------------------------------------------------ on the Stadium tab: the pitch, a new ground
let GR = { site: "old", boxes: "none", seats: 0, loan: 0, years: 15, name: "" };
async function groundCards(el) {
  const [p, g] = await Promise.all([api("/api/pitch"), api("/api/ground")]);
  if (!el || !el.isConnected || p.none) return;
  const w = p.next;
  el.innerHTML = `<div class="grid2 stadium"><div class="card"><h3>The pitch${hint("Matches and rain wear the grass; the groundsmen bring it back. A poor pitch spoils the passing game and hurts players; a perfect one helps whoever keeps the ball.")}</h3>
      <p class="big-num">${p.turf ? "" : p.quality} <span class="muted">${p.word}</span></p>${p.turf ? "" : `<div class="meter"><i style="width:${p.quality}%"></i></div>
      <table class="tight">${p.options.map(([k, l, c]) => `<tr class="${k === p.care ? "on" : ""}"><td>${l}</td><td>${eur(c)}/month</td><td><button data-care="${k}">Use</button></td></tr>`).join("")}</table>`}
      ${w ? `<p>Next match: <span>${dayLine(w, null)}</span></p>${p.advice ? `<p class="muted small">${p.advice}</p>` : ""}` : ""}</div>
    <div class="card" id="gr-card"></div></div>`;
  el.querySelectorAll("[data-care]").forEach(b => b.onclick = async () => { const r = await api("/api/pitch", { care: b.dataset.care }); toast(r.msg); groundCards(el); });
  groundNew(el.querySelector("#gr-card"), g, el);
}
async function groundNew(box, g, el) {
  if (g.project) {
    const x = g.project;
    box.innerHTML = `<h3>New stadium</h3><p>${x.name ? `<b data-raw>${esc(x.name)}</b> · ` : ""}<b>${(+x.seats).toLocaleString("en")}</b> seats</p>${x.end ? `<p>It opens about <b>${fmtDate(x.end)}</b></p>` : ""}
      ${x.start && x.end ? `<div class="meter"><i style="width:${Math.max(2, Math.min(100, 100 * (new Date(S.date) - new Date(x.start)) / (new Date(x.end) - new Date(x.start))))}%"></i></div>` : ""}<p class="muted">Still to pay: ${eur(x.left ?? 0)}, ${eur(x.monthly ?? 0)} a month. You play at the old ground until then.</p>`;
    return;
  }
  if (!GR.seats) GR.seats = g.suggest;
  const q = await api(`/api/ground/quote?seats=${GR.seats}&site=${GR.site}&boxes=${GR.boxes}&loan=${GR.loan}`);
  const l = (q.loans || []).find(x => x.years === +GR.years) || (q.loans || [])[0];
  const rad = (k, list) => list.map(x => `<label class="u20-opt"><input type="radio" name="gr-${k}" value="${x[0]}" ${GR[k] === x[0] ? "checked" : ""}> ${x[1]}${x[4] && typeof x[4] === "string" ? ` <span class="muted small">${x[4]}</span>` : ""}</label>`).join("");
  box.innerHTML = `<h3>Build a new stadium${hint("Part of the price is paid when the works begin, the rest month by month until it opens. You play at the old ground meanwhile. A new ground draws bigger crowds for a while.")}</h3>
    <label>Seats <input type="number" id="gr-seats" min="${g.min}" max="${g.max}" step="500" value="${q.seats}" style="width:110px"></label>
    <h4>Where</h4>${rad("site", g.sites)}<h4>Boxes and hospitality</h4>${rad("boxes", g.boxes)}
    <table class="tight"><tr><td>Cost</td><td><b>${eur(q.cost)}</b></td></tr><tr><td>To begin</td><td>${eur(q.down)}</td></tr><tr><td>Then, a month</td><td>${eur(q.monthly)}</td></tr><tr><td>Works</td><td>${q.months} months</td></tr>${q.old ? `<tr><td>Sale of the old ground</td><td>+${eur(q.old)}</td></tr>` : ""}<tr><td>Club money</td><td>${eur(g.money)}</td></tr></table>
    <p><label>Bank loan <input id="gr-loan" size="8" value="${GR.loan ? money(GR.loan).slice(1) : ""}" placeholder="0"></label> <span class="muted small">up to ${money(g.bank)}</span> <label>over <select id="gr-years">${g.years.map(y => `<option value="${y}" ${y === +GR.years ? "selected" : ""}>${y}</option>`).join("")}</select> years</label></p>
    ${l ? `<p class="small">The loan costs <b>${eur(l.monthly)}</b> a month at ${(l.rate * (l.rate < 1 ? 100 : 1)).toFixed(1)}%</p>` : ""}
    <p><label>Name <input id="gr-name" maxlength="50" value="${esc(GR.name)}" placeholder="the same as today"></label></p>
    <p><button class="primary" id="gr-go" ${g.works ? "disabled" : ""}>Build it</button> ${g.works ? '<span class="muted small">Not while the expansion goes on.</span>' : ""}</p>`;
  const again = () => groundNew(box, g, el);
  box.querySelector("#gr-seats").onchange = e => { GR.seats = +e.target.value; again(); };
  box.querySelectorAll("[name=gr-site],[name=gr-boxes]").forEach(r => r.onchange = () => { GR[r.name.slice(3)] = r.value; again(); });
  box.querySelector("#gr-loan").onchange = e => { GR.loan = parseMoney(e.target.value || "0") || 0; again(); };
  box.querySelector("#gr-years").onchange = e => { GR.years = +e.target.value; again(); };
  box.querySelector("#gr-name").onchange = e => { GR.name = e.target.value; };
  box.querySelector("#gr-go").onclick = async () => {
    if (!confirm(`Build a new stadium for ${eur(q.cost)}? The first payment is ${eur(q.down)}.`)) return;
    const r = await api("/api/ground/start", { ...GR, seats: q.seats, years: +GR.years }); toast(r.msg); if (r.ok) { await refresh(); show("stadium"); } };
}
