// The picture: a pitch seen from above, the players as numbered discs in their kits, the ball with its shadow. It knows
// a Track (movement.js) and a canvas, and nothing of the engine or of the page's buttons.
(() => {
const { L, W, POST } = M2D;

const lum = h => parseInt(h.slice(1, 3), 16) * .299 + parseInt(h.slice(3, 5), 16) * .587 + parseInt(h.slice(5, 7), 16) * .114;
const hex = c => /^#[0-9a-f]{6}$/i.test(c || "") ? c : null;
const away = (a, b) => [1, 3, 5].reduce((s, i) => s + Math.abs(parseInt(a.slice(i, i + 2), 16) - parseInt(b.slice(i, i + 2), 16)), 0);

function colours(kits) {                         // [{shirt, ring, number, gk: {shirt, ring, number}}] for the two sides
  const out = kits.map(k => {
    const shirt = hex(k.shirt) || "#777777";
    let ring = [k.shirt2, k.trim, k.sleeves].map(hex).find(c => c && away(c, shirt) > 120) || (lum(shirt) > 128 ? "#1b1f1c" : "#ffffff");
    let number = hex(k.number) || "#ffffff";
    if (Math.abs(lum(number) - lum(shirt)) < 75) number = lum(shirt) > 135 ? "#111111" : "#ffffff";
    return { shirt, ring, number };
  });
  if (away(out[0].shirt, out[1].shirt) < 130 && away(out[1].ring, out[0].shirt) > 130) {      // too alike as discs
    const o = out[1]; [o.shirt, o.ring] = [o.ring, o.shirt]; o.number = lum(o.shirt) > 135 ? "#111111" : "#ffffff";
  }
  const pool = [["#e8c21a", "#1b1f1c"], ["#262b2a", "#ffffff"], ["#e8743a", "#1b1f1c"], ["#59c6dd", "#0c2a30"]];
  out.forEach((o, i) => {                        // the keepers: the first colour unlike both shirts and the other keeper
    const taken = [out[0].shirt, out[1].shirt, ...(i ? [out[0].gk.shirt] : [])];
    const g = pool.find(([c]) => taken.every(t => away(c, t) > 150)) || pool[i];
    o.gk = { shirt: g[0], ring: g[1], number: g[1] };
  });
  return out;
}

class Pitch {
  constructor(canvas) { this.cv = canvas; this.g = canvas.getContext("2d"); this.upright = false; this.names = false; }
  load(kits, players, ents) {                     // players: [[{id, short, num, gk}...], [...]]
    this.ents = ents; this.col = colours(kits);
    const by = new Map(players.flat().map(p => [p.id, p]));
    this.info = ents.map(e => by.get(e.id));
    this.back = null;
  }
  size(width, height) {                          // fits the pitch in the room there is; portrait when the room is
    this.upright = width < height * .95 || width < 560;
    const m = 3.4, w = (this.upright ? W : L) + 2 * m, h = (this.upright ? L : W) + 2 * m, s = Math.min(width / w, height / h);
    const dpr = Math.min(3, window.devicePixelRatio || 1);
    this.s = s; this.m = m; this.w = Math.floor(w * s); this.h = Math.floor(h * s);
    this.cv.width = this.w * dpr; this.cv.height = this.h * dpr;
    this.cv.style.width = this.w + "px"; this.cv.style.height = this.h + "px";
    this.dpr = dpr; this.back = null;
  }
  at(x, y) { return this.upright ? [(this.m + y) * this.s, (this.m + L - x) * this.s] : [(this.m + x) * this.s, (this.m + y) * this.s]; }

  ground() {                                     // grass and lines, drawn once
    const c = document.createElement("canvas"); c.width = this.cv.width; c.height = this.cv.height;
    const g = c.getContext("2d"), s = this.s;
    g.scale(this.dpr, this.dpr);
    g.fillStyle = "#1f6a34"; g.fillRect(0, 0, this.w, this.h);
    for (let i = 0; i < 14; i++) {
      const [a, b] = this.at(i * L / 14, 0), [c2, d] = this.at((i + 1) * L / 14, W);
      g.fillStyle = i % 2 ? "#2a7f3f" : "#2f8a45";
      g.fillRect(Math.min(a, c2), Math.min(b, d), Math.abs(c2 - a) + .5, Math.abs(d - b) + .5);
    }
    g.strokeStyle = "rgba(255,255,255,.62)"; g.fillStyle = "rgba(255,255,255,.62)"; g.lineWidth = Math.max(1, .14 * s);
    const box = (x0, y0, x1, y1) => { const [a, b] = this.at(x0, y0), [c2, d] = this.at(x1, y1); g.strokeRect(Math.min(a, c2), Math.min(b, d), Math.abs(c2 - a), Math.abs(d - b)); };
    const path = pts => { g.beginPath(); pts.forEach(([x, y], i) => { const [a, b] = this.at(x, y); i ? g.lineTo(a, b) : g.moveTo(a, b); }); g.stroke(); };
    const arc = (x, y, r, a, b) => path(Array.from({ length: 41 }, (_, i) => { const t = a + (b - a) * i / 40; return [x + r * Math.cos(t), y + r * Math.sin(t)]; }));
    const spot = (x, y) => { const [a, b] = this.at(x, y); g.beginPath(); g.arc(a, b, Math.max(1.4, .25 * s), 0, 7); g.fill(); };
    box(0, 0, L, W); path([[L / 2, 0], [L / 2, W]]); arc(L / 2, W / 2, 9.15, 0, 2 * Math.PI); spot(L / 2, W / 2);
    const half = Math.acos(5.5 / 9.15);
    for (const e of [0, 1]) {
      const X = x => e ? L - x : x;
      box(X(0), W / 2 - 20.16, X(16.5), W / 2 + 20.16); box(X(0), W / 2 - 9.16, X(5.5), W / 2 + 9.16); spot(X(11), W / 2);
      arc(X(11), W / 2, 9.15, e ? Math.PI - half : -half, e ? Math.PI + half : half);
      const [a, b] = this.at(X(0), W / 2 - POST), [c2, d] = this.at(X(-2.1), W / 2 + POST);    // the goal and its net
      g.save(); g.fillStyle = "rgba(255,255,255,.16)"; g.strokeStyle = "rgba(255,255,255,.95)"; g.lineWidth = Math.max(1.5, .2 * s);
      g.fillRect(Math.min(a, c2), Math.min(b, d), Math.abs(c2 - a), Math.abs(d - b)); g.strokeRect(Math.min(a, c2), Math.min(b, d), Math.abs(c2 - a), Math.abs(d - b)); g.restore();
      for (const f of [0, 1]) arc(X(0), f * W, 1, e ? (f ? Math.PI : Math.PI / 2) : (f ? -Math.PI / 2 : 0), e ? (f ? 1.5 * Math.PI : Math.PI) : (f ? 0 : Math.PI / 2));
    }
    return c;
  }

  // the picture at time t (in frames, with a fraction); marks: [{p, kind, k}] a card or a sign over a player, k 0..1
  draw(T, t, marks = []) {
    if (!this.back) this.back = this.ground();
    const g = this.g, s = this.s, n = T.n, f = Math.min(T.frames - 1, Math.max(0, Math.floor(t))), f1 = Math.min(T.frames - 1, f + 1);
    const k = T.cut[f1] ? 0 : t - f, o = f * T.width, o1 = f1 * T.width, q = n * 2, r = Math.max(8, 1.27 * s);
    g.setTransform(1, 0, 0, 1, 0, 0); g.drawImage(this.back, 0, 0); g.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    const mix = i => { const a = T.pos[o + i], b = T.pos[o1 + i]; return Number.isNaN(b) ? a : a + (b - a) * k; };
    const bx = mix(q), by = mix(q + 1), bz = mix(q + 2), held = T.ball[f], down = T.down[f];
    const spots = [];
    for (let e = 0; e < n; e++) if (!Number.isNaN(T.pos[o + e * 2])) { const [x, y] = this.at(mix(e * 2), mix(e * 2 + 1)); spots.push({ e, x, y }); }
    g.fillStyle = "rgba(0,0,0,.28)";
    for (const p of spots) { g.beginPath(); g.ellipse(p.x + r * .22, p.y + r * .3, r * .98, r * .92, 0, 0, 7); g.fill(); }
    g.textAlign = "center"; g.textBaseline = "middle";
    for (const p of spots) {
      const ent = this.ents[p.e], c = this.col[ent.side], me = this.info[p.e], kit = me.gk ? c.gk : c;
      if (p.e === held) { g.beginPath(); g.arc(p.x, p.y, r + 3.2, 0, 7); g.strokeStyle = "rgba(255,255,255,.85)"; g.lineWidth = 1.6; g.stroke(); }
      g.globalAlpha = p.e === down ? .55 : 1;
      g.beginPath(); g.arc(p.x, p.y, r, 0, 7); g.fillStyle = kit.shirt; g.fill();
      g.beginPath(); g.arc(p.x, p.y, r - .9, 0, 7); g.lineWidth = Math.max(1.7, r * .17); g.strokeStyle = kit.ring; g.stroke();
      g.fillStyle = kit.number; g.font = `700 ${Math.round(r * 1.02)}px "Avenir Next","Helvetica Neue",Arial,sans-serif`;
      g.fillText(me.num ?? "", p.x, p.y + r * .05);
      g.globalAlpha = 1;
      if (p.e === down) { g.fillStyle = "#fff"; g.font = `800 ${Math.round(r * 1.3)}px Arial`; g.fillText("+", p.x + r, p.y - r); }
    }
    const tag = (p, strong) => {
      const name = this.info[p.e].short;
      g.font = `${strong ? 700 : 600} ${Math.max(10, Math.min(13, r * .95))}px "Avenir Next","Helvetica Neue",Arial,sans-serif`;
      const w = g.measureText(name).width / 2 + 3, x = Math.max(w, Math.min(this.w - w, p.x)), y = p.y + r + 8 > this.h - 6 ? p.y - r - 8 : p.y + r + 8;
      g.lineWidth = 3; g.strokeStyle = "rgba(0,25,20,.75)"; g.lineJoin = "round"; g.strokeText(name, x, y);
      g.fillStyle = strong ? "#fff" : "rgba(255,255,255,.88)"; g.fillText(name, x, y);
    };
    if (this.names) for (const p of spots) if (p.e !== held) tag(p, false);
    const h = spots.find(p => p.e === held); if (h) tag(h, true);
    // the ball: its shadow stays on the grass, the ball rises from it and looks a little bigger
    const [x, y] = this.at(bx, by), lift = bz * s * .55, b = Math.max(3.1, .42 * s) * (1 + Math.min(.6, bz * .07));
    g.fillStyle = `rgba(0,0,0,${Math.max(.18, .5 - bz * .05)})`; g.beginPath(); g.ellipse(x + 1.5 + lift * .35, y + 2 + lift * .12, b, b * .8, 0, 0, 7); g.fill();
    g.beginPath(); g.arc(x, y - lift, b, 0, 7); g.fillStyle = "#fff"; g.fill(); g.lineWidth = 1; g.strokeStyle = "#10201a"; g.stroke();
    for (const m of marks) {                     // cards and changes, over the player's head
      const p = spots.find(z => z.e === m.p); if (!p) continue;
      const w = r * .85, hh = r * 1.15, X = p.x + r * .5, Y = Math.max(2, p.y - r - hh * .9);
      if (m.kind === "yellow" || m.kind === "red" || m.kind === "second") {
        g.lineWidth = 1; g.strokeStyle = "rgba(0,0,0,.6)";
        const card = (dx, c) => { g.fillStyle = c; g.beginPath(); g.roundRect(X + dx, Y, w, hh, 2); g.fill(); g.stroke(); };
        if (m.kind === "second") card(-w * .6, "#ffda44");
        card(0, m.kind === "yellow" ? "#ffda44" : "#e8372c");
      } else if (m.kind === "in") { g.fillStyle = "#63f7a2"; g.strokeStyle = "rgba(0,25,20,.8)"; g.lineWidth = 3; g.font = `800 ${Math.round(r * 1.4)}px Arial`; g.strokeText("▲", p.x, p.y - r * 1.7); g.fillText("▲", p.x, p.y - r * 1.7); }
    }
  }
}
Object.assign(M2D, { colours, Pitch });
})();
