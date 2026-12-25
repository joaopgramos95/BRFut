// The tactics board (fm/tactics.py), under the formation and the style on the Tactics tab: mentality, the team's sliders,
// a shape and roles for each phase, orders for one player, man-marking, chemistry and the captain, and the saved tactics.
// The same board opens during a match (boardLive). Everything is optional: an empty board plays as before.
let BD = null, BD_NAT = "", BD_TAB = "team";
const bdSlots = f => { const o = BD.options.slots?.[f]; return o || null; };
const bdNum = v => v > 0 ? "+" + v : String(v);

function bdSegment(v) {
  return `<div class="seg bd-ment" role="group" aria-label="Mentality">${BD.options.mentality.map((l, i) => `<button data-ment="${i - 3}" class="${(v || 0) === i - 3 ? "on" : ""}">${l}</button>`).join("")}</div>`;
}
function bdSlider(s, v) {
  return `<div class="bd-sl"><div class="bd-slh"><b>${s.label}</b>${hint(s.hint)}</div>
    <input type="range" min="-2" max="2" step="1" value="${v}" data-sl="${s.id}" aria-label="${s.label}">
    <div class="bd-ends small muted"><span>${s.lo}</span><span>${s.hi}</span></div></div>`;
}
// a shape drawn small: a dot and the position in each place
function bdShape(formation, roles, names) {
  const pos = slotPositions(formation, roles);
  return `<div class="bd-pitch">${miniLines()}${pos.map((p, i) => `<div class="bd-dot" style="left:${p.x}%;top:${p.y}%"><b>${roles[i]}</b>${names[i] ? `<span data-raw>${esc(shortName(names[i]))}</span>` : ""}</div>`).join("")}</div>`;
}
const bdFit = n => n == null || !n ? "" : ` (${bdNum(n)})`;

function bdTeam(b) {
  const sl = b.sliders || {}, o = BD.options;
  return `<h3>Mentality${hint("How much the side risks. The more it attacks, the more chances both sides get. It adds to the style of play; the style stays the base of everything.")}</h3>${bdSegment(b.mentality)}
    <div class="bd-groups">${o.groups.map(([g, l]) => `<div><h3>${l}</h3>${o.sliders.filter(s => s.group === g).map(s => bdSlider(s, sl[s.id] || 0)).join("")}</div>`).join("")}</div>
    <h3>Ready-made</h3><div class="row bd-pre">${o.presets.map((p, i) => `<button data-pre="${i}">${esc(p.name)}</button>`).join("")}<button data-pre="none" class="linkbtn">Clear the board</button></div>`;
}

function bdRoles(b) {
  const o = BD.options, r = b.roles || {}, rf = b.roles_off || {}, names = BD.slots.map(x => x && x.name);
  const offF = b.off || BD.formation;
  return `<div class="bd-two"><div><h3>With the ball</h3>${bdShape(BD.formation, BD.roles, names)}<p class="muted small center">${esc(BD.formation)}</p></div>
      <div><h3>Without the ball</h3>${bdShape(offF, offF === BD.formation ? BD.roles : (o.slots[offF] || BD.roles), names)}
        <p class="center"><label class="small">Shape <select id="bd-off"><option value="">the same</option>${o.formations.filter(f => f !== BD.formation).map(f => `<option ${f === b.off ? "selected" : ""}>${f}</option>`).join("")}</select></label></p></div></div>
    <p class="muted small">The number after a role: how well his attributes suit it.</p>
    <div class="scrollx"><table class="mtable bd-roles"><tr><th></th><th>Player</th><th>With the ball</th><th>Without the ball</th></tr>${BD.roles.map((slot, i) => {
      const p = BD.slots[i], s = BD.suits[i] || { on: {}, off: {} };
      const sel = (part, list, now, fit, table) => `<select data-role="${part}" data-i="${i}" title="${esc((table[now || list[0]] || {}).desc || "")}">${list.map((k, j) => `<option value="${j ? k : ""}" ${k === now ? "selected" : ""}>${esc(table[k].label)}${bdFit(fit[k])}</option>`).join("")}</select>`;
      return `<tr><td><span class="pos ${LINE_OF[slot] || ""}">${slot}</span></td><td>${p ? `<a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a>` : '<span class="muted">empty</span>'}</td>
        <td>${sel("roles", o.for[slot] || [], r[i], s.on, o.roles)}<div class="muted small">${(o.roles[r[i] || (o.for[slot] || [])[0]] || {}).desc || ""}</div></td>
        <td>${sel("roles_off", o.for_off[slot] || [], rf[i], s.off, o.roles_off)}<div class="muted small">${(o.roles_off[rf[i] || (o.for_off[slot] || [])[0]] || {}).desc || ""}</div></td></tr>`; }).join("")}</table></div>`;
}

