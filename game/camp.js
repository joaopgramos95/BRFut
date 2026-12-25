// Training by the day (fm/camp.py) and the coaching staff (fm/staff.py). The week's plan sits on the Training tab, over the
// focus and the intensity, which rule when the week is left to the staff.
let CP = null, CP_TAB = "week", CP_DAY = null;
async function campCard(el) {
  if (!el) return;
  CP = await api("/api/camp");
  if (CP.none || !el.isConnected) return;
  campDraw(el);
}
const cpS = id => CP.sessions.find(s => s.id === id) || { label: "Rest", group: "rest", load: 0 };
const cpGroups = () => Array.isArray(CP.groups) ? CP.groups : Object.entries(CP.groups);
function campDraw(el) {
  const d = CP, tabs = [["week", "The week"], ["own", "Individual plans"], ["mentors", "Mentors"]];
  el.innerHTML = `<div class="card"><h3>Training week</h3>
    <label class="chk"><input type="checkbox" id="cp-on" ${d.on ? "checked" : ""}> <b>I plan the week myself</b></label>${hint("Off: the staff train by the focus and the intensity below, as always. On: you choose two sessions a day. Hard days make players grow and tire them; sessions that prepare the next match lift the side in it.")}
    <div class="subtabs">${tabs.map(([k, l]) => `<button data-cpt="${k}" class="${k === CP_TAB ? "on" : ""}">${l}</button>`).join("")}</div>
    <div class="cp-body">${{ week: cpWeek, own: cpOwn, mentors: cpMentors }[CP_TAB]()}</div></div>`;
  const send = async (path, body) => { const r = await api(path, body); if (r && r.msg) toast(r.msg); await campCard(el); };
  el.querySelector("#cp-on").onchange = e => send("/api/camp/week", { on: e.target.checked });
  el.querySelectorAll("[data-cpt]").forEach(b => b.onclick = () => { CP_TAB = b.dataset.cpt; campDraw(el); });
  if (el.querySelector("#cp-around")) el.querySelector("#cp-around").onchange = e => send("/api/camp/week", { around: e.target.checked });
  el.querySelectorAll("[data-wk]").forEach(b => b.onclick = () => send("/api/camp/week", { name: b.dataset.wk, on: true }));
  el.querySelectorAll("[data-ses]").forEach(s => s.onchange = () => { const [day, half] = s.dataset.ses.split(":").map(Number); send("/api/camp/week", { day, half, session: s.value, on: true }); });
  const own = (pid, body) => send("/api/camp/own", { pid, ...body });
  el.querySelectorAll("[data-own]").forEach(s => s.onchange = () => { const [k, pid] = [s.dataset.own, s.dataset.pid]; own(pid, { [k]: s.value }); });
  if (el.querySelector("#mt-add")) el.querySelector("#mt-add").onclick = () => {
    const boss = el.querySelector("#mt-boss").value, kids = [...el.querySelectorAll("[data-kid]:checked")].map(x => x.value);
    if (!boss || !kids.length) return toast("Choose a mentor and at least one pupil.");
    send("/api/camp/mentors", { groups: [...CP.mentors, { mentor: boss, pupils: kids }] }); };
  el.querySelectorAll("[data-mtx]").forEach(b => b.onclick = () => send("/api/camp/mentors", { groups: CP.mentors.filter((_, i) => i !== +b.dataset.mtx) }));
  if (el.querySelector("#mt-boss")) el.querySelector("#mt-boss").onchange = () => { el.querySelectorAll("[data-kid]").forEach(x => x.closest("label").hidden = x.value === el.querySelector("#mt-boss").value); };
}
function cpWeek() {
  const d = CP, opt = now => cpGroups().map(([g, l]) => `<optgroup label="${esc(l)}">${d.sessions.filter(s => s.group === g).map(s => `<option value="${s.id}" ${s.id === now ? "selected" : ""}>${s.label}</option>`).join("")}</optgroup>`).join("");
  const load = d.week.flat().reduce((a, s) => a + cpS(s).load, 0);
  return `<div class="row">${d.weeks.map(w => `<button data-wk="${w.id}" class="${w.id === d.name ? "primary" : ""}">${w.label}</button>`).join("")}</div>
    <div class="cp-grid ${d.on ? "" : "off"}">${d.days.map((n, i) => `<div class="cp-day"><b>${n}</b>${[0, 1].map(h => { const s = cpS(d.week[i][h]); return `<div class="cp-ses g-${s.group}"><select data-ses="${i}:${h}" title="${esc(s.hint || "")}">${opt(d.week[i][h])}</select><span class="cp-load" title="load">${[1, 2, 3].map(k => `<i class="${s.load >= k * .33 - .05 ? "on" : ""}"></i>`).join("")}</span></div>`; }).join("")}</div>`).join("")}</div>
    <label class="chk"><input type="checkbox" id="cp-around" ${d.around ? "checked" : ""}> Fit the week around the matches</label>${hint("The day before a match becomes light and about the opponent, the day after is for recovery.")}
    <h4>The next seven days</h4><div class="cp-next">${d.next.map(x => `<div><small class="muted">${dShort(x.date)}</small>${(x.plan || []).map(s => s === "match" ? "<b>Match</b>" : `<span>${cpS(s).label}</span>`).join("")}</div>`).join("")}</div>
    <p>Ready for the next match <span class="ebar" style="width:140px"><i style="width:${d.prep}%"></i></span> <b>${d.prep}%</b>${hint("Match preparation, set pieces and video sessions since the last match. It is worth up to about 1% more on the pitch.")}</p>`;
}
function cpOwn() {
  const d = CP, sel = (k, p, list, now) => `<select data-own="${k}" data-pid="${esc(p.id)}"><option value="">–</option>${list.map(([v, l]) => `<option value="${esc(v)}" ${v === now ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;
  return `<p class="muted small">Work of his own after the session: an area, a lighter or heavier load, a new position or a playstyle. A new position takes weeks, and comes sooner to the young and to those who already play near it.</p>
    <div class="scrollx"><table class="mtable"><tr><th></th><th>Player</th><th class="num">Age</th><th class="num">Ovr</th><th class="num">Pot</th><th>Area</th><th>Load</th><th>New position</th><th>Playstyle</th></tr>
    ${d.players.map(p => `<tr><td><span class="pos ${LINE_OF[p.pos] || ""}">${p.pos}</span></td><td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a></td><td class="num">${p.age ?? ""}</td><td class="num"><b>${p.rating}</b></td><td class="num muted">${p.potential}</td>
      <td>${sel("focus", p, d.foci.filter(([k]) => k), p.focus)}</td><td>${sel("load", p, d.loads.filter(([k]) => k), p.load)}</td>
      <td>${sel("pos", p, p.learn.map(x => [x, x]), p.newpos && p.newpos.id)}${p.newpos ? ` <span class="ebar" style="width:60px"><i style="width:${Math.min(100, Math.round(p.newpos.done))}%"></i></span> <span class="muted small">about ${Math.max(1, Math.round(p.weeks * (100 - p.newpos.done) / 100))} weeks</span>` : ""}</td>
      <td>${sel("style", p, p.styles.map(x => [x, x]), p.style && p.style.id)}${p.style ? ` <span class="ebar" style="width:60px"><i style="width:${Math.min(100, Math.round(p.style.done))}%"></i></span>` : ""}</td></tr>`).join("")}</table></div>`;
}
function cpMentors() {
  const d = CP, by = Object.fromEntries(d.players.map(p => [p.id, p])), nm = id => by[id] ? `<a class="pname" data-card="${esc(id)}">${esc(by[id].name)}</a>` : "?";
  const old = d.players.filter(p => (p.age || 0) >= 26).sort((a, b) => b.lead + b.pro - a.lead - a.pro), kids = d.players.filter(p => (p.age || 99) <= 23);
  const used = new Set(d.mentors.flatMap(g => [g.mentor, ...g.pupils]));
  return `<p class="muted small">An experienced player takes up to ${d.mentees} youngsters under his wing. Little by little they become more like him: choose somebody you want them to copy.</p>
    ${d.mentors.map((g, i) => `<div class="offer"><div><b>${nm(g.mentor)}</b> <span class="muted small">${by[g.mentor] ? by[g.mentor].type : ""}</span> → ${g.pupils.map(nm).join(", ")}</div><button data-mtx="${i}" class="linkbtn">End</button></div>`).join("")}
    ${d.mentors.length < d.groups_max ? `<h4>New group</h4><div class="row"><label>Mentor <select id="mt-boss"><option value="">–</option>${old.filter(p => !used.has(p.id)).map(p => `<option value="${esc(p.id)}">${esc(p.name)} · ${p.age} · ${esc(p.type)}</option>`).join("")}</select></label></div>
      <div class="row cp-kids">${kids.filter(p => !used.has(p.id)).map(p => `<label class="chk"><input type="checkbox" data-kid value="${esc(p.id)}"> <span data-raw>${esc(p.name)}</span> <span class="muted small">${p.age}</span></label>`).join("") || '<span class="muted">Nobody under 24 is free.</span>'}</div><p><button id="mt-add" class="primary">Start the group</button></p>` : ""}`;
}

// ------------------------------------------------------------------ Management › Staff
let SF_OPEN = null;
async function viewStaff() {
  const d = await api("/api/staff");
  if (d.none) return;
  const st = n => `<b class="stars" title="${n} / 5">${fanStars(n)}</b>`;
  view.innerHTML = `<div class="page-title"><h1>Coaching staff</h1><span>${money(d.wages)}/yr</span></div>
    <div class="grid staff">${d.posts.map(p => `<div class="card"><h3>${p.label}</h3><p class="muted small">${p.what}</p>
      ${p.now ? `<div class="offer"><div><b data-raw>${esc(p.now.name)}</b> ${st(p.now.stars)}<div class="small muted">${p.now.age} years · <span>${p.now.temper}</span> · ${money(p.now.wage)}/yr</div></div><button class="linkbtn" data-fire="${p.id}" data-pay="${money(p.now.wage / 4)}">Dismiss</button></div>`
        : `<p>The club's usual coach ${st(p.usual)}</p>`}
      ${SF_OPEN === p.id ? `<table class="mtable">${p.cand.map(c => `<tr><td><b data-raw>${esc(c.name)}</b> ${st(c.stars)}<div class="small muted">${c.age} years · <span>${esc(c.nat)}</span> · <span>${c.temper}</span></div></td><td class="num small">${money(c.wage)}/yr<div class="muted">+ ${money(c.fee)} to sign</div></td><td><button data-hire="${esc(c.id)}" ${c.fee > d.money ? "disabled" : ""}>Hire</button></td></tr>`).join("") || '<tr><td class="muted">Nobody is free now.</td></tr>'}</table>`
        : `<button data-cand="${p.id}">Candidates (${p.cand.length})</button>`}</div>`).join("")}</div>`;
  view.querySelectorAll("[data-cand]").forEach(b => b.onclick = () => { SF_OPEN = b.dataset.cand; viewStaff(); });
  view.querySelectorAll("[data-hire]").forEach(b => b.onclick = async () => { const r = await api("/api/staff/hire", { id: b.dataset.hire }); toast(r.msg); SF_OPEN = null; viewStaff(); });
  view.querySelectorAll("[data-fire]").forEach(b => b.onclick = async () => { if (!confirm(`Dismiss this coach? It costs ${b.dataset.pay}.`)) return; const r = await api("/api/staff/fire", { post: b.dataset.fire }); toast(r.msg); viewStaff(); });
}
