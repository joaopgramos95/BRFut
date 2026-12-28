// A title won (fm/celebrate.py): confetti, fireworks, and "Champions!" with the badge floating over the screen, then
// fading away. Each title is celebrated once: the page remembers what it has played (localStorage). A click ends it.
// A crowd celebrates and every firework bangs (sounds.js), unless the match sounds are off; the songs wait until it is over (music.js).

const CELEB_KEY = "brfut-celebrated";
let CELEB_ON = false;

function maybeCelebrate(list) {
  if (!list || !list.length || CELEB_ON) return;
  let seen = [];
  try { seen = JSON.parse(localStorage.getItem(CELEB_KEY) || "[]"); } catch (e) { seen = []; }
  const todo = list.filter(c => !seen.includes(c.id));
  if (!todo.length) return;
  seen = seen.concat(todo.map(c => c.id)).slice(-60);
  try { localStorage.setItem(CELEB_KEY, JSON.stringify(seen)); } catch (e) {}
  if (SND.on) musicHold();
  const run = i => { if (i < todo.length) celebrate(todo[i], () => run(i + 1)); else musicRelease(); };
  run(0);
}

function celebrate(c, done) {
  CELEB_ON = true;
  const calm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ov = document.createElement("div");
  ov.className = "celeb";
  ov.innerHTML = `<canvas></canvas><div class="celeb-card">
      ${c.challenge ? `<div class="celeb-cup">${chTrophy(c.challenge, 190, c.level)}</div>` : c.badge ? `<img class="celeb-badge" src="${c.badge}" alt="">` : c.flag ? `<div class="celeb-flag">${flagImg(c.flag)}</div>` : ""}
      <div class="celeb-word">${esc(c.word || "Champions!")}</div>
      <div class="celeb-comp">${leagueLogo(String(c.id || "").split("|")[1], "mid")}${esc(c.comp)}</div><div class="celeb-team">${esc(c.team)}</div></div>`;
  document.body.appendChild(ov);
  const sound = sndTitle();
  const cv = ov.querySelector("canvas"), cx = cv.getContext("2d");
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  let W = 0, H = 0;
  const size = () => { W = innerWidth; H = innerHeight; cv.width = W * dpr; cv.height = H * dpr; cx.setTransform(dpr, 0, 0, dpr, 0, 0); };
  size(); addEventListener("resize", size);

  const COLORS = ["#f4c430", "#e63946", "#2a9d8f", "#ffffff", "#4361ee", "#ff8fab", "#80ed99", "#ffb703"];
  const rnd = (a, b) => a + Math.random() * (b - a);
  const pick = a => a[Math.floor(Math.random() * a.length)];
  const confetti = [], sparks = [], rockets = [];
  const LIFE = c.big ? 8200 : 6800;
  // confetti: two cannons from the bottom corners, then a gentle rain from the top
  const cannon = (x, dir) => { for (let i = 0; i < (calm ? 0 : 110); i++) confetti.push({ x, y: H + 10, vx: dir * rnd(3, 13), vy: -rnd(11, 22),
    w: rnd(6, 11), h: rnd(9, 16), a: rnd(0, 6.3), va: rnd(-0.25, 0.25), col: pick(COLORS), sway: rnd(0, 6.3) }); };
  const rain = n => { for (let i = 0; i < (calm ? 0 : n); i++) confetti.push({ x: rnd(0, W), y: rnd(-H * 0.6, -10), vx: rnd(-1, 1), vy: rnd(1, 3),
    w: rnd(6, 10), h: rnd(8, 14), a: rnd(0, 6.3), va: rnd(-0.2, 0.2), col: pick(COLORS), sway: rnd(0, 6.3) }); };
  const launch = () => rockets.push({ x: rnd(W * 0.12, W * 0.88), y: H, vx: rnd(-1.2, 1.2), vy: -rnd(H / 70, H / 52),
    col: pick(COLORS), fuse: rnd(0.28, 0.55) * H });
  const burst = (x, y, col) => { sound.bang(x / W); const n = 70 + Math.floor(Math.random() * 40), two = Math.random() < 0.4 ? pick(COLORS) : col;
    for (let i = 0; i < n; i++) { const a = (i / n) * 6.283 + rnd(-0.05, 0.05), s = rnd(2.5, 8.5);
      sparks.push({ x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s, life: 1, decay: rnd(0.011, 0.02), col: i % 2 ? col : two }); } };
  cannon(0, 1); cannon(W, -1);
  setTimeout(() => rain(c.big ? 220 : 150), 600);
  const t0 = performance.now();
  let nextRocket = 0, raf;
  function frame(t) {
    const el = t - t0;
    cx.clearRect(0, 0, W, H);
    if (!calm && el < LIFE - 1800 && t >= nextRocket) { launch(); if (Math.random() < 0.5) launch(); nextRocket = t + rnd(260, 620); }
    cx.globalCompositeOperation = "lighter";
    for (let i = rockets.length - 1; i >= 0; i--) {
      const r = rockets[i]; r.x += r.vx; r.y += r.vy; r.vy += 0.12;
      cx.fillStyle = r.col; cx.beginPath(); cx.arc(r.x, r.y, 2.4, 0, 6.283); cx.fill();
      cx.fillStyle = "rgba(255,220,150,.5)"; cx.fillRect(r.x - 1, r.y + 2, 2, 10);
      if (r.y < r.fuse || r.vy >= 0) { burst(r.x, r.y, r.col); rockets.splice(i, 1); }
    }
    for (let i = sparks.length - 1; i >= 0; i--) {
      const s = sparks[i]; s.x += s.vx; s.y += s.vy; s.vx *= 0.975; s.vy = s.vy * 0.975 + 0.06; s.life -= s.decay;
      if (s.life <= 0) { sparks.splice(i, 1); continue; }
      cx.globalAlpha = Math.max(0, s.life); cx.fillStyle = s.col; cx.beginPath(); cx.arc(s.x, s.y, 2.8, 0, 6.283); cx.fill();
      cx.globalAlpha = Math.max(0, s.life) * 0.35; cx.beginPath(); cx.arc(s.x - s.vx * 2.5, s.y - s.vy * 2.5, 1.8, 0, 6.283); cx.fill();
    }
    cx.globalAlpha = 1; cx.globalCompositeOperation = "source-over";
    for (let i = confetti.length - 1; i >= 0; i--) {
      const p = confetti[i]; p.vy = Math.min(p.vy + 0.32, 3.2 + p.w * 0.12); p.vx *= 0.985; p.sway += 0.08;
      p.x += p.vx + Math.sin(p.sway) * 0.9; p.y += p.vy; p.a += p.va;
      if (p.y > H + 30) { confetti.splice(i, 1); continue; }
      cx.save(); cx.translate(p.x, p.y); cx.rotate(p.a); cx.scale(1, Math.abs(Math.cos(p.sway * 0.7)) + 0.15);
      cx.fillStyle = p.col; cx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h); cx.restore();
    }
    if (el > LIFE) { ov.classList.add("out"); sound.off(2.4); }
    if (el > LIFE + 900) return end();
    raf = requestAnimationFrame(frame);
  }
  function end() {
    cancelAnimationFrame(raf); removeEventListener("resize", size); ov.remove(); CELEB_ON = false;
    if (done) done();
  }
  ov.onclick = () => { ov.classList.add("out"); sound.off(.8); setTimeout(end, 500); };
  raf = requestAnimationFrame(frame);
}
