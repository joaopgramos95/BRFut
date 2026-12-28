// Transfers: search and negotiate (fee, loan terms, personal terms), offers for your players, contracts,
// loans, free agents and the transfer history. Server side: fm/transfers.py. The table of players: playersearch.js.
let TR_TAB = "find", TR_Q = "";
const money = x => { x = +x || 0; const a = Math.abs(x);
  return (x < 0 ? "−" : "") + (a >= 1e6 ? "€" + (a / 1e6).toFixed(a >= 1e8 ? 0 : 1).replace(/\.0$/, "") + "M" : a >= 1e3 ? "€" + Math.round(a / 1e3) + "k" : "€" + Math.round(a)); };
const parseMoney = s => { s = String(s || "").trim().toLowerCase().replace(/[€,\s]/g, "");
  const m = s.match(/^([\d.]+)(m|k)?$/); if (!m) return NaN; return +m[1] * (m[2] === "m" ? 1e6 : m[2] === "k" ? 1e3 : 1); };
const fmtD = iso => new Date(iso + "T12:00").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
const KIND_LABEL = { buy: "Transfer", loan: "Loan", pre: "Pre-contract", free: "Sign free agent", renew: "New contract" };

async function viewMarket() {
  const t = await api("/api/transfers");
  const n = t.inbox.length;
  const tabs = [["find", "Find players"], ["offers", `Offers${n ? ` <span class="badge-n">${n}</span>` : ""}`], ["squad", "Contracts & list"],
    ["loans", "Loans"], ["free", "Free agents"], ["history", "Talks & history"]];
  view.innerHTML = `<div class="card tr-head"><div class="row" style="gap:18px;flex-wrap:wrap">
      <span class="chip ${t.window ? "gold" : ""}">Window ${t.window ? "open" : "closed"}</span>
      <span>Club money <b>${money(t.money)}</b></span>${t.budget ? `<span>For transfers <b>${money(t.budget.transfer)}</b></span><span>Room for wages <b>${money(t.budget.wages)}</b>/yr</span>` : ""}<span>Wages <b>${money(t.wages)}</b>/yr <span class="muted">(${money(t.wages / 12)}/month)</span></span>
      <span>Squad <b>${t.squad.length}</b> <span class="muted">(${t.squad_min}–${t.squad_max})</span></span>
      ${t.window ? "" : `<span class="muted small">Window closed${t.window_text ? `<span>: ${t.window_text}</span>` : ""}${hint("Each country has its own windows, and a deal needs the buyer's to be open. Free agents can sign any time; from 1 July, players in the last year of their contract can agree a pre-contract.")}</span>`}</div>
    <div class="subtabs">${tabs.map(([k, l]) => `<button data-tr="${k}" class="${k === TR_TAB ? "on" : ""}">${l}</button>`).join("")}</div></div>
    <div id="tr-body"></div>`;
  view.querySelectorAll("[data-tr]").forEach(b => b.onclick = () => { TR_TAB = b.dataset.tr; viewMarket(); });
  ({ find: trFind, offers: trOffers, squad: trSquad, loans: trLoans, free: trFree, history: trHistory })[TR_TAB](t, $("#tr-body"));
}

// Find players: everybody, narrowed by name and by the filters (age, overall, potential, value, asking price, position,
// nationality, the club's country, end of contract, free agents). Name, filters, column and page are kept for the session.
let TR_F = {}, TR_OPTS = null;
const TR_LIST = { sort: "rating", up: false, page: 1, per: 50 }, FA_LIST = { sort: "rating", up: false, page: 1, per: 50 };
let FA_Q = "", FA_POS = "";
const TR_POS = [["", "any position"], ["GK", "goalkeepers"], ["DF", "defenders"], ["MF", "midfielders"], ["FW", "forwards"],
  ...["CB", "RB", "LB", "RWB", "LWB", "CDM", "CM", "CAM", "RM", "LM", "RW", "LW", "ST", "CF"].map(x => [x, x])];