function bdOrders(b) {
  const o = BD.options, od = b.orders || {}, mk = b.mark || {};
  const cap = BD.chem;
  return `<p class="muted small">Click an order: once for less, twice for more, a third time to take it back.</p>
    <div class="scrollx"><table class="mtable bd-orders"><tr><th></th><th>Player</th>${o.orders.map(x => `<th>${x.label}</th>`).join("")}${BD.opp ? `<th>Marks${hint("He follows one opponent for the whole match: that man sees less of the ball, and your marker gives a little of his own game. If the man leaves the pitch, the order ends.")}</th>` : ""}</tr>
    ${BD.slots.map((p, i) => p && BD.roles[i] !== "GK" ? `<tr><td><span class="pos ${LINE_OF[BD.roles[i]] || ""}">${BD.roles[i]}</span></td><td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a></td>
      ${o.orders.map(x => { const v = (od[p.id] || {})[x.id] || 0; return `<td><button class="bd-ord ${v > 0 ? "up" : v < 0 ? "down" : ""}" data-ord="${x.id}" data-pid="${esc(p.id)}" data-v="${v}">${v > 0 ? x.hi : v < 0 ? x.lo : "–"}</button></td>`; }).join("")}
      ${BD.opp ? `<td><select data-ctx="mark" data-mark="${esc(p.id)}"><option value="">–</option>${BD.opp.players.map(q => `<option value="${esc(q.id)}" ${mk[p.id] === q.id ? "selected" : ""}>${q.pos} ${esc(q.name)} (${q.rating})</option>`).join("")}</select></td>` : ""}</tr>` : "").join("")}</table></div>
    ${BD.opp ? `<p class="muted small">Next opponent: <b>${esc(BD.opp.name)}</b></p>` : ""}`;
}

function bdChem() {
  const c = BD.chem, by = c.players || {};
  const dots = n => `<span class="chemdots" title="${n} / 3">${[0, 1, 2].map(i => `<i class="${i < n ? "on" : ""}"></i>`).join("")}</span>`;
  const pos = slotPositions(BD.formation, BD.roles);
  return `<div class="bd-two"><div><h3>Chemistry ${c.total} / ${c.max}${hint("As in Ultimate Team: each player has up to 3 points. Team-mates in the eleven from the same country, those who grew up at the same club or came from the same league, and time together at your club earn them. A player out of position has none. Good chemistry lifts the whole side.")}</h3>
      <div class="bd-pitch tall">${miniLines()}${pos.map((p, i) => { const q = BD.slots[i]; return `<div class="bd-dot" style="left:${p.x}%;top:${p.y}%">${q ? dots((by[q.id] || {}).pts ?? 0) : ""}<b>${BD.roles[i]}</b>${q ? `<span data-raw>${esc(shortName(q.name))}</span>` : ""}</div>`; }).join("")}</div></div>
    <div><h3>Effect on the match</h3><p class="big">${c.effect > 0 ? "+" : ""}${c.effect}%</p>
      <h3>Captain${hint("A real leader with the armband lifts the side; the squad notices who gets it, and who loses it.")}</h3>
      <div class="row"><label>Captain <select data-cap="captain">${bdCapOpts(c.captain, c.suggest, 1)}</select></label></div>
      <div class="row" style="margin-top:8px"><label>Vice-captain <select data-cap="vice">${bdCapOpts(c.vice)}</select></label></div></div></div>`;
}
const bdCapOpts = (now, star, auto) => { const l = [...(BD.squad || [])].sort((a, b) => b.lead - a.lead);
  const w = l.find(p => p.id === BD.chem.wears);
  return `<option value="">${auto && w ? "Automatic: " + esc(w.name) : "–"}</option>` + l.map(p => `<option value="${esc(p.id)}" ${p.id === now ? "selected" : ""}>${esc(p.name)} · ${p.lead}${p.id === star ? " ★" : ""}</option>`).join(""); };

function bdBook() {
  return `<div class="row"><input id="bd-name" maxlength="40" placeholder="Name of the tactic"><button id="bd-save" class="primary">Save this tactic</button>${hint("Saves the formation with the places you gave the players, the style, the marking and the whole board. Load it before any match, or during one.")}</div>
    ${BD.book.length ? `<table class="mtable">${BD.book.map(t => `<tr><td><b data-raw>${esc(t.name)}</b></td><td class="muted">${esc(t.formation)} · ${esc(styleName(t.style))}</td><td class="acts"><button data-load="${esc(t.name)}">Load</button><button class="linkbtn" data-drop="${esc(t.name)}">Delete</button></td></tr>`).join("")}</table>` : '<p class="muted">No saved tactics yet.</p>'}`;
}

function bdHtml(live) {
  const b = BD.board, tabs = [["team", "Team"], ["roles", "Shapes and roles"], ["orders", "Player orders"], ...(BD.chem && !live ? [["chem", "Chemistry and captain"]] : []), ...(live ? [] : [["book", "Saved tactics"]])];
  if (!tabs.some(t => t[0] === BD_TAB)) BD_TAB = "team";
  return `<div class="subtabs">${tabs.map(([k, l]) => `<button data-bdt="${k}" class="${k === BD_TAB ? "on" : ""}">${l}</button>`).join("")}</div>
    <div class="bd-body">${{ team: bdTeam, roles: bdRoles, orders: bdOrders, chem: bdChem, book: bdBook }[BD_TAB](b)}</div>`;
}

