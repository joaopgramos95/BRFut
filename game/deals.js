// The small print of a deal (fm/clauses.py): add-ons, part paid later, a share of the next sale, buy-back, players in
// exchange; the place in the squad and the clauses of a contract; and the window for a counter-offer.
const ADDON_L = { apps: "matches", goals: "goals", title: "if he wins a title" };
let DL_KEEP = {};                                    // what was typed, kept from one round to the next: player id -> values
const numIn = (id, v, ph = "0", w = 80) => `<input id="${id}" value="${v ? money(v).slice(1) : ""}" placeholder="${ph}" style="width:${w}px">`;
const pctSel = (id, v, list) => `<select id="${id}">${list.map(x => `<option value="${x}" ${x === (v || 0) ? "selected" : ""}>${x ? x + "%" : "–"}</option>`).join("")}</select>`;

function dealExtras(x, swap, sell) {
  x = x || {};
  const ad = x.addons || [], some = Object.keys(x).length;
  return `<details class="dl-x" ${some ? "open" : ""}><summary>Clauses and exchanges</summary>
    <div class="dl-grid">
      <label>Of the fee, a year later ${numIn("dx-later", x.later)}</label>
      <label>Share of the next sale ${pctSel("dx-sell", x.sell_on, [0, 5, 10, 15, 20, 25, 30, 40, 50])}</label>
      <label>Buy-back clause at ${numIn("dx-bb", x.buyback)}</label></div>
    <div class="dl-adds">${[0, 1, 2].map(i => { const a = ad[i] || {}; return `<div class="row"><span class="small muted">Add-on</span> ${numIn("dx-a" + i, a.amount)} <select id="dx-k${i}"><option value="apps" ${a.kind === "apps" ? "selected" : ""}>after matches</option><option value="goals" ${a.kind === "goals" ? "selected" : ""}>after goals</option><option value="title" ${a.kind === "title" ? "selected" : ""}>if he wins a title</option></select> <input id="dx-n${i}" type="number" min="1" max="300" value="${a.n || 25}" style="width:66px"></div>`; }).join("")}</div>
    ${swap && swap.length ? `<div><span class="small muted">${sell ? "Players you want in exchange" : "Players you give in exchange"}</span>${hint(sell ? "They count for what they are worth to their club. You need room for them in the squad and in the wages." : "The club looks at what each of them would be worth to it: a player far below its level is worth little there. Up to four.")}
      ${[0, 1, 2, 3].map(i => `<select class="dx-swap"><option value="">–</option>${swap.map(q => `<option value="${esc(q.id)}" ${(x.swap || [])[i] === q.id ? "selected" : ""}>${esc(q.name)} · ${q.pos} · ${q.rating} · ${money(q.value)}</option>`).join("")}</select>`).join("")}</div>` : ""}</details>`;
}
function readExtras(root) {
  const q = s => root.querySelector(s), x = {};
  if (!q("#dx-later")) return null;
  const m = s => parseMoney(q(s).value) || 0;
  if (m("#dx-later")) x.later = m("#dx-later");
  if (+q("#dx-sell").value) x.sell_on = +q("#dx-sell").value;
  if (m("#dx-bb")) x.buyback = m("#dx-bb");
  const a = [0, 1, 2].filter(i => m("#dx-a" + i)).map(i => ({ kind: q("#dx-k" + i).value, n: +q("#dx-n" + i).value || 1, amount: m("#dx-a" + i) }));
  if (a.length) x.addons = a;
  const s = [...root.querySelectorAll(".dx-swap")].map(e => e.value).filter(Boolean);
  if (s.length) x.swap = [...new Set(s)];
  return x;
}