const trOpts = (list, now) => list.map(([k, l]) => `<option value="${k}" ${k === (now || "") ? "selected" : ""}>${l}</option>`).join("");
async function trFind(t, el) {
  if (!TR_OPTS) { TR_OPTS = await api("/api/players/options"); if (!el.isConnected) return; }
  const f = TR_F, v = k => esc(f[k] ?? "");
  const rng = (lbl, a, b, step = 1) => `<label class="f-rng">${lbl} <input type="number" step="${step}" data-ff="${a}" value="${v(a)}" placeholder="min">–<input type="number" step="${step}" data-ff="${b}" value="${v(b)}" placeholder="max"></label>`;
  const names = (list, now) => list.map(c => [I18N.t(c), c]).sort((a, b) => a[0].localeCompare(b[0], I18N.lang))
    .map(([, c]) => `<option value="${esc(c)}" ${c === now ? "selected" : ""}>${esc(c)}</option>`).join("");
  el.innerHTML = `<div class="card"><div class="row"><input id="mq" placeholder="Player name" value="${esc(TR_Q)}" style="min-width:260px">
      <button class="primary" id="ms">Search</button><button id="mclr" class="linkbtn">Clear filters</button></div>
    <div class="tr-filters">
      <label>Show <select data-ff="who">${trOpts([["", "all players"], ["clubs", "players at clubs"], ["free", "only free agents"]], f.who)}</select></label>
      <label>Position <select data-ff="pos">${trOpts(TR_POS, f.pos)}</select></label>
      ${rng("Age", "amin", "amax")}${rng("Overall", "omin", "omax")}${rng("Potential", "pmin", "pmax")}
      ${rng("Value (€M)", "vmin", "vmax", 0.1)}
      <label>Asking up to (€M) <input type="number" step="0.1" data-ff="askmax" data-club value="${v("askmax")}" placeholder="any" style="width:80px"></label>
      <label>Nationality <select data-ff="nat"><option value="">any</option>${names(TR_OPTS.nations, f.nat)}</select></label>
      <label>Club's country <select data-ff="country" data-club><option value="">any</option>${names(TR_OPTS.countries, f.country)}</select></label>
      <label class="chk"><input type="checkbox" data-ff="expiring" data-club ${f.expiring ? "checked" : ""}> contract ends this season</label>
      <label class="chk"><input type="checkbox" data-ff="mine" data-club ${f.mine ? "checked" : ""}> my players too</label>
    </div><div id="mh"></div></div>`;
  const read = () => {
    TR_Q = $("#mq").value.trim();
    el.querySelectorAll("[data-ff]").forEach(i => { f[i.dataset.ff] = i.type === "checkbox" ? i.checked : i.value; });
    el.querySelectorAll("[data-club]").forEach(i => { i.disabled = f.who === "free"; });      // a free agent has no club
  };
  const params = () => {
    const p = { q: TR_Q };
    for (const [k, x] of Object.entries(f)) if (x !== "" && x !== false && x != null) p[k] = x === true ? 1 : ["vmin", "vmax", "askmax"].includes(k) ? Math.round(+x * 1e6) : x;
    return p;
  };
  const load = playerTable($("#mh"), TR_LIST, { params, deal: true, lastWage: () => f.who === "free",
    cols: () => f.who === "free" ? ["name", "pos", "age", "rating", "potential", "value", "wage"] : ["name", "pos", "age", "rating", "potential", "club", "value", "ask", "wage", "until"] });
  const go = () => { read(); load(1); };
  $("#ms").onclick = go; typeSearch($("#mq"), go);
  el.querySelectorAll("[data-ff]").forEach(i => { if (i.type === "number") typeSearch(i, go); else i.onchange = go; });
  $("#mclr").onclick = () => { TR_F = {}; TR_Q = ""; TR_LIST.page = 1; trFind(t, el); };
  read(); load(TR_LIST.page);
}

