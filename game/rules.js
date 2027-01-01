// Experimental mode: the rules of the match, each to choose (fm/matchrules.py). Opened from New game and from the
// pre-match screen of an Experimental career or of a match in an optional tournament.
let RULES = null;

async function rulesBox(now, save, note) {
  if (!RULES) RULES = (await api("/api/rules")).groups;
  const all = RULES.flatMap(g => g.rules), set = Object.fromEntries(all.map(r => [r.id, (now || {})[r.id] ?? r.free]));
  const ov = document.createElement("div");
  ov.className = "cardov";
  ov.innerHTML = `<div class="pcard-wrap rules-box" role="dialog" aria-label="Rules of the match"><h2>Rules of the match</h2>
    ${note ? `<p class="muted small">${note}</p>` : ""}
    <div class="rules-top"><span class="muted small">Start from</span> <button data-all="free">Freestyle</button> <button data-all="usual">Usual football</button> <button data-all="any">Surprise me</button></div>
    ${RULES.map(g => `<section><h3>${g.title}</h3>${g.rules.map(r => `<div class="rule"><span><b>${r.title}</b><br><span class="muted small">${r.sub}</span></span>
      <select data-rule="${r.id}" aria-label="${r.title}">${r.choices.map(([v, l]) => `<option value="${v}">${l}</option>`).join("")}</select></div>`).join("")}</section>`).join("")}
    <div class="rules-end"><button id="rl-no">Cancel</button><button class="primary" id="rl-ok">Use these rules</button></div></div>`;
  document.body.appendChild(ov);
  const show = () => ov.querySelectorAll("[data-rule]").forEach(s => { s.value = set[s.dataset.rule]; });
  show();
  ov.querySelectorAll("[data-rule]").forEach(s => s.onchange = () => { set[s.dataset.rule] = s.value; });
  ov.querySelectorAll("[data-all]").forEach(b => b.onclick = () => {
    for (const r of all) set[r.id] = b.dataset.all === "any" ? r.choices[Math.floor(Math.random() * r.choices.length)][0] : r[b.dataset.all];
    show(); });
  const close = () => ov.remove();
  ov.querySelector("#rl-no").onclick = close;
  ov.onclick = e => { if (e.target === ov) close(); };
  ov.querySelector("#rl-ok").onclick = () => { close(); save({ ...set }); };
}

// before kick-off: by which rules the match is played, and where they may be chosen
const FREE_TXT = "Unlimited rolling substitutions, blue cards (ten minutes off), coaches' challenges, and a side's 10th foul of a half gives the other a 35-yard shootout.";
function rulesText(d) {
  return d.mode === "freestyle" ? `<p class="muted small">${FREE_TXT}</p>`
    : d.mode === "experimental" ? `<p class="muted small">${d.summary.length ? d.summary.map(x => `<span>${x}</span>`).join(" · ") : "The usual rules."}</p>` : "";
}
function rulesLine(d) {
  if (!d || !d.can && !d.career) return "";
  const own = d.mode === "experimental" ? ` <button id="pm-rules">Choose the rules…</button>` : "";
  if (d.career) return `<div class="pm-rules"><b>${d.mode === "experimental" ? "Experimental career" : "Freestyle career"}</b>${own}${rulesText(d)}</div>`;
  return `<div class="pm-rules"><label>Rules of this match <select id="pm-mode"><option value="">Usual</option><option value="freestyle">Freestyle</option><option value="experimental">Experimental</option></select></label>${own}${rulesText(d)}</div>`;
}
function wireRules(box) {
  if (!box) return;
  const send = async body => {
    const r = await api("/api/prematch/freestyle", body);
    if (!r || r.mode == null) { if (r && r.error) toast(r.error); return; }
    PM.freestyle = r;
    const t = document.createElement("template"); t.innerHTML = rulesLine(r);
    const now = t.content.firstElementChild; box.replaceWith(now); wireRules(now);
    LU = null; await viewLineup();                 // (the takers of shootouts are chosen there)
  };
  const d = PM.freestyle, sel = box.querySelector("#pm-mode"), b = box.querySelector("#pm-rules");
  if (sel) { sel.value = d.mode; sel.onchange = () => send({ on: sel.value }); }
  if (b) b.onclick = () => rulesBox(d.rules, rules => send({ rules }), d.career ? "They hold from this match on, in every match of the career." : "They hold in every match you play as Experimental.");
}