function dealTerms(d, x) {
  x = x || { role: d.expects };
  const role = d.roles.find(r => r[0] === (x.role || d.expects)) || d.roles[0];
  return `<div class="dl-terms"><label>Place in the squad <select id="dt-role">${d.roles.map(([k, l]) => `<option value="${k}" ${k === role[0] ? "selected" : ""}>${l}</option>`).join("")}</select></label>
      <span class="muted small">he sees himself as: <b>${(d.roles.find(r => r[0] === d.expects) || [0, ""])[1]}</b></span>${hint("Players hold you to it: promise a place in the eleven and leave him out, and he will come to complain. A better place than he expects makes him accept less money.")}</div>
    <details class="dl-x" ${["signing", "app", "goal", "rise", "release", "option"].some(k => x[k]) ? "open" : ""}><summary>Bonuses and clauses</summary><div class="dl-grid">
      <label>On signing ${numIn("dt-sign", x.signing)}</label><label>A match ${numIn("dt-app", x.app)}</label><label>A goal ${numIn("dt-goal", x.goal)}</label>
      <label>Rise every season ${pctSel("dt-rise", x.rise, [0, 5, 10, 15, 20])}</label><label>Release clause ${numIn("dt-rel", x.release, money(d.value * 1.5).slice(1))}</label>
      <label class="chk"><input type="checkbox" id="dt-opt" ${x.option ? "checked" : ""}> One more year, if the club wants</label></div></details>`;
}
function readTerms(root) {
  const q = s => root.querySelector(s), m = s => parseMoney(q(s).value) || 0;
  if (!q("#dt-role")) return null;
  return { role: q("#dt-role").value, signing: m("#dt-sign"), app: m("#dt-app"), goal: m("#dt-goal"), rise: +q("#dt-rise").value, release: m("#dt-rel"), option: q("#dt-opt").checked };
}

// the answer to an offer: {amount, extras} for a bid, {amount} or {loan_only} for a loan; null when closed
async function counterBox(o) {
  const loan = o.kind === "loan", theirs = !loan && o.club ? await api("/api/swappable?club=" + encodeURIComponent(o.club)) : [];
  return new Promise(done => {
    const ov = document.createElement("div");
    ov.className = "cardov";
    ov.innerHTML = `<div class="card counter" role="dialog" aria-label="Counter-offer"><button class="pc-x" title="close">×</button><h2>Your answer</h2>
      ${loan ? `<label>They pay of his wage <input id="cb-share" type="range" min="0" max="100" step="5" value="${Math.min(100, Math.round((o.share || 0) * 100))}"> <b id="cb-sh">${Math.round((o.share || 0) * 100)}%</b></label>
          ${o.option ? `<label class="chk"><input type="checkbox" id="cb-only"> A loan only: no ${o.obligation ? "obligation" : "option"} to buy</label>` : ""}`
        : `<label>Your price ${numIn("cb-fee", Math.round((o.fee || 0) * 1.2), "", 110)}</label>${dealExtras(o.extras, theirs, true)}`}
      <p class="row"><button class="primary" id="cb-go">Send</button><button data-x>Cancel</button></p></div>`;
    document.body.appendChild(ov);
    const end = v => { ov.remove(); done(v); };
    ov.onclick = e => { if (e.target === ov || e.target.classList.contains("pc-x") || e.target.hasAttribute("data-x")) end(null); };
    const sh = ov.querySelector("#cb-share");
    if (sh) sh.oninput = () => ov.querySelector("#cb-sh").textContent = sh.value + "%";
    ov.querySelector("#cb-go").onclick = () => {
      if (loan) return end({ amount: +sh.value / 100, loan_only: !!(ov.querySelector("#cb-only") || {}).checked });
      const fee = parseMoney(ov.querySelector("#cb-fee").value);
      if (isNaN(fee)) return toast("Type a fee like 25M or 800k.");
      end({ amount: fee, extras: readExtras(ov) });
    };
  });
}

// the clauses of a contract, on the player's card
function clauseLine(c, mine) {
  const x = c.clauses || {}, out = [];
  if (x.release) out.push(`<span>Release clause <b>${money(x.release)}</b></span>`);
  if (x.role_label) out.push(`<span>Place in the squad <b>${x.role_label}</b></span>`);
  if (x.app) out.push(`<span>A match <b>${money(x.app)}</b></span>`);
  if (x.goal) out.push(`<span>A goal <b>${money(x.goal)}</b></span>`);
  if (x.rise) out.push(`<span>Rise every season <b>${x.rise}%</b></span>`);
  for (const o of x.owed || []) out.push(`<span class="chip">${o.mine ? "owed to you" : "you owe"} · <span>${{ later: "rest of the fee", addon: "add-on", sell_on: "share of his next transfer", buyback: "buy-back clause" }[o.kind] || o.kind}</span> ${o.kind === "sell_on" ? o.pct + "%" : money(o.amount)}</span>`);
  return out.length ? `<div class="pc-contract small">${out.join("")}</div>` : "";
}
async function wageCut(pid, name) {
  const v = await prompt("Wage cut, in %", "15"); if (!v) return;
  const r = await api("/api/contract/cut", { pid, pct: +v }); toast(r.msg); await refresh();
}
