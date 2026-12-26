// The dressing room (fm/room.py, fm/chemistry.py, fm/mind.py): how each player gets on with the manager, his place in the
// squad and the minutes he expects, complaints waiting for an answer, talks, the squad meeting. Also the Person page of a
// player's card, similar players, and the press conferences (fm/press.py).
let RM_SORT = "rating";
const relBar = v => `<span class="relbar" title="${v} / 100"><i style="width:${v}%" class="${v >= 60 ? "good" : v < 35 ? "bad" : ""}"></i></span>`;

async function viewRoom() {
  const d = await api("/api/room");
  if (d.none) return;
  const key = { rating: p => -p.rating, rel: p => p.rel, morale: p => p.morale, name: p => p.name, gap: p => p.plays == null ? 999 : p.plays - p.expects }[RM_SORT];
  const rows = [...d.players].sort((a, b) => { const x = key(a), y = key(b); return x < y ? -1 : x > y ? 1 : 0; });
  const th = (k, l, cls = "") => `<th class="sortable ${cls} ${RM_SORT === k ? "on" : ""}" data-rs="${k}">${l}</th>`;
  view.innerHTML = `<div class="page-title"><h1>Dressing room</h1></div>
    ${d.cases.map(roomCase).join("")}
    <div class="grid">
      <div class="card"><h3>Leaders${hint("Players the others listen to. With good leaders, rows end sooner; with one of them wearing the armband, the side plays better.")}</h3>
        <table class="mtable">${d.leaders.map(p => `<tr><td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a>${p.id === d.captain ? ' <span class="chip gold">captain</span>' : p.id === d.vice ? ' <span class="chip">vice-captain</span>' : ""}</td><td class="num">${p.lead}</td></tr>`).join("")}</table>
        <p><button onclick="BD_TAB='chem';show('tactics')">Choose the captain</button></p></div>
      <div class="card"><h3>Discipline${hint("How much the squad respects the rules. Firm answers raise it, looking away lowers it; players who are fined too harshly take it badly.")}</h3>
        <p class="big">${d.discipline} <span class="muted small">/ 100</span></p><div class="meter"><i style="width:${d.discipline}%"></i></div>
        <p class="muted">Fines this far: <b>${money(d.fines)}</b></p></div>
      <div class="card"><h3>Squad meeting${hint("One every six weeks. Calm words help a side that is down; a fiery talk suits determined players; asking for more works with professionals and wears out the others.")}</h3>
        ${d.meeting ? `<div class="row"><button data-meet="calm">Stay calm and stick together</button><button data-meet="fire">Fire them up</button><button data-meet="demand">Demand more</button></div>` : '<p class="muted">You held one not long ago.</p>'}</div></div>
    <div class="card"><h3>The squad and you</h3><div class="scrollx"><table class="mtable"><tr><th></th>${th("name", "Player")}${th("rating", "Ovr", "num")}<th>Character</th>${th("rel", "With you")}${th("morale", "Morale", "num")}<th>Place in the squad</th>${th("gap", "Plays / expects", "num")}<th></th></tr>
      ${rows.map(p => `<tr><td><span class="pos ${LINE_OF[p.pos] || ""}">${p.pos}</span></td><td><a class="pname" data-card="${esc(p.id)}" data-tab="person">${esc(p.name)}</a>${p.id === d.captain ? ' <span class="chip gold">C</span>' : ""}</td><td class="num"><b>${p.rating}</b></td>
        <td class="small">${p.type}</td><td>${relBar(p.rel)} <span class="small muted">${p.rel_word}</span></td><td class="num">${p.morale}</td>
        <td><select data-rrole="${esc(p.id)}">${d.roles.map(([k, l]) => `<option value="${k}" ${k === p.role ? "selected" : ""}>${l}</option>`).join("")}</select></td>
        <td class="num ${p.plays != null && p.plays < p.expects - 20 ? "neg" : ""}">${p.plays == null ? "–" : p.plays + "%"} / ${p.expects}%</td><td>${p.promise ? `<span class="chip">${p.promise === "raise" ? "promised a contract" : "promised minutes"}</span>` : ""}</td></tr>`).join("")}</table></div></div>`;
  view.querySelectorAll("[data-rs]").forEach(h => h.onclick = () => { RM_SORT = h.dataset.rs; viewRoom(); });
  view.querySelectorAll("[data-rrole]").forEach(s => s.onchange = async () => { const r = await api("/api/room/role", { pid: s.dataset.rrole, role: s.value }); toast(r.msg); viewRoom(); });
  view.querySelectorAll("[data-meet]").forEach(b => b.onclick = async () => { const r = await api("/api/room/meeting", { tone: b.dataset.meet }); toast(r.msg); viewRoom(); });
  wireCases(view, async () => { await refresh(); });
}
const caseBtn = (c, x) => `<button data-case="${c}" data-choice="${x[0]}">${x[1]}${x[2] ? ` · ${money(x[2])}` : ""}</button>`;
const roomCase = c => `<div class="card room-case"><h3>${ic("people")} ${esc(c.subject)}</h3><p>${esc(c.text)}</p><div class="msg-btns">${c.choices.map(x => caseBtn(c.id, x)).join("")}</div></div>`;
function wireCases(root, after) {
  root.querySelectorAll("[data-case]").forEach(b => b.onclick = async () => {
    root.querySelectorAll("[data-case]").forEach(x => x.disabled = true);
    const r = await api("/api/room/answer", { id: +b.dataset.case, choice: b.dataset.choice });
    toast(r.msg); await after(r);
  });
}

