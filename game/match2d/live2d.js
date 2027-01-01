// The 2D pitch of the user's live match (live.js). The server plays a minute and hands over its film (fm/record2d.py);
// movement.js acts it out, draw.js shows it, and the live screen (score, events, statistics, the day's other matches)
// learns of the minute when the picture has got there: until then its news is held back (veil).
//
// Three ways to watch, kept between matches: the key moments (the minutes between pass quickly), the whole match, or
// without the pitch, as before. If anything here fails, the match goes on without the pitch.
const P2D = (() => {
  const KEY = "brfut.2d", FPS = M2D.FPS;
  let view2 = localStorage.getItem(KEY) || "key";
  if (!["key", "all", "off"].includes(view2)) view2 = "key";
  let broken = false, box = null, pitch = null, c = null, T = null, key = "", seen = 0, info = [], teams = ["", ""];
  let t = 0, target = 0, next = 0, moving = false, alive = false, token = 0, opened = 0, last = 0, ran = 0;
  let held = null, after = null, free = false, ready = null, waits = [], hooks = [], st = null, pens = null, minute = "", drawn = "", time = null, rests = false, dim = 0;
  const q = s => box && box.querySelector(s);
  const on = () => view2 !== "off" && !broken && !!box && box.isConnected;
  // cues after which the screen may know what the minute brought
  const NEWS = new Set(["goal", "save", "wide", "post", "block", "net", "somiss", "nogoal", "corner", "foul", "yellow", "blue", "back", "red", "injury",
    "sub", "penalty", "penoff", "appeal", "verdict", "shown", "ask", "half", "extra", "etHalf", "full"]);

  // ------------------------------------------------------------------------------------------ on the page
  const control = () => `<select id="lv-view2" aria-label="2D match">${[["key", "2D: key moments"], ["all", "2D: whole match"], ["off", "Without the pitch"]]
    .map(([v, n]) => `<option value="${v}" ${v === view2 ? "selected" : ""}>${n}</option>`).join("")}</select>`;
  function mount() {                               // the live screen was drawn (drawLive)
    token++; opened++; alive = moving = false; held = null; release(); hooks = []; pens = null; broken = false;
    box = document.getElementById("lv-2d");
    const s = document.getElementById("lv-view2");
    if (s) s.onchange = () => choose(s.value);
    if (view2 === "off") { box.hidden = true; box.parentElement.classList.remove("with2d"); return; }
    dress(); ready = open().catch(fail);
  }
  function choose(v) {
    const was = view2, going = !!LIVE_TIMER;
    view2 = v; localStorage.setItem(KEY, v);
    if ((was === "off") === (v === "off")) return;
    if (going) pause();
    if (v === "off") { token++; opened++; alive = false; box.hidden = true; box.parentElement.classList.remove("with2d"); if (held) apply(held); }
    else mount();
    if (going) play();
  }
  function dress() {
    const sides = LV.match.sides.map(s => s.club);
    teams = sides.map(s => s.name);
    const club = (s, cls) => `<span class="p2-club ${cls}">${s.badge ? `<img src="${s.badge}" alt="">` : s.flag ? flagImg(s.flag) : ""}<b>${esc(s.name)}</b></span>`;
    box.hidden = false; box.parentElement.classList.add("with2d");
    box.innerHTML = `<div class="p2-strip" data-raw>${club(sides[0], "h")}<span class="p2-mid"><b id="p2-score">0 × 0</b><canvas id="p2-clock" aria-hidden="true"></canvas></span>${club(sides[1], "a")}</div>
      <div class="p2-field"><canvas aria-hidden="true"></canvas><div class="p2-banner" data-raw hidden></div><div class="p2-note" data-raw hidden></div></div>
      <div class="p2-foot"><p class="p2-say" data-raw aria-live="polite"></p><button class="p2-names" aria-pressed="false">Names</button></div>`;
    pitch = new M2D.Pitch(q(".p2-field canvas"));
    const b = q(".p2-names"), names = v => { pitch.names = v; b.setAttribute("aria-pressed", v); b.classList.toggle("on", v); localStorage.setItem(KEY + "names", v ? "1" : ""); };
    names(!!localStorage.getItem(KEY + "names"));
    b.onclick = () => { names(!pitch.names); draw(); };
    drawn = ""; time = null; rests = false; dim = 0;
  }
  function fit() {
    if (!on() || !T) return;
    const w = q(".p2-field").clientWidth, h = innerHeight;
    pitch.size(w, w < 560 ? Math.max(360, h * .62) : Math.max(280, h - 262));
    draw();
  }
  addEventListener("resize", () => fit());
  document.addEventListener("langchange", () => { drawn = ""; if (on() && T) draw(); });

  async function pull() {                          // the records not filmed yet
    const request = opened;
    const r = await api(`/api/live/2d?since=${seen}&key=${encodeURIComponent(key)}`);
    if (request !== opened || !LV || !on() || !r.live) return [];
    if (r.key !== key) {
      c = new M2D.Choreographer(r); T = c.track; key = r.key; seen = 0; stops = !!(r.rules && r.rules.stops);
      c.mine = LV.match.mine; c.squads = r.players;
      t = target = next = 0; st = { score: [0, 0] };
    }
    seen += r.film.length;
    return r.film;
  }
  async function open() {
    const me = opened, film = await pull();
    if (me !== opened || !on() || !LV) return;
    for (const r of film) c.minute(r);             // what was played before the pitch was opened
    pitch.load(LV.match.sides.map(s => s.club.kit), c.squads, c.ents); info = pitch.info;
    if (!T.frames) { c.film(); T.frames = 1; }     // before the kick-off: everybody in his place
    jump(T.frames - 1);
    if (film.length) { st.score = [...film[film.length - 1].score]; minute = String(film[film.length - 1].label); }
    if (LV.match.shootout && LV.match.shootout.done) pens = [...LV.match.shootout.result];
    fit(); last = performance.now(); requestAnimationFrame(tick);
  }
  function fail(e) {                               // the match goes on without the pitch
    console.error("2D match:", e);
    const going = moving || LIVE_TIMER === "2d";
    broken = true; token++; opened++; alive = moving = false;
    if (box) { box.hidden = true; box.parentElement?.classList.remove("with2d"); }
    if (held) apply(held);
    if (going && LV && box && box.isConnected) { LIVE_TIMER = null; play(); }
  }

  // ------------------------------------------------------------------------------------------ time
  const until = ok => new Promise(r => { if (ok()) r(); else waits.push([ok, r]); });
  const reach = f => { target = Math.max(target, f); return until(() => t >= f); };
  const rest = ms => { const end = ran + ms; return until(() => ran >= end); };
  const release = () => { const l = waits; waits = []; l.forEach(w => w[1]()); };    // nobody waits for a pitch that is gone
  function tick(now) {
    if (!box || !box.isConnected || broken || view2 === "off") return release();
    requestAnimationFrame(tick);
    step(Math.min(100, Math.max(0, now - last))); last = now;
  }
  function step(ms) {                              // ms of the user's time
    try {
      const to = rests ? .62 : 0, fade = dim !== to;
      if (fade) dim = to > dim ? Math.min(to, dim + ms / 240) : Math.max(to, dim - ms / 240);
      if (moving && T) {
        ran += ms;
        if (t < target) { t = Math.min(target, t + ms / 1000 * FPS * LIVE_SPEED); pass(t, false); draw(); }
        else if (pitch.gliding || fade) draw();            // the film rests, the players still run to their places
      }
      waits = waits.filter(([ok, r]) => ok() ? (r(), false) : true);
    } catch (e) { fail(e); }
  }
  function jump(f, soft) {                         // soft: the players run there (unless they change ends on the way)
    let cut = !soft;
    for (let i = Math.floor(t) + 1; i <= f && !cut; i++) cut = !!T.cut[i];
    if (cut) pitch.off = pitch.seen = pitch.speed = null; else pitch.glide(T, f, ran, (9 + 2 * LIVE_SPEED) / 1000);
    t = f; target = Math.max(target, f); pass(f, true); draw();
  }
  function pass(f, quiet) {                        // the cues and the hooks up to frame f
    while (next < T.cues.length && T.cues[next].f <= f) meet(T.cues[next++], quiet);
    const due = hooks.filter(h => h[0] <= f);
    if (due.length) { hooks = hooks.filter(h => h[0] > f); due.forEach(h => h[1]()); }
  }
  function meet(e, quiet) {
    if (e.last) return;                            // (the shoot-out keeps its own score)
    const mine = e.side === LV.match.mine;
    if (e.t === "goal") {
      st.score = [...st.score]; st.score[e.side] += e.worth || 1;
      const s = document.getElementById("lv-fscore"); if (s && !quiet) s.textContent = `${st.score[0]} × ${st.score[1]}`;
      if (!quiet) sndPlay(mine ? "goal" : "boo");
    }
    if (quiet) return;
    if (["penalty", "pengiven", "soready"].includes(e.t)) sndPlay("whistle");
    if (e.t === "red" || (e.t === "shown" && e.card === "red")) sndPlay("whistle_long");
  }

  // ------------------------------------------------------------------------------------------ the picture
  const before = (list, f, get) => { let a = 0, b = list.length; while (a < b) { const m = (a + b) >> 1; if (get(list[m]) <= f) a = m + 1; else b = m; } return a - 1; };
  let stops = false;                               // does the clock stand still while the ball is dead?
  function clock(f) {
    if (!T.minutes.length) return "0:00";
    const m = T.minutes[Math.max(0, before(T.minutes, f, x => x.a))], r = m.rec; let k = r.cont ? .999 : Math.min(.999, Math.max(0, (f - m.a) / Math.max(1, m.b - m.a)));
    if (stops && !r.cont) {                         // Experimental mode's clock: it stands still while the ball is dead
      const i = Math.floor(Math.max(m.a, Math.min(f, m.b - 1))), from = m.a ? T.live[m.a - 1] : 0, all = T.live[m.b - 1] - from;
      k = all ? Math.min(.999, (T.live[i] - from) / all) : 0;
    }
    const at = (base, sec) => `${base + Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, "0")}`;
    return r.extra ? `${r.minute}:00 +${at(r.extra - 1, k * 60)}` : at(Math.max(0, r.minute - 1), k * 60);
  }
  // The clock is a small picture of its own: it changes several times a second, and a change of the page's text makes the
  // browser (WebKit above all) lay out and paint again far more than the clock, so that the players stumble.
  function tell(txt) {
    const cv = q("#p2-clock"), dpr = Math.min(3, window.devicePixelRatio || 1);
    if (time && time.txt === txt && time.dpr === dpr) return;
    let look = time && time.dpr === dpr ? time.look : null;
    if (!look) { const c = getComputedStyle(cv); look = { font: `${c.fontWeight} ${c.fontSize} ${c.fontFamily}`, px: parseFloat(c.fontSize) || 16, color: c.color }; }
    const g = cv.getContext("2d"), { font, px, color } = look, h = Math.ceil(px * 1.5);
    g.font = font; const w = Math.max(Math.ceil(px * 3.2), Math.ceil(g.measureText(txt.replace(/\d/g, "0")).width) + 2);
    if (!time || time.w < w || time.dpr !== dpr) { cv.width = w * dpr; cv.height = h * dpr; cv.style.width = w + "px"; cv.style.height = h + "px"; time = { w }; }
    Object.assign(time, { txt, dpr, look });
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, time.w, h);
    g.font = font; g.fillStyle = color; g.textBaseline = "alphabetic";
    let x = 0; const wide = g.measureText("0").width;                 // every figure as wide as the next: the clock does not tremble
    for (const ch of txt) { const own = g.measureText(ch).width, d = /\d/.test(ch) ? wide : own; g.fillText(ch, x + (d - own) / 2, h * .75); x += d; }
  }
  const BIG = { goal: 32, red: 30, blue: 26, half: 30, extra: 30, etHalf: 30, full: 60, nogoal: 26, var: 17, penalty: 16, challenge: 19, verdict: 15 };
  const keeper = side => (LV.match.sides[side].on.find(p => p.role === "GK") || {}).name || KICKS[I18N.lang].keeper;
  function draw() {
    if (!T || !T.frames || !on()) return;
    const f = Math.floor(t), marks = []; let big = null;
    for (let i = next - 1; i >= 0 && f - T.cues[i].f < 60; i--) {
      const e = T.cues[i], old = f - e.f;
      if (old < 40) {
        if (e.t === "yellow" && !e.second) marks.push({ p: e.p, kind: "yellow" });
        if (e.t === "blue" && !e.second) marks.push({ p: e.p, kind: e.pair ? "pair" : "blue" });
        if (e.t === "red") marks.push({ p: e.p, kind: e.second === "blue" ? "secondBlue" : e.second ? "second" : "red" });
        if (e.t === "shown") marks.push({ p: e.p, kind: e.card });
        if (e.t === "sub" || e.t === "back") marks.push({ p: e.p, kind: "in" });
      }
      if (!big && !e.last && old < BIG[e.t] && !(e.t === "blue" && e.second)) big = e;
    }
    pitch.draw(T, t, marks, ran, dim);
    const put = (s, html) => { const x = q(s); if (x.innerHTML !== html) x.innerHTML = html; };
    tell(clock(f));
    put("#p2-score", `${st.score[0]} × ${st.score[1]}${pens ? ` <small>(${pens[0]}–${pens[1]})</small>` : ""}`);
    const b = q(".p2-banner"); if (b.hidden === !!big) b.hidden = !big;
    if (big) {
      const B = M2D.banner, name = info[big.p] ? esc(info[big.p].name) : "", now = `<span>${esc(teams[0])} ${st.score[0]} × ${st.score[1]} ${esc(teams[1])}</span>`;
      const cls = "p2-banner" + (big.t === "red" || big.t === "nogoal" ? " red" : big.t === "blue" ? " blue" : "") + (pitch.upright && T.pos[big.f * T.width + T.n * 2] > 52 ? " low" : ""); if (b.className !== cls) b.className = cls;      // never over the goal it speaks of
      const html = big.t === "goal" ? `<b>${B("goal")}${big.worth > 1 ? " ×2" : ""}</b>${name}${big.og ? ` (${B("og")})` : ""}<br>${now}` : big.t === "red" || big.t === "blue" ? `<b>${B(big.t)}</b>${name}`
        : ["half", "extra", "full"].includes(big.t) ? `<b>${B(big.t)}</b>${now}` : big.t === "etHalf" ? `<b>${B("half")}</b>${now}`
        : big.t === "verdict" ? `<b>${B(big.won ? "won" : "lost")}</b>` : big.t === "var" ? `<b>${B("var")}</b>` : `<b>${B(big.t)}</b>${esc(teams[big.side])}`;
      if (drawn !== html) b.innerHTML = drawn = html;
    } else drawn = "";
    let w = next - 1, say = "";
    for (; w >= 0 && f - T.cues[w].f <= 75; w--) {
      const e = T.cues[w];
      if (e.said === undefined || e.lang !== I18N.lang) { e.lang = I18N.lang; e.said = M2D.line(e, w, teams, info, keeper); }
      if (e.said) { say = e.said; break; }
    }
    if (say) { const m = T.minutes[Math.max(0, before(T.minutes, T.cues[w].f, x => x.a))]; say = `${m && !T.cues[w].last ? `<em>${esc(m.rec.label)}'</em>` : ""}${esc(say)}`; }
    put(".p2-say", say);
  }
  function between(yes, label) {                   // key moments: the pitch rests while the minutes go by
    rests = yes;
    const n = q(".p2-note"); n.hidden = !yes; if (yes) n.textContent = `${label}'`;
  }

  // ------------------------------------------------------------------------------------------ the match
  function apply(d) {                              // the live screen may know
    if (!LV) return;
    held = null; after = d; free = true;
    try { updateLive(d); if (d.watch && WATCH === d.watch.i) drawWatch(d.watch); } finally { free = false; }
  }
  // what a choice of the user brings back from the server while the picture is still on its way there: everything but the news
  function veil(d) {
    if (free || !on() || !T || !d.match || !LV.match || d === LV) return d;
    const kick = !held && d.match.events.slice(LV.match.events.length).some(e => e[2] !== "sub");
    if (!held && !kick) return d;
    held = d;
    if (kick) { LV.resume = false; setTimeout(() => { if (on()) play(); }, 0); }       // a penalty taken, a challenge answered: show it
    const now = LV.match;
    return { ...d, phase: undefined, minute: LV.minute, scores: undefined, pen: null, call: null,
      match: { ...d.match, events: now.events, stats: now.stats, sides: d.match.sides.map((s, i) => ({ ...s, goals: now.sides[i].goals })) } };
  }
  async function show(recs) {
    const s0 = T.segments.length, q0 = T.cues.length, d = held;
    if (t < T.frames - 1 - (view2 === "all" ? 2 * FPS * LIVE_SPEED : 0)) jump(T.frames - 1);
    for (const r of recs) c.minute(r);
    const bar = document.getElementById("lv-min"); if (bar) bar.textContent = `${recs[recs.length - 1].label}'`;
    const news = T.cues.slice(q0).filter(e => NEWS.has(e.t)), end = T.frames - 1;
    hooks.push([news.length ? Math.min(end, news[news.length - 1].f) : t + 1, () => { if (held) apply(held); }]);
    if (view2 === "all") {                         // the next minute is fetched while the last steps of this one are played
      const stop = !d || d.pen || d.call || !["1H", "2H", "ET"].includes(d.phase) || recs[recs.length - 1].end;
      if (stop) return reach(end);
      target = end;
      return until(() => t >= end || (t >= end - FPS / 2 * LIVE_SPEED && !hooks.length));
    }
    const keys = T.segments.slice(s0).filter(s => s.key);
    minute = String(recs[recs.length - 1].label);
    if (!keys.length) { between(true, minute); jump(end, true); return rest(SPEEDS[LIVE_SPEED]); }
    for (const s of keys) {
      between(false);
      if (s.a > t + 1) jump(s.a, true);
      await reach(Math.min(end, s.b));
    }
    jump(end, true);
  }
  async function run() {
    const me = ++token, ok = () => me === token && on();
    alive = true;
    try {
      await ready;
      while (ok()) {
        await until(() => moving || !ok());
        if (!ok()) return;
        let recs = await pull();                   // the user's changes, a penalty he has given to its taker
        if (!ok() || !LV) return;
        if (!recs.length && !held) {
          if (LV.phase === "FT") break;
          held = await api("/api/live/tick", WATCH != null ? { minutes: 1, watch: WATCH } : { minutes: 1 });
          if (!ok()) return;
          recs = await pull();
        }
        if (!ok()) return;
        if (recs.length) await show(recs);
        else { if (held) apply(held); await rest(SPEEDS[LIVE_SPEED]); }      // his match waits for the others of the day
        if (!ok()) return;
        if (held) apply(held);
        const d = after; after = null;
        if (!d) continue;
        if (LV.pen || d.call) pause();
        else if (d.phase === "FT") { between(false); break; }                // (updateLive has stopped the clock; the shoot-out may be on)
        else if (d.phase === "HT" || d.phase === "ETB") { between(false); pause(); if (!PANEL) openPanel(); }
      }
    } catch (e) { if (me === token) fail(e); }
    finally { if (me === token) alive = false; }
  }
  const seen2d = () => { const r = box.getBoundingClientRect(); return r.top > (innerWidth > 760 ? 40 : -20) && r.bottom < innerHeight + 60; };
  const go = () => {
    moving = true; last = performance.now(); if (!alive) run();
    if (!seen2d()) box.scrollIntoView({ behavior: "smooth", block: "start" });       // back from the changes or the penalty's taker
  };
  const still = () => { moving = false; };

  // a kick of the shoot-out that decides a tie (live.js drawShootout): told when it is in, or not
  async function kick(side, who, ok, how) {
    await ready;
    if (!on()) return;
    moving = true; between(false);
    await reach(target);                           // the end of the kick before
    pens = pens || [0, 0];
    if (!seen2d()) box.scrollIntoView({ behavior: "smooth", block: "center" });
    if (!on()) return;
    const [a, b, hit] = c.shootKick(side, who, ok, info, how);
    jump(a, true); sndPlay("whistle");
    await reach(hit);
    if (ok) pens = pens.map((n, i) => n + (i === side));
    target = b - 1; draw();
  }
  return { on, control, mount, go, still, veil, kick, step, get state() { return { t, T, c, st, held, moving, alive, view: view2, broken, minute, waits: waits.length }; } };
})();
