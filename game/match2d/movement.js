// From the engine's minutes to 22 players and a ball. Nothing here draws or touches the page.
//
//   const c = new M2D.Choreographer({ seed, players: [[{id, pace}...], [...]], start, play })     // fm/record2d.py, json()
//   c.minute(rec)                           // one record of the film: a minute, or what came between two
//   c.track                                 // what a screen shows: frames, cues, segments (see Track)
//
// The engine decides, this only acts it out. Each minute is a stretch of ordinary play, in which nobody shoots, and
// the minute's actions one after another: the side that has the chance wins the ball, brings it up, the man who gave
// the assist gives the last pass, the man who shot shoots, and it ends as the engine said. The dice here belong to
// the picture alone (a generator of its own, seeded), so the same match always looks the same.
//
// The pitch is 105 x 68 m. Scripts think in the attacking side's own frame: X from its goal line (0) to the other
// one (105), Y from its left touchline (0) to its right one (68). In world terms the home side attacks to the right;
// the track turns the picture round for the second half.
window.M2D = window.M2D || {};
(() => {
const L = 105, W = 68, POST = 3.66, BAR = 2.44, FPS = 10;
const DT = 1 / FPS, MID = W / 2;
const LINE = { GK: "GK", CB: "DF", RB: "DF", LB: "DF", RWB: "DF", LWB: "DF", CDM: "MF", CM: "MF", CAM: "MF", RM: "MF", LM: "MF",
  RW: "FW", LW: "FW", CF: "FW", ST: "FW", DF: "DF", MF: "MF", FW: "FW" };
const WIDE = new Set(["RB", "LB", "RWB", "LWB", "RM", "LM", "RW", "LW"]);
const KEY_XG = 0.12;                       // a chance at least this good is a key moment

const clamp = (v, a, b) => v < a ? a : v > b ? b : v;
const lerp = (a, b, k) => a + (b - a) * k;
const hyp = Math.hypot;
function dice(seed) {                      // mulberry32
  let a = (seed * 2654435761) >>> 0;
  return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

// The film: positions ten times a second for everyone who may appear, and what goes with them.
class Track {
  constructor(n) {
    this.n = n; this.width = n * 2 + 3;            // x, y of each entity (NaN: not on the pitch), then the ball's x, y, height
    this.frames = 0; this.room = 0; this.grow(4096);
    this.cues = [];                                // {f, t, side, p, ...} what happens at frame f
    this.segments = [];                            // {a, b, key} the actions, first and last frame
    this.minutes = [];                             // {a, b, rec} the frames of each engine minute
  }
  grow(room) {
    const big = (A, w, fill) => (old => { const x = new A(room * w); if (fill != null) x.fill(fill); if (old) x.set(old); return x; });
    this.pos = big(Float32Array, this.width)(this.pos);
    this.ball = big(Int16Array, 1, -1)(this.ball);       // who has the ball (-1: nobody)
    this.down = big(Int16Array, 1, -1)(this.down);       // who is on the ground
    this.live = big(Int32Array, 1)(this.live);           // frames with the ball in play so far (for the clock that stops)
    this.cut = big(Uint8Array, 1)(this.cut);             // 1: the picture jumps here (nobody glides into this frame)
    this.room = room;
  }
}

class Choreographer {
  constructor(match) {
    this.rnd = dice(match.seed || 1);
    this.play_ = match.play;                       // how each side plays: line, press, build
    this.rules = match.rules || { offside: true, hold: true };       // what Experimental mode changes on the pitch
    this.ents = [];
    match.players.forEach((list, side) => list.forEach(p => this.ents.push({
      i: this.ents.length, side, id: p.id, pace: p.pace || 60, x: 0, y: 0, vx: 0, vy: 0, on: false, at: { x: 50, y: 50 }, role: "CM", line: "MF",
      order: null, slow: 0, ph: this.rnd() * 6.28, push: 0 })));
    this.byId = new Map(this.ents.map(e => [e.id, e]));
    this.track = new Track(this.ents.length);
    this.b = { x: L / 2, y: MID, z: 0, fly: null };
    this.holder = null; this.side = 0; this.dead = false; this.downed = null;
    this.t = 0; this.half = 1; this.flip = false; this.jump = true;
    this.owed = 0;                                 // seconds of the ball the home side is owed, by the engine's possession
    this.poss = 0.5;
    this.press = [[], []];
    match.start.forEach(on => on.forEach(([id, role, x, y]) => this.enter(this.byId.get(id), role, { x, y })));
    this.first = this.rnd() < 0.5 ? 0 : 1;         // who kicks off
    this.begun = false; this.over = false;
  }

  // ---------------------------------------------------------------------------------------------- small helpers
  r(a, b) { return a + (b - a) * this.rnd(); }
  chance(p) { return this.rnd() < p; }
  pick(list) { return list[Math.floor(this.rnd() * list.length)]; }
  team(side) { return this.ents.filter(e => e.on && e.side === side); }
  field(side) { return this.ents.filter(e => e.on && !e.going && e.side === side && e.line !== "GK"); }
  keeper(side) { return this.ents.find(e => e.on && e.side === side && e.line === "GK") || this.team(side)[0]; }
  X(side, x) { return side ? L - x : x; }          // world <-> the side's own frame (its own inverse)
  Y(side, y) { return side ? W - y : y; }
  ax(e, side = e.side) { return this.X(side, e.x); }
  ay(e, side = e.side) { return this.Y(side, e.y); }
  dist(a, b) { return hyp(a.x - b.x, a.y - b.y); }
  near(side, x, y, not) {                          // the outfield player of a side nearest to a point
    let best = null, d = 1e9;
    for (const e of this.ents) if (e.on && !e.going && e.side === side && e.line !== "GK" && e !== not) { const q = hyp(e.x - x, e.y - y); if (q < d) { d = q; best = e; } }
    return best || this.keeper(side);
  }
  cue(t, side, p, more) { this.track.cues.push({ f: this.track.frames, t, side, p: p ? p.i : -1, ...more, ...(t === "goal" && this.worth > 1 ? { worth: this.worth } : {}) }); }
  enter(e, role, at) {
    e.on = true; e.going = false; e.role = role; e.line = LINE[role] || "MF"; e.at = at; e.order = null; e.slow = 0; e.vx = e.vy = 0;
  }
  go(e, X, Y, v = 6.5, side = e.side) { e.order = { x: this.X(side, X), y: this.Y(side, Y), v }; }
  free() { for (const e of this.ents) if (!e.going) e.order = null; }
  give(e) { this.holder = e; this.side = e.side; this.b.fly = null; this.b.z = 0; this.dead = false; }
  top(e) { return 6.6 + e.pace / 45; }             // a sprint, m/s

  // ---------------------------------------------------------------------------------------------- one tenth of a second
  step() {
    this.t += DT;
    if (!this.dead && this.holder) this.owed += ((this.poss - (this.holder.side === 0 ? 1 : 0)) * DT);
    const n = this.track.frames;
    if (n % 4 === 0 || !this.look) this.watch();
    for (const e of this.ents) if (e.on) this.move(e);
    this.apart();
    this.roll();
    this.film();
  }

  watch() {                                        // what everybody looks at: the lines, who presses, who marks whom
    this.look = [0, 1].map(s => {
      const xs = this.team(s).map(e => this.ax(e)).sort((a, b) => a - b);
      return { last: this.rules.offside ? L - (xs[1] ?? 10) : L - 7 };          // the offside line for the other side, in that side's frame
    });
    const free = 1 - this.side;
    const b = this.b, order = this.field(free).map(e => [hyp(e.x - b.x, e.y - b.y) - (this.press[free].includes(e) ? 2 : 0), e]).sort((p, q) => p[0] - q[0]);
    this.press[free] = order.slice(0, 2).map(p => p[1]);
    this.press[this.side] = [];
  }

  tactical(e) {                                    // where his place in the formation puts him now
    const s = e.side, ours = this.side === s, play = this.play_[s];
    const bx = this.X(s, this.b.x) / L, by = this.Y(s, this.b.y) / W, at = e.at;
    if (e.line === "GK") {
      if (ours) return [clamp(4 + bx * 13, 4, 15), MID + (by - .5) * 6];
      const gx = bx * L, gy = by * W, d = Math.max(1, hyp(gx, gy - MID)), out = clamp(d * 0.16, 1.6, 12);
      return [gx / d * out, MID + (gy - MID) / d * out];
    }
    const deep = clamp((73 - at.y) / 58, 0, 1.05), wing = WIDE.has(e.role), w = (at.x - 50) / 100;
    let u, v;
    if (ours) {
      const back = lerp(.15, .53, bx) + .035 * play.line, len = lerp(.43, .37, bx);
      u = back + deep * len + (e.push && bx > .4 ? .14 : 0);
      if (e.line === "FW" && bx > .7) u += .04;
      v = .5 + (wing ? Math.sign(w || 1) * lerp(.34, .41, bx) : w * 1.05) + .14 * (by - .5);
    } else {
      const back = .055 + .40 * bx + .045 * play.line * bx;
      u = back + deep * .29;
      v = .5 + (wing ? Math.sign(w || 1) * .29 : w * .8) + .36 * (by - .5);
    }
    let x = clamp(u, .04, .95) * L, y = clamp(v, .035, .965) * W;
    x += 1.3 * Math.sin(this.t * .35 + e.ph); y += 1.5 * Math.sin(this.t * .28 + e.ph * 2);
    if (ours) {
      const line = Math.max(this.look[1 - s].last, bx * L, L / 2) - .6;       // onside
      if (!this.rules.offside && e.line === "FW") x = Math.max(x, 74 + deep * 14);      // nobody is offside: they wait by the goal
      if (e !== this.holder) x = Math.min(x, line);
    } else {
      const k = this.press[s].indexOf(e), gx = bx * L, gy = by * W, d = Math.max(1, hyp(gx, gy - MID));
      const eager = gx < 45 + 45 * play.press;                                // how far up the pitch they hunt the ball
      if (k === 0 && (eager || hyp(e.x - this.b.x, e.y - this.b.y) < 14)) return [gx - gx / d * 3, gy + (MID - gy) / d * 3];
      if (k === 1 && eager) return [gx - gx / d * 6, gy + (MID - gy) / d * 6];
      if (x < 38) {                                                           // near his own goal he picks up a man
        let m = null, q = 9;
        for (const o of this.ents) if (o.on && o.side !== s && o.line !== "GK") { const z = hyp(this.ax(o, s) - x, this.ay(o, s) - y); if (z < q) { q = z; m = o; } }
        if (m) { x = lerp(x, this.ax(m, s) - 2.6, .6); y = lerp(y, this.ay(m, s) + (MID - this.ay(m, s)) * .06, .55); }
      }
    }
    return [x, y];
  }

  move(e) {
    let tx, ty, v;
    if (this.downed === e) { e.vx = e.vy = 0; return; }
    if (e.order) { tx = e.order.x; ty = e.order.y; v = e.order.v; }
    else {
      const [X, Y] = this.tactical(e);
      tx = this.X(e.side, X); ty = this.Y(e.side, Y);
      const d = hyp(tx - e.x, ty - e.y);
      v = d > 14 ? 7 : d > 7 ? 5.6 : d > 2.5 ? 3.6 : 1.8;
      if (this.press[e.side][0] === e) v = 6.6;
    }
    if (e.slow > 0) { e.slow -= DT; v *= .35; }
    const dx = tx - e.x, dy = ty - e.y, d = hyp(dx, dy) || 1e-6, want = Math.min(v, d / .3);
    const acc = (e.order && e.order.acc || 9) * DT, ax = dx / d * want - e.vx, ay = dy / d * want - e.vy, a = hyp(ax, ay);
    const k = a > acc ? acc / a : 1;
    e.px = e.x; e.py = e.y;
    e.vx += ax * k; e.vy += ay * k; e.x += e.vx * DT; e.y += e.vy * DT;
  }

  apart() {                                        // nobody stands on anybody
    const on = this.ents.filter(e => e.on && e !== this.downed);
    for (let i = 0; i < on.length; i++) for (let j = i + 1; j < on.length; j++) {
      const a = on[i], b = on[j], dx = b.x - a.x, dy = b.y - a.y, min = a.side === b.side ? 2.8 : 2.4, d = hyp(dx, dy);
      if (d >= min || (a.order && b.order)) continue;
      const push = (min - d) * .3, ux = d ? dx / d : 1, uy = d ? dy / d : 0;
      if (!a.order && a !== this.holder) { a.x -= ux * push; a.y -= uy * push; }
      if (!b.order && b !== this.holder) { b.x += ux * push; b.y += uy * push; }
    }
    for (const e of on) {                          // and no nudge makes anyone faster than a man
      const d = hyp(e.x - e.px, e.y - e.py), top = 1.2;
      if (d > top) { e.x = e.px + (e.x - e.px) * top / d; e.y = e.py + (e.y - e.py) * top / d; }
    }
  }

  roll() {
    const b = this.b, f = b.fly;
    if (f) {
      f.t += DT;
      const k = Math.min(1, f.t / f.T), s = f.h || f.hard ? k : 1 - Math.pow(1 - k, 1.35);
      b.x = lerp(f.x0, f.x1, s); b.y = lerp(f.y0, f.y1, s); b.z = Math.max(0, lerp(f.z0, f.z1, k) + 4 * f.h * k * (1 - k));
      if (k >= 1) b.fly = null;
    } else if (this.holder) {
      const e = this.holder, v = hyp(e.vx, e.vy), side = e.side ? -1 : 1, ux = v > .8 ? e.vx / v : side, uy = v > .8 ? e.vy / v : 0;
      const dx = e.x + ux * 1.5 - b.x, dy = e.y + uy * 1.5 - b.y, k = Math.min(.6, 1.6 / (hyp(dx, dy) || 1));   // to his feet, no faster than a pass
      b.x += dx * k; b.y += dy * k; b.z *= .4;
      b.x = clamp(b.x, .4, L - .4);
    } else b.z *= .6;
  }

  film() {
    const T = this.track, f = T.frames, o = f * T.width;
    if (f + 1 >= T.room) T.grow(T.room * 2);
    for (const e of this.ents) { T.pos[o + e.i * 2] = e.on ? this.flip ? L - e.x : e.x : NaN; T.pos[o + e.i * 2 + 1] = e.on ? this.flip ? W - e.y : e.y : NaN; }
    const q = o + T.n * 2;
    T.pos[q] = this.flip ? L - this.b.x : this.b.x; T.pos[q + 1] = this.flip ? W - this.b.y : this.b.y; T.pos[q + 2] = this.b.z;
    T.ball[f] = this.holder && !this.b.fly ? this.holder.i : -1;
    T.down[f] = this.downed ? this.downed.i : -1;
    T.cut[f] = this.jump ? 1 : 0; this.jump = false;
    T.live[f] = (f ? T.live[f - 1] : 0) + (this.dead ? 0 : 1);
    T.frames++;
  }

  // ---------------------------------------------------------------------------------------------- moving the ball
  kick(x, y, T, { z = 0, h = 0, hard = false } = {}) {       // the ball leaves for a point (world), there in T seconds
    const b = this.b;
    this.holder = null;
    b.fly = { x0: b.x, y0: b.y, z0: b.z, x1: x, y1: y, z1: z, T: Math.max(DT, T), t: 0, h, hard };
  }
  *wait(s) { for (let n = Math.round(s / DT); n > 0; n--) yield; }
  *until(ok, max) { for (let n = Math.round(max / DT); n > 0 && !ok(); n--) yield; }
  *flight() { while (this.b.fly) yield; }

  *collect(e, max = 6) {                            // he goes to the ball and has it
    if (this.holder === e) return;
    this.holder = null;
    e.order = { x: this.b.x, y: this.b.y, v: this.top(e), acc: 14 };
    yield* this.until(() => hyp(e.x - this.b.x, e.y - this.b.y) < 1.3, max);
    if (hyp(e.x - this.b.x, e.y - this.b.y) > 3) this.jump = true;
    e.order = null; this.give(e);
  }

  // a pass from the man on the ball to a team-mate, into his path; it always gets there
  *pass(to, { X = null, Y = null, high = null, v = null, keep = false } = {}) {
    const from = this.holder;
    if (!from || from === to) return;
    const s = to.side, d0 = this.dist(from, to), loft = high ?? (d0 > 27 || (d0 > 19 && this.chance(.3)));
    const speed = v || (loft ? 17 : clamp(11 + d0 * .28, 12, 19));
    let T = Math.max(.35, d0 / speed), x, y;
    if (X != null) { x = this.X(s, X); y = this.Y(s, Y); }
    else { x = to.x + to.vx * T * .6 + (s ? -1 : 1) * 1.2; y = to.y + to.vy * T * .6; }
    x = clamp(x, 1.5, L - 1.5); y = clamp(y, 1.5, W - 1.5);
    T = Math.max(.35, hyp(x - this.b.x, y - this.b.y) / speed);
    const run = hyp(x - to.x, y - to.y), can = Math.max(1, this.top(to) * T * .82 - .4);
    if (run > can) {                               // farther than he can get: a softer, longer ball, or a shorter run
      if (loft && run < this.top(to) * 2.4 * .82) T = Math.max(T, (run + .4) / (this.top(to) * .82));
      else { x = to.x + (x - to.x) * can / run; y = to.y + (y - to.y) * can / run; }
      T = Math.max(T, hyp(x - this.b.x, y - this.b.y) / speed);
    }
    to.order = { x, y, v: this.top(to), acc: 12 };
    this.kick(x, y, T, { h: loft ? clamp(T * T * 1.7, 1.2, 7) : 0 });
    yield* this.flight();
    yield* this.until(() => hyp(to.x - x, to.y - y) < 1.3, 3);
    if (!keep) to.order = null;
    this.give(to);
  }

  *dribble(e, s, X = null, Y = null, v = 4.6) {
    if (X == null) {
      X = this.ax(e) + v * s; Y = this.ay(e);
      const o = this.near(1 - e.side, e.x + (e.side ? -3 : 3), e.y);
      if (o && this.dist(o, e) < 7) { Y += (this.ay(e) - this.ay(o, e.side) >= 0 ? 1 : -1) * 3.5; X -= v * s * .55; }
      if (X > 88) X = 88;
    }
    this.go(e, clamp(X, 3, L - 2), clamp(Y, 3, W - 3), v);
    yield* this.until(() => hyp(e.order.x - e.x, e.order.y - e.y) < .6, s);
    e.order = null;
  }

  // the team-mate to play it to: free, not too far, and forward as much as `up` asks
  mate(e, up, not = null) {
    let best = null, top = -1e9;
    const foes = this.team(1 - e.side);
    for (const m of this.ents) {
      if (!m.on || m.going || m.side !== e.side || m === e || m === not || this.downed === m) continue;
      if (m.line === "GK" && (this.ax(e) > 32 || up > .1)) continue;
      const d = this.dist(e, m);
      if (d < 5 || d > 42) continue;
      let open = 9, lane = 5;
      const dx = m.x - e.x, dy = m.y - e.y;
      for (const f of foes) {
        open = Math.min(open, this.dist(f, m));
        const k = clamp(((f.x - e.x) * dx + (f.y - e.y) * dy) / (d * d), 0, 1);
        lane = Math.min(lane, hyp(e.x + dx * k - f.x, e.y + dy * k - f.y) + (k < .08 ? 3 : 0));
      }
      const v = open * .45 + Math.min(lane, 3) * 1.1 + (this.ax(m) - this.ax(e)) * up - Math.abs(d - 14) * .09 - (m.line === "GK" ? 2 : 0) + this.rnd() * 2.6;
      if (v > top) { top = v; best = m; }
    }
    return best || this.near(e.side, e.x, e.y, e);
  }

  // the other side takes the ball: a pass cut out, a tackle, or a ball out of play and a throw-in
  *lose() {
    const e = this.holder, foe = 1 - e.side, kind = this.rnd();
    if (kind < .45) {                              // tackled
      const p = this.near(foe, e.x, e.y);
      if (this.dist(p, e) < 12) {
        p.order = { x: e.x, y: e.y, v: this.top(p) }; e.order = null; e.slow = 2;
        for (let n = 0; n < 22 && this.dist(p, e) > 1.6; n++) { p.order.x = e.x; p.order.y = e.y; yield; }
        if (this.dist(p, e) <= 2.4) { this.kick(p.x + p.vx * .15, p.y + p.vy * .15, .2); yield* this.flight(); p.order = null; e.slow = .9; this.give(p); return; }
        p.order = null;
      }
    }
    const m = this.mate(e, .1), dx = m.x - e.x, dy = m.y - e.y, d = hyp(dx, dy);
    if (kind > .84 && Math.abs(this.b.y - MID) > 14 && this.ax(e) < 92) {          // out for a throw-in
      const out = this.b.y < MID ? -1.2 : W + 1.2, x = clamp(e.x + (e.side ? -1 : 1) * this.r(4, 11), 6, L - 6);
      this.kick(x, out, Math.max(.5, hyp(x - e.x, out - e.y) / 13));
      yield* this.flight();
      const t = this.near(foe, x, out);
      this.side = foe; this.dead = true;
      t.order = { x, y: out < 0 ? -.3 : W + .3, v: this.top(t) };
      yield* this.until(() => hyp(t.x - x, t.y - out) < 1.4, 4.5);
      this.b.x = t.x; this.b.y = t.y; t.order = null;
      yield* this.wait(.4);
      this.give(t);
      yield* this.pass(this.near(foe, x + (foe ? -5 : 5), out < 0 ? 9 : W - 9, t), { high: true, v: 11 });
      return;
    }
    let who = null, at = 0, bx = 0, by = 0;        // cut out: the man who can reach the pass soonest before it arrives
    const v = clamp(11 + d * .28, 12, 19);
    for (const f of this.field(foe)) for (let k = .95; k > .25; k -= .1) {
      const x = e.x + dx * k, y = e.y + dy * k;
      if (hyp(f.x - x, f.y - y) - .8 < this.top(f) * .8 * (d * k / v) && k > at) { who = f; at = k; bx = x; by = y; break; }
    }
    if (!who) { who = this.near(foe, m.x, m.y); bx = lerp(m.x, who.x, .8); by = lerp(m.y, who.y, .8); }
    m.order = { x: bx, y: by, v: 5 }; who.order = { x: bx, y: by, v: this.top(who), acc: 14 };
    this.kick(bx, by, Math.max(.4, hyp(bx - e.x, by - e.y) / v));
    yield* this.flight();
    m.order = null; yield* this.collect(who);
  }

  *win(side) {                                     // the ball is this side's
    if (!this.holder) { const e = this.near(side, this.b.x, this.b.y); yield* this.collect(e); }
    for (let n = 0; n < 3 && this.holder.side !== side; n++) yield* this.lose();
    if (this.holder.side !== side) yield* this.collect(this.near(side, this.b.x, this.b.y));
  }

  // ordinary play: keep the ball, move it, lose it, for about s seconds. Nobody shoots.
  *play(s) {
    const end = this.t + s;
    while (this.t < end) {
      if (!this.holder) yield* this.collect(this.near(this.side, this.b.x, this.b.y));
      const e = this.holder, st = this.play_[e.side], X = this.ax(e), due = e.side === 0 ? this.owed : -this.owed;
      if (this.chance(.02) && e.line !== "GK") this.cue("onball", e.side, e, { X });
      if (e.line === "GK") yield* this.wait(this.r(.4, .9)); else yield* this.dribble(e, due > 3 ? this.r(.7, 1.7) : due < -3 ? this.r(.25, .6) : this.r(.35, 1.15));
      const slack = clamp(-due / 4, 0, .8);        // more of the ball than the engine gave them: they lose it sooner
      if (this.chance(clamp((due > 3 ? .01 : due > 0 ? .04 : .13) + slack + (X > 82 && due < 6 ? .3 : 0), .01, .85))) { yield* this.lose(); this.wings(); continue; }
      yield* this.pass(this.mate(e, X > 78 ? -.06 : lerp(.13, .04, st.build)));
    }
  }
  wings() {                                        // one full-back at a time goes forward with the attack
    for (const e of this.ents) e.push = 0;
    const b = this.field(this.side).filter(e => e.line === "DF" && WIDE.has(e.role));
    if (b.length) this.pick(b).push = 1;
  }

  // ---------------------------------------------------------------------------------------------- set scenes
  // everybody at once to where the scene wants them (the picture cuts, as television does)
  cutTo(place) {
    for (const e of this.ents) if (e.on) {
      e.order = null; e.slow = 0; e.vx = e.vy = 0;
      const p = place.get(e);
      if (p) { e.x = this.X(p[2] ?? e.side, p[0]); e.y = this.Y(p[2] ?? e.side, p[1]); }
    }
    this.downed = null; this.jump = true; this.look = null; this.press = [[], []];
  }
  shape(ballX, ballY, side) {                      // the formations as they stand with the ball there and side having it
    this.side = side; this.b.x = this.X(side, ballX); this.b.y = this.Y(side, ballY); this.b.z = 0; this.b.fly = null; this.holder = null;
    this.press = [[], []];
    this.look = [{ last: 200 }, { last: 200 }];
    const out = new Map();
    for (const e of this.ents) if (e.on) { const [x, y] = this.tactical(e); out.set(e, [x, y]); }
    return out;
  }

  *kickoff(side) {
    const place = this.shape(L / 2, MID, side);
    for (const [e, p] of place) if (e.line !== "GK") {
      const at = e.at;
      place.set(e, [Math.min(14 + (73 - at.y) / 58 * 34, 47), at.x / 100 * W * .92 + W * .04]);
      if (e.side !== side && hyp(L / 2 - place.get(e)[0], place.get(e)[1] - MID) < 9.6) place.get(e)[0] = L / 2 - 10;
    }
    const two = this.field(side).sort((a, b) => place.get(b)[0] - place.get(a)[0] || Math.abs(place.get(a)[1] - MID) - Math.abs(place.get(b)[1] - MID));
    if (two[0]) place.set(two[0], [L / 2 - .6, MID]);
    this.cutTo(place);
    this.dead = true;
    this.cue("kickoff", side, two[0]);
    for (const e of this.ents) if (e.on) e.order = { x: e.x, y: e.y, v: 1 };
    yield* this.wait(.9);
    this.free();
    this.give(two[0]);
    yield* this.pass(this.near(side, this.X(side, 38), this.Y(side, MID + this.r(-6, 6)), two[0]), { high: false });
  }

  // after a shot that ended the move
  *loose(side, X, Y, fast = 11) {                  // the ball runs to a point (X, Y in side's frame) and that side clears it up
    const x = this.X(side, X), y = this.Y(side, Y), e = this.near(side, x, y);
    e.order = { x, y, v: this.top(e) };
    this.kick(x, y, Math.max(.4, hyp(x - this.b.x, y - this.b.y) / fast));
    yield* this.flight();
    yield* this.collect(e);
  }
  *goalKick(side) {
    const g = this.keeper(side);
    this.dead = true; this.side = side;
    yield* this.wait(1);
    const place = this.shape(6, MID + this.pick([-5, 5]), side), bx = this.b.x, by = this.b.y;
    for (const [, p] of place) p[0] = Math.max(p[0], 4);
    place.set(g, [4.4, this.Y(side, by)]);
    for (const e of this.field(1 - side)) { const p = place.get(e); p[0] = Math.min(p[0] + 4, 84); }
    this.cutTo(place); this.b.x = bx; this.b.y = by; this.side = side;
    yield* this.wait(.7);
    this.give(g);
    const long = this.chance(lerp(.85, .15, this.play_[side].build));
    if (long) {
      const m = this.near(side, this.X(side, this.r(50, 62)), this.Y(side, this.r(18, 50)));
      yield* this.pass(m, { high: true, v: 22 });
      if (this.chance(.45)) yield* this.lose();
    } else yield* this.pass(this.mate(g, 0));
  }
  *deflectOut(side) {                              // off a defender or the keeper and behind: a corner for side
    const y = this.Y(side, this.b.y), up = Math.abs(y - MID) < 1 ? this.pick([-1, 1]) : Math.sign(y - MID);
    let Y = MID + up * this.r(8.5, 17);
    // the line it crosses must be well outside the posts even when it comes from in front of goal
    const X0 = this.X(side, this.b.x), k = (L - X0) / Math.max(.1, L + 2 - X0);
    if (Math.abs(lerp(y, Y, k) - MID) < POST + 1) Y = MID + up * 26;
    this.kick(this.X(side, L + 2), this.Y(side, Y), Math.max(.4, hyp(L + 2 - X0, Y - y) / 14), { h: .5 });
    yield* this.flight();
    this.dead = true;
    return up;
  }

  // ---------------------------------------------------------------------------------------------- a shot
  // how: goal, saved, wide, over, post, blocked. then: "corner" when the engine gives one straight after it.
  *shoot(e, how, q, { head = false, then = "", hop = 0, stat = {}, free = false, kx = null, aim = 0 } = {}) {
    const s = e.side, foe = 1 - s, g = this.keeper(foe), b = this.b;
    if (this.dist(e, b) > 2.6) { this.holder = null; e.order = { x: b.x, y: b.y, v: this.top(e), acc: 14 }; yield* this.until(() => this.dist(e, b) < 1.6, 2.5); e.order = null; }
    const X0 = this.X(s, b.x), Y0 = this.Y(s, b.y), v = (head ? 15 : 22) + this.r(0, 5);
    if (head) b.z = 2;
    const shot = (X, Y, Z, h = 0) => { const T = Math.max(.25, hyp(X - X0, Y - Y0) / v); this.kick(this.X(s, X), this.Y(s, Y), T, { z: Z, h: h || (X0 < 80 ? .5 : 0), hard: true }); return T; };
    const gy = this.ay(g, s), far = gy >= MID ? -1 : 1, mate = this.follow;
    if (mate && mate !== e && mate.on) { this.go(mate, L - 11, MID + this.r(-6, 6), this.top(mate), s); mate.order.acc = 14; }
    this.cue("shoot", s, e, { q, head, src: stat.src });
    const done = { q, side: s, by: e.i, ...stat };
    const inside = how === "goal" || how === "net", KX = kx ?? L - 1.1;
    if (inside || how === "wide" || how === "over" || how === "post") {
      const near = aim || Math.sign(this.r(-1, 1.6)) * far || far;
      let Y, Z, X = L + 1.3;
      if (inside) { Y = MID + near * this.r(1.1, 3.15); Z = head ? this.r(.4, 2) : this.pick([this.r(.1, .5), this.r(.3, 2.1)]); }
      else if (how === "post") { Y = MID + near * POST; Z = this.r(.2, 2); X = L - .1; }
      else if (how === "over" || this.chance(.35)) { how = how === "over" ? "over" : "wide"; done.over = true; Y = MID + this.r(-4.5, 4.5); Z = this.r(3.3, 5); X = L + 3; }
      else { Y = MID + near * this.r(5.4, 9.5); Z = this.r(.1, 2.2); X = L + 3; }
      const k = (L - X0) / (X - X0);               // aimed so that it crosses the line at (Y, Z)
      const Ye = how === "post" ? Y : Y0 + (Y - Y0) / k, h = Math.max(hop, X0 < 80 ? .5 : 0);
      const Ze = how === "post" ? Z : Math.max(0, (Z - b.z * (1 - k) - 4 * h * k * (1 - k)) / k);
      const T = shot(X, Ye, Ze, h);
      const reach = Math.abs(Y - gy);              // he goes the right way, and is beaten by a yard
      if (!aim) this.go(g, KX, inside ? gy + Math.sign(Y - gy) * Math.max(0, reach - 1.25) : gy + (clamp(Y, MID - 3, MID + 3) - gy) * .7, clamp((reach - 1) / T, 3, 9.5), s);
      if (g.order) g.order.acc = 30;
      if (inside) {
        yield* this.until(() => this.X(s, b.x) >= L, 4);
        this.cue(how, s, e, done);
        yield* this.flight();
        g.order = null; this.dead = true;
        return how;
      }
      if (how === "post") {
        yield* this.flight();
        this.cue("post", s, e, done);
        g.order = null;
        if (then === "corner") return { up: yield* this.deflectOut(s) };
        yield* this.loose(foe, this.r(9, 17), clamp(this.Y(foe, this.Y(s, MID + near * this.r(5, 15))), 8, 60), 12);
        return "play";
      }
      yield* this.until(() => this.X(s, b.x) >= L, 4);
      this.cue("wide", s, e, done);
      yield* this.flight();
      g.order = null; this.dead = true;
      return "out";
    }
    if (how === "saved") {
      let Y = MID + far * this.r(-1.5, 2.9), Xs = kx != null ? Math.max(X0 + 2.5, kx) : L - this.r(.9, 1.7);
      const T0 = hyp(Xs - X0, Y - Y0) / v, can = 9 * T0 + .7;
      if (Math.abs(Y - gy) > can) Y = gy + Math.sign(Y - gy) * can;
      Y = clamp(Y, MID - 3.4, MID + 3.4);
      if (kx != null) Y = clamp(lerp(Y0, Y, (Xs - X0) / (L - X0)), gy - can, gy + can);      // off his line he is in the ball's way sooner
      const Z = this.r(.2, 1.9);
      this.go(g, Xs, Y, 11, s); g.order.acc = 45;
      shot(Xs - .35, Y, Z, hop);
      yield* this.flight();
      this.cue("save", s, g, done);
      if (then === "corner") { const up = yield* this.deflectOut(s); g.order = null; return { up }; }
      if (then === "rebound") {                    // he can only parry it, and an attacker is there first
        this.kick(this.X(s, L - this.r(6.5, 11)), this.Y(s, clamp(Y + this.pick([-1, 1]) * this.r(3, 8), MID - 13, MID + 13)), .7, { h: .8 });
        yield* this.flight(); g.order = null;
        return "play";
      }
      if (!this.rules.hold) { yield* this.loose(foe, this.r(9, 16), clamp(MID + this.pick([-1, 1]) * this.r(9, 18), 8, 60), 10); g.order = null; }
      else if (this.chance(.62)) { this.give(g); b.z = .6; yield* this.wait(.9); g.order = null; }
      else { yield* this.loose(foe, this.r(9, 16), clamp(MID + this.pick([-1, 1]) * this.r(9, 18), 8, 60), 10); g.order = null; }
      return "play";
    }
    // blocked: a defender between him and the goal
    const dG = Math.max(1, hyp(L - X0, MID - Y0)), step = free ? 9.15 : Math.min(this.r(2.2, 3.4), dG * .5);
    const Xb = X0 + (L - X0) / dG * step, Yb = Y0 + (MID - Y0) / dG * step, d = this.near(foe, this.X(s, Xb), this.Y(s, Yb));
    this.go(d, Xb, Yb, this.top(d) + 1, s); d.order.acc = 25;
    if (!free) yield* this.until(() => hyp(this.ax(d, s) - Xb, this.ay(d, s) - Yb) < 1.6, .9);
    this.kick(this.X(s, Xb - .3), this.Y(s, Yb), Math.max(.15, hyp(Xb - this.X(s, b.x), Yb - this.Y(s, b.y)) / v), { z: this.r(.2, 1), hard: true });
    yield* this.flight();
    this.cue("block", s, d, done);
    d.order = null;
    if (then === "corner") return { up: yield* this.deflectOut(s) };
    yield* this.loose(foe, clamp(L - Xb + this.r(4, 12), 6, 60), clamp(W - Yb + this.r(-10, 10), 6, 62), 10);
    return "play";
  }

  *after(end, side, scorer) {                      // what follows a shot by side
    if (end === "goal") {
      this.cue("celebrate", side, scorer);
      const Y = this.b.y < MID ? this.Y(side, 5) : this.Y(side, W - 5), mates = this.field(side).filter(e => e !== scorer).sort((a, b) => this.dist(a, scorer) - this.dist(b, scorer));
      if (scorer && scorer.on && scorer.side === side) this.go(scorer, 97, Y, 6.5);
      mates.slice(0, 5).forEach((e, k) => this.go(e, 94 + 2.2 * Math.cos(k * 1.3), Y + (Y < MID ? 1 : -1) * (2 + 2.2 * Math.sin(k * 1.3)), 6.2));
      yield* this.wait(3.4);
      this.free();
      yield* this.kickoff(1 - side);
    } else if (end === "net") {                    // they run off, not knowing yet whether it counts
      const Y = this.b.y < MID ? this.Y(side, 9) : this.Y(side, W - 9);
      if (scorer && scorer.on && scorer.side === side) this.go(scorer, 95, Y, 5);
      this.field(side).filter(e => e !== scorer).sort((a, b) => this.dist(a, scorer) - this.dist(b, scorer)).slice(0, 3).forEach((e, k) => this.go(e, 91 - k * 2, Y + (Y < MID ? 3 : -3), 4.5));
      yield* this.wait(1.5);
      this.free();
    } else if (end === "out") yield* this.goalKick(1 - side);
  }

  // ---------------------------------------------------------------------------------------------- how a chance is made
  spot(q, head, far) {                             // from where: the better the chance, the nearer and the more central
    const d = far ? this.r(18.5, 26) : far === false && q < .1 ? this.r(12, 15.5) : head ? this.r(6.5, 10.5) : q >= .5 ? this.r(6.5, 9) : q >= .3 ? this.r(8, 12) : q >= .1 ? this.r(11, 16) : this.r(18, 26);
    const a = this.r(-1, 1) * (q >= .3 ? .45 : q >= .1 ? .75 : .65);
    return [L - d * Math.cos(a), MID + d * Math.sin(a)];
  }
  *bringUp(side, X) {                              // the ball gets to about X, by quick passes
    yield* this.win(side);
    for (let n = 0; n < 6; n++) {
      const e = this.holder, x = this.ax(e);
      if (x >= X) return;
      if (e.line !== "GK") yield* this.dribble(e, this.r(.3, .7), null, null, 6);
      if (this.ax(this.holder) >= X) return;
      const ahead = this.field(side).filter(m => m !== e && this.ax(m) > x + 6 && this.dist(m, e) < 45).sort((a, b) => Math.abs(this.ax(a) - x - 22) - Math.abs(this.ax(b) - x - 22));
      yield* this.pass(ahead.length ? ahead[Math.floor(this.rnd() * Math.min(3, ahead.length))] : this.mate(e, .2), { high: this.chance(.2) ? true : null });
    }
  }
  onside(side, X) { this.watch(); return Math.min(X, Math.max(this.look[1 - side].last, this.X(side, this.b.x)) - .7); }

  *openShot(a, then) {
    const s = a.side, e = this.byId.get(a.p);
    let p = a.assist ? this.byId.get(a.assist) : null;
    // the engine names the passer of goals only; the other shots get one too, or the picture would give the end away
    if (!p && a.how !== "goal" && this.chance(.75)) p = this.pick(this.field(s).filter(m => m !== e && (m.line !== "DF" || WIDE.has(m.role)))) || null;
    if (this.follow && this.follow !== e && this.follow !== p) this.go(this.follow, 82, MID + this.r(-9, 9), 7);
    const cross = p && p !== e && a.q > .05 && !a.far && (WIDE.has(p.role) ? this.chance(.65) : this.chance(.12)), head = cross && this.chance(.6);
    let [X, Y] = this.spot(a.q, head, a.far);
    if (p && p !== e && p.on) {
      const side = WIDE.has(p.role) ? (/^L/.test(p.role) ? -1 : 1) : this.pick([-1, 1]);
      const Xp = cross ? this.r(90, 99) : clamp(X - this.r(5, 13), 55, 97), Yp = cross ? MID + side * this.r(22, 28) : clamp(Y + side * this.r(7, 15), 6, 62);
      this.go(e, this.onside(s, X - 7), Y - side * 2, this.top(e) * .9);
      this.go(p, Xp - 9, Yp, this.top(p) * .9);
      yield* this.bringUp(s, cross ? 60 : 52);
      if (this.holder !== p) {
        this.go(e, this.onside(s, X - 6), Y, this.top(e) * .9);
        yield* this.until(() => this.dist(p, this.holder) < 38, 2.5);
        yield* this.pass(p, { X: Math.min(Xp - 3, this.onside(s, 200) + 4), Y: Yp });
      }
      this.go(p, Xp, Yp, 6.5);
      this.go(e, this.onside(s, X - 4), Y, this.top(e));
      const v = cross ? 17 : 15;
      yield* this.until(() => hyp(this.ax(e) - X, this.ay(e) - Y) < this.top(e) * .8 * hyp(this.ax(p) - X, this.ay(p) - Y) / v + .5 && hyp(this.ax(p) - Xp, this.ay(p) - Yp) < 3, 4);
      if (cross) this.cue("cross", s, p); else this.cue("through", s, p, { to: e.i });
      yield* this.pass(e, { X, Y, high: cross, v, keep: true });
      p.order = null; e.order = null;
      if (!head) yield* this.wait(.2);
    } else {                                       // on his own: he gets it some way out and carries it there
      const from = Math.sign(this.r(-1, 1)) || 1, Xr = clamp(X - this.r(7, 13), 50, 95), Yr = clamp(Y + from * this.r(3, 9), 6, 62);
      this.go(e, this.onside(s, Xr), Yr, this.top(e) * .9);
      yield* this.bringUp(s, 50);
      if (this.holder !== e) {
        yield* this.until(() => this.dist(e, this.holder) < 34, 3);
        yield* this.pass(e, { X: Xr, Y: Yr });
      }
      this.cue("run", s, e);
      yield* this.dribble(e, 4, X, Y, 6.6);
    }
    this.hold();
    const end = yield* this.shoot(e, a.how, a.q, { head, then, stat: { src: a.src, assist: a.assist && p ? p.i : -1 } });
    return end;
  }
  *rebound(a) {                                    // the ball the keeper has just parried
    const e = this.byId.get(a.p), b = this.b;
    this.go(e, this.X(a.side, b.x), this.Y(a.side, b.y), this.top(e) + 1); e.order.acc = 18;
    yield* this.until(() => this.dist(e, b) < 1.5, 3);
    e.order = null;
    return yield* this.shoot(e, a.how, a.q, { then: a.then, stat: { src: "rebound", assist: -1 } });
  }
  hold() { for (const e of this.ents) if (e.on && e !== this.holder) e.order = null; }

  // the box at a dead ball: the attackers he can aim at, their markers, the rest behind the ball
  crowd(side, ball, X, Y, shooter, taker) {
    const place = new Map(), foe = 1 - side, tall = e => (e.line === "DF" && !WIDE.has(e.role) ? 3 : e.line === "FW" ? 2.5 : WIDE.has(e.role) && e.line === "DF" ? 0 : 1);
    const men = this.field(side).filter(e => e !== taker && e !== shooter).sort((a, b) => tall(b) - tall(a));
    const box = [[95, 30], [96.5, 38], [93, 35], [97, 32.5], [92, 40]], edge = [[84, 27], [85, 41]], back = [[60, 24], [58, 44], [66, 34]];
    if (shooter) place.set(shooter, [clamp(X - this.r(4, 7), 80, 101), clamp(Y + this.r(-4, 4), 24, 44)]);
    const spots = [...box.slice(0, shooter ? 4 : 5), ...edge, ...back];
    men.forEach((e, k) => { const q = spots[k] || [62, 20 + 8 * k]; place.set(e, [q[0] + this.r(-1, 1), q[1] + this.r(-1, 1)]); });
    if (taker) place.set(taker, ball);
    place.set(this.keeper(side), [14, MID]);
    const mark = [...place].filter(([e, p]) => e !== taker && p[0] > 80).map(([, p]) => p), them = this.field(foe).sort((a, b) => tall(b) - tall(a));
    them.forEach((e, k) => {
      const m = mark[k], q = m ? [m[0] + 2.4, m[1] + (MID - m[1]) * .1 + this.r(-.8, .8)] : [[L - 2, 31], [L - 2, 37], [66, 30], [70, 42], [86, 34]][k - mark.length] || [80, 34];
      place.set(e, [q[0], q[1], side]);
    });
    place.set(this.keeper(foe), [L - 1.2, MID, side]);
    return place;
  }
  // nobody hides anybody in a crowd; the taker, the keepers and the wall (still) keep their places
  spread(still) {
    const on = this.ents.filter(e => e.on), fixed = e => e.line === "GK" || still.includes(e);
    for (let n = 0; n < 12; n++) for (let i = 0; i < on.length; i++) for (let j = i + 1; j < on.length; j++) {
      const a = on[i], b = on[j], fa = fixed(a), fb = fixed(b), dx = b.x - a.x, dy = b.y - a.y, d = hyp(dx, dy);
      if (d >= 2.7 || (fa && fb)) continue;
      const push = (2.7 - d) / (fa || fb ? 1 : 2), ux = d > .1 ? dx / d : 0, uy = d > .1 ? dy / d : 1;
      if (!fa) { a.x -= ux * push; a.y -= uy * push; }
      if (!fb) { b.x += ux * push; b.y += uy * push; }
    }
  }
  *deadBall(side, ball, place, taker, wait = 1, still = null) {  // everybody in his place, the ball on its spot, the taker behind it
    this.cutTo(place);
    if (still) this.spread([taker, ...still]);
    this.side = side; this.holder = null; this.b.fly = null; this.dead = true;
    this.b.x = this.X(side, ball[0]); this.b.y = this.Y(side, ball[1]); this.b.z = 0;
    for (const e of this.ents) if (e.on) e.order = { x: e.x + this.r(-.8, .8), y: e.y + this.r(-.8, .8), v: 1.2 };
    yield* this.wait(wait);
    if (taker) { taker.order = { x: this.b.x, y: this.b.y, v: 5 }; yield* this.until(() => hyp(taker.x - this.b.x, taker.y - this.b.y) < 1, 1.2); taker.order = null; this.holder = taker; }
    this.dead = false;
  }

  *corner(a, shot, up) {                           // a: the engine's corner; shot: what came of it (or none)
    const s = a.side, t = this.byId.get(a.p), foe = 1 - s;
    if (!up) {                                     // how it was won: a cross turned behind
      yield* this.bringUp(s, 66);
      up = this.Y(s, this.b.y) < MID ? -1 : 1;
      const w = this.holder;
      yield* this.dribble(w, 2.2, this.r(86, 95), MID + up * this.r(20, 27), 7);
      const X = this.ax(w) + 4, Y = this.ay(w) - up * 4, d = this.near(foe, this.X(s, X), this.Y(s, Y));
      this.go(d, X, Y, this.top(d), s);
      yield* this.until(() => hyp(this.ax(d, s) - X, this.ay(d, s) - Y) < 1.5, 1.6);
      this.kick(d.x, d.y, Math.max(.25, this.dist(d, this.b) / 20), { z: .5 });
      yield* this.flight();
      d.order = null;
      up = yield* this.deflectOut(s);
    }
    this.cue("corner", s, t);
    yield* this.wait(.7);
    const ball = [L - .5, up < 0 ? .5 : W - .5], e = shot ? this.byId.get(shot.p) : null;
    const X = L - this.r(6, 10), Y = MID + this.r(-5, 5), short = e === t;
    yield* this.deadBall(s, ball, this.crowd(s, ball, X, Y, short ? null : e, t), t, 1.1, []);
    if (shot && !short) {
      yield* this.pass(e, { X, Y, high: true, v: 19, keep: true });
      this.hold(); e.order = null;
      return yield* this.shoot(e, shot.how, shot.q, { head: true, then: shot.then, stat: { src: "corner", assist: shot.assist ? this.byId.get(shot.assist).i : -1 } });
    }
    if (shot) {                                    // the taker himself: played short and back to him
      const m = this.near(s, t.x, t.y, t);
      yield* this.pass(m, { high: false });
      this.go(t, 88, MID + up * 13, 6.5);
      yield* this.wait(1.1);
      yield* this.pass(t, { X: 89, Y: MID + up * 12 });
      this.hold();
      return yield* this.shoot(t, shot.how, shot.q, { then: shot.then, stat: { src: "corner", assist: -1 } });
    }
    const g = this.keeper(foe);
    if (this.chance(.35)) {                        // the keeper comes and takes it
      this.go(g, L - 4, MID + up * 1.5, 7, s);
      this.kick(this.X(s, L - 4.3), this.Y(s, MID + up * 1.5), 1.5, { z: 2, h: 5 });
      yield* this.flight(); g.order = null; this.give(g); this.cue("claimed", foe, g);
      this.free(); yield* this.wait(.8);
      return "play";
    }
    const d = this.near(foe, this.X(s, X), this.Y(s, Y));
    this.go(d, X, Y, 6, s);
    this.kick(this.X(s, X), this.Y(s, Y), 1.4, { z: 2, h: 5 });
    yield* this.flight();
    this.cue("cleared", foe, d);
    this.free();
    const x = this.X(s, this.r(70, 80)), y = this.Y(s, clamp(MID + this.r(-22, 22), 6, 62)), c = this.near(foe, x, y);
    this.kick(x, y, 1.2, { h: 4 });
    c.order = { x, y, v: this.top(c) };
    yield* this.flight();
    yield* this.collect(c);
    return "play";
  }

  *freeKick(a, fouled) {                           // a direct free kick at goal
    const s = a.side, t = this.byId.get(a.p), foe = 1 - s, Y = clamp(MID + this.r(-15, 15), 16, 52), X = L - Math.sqrt(Math.max(40, this.r(20, 27) ** 2 - (Y - MID) ** 2));
    if (!fouled) yield* this.quietFoul(s, X, Y);
    this.cue("freekick", s, t, { shot: true });
    const place = this.crowd(s, [X - 3, Y - 1.5], 93, MID, null, t), d = hyp(L - X, MID - Y), ux = (L - X) / d, uy = (MID - Y) / d;
    const wall = this.field(foe).sort((p, q) => this.ax(p) - this.ax(q)).slice(-4);
    [...place].forEach(([e, p]) => { if (e !== t && p[0] > 80 && e.line !== "GK") { p[0] = clamp(p[0], 84, 90); if (hyp(p[0] - X, p[1] - Y) < 10) p[1] += p[1] < Y ? -8 : 8; p[1] = clamp(p[1], 12, 56); } });
    wall.forEach((e, k) => place.set(e, [X + ux * 9.15 - uy * (k - 1.5) * 1.7, Y + uy * 9.15 + ux * (k - 1.5) * 1.7, s]));
    place.set(this.keeper(foe), [L - 1.2, MID + (Y < MID ? .9 : -.9), s]);
    yield* this.deadBall(s, [X, Y], place, t, 1.5, wall);
    return yield* this.shoot(t, a.how, a.q, { then: a.then, hop: a.how === "blocked" ? 0 : 1.5, free: true, stat: { src: "fk", assist: -1 } });
  }
  *setPiece(a, fouled) {                           // a free kick or a long throw into the box, a header
    const s = a.side, e = this.byId.get(a.p), up = this.pick([-1, 1]), ball = [this.r(70, 82), MID + up * this.r(17, 25)];
    let t = a.assist ? this.byId.get(a.assist) : null;
    if (!t || t === e) t = this.field(s).filter(m => m !== e).sort((p, q) => (q.line === "MF") - (p.line === "MF"))[0];
    if (!fouled) yield* this.quietFoul(s, ball[0], ball[1]);
    this.cue("freekick", s, t, { shot: false });
    const X = L - this.r(7, 11), Y = MID + this.r(-5, 5), place = this.crowd(s, [ball[0] - 2.5, ball[1] + up], X, Y, e, t);
    for (const [m, p] of place) if (p[0] > 86 && m.line !== "GK") p[0] = Math.min(p[0], p[2] == null ? 90 : 91);
    yield* this.deadBall(s, ball, place, t, 1.2, []);
    yield* this.pass(e, { X, Y, high: true, v: 19, keep: true });
    this.hold(); e.order = null;
    return yield* this.shoot(e, a.how, a.q, { head: true, then: a.then, stat: { src: "setpiece", assist: a.assist ? t.i : -1 } });
  }
  *quietFoul(side, X, Y) {                         // how a dead ball the engine has not explained came about
    yield* this.bringUp(side, X - 22);
    const e = this.holder;
    yield* this.dribble(e, 3, clamp(X, 0, 87), Y, 6);
    const d = this.near(1 - side, e.x, e.y);
    d.order = { x: e.x, y: e.y, v: this.top(d) };
    yield* this.until(() => this.dist(d, e) < 1.8, 1.4);
    d.order = null; this.whistle(e);
    yield* this.wait(.8);
    this.downed = null;
  }
  whistle(victim) { this.dead = true; this.b.fly = null; this.b.z = 0; this.downed = victim || null; }

  *ownGoal(a) {
    const s = a.side, d = this.byId.get(a.p);
    yield* this.bringUp(s, 66);
    const w = this.holder, up = this.ay(w) < MID ? -1 : 1, X = d.line === "GK" ? L - 1.6 : L - this.r(3.5, 6.5), Y = MID + up * this.r(.5, 2.4);
    this.go(d, X - 1, Y, this.top(d), s);
    yield* this.dribble(w, 3.6, this.r(88, 95), MID + up * this.r(17, 24), 7.2);
    yield* this.until(() => hyp(this.ax(d, s) - X, this.ay(d, s) - Y) < 9, 5);
    this.cue(Math.abs(this.ay(w) - MID) > 13 ? "cross" : "across", s, w);
    this.go(d, X, Y, this.top(d) + 1, s); d.order.acc = 20;
    this.kick(this.X(s, X), this.Y(s, Y), Math.max(1.1, hyp(this.ax(w) - X, this.ay(w) - Y) / 17), { z: .4, h: 1 });
    yield* this.flight();
    d.order = null;
    const g = this.keeper(1 - s);
    if (g !== d) this.go(g, L - 1.2, MID - up * 1.6, 3, s);
    this.kick(this.X(s, L + 1.3), this.Y(s, MID - up * (g === d ? -this.r(.2, 1.5) : this.r(-1.8, .2))), .45, { z: .3, hard: true });
    yield* this.until(() => this.X(s, this.b.x) >= L, 3);
    this.cue(a.how, s, d, { og: true, side: s, by: d.i, q: 0 });
    yield* this.flight();
    g.order = null; this.dead = true;
    return a.how;
  }

  *award(a) {                                      // brought down in the area. off: given, looked at on the screen and taken back
    const s = a.side, foe = 1 - s, off = a.t === "var";
    if (!a.quiet) {
      yield* this.bringUp(s, 68);
      const e = this.holder;
      yield* this.dribble(e, 3.5, this.r(92, 96), MID + this.pick([-1, 1]) * this.r(4, 12), 6.8);
      const d = this.near(foe, e.x, e.y);
      d.order = { x: e.x, y: e.y, v: this.top(d), acc: 14 };
      for (let n = 0; n < 15 && this.dist(d, e) > 1.7; n++) { d.order.x = e.x; d.order.y = e.y; yield; }
      d.order = null;
      if (a.t === "appeal") {                      // he goes down, the referee waves play on
        this.cue("appeal", s, e);
        this.downed = e; this.holder = null;
        yield* this.wait(.5);
        yield* this.collect(d);
        yield* this.wait(.6);
        this.downed = null;
        return;
      }
      this.whistle(e);
      if (a.var) { yield* this.wait(.5); this.cue("var", s, e, { what: "pen" }); yield* this.wait(1.6); }
      this.cue(off ? "pengiven" : "penalty", s, e);
      if (off) { yield* this.wait(1.2); this.cue("var", s, e, { what: "pen" }); yield* this.wait(1.7); this.cue("penoff", s, e); }
    } else { this.whistle(null); this.cue("penalty", s, null, { quiet: true }); }
    yield* this.wait(1.6);
    this.downed = null;
    if (off) yield* this.goalKick(foe);
  }
  *penSpot(s, t, wait) {                              // everybody in his place for a penalty, with its taker or still without
    const foe = 1 - s, place = new Map(), men = this.field(s).filter(x => x !== t), them = this.field(foe);
    men.forEach((x, k) => place.set(x, k < 6 ? [86 - (k % 2) * 1.8, 17 + k * 6.6] : [60 - k, 14 + (k - 6) * 13]));
    them.forEach((x, k) => place.set(x, k < 7 ? [87 - (k % 2) * 2, 14 + k * 6.4, s] : [64, 18 + (k - 7) * 14, s]));
    for (const p of place.values()) if (p[0] > 80 && hyp(p[0] - 94, p[1] - MID) < 9.6) p[0] = 94 - Math.sqrt(Math.max(0, 9.8 ** 2 - (p[1] - MID) ** 2));
    place.set(this.keeper(s), [16, MID]); place.set(this.keeper(foe), [L - .4, MID, s]); if (t) place.set(t, [89.5, MID - 1.5]);
    if (t) this.cue("penready", s, t);
    yield* this.deadBall(s, [L - 11, MID], place, t, wait);
  }
  *penalty(a) {
    const t = this.byId.get(a.p);
    yield* this.penSpot(a.side, t, 1.8);
    return yield* this.shoot(t, a.how, a.q, { stat: { src: "pen", assist: -1, pen: true } });
  }

  // Freestyle's shootout: alone at the keeper from 35 yards, five seconds to score. how: "way_end"
  *runSet(s, t, wait, more) {
    const place = new Map();
    this.field(s).filter(x => x !== t).forEach((x, k) => place.set(x, [45, 9 + k * 6]));
    this.field(1 - s).forEach((x, k) => place.set(x, [49, 10 + k * 5.5, s]));
    place.set(this.keeper(s), [14, MID]); place.set(this.keeper(1 - s), [L - 1, MID, s]); if (t) place.set(t, [L - 34, MID]);
    if (t) this.cue("soready", s, t, more);
    yield* this.deadBall(s, [L - 32, MID], place, t, wait);
  }
  *shootout(a) {
    const s = a.side, foe = 1 - s, t = this.byId.get(a.p), g = this.keeper(foe), [way, end] = a.how.split("_"), last = a.last ? { last: true } : {}, stat = { src: "so", assist: -1, so: true, way, ...last };
    yield* this.runSet(s, t, a.last ? 1 : 1.6, last);
    this.cue("sorun", s, t, last);
    for (const e of this.ents) if (e.on && e !== t && e !== g) e.order = { x: e.x, y: e.y, v: 1 };
    const up = this.pick([-1, 1]), KX = { far: 6, box: 7.5, chip: 9, round: 11, run: 12 }[way], X = L - { far: 19.5, box: 13.5, chip: 18, round: 15, run: 15 }[way];
    this.go(g, L - KX, MID + up * .5, KX / 3.2, s);
    if (end === "time" && way === "run") {         // he never gets his shot away
      yield* this.dribble(t, 5, L - 16, MID + up * 7, 4);
      this.whistle(null); this.cue("somiss", s, t, { by: t.i, way, end, q: a.q, so: true, ...last });
      yield* this.wait(1.6); this.free();
      return "out";
    }
    yield* this.dribble(t, 5, X, MID + up * (way === "round" ? 1 : 2.5), 6.4);
    if (way === "run" || way === "round") {        // the keeper goes for the ball
      const bx = this.X(s, this.b.x), by = this.Y(s, this.b.y);
      this.go(g, bx + (way === "run" ? .3 : 1.6), by, 7.5, s); g.order.acc = 20;
      if (way === "run") {
        yield* this.until(() => this.dist(g, this.b) < 1.8, 1.2);
        this.kick(g.x, g.y, Math.max(.2, this.dist(g, this.b) / 24)); yield* this.flight(); this.free(); this.give(g);
        this.cue("somiss", s, t, { by: t.i, way, end, q: a.q, so: true, g: g.i, ...last });
        yield* this.wait(1.4);
        return "play";
      }
      yield* this.dribble(t, 2.2, L - 9, MID + up * 6.5, 6.6);
      if (end === "time") {
        this.whistle(null); this.cue("somiss", s, t, { by: t.i, way, end, q: a.q, so: true, ...last });
        yield* this.wait(1.6); this.free();
        return "out";
      }
      g.order = null; this.downed = g;
    }
    const out = yield* this.shoot(t, end, a.q, { hop: way === "chip" ? 3.4 : 0, stat, kx: way === "round" ? null : this.ax(g, s), aim: way === "round" ? -up : 0 });
    this.downed = null;
    return out;
  }

  // one kick of the shoot-out that decides a tie; always at the same goal. The film stops soon after it
  shootKick(side, name, ok, info, run) {           // run: it is a run from 35 yards, and how it went ("way_end")
    const T = this.track, a = T.frames, n = T.cues.length, on = this.team(side);
    const t = on.find(e => info[e.i].name === name) || on[0], u = this.rnd();
    this.flip = side === 1; this.jump = true; this.free();
    const how = ok ? "goal" : u < .62 ? "saved" : u < .8 ? "wide" : u < .9 ? "over" : "post", me = this;
    const scene = (function* () {
      if (run) { yield* me.shootout({ side, p: t.id, how: run, q: 0, last: true }); return; }
      const place = new Map(), foe = 1 - side;
      [side, foe].forEach(s => me.field(s).filter(x => x !== t).forEach((x, k) => place.set(x, [s === side ? 50 : 55, 8 + k * 5.6, side])));
      place.set(me.keeper(side), [L - 3, 9]); place.set(me.keeper(foe), [L - .4, MID, side]); place.set(t, [89.5, MID - 1.5]);
      me.cue("penready", side, t, { last: true });
      yield* me.deadBall(side, [L - 11, MID], place, t, 1.3);
      yield* me.shoot(t, how, 0, { stat: { src: "pen", assist: -1, pen: true, last: true } });
    })();
    let left = 1e9;
    while (left-- > 0 && T.frames - a < (run ? 400 : 300) && !scene.next().done) {
      this.step();
      if (left > 100 && T.cues.slice(n).some(c => ["goal", "save", "wide", "post", "somiss"].includes(c.t))) left = 12;
    }
    this.b.fly = null; this.free(); this.downed = null;
    return [a, T.frames, (T.cues.slice(n).find(c => ["goal", "save", "wide", "post", "somiss"].includes(c.t)) || { f: T.frames }).f];
  }

  // a ball in the net whose fate comes later: it does not count, or it does
  *noGoal(a) {
    if (a.by === "var") { this.cue("var", a.side, this.byId.get(a.p), { what: "goal" }); yield* this.wait(1.9); }
    this.cue("nogoal", a.side, this.byId.get(a.p), { why: a.why, by: a.by });
    yield* this.wait(1.7);
    this.free();
    yield* this.goalKick(1 - a.side);
  }
  *counts(a) {
    const e = this.byId.get(a.p);
    this.cue("goal", a.side, e, { og: a.og, side: a.side, by: e.i, q: 0, late: true, assist: a.assist ? this.byId.get(a.assist).i : -1 });
    yield* this.after("goal", a.side, e);
  }
  *card(a) {                                       // the card that stays, after a challenge
    const p = this.byId.get(a.p);
    if (a.card === "red") { this.cue("red", a.side, p, {}); yield* this.wait(1.2); this.downed = null; yield* this.leave(p, 3.2); }
    else if (a.card === "blue") { this.cue("blue", a.side, p); yield* this.wait(1.2); this.downed = null; yield* this.leave(p, 3.2); }
    else { this.cue("yellow", a.side, p); yield* this.wait(1); }
    this.downed = null;
  }

  *foul(a, near) {                                 // near: "shot" or "box" when a free kick at goal follows
    const s = a.side, v = 1 - s, p = this.byId.get(a.p) || this.pick(this.field(s));
    yield* this.win(v);
    if (p.line === "GK") yield* this.bringUp(v, 62);
    if (near) yield* this.bringUp(v, near === "shot" ? 62 : 55);
    let e = this.holder;
    const c = this.near(v, p.x, p.y);
    if (p.line !== "GK" && c !== e && this.dist(p, e) > 14) { yield* this.pass(c); e = c; }
    const inBox = () => this.ax(e) > L - 17.3 && Math.abs(this.ay(e) - MID) < 21;
    for (let n = 0; n < 150 && (this.dist(p, e) > 1.6 || inBox()); n++) {
      p.order = { x: e.x, y: e.y, v: this.top(p), acc: 14 };
      e.order = { x: p.x, y: p.y, v: this.dist(p, e) > 9 ? 5.5 : 3.5 };
      const X = this.ax(e), Y = this.ay(e);        // never in the area of the side that commits it: that would be a penalty
      if (X > 85 && Math.abs(Y - MID) < 22) { this.go(e, 82, Y < MID ? Y - 3 : Y + 3, 6); }
      yield;
    }
    if (this.dist(p, e) > 1.8 || inBox()) {        // not in time: the picture cuts to them
      if (inBox()) e.x = this.X(v, L - 17.6);
      p.x = e.x + (this.ax(e) < 50 ? 1 : -1) * (v ? -1 : 1) * 1.1; p.y = e.y + .8; this.jump = true;
    }
    p.order = e.order = null;
    this.b.x = e.x; this.b.y = e.y; this.holder = null;
    this.whistle(e);
    this.cue("foul", s, p, { on: e.i });
    yield* this.wait(a.card ? 1 : .7);
    if (a.card) {
      if (a.second) this.cue(a.second === "blue" ? "blue" : "yellow", s, p, { second: a.second });
      if (a.var) {                                 // yellow before the screen, red after it, or the other way round
        this.cue("shown", s, p, { card: a.var === "red_on" ? "yellow" : "red" }); yield* this.wait(1);
        this.cue("var", s, p, { what: "red" }); yield* this.wait(1.7);
      }
      if (a.card === "wait") { this.cue("shown", s, p, { card: "red" }); yield* this.wait(1.4); this.free(); return; }
      if (a.card === "red") {
        this.cue("red", s, p, { second: a.second });
        yield* this.wait(1.4);
        this.downed = null;
        yield* this.leave(p, 3.2);
      } else if (a.card === "blue") {              // ten minutes off
        this.cue("blue", s, p, { pair: a.second }); yield* this.wait(1.4);
        this.downed = null;
        yield* this.leave(p, 3.2);
      } else { this.cue("yellow", s, p); yield* this.wait(1); }
    }
    this.downed = null;
    if (near) return;
    const t = this.near(v, e.x, e.y, e);           // taken quickly
    yield* this.collect(e); yield* this.wait(.2);
    yield* this.pass(this.mate(e, .03) || t);
  }
  *leave(e, s) {                                   // he walks off
    e.order = { x: L / 2 + (e.side ? 4 : -4), y: -2.5, v: 3.4 };
    yield* this.until(() => e.y < -1.8, s);
    e.on = false; e.order = null; this.look = null;
    yield;
  }

  *injury(a, off) {
    const e = this.byId.get(a.p);
    yield* this.play(.6);
    if (this.holder === e) yield* this.pass(this.mate(e, 0));
    const h = this.holder;
    this.cue("injury", a.side, e, { days: a.days });
    this.downed = e;
    yield* this.wait(.8);
    if (h && h !== e) { const out = h.y < MID ? -1.2 : W + 1.2; this.kick(h.x + (h.side ? -4 : 4), out, Math.max(.6, Math.abs(out - h.y) / 16)); yield* this.flight(); }
    this.dead = true;
    yield* this.wait(1.6);
    if (off) { this.downed = null; this.cue("noSub", a.side, e); yield* this.leave(e, 2.5); }
  }
  *onTheFly(list) {                                // rolling: he runs off, and the other comes on when he is off
    const all = list.map(a => ({ a, out: this.byId.get(a.out), inn: this.byId.get(a.p) })).filter(x => x.out.on && !x.inn.on), end = this.t + 5;
    if (this.holder && all.some(x => x.out === this.holder)) { const h = this.holder; for (const x of all) x.out.going = x.out !== h; yield* this.pass(this.mate(h, 0)); }
    for (const { out } of all) { out.going = true; out.order = { x: out.x, y: out.y < MID ? -1 : W + 1, v: 6.4 }; }
    let left = all;
    while (left.length) {
      if (this.dead || !this.holder) yield* this.collect(this.near(this.side, this.b.x, this.b.y));
      yield* this.play(.3);
      left = left.filter(({ a, out, inn }) => {
        if (out.y > .2 && out.y < W - .2 && this.t < end) return true;
        out.on = false; out.going = false; out.order = null; this.look = null;
        this.enter(inn, out.role, out.at);
        inn.x = L / 2 + (inn.side ? 4 : -4) + this.r(-3, 3); inn.y = 0; this.cue("sub", a.side, inn, { out: out.i, fly: true });
        return false;
      });
    }
    yield;
  }
  *back(a, on) {                                   // a blue card's ten minutes are over: on he runs
    const e = this.byId.get(a.p), p = on.flat().find(x => x[0] === a.p);
    if (e.on || !p) return;                        // (changed again in the same minute: the engine's word at its end)
    this.enter(e, p[1], { x: p[2], y: p[3] });
    e.x = L / 2 + (e.side ? 4 : -4); e.y = 0; this.look = null;
    this.cue("back", a.side, e);
    yield* this.play(.8);
  }
  *subs(list) {                                    // one stop for all the changes made together
    const restart = this.holder ? this.holder.side : this.side;
    this.dead = true; this.holder = null; this.b.fly = null; this.b.z = 0;
    const live = list.map(a => ({ a, out: this.byId.get(a.out), inn: this.byId.get(a.p) }));
    for (const { a, out, inn } of live) { this.cue("sub", a.side, inn, { out: out.i }); if (out !== this.downed) out.order = { x: L / 2, y: -1, v: 4.6 }; }
    yield* this.wait(1.7);
    const place = this.shape(this.X(restart, clamp(this.b.x, 8, L - 8)), this.Y(restart, clamp(this.b.y, 3, W - 3)), restart);
    this.downed = null;
    live.forEach(({ out, inn }, k) => {
      out.on = false; out.order = null; place.delete(out);
      this.enter(inn, out.role, out.at);
      place.set(inn, [L / 2 + (k - (live.length - 1) / 2) * 2, this.Y(inn.side, 1)]);
    });
    this.cutTo(place);
    yield* this.wait(1);
    this.dead = false;
    yield* this.collect(this.near(restart, this.b.x, this.b.y));
  }

  // ---------------------------------------------------------------------------------------------- one minute of the engine
  // The engine's order is kept. Three things it lists apart belong together on the pitch: a corner straight after a
  // shot of the same side comes from that shot; the other side's foul of the same minute is what gave a free kick;
  // changes made at once are made in one stop.
  plan(acts, on) {
    const list = acts.map(a => ({ ...a })), out = [];
    for (let i = 0; i < list.length; i++) {
      const a = list[i], next = list[i + 1];
      if (a.used) continue;
      if (a.t === "shot" && (a.src === "fk" || a.src === "setpiece")) {
        const f = list.find((x, k) => !x.used && x.t === "foul" && x.side !== a.side && x.card !== "red" && x.card !== "blue" && x.card !== "wait" && !(list[k + 1] && ["so", "ask", "challenge"].includes(list[k + 1].t)) && k > i) || null;
        if (f) { f.used = true; out.push({ ...f, near: a.src === "fk" ? "shot" : "box" }); a.fouled = true; }
      }
      if (a.t === "corner" && next && next.t === "shot" && next.src === "corner" && next.side === a.side) { a.shot = next; next.used = true; }
      const last = a.t === "corner" && a.shot ? a.shot : a, after = list.find((x, k) => k > i && !x.used);
      if (last.t === "shot" && last.how !== "goal" && last.how !== "net" && last.how !== "wide" && after && after.t === "corner" && after.side === a.side) { last.then = "corner"; after.from = true; }
      if (last.t === "shot" && last.how === "saved" && after && after.t === "shot" && after.src === "rebound" && after.side === a.side) { last.then = "rebound"; last.follow = after.p; }
      if (a.t === "sub") {
        const g = { t: a.fly ? "fly" : "subs", list: [a] };
        for (let k = i + 1; k < list.length && list[k].t === "sub"; k++) { list[k].used = true; g.list.push(list[k]); }
        out.push(g); continue;
      }
      if (a.t === "injury") a.off = !list.some((x, k) => k > i && x.t === "sub" && x.out === a.p) && !on.flat().some(p => p[0] === a.p);
      out.push(a);
    }
    return out;
  }

  *script(rec) {
    const T = this.track, start = this.t, base = 5.4, todo = this.plan(rec.acts, rec.on);
    this.poss = rec.poss;
    if (rec.play) this.play_ = rec.play;
    if (!rec.cont && (!this.begun || rec.half !== this.half)) {
      const again = this.begun;
      this.half = rec.half; this.flip = rec.half % 2 === 0; this.begun = true;
      const a = T.frames;
      for (const x of rec.rest || []) {            // changes made at the break
        const out = this.byId.get(x.out), inn = this.byId.get(x.p);
        out.on = false; this.enter(inn, out.role, out.at); this.cue("sub", x.side, inn, { out: out.i });
      }
      if (rec.pre) this.stand(rec.pre);
      this.free(); this.downed = null;
      yield* this.kickoff((this.first + (rec.half - 1)) % 2);
      T.segments.push({ a, b: T.frames, key: true, kind: again ? "half" : "start" });
    } else if (rec.pre) this.stand(rec.pre);
    if (!rec.cont) {
      if (this.dead) this.restart();
      yield* this.play(todo.length ? this.r(.8, 2.2) : base);
    }
    let up = 0;
    for (const a of todo) {
      const from = T.frames;
      this.free();
      this.worth = (a.shot || a).worth || 1;       // (a goal that counts double)
      this.follow = this.byId.get((a.shot || a).follow) || null;       // who gets to the rebound first: on his way in good time
      const key = ["pen", "og", "so", "award", "count", "nogoal", "challenge", "ask", "appeal", "var", "card"].includes(a.t) ||
        (a.t === "foul" && (a.card === "red" || a.card === "blue" || a.card === "wait" || a.var)) || (a.t === "injury" && a.side === this.mine) ||
        [a, a.shot].some(x => x && x.t === "shot" && (x.how === "goal" || x.how === "net" || x.how === "post" || x.q >= KEY_XG));
      let end = null;
      if (this.dead && !["pen", "so", "count", "nogoal", "challenge", "ask", "card", "award", "subs"].includes(a.t)) this.restart();
      if (a.t === "shot") end = yield* (a.src === "fk" ? this.freeKick(a, a.fouled) : a.src === "setpiece" ? this.setPiece(a, a.fouled) : a.src === "rebound" ? this.rebound(a) : this.openShot(a, a.then));
      else if (a.t === "corner") end = yield* this.corner(a, a.shot, a.from ? up : 0);
      else if (a.t === "og") end = yield* this.ownGoal(a);
      else if (a.t === "award" || a.t === "appeal" || a.t === "var") yield* this.award(a);
      else if (a.t === "pen") end = yield* this.penalty(a);
      else if (a.t === "so") end = yield* this.shootout(a);
      else if (a.t === "count") yield* this.counts(a);
      else if (a.t === "nogoal") yield* this.noGoal(a);
      else if (a.t === "card") yield* this.card(a);
      else if (a.t === "challenge") {
        this.cue("challenge", a.side, null, { kind: a.kind }); yield* this.wait(1.9);
        this.cue("verdict", a.side, null, { kind: a.kind, won: a.won }); yield* this.wait(1.5);
      } else if (a.t === "ask") {                  // the picture stops with everything ready
        if (a.kind === "pen") yield* this.penSpot(a.side, null, .4); else if (a.kind === "so") yield* this.runSet(a.side, null, .4);
        this.dead = true; this.cue("ask", a.side, null, { kind: a.kind }); yield;
      }
      else if (a.t === "foul") yield* this.foul(a, a.near);
      else if (a.t === "injury") yield* this.injury(a, a.off);
      else if (a.t === "subs") yield* this.subs(a.list);
      else if (a.t === "fly") yield* this.onTheFly(a.list);
      else if (a.t === "back") yield* this.back(a, rec.on);
      up = end && end.up || 0;
      if (!up) {
        const who = this.byId.get(a.shot ? a.shot.p : a.p);
        this.free();
        if (typeof end === "string") yield* this.after(end, a.side, who);
      }
      T.segments.push({ a: from, b: T.frames, key, kind: a.t });
      if (!this.dead && !up && a !== todo[todo.length - 1] && !a.near && a.t !== "injury" && (a.shot || a).then !== "rebound") yield* this.play(this.r(.5, 1.3) + Math.min(2, Math.abs(this.owed) / 6));
    }
    this.free();
    if (!rec.cont && !this.dead) {
      const more = Math.max(base - (this.t - start), Math.abs(this.owed) > 5 ? Math.min(3, Math.abs(this.owed) / 4) : 0);
      if (more > 0) yield* this.play(more);
    }
    this.sync(rec.on);
    if (rec.end) {
      const a = T.frames;
      this.whistle(null); this.cue({ HT: "half", ETB: "extra", ETH: "etHalf" }[rec.end] || "full", 0, null);
      yield* this.wait(rec.end === "FT" ? 2.5 : 1.6);
      T.segments.push({ a, b: T.frames, key: true, kind: rec.end });
    }
  }
  restart() {                                      // the ball in play again after a scene that ended with it dead
    this.dead = false; this.downed = null; this.free();
    if (!this.holder) { const e = this.near(this.side, this.b.x, this.b.y); this.b.fly = null; this.b.z = 0; this.b.x = clamp(this.b.x, 2, L - 2); this.b.y = clamp(this.b.y, 2, W - 2); this.side = e.side; }
  }
  stand(on) {                                      // the places and roles of those on the pitch, as the user has just drawn them
    for (const [id, role, x, y] of on.flat()) { const e = this.byId.get(id); if (e && e.on) { e.at = { x, y }; e.role = role; e.line = LINE[role] || "MF"; } }
  }

  sync(on) {                                       // the engine's word on who is on the pitch, and in which role
    const want = new Map(on.flat().map(p => [p[0], p]));
    for (const e of this.ents) {
      const p = want.get(e.id);
      if (!p && e.on) { e.on = false; this.look = null; this.fixed = (this.fixed || 0) + 1; if (this.holder === e) this.holder = null; }
      if (p) {
        if (!e.on) { this.enter(e, p[1], { x: p[2], y: p[3] }); e.x = L / 2; e.y = 1; this.jump = true; this.fixed = (this.fixed || 0) + 1; }
        e.role = p[1]; e.line = LINE[p[1]] || "MF"; e.at = { x: p[2], y: p[3] };
      }
    }
  }

  minute(rec) {
    const a = this.track.frames;
    let guard = 0;
    for (const _ of this.script(rec)) { this.step(); if (++guard > 9000) throw new Error("a minute without end: " + rec.label); }
    this.track.minutes.push({ a, b: this.track.frames, rec });
    if (rec.end === "FT") this.over = true;
    return this.track;
  }
}

Object.assign(M2D, { L, W, POST, BAR, FPS, Track, Choreographer });
})();