// ------------------------------------------------------------------ the Person page of a player's card
async function personPage(box, id, ov) {
  const d = await api("/api/person?id=" + encodeURIComponent(id));
  if (d.error) { box.innerHTML = '<p class="muted">Nothing to tell about a junior yet.</p>'; return; }
  const m = d.mind, r = d.room;
  const again = async x => { if (x && x.msg) toast(x.msg); await personPage(box, id, ov); };
  box.innerHTML = `<p><b class="big">${m.label}</b><br><span class="muted">${m.desc || ""}</span></p>
    <div class="pc-groups"><div class="pc-g wide"><div class="pc-gh"><span>Mental attributes</span></div><div class="pp-cols">${m.mental.map(([l, v]) => `<div class="pc-a"><span>${l}</span><b class="${attrClass(v)}">${v}</b></div>`).join("")}</div></div>
      ${m.traits ? `<div class="pc-g"><div class="pc-gh"><span>Personality</span></div>${m.traits.map(([l, v]) => `<div class="pc-a"><span>${l}</span><b>${v}</b></div>`).join("")}</div>` : ""}
      ${m.notes.length ? `<div class="pc-g"><div class="pc-gh"><span>What the staff see</span></div>${m.notes.map(n => `<div class="small">${n}</div>`).join("")}</div>` : ""}</div>
    ${d.learned.length ? `<p>Learned in training: ${d.learned.map(x => `<span class="ps">${esc(x)}</span>`).join(" ")}</p>` : ""}
    ${d.known ? `<p class="muted">You worked together before: <b>${d.known}</b></p>` : ""}
    ${r ? `<h4>In your squad</h4><p>With you: ${relBar(r.rel)} <b>${r.rel_word}</b>${d.captain ? ' · <span class="chip gold">captain</span>' : d.vice ? ' · <span class="chip">vice-captain</span>' : ""}</p>
      <p><label>Place in the squad <select id="pp-role">${d.roles.map(([k, l]) => `<option value="${k}" ${k === r.role ? "selected" : ""}>${l}</option>`).join("")}</select></label> <span class="muted small">${(d.roles.find(x => x[0] === r.role) || [])[2] || ""}</span></p>
      <p class="small">Plays <b>${r.plays == null ? "–" : r.plays + "%"}</b> of the minutes lately; expects <b>${r.expects}%</b></p>
      <div class="row">${d.talks.map(([k, l]) => `<button data-ptalk="${k}">${l}</button>`).join("")}${d.captain ? "" : '<button data-pcap="captain">Make him captain</button>'}</div>
      ${r.why.length ? `<h4>Between you two</h4><table class="mtable">${r.why.map(([dt, w, x]) => `<tr><td class="muted small">${fmtD(dt)}</td><td>${w}</td><td class="num ${x < 0 ? "neg" : "ok"}">${x > 0 ? "+" : ""}${Math.round(x)}</td></tr>`).join("")}</table>` : ""}` : ""}
    ${d.partners && d.partners.length ? `<p>Lend him to a partner club: ${d.partners.map(([c, n]) => `<button data-plend="${esc(c)}">${esc(n)}</button>`).join(" ")}</p>` : ""}
    ${d.buyback ? `<p><button class="primary" id="pp-bb">Use the buy-back clause · ${money(d.buyback)}</button></p>` : ""}
    <p><button id="pp-sim">Find similar players</button></p>`;
  const on = (sel, fn) => box.querySelectorAll(sel).forEach(fn);
  if (box.querySelector("#pp-role")) box.querySelector("#pp-role").onchange = async e => again(await api("/api/room/role", { pid: id, role: e.target.value }));
  on("[data-ptalk]", b => b.onclick = async () => again(await api("/api/room/talk", { pid: id, what: b.dataset.ptalk })));
  on("[data-pcap]", b => b.onclick = async () => again(await api("/api/captain", { pid: id, what: "captain" })));
  on("[data-plend]", b => b.onclick = async () => again(await api("/api/partners/lend", { pid: id, club: b.dataset.plend })));
  if (box.querySelector("#pp-bb")) box.querySelector("#pp-bb").onclick = async () => { const x = await api("/api/money/buyback", { pid: id }); toast(x.msg); ov.remove(); await refresh(); };
  box.querySelector("#pp-sim").onclick = () => { ov.remove(); viewSimilar(id); };
}

