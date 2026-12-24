/* Club editor: create a club, create a player (fm/creator.py). Pictures are cropped here and sent as PNG. */
let MAKE = null;                                    // nations, positions, leagues: read once
const makeOptions = async () => MAKE || (MAKE = await api("/api/editor/options"));

// A picture the user chooses or drops: kind "face" fills a square (drag to move, slide to zoom), "badge" keeps it whole.
function pictureField(box, { kind, title, current }) {
  const S = kind === "face" ? 360 : 300;
  box.innerHTML = `<canvas width="${S}" height="${S}" class="mk-pic pic-${kind}"></canvas>
    <input type="range" min="1" max="4" step="0.01" value="1" class="mk-zoom" aria-label="Zoom" hidden>
    <div class="row mk-picb"><label class="mk-file"><input type="file" accept="image/*"><span>${title}</span></label><button type="button" class="linkbtn" data-rm hidden>Remove</button></div>
    <div class="muted small" data-note>Optional. You can also drop a picture here.</div>`;
  const cv = box.querySelector("canvas"), cx = cv.getContext("2d"), zoom = box.querySelector(".mk-zoom"), rm = box.querySelector("[data-rm]"), note = box.querySelector("[data-note]");
  let img = null, x = 0, y = 0, state = "same";     // same (as it was), new, none
  const size = () => { const w = img.naturalWidth || 300, h = img.naturalHeight || 300;
    const k = (kind === "face" ? Math.max(S / w, S / h) : Math.min(S / w, S / h)) * +zoom.value; return [w * k, h * k]; };
  const draw = () => {
    cx.clearRect(0, 0, S, S);
    if (!img) return;
    const [w, h] = size();
    if (kind === "face") { x = Math.min(0, Math.max(S - w, x)); y = Math.min(0, Math.max(S - h, y)); } else { x = (S - w) / 2; y = (S - h) / 2; }
    cx.imageSmoothingQuality = "high"; cx.drawImage(img, x, y, w, h);
  };
  const show = i => { img = i; zoom.value = 1; const [w] = size(); x = (S - w) / 2; y = 0; draw(); rm.hidden = !i; zoom.hidden = !i || kind !== "face"; };
  const load = (src, after) => { const i = new Image(); i.onload = () => { show(i); after?.(); }; i.onerror = () => { note.textContent = "The picture could not be read."; }; i.src = src; };
  const take = f => { if (!f) return; const u = URL.createObjectURL(f);
    load(u, () => { state = "new"; note.textContent = kind === "face" ? "Drag the picture to move it." : ""; URL.revokeObjectURL(u); }); };
  box.querySelector("input[type=file]").onchange = e => { take(e.target.files[0]); e.target.value = ""; };
  box.ondragover = e => { e.preventDefault(); box.classList.add("over"); };
  box.ondragleave = () => box.classList.remove("over");
  box.ondrop = e => { e.preventDefault(); box.classList.remove("over"); take(e.dataTransfer.files[0]); };
  rm.onclick = () => { img = null; state = "none"; draw(); rm.hidden = zoom.hidden = true; note.textContent = "Optional. You can also drop a picture here."; };
  zoom.oninput = () => { const [w0, h0] = cv._size || size(), fx = (S / 2 - x) / w0, fy = (S / 2 - y) / h0, [w, h] = size(); x = S / 2 - fx * w; y = S / 2 - fy * h; draw(); cv._size = [w, h]; state = "new"; };
  if (kind === "face") {
    let from = null;
    cv.onpointerdown = e => { if (!img) return; cv.setPointerCapture(e.pointerId); from = [e.clientX, e.clientY, x, y]; };
    cv.onpointermove = e => { if (!from) return; const k = S / cv.getBoundingClientRect().width;
      x = from[2] + (e.clientX - from[0]) * k; y = from[3] + (e.clientY - from[1]) * k; state = "new"; draw(); };
    cv.onpointerup = cv.onpointercancel = () => { from = null; };
  }
  if (current) load(current);
  return () => state === "same" ? undefined : state === "none" ? "" : cv.toDataURL("image/png");
}

function makeBox(html) {
  const box = document.createElement("div");
  box.className = "cardov";
  box.innerHTML = `<div class="pcard-wrap mk" role="dialog" aria-modal="true">${html}</div>`;
  document.body.appendChild(box);
  box.querySelector("[data-cancel]").onclick = () => box.remove();
  return box;
}