function trOffers(t, el) {
  if (!t.inbox.length) { el.innerHTML = `<div class="card"><p class="muted">No offers right now.${hint("During a window, clubs bid for players on your transfer list (and sometimes for others), and ask to borrow those you make available for loan.")}</p></div>`; return; }
  const line = o => {
    const p = `<a class="pname" data-card="${esc(o.pid)}">${esc(o.player.name)}</a> <span class="muted small">${o.player.pos} · ${o.player.age} · ${o.player.rating}</span>`;
    if (o.kind === "bid") return `<div class="offer"><div>${club(o.club)} bid <b>${money(o.fee)}</b> for ${p}${o.round ? ' <span class="chip">final offer</span>' : ""}${o.extras_text ? `<div class="small"><span>Plus:</span> <span>${esc(o.extras_text)}</span></div>` : ""}
        <div class="muted small">Received ${fmtD(o.date)} · expires ${fmtD(o.expires)}</div></div>
        <div class="row"><button class="primary" data-a="accept" data-o="${o.id}">Accept</button><button data-a="counter" data-o="${o.id}" data-fee="${o.fee}">Counter…</button><button data-a="reject" data-o="${o.id}">Reject</button></div></div>`;
    if (o.kind === "loan") return `<div class="offer"><div>${club(o.club)} want ${p} on loan until <b>${fmtD(o.until)}</b>, paying <b>${Math.round(o.share * 100)}%</b> of his wage
        ${o.option ? `· ${o.obligation ? "<b>obligation</b>" : "option"} to buy for <b>${money(o.option)}</b>` : ""}
        <div class="muted small">Received ${fmtD(o.date)} · expires ${fmtD(o.expires)}</div></div>
        <div class="row"><button class="primary" data-a="accept" data-o="${o.id}">Accept</button><button data-a="counter" data-o="${o.id}" data-share="${o.share}">Counter…</button><button data-a="reject" data-o="${o.id}">Reject</button></div></div>`;
    return `<div class="offer"><div>${p}'s loan ends ${fmtD(o.expires)}. Make it permanent for <b>${money(o.fee)}</b> (option agreed with ${club(o.club)})?</div>
        <div class="row"><button class="primary" data-a="accept" data-o="${o.id}">Buy him</button><button data-a="reject" data-o="${o.id}">Let him go back</button></div></div>`;
  };
  el.innerHTML = `<div class="card"><h3>Offers received</h3>${t.inbox.map(line).join("")}</div>`;
  el.querySelectorAll("button[data-a]").forEach(b => b.onclick = async () => {
    let more = {};
    if (b.dataset.a === "counter") { const o = t.inbox.find(x => x.id === b.dataset.o); more = await counterBox({ ...o, club: o.club && o.club.id }); if (!more) return; }
    const r = await api("/api/inbox", { id: b.dataset.o, action: b.dataset.a, ...more });
    toast(r.msg); await refresh(); TAB = "market"; viewMarket();
  });
}

function contractCell(p, year) {
  return `<span class="${p.expiring ? "neg" : p.until <= year + 1 ? "warn" : ""}" title="${p.expiring ? "expires at the end of this season: renew or he leaves for free" : ""}">${p.until}</span>`;
}

