// Pitch line-ups (Lineup tab and in-match changes) and the live matchday, in the spirit of the classic
// Brazilian manager games: every match of the day on one screen, yours highlighted, shirts on a pitch.

// ------------------------------------------------------------------------------------------ shirts
function shirtSvg(k, num, opt) {
  opt = opt || {};
  const w = opt.w || 34, gk = opt.gk;
  const id = "s" + Math.random().toString(36).slice(2, 8);
  let shirt = k.shirt, sleeves = k.sleeves, numc = k.number, trim = k.trim, pat = k.pattern, two = k.shirt2;
  if (gk) {   // keepers wear a colour of their own: dark, or yellow when the outfield shirt is dark already
    const dark = h => { const x = (h || "#888").replace("#", ""); const r = parseInt(x.slice(0, 2), 16), g = parseInt(x.slice(2, 4), 16), b = parseInt(x.slice(4, 6), 16); return 0.299 * r + 0.587 * g + 0.114 * b < 90; };
    shirt = dark(k.shirt) ? "#e8c21a" : "#262b2a"; sleeves = shirt; numc = dark(k.shirt) ? "#1b1f1c" : "#ffffff"; trim = shirt; pat = "plain";
  }
  const body = "M9,6 L15.5,3 Q20,7.5 24.5,3 L31,6 L38,14 L33,18.5 L31,16 L31,37 L9,37 L9,16 L7,18.5 L2,14 Z";
  const over = {
    stripes: `<g fill="${two}"><rect x="12" y="0" width="4" height="40"/><rect x="20" y="0" width="4" height="40"/><rect x="28" y="0" width="4" height="40"/></g>`,
    pinstripes: `<g fill="${two}"><rect x="13" y="0" width="1.2" height="40"/><rect x="19.4" y="0" width="1.2" height="40"/><rect x="25.8" y="0" width="1.2" height="40"/></g>`,
    hoops: `<g fill="${two}"><rect x="0" y="13" width="40" height="5"/><rect x="0" y="23" width="40" height="5"/><rect x="0" y="33" width="40" height="5"/></g>`,
    halves: `<rect x="20" y="0" width="20" height="40" fill="${two}"/>`,
    sash: `<path d="M12,3 L18,3 L34,37 L28,37 Z" fill="${two}"/>`,
    diagonal: `<path d="M24,3 L32,3 L14,37 L6,37 Z" fill="${two}"/>`,
    diagonals: `<g fill="${two}" transform="rotate(28 20 20)"><rect x="9" y="-10" width="4" height="60"/><rect x="18" y="-10" width="4" height="60"/><rect x="27" y="-10" width="4" height="60"/></g>`,
    chevron: `<path d="M9,14 L20,21 L31,14 L31,19 L20,26 L9,19 Z" fill="${two}"/>`,
    quarters: `<path d="M20,0 L40,0 L40,20 L20,20 Z M0,20 L20,20 L20,40 L0,40 Z" fill="${two}"/>`,
  }[pat] || "";
  return `<svg class="shirt" viewBox="0 0 40 40" width="${w}" height="${w}" aria-hidden="true">
   <defs><clipPath id="${id}"><path d="${body}"/></clipPath></defs>
   <path d="${body}" fill="${shirt}"/>
   <g clip-path="url(#${id})">${over}
     <path d="M9,6 L2,14 L7,18.5 L9,16 Z M31,6 L38,14 L33,18.5 L31,16 Z" fill="${sleeves}"/></g>
   <path d="${body}" fill="none" stroke="${trim}" stroke-width="1.3" stroke-linejoin="round"/>
   <path d="M15.5,3 Q20,7.5 24.5,3" fill="none" stroke="${trim}" stroke-width="1.6"/>
   ${num != null ? `<text x="20" y="28.5" text-anchor="middle" font-size="11.5" font-weight="700" font-family="Avenir Next, Arial" fill="${numc}">${num}</text>` : ""}
  </svg>`;
}
const emptyShirt = (w) => `<svg class="shirt empty" viewBox="0 0 40 40" width="${w || 34}" height="${w || 34}"><path d="M9,6 L15.5,3 Q20,7.5 24.5,3 L31,6 L38,14 L33,18.5 L31,16 L31,37 L9,37 L9,16 L7,18.5 L2,14 Z" fill="rgba(255,255,255,.12)" stroke="rgba(255,255,255,.7)" stroke-dasharray="2.5 2" stroke-width="1.2"/></svg>`;

// ------------------------------------------------------------------------------------------ pitch geometry
const ROLE_LETTER = { GK: "G", DF: "D", MF: "M", FW: "A" };
const POS_ORDER = ["GK", "CB", "RB", "LB", "RWB", "LWB", "CDM", "CM", "CAM", "RM", "LM", "RW", "LW", "CF", "ST"];
const LINE_OF = { GK: "GK", CB: "DF", RB: "DF", LB: "DF", RWB: "DF", LWB: "DF", CDM: "MF", CM: "MF", CAM: "MF", RM: "MF",
  LM: "MF", RW: "FW", LW: "FW", CF: "FW", ST: "FW", DF: "DF", MF: "MF", FW: "FW" };
const lineOf = r => LINE_OF[r] || r;
const posIdx = p => { const i = POS_ORDER.indexOf(p.pos); return i < 0 ? 99 : i; };
const fitTxt = v => v == null ? "" : `<span class="fit ${v >= 2 ? "good" : v <= -2 ? "bad" : ""}">${v > 0 ? "+" : ""}${v.toFixed(1)}</span>`;
function rolesOf(formation) {
  const parts = formation.split("-").map(Number);
  const df = parts[0], fw = parts[parts.length - 1], mf = 10 - df - fw;
  return ["GK", ...Array(df).fill("DF"), ...Array(mf).fill("MF"), ...Array(fw).fill("FW")];
}
// positions (percent of the pitch, attacking upwards) for slots in formation order
function slotPositions(formation, roles) {
  const parts = formation.split("-").map(Number);
  let lines;
  const exact = roles.length === 11 && roles[0] === "GK" && parts.reduce((a, b) => a + b, 0) === 10;
  if (exact) lines = parts;
  else {      // a red card or a role change: lines by role
    lines = ["DF", "MF", "FW"].map(r => roles.filter(x => lineOf(x) === r).length).filter(n => n > 0);
  }
  const pos = [];
  let k = 0;
  if (roles[0] === "GK") { pos.push({ x: 50, y: 91 }); k = 1; }
  const n = lines.length;
  lines.forEach((m, li) => {
    const y = n === 1 ? 50 : 73 - li * (58 / (n - 1));
    for (let i = 0; i < m; i++) {
      const x = (i + 1) * 100 / (m + 1);
      const bow = m >= 4 && (i === 0 || i === m - 1) ? -3 : 0;   // wide players a little further up
      pos.push({ x, y: y + bow });
      k++;
    }
  });
  while (pos.length < roles.length) pos.push({ x: 50, y: 50 });
  return pos;
}

// free positioning: the role of a player standing at (x, y) (x left to right, y from the opponents' goal line)
// and the formation of ten outfield players; the same rules as fm/positions.py (role_at, formation_name)
function roleAt(x, y, fwd) {
  const wide = x < 24 || x > 76, left = x < 50;
  if (y >= 66) return wide ? (y < 69 ? (left ? "LWB" : "RWB") : (left ? "LB" : "RB")) : "CB";
  if (y >= 33) return wide ? (left ? "LM" : "RM") : y >= 56 ? "CDM" : y >= 43 ? "CM" : "CAM";
  return wide ? (left ? "LW" : "RW") : (fwd === "CF" ? "CF" : "ST");
}
function formationName(points) {
  const ys = points.map(p => p.y).sort((a, b) => b - a);
  const gaps = ys.slice(0, -1).map((y, i) => [y - ys[i + 1], i]).sort((a, b) => b[0] - a[0]);
  let cuts = gaps.slice(0, 4).filter(g => g[0] >= 7).map(g => g[1]).sort((a, b) => a - b);
  if (cuts.length < 2) cuts = gaps.slice(0, 2).map(g => g[1]).sort((a, b) => a - b);
  const out = []; let start = 0;
  for (const c of [...cuts, ys.length - 1]) { out.push(c - start + 1); start = c + 1; }
  return out.join("-");
}
// a drop on the empty grass of a pitch: onPlace(index of the dragged slot, x%, y%); hint(index, x%, y%) names the
// role he would play there (shown on the shirt while dragging)
function wireGrass(pitch, prefix, onPlace, hint) {
  if (pitch) pitch._grass = { prefix, onPlace, hint };
}
function grassAt(pitch, cx, cy) {
  const r = pitch.getBoundingClientRect();
  return [Math.max(4, Math.min(96, (cx - r.left) / r.width * 100)), Math.max(6, Math.min(94, (cy - r.top) / r.height * 100))];
}

// match sharpness, coloured: green when sharp (above 70: playing above his rating), red when rusty
function sharpTxt(s) {
  if (s == null) return "";
  return `<span class="sharp ${s >= 80 ? "hi" : s < 55 ? "lo" : ""}" title="match sharpness ${s}: ${s >= 70 ? "+" : ""}${(0.12 * (s - 70)).toFixed(1)}% on the pitch">${s}</span>`;
}

// a player token: shirt, name, rating/energy
function token(p, k, opts) {
  opts = opts || {};
  if (!p) return `<div class="tok emptytok" ${opts.attrs || ""}>${emptyShirt(opts.w)}<div class="nm">empty</div></div>`;
  const out = p.role && p.pos !== p.role && !(p.alts || []).includes(p.role);
  const energy = Math.max(0, Math.min(100, p.energy));
  const flags = (p.blue ? `<span class="bk b" title="${p.bin ? "blue card: sitting out ten minutes" : "blue card earlier in the match"}"></span>` : p.yellow ? `<span class="bk y" title="booked"></span>` : "") + (p.hurt ? `<span class="hurt" title="injured">${ic("injury")}</span>` : "") +
    (p.injured ? `<span class="hurt" title="${esc(p.injury || "injured")}: ${p.injured} days out">${ic("injury")}</span>` : "") + (p.suspended ? `<span class="bk r" title="suspended"></span>` : "");
  return `<div class="tok ${out ? "oop" : ""} ${p.used ? "used" : ""}" ${opts.attrs || ""} data-card="${esc(p.id)}" title="${esc(p.name)} · ${[p.pos, ...(p.alts || [])].join("/")}${out ? " playing " + p.role + " (" + p.skill[p.role] + ")" : ""} · rating ${p.rating}${p.fit != null ? " · style fit " + (p.fit > 0 ? "+" : "") + p.fit : ""} · energy ${energy}%${p.sharp != null ? " · sharpness " + p.sharp : ""}">
    ${shirtSvg(k, p.num, { w: opts.w, gk: (p.role || p.pos) === "GK" })}${flags}
    <div class="nm">${esc(p.short)}</div>
    <div class="st">${p.role || p.pos} · ${out ? p.skill[p.role] : p.rating} <span class="en" style="--e:${energy}%"></span></div></div>`;
}

function pitchHtml(slots, roles, formation, k, prefix, opts) {
  opts = opts || {};
  const base = slotPositions(formation, roles);
  const pos = base.map((p, i) => (opts.pos && opts.pos[i]) || p);
  // Allow adjacent labels to fan out a little without moving the shirts or changing tactics.
  function labelStyle(p) {
    let left = 22, right = 22;
    for (const other of pos) {
      if (Math.abs(other.y - p.y) > 6) continue;
      const gap = other.x - p.x;
      if (gap < 0) left = Math.min(left, -gap);
      if (gap > 0) right = Math.min(right, gap);
    }
    if (left === 22 && right === 22) return "";
    const shift = p.x < 16 || p.x > 84 ? 0 : Math.max(-5, Math.min(5, (right - left) / 2));
    return `--shift:${shift}cqi;--label-width:${Math.min(left, right) < 18 ? 16 : 19}cqi`;
  }
  return `<div class="pitch ${opts.small ? "small" : ""}"><div class="lines"><i class="half"></i><i class="circle"></i><i class="box top"></i><i class="box bot"></i><i class="six top"></i><i class="six bot"></i>
      <svg class="penalty-arcs" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <path d="M40 18 A12.5 8.333 0 0 0 60 18 M40 82 A12.5 8.333 0 0 1 60 82" vector-effect="non-scaling-stroke"/>
      </svg></div>
    ${slots.map((p, i) => `<div class="slot" style="--x:${pos[i].x}%;--y:${pos[i].y}%;${labelStyle(pos[i])}">${token(p, k, { attrs: `data-key="${prefix}:${i}" ${opts.drag === false ? "" : 'draggable="true"'}`, w: opts.w })}</div>`).join("")}</div>`;
}

