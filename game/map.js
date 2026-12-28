// The world map of the club picker: continent -> country (-> state, in Brazil) -> league -> city -> club.
//
// clubMap(el, onPick, opts) draws it in el; clubPicker (home.js) offers it next to the list. The borders come from
// /map/ (Natural Earth): world.json, coarse, for the world and the continents; c/<country>.json and s/<state>.json, fine,
// for the last zooms. The leagues and the towns of their clubs come from /api/map (fm/web/clubmap.py).
//
// All shapes share one flat map: x is the longitude, y Miller's latitude, both in degrees. Miller's map stretches the
// north and the south, so every view has a latitude (la) at which it is drawn in its true proportions.

const MP_CONTS = {        // name: the part of the world it shows [west, south, east, north], and the neighbours that also open from it
  "North America": { box: [-168, 14, -14, 79] }, "Central America": { box: [-93, 6.5, -58.8, 27.5] }, "South America": { box: [-82, -56, -34, 13] },
  "Europe": { box: [-25, 34, 46, 71.5], also: ["Turkey", "Georgia", "Armenia", "Azerbaijan", "Kazakhstan"] },
  "Africa": { box: [-19, -35.5, 52, 38] }, "Asia": { box: [26, -11, 147, 56], also: ["Cyprus", "Russia"] }, "Oceania": { box: [112, -48, 186, 4] } };
const MP_WORLD = [-170, -56, 190, 83.5];
const MP_FAST = matchMedia("(prefers-reduced-motion:reduce)");
let MP_DATA = null;                       // world.json, once
let MP_LAST = null;                       // where the Clubs tab was left

for (const [t, pt, es] of [["World map", "Mapa-múndi", "Mapamundi"], ["World", "Mundo", "Mundo"], ["Central America", "América Central", "América Central"], ["Oceania", "Oceania", "Oceanía"],
  ["Choose a continent", "Escolha um continente", "Elige un continente"], ["Choose a country", "Escolha um país", "Elige un país"], ["Choose a state", "Escolha um estado", "Elige un estado"],
  ["Choose a league", "Escolha uma liga", "Elige una liga"], ["Choose a city", "Escolha uma cidade", "Elige una ciudad"], ["Choose a club", "Escolha um clube", "Elige un club"],
  ["No league in the game", "Sem liga no jogo", "Sin liga en el juego"], ["{0#} clubs", "{0} clubes", "{0} clubes"], ["1 club", "1 clube", "1 club"],
  ["Zoom in", "Aproximar", "Acercar"], ["Zoom out", "Afastar", "Alejar"]]) I18N.add(t, { pt, es });

const mpY = la => -1.25 * Math.log(Math.tan(Math.PI / 4 + .4 * la * Math.PI / 180)) * 180 / Math.PI;
const mpSlug = n => n.normalize("NFKD").replace(/[^\x00-\x7f]/g, "").toLowerCase().replace(/[^a-z]+/g, "-").replace(/^-|-$/g, "");
const mpCount = n => n === 1 ? "1 club" : `${n} clubs`;