function trSquad(t, el) {
  const status = p => p.loan ? `<span class="chip">on loan from ${esc(p.loan.from_name)}</span>`
    : p.listed === "sale" ? `<span class="chip gold">for sale ${money(p.list_price)}</span>` : p.listed === "loan" ? `<span class="chip">available for loan</span>` : "";
  el.innerHTML = `<div class="card"><h3>Contracts · ${t.squad.filter(p => p.expiring && !p.loan).length} expire this season${hint("Players whose contract ends this season leave for free on 31 December unless you renew. Listing a player invites bids (sale) or loan requests during the windows; offers arrive under Offers.")}</h3>
    <div class="scrollx"><table class="mtable"><tr><th>Player</th><th class="num">Ovr</th><th class="num">Value</th><th class="num">Wage/yr</th><th class="num">Until</th><th>Status</th><th></th></tr>
    ${t.squad.map(p => `<tr><td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a><div class="muted small">${p.pos} · ${p.age ?? "?"} years · ${p.apps} apps</div></td>
      <td class="num"><b>${p.rating}</b></td><td class="num">${money(p.value)}</td><td class="num">${money(p.wage)}</td><td class="num">${contractCell(p, t.year)}</td>
      <td>${status(p)}${p.talks ? ' <span class="chip">in talks</span>' : ""}</td>
      <td class="acts">${p.loan ? "" : `<button data-renew="${esc(p.id)}">Renew</button>
        ${p.listed ? `<button data-unlist="${esc(p.id)}">Unlist</button>` : `<button data-sell="${esc(p.id)}" data-v="${p.value}">Sell…</button><button data-lend="${esc(p.id)}">Loan out</button>`}
        <button data-rel="${esc(p.id)}" data-cost="${p.release_cost}" data-name="${esc(p.name)}" class="linkbtn">Release</button>`}</td></tr>`).join("")}</table></div></div>`;
  const act = async (path, body) => { toast((await api(path, body)).msg); await refresh(); TAB = "market"; viewMarket(); };
  el.querySelectorAll("[data-renew]").forEach(b => b.onclick = () => openNego(b.dataset.renew, "renew"));
  el.querySelectorAll("[data-unlist]").forEach(b => b.onclick = () => act("/api/list", { pid: b.dataset.unlist, mode: "" }));
  el.querySelectorAll("[data-lend]").forEach(b => b.onclick = () => act("/api/list", { pid: b.dataset.lend, mode: "loan" }));
  el.querySelectorAll("[data-sell]").forEach(b => b.onclick = async () => {
    const v = parseMoney(await prompt("Asking price (e.g. 30M or 750k). Clubs bid around his value; ask more and fewer will come.", money(+b.dataset.v).slice(1)));
    if (v) act("/api/list", { pid: b.dataset.sell, mode: "sale", price: v }); });
  el.querySelectorAll("[data-rel]").forEach(b => b.onclick = () => {
    if (confirm(`Release ${b.dataset.name}? You pay half his remaining wages: ${money(+b.dataset.cost)}. He becomes a free agent.`)) act("/api/release", { pid: b.dataset.rel }); });
}

function trLoans(t, el) {
  const inn = t.squad.filter(p => p.loan);
  const row = (p, where) => `<tr><td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a><div class="muted small">${p.pos} · ${p.age ?? "?"} · ${p.apps} apps</div></td>
    <td class="num"><b>${p.rating}</b></td><td>${where}</td><td>${fmtD(p.loan.until)}</td><td class="num">${Math.round(p.loan.share * 100)}%</td>
    <td>${p.loan.option ? `${p.loan.obligation ? "obligation" : "option"} ${money(p.loan.option)}` : "—"}</td>
    <td>${!p.recall ? "" : p.recall.ok ? `<button data-recall="${esc(p.id)}" data-fee="${p.recall.fee}" data-name="${esc(p.name)}" data-club="${esc(p.recall.club)}" data-key="${p.recall.key ? 1 : ""}">Recall · ${money(p.recall.fee)}</button>`
      : `<span class="muted small" title="${esc(p.recall.why)}">no recall</span>`}</td></tr>`;
  const head = (w, s) => `<tr><th>Player</th><th class="num">Ovr</th><th>${w}</th><th>Until</th><th class="num" title="share of his wage paid by the borrowing club">${s}</th><th>Buy clause</th><th></th></tr>`;
  el.innerHTML = `<div class="card"><h3>Borrowed</h3>${inn.length ? `<table class="mtable">${head("From", "You pay")}${inn.map(p => row(p, esc(p.loan.from_name))).join("")}</table>` : '<p class="muted">Nobody. Search a player and choose Loan in the negotiation.</p>'}</div>
    <div class="card"><h3>Lent out${hint("You can recall a player before his loan ends. The borrower is compensated: the part of any loan fee for the time they lose, plus a share of his value for the rest of the loan, more if he is one of their starters. Loans with an obligation to buy cannot be undone.")}</h3>${t.lent.length ? `<table class="mtable">${head("At", "They pay")}${t.lent.map(p => row(p, club(p.at))).join("")}</table>` : '<p class="muted">Nobody. Make players available for loan under Contracts & list.</p>'}</div>`;
  el.querySelectorAll("[data-recall]").forEach(b => b.onclick = async () => {
    const d = b.dataset;
    if (!confirm(`Recall ${d.name} from ${d.club}? You pay them ${money(+d.fee)}${d.key ? " (he is one of their starters)" : ""}, and he rejoins your squad at once.`)) return;
    toast((await api("/api/recall", { pid: d.recall })).msg); await refresh(); TAB = "market"; viewMarket();
  });
}