// drag and drop plus click-to-swap over any elements with data-key; onMove(srcKey, dstKey).
// Dragging uses pointer events, not the browser's drag and drop: the shirt follows the pointer at once, the target
// under it lights up, and a drop on a pitch's empty grass goes to the pitch's wireGrass handler. Only elements
// marked draggable="true" can be dragged; a press without movement is a click (pick, then click the other one).
// Each element handles only its own clicks (a row inside the squad card does not also count as a click on the card).
function wireMoves(root, onMove) {
  let picked = null;
  const unpick = () => { picked = null; root.querySelectorAll(".picked").forEach(x => x.classList.remove("picked")); };
  root.addEventListener("dragstart", e => { if (e.target.closest && e.target.closest("[data-key]")) e.preventDefault(); });
  root.querySelectorAll("[data-key]").forEach(el => {
    el.addEventListener("click", e => {
      if (e.target.closest("[data-key]") !== el) return;          // an inner element's click, handled there
      if (e.target.closest("input,select,button,a,label")) return;
      const box = el.tagName === "TR" && e.target.closest("td") && e.target.closest("td").querySelector("input[type=checkbox]");
      if (box) { box.click(); return; }                           // a click beside a tick box ticks it
      if (el.dataset.key.endsWith(":list")) { if (picked) { const src = picked; unpick(); onMove(src, el.dataset.key); } return; }
      if (!picked) { picked = el.dataset.key; el.classList.add("picked"); return; }
      const src = picked; unpick();
      if (src !== el.dataset.key) onMove(src, el.dataset.key);
    });
    if (el.getAttribute("draggable") === "true") el.addEventListener("pointerdown", e => dragStart(e, el, root, k => { unpick(); onMove(k[0], k[1]); }));
  });
}
function dragStart(e, el, root, onDrop) {
  if (e.button !== 0 || e.target.closest("[data-key]") !== el || e.target.closest("input,select,button,a,label")) return;
  e.preventDefault();                                              // no text selection, no native drag
  const key = el.dataset.key, x0 = e.clientX, y0 = e.clientY;
  let ghost = null, over = null, grass = null;
  const target = (cx, cy) => {
    const t = document.elementFromPoint(cx, cy);
    const k = t && t.closest("[data-key]");
    if (k && k !== el && root.contains(k)) return { el: k };
    const pitch = t && t.closest(".pitch");
    if (pitch && pitch._grass && key.startsWith(pitch._grass.prefix + ":") && root.contains(pitch)) return { pitch };
    return null;
  };
  const move = ev => {
    if (!ghost) {
      if (Math.hypot(ev.clientX - x0, ev.clientY - y0) < 5) return;
      if (el.classList.contains("tok")) { ghost = el.cloneNode(true); ghost.removeAttribute("data-key"); ghost.style.width = el.offsetWidth + "px"; }
      else { ghost = document.createElement("div"); ghost.className = "rowghost"; ghost.textContent = (el.querySelector(".pname") || el).textContent.trim(); }
      ghost.classList.add("drag-ghost"); ghost.classList.remove("picked", "over");
      ghost.insertAdjacentHTML("beforeend", '<span class="gh-role" hidden></span>');
      document.body.appendChild(ghost); el.classList.add("dragging"); document.body.classList.add("dragging-now");
    }
    ghost.style.transform = `translate(${ev.clientX}px, ${ev.clientY}px) translate(-50%, -55%) scale(1.08)`;
    const t = target(ev.clientX, ev.clientY);
    const nowOver = t && t.el || null, nowGrass = t && t.pitch || null;
    if (nowOver !== over) { if (over) over.classList.remove("over"); over = nowOver; if (over) over.classList.add("over"); }
    if (nowGrass !== grass) { if (grass) grass.classList.remove("grass-over"); grass = nowGrass; if (grass) grass.classList.add("grass-over"); }
    const hint = ghost.querySelector(".gh-role");
    const role = grass && grass._grass.hint ? grass._grass.hint(+key.slice(grass._grass.prefix.length + 1), ...grassAt(grass, ev.clientX, ev.clientY)) : "";
    hint.hidden = !role; if (role) hint.textContent = role;
  };
  const end = ev => {
    window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", end); window.removeEventListener("pointercancel", end);
    if (!ghost) return;                                            // no movement: a click, the click handler does it
    const swallow = c => { c.stopPropagation(); c.preventDefault(); };
    window.addEventListener("click", swallow, true); setTimeout(() => window.removeEventListener("click", swallow, true), 0);
    ghost.remove(); el.classList.remove("dragging"); document.body.classList.remove("dragging-now");
    if (over) over.classList.remove("over"); if (grass) grass.classList.remove("grass-over");
    if (ev.type !== "pointerup") return;
    const t = target(ev.clientX, ev.clientY);
    if (t && t.el) onDrop([key, t.el.dataset.key]);
    else if (t && t.pitch) { const g = t.pitch._grass; g.onPlace(+key.slice(g.prefix.length + 1), ...grassAt(t.pitch, ev.clientX, ev.clientY)); }
  };
  window.addEventListener("pointermove", move); window.addEventListener("pointerup", end); window.addEventListener("pointercancel", end);
}

// ------------------------------------------------------------------------------------------ Lineup tab
let LU = null, LU_NAT = false, LU_U20 = false, LU_2 = false;
// the national team's Lineup screen is this one, on its own endpoints (fm/natjob.py)
const LU_PATHS = { "/api/lineup": "/api/natlineup", "/api/tactic": "/api/natlineup/tactic", "/api/setpieces": "/api/natlineup/takers",
                   "/api/lineup/auto": "/api/natlineup/auto" };
// and the U20 side's (fm/u20.py)
const U20_PATHS = { "/api/lineup": "/api/u20lineup", "/api/tactic": "/api/u20lineup/tactic", "/api/setpieces": "/api/u20lineup/takers",
                    "/api/lineup/auto": "/api/u20lineup/auto" };