async function clubMap(el, onPick, opts = {}) {
  const q = (opts.fresh ? "&fresh=1" : "") + (opts.women ? "&women=1" : "") + ((opts.swaps || []).length ? "&swaps=" + encodeURIComponent(JSON.stringify(opts.swaps)) : "");
  el.innerHTML = '<div class="mp"><div class="mp-name"><b>Loading…</b></div></div>';
  const got = u => fetch(u).then(r => { if (!r.ok) throw new Error(u); return r.json(); });
  let L;
  try { [L, MP_DATA] = await Promise.all([api("/api/map?x=1" + q), MP_DATA || got("/map/world.json")]); }
  catch (e) { el.innerHTML = '<p class="muted">Could not open the map.</p>'; return; }
  if (!el.isConnected) return;
  const by = Object.fromEntries(L.map(x => [x.country, x])), C = Object.fromEntries(MP_DATA.countries.map(c => [c.n, c]));
  const cname = n => (I18N_DICT[I18N.lang] || {})[n] || C[n] && C[n][I18N.lang] || n;                 // (a country's name is translated here: as a word of the dictionary, "Jordan" would change players' names too)
  const inCont = (c, k) => c.c === k || c.c2 === k || (MP_CONTS[k].also || []).includes(c.n);

  // ------------------------------------------------------------------------- the page
  const path = (d, cls, attr = "") => `<path class="${cls}" d="${d}" ${attr}/>`;
  const conts = Object.keys(MP_CONTS).map(k => `<g data-c="${k}" role="button" aria-label="${k}" tabindex="0">` + MP_DATA.countries.map(c => c.c === k
    ? (c.d2 ? path(c.d, "half", `data-n="${esc(c.n)}"`) + path(c.b, "whole ct", `data-n="${esc(c.n)}"`) : c.d ? path(c.d, "ct", `data-n="${esc(c.n)}"`) : "")
    : c.c2 === k ? path(c.d2, "half", `data-n="${esc(c.n)}"`) : "").join("") + "</g>").join("");
  el.innerHTML = `<div class="mp"><svg class="mp-svg" aria-hidden="false"><g class="base lv0">${conts}${path(MP_DATA.l, "lake")}</g><g class="fine"></g></svg>
    <div class="mp-insets"></div><div class="mp-pins"></div><div class="mp-crumbs"></div><div class="mp-name" aria-live="polite"></div>
    <div class="mp-side"></div><div class="mp-foot"></div><div class="mp-zoom" hidden><button type="button" data-z="1.6" aria-label="Zoom in">+</button><button type="button" data-z=".625" aria-label="Zoom out">−</button></div><div class="mp-tip" hidden></div></div>`;
  const root = el.firstElementChild, $$ = s => root.querySelector(s), base = $$(".base"), fine = $$(".fine"), pinsBox = $$(".mp-pins"), tip = $$(".mp-tip");
  let W = root.clientWidth, H = root.clientHeight;
  const at = { cont: null, country: null, state: null, comp: null, city: null };
  let view = null, home = null, detail = null, pins = [], dots = [], job = 0, dataJob = 0;

  // ------------------------------------------------------------------------- the view: centre (x, y), scale s, latitude la
  const kx = la => Math.cos(la * Math.PI / 180), ky = la => Math.cos(.8 * la * Math.PI / 180);
  const fit = (b, la, pad) => {           // the view that shows b [x0, y0, x1, y1] in the map less its margins [top, right, bottom, left]
    const w = W - pad[1] - pad[3], h = H - pad[0] - pad[2], s = Math.min(w / ((b[2] - b[0]) * kx(la)), h / ((b[3] - b[1]) * ky(la)));
    return { s, la, x: (b[0] + b[2]) / 2 + (pad[1] - pad[3]) / 2 / (s * kx(la)), y: (b[1] + b[3]) / 2 + (pad[2] - pad[0]) / 2 / (s * ky(la)) };
  };
  const flat = b => [b[0], mpY(b[3]), b[2], mpY(b[1])], small = () => W < 640;
  const target = () => {
    if (!at.cont) return fit(flat(MP_WORLD), 0, [6, 6, 6, 6]);
    if (!at.country) { const b = MP_CONTS[at.cont].box; return fit(flat(b), (b[1] + b[3]) / 2, [small() ? 40 : 12, 12, 12, 12]); }
    return fit(detail.v, detail.la, small() ? [60, 84, 100, 10] : [74, 96, 24, 24]);
  };
  const put = v => {
    view = v; const sx = v.s * kx(v.la), sy = v.s * ky(v.la), tx = W / 2 - v.x * sx, ty = H / 2 - v.y * sy, m = g => `matrix(${sx * g} 0 0 ${sy * g} ${tx} ${ty})`;
    base.setAttribute("transform", m(MP_DATA.g)); if (detail) fine.setAttribute("transform", m(detail.g));
  };
  const scr = (x, y, v = view) => [W / 2 + (x - v.x) * v.s * kx(v.la), H / 2 + (y - v.y) * v.s * ky(v.la)];
  const move = (to, ms = 750) => new Promise(done => {
    const from = view, me = ++job;
    if (MP_FAST.matches || !from || document.hidden || !ms) { put(to); return done(true); }
    const t0 = performance.now(), a = 1 / from.s, b = 1 / to.s, near = Math.abs(a - b) < 1e-3 * a;
    const step = t => {
      if (me !== job || !root.isConnected) return done(false);
      const u = Math.min(1, Math.max(0, (t - t0) / ms)), e = u < .5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
      const s = Math.exp(Math.log(from.s) + (Math.log(to.s) - Math.log(from.s)) * e), k = near ? e : (a - 1 / s) / (a - b);      // straight towards the place, as it grows
      put(u === 1 ? to : { s, la: from.la + (to.la - from.la) * e, x: from.x + (to.x - from.x) * k, y: from.y + (to.y - from.y) * k });
      u < 1 ? requestAnimationFrame(step) : done(true);
    };
    requestAnimationFrame(step);
  });

  // ------------------------------------------------------------------------- the texts
  const uf = u => { const x = detail && (detail.u || detail.us || []).find(x => x[0] === u); return x ? x[1] : u; };
  const prompt_ = () => !at.cont ? "Choose a continent" : !at.country ? "Choose a country" : at.country === "Brazil" && !at.state ? "Choose a state" : !at.comp ? "Choose a league" : !at.city ? "Choose a city" : "Choose a club";
  const say = (title, sub, raw) => { const b = $$(".mp-name"); b.innerHTML = `<b ${raw ? "data-raw" : ""}>${esc(title)}</b>${sub ? `<span>${esc(sub)}</span>` : ""}`; };
  const league = () => (by[at.country] || { comps: [] }).comps.find(c => c.id === at.comp);
  const rest = () => at.comp ? say(league().name, prompt_()) : at.state ? say(uf(at.state), prompt_(), true) : at.country ? say(cname(at.country), prompt_(), true) : at.cont ? say(at.cont, prompt_()) : say(prompt_());
  const crumbs = () => {
    const c = [["World", {}]]; if (at.cont) c.push([at.cont, { cont: at.cont }]); if (at.country) c.push([cname(at.country), { cont: at.cont, country: at.country }, 1]);
    c.pop(); if (at.state) c.push([cname(at.country), { cont: at.cont, country: at.country }, 1]);
    const box = $$(".mp-crumbs");
    box.innerHTML = (at.cont ? c : []).map(([t, , raw], i) => `<button type="button" data-i="${i}">‹ <span ${raw ? "data-raw" : ""}>${esc(t)}</span></button>`).join("");
    box.querySelectorAll("button").forEach(b => b.onclick = () => go(c[+b.dataset.i][1]));
  };
  const showTip = (b, name, sub, raw, side) => {
    tip.innerHTML = `<span ${raw ? "data-raw" : ""}>${esc(name)}</span>${sub ? `<small>${esc(sub)}</small>` : ""}`; tip.hidden = false;
    const r = b.getBoundingClientRect(), o = root.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
    const x = side ? r.left - o.left - w - 8 : r.left - o.left + r.width / 2 - w / 2, y = side ? r.top - o.top + r.height / 2 - h / 2 : r.top - o.top - h - 6;
    tip.style.left = Math.max(4, Math.min(W - w - 4, x)) + "px"; tip.style.top = Math.max(4, Math.min(H - h - 4, y)) + "px";
  };
  const tips = (b, ...a) => { b.onpointerenter = e => { if (e.pointerType !== "touch") showTip(b, ...a); }; b.onfocus = () => showTip(b, ...a); b.onpointerleave = b.onblur = () => { tip.hidden = true; }; };

  // ------------------------------------------------------------------------- pointing at a place
  let hot = [];
  const heat = els => { hot.forEach(e => e.classList.remove("hot")); hot = els; hot.forEach(e => e.classList.add("hot")); };
  const MARK = "path,g[data-c],.mp-dot";
  const under = e => {                    // the shape under the pointer, or the nearest within 14 points: coasts and islands are hard to hit
    const at_ = e.target.closest(MARK); if (at_ || !e.clientX || e.target.closest("button") || at.country && at.country !== "Brazil" || at.state) return at_;
    for (const d of [5, 9, 14]) for (let a = 0; a < 8; a++) {
      const x = document.elementFromPoint(e.clientX + d * Math.cos(a * Math.PI / 4), e.clientY + d * Math.sin(a * Math.PI / 4)), m = x && root.contains(x) && x.closest(MARK); if (m) return m;
    }
    return null;
  };
  const spot = e => {                     // the place under the pointer: {go, title, sub, els}
    const t = under(e); if (!t || !root.contains(t)) return null;
    if (!at.cont) { const g = t.closest("g[data-c]"); return g && { els: [g], title: g.dataset.c, go: { cont: g.dataset.c } }; }
    if (!at.country) {
      const n = t.dataset.n, c = C[n]; if (!c || !inCont(c, at.cont)) return null;
      const els = [...base.querySelectorAll(".ct")].filter(p => p.dataset.n === n).concat(dots.filter(d => d.el.dataset.n === n).map(d => d.el));
      return { els, title: cname(n), raw: true, sub: by[n] ? null : "No league in the game", go: by[n] && { cont: at.cont, country: n } };
    }
    const u = t.dataset.u; if (!u || at.state) return null;
    const has = (by.Brazil.states || {})[u];
    return { els: [...fine.querySelectorAll("[data-u]")].filter(p => p.dataset.u === u).concat(dots.filter(d => d.el.dataset.u === u).map(d => d.el)), title: uf(u), raw: true, sub: has ? null : "No league in the game", go: has && { ...at, state: u } };
  };
  let dragged = false;
  const over = e => { if (e.pointerType === "touch") return; const s = spot(e); if (!s) { if (hot.length) { heat([]); rest(); } return; } if (hot[0] !== s.els[0]) { heat(s.els); say(s.title, s.sub, s.raw); } };
  root.addEventListener("pointermove", over); root.addEventListener("pointerleave", () => { if (hot.length) { heat([]); rest(); } });
  root.addEventListener("focusin", e => { if (e.target.matches("path,g[data-c],.mp-dot") && e.target.matches(":focus-visible")) over(e); });
  const press = e => { const s = spot(e); if (s && s.go) go(s.go); };
  root.addEventListener("click", e => { if (dragged) { dragged = false; return; } if (!e.target.closest("button:not(.mp-dot)")) press(e); });
  root.addEventListener("keydown", e => {
    if ((e.key === "Enter" || e.key === " ") && e.target.matches("path,g[data-c]")) { e.preventDefault(); press(e); }
    if (e.key === "Escape" && at.cont && !document.querySelector(".cardov,dialog[open]")) { e.stopPropagation(); if (at.city) return city(null); const b = [...root.querySelectorAll(".mp-crumbs button")].pop(); if (b) b.click(); }
  });

  // ------------------------------------------------------------------------- going to a place
  const clear = () => { pins = []; dots = []; pinsBox.innerHTML = ""; pinsBox.classList.remove("some"); $$(".mp-insets").innerHTML = ""; $$(".mp-side").innerHTML = ""; $$(".mp-foot").innerHTML = ""; tip.hidden = true; $$(".mp-zoom").hidden = true; heat([]); };
  async function go(to, still) {
    const me = ++dataJob, was = { ...at }; let next = null;
    if (to.country) {
      if (!C[to.country]) return go({}, still);
      try { next = to.country === was.country && (to.state || null) === was.state && detail || await got(to.state ? `/map/s/${to.state}.json` : `/map/c/${mpSlug(to.country)}.json`); }
      catch (e) { return toast("Could not open the map."); }
      if (me !== dataJob || !root.isConnected) return;
    }
    clear();
    Object.assign(at, { cont: to.cont || null, country: to.country || null, state: to.state || null, comp: null, city: null });
    base.setAttribute("class", "base " + (at.cont ? "lv1" : "lv0")); base.style.visibility = "";
    base.querySelectorAll("g[data-c]").forEach(g => { at.cont ? g.removeAttribute("tabindex") : g.setAttribute("tabindex", 0); });
    base.querySelectorAll(".ct").forEach(p => {
      const n = p.dataset.n, here = !!at.cont && (at.country ? n === at.country : inCont(C[n], at.cont)), on = here && !!by[n] && !at.country;
      p.classList.toggle("here", here); p.classList.toggle("on", on);
      on ? (p.setAttribute("tabindex", 0), p.setAttribute("role", "button"), p.setAttribute("aria-label", cname(n))) : (p.removeAttribute("tabindex"), p.removeAttribute("role"));
    });
    const inBrazil = was.country === "Brazil" && at.country === "Brazil" && next !== detail && detail;
    if (!inBrazil) { fine.classList.remove("in"); fine.innerHTML = ""; }
    else if (at.state) base.style.visibility = "hidden";
    const old = detail; detail = next; const to_ = target(); if (inBrazil) detail = old;       // (Brazil and its states: the shapes on the screen stay till the end)
    rest(); crumbs();
    if (!await move(to_, still ? 0 : 800)) return;
    detail = next;
    if (me !== dataJob) return;
    home = view;
    if (at.country) {
      fine.innerHTML = detail.s.map(([n, d]) => path(d, n === at.country && at.country !== "Brazil" ? "me" : "")).join("")
        + (detail.u || []).map(([u, n, d]) => { const on = (by.Brazil && by.Brazil.states || {})[u]; return path(d, on ? "on" : "", `data-u="${u}" ${on ? `tabindex="0" role="button" aria-label="${esc(n)}"` : ""}`); }).join("")
        + (detail.us || []).sort((a, b) => (a[0] === at.state) - (b[0] === at.state)).map(([u, , d]) => path(d, u === at.state ? "me" : "")).join("") + path(detail.l, "lake");
      put(view); fine.classList.add("in"); setTimeout(() => { if (me === dataJob && at.country) base.style.visibility = "hidden"; }, 200);
      if (at.country !== "Brazil" || at.state) { leagues(); $$(".mp-zoom").hidden = false; }
    }
    smallOnes();
    if (opts.keep) MP_LAST = { ...at };
  }
  // the places too small to point at: a dot over each
  function smallOnes() {
    dots = []; pinsBox.querySelectorAll(".mp-dot").forEach(d => d.remove());
    const list = at.cont && !at.country ? [...base.querySelectorAll(".ct.on")].map(p => [p, "n", MP_DATA.g]) : at.country === "Brazil" && !at.state ? [...fine.querySelectorAll("path.on")].map(p => [p, "u", detail.g]) : [];
    for (const [p, k, g] of list) {
      const b = p.getBBox(), w = b.width * g * view.s * kx(view.la), h = b.height * g * view.s * ky(view.la); if (Math.max(w, h) > 22) continue;
      const d = document.createElement("button"); d.type = "button"; d.className = "mp-dot"; d.dataset[k] = p.dataset[k]; d.setAttribute("aria-label", k === "n" ? cname(p.dataset.n) : uf(p.dataset.u)); d.setAttribute("data-raw", "");
      p.removeAttribute("tabindex"); pinsBox.appendChild(d); dots.push({ el: d, x: (b.x + b.width / 2) * g, y: (b.y + b.height / 2) * g });
    }
    place();
  }

  // ------------------------------------------------------------------------- leagues, cities, clubs
  function leagues() {
    const all = by[at.country] ? by[at.country].comps : [], here = at.state ? by.Brazil.states[at.state].map(x => ({ ...all.find(c => c.id === x.id), clubs: x.clubs })) : all;
    $$(".mp-side").innerHTML = `<div class="mp-leagues${here.length > 7 ? " two" : ""}" role="group" aria-label="Choose a league">${here.map(c => { const div = c.kind === "state" && +c.id.split("-").pop();
      return `<button type="button" class="mp-lg${LEAGUE_FILES[c.id] && !LEAGUE_LOGOS[c.id] ? " dk" : ""}" data-id="${esc(c.id)}" aria-pressed="false">${LEAGUE_FILES[c.id] ? `<img src="/league/${LEAGUE_FILES[c.id]}" alt="">` : flagImg(MP_FLAGS[at.country] || C[at.country].i)}${div > 1 && !c.badge ? `<i data-raw>${div}</i>` : ""}<em>${esc(c.name)}</em></button>`; }).join("")}</div>`;
    root.querySelectorAll(".mp-lg").forEach((b, i) => { tips(b, here[i].name, mpCount(here[i].clubs), false, true); b.onclick = () => choose(here[i].id); });
    if (here.length === 1) choose(here[0].id);
  }
  async function choose(id) {
    at.comp = id; at.city = null; const me = dataJob, key = id;
    root.querySelectorAll(".mp-lg").forEach(b => b.setAttribute("aria-pressed", b.dataset.id === id));
    $$(".mp-foot").innerHTML = ""; rest();
    const P = await api("/api/map?comp=" + encodeURIComponent(id) + (at.state ? "&state=" + at.state : "") + q);
    if (me !== dataJob || at.comp !== key || !root.isConnected) return;
    pinsBox.classList.remove("some"); $$(".mp-insets").innerHTML = "";
    const boxes = (detail.i || []).map(i => ({ ...i, pins: P.filter(p => p.lat != null && p.lon >= i.v[0] && p.lon <= i.v[2] && mpY(p.lat) >= i.v[1] && mpY(p.lat) <= i.v[3]) })).filter(i => i.pins.length);
    boxes.forEach((i, k) => {
      const d = document.createElement("div"); d.className = "mp-inset"; $$(".mp-insets").appendChild(d); const w = d.clientWidth, h = d.clientHeight; d.style.left = 92 + k * (w + 8) + "px";
      const s = Math.min((w - 12) / ((i.v[2] - i.v[0]) * kx(i.la)), (h - 26) / ((i.v[3] - i.v[1]) * ky(i.la))), sx = s * kx(i.la), sy = s * ky(i.la);
      i.to = p => [w / 2 + (p.lon - (i.v[0] + i.v[2]) / 2) * sx, h / 2 + 7 + (mpY(p.lat) - (i.v[1] + i.v[3]) / 2) * sy]; i.el = d;
      d.innerHTML = `<svg class="fine in" aria-hidden="true"><g transform="matrix(${sx * i.g} 0 0 ${sy * i.g} ${w / 2 - (i.v[0] + i.v[2]) / 2 * sx} ${h / 2 + 7 - (i.v[1] + i.v[3]) / 2 * sy})">${path(i.d, "me")}</g></svg><span data-raw>${esc(MP_ISLES[i.n] && MP_ISLES[i.n][I18N.lang] || cname(i.n))}</span>`;
    });
    pinsBox.querySelectorAll(".mp-pin").forEach(e => e.remove());
    pins = P.map((p, i) => {
      const b = document.createElement("button"), inset = boxes.find(x => x.pins.includes(p)); b.type = "button"; b.className = "mp-pin"; b.setAttribute("aria-label", p.city); b.setAttribute("data-raw", "");
      b.innerHTML = '<svg viewBox="0 0 22 28" aria-hidden="true"><path d="M11 27C11 27 2 16.5 2 10a9 9 0 0 1 18 0c0 6.5-9 17-9 17Z"/><circle cx="11" cy="10" r="3.4"/></svg>';
      tips(b, p.city, mpCount(p.clubs.length), true); b.onclick = () => city(p); (inset ? inset.el : pinsBox).appendChild(b);
      const lost = p.lat == null; return { p, el: b, inset, x: lost ? (detail.v[0] + detail.v[2]) / 2 : p.lon, y: lost ? (detail.v[1] + detail.v[3]) / 2 : mpY(p.lat) };
    });
    place(); if (opts.keep) MP_LAST = { ...at };
  }
  // pins and dots on the screen; pins closer than a pin's width move apart a little (zoom in to see them where they are)
  function place() {
    const m = pins.filter(p => !p.inset).map(p => { const [x, y] = scr(p.x, p.y); return { p, x, y, x0: x, y0: y }; }), near = 15;
    for (let r = 0; r < 40; r++) {
      let moved = false;
      for (let i = 0; i < m.length; i++) for (let j = i + 1; j < m.length; j++) {
        let dx = m[j].x - m[i].x, dy = m[j].y - m[i].y, d = Math.hypot(dx, dy); if (d >= near) continue;
        if (d < .01) { const a = i * 2.4 + j; dx = Math.cos(a); dy = Math.sin(a); d = 1; }
        const k = (near - Math.min(d, near)) / 2 / d; m[i].x -= dx * k; m[i].y -= dy * k; m[j].x += dx * k; m[j].y += dy * k; moved = true;
      }
      if (!moved) break;
    }
    m.forEach(q => { q.p.sx = q.x; q.p.sy = q.y; q.p.el.style.transform = `translate(${q.x}px,${q.y}px)`; q.p.el.style.zIndex = q.p.el.classList.contains("on") ? 900 : ""; });
    pins.filter(p => p.inset).forEach(p => { const [x, y] = p.inset.to(p.p); p.el.style.transform = `translate(${x}px,${y}px)`; p.sx = p.inset.el.offsetLeft + x; p.sy = H - 60; });
    dots.forEach(d => { const [x, y] = scr(d.x, d.y); d.el.style.transform = `translate(${x}px,${y}px)`; });
  }
  function city(p) {
    at.city = p && p.city; pinsBox.classList.toggle("some", !!p); tip.hidden = true;
    pins.forEach(x => { x.el.classList.toggle("on", x.p === p); x.el.style.zIndex = x.p === p ? 900 : ""; });
    const box = $$(".mp-foot"); if (opts.keep) MP_LAST = { ...at };
    if (!p) { box.innerHTML = ""; return rest(); }
    box.innerHTML = `<div class="mp-teams"><h4 data-raw>${esc(p.city)}</h4><div>${p.clubs.map(c => `<button type="button" class="mp-team" data-raw>${c.badge ? `<img src="${esc(c.badge)}" alt="">` : '<span class="nobadge"></span>'}<em>${esc(c.name)}</em></button>`).join("")}</div></div>`;
    box.querySelectorAll(".mp-team").forEach((b, i) => { tips(b, p.clubs[i].name, null, true); b.onclick = () => { tip.hidden = true; onPick(p.clubs[i]); }; });
    const t = box.firstElementChild, o = root.getBoundingClientRect(); let best = null;      // where the box hides the fewest pins (never the chosen one)
    for (const side of small() ? ["", "top"] : ["", "top", "right", "left"]) {
      t.className = "mp-teams " + side; t.style.right = side === "right" ? $$(".mp-side").offsetWidth + 24 + "px" : "";
      const b = t.getBoundingClientRect(), x = b.left - o.left, y = b.top - o.top;
      const n = pins.reduce((k, q) => k + (q.sx > x - 10 && q.sx < x + b.width + 10 && q.sy > y - 2 && q.sy < y + b.height + 28 ? (q.p === p ? 1000 : 1) : 0), 0);
      if (!best || n < best.n) best = { n, side };
    }
    t.className = "mp-teams " + best.side; t.style.right = best.side === "right" ? $$(".mp-side").offsetWidth + 24 + "px" : "";
    rest();
  }

  // ------------------------------------------------------------------------- a closer look: buttons, a pinch, dragging
  const zoom = (k, x = W / 2, y = H / 2) => {
    if (!detail || !home || $$(".mp-zoom").hidden) return; const s = Math.max(home.s, Math.min(home.s * 12, view.s * k)); if (s === home.s) { put(home); return place(); }
    const fx = view.x + (x - W / 2) / (view.s * kx(view.la)), fy = view.y + (y - H / 2) / (view.s * ky(view.la));
    put(held({ s, la: view.la, x: fx - (x - W / 2) / (s * kx(view.la)), y: fy - (y - H / 2) / (s * ky(view.la)) })); place();
  };
  const held = v => { const w = W / 2 / (home.s * kx(v.la)), h = H / 2 / (home.s * ky(v.la)), r = 1 - home.s / v.s; return { ...v, x: Math.max(home.x - w * r, Math.min(home.x + w * r, v.x)), y: Math.max(home.y - h * r, Math.min(home.y + h * r, v.y)) }; };
  root.querySelectorAll("[data-z]").forEach(b => b.onclick = () => zoom(+b.dataset.z));
  root.addEventListener("wheel", e => { if (!e.ctrlKey || $$(".mp-zoom").hidden) return; e.preventDefault(); const o = root.getBoundingClientRect(); zoom(Math.exp(-e.deltaY * .012), e.clientX - o.left, e.clientY - o.top); }, { passive: false });
  let pinch = 1; root.addEventListener("gesturestart", e => { e.preventDefault(); pinch = 1; });
  root.addEventListener("gesturechange", e => { e.preventDefault(); const o = root.getBoundingClientRect(); zoom(e.scale / pinch, e.clientX - o.left, e.clientY - o.top); pinch = e.scale; });
  $$(".mp-svg").addEventListener("pointerdown", e => {
    dragged = false; if (!home || view.s <= home.s * 1.01 || $$(".mp-zoom").hidden || e.button) return;
    const v = view, x = e.clientX, y = e.clientY, mv = ev => { if (Math.hypot(ev.clientX - x, ev.clientY - y) > 4) dragged = true; if (dragged) { put(held({ ...v, x: v.x - (ev.clientX - x) / (v.s * kx(v.la)), y: v.y - (ev.clientY - y) / (v.s * ky(v.la)) })); place(); } };
    const up = () => { removeEventListener("pointermove", mv); removeEventListener("pointerup", up); removeEventListener("pointercancel", up); setTimeout(() => { dragged = false; }, 0); };
    addEventListener("pointermove", mv); addEventListener("pointerup", up); addEventListener("pointercancel", up);
  });
  let settle = 0; const size = new ResizeObserver(() => {
    if (!root.isConnected) return size.disconnect(); if (root.clientWidth === W && root.clientHeight === H || !root.clientWidth) return;
    W = root.clientWidth; H = root.clientHeight; job++; home = target(); put(home); place();
    clearTimeout(settle); settle = setTimeout(async () => { const { comp, city: c } = at; if (!comp || !root.isConnected) return; await choose(comp); const p = pins.find(x => x.p.city === c); if (p && at.comp === comp) city(p.p); }, 250);
  });
  const words = () => { if (!root.isConnected) return document.removeEventListener("langchange", words); crumbs(); rest(); base.querySelectorAll(".ct.on").forEach(p => p.setAttribute("aria-label", cname(p.dataset.n))); };
  document.addEventListener("langchange", words);

  put(target()); home = view; rest(); size.observe(root);
  const back = opts.keep && MP_LAST;      // the Clubs tab: back where the user left it
  if (back && back.country && by[back.country] && (!back.state || (by.Brazil.states || {})[back.state])) {
    await go(back, true);
    if (back.comp && root.querySelector(`.mp-lg[data-id="${back.comp}"]`)) { if (at.comp !== back.comp || !pins.length) await choose(back.comp); const p = pins.find(x => x.p.city === back.city); if (p) city(p.p); }
  } else if (back && back.cont) await go({ cont: back.cont }, true);
}
const MP_FLAGS = { England: "GB-ENG", Scotland: "GB-SCT", Wales: "GB-WLS", "Northern Ireland": "GB-NIR" };
const MP_ISLES = { Azores: { en: "Azores", pt: "Açores", es: "Azores" }, "Canary Islands": { en: "Canary Islands", pt: "Canárias", es: "Canarias" } };