function trFree(t, el) {
  el.innerHTML = `<div class="card"><h3>Free agents${hint("Players without a club sign any time, with no fee: agree wage and length with them. Contracts end on 31 December, and players released by clubs join this list.")}</h3>
    <div class="row"><input id="fa-q" placeholder="Filter by name" value="${esc(FA_Q)}"><label>Position <select id="fa-pos">${trOpts(TR_POS, FA_POS)}</select></label></div><div id="fa-list" style="margin-top:8px"></div></div>`;
  const load = playerTable($("#fa-list"), FA_LIST, { params: () => ({ who: "free", q: FA_Q, pos: FA_POS }), deal: true,
    lastWage: () => true, cols: () => ["name", "pos", "age", "rating", "potential", "value", "wage"] });
  const go = () => { FA_Q = $("#fa-q").value.trim(); FA_POS = $("#fa-pos").value; load(1); };
  typeSearch($("#fa-q"), go); $("#fa-pos").onchange = go;
  load(FA_LIST.page);
}

function trHistory(t, el) {
  const kind = { transfer: "transfer", sale: "sale", loan: "loan", free: "free", released: "released", "contract ended": "contract ended", "pre-contract": "pre-contract", "loan → transfer": "loan made permanent" };
  const logRow = e => `<tr><td class="muted small">${fmtD(e.date)}</td><td><a class="pname" data-card="${esc(e.pid)}">${esc(e.name)}</a></td>
    <td>${esc(e.from_name)} → ${esc(e.to_name)}</td><td>${kind[e.kind] || e.kind}</td><td class="num">${e.fee > 0 ? money(e.fee) : e.fee < 0 ? "paid " + money(-e.fee) : ""}</td></tr>`;
  el.innerHTML = `<div class="grid">
    <div class="card"><h3>Open talks</h3>${t.deals.length ? `<table class="mtable">${t.deals.map(d => `<tr><td><a class="pname" data-card="${esc(d.pid)}">${esc(d.name)}</a></td>
      <td>${KIND_LABEL[d.kind]}</td><td class="muted small">${d.stage === "club" ? "with the club" : "personal terms"} · until ${fmtD(d.expires)}</td>
      <td><button data-nego="${esc(d.pid)}" data-k="${d.kind}">Continue</button></td></tr>`).join("")}</table>` : '<p class="muted">None.</p>'}
      ${t.pre.length ? `<h3 style="margin-top:14px">Joining on 1 January</h3><table class="mtable">${t.pre.map(p => `<tr><td><a class="pname" data-card="${esc(p.pid)}">${esc(p.name)}</a></td><td>from ${p.from ? club(p.from) : "—"}</td><td class="num">${money(p.wage)}/yr</td><td>until ${p.until}</td></tr>`).join("")}</table>` : ""}</div>
    <div class="card"><h3>Big moves elsewhere</h3>${t.big.length ? `<table class="mtable">${t.big.map(logRow).join("")}</table>` : '<p class="muted">None yet.</p>'}</div></div>
    <div class="card"><h3>Your club's moves</h3>${t.log.length ? `<div class="scrollx"><table class="mtable">${t.log.map(logRow).join("")}</table></div>` : '<p class="muted">None yet.</p>'}</div>`;
  el.querySelectorAll("[data-nego]").forEach(b => b.onclick = () => openNego(b.dataset.nego, b.dataset.k));
}