// and the club's second team (fm/secondteam.py): the same squad, its own eleven, bench and formation
const SECOND_PATHS = { "/api/lineup": "/api/lineup2", "/api/tactic": "/api/lineup2/tactic", "/api/lineup/auto": "/api/lineup2/auto" };
const luPath = p => LU_U20 ? U20_PATHS[p] || p : LU_NAT ? LU_PATHS[p] || p : LU_2 ? SECOND_PATHS[p] || p : p;
// the referee and how strict he is, 1 (lenient) to 5 (very strict): five little cards (fm/referees.py)
const refCards = n => `<span class="ref-cards" role="img" aria-label="Strictness: ${n} of 5">${[1, 2, 3, 4, 5].map(i => `<i class="${i <= n ? "on" : ""}"></i>`).join("")}</span>`;
const refName = r => `<b data-raw>${esc(r.name)}</b> <span title="${esc(r.country)}">${flagImg(r.flag)}</span>`;
const refLevel = r => `${refCards(r.strict)} <span class="ref-lv">${r.level}</span>${r.est ? ' <span class="chip prov" title="No card data found for this referee: the game gave him this level.">est.</span>' : ""}`;
// how hard the side marks (matchmodel.marking_effect): a continuum, with Brasfoot's three levels as stops to click
const MARKS = [[0, "Light"], [50, "Heavy"], [100, "Very heavy"]];
const markName = v => v < 13 ? "Light" : v < 38 ? "Light to heavy" : v < 63 ? "Heavy" : v < 88 ? "Heavy to very heavy" : "Very heavy";
const markColor = v => `hsl(${Math.round(135 - 1.3 * v)} 62% 38%)`;
function markSlider(v) {
  v = v ?? 50;
  return `<div class="marking" style="--mk:${markColor(v)}"><b>Marking intensity</b>${hint("The heavier you mark, the fewer attacks the opponent gets, and the more fouls and cards your side pays for it. Light, compared with heavy: about 12% more attack for the opponent, a third fewer fouls and less than half the yellow cards. Very heavy, compared with heavy: about 11% less attack for the opponent, half as many fouls again, twice the yellow cards, 1.7 times the red cards (about one every four or five matches), and more free kicks for a good taker. In Freestyle, the extra fouls also bring the 10th foul of a half, and its shootout, much closer. You can stop anywhere in between.")}
    <div class="mk-track"><input type="range" min="0" max="100" step="1" value="${v}" aria-label="Marking intensity" aria-valuetext="${markName(v)}">
      <div class="mk-stops">${MARKS.map(([m, n]) => `<button type="button" data-mark="${m}" class="${m === v ? "on" : ""}">${n}</button>`).join("")}</div></div>
    <span class="mk-now">${markName(v)} · ${v}</span></div>`;
}
function wireMarking(root, save) {
  const box = root && root.querySelector(".marking"); if (!box) return;
  const r = box.querySelector("input");
  const show = () => {
    const v = +r.value;
    box.style.setProperty("--mk", markColor(v)); r.setAttribute("aria-valuetext", markName(v));
    box.querySelector(".mk-now").textContent = `${markName(v)} · ${v}`;
    box.querySelectorAll("[data-mark]").forEach(b => b.classList.toggle("on", +b.dataset.mark === v));
  };
  r.oninput = show;
  r.onchange = () => { show(); save(+r.value); };
  box.querySelectorAll("[data-mark]").forEach(b => b.onclick = () => { r.value = b.dataset.mark; show(); save(+r.value); });
}
async function viewLineup() {
  LU = await api(luPath("/api/lineup"));
  if (LU.none) { (LU_HOST || view).innerHTML = `<div class="card"><h3>National team</h3><p>You do not coach a national team. When a federation wants you, the offer arrives in your inbox and on Office › Jobs; you can coach a nation and your club at the same time.</p></div>`; return; }
  luBenchSlots();
  drawLineup();
}
function drawLineup(msg) {
  const k = LU.kit;
  const onPitch = new Set(LU.slots.filter(Boolean).map(p => p.id));
  const onBench = new Set(LU.benchSlots.filter(Boolean).map(p => p.id));
  const all = luSorted([...LU.slots.filter(Boolean), ...LU.benchSlots.filter(Boolean), ...LU.reserves], onPitch, onBench);
  const th = (key, label, cls = "", title = "") => `<th class="sortable ${cls}${LU_SORT.key === key ? " on" : ""}" data-sort="${key}" title="${title || "sort by " + label.toLowerCase()}">${label}${LU_SORT.key === key ? (LU_SORT.dir > 0 ? " ▲" : " ▼") : ""}</th>`;
  const styleName = (LU.styles.find(s => s.id === LU.style) || {}).en || "";
  const empty = LU.slots.filter(x => !x).length;
  const natNote = LU.nat ? `<div class="card nat-lu-head"><h3 style="margin:0">${flagImg(LU.team.flag)} ${esc(LU.team.name)}</h3>
     <span class="muted">${LU.next ? `Next: ${esc(LU.next.comp)}, ${fmtDate(LU.next.date)}. ` : "No match drawn yet. "}${LU.called ? "These are the players called up." : "Not called up yet: this is the squad you would call up now."}
     Your eleven, bench, formation, style and takers here are the ones the team plays.</span></div>`
    : LU.u20 ? `<div class="card nat-lu-head"><h3 style="margin:0">${esc(LU.team.name)}</h3>
     <span class="muted">${LU.next ? `Next: ${esc(LU.next.comp)}, ${fmtDate(LU.next.date)}. ` : "No U20 match left this season. "}Academy juniors and first-team players under 20.
     Leave it to the assistant and the U20 coach (${esc(LU.coach)}) picks, using first-team players only as the U20 tab allows; your own eleven here may pick any of them.</span></div>` : "";
  (LU_HOST || view).innerHTML = `${natNote}${LU.nat && !LU_HOST ? `<button class="primary nat-pick" onclick="show('natcall')">Pick the squad</button>` : ""}<div class="lineup">
   <div class="card pitchcard"><div class="row" style="justify-content:space-between"><h3 style="margin:0">${LU.second ? "Second team" : "Starting eleven"}</h3>
     <span class="muted">${LU.custom ? "your line-up" : LU.second ? "assistant's choice: the best players outside the first eleven" : "assistant's choice"}${empty ? `<span> · </span><b style="color:var(--warn)">${empty} empty</b> (the assistant fills them)` : ""}${LU.bench_open ? ` · the bench is yours to pick` : LU.custom && !LU.benchSlots.some(Boolean) ? `<span> · </span><b style="color:var(--warn)">empty bench</b>` : ""}</span></div>
     <div class="pitchwrap">${pitchHtml(LU.slots, LU.roles, LU.formation, k, "p", { pos: luPos() })}
       <div class="benchcol${LU.benchSlots.length > 9 ? " b2" : ""}"><div class="benchlbl">Bench</div>${LU.benchSlots.map((p, i) => token(p, k, { attrs: `data-key="b:${i}" draggable="true"`, w: 28 })).join("")}</div></div>
     <div class="row" style="margin-top:10px">
       <label>Formation <select id="lu-form">${LU.formations.includes(LU.formation) ? "" : `<option selected value="">free · ${esc(LU.formation)}</option>`}${LU.formations.map(f => `<option ${f === LU.formation ? "selected" : ""}>${f}</option>`).join("")}</select></label>
       <label>Style <select id="lu-style">${LU.styles.map(s => `<option value="${s.id}" ${s.id === LU.style ? "selected" : ""}>${esc(s.en)}</option>`).join("")}</select></label>
       <button id="lu-auto">Let the assistant pick</button>${hint("Drag a shirt anywhere on the pitch: where he stands decides his role and the formation. Drop it on another shirt to swap them; double-click for the player card.")}<span class="muted" id="lu-msg">${msg || ""}</span></div>
     ${markSlider(LU.marking)}
     ${LU.second ? luSecondRow() : luSecondBanner() + luFixedRow()}
     ${luForwards()}
     <div class="row takers"${LU.second ? ' style="display:none"' : ""}><b>Set pieces</b>${[["pen", "Penalties"], ["fk", "Free kicks"], ["corner", "Corners"], ...(LU.freestyle ? [["so", "35-yard shootouts"]] : [])].map(([kk, lbl]) => `<label>${lbl} <select data-taker="${kk}"><option value="">best on the pitch</option>${luTakerOptions(kk)}</select></label>`).join("")}</div></div>
   <div class="card squadlist" data-key="r:list"><h3>${LU.nat ? (LU.called ? "Called-up squad" : "Squad") : LU.u20 ? "U20 squad" : "Squad"} · tick XI or bench, or drag a row onto the pitch</h3>
    <table><tr>${th("xi", "XI", "", "starting eleven first")}${th("bn", "B", "", "bench first")}${th("pos", "Pos")}${th("name", "Player")}${th("rating", "Ovr", "num")}${th("potential", "Pot", "num")}${th("fit", "Fit", "num", `how this player's profile suits the style ${esc(styleName)}: rating points gained or lost`)}${th("energy", "Energy")}${th("sharp", "Sharp", "num", "match sharpness: rises with minutes played, fades without them; sharp players play above their rating, rusty ones below")}${th("age", "Age", "num")}${th("value", "Value", "num")}<th></th>${LU.nat || LU.u20 ? `<th>${LU.u20 ? "From" : "Club"}</th>` : '<th title="transfer list">List</th>'}</tr>
    ${all.map(p => `<tr data-key="r:${esc(p.id)}" draggable="true" class="${onPitch.has(p.id) ? "xi" : onBench.has(p.id) ? "bn" : ""}">
      <td><input type="checkbox" data-xi="${esc(p.id)}" ${onPitch.has(p.id) ? "checked" : ""}></td>
      <td><input type="checkbox" data-bn="${esc(p.id)}" ${onBench.has(p.id) ? "checked" : ""}></td>
      <td><span class="pos ${p.line}" title="${[p.pos, ...(p.alts || [])].join(" / ")}">${p.pos}</span></td><td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a>${p.src === "model" ? ' <span class="chip prov">est.</span>' : ""}${p.junior ? ' <span class="chip" title="an academy junior">U20</span>' : ""}</td>
      <td class="num"><b>${p.rating}</b></td><td class="num muted">${p.potential ?? ""}</td><td class="num">${fitTxt(p.fit)}</td><td><span class="ebar"><i style="width:${p.energy}%"></i></span></td><td class="num">${sharpTxt(p.sharp)}</td><td class="num">${p.age ?? ""}</td>
      <td class="num">${p.value != null ? money(p.value) : ""}</td>
      <td>${p.injured ? `<span class="chip inj" title="${esc(p.injury || "injured")}">inj ${p.injured}d</span>` : p.duty ? '<span class="chip inj" title="away with his national team on the day of the match">intl duty</span>' : p.suspended && !LU.nat ? '<span class="chip inj">susp.</span>' : ""}</td>
      ${LU.nat || LU.u20 ? `<td class="muted small">${esc(p.club || "")}</td>` : `<td class="lu-list">${p.junior ? "" : luListCell(p)}</td>`}</tr>`).join("")}</table></div>${LU.second ? '<div id="sec-matches"></div>' : ""}</div>`;
  document.dispatchEvent(new Event("lineupdrawn"));
  if (LU.second) secondMatches($("#sec-matches"));
  wireMoves(view, luMove);
  wireGrass(view.querySelector(".pitchcard .pitch"), "p", luPlace, (i, x, y) => LU.roles[i] === "GK" ? "" : roleAt(x, y, LU.roles[i] === "CF" ? "CF" : "ST"));
  view.querySelectorAll("[data-fwd]").forEach(sel => sel.onchange = () => { luEnsurePos(); LU.roles[+sel.dataset.fwd] = sel.value; if (LU.slots[+sel.dataset.fwd]) LU.slots[+sel.dataset.fwd].role = sel.value; luSave(); drawLineup("Saved."); });
  view.querySelectorAll("[data-taker]").forEach(sel => sel.onchange = async () => { LU.takers = LU.takers || {}; LU.takers[sel.dataset.taker] = sel.value || null; await api(luPath("/api/setpieces"), { [sel.dataset.taker]: sel.value || "" }); $("#lu-msg").textContent = "Saved."; });
  view.querySelectorAll("[data-xi]").forEach(c => c.onchange = () => luToggleXI(c.dataset.xi));
  view.querySelectorAll("[data-bn]").forEach(c => c.onchange = () => luToggleBench(c.dataset.bn));
  $("#lu-form").onchange = async e => { if (!e.target.value) return; LU.pos = null; await luSave(); await api(luPath("/api/tactic"), { formation: e.target.value }); await refresh(); };
  $("#lu-style").onchange = async e => { await api(luPath("/api/tactic"), { style: e.target.value }); if (!LU_NAT && !LU_U20) S.tactic.style = e.target.value; await viewLineup(); };
  wireMarking(view.querySelector(".pitchcard"), async v => { LU.marking = v; await api(luPath("/api/tactic"), { marking: v }); const m = $("#lu-msg"); if (m) m.textContent = "Saved."; });
  $("#lu-auto").onclick = async () => { await api(luPath("/api/lineup/auto"), {}); viewLineup(); };
  view.querySelectorAll("[data-sort]").forEach(h => h.onclick = () => {
    const key = h.dataset.sort;
    LU_SORT = LU_SORT.key === key ? { key, dir: -LU_SORT.dir } : { key, dir: ["name", "pos", "age"].includes(key) ? 1 : -1 };
    localStorage.setItem("brfut.luSort", JSON.stringify(LU_SORT)); drawLineup(); });
  if (!LU.nat && !LU.u20) { wireListCells(view, () => viewLineupHere()); wireFixed(); wireSecond(); }
}
// the second team: when it plays (the next match, every match of some competitions); on the Lineup tab, a note
// while it is the one picked for the next match
const nextTxt = n => n ? `${esc(n.comp)}, ${fmtDate(n.date)}` : "";
function luSecondRow() {
  const n = LU.next_match;
  return `<div class="row lu-fixed${LU.second_active ? " on" : ""}"><b>Plays</b>
    <label><input type="checkbox" id="sec-next" ${LU.second_next ? "checked" : ""} ${n ? "" : "disabled"}> the next match${n ? ` (${nextTxt(n)})` : ""}</label>
    ${LU.second_active ? '<span class="chip ok">picked for the next match</span>' : ""}${hint("After its match the first team comes back. An injured or suspended player is replaced from outside the first eleven when anyone else can play there. The style is the club's, for both teams. Academy juniors may play too: the squad list marks them U20.")}</div>
    <div class="row lu-fixed comp-checks"><b>Every match of</b>${LU.second_comps.map(c => `<label class="sec-comp"><input type="checkbox" data-sec-comp="${esc(c.id)}" ${c.on ? "checked" : ""}> ${esc(c.name)}</label>`).join("")}</div>
    <div class="row lu-fixed comp-checks"><b>U20 side plays</b>${u20CompTicks(LU.second_comps)}
      ${hint(U20_COMPS_HINT)}</div>
    <div class="row lu-fixed"><button onclick="show('calendar')">Optional cups: stay out or choose who plays</button></div>`;
}
// every match the second team has played, season by season, the latest first; a score opens the match
let SEC_MATCHES = null;
async function secondMatches(box) {
  const draw = ms => {
    const mine = m => m.home.id === S.club.id ? [m.hg, m.ag] : [m.ag, m.hg];
    const years = [...new Set(ms.map(m => m.year))];
    const tally = l => { const n = [0, 0, 0]; l.forEach(m => { const [a, b] = mine(m); n[a > b ? 0 : a === b ? 1 : 2]++; }); return `${n[0]} W · ${n[1]} D · ${n[2]} L`; };
    box.innerHTML = `<div class="card scroll"><h3>Second team matches${ms.some(m => m.guess) ? hint("The matches marked with * were played before this list was kept: they were recognised by their line-ups, with at most three of the season's eleven most used players.") : ""}</h3>
      ${ms.length ? years.map(y => { const l = ms.filter(m => m.year === y); return `<h4>${y} <span class="muted small">${tally(l)}</span></h4><table>${l.map(m =>
        `<tr><td>${fmtDate(m.date)}<div class="muted small"><span>${esc(m.comp_name)}</span>${m.guess ? " *" : ""}</div></td><td>${club(m.home)}</td>
         <td class="num"><a href="#" data-sm="${ms.indexOf(m)}">${m.hg} – ${m.ag}${m.pens ? ` <span class="muted small">(${m.pens[0]}–${m.pens[1]} p)</span>` : ""}</a></td><td>${club(m.away)}</td></tr>`).join("")}</table>`; }).join("")
      : '<p class="muted">The second team has not played yet.</p>'}</div>`;
    box.querySelectorAll("[data-sm]").forEach(a => a.onclick = e => { e.preventDefault();
      view.innerHTML = matchHtml(ms[+a.dataset.sm]) + `<p><button onclick="show('lineup2')">Back to the second team</button></p>`; scrollTo(0, 0); });
  };
  const key = [S.club.id, S.date, S.next && S.next.date, S.next && S.next.comp].join("|");
  if (SEC_MATCHES && SEC_MATCHES.key === key) return draw(SEC_MATCHES.ms);
  const ms = (await api("/api/lineup2/matches")).matches || [];
  SEC_MATCHES = { key, ms };
  if (box.isConnected) draw(ms);
}
// the competitions given to the U20 side (fm/extras.py): on the Second team tab and the U20 tab
const U20_COMPS_HINT = "Your U20 side (its line-up from the U20 tab) plays every match of the competitions ticked here, instead of the first or second team, until you untick them. The results count as always, for the table and for the board. If it has fewer than eleven players fit, the first team plays.";
const u20CompTicks = cs => cs.map(c => `<label class="sec-comp"><input type="checkbox" data-u20-comp="${esc(c.id)}" ${c.u20 ? "checked" : ""}> ${leagueLogo(c.id)}${esc(c.name)}</label>`).join("");
const u20CompsOn = () => [...view.querySelectorAll("[data-u20-comp]")].filter(x => x.checked).map(x => x.dataset.u20Comp);
function luSecondBanner() {
  if (LU.u20_next && LU.next_match) return `<div class="row lu-fixed on"><b>U20 side</b><span class="muted">It plays the next match (${nextTxt(LU.next_match)}), not the team below.</span><button id="u20-lu">U20 line-up</button></div>`;
  if (!LU.second_active || !LU.next_match) return "";
  return `<div class="row lu-fixed on"><b>Second team</b><span class="muted">It plays the next match (${nextTxt(LU.next_match)}): this is its line-up, and what you change here is for that match only.</span>
    ${LU.second_next ? '<button id="sec-cancel">Field the first team instead</button>' : '<span class="muted">(Set on the Second team tab.)</span>'}</div>`;
}
function wireSecond() {
  const plan = async (body, msg) => { await luSaveWait(); await api("/api/lineup2/plan", body); await viewLineupHere(msg); };
  const nx = $("#sec-next"), cancel = $("#sec-cancel");
  if (nx) nx.onchange = () => plan({ next: nx.checked }, nx.checked ? "The second team plays the next match." : "The first team plays the next match.");
  if (cancel) cancel.onclick = () => plan({ next: false }, "The first team plays the next match.");
  view.querySelectorAll("[data-sec-comp]").forEach(c => c.onchange = () =>
    plan({ comps: [...view.querySelectorAll("[data-sec-comp]")].filter(x => x.checked).map(x => x.dataset.secComp) }, "Saved."));
  view.querySelectorAll("[data-u20-comp]").forEach(c => c.onchange = () =>
    plan({ u20comps: u20CompsOn() }, "Saved."));
  if ($("#u20-lu")) $("#u20-lu").onclick = () => { U20_SUB = "lineup"; show("u20"); };
}
// free positioning on the Lineup tab
function luPos() { return LU.pos ? LU.pos.map(p => p ? { x: p[0], y: p[1] } : null) : null; }
function luEnsurePos() { if (!LU.pos) LU.pos = slotPositions(LU.formation, LU.roles).map(p => [p.x, p.y]); }
function luPlace(i, x, y) {
  luEnsurePos();
  LU.pos[i] = [Math.round(x * 10) / 10, Math.round(y * 10) / 10];
  if (LU.roles[i] !== "GK") {
    LU.roles[i] = roleAt(x, y, LU.roles[i] === "CF" ? "CF" : "ST");
    if (LU.slots[i]) LU.slots[i].role = LU.roles[i];
  }
  LU.formation = formationName(LU.pos.filter((_, j) => LU.roles[j] !== "GK").map(p => ({ x: p[0], y: p[1] })));
  luSave(); drawLineup(`${LU.slots[i] ? esc(LU.slots[i].short) : "The slot"} now plays ${LU.roles[i]} · formation ${LU.formation}.`);
}
function luForwards() {
  const fw = LU.roles.map((r, i) => [r, i]).filter(([r, i]) => (r === "ST" || r === "CF") && LU.slots[i]);
  if (!fw.length) return "";
  return `<div class="row fwds"><b>Centre-forwards</b>${fw.map(([r, i]) => `<label>${esc(LU.slots[i].short)} <select data-fwd="${i}"><option ${r === "ST" ? "selected" : ""} value="ST">striker (ST)</option><option ${r === "CF" ? "selected" : ""} value="CF">centre forward (CF)</option></select></label>`).join("")}</div>`;
}
function luTakerOptions(kind) {
  const pool = [...LU.slots.filter(Boolean), ...LU.benchSlots.filter(Boolean)].filter(p => p.sp)
    .sort((a, b) => b.sp[kind] - a.sp[kind]);
  const cur = (LU.takers || {})[kind];
  return pool.map(p => `<option value="${esc(p.id)}" ${p.id === cur ? "selected" : ""}>${esc(p.short)} · ${p.sp[kind]}</option>`).join("");
}
function luFind(id) {
  let i = LU.slots.findIndex(p => p && p.id === id); if (i >= 0) return ["p", i];
  i = LU.benchSlots.findIndex(p => p && p.id === id); if (i >= 0) return ["b", i];
  i = LU.reserves.findIndex(p => p.id === id); if (i >= 0) return ["r", i];
  return null;
}
function luGet([where, i]) { return where === "p" ? LU.slots[i] : where === "b" ? LU.benchSlots[i] : LU.reserves[i]; }
function luPut([where, i], p) {
  if (where === "p") { if (p) p.role = LU.roles[i]; LU.slots[i] = p; }
  else if (where === "b") { if (p) p.role = null; LU.benchSlots[i] = p; }
  else if (p) { p.role = null; LU.reserves.push(p); }
}
function luKey(key) {
  const [w, rest] = [key[0], key.slice(2)];
  if (w === "r") return rest === "list" ? ["r", -1] : luFind(rest);
  return [w, +rest];
}
function luMove(srcKey, dstKey) {
  const src = luKey(srcKey), dst = luKey(dstKey);
  if (!src || !dst) return;
  const a = luGet(src);
  if (!a) return;
  if (dst[0] === "r") {          // back to the reserves
    if (src[0] === "r") return;
    luPut(src, null); luPut(["r"], a);
  } else {
    const b = luGet(dst);
    if (src[0] === "r") { LU.reserves.splice(src[1], 1); luPut(dst, a); if (b) luPut(["r"], b); }
    else { luPut(dst, a); luPut(src, b || null); }
  }
  luSave(); drawLineup("Saved.");
}
function luToggleXI(id) {
  const at = luFind(id); if (!at) return;
  const p = luGet(at);
  if (at[0] === "p") { luPut(at, null); luPut(["r"], p); }
  else {
    const fits = r => r === p.pos ? 3 : (p.alts || []).includes(r) ? 2 : lineOf(r) === p.line ? 1 : 0;
    let i = -1;
    for (const lvl of [3, 2, 1]) { if (i < 0) i = LU.slots.findIndex((x, j) => !x && fits(LU.roles[j]) >= lvl); }
    if (i < 0) i = LU.slots.findIndex(x => !x);
    if (i < 0) {   // eleven full: replace the weakest player in a slot that suits him
      const same = LU.slots.map((x, j) => [x, j]).filter(([x, j]) => fits(LU.roles[j]) >= 1).sort((u, v) => u[0].rating - v[0].rating);
      i = same.length ? same[0][1] : LU.slots.map((x, j) => [x, j]).sort((u, v) => u[0].rating - v[0].rating)[0][1];
    }
    const old = LU.slots[i];
    if (at[0] === "r") LU.reserves.splice(at[1], 1); else luPut(at, null);
    luPut(["p", i], p); if (old) luPut(["r"], old);
  }
  const saved = luSave(); if (TAB !== "squad") drawLineup("Saved."); return saved;
}
function luToggleBench(id) {
  const at = luFind(id); if (!at) return;
  const p = luGet(at);
  if (at[0] === "b") { luPut(at, null); luPut(["r"], p); }
  else {
    const i = LU.benchSlots.findIndex(x => !x);
    if (i < 0) { drawLineup("The bench is full: untick someone first."); return; }
    if (at[0] === "r") LU.reserves.splice(at[1], 1); else luPut(at, null);
    luPut(["b", i], p);
  }
  luSave(); drawLineup("Saved.");
}
function luBenchSlots() {
  const n = LU.bench_max || 14, b = LU.bench.slice(0, n);
  LU.benchSlots = [...b, ...Array(n - b.length).fill(null)];
}
// the permanent line-up: after every match the eleven, bench and formation go back to it
function luFixedRow() {
  if (LU.nat || LU.u20) return "";
  if (!LU.fixed) return `<div class="row lu-fixed"><b>Permanent line-up</b><button id="lu-fix">Keep this line-up for every match</button>
    ${hint("After each match the eleven, the bench and the formation go back to it, whatever you change for one game.")}</div>`;
  const since = LU.fixed_since ? ` since ${fmtDate(LU.fixed_since)}` : "";
  return `<div class="row lu-fixed on"><b>Permanent line-up</b><span class="chip ok">on${since}</span>
    ${LU.fixed_same ? '<span class="muted">This is it.</span>' : `<span class="muted">Changed for the next match only.</span>
      <button id="lu-fix-restore">Back to the permanent line-up</button><button id="lu-fix">Make this the permanent one</button>`}
    <button id="lu-fix-off">Turn off</button></div>`;
}
function wireFixed() {
  const go = async (action, msg) => { await luSaveWait(); await api("/api/lineup/fixed", { action }); LU = null; await viewLineupHere(msg); };
  const on = $("#lu-fix"), back = $("#lu-fix-restore"), off = $("#lu-fix-off");
  if (on) on.onclick = () => go("on", "This is now your permanent line-up: it comes back after every match.");
  if (back) back.onclick = () => go("restore", "Back to the permanent line-up.");
  if (off) off.onclick = () => go("off", "No permanent line-up: what you set stays until you change it.");
}
let LU_SAVING = null;
async function luSaveWait() { if (LU_SAVING) await LU_SAVING; }
async function viewLineupHere(msg) {
  if (LU_HOST) { await refresh(); return; }
  LU = await api(luPath("/api/lineup")); luBenchSlots(); drawLineup(msg);
}
// saves go one after another, in the order made (the server answers requests in parallel: two saves sent at once
// could land in the wrong order and the older line-up would win)
function luSave() {
  LU.custom = true;
  if (LU.fixed) LU.fixed_same = false;
  const body = { slots: LU.slots.map(p => p ? p.id : null), bench: LU.benchSlots.filter(Boolean).map(p => p.id) };
  if (LU.pos) Object.assign(body, { pos: LU.pos, slot_roles: LU.roles, formation: LU.formation });
  const path = luPath("/api/lineup");
  LU_SAVING = (LU_SAVING || Promise.resolve()).catch(() => {}).then(() => api(path, body));
  return LU_SAVING;
}
// Squad tab ticks: the same eleven
async function squadToggle(id) {
  if (!LU || LU.nat || LU.u20 || LU.second) { LU_NAT = false; LU_U20 = false; LU_2 = false; LU = await api("/api/lineup"); }
  if (!LU.benchSlots) luBenchSlots();
  await luToggleXI(id);
}

// ------------------------------------------------------------------------------------------ live matchday
let LV = null, LIVE_TIMER = null, LIVE_SPEED = 1, PANEL = false, SEEN_EVENTS = 0;
const SPEEDS = { 1: 450, 2: 220, 4: 90 };
const subsTxt = s => s.rolling ? "rolling subs" : s.subs_left === 1 ? "1 sub left" : `${s.subs_left} subs left`;    // Freestyle: unlimited, rolling
const subsLong = s => `<span>${s.rolling ? "rolling substitutions" : s.subs_left === 1 ? "1 substitution left" : `${s.subs_left} substitutions left`}</span>${s.fouls_half != null ? ` · <span>${s.fouls_half} foul${s.fouls_half === 1 ? "" : "s"} this half (the ${s.foul_limit || 10}th gives the other side a shootout)</span>` : ""}`;
// Freestyle's shootout, how it went ("way_end", fm/matchmodel.shootout_outcome): for the lists of events
const SO_WAY = { far: "from outside the box", box: "from inside the box", chip: "with a chip", round: "round the keeper" };
const SO_END = { saved: "saved", wide: "wide", over: "over the bar", post: "off the post", time: "out of time", grab: "the keeper took the ball" };
function soText(how) {
  const [way, end] = String(how || "").includes("_") ? how.split("_") : ["", how];     // ("saved": a match from before)
  if (end === "goal") return SO_WAY[way] || "";
  if (way === "round") return `went round the keeper, ${end === "time" ? "ran out of time" : end === "post" ? "hit the post" : "missed"}`;
  return (way === "chip" ? "chip " : "") + (SO_END[end] || "missed");
}
const EV_ICON = { somiss: ic("miss"), goal: ic("ball"), yellow: ic("yellow"), blue: ic("blue"), back: ic("sub"), red: ic("red"), injury: ic("injury"), sub: ic("sub"), pens: ic("target"), penmiss: ic("miss"), chance: ic("chance"), nogoal: ic("close"), var: ic("target"), appeal: ic("target"), challenge: ic("target") };
const PEN_MISS = { saved: "saved", post: "hit the post", wide: "missed", over: "over the bar", missed: "missed" };
const CHANCE_MISS = { saved: "saved", wide: "wide", blocked: "blocked", post: "off the post" };
const PHASE_TXT = { "1H": "1st half", HT: "half time", "2H": "2nd half", ETB: "extra time next", ET: "extra time", FT: "full time" };

async function startLive() {
  if (!OPT) OPT = await api("/api/options");
  const d = await api("/api/live/start", {});
  if (d.replay_over) toast(d.replay_over);
  if (d.season_over || d.season_break || d.replay_over) { await refresh(); return; }
  LV = d; $("#date").textContent = fmtDate(d.date); $("#btn-next").textContent = "Resume match ▸"; SEEN_EVENTS = (d.match.events || []).length; PANEL = false;
  drawLive(); if (LV.phase === "1H" || LV.phase === "2H" || LV.phase === "ET") play(); else pause();
}
const clockTxt = d => d.phase === "HT" ? "HT" : d.phase === "FT" ? "FT" : `${d.label || d.minute || 0}'`;
function teamBar(c, cls) {
  const k = c.kit;
  return `<span class="tbar ${cls || ""}" style="background:${k.shirt};color:${k.number};border-color:${k.trim}">${c.badge ? `<img src="${c.badge}" alt="">` : c.flag ? `<span class="tflag">${flagImg(c.flag)}</span>` : ""}<span class="team-name">${esc(c.name)}</span></span>`;
}
// the referee's decisions (fm/engine.py): goals that do not count, the video referee, Freestyle's challenges
const NOGOAL_WHY = { offside: "offside", foul: "foul", handball: "handball" };
const VAR_TXT = { pen_on: "penalty given", pen_off: "no penalty after all", red_on: "red card", red_off: "no red card, only a yellow" };
const BLUE_WHY = { dissent: "dissent", tactical: "tactical foul", "second yellow": "second yellow" };       // Freestyle's blue card
const EV_CALL = {
  nogoal: e => `<span>No goal, ${NOGOAL_WHY[e[4]] || "foul"}${e[5] === "var" ? " (VAR)" : ""}</span> <span data-raw>${esc(e[3])}</span>`,
  var: e => `<span>VAR: ${VAR_TXT[e[4]] || "checked"}</span> <span data-raw>${esc(e[3])}</span>`,
  appeal: () => `<span>Penalty appeal turned down</span>`,
  challenge: e => `<span>${e[5] === "won" ? "Challenge won" : "Challenge lost"}</span>`,
};
const backTxt = e => e[4] === "red" ? "on for the player sent off" : "on: the blue card's ten minutes are over";
// what kind of goal: (P), (FK), (SO), (OG), or from a rebound; and x2 for one that counts double (Experimental mode)
const goalTag = e => e[2] !== "goal" ? "" : (e[5] === "RB" ? ` (<span>rebound</span>)` : e[5] ? ` (${e[5]})` : "") + (e[8] > 1 ? ` <b title="this goal counts double">×2</b>` : "");
// a match event: goals carry their kind, (P) penalty, (FK) direct free kick, (SO) Freestyle's shootout, (OG) own goal, and the assist
function evText(e, full) {
  if (EV_CALL[e[2]]) return `${EV_ICON[e[2]]} ${EV_CALL[e[2]](e)} ${e[0]}'`;
  if (e[2] === "chance") return `${EV_ICON.chance} <span data-raw>${esc(e[3])}</span> big chance, ${CHANCE_MISS[e[4]] || "missed"} ${e[0]}'${full ? ` <span class="ast">xG ${(+e[5]).toFixed(2)}</span>` : ""}`;
  if (e[2] === "somiss") return `${EV_ICON.somiss} <span data-raw>${esc(e[3])}</span> (SO) ${soText(e[4])} ${e[0]}'${full ? ` <span class="ast">xG ${(+e[5]).toFixed(2)}</span>` : ""}`;
  if (e[2] === "penmiss") return `${EV_ICON.penmiss} <span data-raw>${esc(e[3])}</span> (P) ${PEN_MISS[e[4]] || "missed"} ${e[0]}'`;
  if (e[2] === "blue") return `${EV_ICON.blue} <span data-raw>${esc(e[3])}</span> ${e[0]}'${full ? ` <span class="ast">${BLUE_WHY[e[4]] || ""}, ten minutes off</span>` : ""}`;
  if (e[2] === "back") return `${EV_ICON.back} <span data-raw>${esc(e[3])}</span> ${e[0]}'${full ? ` <span class="ast">${backTxt(e)}</span>` : ""}`;
  const tag = goalTag(e);
  const ast = full && e[2] === "goal" && e[4] ? ` <span class="ast">assist ${esc(e[4])}</span>` : "";
  const xg = full && e[2] === "goal" && e[6] != null ? ` <span class="ast">xG ${(+e[6]).toFixed(2)}</span>` : "";
  const so = full && e[2] === "goal" && e[5] === "SO" && e[7] ? ` <span class="ast">${soText(e[7])}</span>` : "";
  return `${EV_ICON[e[2]] || ""} <span data-raw>${esc(e[3])}</span>${tag} ${e[0]}'${ast}${so}${xg}`;
}

// a cup match: its round and leg, and in a second leg the first leg's score (home club of this match first)
const stageTxt = m => m && m.stage ? ` – ${m.stage}${m.group ? " · " + m.group : ""}` : "";
function firstLeg(f, txt) { return f ? `<div class="firstleg" title="${esc(txt || "")}">first leg: ${f[0]} – ${f[1]}</div>` : ""; }
function drawLive() {
  if (matchMedia("(max-width:700px), (max-width:960px) and (max-height:520px) and (pointer:coarse)").matches) window.scrollTo(0,0);
  document.body.classList.add("inlive");
  const me = LV.match, U = LV.groups.flatMap(g => g.games).find(x => x.user);
  const mine = me.sides[me.mine], st = me.stats;
  view.innerHTML = `<div class="live">
   <div class="livebar"><div class="clock"><b id="lv-min">${clockTxt(LV)}</b> <span id="lv-half">${PHASE_TXT[LV.phase] || ""}</span></div>
     <div class="prog"><i id="lv-prog" style="transform:scaleX(${LV.progress || 0})"></i></div>
     <div class="ctrl"><button id="lv-play" class="primary" aria-label="Play">${ic("play")}</button>
       ${[1, 2, 4].map(s => `<button class="spd ${s === LIVE_SPEED ? "on" : ""}" data-s="${s}">${s}×</button>`).join("")}
       ${sndButton()}${P2D.control()}
       <button id="lv-changes" title="space bar">Changes · ${subsTxt(mine)}</button>
       <label class="muted"><input type="checkbox" id="lv-asst" ${LV.assistant_subs ? "checked" : ""}> assistant makes subs</label>
       <button id="lv-finish" class="primary" hidden>Full time · continue ▸</button></div></div>
   <div id="lv-2d" hidden></div>
   <div class="featured card">
     <div class="fstad muted">${esc(U.stadium)}${U.crowd ? `<br>${U.crowd.toLocaleString("en")} fans` : ""}${U.referee ? `<div class="ref-line"><span>Referee</span> ${refName(U.referee)} ${refLevel(U.referee)}</div>` : ""}${dayLine(st.weather, st.var)}</div>
     <div class="fteams">${teamBar(U.home, "big")}<div class="fscorebox">${firstLeg(me.first, me.first_txt)}<div class="fscore" id="lv-fscore">${U.hg ?? 0} × ${U.ag ?? 0}</div></div>${teamBar(U.away, "big")}
       <div class="fcomp muted">${leagueLogo(me.comp_id)}${esc(me.comp)}${esc(stageTxt(me))}</div><div class="fevents" id="lv-fev"></div></div>
     <table class="fstats" id="lv-stats"></table></div>
   <div id="lv-panel"></div>
   <div class="card games">${LV.groups.map(g => `<div class="ghead">${leagueLogo(g.comp)}${esc(g.name)}${g.stage ? ` <span class="gstage">– ${esc(g.stage)}</span>` : ""}</div>${g.games.map(x => `
     <div class="grow ${x.user ? "mine" : ""}" id="g${x.i}" data-game="${x.i}" title="${x.user ? "" : "click to see this match"}"><span class="gst muted">${esc(x.stadium)}${x.crowd ? " | " + x.crowd.toLocaleString("en") : ""}</span>
       ${teamBar(x.home)}<span class="gsbox">${x.first ? `<span class="firstleg" title="${esc(x.first_txt || "")}">1st leg ${x.first[0]}–${x.first[1]}</span>` : ""}<span class="gs" id="gh${x.i}">${x.hg}</span><span class="gs" id="ga${x.i}">${x.ag}</span></span>${teamBar(x.away)}
       <span class="gev" id="ge${x.i}">${x.last ? evText(x.last) : ""}</span></div>`).join("")}`).join("")}</div></div>`;
  $("#lv-play").onclick = () => LIVE_TIMER ? pause() : play();
  view.querySelectorAll(".spd").forEach(b => b.onclick = () => { LIVE_SPEED = +b.dataset.s; view.querySelectorAll(".spd").forEach(x => x.classList.toggle("on", x === b)); if (LIVE_TIMER) { pause(); play(); } });
  $("#lv-changes").onclick = () => { PANEL ? closePanel() : openPanel(); };
  $("#lv-asst").onchange = async e => { await api("/api/live/assistant", { on: e.target.checked }); };
  $("#lv-finish").onclick = finishLive;
  $("#lv-sound").onclick = sndToggle;
  sndStart(); SND.phase = LV.phase;
  PEN_PICK = PEN_SHOW = false; PEN_Q = []; PEN_HIDE = new Set(); HELD_ROW = null;     // a fresh page: no kick under way on it
  view.querySelectorAll(".grow[data-game]").forEach(r => r.onclick = () => {
    if (r.classList.contains("mine")) window.scrollTo({ top: 0, behavior: "smooth" }); else openWatch(+r.dataset.game); });
  updateLive(LV);
  P2D.mount();                                    // the 2D pitch (match2d/live2d.js)
  if (PANEL) drawPanel();
}
// writes only what is new: every minute brings the whole day's matches, and most have nothing to tell
function fill(el, html) { if (el._was !== html) el.innerHTML = el._was = html; }
// one row of the games list (the user's own row waits while a penalty of his match is being narrated)
function setGameRow(i, s) {
  const h = $("#gh" + i), a = $("#ga" + i); if (!h) return;
  if (+h.textContent !== s[0] || +a.textContent !== s[1]) { const row = $("#g" + i); row.classList.remove("flash"); void row.offsetWidth; row.classList.add("flash"); }
  if (h.textContent !== String(s[0])) h.textContent = s[0];
  if (a.textContent !== String(s[1])) a.textContent = s[1];
  fill($("#ge" + i), s[2] ? evText(s[2]) : "");
}
let HELD_ROW = null;          // [i, score] of the user's row, shown once the narrated kick is in
function updateLive(d) {
  if (!LV) return; // a tick may arrive after the manager left the match
  d = P2D.veil(d);                                // (what the 2D pitch has not shown yet stays untold)
  LV.minute = d.minute; if (d.phase) { LV.phase = d.phase; LV.progress = d.progress; LV.label = d.label; }
  if (d.match) LV.match = d.match;
  const me = LV.match, st = me.stats, sides = me.sides;
  const seen = SEEN_EVENTS, fresh = me.events.slice(seen); SEEN_EVENTS = me.events.length;
  fresh.forEach((e, k) => { if (isKick(e) && !P2D.on()) { PEN_Q.push(seen + k); PEN_HIDE.add(seen + k); } });
  for (const e of P2D.on() ? [] : fresh) {        // (the pitch makes its own) a kick's own sounds come with its narration
    if (e[2] === "red") sndPlay("whistle_long");
    if (e[2] === "goal" && !isKick(e)) sndPlay(e[1] === sides[me.mine].club.id ? "goal" : "boo");
  }
  const hold = PEN_HIDE.size > 0;                 // nothing may tell a kick's outcome before the narration does
  if (d.scores) d.scores.forEach((s, i) => {
    const row = $("#g" + i);
    if (hold && row && row.classList.contains("mine")) HELD_ROW = [i, s]; else setGameRow(i, s);
  });
  $("#lv-min").textContent = clockTxt(LV); $("#lv-half").textContent = PHASE_TXT[LV.phase] || "";
  $("#lv-prog").style.transform = `scaleX(${LV.progress || 0})`;
  const shown = sides.map(x => x.goals - [...PEN_HIDE].filter(k => me.events[k][2] === "goal" && me.events[k][1] === x.club.id).reduce((n, k) => n + (me.events[k][8] || 1), 0));
  $("#lv-fscore").textContent = `${shown[0]} × ${shown[1]}`;
  if (!hold && HELD_ROW) { setGameRow(...HELD_ROW); HELD_ROW = null; }
  if (!hold) fill($("#lv-stats"), [["possession", st.possession + "%", (100 - st.possession) + "%"], ["shots", st.shots[0], st.shots[1]],
    ["on target", st.on_target[0], st.on_target[1]], ["corners", (st.corners || [0, 0])[0], (st.corners || [0, 0])[1]],
    ["fouls", (st.fouls || [0, 0])[0], (st.fouls || [0, 0])[1]], ["xG", st.xg[0], st.xg[1]]]
    .map(([n, a, b]) => `<tr><td class="num">${a}</td><td class="muted">${n}</td><td>${b}</td></tr>`).join(""));
  const home = sides[0].club.id;
  fill($("#lv-fev"), me.events.filter((e, k) => (e[2] !== "sub" && e[2] !== "injury" || e[1] === sides[me.mine].club.id) && !PEN_HIDE.has(k)).slice(-6)
    .map(e => `<div class="${e[1] === home ? "h" : "a"}">${evText(e, true)}${e[2] === "sub" ? ` ${ic("sub")} <span data-raw>${esc(e[4])}</span>` : ""}</div>`).join(""));
  $("#lv-changes").textContent = `Changes · ${subsTxt(sides[me.mine])}`;
  if (LV.phase === "FT") {
    pause(); $("#lv-play").disabled = true;
    const so = me.shootout || {};
    if (hold) $("#lv-finish").hidden = true;       // the last kick is still being narrated
    else if (so.needed && !so.done) { $("#lv-finish").hidden = true; if (!SHOOTOUT) openShootout(); }
    else $("#lv-finish").hidden = false;
  }
  sndPhase(LV.phase, hold);
  LV.pen = d.pen !== undefined ? d.pen : LV.pen;
  if (PEN_Q.length && !PEN_SHOW) penNarrate();
  if (LV.pen && !PEN_PICK && !PEN_SHOW) openPenalty();
  LV.call = d.call !== undefined ? d.call : LV.call;
  if (LV.call && !PEN_PICK && !PEN_SHOW) openCall();
  // stop for the user: something happened to his side (injury, red or blue card)
  if (fresh.some(e => e[1] === sides[me.mine].club.id && (e[2] === "injury" || e[2] === "red" || e[2] === "blue")) && LV.phase !== "FT" && !LV.assistant_subs) { pause(); openPanel(); }
  if (PANEL) drawPanel();
}
function play() {
  if (LIVE_TIMER || LV.phase === "FT" || LV.pen || LV.call || PEN_SHOW) return;
  if ((LV.phase === "HT" || LV.phase === "ETB") && PANEL) closePanel();
  $("#lv-play").innerHTML = ic("pause");
  if (P2D.on()) { LIVE_TIMER = "2d"; P2D.go(); return; }
  let busyTick = false;
  LIVE_TIMER = setInterval(async () => {
    if (busyTick) return; busyTick = true;
    try {
      const d = await api("/api/live/tick", WATCH != null ? { minutes: 1, watch: WATCH } : { minutes: 1 });
      updateLive(d);
      if (d.watch && WATCH === d.watch.i) drawWatch(d.watch);
      if (d.pen || d.call) pause();
      else if (d.phase === "HT" || d.phase === "ETB" || d.phase === "FT") { pause(); if (d.phase !== "FT" && !PEN_SHOW) openPanel(); }
    } finally { busyTick = false; }
  }, SPEEDS[LIVE_SPEED]);
}
function pause() { clearInterval(LIVE_TIMER); LIVE_TIMER = null; P2D.still(); const b = $("#lv-play"); if (b) b.innerHTML = ic("play"); }
function openPanel() { pause(); PANEL = true; PANEL_SIDE = "mine"; drawPanel(); $("#lv-panel").scrollIntoView({ behavior: "smooth", block: "start" }); }
function closePanel() { PANEL = false; SHOOTOUT = null; $("#lv-panel").innerHTML = ""; }
// space bar: the changes panel (and back to the game)
document.addEventListener("keydown", ev => {
  if (ev.code !== "Space" || !document.body.classList.contains("inlive") || !LV || SHOOTOUT || PEN_PICK || PEN_SHOW) return;
  if (ev.target.closest && ev.target.closest("input,select,textarea")) return;
  ev.preventDefault();
  if (PANEL) { closePanel(); if (LV.phase !== "FT") play(); } else openPanel();
}, true);

// the changes panel: tabs on top (the user's side by default, the opponent's line-up and tactics on a click)
let PANEL_SIDE = "mine";
function benchHtml(side, mine) {
  return `<div class="benchcol b2"><div class="benchlbl">Bench</div>${side.bench.map((p, j) => token(p, side.club.kit,
    { attrs: mine ? `data-key="bn:${j}" ${p.used ? "" : 'draggable="true"'}` : "", w: 26 })).join("")}</div>`;
}
function sidePos(side) { return side.pos ? side.on.map(p => side.pos[p.id] ? { x: side.pos[p.id][0], y: side.pos[p.id][1] } : null) : null; }
function offLine(side) {
  const bin = side.bin || [];
  return bin.map(p => `<p class="small">${ic(p.red ? "red" : "blue")} <span data-raw>${esc(p.short || p.name)}</span> <span>${p.red ? (p.left === 1 ? "a replacement in 1 minute" : `a replacement in ${p.left} minutes`) : p.left === 1 ? "back in 1 minute" : `back in ${p.left} minutes`}</span></p>`).join("") + (side.off && side.off.length ? `<p class="muted small">Off: ${side.off.map(p => esc(p.short || p.name) + (p.red ? " (red)" : p.hurt ? " (injured)" : "")).join(", ")}</p>` : "");
}
function drawPanel() {
  const me = LV.match, i = me.mine, s = me.sides[i], o = me.sides[1 - i];
  const opp = PANEL_SIDE === "opp";
  const tab = (x, which) => `<button class="pn-tab ${(which === "opp") === opp ? "on" : ""}" data-side="${which}">${x.club.badge ? `<img src="${x.club.badge}" alt="">` : x.club.flag ? `${flagImg(x.club.flag)} ` : ""}${esc(x.club.name)}</button>`;
  const tabs = `<div class="pn-tabs">${tab(s, "mine")}${tab(o, "opp")}</div>`;
  const styleOf = id => (OPT && OPT.styles || []).find(x => x.id === id);
  let body;
  if (!opp) {
    body = `<div class="mycol"><div class="row" style="justify-content:space-between"><b>${esc(s.club.name)}</b><span class="muted">${subsLong(s)}</span></div>
      <div class="pitchwrap">${pitchHtml(s.on, s.on.map(p => p.role), s.formation, s.club.kit, "on", { w: 30, pos: sidePos(s) })}${benchHtml(s, true)}</div>
      <div class="row" style="margin-top:8px"><label>Formation <select id="pn-form">${(OPT ? OPT.formations : [s.formation]).map(f => `<option ${f === s.formation ? "selected" : ""}>${f}</option>`).join("")}</select></label>
        <label>Style <select id="pn-style">${(OPT ? OPT.styles : []).map(x => `<option value="${x.id}" ${x.id === s.style ? "selected" : ""}>${esc(x.en)}</option>`).join("")}</select></label></div>
      ${markSlider(s.marking)}
      <p><button id="pn-board">Tactics board…</button>${s.challenge != null ? ` <span class="chip ${s.challenge ? "ok" : ""}">${s.challenge ? "1 challenge left this half" : "no challenge left this half"}</span>` : ""}</p>
      ${s.on.filter(p => p.hurt).map(p => `<p class="warnline">${ic("injury")} ${esc(p.name)} is injured and can barely play: bring someone on for him.</p>`).join("")}
      ${offLine(s)}
      <p class="muted" id="pn-msg">Drag a bench shirt onto a player to bring him on${s.rolling ? " (as often as you like, and a player who came off may go back on; he gets his legs back on the bench)" : ""}; drag two players on the pitch to swap their places. Space bar: back to the game.</p></div>`;
  } else {
    const st = styleOf(o.style);
    body = `<div class="oppcol"><div class="row" style="justify-content:space-between"><b>${esc(o.club.name)}</b><span class="muted">${subsLong(o)}</span></div>
      <div class="pitchwrap">${pitchHtml(o.on, o.on.map(p => p.role), o.formation, o.club.kit, "opp", { w: 30, drag: false, pos: sidePos(o) })}${benchHtml(o, false)}</div>
      <div class="opptac"><div><span class="muted">Formation</span> <b>${esc(o.formation)}</b></div>
        <div><span class="muted">Style</span> <b>${esc(st ? st.en : o.style)}</b>${st ? `<div class="muted small">${esc(st.desc)}</div>` : ""}</div></div>
      ${offLine(o)}</div>`;
  }
  const midCol = `<div class="htmid">${firstLeg(me.first, me.first_txt)}<div class="fscore">${me.sides[0].goals} × ${me.sides[1].goals}</div>
      <div class="muted small">${esc(me.sides[0].club.name)} – ${esc(me.sides[1].club.name)}</div>
      <div class="evlist">${me.events.filter(e => e[2] !== "sub" || e[1] === me.sides[me.mine].club.id).map(e => `<div>${evText(e, true)}${e[2] === "sub" ? ` ${ic("sub")} <span data-raw>${esc(e[4])}</span>` : ""} <span class="muted">${e[1] === me.sides[0].club.id ? esc(me.sides[0].club.name) : esc(me.sides[1].club.name)}</span></div>`).join("") || '<span class="muted">No events yet.</span>'}</div>
      <p><button class="primary" id="pn-back">Back to the game ▸</button></p></div>`;
  $("#lv-panel").innerHTML = `<div class="card ht">${tabs}<div class="htgrid tabbed">${body}${midCol}</div></div>`;
  $("#lv-panel").querySelectorAll(".pn-tab").forEach(b => b.onclick = () => { PANEL_SIDE = b.dataset.side; drawPanel(); });
  $("#pn-back").onclick = () => { closePanel(); play(); };
  if (opp) return;
  wireMoves($("#lv-panel .htgrid > .mycol"), liveMove);
  wireGrass($("#lv-panel .mycol .pitch"), "on", livePlace, (j, x, y) => { const s = LV.match.sides[LV.match.mine], p = s.on[j]; return !p || p.role === "GK" ? "" : roleAt(x, y, p.role === "CF" ? "CF" : "ST"); });
  $("#pn-board").onclick = () => boardLive();
  $("#pn-form").onchange = async e => { const d = await api("/api/live/tactic", { formation: e.target.value }); updateLive(d); };
  wireMarking($("#lv-panel .mycol"), async v => { const d = await api("/api/live/tactic", { marking: v }); updateLive(d); });
  $("#pn-style").onchange = async e => { const d = await api("/api/live/tactic", { style: e.target.value }); updateLive(d); };
}
async function livePlace(j, x, y) {
  const me = LV.match, s = me.sides[me.mine];
  const roles = s.on.map(p => p.role);
  const base = slotPositions(s.formation, roles);
  const pos = {};
  s.on.forEach((p, k) => { pos[p.id] = s.pos && s.pos[p.id] ? s.pos[p.id] : [base[k].x, base[k].y]; });
  const moved = s.on[j]; if (!moved) return;
  pos[moved.id] = [Math.round(x * 10) / 10, Math.round(y * 10) / 10];
  const newRoles = {};
  s.on.forEach(p => { newRoles[p.id] = p.role; });
  if (moved.role !== "GK") newRoles[moved.id] = roleAt(x, y, moved.role === "CF" ? "CF" : "ST");
  const formation = formationName(s.on.filter(p => newRoles[p.id] !== "GK").map(p => ({ x: pos[p.id][0], y: pos[p.id][1] })));
  const d = await api("/api/live/roles", { roles: newRoles, pos, formation });
  updateLive(d);
  const m = $("#pn-msg"); if (m) m.textContent = `${moved.short} now plays ${newRoles[moved.id]} · formation ${formation}.`;
}
async function liveMove(src, dst) {
  const me = LV.match, s = me.sides[me.mine];
  const pick = k => { const [w, j] = k.split(":"); return w === "on" ? ["on", s.on[+j]] : ["bn", s.bench[+j]]; };
  const [wa, a] = pick(src), [wb, b] = pick(dst);
  if (!a || !b) return;
  let d;
  if (wa === "on" && wb === "on") d = await api("/api/live/swap", { a: a.id, b: b.id });
  else if (wa === "bn" && wb === "on") d = await api("/api/live/sub", { out: b.id, in: a.id });
  else if (wa === "on" && wb === "bn") d = await api("/api/live/sub", { out: a.id, in: b.id });
  else return;
  updateLive(d);
  if (d.msg) { const m = $("#pn-msg"); if (m) m.textContent = d.msg; }
}
// ------------------------------------------------------------------------------------------ penalties in play
// A penalty for the user's side, or a shootout (Freestyle, the other side's 10th foul), stops the match: he picks who
// takes it (as in Brasfoot). Then every penalty and shootout of his match is narrated, one after the other, the score
// waiting for the kick.
let PEN_PICK = false, PEN_SHOW = false, PEN_Q = [], PEN_HIDE = new Set();   // kicks (their places in the match's events)
const isKick = e => e[2] === "penmiss" || e[2] === "somiss" || (e[2] === "goal" && (e[5] === "P" || e[5] === "SO"));   // to narrate; not told yet
const penBox = () => $("#lv-pen") || ($(".featured").insertAdjacentHTML("afterend", '<div id="lv-pen"></div>'), $("#lv-pen"));
let PEN_WHISTLED = false;     // the whistle for this kick was heard when the user was asked for its taker
function openPenalty() {
  if (!PEN_PICK) { if (!P2D.on()) sndPlay("whistle"); PEN_WHISTLED = true; }
  pause(); PEN_PICK = true;
  const pen = LV.pen, so = pen.kind === "so", me = LV.match, s = me.sides[me.mine];
  const box = penBox();
  box.innerHTML = `<div class="card penpick"><h3>${so ? ic("clock") : ic("ball")} ${so ? "Shootout" : "Penalty"} for ${esc(s.club.name)}! <span class="muted">${esc(pen.label)}'</span></h3>
    <p class="muted">${so ? `<span>${pen.why === "pen" ? "A penalty, by the rules of this match: a run at the keeper from 35 yards, five seconds to score." : `Their ${pen.limit || 10}th foul of the half: a run at the keeper from 35 yards, five seconds to score.`}</span> ` : ""}<span>Who takes it?</span> ${pen.keeper ? `${esc(pen.keeper)} is in goal.` : ""}</p>
    <div class="so-pool">${pen.on.map(p => `<button class="so-p ${p.id === pen.usual ? "on" : ""}" data-id="${esc(p.id)}">${p.num ?? ""} ${esc(p.short)} <span class="muted">${p.role} · ${so ? "shootout" : "pen"} ${p.skill ?? p.pen}${p.id === pen.usual ? " · usual taker" : ""}</span></button>`).join("")}</div></div>`;
  box.scrollIntoView({ behavior: "smooth", block: "center" });
  box.querySelectorAll(".so-p").forEach(b => b.onclick = async () => {
    box.querySelectorAll(".so-p").forEach(x => x.disabled = true);
    const d = await api("/api/live/penalty", { player: b.dataset.id });
    PEN_PICK = false; box.innerHTML = "";
    LV.resume = true;
    updateLive(d);
  });
}
// Freestyle: a decision against his side; each side may ask for the replay once a half
const CALL_TXT = { goal: "They score. The goal stands.", nogoal: "Your goal is disallowed.", pen: "Penalty to the other side.", nopen: "No penalty: the referee waves play on.",
  red: "A red card for one of your players." };
const CALL_SEEN = { clear: "a clear mistake.", wrong: "it looks like a mistake.", tight: "too close to say.", right: "the referee looks right.", sure: "the referee is right." };
function openCall() {
  const c = LV.call, box = penBox();
  if (box.querySelector(".callbox")) return;
  pause(); sndPlay("whistle");
  box.innerHTML = `<div class="card penpick callbox"><h3>${ic("target")} Challenge the call? <span class="muted">${esc(c.label)}'</span></h3>
    <p><b>${c.kind === "tenth" ? `The ${c.limit || 10}th foul of the half: a shootout for the other side.` : CALL_TXT[c.kind] || ""}</b> ${c.name ? `<span data-raw>${esc(c.name)}</span>` : ""}</p>
    <p class="muted">The bench has seen the replay: <span>${CALL_SEEN[c.hint] || ""}</span></p>
    <div class="row"><button class="primary" data-ch="1">Challenge</button><button data-ch="0">Accept the call</button>${hint("One challenge a half. If the replay proves you right, the call is changed. Right or wrong, the next one comes only in the next half.")}</div></div>`;
  const near = () => { const r = box.getBoundingClientRect(); if (box.innerHTML && (r.top < 0 || r.bottom > innerHeight)) box.scrollIntoView({ behavior: "smooth", block: "center" }); };
  near(); setTimeout(near, 900);                  // (again: the pitch above may still be growing)
  box.querySelectorAll("[data-ch]").forEach(b => b.onclick = async () => {
    box.querySelectorAll("button").forEach(x => x.disabled = true);
    const yes = b.dataset.ch === "1", n = LV.match.events.length;
    const d = await api("/api/live/challenge", { challenge: yes });
    LV.call = null; box.innerHTML = "";
    if (yes) { const e = d.match.events.slice(n).find(x => x[2] === "challenge") || [...d.match.events].reverse().find(x => x[2] === "challenge");
      if (e) toast(e[5] === "won" ? "The replay proves you right: the call is changed." : "The call stands. No more challenges this half."); }
    updateLive(d);
    if (!LV.pen && !LV.call && !PANEL) play();
  });
}
const pick = a => a[Math.floor(Math.random() * a.length)];
// a kick in words: {lines, end, goal, name}
function kickTxt(e) {
  const { PEN_TXT, SO_TXT } = KICKS[I18N.lang];
  const goal = e[2] === "goal", so = e[2] === "somiss" || e[5] === "SO";
  if (!so) return { lines: [PEN_TXT.start, PEN_TXT.run], end: PEN_TXT[goal ? "goal" : PEN_TXT[e[4]] ? e[4] : "wide"], goal, name: KICKS[I18N.lang].pen };
  let how = (goal ? e[7] : e[4]) || "";
  if (!how.includes("_")) how = how === "time" ? "run_time" : `box_${goal ? "goal" : how || "wide"}`;       // (a match from before)
  const [way, end] = how.split("_");
  return { lines: [SO_TXT.start, SO_TXT.run, SO_TXT[way === "run" ? "run_" : way]], end: SO_TXT[how] || SO_TXT[end], goal, name: "shootout" };
}
async function penNarrate() {
  const wait = ms => new Promise(r => setTimeout(r, ms)), was = !!(LIVE_TIMER || LV.resume);
  LV.resume = false; pause(); PEN_SHOW = true;
  const live = view.firstElementChild, gone = () => !live.isConnected;     // the page was left or drawn anew meanwhile
  const box = penBox();
  while (PEN_Q.length) {
    const k = PEN_Q.shift(), me = LV.match, e = me.events[k], x = kickTxt(e);
    const side = e[1] === me.sides[0].club.id ? 0 : 1;
    const keeper = (me.sides[1 - side].on.find(p => p.role === "GK") || {}).name || KICKS[I18N.lang].keeper;
    const she = [I18N.her(e[3]), I18N.her(keeper)];
    const say = a => { const t = kickHer(pick(a), ...she).replaceAll("{n}", e[3]).replaceAll("{k}", keeper); return esc(t); };
    box.innerHTML = `<div class="card pennarr ${side === me.mine ? "mine" : "opp"}"><div class="muted">${esc(me.sides[side].club.name)} · ${x.name} · ${esc(e[0])}'</div><div class="pentext" data-raw></div></div>`;
    if (!PEN_WHISTLED) sndPlay("whistle");
    PEN_WHISTLED = false;
    const t = box.querySelector(".pentext");
    for (const l of x.lines) { t.insertAdjacentHTML("beforeend", (t.innerHTML ? " " : "") + say(l)); await wait(1400); if (gone()) return; }
    t.insertAdjacentHTML("beforeend", ` <b class="pen-${x.goal ? "goal" : "miss"}">${say(x.end)}</b>`);
    if (x.goal) sndPlay(side === me.mine ? "goal" : "boo");
    PEN_HIDE.delete(k); updateLive({});       // the score, the event list, the stats and the games list, now that the kick is in
    await wait(2200); if (gone()) return;
  }
  box.innerHTML = ""; PEN_SHOW = false;
  if (LV.pen) { openPenalty(); return; }      // another one, awarded in the same minute
  if (LV.phase === "HT" || LV.phase === "ETB") openPanel(); else if (was && LV.phase !== "FT") play();
}

// ------------------------------------------------------------------------------------------ penalty shoot-out
let SHOOTOUT = null;
function openShootout() {
  pause();
  const so = LV.match.shootout;
  SHOOTOUT = { order: so.on.filter(p => p.pos !== "GK").slice(0, 5).map(p => p.id) };
  drawShootout();
  $("#lv-panel").scrollIntoView({ behavior: "smooth", block: "start" });
}
function drawShootout() {
  const so = LV.match.shootout, me = LV.match, mine = so.mine;
  const pick = SHOOTOUT.order;
  $("#lv-panel").innerHTML = `<div class="card shootout"><h3>${so.run ? "Shootout from 35 yards" : "Penalty shoot-out"}</h3>
    <p class="muted"><span>${so.league ? "It ended level." : "Level on aggregate."}</span> <span>${so.run ? "Choose who runs at the keeper, in order." : "Choose your kickers in order."}</span>${hint("Click players to add or remove them (five, then sudden death in the same order). The rest kick after them, the keeper last.")}</p>
    <div class="so-grid"><ol class="so-order">${pick.map(id => { const p = so.on.find(x => x.id === id); return `<li data-id="${esc(id)}">${esc(p.name)} <span class="muted">${so.run ? "shootout" : "pen"} ${p.pen}</span></li>`; }).join("")}</ol>
    <div class="so-pool">${so.on.map(p => `<button aria-pressed="${pick.includes(p.id)}" class="so-p ${pick.includes(p.id) ? "on" : ""}" data-id="${esc(p.id)}">${p.num ?? ""} ${esc(p.short)} <span class="muted">${p.pos} · ${so.run ? "shootout" : "pen"} ${p.pen}</span></button>`).join("")}</div></div>
    <p><button class="primary" id="so-go" ${pick.length ? "" : "disabled"}>${so.run ? "Start the shootout ▸" : "Take the penalties ▸"}</button></p><div id="so-kicks"></div></div>`;
  view.querySelectorAll(".so-p").forEach(b => b.onclick = () => {
    const id = b.dataset.id, k = pick.indexOf(id);
    if (k >= 0) pick.splice(k, 1); else pick.push(id);
    drawShootout();
  });
  $("#so-go").onclick = async () => {
    const d = await api("/api/live/shootout", { order: pick });
    updateLive(d);
    const so2 = LV.match.shootout, kicks = so2.kicks || [];
    $("#so-go").disabled = true; view.querySelectorAll(".so-p").forEach(b => b.disabled = true);
    const box = $("#so-kicks"), sc = [0, 0], names = [me.sides[0].club.name, me.sides[1].club.name];
    box.closest(".shootout").classList.add("so-playing");
    box.innerHTML = `<div class="so-board"><span data-raw>${esc(names[0])}</span><strong>0–0</strong><span data-raw>${esc(names[1])}</span></div><div class="so-log" aria-live="polite"></div>`;
    box.scrollIntoView({ block: "nearest" });
    for (let j = 0; j < kicks.length; j++) {
      if (P2D.on()) await P2D.kick(...kicks[j]);
      else {
        await new Promise(r => setTimeout(r, 750));
        sndPlay("whistle");
        await new Promise(r => setTimeout(r, 900));
      }
      if (!box.isConnected) { SHOOTOUT = null; return; }        // he went on without waiting for the rest
      const [side, who, ok] = kicks[j]; if (ok) { sc[side]++; sndPlay(side === mine ? "goal" : "boo"); }
      box.querySelector("strong").textContent = sc.join("–");
      const log = box.querySelector(".so-log");
      log.insertAdjacentHTML("beforeend", `<div class="so-k ${ok ? "scored" : "missed"} ${side === mine ? "mine" : ""}">${ok ? ic("ball") : ic("miss")} <span data-raw>${esc(who)}</span> <span class="muted">${esc(names[side])}</span> <b>${sc[0]}–${sc[1]}</b></div>`);
      log.scrollTop = log.scrollHeight;
    }
    const won = so2.result[mine] > so2.result[1 - mine];
    box.querySelector(".so-board").insertAdjacentHTML("afterend", `<p class="so-result ${won ? "good" : "warnline"}"><b>${so2.league ? (won ? "You win the shootout!" : "You lose the shootout.") : so2.run ? (won ? "Through after the shootout!" : "Out after the shootout.") : won ? "Through on penalties!" : "Out on penalties."}</b> ${so2.result[0]}–${so2.result[1]}</p>`);
    SHOOTOUT = null; $("#lv-finish").hidden = false;
  };
}

async function finishLive() {
  pause(); closeWatch();
  const r = await busy("Recording the results…", () => api("/api/live/finish", {}));
  if (r && r.msg) toast(r.msg);
  document.body.classList.remove("inlive");
  LV = null; PANEL = false;
  await refresh();
  if (r && r.match && !S.unemployed) showMatch(r.match);
}

// ------------------------------------------------------------------------------------------ player card
const SUB_GROUPS = [
  ["Attacking", ["attacking_crossing", "attacking_finishing", "attacking_heading_accuracy", "attacking_short_passing", "attacking_volleys"]],
  ["Skill", ["skill_dribbling", "skill_curve", "skill_fk_accuracy", "skill_long_passing", "skill_ball_control"]],
  ["Movement", ["movement_acceleration", "movement_sprint_speed", "movement_agility", "movement_reactions", "movement_balance"]],
  ["Power", ["power_shot_power", "power_jumping", "power_stamina", "power_strength", "power_long_shots"]],
  ["Mentality", ["mentality_aggression", "mentality_interceptions", "mentality_positioning", "mentality_vision", "mentality_penalties", "mentality_composure"]],
  ["Defending", ["defending_awareness", "defending_standing_tackle", "defending_sliding_tackle"]],
  ["Goalkeeping", ["goalkeeping_diving", "goalkeeping_handling", "goalkeeping_kicking", "goalkeeping_positioning", "goalkeeping_reflexes"]],
];
const SUB_LABEL = { attacking_heading_accuracy: "Heading accuracy", skill_fk_accuracy: "FK accuracy", defending_awareness: "Def. awareness" };
const subLabel = k => SUB_LABEL[k] || k.split("_").slice(1).join(" ").replace(/^./, c => c.toUpperCase());
const attrClass = v => v >= 80 ? "a5" : v >= 70 ? "a4" : v >= 60 ? "a3" : v >= 50 ? "a2" : "a1";
const SRC_NOTE = { ea: "EA SPORTS FC 27 attributes", efootball: "estimated from the player's eFootball card", estimated: "estimated (no EA or eFootball card)", created: "created in the Club editor" };
let SQUAD_CACHE = null;
function shortName(n) {      // as on the shirt: the last name ('De la Cruz', 'Da Silva' keep their particle)
  const w = (n || "").split(" ");
  if (n.length <= 14 || w.length < 2) return n;
  const last = w[w.length - 1];
  return last.length <= 3 && w.length >= 3 ? w.slice(-2).join(" ") : (w.length >= 3 && /^(de|da|do|dos|das|van|von|del|di)$/i.test(w[w.length - 2]) ? w.slice(-2).join(" ") : last);
}

async function openCard(id, tab) {
  if (!SQUAD_CACHE || !SQUAD_CACHE.some(p => p.id === id)) SQUAD_CACHE = await api("/api/squad");
  // a player of another club: his own card, with his club's crest and shirt
  const p = SQUAD_CACHE.find(x => x.id === id) || await api("/api/player?id=" + encodeURIComponent(id));
  if (p.face?.startsWith("/portrait/") && typeof portrait === "function") p.face = await portrait(p.face);
  if (!p || !p.ea || !p.ea.sub) return;
  const badge = p.club ? p.club.badge : (S && S.club ? S.club.badge : null);
  const kitHome = p.club ? p.club.kit : (S && S.club && S.club.kits ? S.club.kits.home : null);
  const e = p.ea, r = Math.round(p.rating);
  const tier = r >= 75 ? "gold" : r >= 65 ? "silver" : "bronze";
  const stars = n => "★".repeat(n) + `<span class="off">${"★".repeat(5 - n)}</span>`;
  const keys = ["pace", "shooting", "passing", "dribbling", "defending", "physicality"];
  const groups = p.pos === "GK" ? [SUB_GROUPS[6], ...SUB_GROUPS.slice(0, 6)] : SUB_GROUPS;
  const ov = document.createElement("div");
  ov.className = "cardov";
  if (p.woman) ov.dataset.fem = "";
  ov.innerHTML = `<div class="pcard-wrap">
    <div class="fut ${tier}">
      <div class="fut-top"><div class="fut-r">${r}</div><div class="fut-p">${e.position}</div>
        ${badge ? `<img class="fut-b" src="${badge}" alt="">` : ""}</div>
      ${p.face ? `<img class="fut-face-img ${p.has_photo ? "photo" : "sil"}" src="${p.face}" alt="">`
        : `<div class="fut-shirt">${shirtSvg(kitHome ? kitHome : { shirt: "#2b2b2b", shirt2: "#555", sleeves: "#2b2b2b", trim: "#888", number: "#fff", pattern: "plain" }, p.num ?? "", { w: 92, gk: p.pos === "GK" })}</div>`}
      <div class="fut-n">${esc(shortName(p.name))}</div>
      <div class="fut-face">${keys.map((k, i) => `<div><b>${e.face[k]}</b> ${e.face_labels[i]}</div>`).join("")}</div>
    </div>
    <div class="pc-info">
      <button class="pc-x" title="close">×</button>
      <h2>${esc(p.name)}</h2>
      <div class="muted">${esc(p.nat || "")} · ${p.age ?? "?"} years${e.height_cm ? " · " + e.height_cm + " cm" : ""} · ${e.foot} foot</div>
      <div class="subtabs pc-tabs"><button data-pct="attributes" class="on">Attributes</button>${p.junior || p.retired ? "" : '<button data-pct="person">Person</button>'}<button data-pct="career">Career</button><button data-pct="titles">Titles & prizes</button></div>
      <div class="pc-page" data-page="person" hidden></div><div class="pc-page" data-page="career" hidden></div><div class="pc-page" data-page="titles" hidden></div>
      <div class="pc-page" data-page="attributes">
      <div class="pc-meta"><span>Positions <b>${[p.pos || e.position, ...(p.alts || e.alt_positions)].join(" · ")}</b></span>
        <span>Weak foot <b class="stars">${stars(e.weak_foot)}</b></span><span>Skill moves <b class="stars">${stars(e.skill_moves)}</b></span>
        <span>Potential <b>${p.potential}</b>${p.scout && !p.mine && !p.scout.known ? (p.scout.watching ? ' <span class="muted small">(being scouted)</span>'
          : ` <button class="linkbtn small" onclick="scoutWatch('${esc(p.id)}', this)">${p.scout.has_scouts ? "scout him" : "hire a scout to know"}</button>`) : ""}</span><span>Value <b>€${(p.value || 0).toLocaleString("en")}</b></span>${p.sharp != null ? `<span title="match sharpness: rises with minutes played, fades without them">Sharpness <b>${p.sharp}</b></span>` : ""}${p.injured ? `<span class="inj-line">${ic("injury")} Injured: <b>${esc(p.injury || "injury")}</b>, ${p.injured} days out</span>` : ""}${p.morale != null ? `<span title="morale moves with results and his own matches; it raises or lowers his value and wage demands">Morale <b>${esc(p.morale_txt)} (${p.morale})</b></span>` : ""}</div>
      ${p.mine ? `<div class="pc-pos small">Shirt number <button class="num-btn" id="pc-num" title="Change the shirt number">${p.num ?? "–"}</button> <span class="muted" id="pc-num-msg"></span></div>` : ""}
      ${p.mine && p.pos_overall ? `<div class="pc-pos small">Change position <select id="pc-pos">${Object.entries(p.pos_overall).map(([x, o]) =>
        `<option value="${x}" ${x === p.pos ? "selected" : ""}>${x} · ${Math.round(o)}</option>`).join("")}</select>
        <button class="small" id="pc-pos-go" disabled>Change position now</button> <span class="muted" id="pc-pos-msg">applies at once; the overall follows the new position</span></div>` : ""}
      ${p.career ? `<div class="muted small" style="margin:4px 0">${p.academy_graduate ? "Academy graduate · " : ""}Injuries in three seasons: <b>${p.career.injuries}</b> (${p.career.injury_days} days)
        · ${p.career.wish === "injuries" ? "<b>wants to retire (injuries)</b>" : p.career.wish === "age" ? "<b>wants to retire</b>" : "retires at about " + p.career.retire_age}${p.career.can_retire ? " · can be retired (Academy tab)" : ""}</div>` : ""}
      ${p.styles ? `<div class="pc-fit"><div class="pc-fit-h">Style fit <span class="muted small">rating points against a typical ${esc(p.pos)} of the same level${p.traits && p.traits.length ? " · " + p.traits.map(([t, z]) => (z > 0 ? "strong " : "weak ") + t).join(", ") : ""}</span></div>
        ${p.styles.map(s => `<span class="fitchip ${s.fit >= 2 ? "good" : s.fit <= -2 ? "bad" : ""} ${s.id === p.style_now ? "now" : ""}" title="${s.id === p.style_now ? "your current style" : ""}">${esc(s.en)} <b>${s.fit > 0 ? "+" : ""}${s.fit.toFixed(1)}</b></span>`).join("")}</div>` : ""}
      ${e.playstyles.length ? `<div class="pc-ps">${e.playstyles.map(s => `<span class="ps ${s.endsWith("+") ? "plus" : ""}">${esc(s)}</span>`).join("")}</div>` : ""}
      <div class="pc-groups">${groups.map(([g, ks]) => {
        const avg = Math.round(ks.reduce((a, k) => a + e.sub[k], 0) / ks.length);
        return `<div class="pc-g"><div class="pc-gh"><span>${g}</span><b class="${attrClass(avg)}">${avg}</b></div>
          ${ks.map(k => `<div class="pc-a"><span>${subLabel(k)}</span><b class="${attrClass(e.sub[k])}">${e.sub[k]}</b></div>`).join("")}</div>`;
      }).join("")}</div>
      <div class="pc-deal" id="pc-deal"></div>
      <p class="muted pc-src">${SRC_NOTE[e.source] || ""}</p></div></div></div>`;
  document.body.appendChild(ov);
  cardTabs(ov, id, tab);                 // his career and his titles (careers.js)
  if (typeof cardDeal === "function" && S && S.club) cardDeal(ov.querySelector("#pc-deal"), id);
  const nb = ov.querySelector("#pc-num");
  if (nb) nb.onclick = () => numberPicker(id, p.name, p.num, async r => {
    p.num = r.number; nb.textContent = r.number; ov.querySelector("#pc-num-msg").textContent = r.msg;
    await refresh();
  });
  const psel = ov.querySelector("#pc-pos");
  if (psel) {
    const go = ov.querySelector("#pc-pos-go");
    psel.onchange = () => { go.disabled = psel.value === p.pos; };
    go.onclick = async () => {
      const r = await api("/api/position", { pid: id, pos: psel.value });
      ov.querySelector("#pc-pos-msg").textContent = r.msg || "";
      if (r.ok) { SQUAD_CACHE = null; LU = null; ov.remove(); await refresh(); openCard(id); }
    };
  }
  const close = () => ov.remove();
  ov.onclick = ev => { if (ev.target === ov || ev.target.classList.contains("pc-x")) close(); };
  document.addEventListener("keydown", function esc_(ev) { if (ev.key === "Escape") { close(); document.removeEventListener("keydown", esc_); } });
}
// any element with data-card opens the card (double-click for shirts on the pitch, whose single click swaps)
document.addEventListener("click", ev => { const t = ev.target.closest("a[data-card]"); if (t) openCard(t.dataset.card, t.dataset.tab); });
document.addEventListener("dblclick", ev => { const t = ev.target.closest(".tok[data-card]"); if (t) openCard(t.dataset.card); });
// in the window of another match (nothing to swap there) one click is enough
document.addEventListener("click", ev => { const t = ev.target.closest("#watch .tok[data-card]"); if (t) { ev.stopPropagation(); openCard(t.dataset.card); } }, true);

// the squad list: sorted by any column (click a header; again to reverse), kept between visits
let LU_SORT = (() => { try { return JSON.parse(localStorage.getItem("brfut.luSort")) || { key: "pos", dir: 1 }; } catch (e) { return { key: "pos", dir: 1 }; } })();
function luSorted(list, onPitch, onBench) {
  const potNum = p => typeof p.potential === "number" ? p.potential : p.potential ? (+String(p.potential).split("–")[0] + +String(p.potential).split("–")[1]) / 2 : 0;
  const key = {
    pos: p => posIdx(p), name: p => p.name, rating: p => p.rating, potential: potNum, fit: p => p.fit || 0,
    energy: p => p.energy, sharp: p => p.sharp ?? 0, age: p => p.age ?? 99, value: p => p.value || 0,
    xi: p => onPitch.has(p.id) ? 0 : 1, bn: p => onBench.has(p.id) ? 0 : 1,
  }[LU_SORT.key] || (p => posIdx(p));
  const d = ["xi", "bn"].includes(LU_SORT.key) ? 1 : LU_SORT.dir;
  return list.slice().sort((a, b) => { const x = key(a), y = key(b);
    const c = typeof x === "string" ? x.localeCompare(y) : x - y;
    return d * c || posIdx(a) - posIdx(b) || b.rating - a.rating; });
}
// the transfer list from wherever a player row is: put him up for sale or loan, or take him off
function luListCell(p) {
  if (p.loan_in) return '<span class="muted small">on loan</span>';
  if (p.listed === "sale") return `<span class="chip gold" title="on the transfer list">sale ${money(p.list_price)}</span> <button class="linkbtn" data-unlist="${esc(p.id)}" title="take him off the list">${ic("close")}</button>`;
  if (p.listed === "loan") return `<span class="chip">loan</span> <button class="linkbtn" data-unlist="${esc(p.id)}" title="take him off the list">${ic("close")}</button>`;
  return `<button class="linkbtn" data-sell="${esc(p.id)}" data-v="${p.value || 0}" title="put him on the transfer list">Sell…</button> <button class="linkbtn" data-lend="${esc(p.id)}" title="make him available for loan">Loan</button>`;
}
function wireListCells(root, after) {
  const act = async body => { const r = await api("/api/list", body); toast(r.msg); updateMsgBadge(); await after(); };
  root.querySelectorAll(".lu-list [data-unlist]").forEach(b => b.onclick = e => { e.stopPropagation(); act({ pid: b.dataset.unlist, mode: "" }); });
  root.querySelectorAll(".lu-list [data-lend]").forEach(b => b.onclick = e => { e.stopPropagation(); act({ pid: b.dataset.lend, mode: "loan" }); });
  root.querySelectorAll(".lu-list [data-sell]").forEach(b => b.onclick = async e => { e.stopPropagation();
    const v = parseMoney(await prompt("Asking price (e.g. 30M or 750k). Clubs bid around his value; ask more and fewer will come.", money(+b.dataset.v).slice(1)));
    if (v) act({ pid: b.dataset.sell, mode: "sale", price: v }); });
}