const stars5 = v => [1, 2, 3, 4, 5].map(n => `<option value="${n}" ${n === +v ? "selected" : ""}>${n}</option>`).join("");

// Create a player in club E, or change one created before (id).
async function playerForm(E, id) {
  const O = await makeOptions();
  const old = id ? await api("/api/editor/player?id=" + encodeURIComponent(id)) : null;
  const P = old || { name: "", nat: O.nations.includes(E.country) ? E.country : "", age: "", number: "", pos: "", alt: [], foot: "Right", weak_foot: 3, skill_moves: 2, height: "", potential: "", sub: {} };
  const box = makeBox(`<h3>${id ? `Change ${esc(P.name)}` : `Create a player for ${esc(E.name)}`}</h3>
    <div class="mk-top"><div><div id="mk-photo" class="mk-picbox"></div><div class="mk-ovr" id="mk-ovr"></div></div>
      <div class="mk-fields">
        <label class="wide">Name <input data-v="name" maxlength="60" value="${esc(P.name)}"></label>
        <label>Position <select data-v="pos"><option value="">Choose…</option>${O.positions.map(x => `<option value="${x}" ${x === P.pos ? "selected" : ""}>${x}</option>`).join("")}</select></label>
        <label>Nationality <select data-v="nat"><option value="">Choose…</option>${O.nations.map(x => `<option value="${esc(x)}" ${x === P.nat ? "selected" : ""}>${esc(x)}</option>`).join("")}</select></label>
        <label>Age <input data-v="age" type="number" min="15" max="45" value="${P.age ?? ""}"></label>
        <label>Shirt number <input data-v="number" type="number" min="1" max="99" value="${P.number ?? ""}"></label>
        <label>Height (cm) <input data-v="height" type="number" min="140" max="220" value="${P.height ?? ""}"></label>
        <label>Preferred foot <select data-v="foot"><option value="Right" ${P.foot !== "Left" ? "selected" : ""}>Right</option><option value="Left" ${P.foot === "Left" ? "selected" : ""}>Left</option></select></label>
        <label>Weak foot (1 to 5) <select data-v="weak_foot">${stars5(P.weak_foot)}</select></label>
        <label>Skill moves (1 to 5) <select data-v="skill_moves">${stars5(P.skill_moves)}</select></label>
        <label>Potential <input data-v="potential" type="number" min="20" max="99" value="${P.potential ?? ""}" placeholder="by age"></label>
        <div class="wide"><span class="muted small">Other positions</span><div class="mk-alt">${O.positions.map(x => `<button type="button" class="chip ${P.alt.includes(x) ? "on" : ""}" data-alt="${x}" aria-pressed="${P.alt.includes(x)}">${x}</button>`).join("")}</div></div>
      </div></div>
    <div class="row mk-ah"><h3>Attributes <span class="muted small">from 1 to 99, all of them needed</span></h3><div class="spacer"></div>
      <span class="muted small">Usual values for an overall of</span><input id="mk-typ" type="number" min="20" max="99" value="70" class="w3"><button type="button" id="mk-fill">Fill in</button></div>
    <div class="pc-groups" id="mk-attrs"></div>
    <div class="row mk-foot"><span class="bad" id="mk-msg" role="alert"></span><div class="spacer"></div><button type="button" data-cancel>Cancel</button><button type="button" class="primary" id="mk-ok">${id ? "Save changes" : "Create the player"}</button></div>`);
  const $b = s => box.querySelector(s);
  const photo = pictureField($b("#mk-photo"), { kind: "face", title: "Choose a photo…", current: old && old.hasPhoto ? `/img/own?player=${encodeURIComponent(id)}&t=${Date.now()}` : null });
  const need = () => P.pos === "GK" ? O.relevant.GK : O.relevant.outfield;
  let timer = 0, turn = 0;
  const overall = () => {
    clearTimeout(timer);
    const left = P.pos ? need().filter(s => !P.sub[s]).length : 0;
    if (!P.pos || left) { turn++; $b("#mk-ovr").innerHTML = `<b>–</b><span class="muted small">${P.pos ? `${left} attribute${left === 1 ? "" : "s"} left` : "Choose the position first"}</span>`; return; }
    timer = setTimeout(async () => { const t = ++turn;
      try { const r = await api("/api/editor/preview", P); if (t !== turn) return;
        $b("#mk-ovr").innerHTML = `<b>${r.overall}</b><span class="muted small">Overall</span><div class="mk-six">${r.face.map(([l, v]) => `<span><b>${v}</b> ${l}</span>`).join("")}</div>`; $b("#mk-msg").textContent = "";
      } catch (e) { if (t === turn) $b("#mk-msg").textContent = e.message; } }, 200);
  };
  const attrs = () => {
    const ok = new Set(P.pos ? need() : []);
    $b("#mk-attrs").innerHTML = P.pos ? SUB_GROUPS.map(([g, subs]) => [g, subs.filter(s => ok.has(s))]).filter(x => x[1].length).map(([g, subs]) =>
      `<div><div class="pc-gh"><span>${g}</span></div>${subs.map(s => `<label class="mk-a"><span>${subLabel(s)}</span><input type="number" min="1" max="99" data-s="${s}" value="${P.sub[s] ?? ""}"></label>`).join("")}</div>`).join("") : '<p class="muted">Choose the position to see its attributes.</p>';
    box.querySelectorAll("[data-s]").forEach(x => x.oninput = () => { P.sub[x.dataset.s] = x.value === "" ? "" : +x.value; overall(); });
    overall();
  };
  box.querySelectorAll("[data-v]").forEach(x => x.oninput = () => { P[x.dataset.v] = x.value; if (x.dataset.v === "pos") attrs(); });
  box.querySelectorAll("[data-alt]").forEach(b => b.onclick = () => { const a = b.dataset.alt, on = !P.alt.includes(a);
    P.alt = on ? [...P.alt, a] : P.alt.filter(z => z !== a); b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); });
  $b("#mk-fill").onclick = async () => {
    if (!P.pos) { $b("#mk-msg").textContent = "Choose a position."; return; }
    try { P.sub = { ...P.sub, ...await api(`/api/editor/typical?pos=${P.pos}&rating=${+$b("#mk-typ").value || 70}&age=${+P.age || 25}`) }; attrs(); }
    catch (e) { $b("#mk-msg").textContent = e.message; }
  };
  $b("#mk-ok").onclick = async () => {
    const btn = $b("#mk-ok"); btn.disabled = true;
    try {
      const r = await api("/api/editor/player", { ...P, id, club: E.id, photo: photo() });
      box.remove(); editClubRedraw(E, id ? "Saved. New games will use these changes." : `${P.name.trim()} created. New games will have the player.`, r);
    } catch (e) { $b("#mk-msg").textContent = e.message; btn.disabled = false; }
  };
  attrs(); if (!id) $b("[data-v=name]").focus();
}