function toast(msg) {
  const d = document.createElement("div"); d.className = "toast"; d.textContent = msg;
  document.body.appendChild(d); setTimeout(() => d.remove(), 4200);
}

// ------------------------------------------------------------------ the negotiation window
async function openNego(pid, kind) {
  const p = await api("/api/player?id=" + encodeURIComponent(pid));
  const kinds = (p.deal_options && p.deal_options.kinds) || [];
  const ov = document.createElement("div");
  ov.className = "cardov";
  if (p.woman) ov.dataset.fem = "";
  ov.innerHTML = `<div class="pcard-wrap nego"><button class="pc-x" title="close">×</button><div id="ng" style="width:100%"></div></div>`;
  document.body.appendChild(ov);
  const close = async () => { ov.remove(); if (TAB === "market") viewMarket(); };
  ov.onclick = ev => { if (ev.target === ov || ev.target.classList.contains("pc-x")) close(); };
  const box = ov.querySelector("#ng");
  const c = p.contract;
  const head = `<div class="ng-head">${p.club ? `<img class="crest" src="${p.club.badge}" alt="">` : ""}<div><h2>${esc(p.name)}</h2>
      <div class="muted">${p.pos} · ${p.age ?? "?"} years · overall <b>${Math.round(p.rating)}</b> · potential ${p.potential} · ${p.club ? esc(p.club.name) : "free agent"}</div>
      <div class="muted small">Value ${money(c.value)} · wage ${money(c.wage)}/yr · contract until ${c.until}${c.loan ? ` · on loan from ${esc(c.loan.from_name)}` : ""}</div></div></div>`;
  if (!kinds.length) { box.innerHTML = head + `<p>${esc(p.deal_options.why || "No deal is possible right now.")}</p>`; return; }
  kind = kinds.includes(kind) ? kind : kinds[0];
  const open = () => api("/api/nego/open", { pid, kind }).catch(e => ({ error: e.message }));   // e.g. "not interested in joining a club at this level"
  const say = (path, body) => api(path, body).catch(e => { toast(e.message); return d; });      // refused for a rule (no money, ...): the talks stay as they were
  let d = await open();
  const dots = n => "●".repeat(Math.max(0, n)) + `<span class="off">${"●".repeat(Math.max(0, 4 - n))}</span>`;
  const draw = () => {
    if (d.error) { box.innerHTML = head + kindTabs() + `<p class="neg">${esc(d.error)}</p>`; wireTabs(); return; }
    const st = d.stage;
    const log = d.rounds.map(r => `<div class="ng-msg ${r.who}"><b>${r.who === "you" ? "You" : r.who === "club" ? esc(p.club ? p.club.name : "Club") : esc(p.name)}</b> ${r.who === "you" ? `<span data-ctx="my-offer">${esc(r.text)}</span>` : esc(r.text)}</div>`).join("");
    const mood = `<div class="ng-mood">${["buy", "loan"].includes(d.kind) ? `<span>${esc(p.club ? p.club.name : "Club")} patience <b class="dots">${dots(d.mood.club)}</b></span>` : ""}
      ${d.kind !== "loan" ? `<span>${esc(p.name.split(" ").slice(-1)[0])}'s patience <b class="dots">${dots(d.mood.player)}</b></span>` : ""}</div>`;
    let form = "";
    const years = [], keep = DL_KEEP[pid] = DL_KEEP[pid] || {};
    for (let y = S.year; y <= S.year + 5; y++) years.push(y);
    if (st === "club" && d.kind === "buy") form = `<div class="ng-form"><label>Fee <input id="ng-fee" value="${money(keep.fee || c.value).slice(1)}"></label>
        <button class="primary" id="ng-go">Offer</button><span class="muted small">type 25M or 800k</span></div>
        <p class="small muted">For transfers: <b>${money(d.budget.transfer)}</b></p>
        ${d.alt ? `<p>They would also take <b>${money(d.alt.fee)}</b> and <b>${d.alt.sell_on}%</b> of the next sale. <button id="ng-alt">Offer that</button></p>` : ""}
        ${d.clause ? `<p>His release clause: <b>${money(d.clause)}</b> <button id="ng-clause">Pay the clause</button></p>` : ""}
        ${dealExtras(keep.x, d.swappable)}`;
    else if (st === "club" && d.kind === "loan") form = `<div class="ng-form col">
        <div class="small muted"><span>For transfers: <b>${money(d.budget.transfer)}</b></span> · <span>Room for new wages: <b>${money(d.budget.wages)}</b>/yr</span></div>
        <label>Until <select id="ng-until">${d.ends.map(x => `<option value="${x}">${fmtD(x)}</option>`).join("")}</select></label>
        <label>You pay <input id="ng-share" type="range" min="0" max="100" step="5" value="65"> <b id="ng-sh">65%</b> of his wage (${money(c.wage)}/yr)</label>
        <label>Loan fee <input id="ng-lfee" value="0"></label>
        <label><input type="checkbox" id="ng-opt"> Option to buy at <input id="ng-optfee" value="${money(c.value * 1.1).slice(1)}" style="width:90px"></label>
        <label><input type="checkbox" id="ng-obl"> make it an obligation (the club values that more)</label>
        <div><button class="primary" id="ng-go">Propose loan</button></div></div>`;
    else if (st === "player") form = `<div class="ng-form"><label>Wage per year <input id="ng-wage" value="${money(keep.wage || Math.max(c.wage, 12000)).slice(1)}"></label>
        <label>until <select id="ng-yrs">${years.filter(y => d.kind !== "renew" || y >= c.until).map(y => `<option ${y === d.wants_until ? "selected" : ""}>${y}</option>`).join("")}</select></label>
        <button class="primary" id="ng-go">Offer contract</button><span class="muted small">he would like to sign until ${d.wants_until}</span></div>
        <p class="small muted">Room for new wages: <b>${money(d.budget.wages)}</b>/yr</p>${dealTerms(d, keep.t)}`;
    else form = `<div class="ng-form"><button id="ng-close" class="primary">Close</button></div>`;
    box.innerHTML = head + kindTabs() + mood + `<div class="ng-log">${log || `<p class="muted">${introText(d.kind)}</p>`}</div>` + form +
      (["club", "player"].includes(st) ? `<p><button class="linkbtn" id="ng-cancel">Walk away</button></p>` : "");
    wireTabs();
    const lg = box.querySelector(".ng-log"); lg.scrollTop = lg.scrollHeight;
    const go = $("#ng-go"), sh = $("#ng-share");
    if (sh) sh.oninput = () => $("#ng-sh").textContent = sh.value + "%";
    if ($("#ng-close")) $("#ng-close").onclick = close;
    if ($("#ng-cancel")) $("#ng-cancel").onclick = async () => { await api("/api/nego/cancel", { pid }); close(); };
    if (!go) return;
    if ($("#ng-alt")) $("#ng-alt").onclick = async () => { keep.fee = d.alt.fee; keep.x = { sell_on: d.alt.sell_on }; d = await say("/api/nego/fee", { pid, fee: d.alt.fee, extras: keep.x }); draw(); };
    if ($("#ng-clause")) $("#ng-clause").onclick = async () => { if (!confirm(`Pay the release clause of ${money(d.clause)}? The club cannot say no.`)) return; d = await say("/api/nego/fee", { pid, clause: true }); draw(); };
    box.querySelectorAll("input").forEach(i => i.onkeydown = e => { if (e.key === "Enter") go.click(); });
    go.onclick = async () => {
      if (st === "club" && d.kind === "buy") {
        const fee = parseMoney($("#ng-fee").value); if (!fee) return toast("Type a fee like 25M or 800k.");
        keep.fee = fee; keep.x = readExtras(box);
        d = await say("/api/nego/fee", { pid, fee, extras: keep.x });
      } else if (st === "club") {
        const opt = $("#ng-opt").checked ? parseMoney($("#ng-optfee").value) : null;
        d = await say("/api/nego/loan", { pid, until: $("#ng-until").value, share: +$("#ng-share").value / 100,
          fee: parseMoney($("#ng-lfee").value) || 0, option: opt, obligation: $("#ng-obl").checked });
      } else {
        const wage = parseMoney($("#ng-wage").value); if (!wage) return toast("Type a wage like 2.5M or 400k.");
        keep.wage = wage; keep.t = readTerms(box);
        d = await say("/api/nego/terms", { pid, wage, until: +$("#ng-yrs").value, extras: keep.t });
      }
      draw();
      if (d.stage === "done") { delete DL_KEEP[pid]; await refresh(); TAB === "market" || true; }
    };
  };
  const introText = k => ({ buy: "Make an offer for the fee. If the club accepts, you then agree wage and contract length with the player.",
    loan: "Propose the loan terms: how long, how much of his wage you pay, any loan fee, and an option or obligation to buy.",
    pre: "His contract ends on 31 December. Agree terms now and he joins you for free on 1 January.",
    free: "He has no club: agree a wage and contract length and he signs at once.",
    renew: "Offer a new contract. Players nearing the end of their deal leave for free if you do not renew." })[k];
  const kindTabs = () => kinds.length > 1 ? `<div class="subtabs">${kinds.map(k => `<button data-k="${k}" class="${k === kind ? "on" : ""}">${KIND_LABEL[k]}</button>`).join("")}</div>` : "";
  const wireTabs = () => box.querySelectorAll("[data-k]").forEach(b => b.onclick = async () => { kind = b.dataset.k; d = await open(); draw(); });
  draw();
}