async function viewSimilar(id) {
  const d = await busy("Searching…", () => api("/api/similar?id=" + encodeURIComponent(id)));
  if (!d || d.error) return;
  const p = d.player;
  view.innerHTML = `<div class="page-title"><h1>Similar players</h1><span>${p.pos} · ${p.age ?? "?"} · ${p.rating}</span></div>
    <div class="card"><h3>Closest to <span data-raw>${esc(p.name)}</span>${hint("Same place on the pitch, attributes of the same shape and level, same foot.")}</h3><div class="scrollx"><table class="mtable"><tr><th></th><th>Player</th><th>Club</th><th class="num">Age</th><th class="num">Ovr</th><th class="num">Alike</th><th class="num">Value</th><th class="num">Wage/yr</th><th class="num">Until</th><th></th></tr>
      ${d.rows.map(q => `<tr><td><span class="pos ${LINE_OF[q.pos] || ""}">${q.pos}</span></td><td><a class="pname" data-card="${esc(q.id)}">${esc(q.name)}</a></td><td>${q.club ? club(q.club) : '<span class="muted">free agent</span>'}</td><td class="num">${q.age ?? ""}</td><td class="num"><b>${q.rating}</b></td>
        <td class="num">${q.like}%</td><td class="num">${money(q.value)}</td><td class="num">${money(q.wage)}</td><td class="num">${q.until || ""}</td><td>${q.mine ? "" : `<button data-nego="${esc(q.id)}" data-k="${q.club ? "buy" : "free"}">Negotiate</button>`}</td></tr>`).join("")}</table></div></div>`;
  view.querySelectorAll("[data-nego]").forEach(b => b.onclick = () => openNego(b.dataset.nego, b.dataset.k));
  markTab(null); window.scrollTo(0, 0);
}

// a card where the press waits: before the match (pre-match page) and after it (the report, Home)
async function pressCard(el, when, day) {
  if (!el || !S || !S.club || S.unemployed) return;
  const d = await api(when === "pre" ? "/api/press/before" : "/api/press");
  if (!el.isConnected || !d.now || d.now.over || d.now.when !== when || (day && d.now.date !== day)) return;
  el.innerHTML = `<div class="card press-card"><b>${ic("people")} The press is waiting</b><span class="muted small">${when === "pre" ? "A few questions before the match" : "A few questions about the match"}</span><div class="spacer"></div><button class="primary" data-go>Go in</button><button data-no>Send the assistant</button></div>`;
  el.querySelector("[data-go]").onclick = async () => { await pressRoom(d); el.innerHTML = ""; };
  el.querySelector("[data-no]").onclick = async () => { await api("/api/press/skip", {}); el.innerHTML = ""; };
}

// ------------------------------------------------------------------ the press conference: a window, a question at a time
async function pressRoom(d) {
  d = d || await api("/api/press");
  if (!d || !d.now || d.now.over) return;
  const ov = document.createElement("div");
  ov.className = "cardov";
  document.body.appendChild(ov);
  await new Promise(done => {
    const close = () => { ov.remove(); done(); };
    const draw = (n, felt) => {
      ov.innerHTML = `<div class="card press" role="dialog" aria-label="Press conference"><div class="overline">${n.when === "pre" ? "Press conference before the match" : "Press conference after the match"}</div>
        ${n.over ? `<h2>That is all, thank you.</h2>${n.effects.length ? `<h4>How it was received</h4>${pressFelt(n.effects)}` : '<p class="muted">Nobody will remember it tomorrow.</p>'}<p><button class="primary" data-close>Leave the room</button></p>`
          : `<p class="muted small">Question ${n.i + 1} of ${n.n}</p><h2 class="press-q">${esc(n.q.text)}</h2>${felt && felt.length ? pressFelt(felt) : ""}
             <div class="press-a">${n.q.answers.map(a => `<button data-say="${a[0]}">“<span>${esc(a[1])}</span>”</button>`).join("")}</div><p><button class="linkbtn" data-skip>Send the assistant</button></p>`}</div>`;
      ov.querySelectorAll("[data-say]").forEach(b => b.onclick = async () => { const r = await api("/api/press/say", { choice: b.dataset.say }); const x = await api("/api/press"); x.now ? draw(x.now, r.felt) : close(); });
      if (ov.querySelector("[data-skip]")) ov.querySelector("[data-skip]").onclick = async () => { await api("/api/press/skip", {}); close(); };
      if (ov.querySelector("[data-close]")) ov.querySelector("[data-close]").onclick = close;
      (ov.querySelector("[data-say]") || ov.querySelector("[data-close]")).focus();
    };
    draw(d.now);
  });
}
const PRESS_WHO = { squad: "The squad", board: "The board", fans: "The supporters", fine: "A fine from the disciplinary court" };
const pressFelt = list => `<div class="press-felt">${list.map(e => `<span class="chip ${e[1] > 0 ? "ok" : e[1] < 0 ? "inj" : ""}">${e[1] > 0 ? "▲" : e[1] < 0 ? "▼" : "•"} ${e[0] === "player" ? `<span data-raw>${esc(e[2])}</span>` : `<span>${PRESS_WHO[e[0]] || esc(e[0])}</span>`}</span>`).join("")}</div>`;