// el: where it is drawn; save(board): what to do with a change
function bdDraw(el, save, live) {
  el.innerHTML = bdHtml(live);
  const b = BD.board, put = async again => { await save(b); if (again !== false) bdDraw(el, save, live); };
  el.querySelectorAll("[data-bdt]").forEach(x => x.onclick = () => { BD_TAB = x.dataset.bdt; bdDraw(el, save, live); });
  el.querySelectorAll("[data-ment]").forEach(x => x.onclick = () => { b.mentality = +x.dataset.ment; put(); });
  el.querySelectorAll("[data-sl]").forEach(x => x.onchange = () => { b.sliders = { ...(b.sliders || {}), [x.dataset.sl]: +x.value }; put(false); });
  el.querySelectorAll("[data-pre]").forEach(x => x.onclick = () => {
    const p = x.dataset.pre === "none" ? { mentality: 0, sliders: {} } : JSON.parse(JSON.stringify(BD.options.presets[+x.dataset.pre].board));
    b.mentality = p.mentality; b.sliders = p.sliders || {};
    if (x.dataset.pre === "none") for (const k of ["off", "roles", "roles_off", "orders", "mark"]) delete b[k];
    put(); });
  if (el.querySelector("#bd-off")) el.querySelector("#bd-off").onchange = e => { b.off = e.target.value || undefined; put(); };
  el.querySelectorAll("[data-role]").forEach(x => x.onchange = () => { const part = b[x.dataset.role] = { ...(b[x.dataset.role] || {}) }; if (x.value) part[x.dataset.i] = x.value; else delete part[x.dataset.i]; put(); });
  el.querySelectorAll("[data-ord]").forEach(x => x.onclick = () => { const v = +x.dataset.v, n = v === 0 ? -1 : v < 0 ? 1 : 0, pid = x.dataset.pid;
    b.orders = { ...(b.orders || {}), [pid]: { ...((b.orders || {})[pid] || {}), [x.dataset.ord]: n } }; put(); });
  el.querySelectorAll("[data-mark]").forEach(x => x.onchange = () => { b.mark = { ...(b.mark || {}) }; if (x.value) b.mark[x.dataset.mark] = x.value; else delete b.mark[x.dataset.mark]; put(false); });
  el.querySelectorAll("[data-cap]").forEach(x => x.onchange = async () => { if (!x.value) return; const r = await api("/api/captain", { pid: x.value, what: x.dataset.cap }); toast(r.msg); await bdLoad(); bdDraw(el, save, live); });
  const again = async r => { toast(r.msg); if (r.ok) { await refresh(); } };
  if (el.querySelector("#bd-save")) el.querySelector("#bd-save").onclick = async () => { const r = await api("/api/board/save", { name: el.querySelector("#bd-name").value, nat: BD_NAT }); toast(r.msg); await bdLoad(); bdDraw(el, save, live); };
  el.querySelectorAll("[data-load]").forEach(x => x.onclick = async () => again(await api("/api/board/load", { name: x.dataset.load, nat: BD_NAT })));
  el.querySelectorAll("[data-drop]").forEach(x => x.onclick = async () => { await api("/api/board/delete", { name: x.dataset.drop, nat: BD_NAT }); await bdLoad(); bdDraw(el, save, live); });
}
async function bdLoad() { BD = await api("/api/board" + (BD_NAT ? "?nat=" + BD_NAT : "")); return BD; }

// on the Tactics tab, and under the line-up before a match
async function boardCard(el, nat) {
  if (!el) return;
  BD_NAT = nat || "";
  if ((await bdLoad()).none) return;
  if (!el.isConnected) return;
  bdDraw(el, board => api("/api/board", { board, nat: BD_NAT }));
}

// during a match: a window over it (live.js, the changes panel)
async function boardLive() {
  if (!LV) return;
  BD_NAT = "";
  BD = await api("/api/live/board");
  if (BD.none) return;
  const ov = document.createElement("div");
  ov.className = "cardov";
  ov.innerHTML = `<div class="card bd-live" role="dialog" aria-label="Tactics board"><button class="pc-x" title="close">×</button><h2>Tactics board</h2><div class="bd-in"></div></div>`;
  document.body.appendChild(ov);
  ov.onclick = e => { if (e.target === ov || e.target.classList.contains("pc-x")) ov.remove(); };
  bdDraw(ov.querySelector(".bd-in"), async board => updateLive(await api("/api/live/board", { board })), true);
}

// the day of a match (fm/weather.py): the weather, the pitch, and whether there is a video referee
function dayLine(w, v) {
  if (!w && v == null) return "";
  return `<div class="day-line small">${w ? `<span>${w.label}</span> <b>${w.temp}°C</b> · <span>${w.turf ? "Artificial turf" : `Pitch: <b>${w.pitch_word}</b>`}</span>` : ""}${v == null ? "" : ` · <span>${v ? "VAR" : "no VAR"}</span>`}</div>`;
}