// the player card: contract line and the deal buttons
async function cardDeal(el, pid) {
  const p = await api("/api/player?id=" + encodeURIComponent(pid));
  const c = p.contract;
  if (!c || p.retired) { el.innerHTML = p.retired ? '<span class="muted">Retired.</span>' : ""; return; }
  const kinds = p.deal_options.kinds;
  let html = `<div class="pc-contract"><span>Wage <b>${money(c.wage)}</b>/yr</span><span>Contract until <b class="${c.expiring ? "neg" : ""}">${c.until}</b></span>
    ${c.loan ? `<span>On loan from <b>${esc(c.loan.from_name)}</b> until ${fmtD(c.loan.until)}</span>` : ""}
    ${c.listed === "sale" ? `<span class="chip gold">for sale ${money(c.list_price)}</span>` : c.listed === "loan" ? '<span class="chip">available for loan</span>' : ""}</div>${clauseLine(c, p.mine)}`;
  if (p.mine) html += kinds.includes("renew") ? `<div class="row"><button data-dk="renew">Renew contract</button><button data-go-market>Transfer list…</button>${c.clauses && c.clauses.option ? `<button data-ext>Use the option: one more year</button>` : ""}<button data-cut>Ask for a wage cut…</button></div>` : "";
  else if (kinds.length) html += `<div class="row">${kinds.map(k => `<button data-dk="${k}" class="${k === kinds[0] ? "primary" : ""}">${KIND_LABEL[k]}…</button>`).join("")}</div>`;
  else if (p.deal_options.why) html += `<div class="muted small">${esc(p.deal_options.why)}</div>`;
  el.innerHTML = html;
  el.querySelectorAll("[data-dk]").forEach(b => b.onclick = () => { el.closest(".cardov").remove(); openNego(pid, b.dataset.dk); });
  if (el.querySelector("[data-cut]")) el.querySelector("[data-cut]").onclick = () => { el.closest(".cardov").remove(); wageCut(pid, p.name); };
  if (el.querySelector("[data-ext]")) el.querySelector("[data-ext]").onclick = async () => { const r = await api("/api/contract/extend", { pid }); toast(r.msg); el.closest(".cardov").remove(); await refresh(); };
  const gm = el.querySelector("[data-go-market]");
  if (gm) gm.onclick = () => { el.closest(".cardov").remove(); TR_TAB = "squad"; show("market"); };
}