async function deleteCreated(E, p) {
  if (!confirm(`Delete ${p.name}? Careers already saved keep the player.`)) return;
  await api("/api/editor/player/delete", { id: p.id });
  editClubRedraw(E, `${p.name} deleted.`);
}

// Create a club: its details, its badge and the league it joins; its page opens then, to make its players and kits.
async function clubForm(done) {
  const O = await makeOptions();
  const C = { country: O.leagues.Brazil ? "Brazil" : Object.keys(O.leagues)[0], colors: ["#1f6f43", "#ffffff"], state: "" };
  const box = makeBox(`<h3>Create a club</h3>
    <div class="mk-top"><div id="mk-badge" class="mk-picbox"></div><div class="mk-fields">
      <label class="wide">Name <input data-v="name" maxlength="40"></label>
      <label>Country <select data-v="country">${Object.keys(O.leagues).map(x => `<option value="${esc(x)}" ${x === C.country ? "selected" : ""}>${esc(x)}</option>`).join("")}</select></label>
      <label>League <select data-v="comp"></select></label>
      <label id="mk-state">State <select data-v="state"><option value="">Choose…</option>${O.states.map(x => `<option value="${x}" data-raw>${x}</option>`).join("")}</select></label>
      <label>City <input data-v="city" maxlength="60"></label>
      <label>Stadium <input data-v="stadium" maxlength="80"></label>
      <label>Capacity <input data-v="capacity" type="number" min="100" max="300000"></label>
      <label>Club colours <span><input type="color" data-col="0" value="${C.colors[0]}"> <input type="color" data-col="1" value="${C.colors[1]}"></span></label>
      <label>Level of the squad <input data-v="level" type="number" min="20" max="95"></label></div></div>
    <p class="muted small">The club takes a place in the league, and the weakest club of each division goes one down. Its squad starts with 22 made-up players of the level above (at first, that of a middle club of the league). Each player you create takes the place of one of them.</p>
    <div class="row mk-foot"><span class="bad" id="mk-msg" role="alert"></span><div class="spacer"></div><button type="button" data-cancel>Cancel</button><button type="button" class="primary" id="mk-ok">Create the club</button></div>`);
  const $b = s => box.querySelector(s);
  const badge = pictureField($b("#mk-badge"), { kind: "badge", title: "Choose the badge…" });
  let own = false;                                  // the level was typed by the user
  const league = () => { const l = O.leagues[C.country].find(x => x.id === C.comp); $b("#mk-state").hidden = !(C.country === "Brazil" && l.kind === "league");
    if (!own) $b("[data-v=level]").value = C.level = l.level; };
  const country = () => { const ls = O.leagues[C.country]; $b("[data-v=comp]").innerHTML = ls.map(l => `<option value="${esc(l.id)}">${esc(l.name)}</option>`).join(""); C.comp = ls[0].id; league(); };
  box.querySelectorAll("[data-v]").forEach(x => x.oninput = () => { const k = x.dataset.v; C[k] = x.value; if (k === "level") own = x.value !== ""; if (k === "country") country(); if (k === "comp") league(); });
  box.querySelectorAll("[data-col]").forEach(x => x.oninput = () => { C.colors[+x.dataset.col] = x.value; });
  $b("#mk-ok").onclick = async () => {
    const btn = $b("#mk-ok"); btn.disabled = true;
    try { const r = await api("/api/editor/create", { ...C, badge: badge() }); MAKE = null; box.remove(); done(r.id); }
    catch (e) { $b("#mk-msg").textContent = e.message; btn.disabled = false; }
  };
  country(); $b("[data-v=name]").focus();
}

function badgeForm(E) {
  const box = makeBox(`<h3>Badge of ${esc(E.name)}</h3><div id="mk-badge" class="mk-picbox"></div>
    <div class="row mk-foot"><span class="bad" id="mk-msg" role="alert"></span><div class="spacer"></div><button type="button" data-cancel>Cancel</button><button type="button" class="primary" id="mk-ok">Save changes</button></div>`);
  box.firstChild.classList.add("small-mk");
  const badge = pictureField(box.querySelector("#mk-badge"), { kind: "badge", title: "Choose the badge…", current: E.badge });
  box.querySelector("#mk-ok").onclick = async () => {
    const b = badge();
    try { if (b !== undefined) await api("/api/editor/badge", { id: E.id, badge: b }); box.remove(); editClubRedraw(E, "Saved. New games will use these changes."); drawCreated(); }
    catch (e) { box.querySelector("#mk-msg").textContent = e.message; }
  };
}

async function deleteClub(E) {
  if (!confirm(`Delete ${E.name} and the players created in it? Careers already saved keep them.`)) return;
  await busy("Putting the leagues back…", () => api("/api/editor/club/delete", { id: E.id }));
  MAKE = null; $("#ed").innerHTML = ""; drawCreated();
}

// the clubs the user created, above the list of the real ones
async function drawCreated() {
  const el = $("#ed-own"); if (!el) return;
  const cs = await api("/api/editor/created");
  el.innerHTML = cs.length ? `<h3>Your clubs</h3><div class="cp-list">${cs.map(c => `<button class="cp-club" data-id="${esc(c.id)}">${c.badge ? `<img src="${c.badge}&t=${Date.now()}" alt="">` : '<span class="nobadge"></span>'}
    <span class="cp-n">${esc(c.name)}</span><span class="muted small">${esc(c.comp)}</span><span class="cp-act">Edit ›</span></button>`).join("")}</div><h3>All clubs</h3>` : "";
  el.querySelectorAll(".cp-club").forEach(b => b.onclick = () => editClub(b.dataset.id));
}
