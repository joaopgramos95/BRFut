// Match sounds: the referee's whistle (penalties, shootouts, red cards, half time, full time), the crowd (a cheer for the user's goals, boos for the
// other side's) and, while the ball rolls, a torcida's drums (sounds/*.m4a; where each comes from: sounds/CREDITS.txt).
// A title won has its own: a crowd singing "campeones", and a bang for every firework on the screen (celebrate.js).
// The song playlist (music.js) stops at kick-off, and a new song starts when the match is over.
const SND_KEY = "brfut-sounds", SND_FILES = { whistle: 1, whistle_long: 1, whistle_half: 1, whistle_end: 1, goal: 3, boo: 2, batucada: 3 };       // how many takes of each
const SND_GAIN = { whistle: .55, whistle_long: .6, whistle_half: .6, whistle_end: .6, goal: 1, boo: .9, batucada: .5 };
const SND_LOOP = [24, 28.8, 29.76];                               // each drum take repeats after so many seconds (whole bars: 40, 48 and 48 beats)
const SND = { on: localStorage.getItem(SND_KEY) !== "0", ctx: null, buf: {}, out: null, bed: null, last: {}, red: 0, phase: "" };

function sndWake() {                                              // called on a click: browsers let sound begin only then
  if (!SND.on) return;
  if (!SND.ctx) {
    const C = window.AudioContext || window.webkitAudioContext;
    if (!C) return;
    SND.ctx = new C();
    SND.out = SND.ctx.createGain(); SND.out.connect(SND.ctx.destination);
  }
  if (SND.ctx.state !== "running") SND.ctx.resume().then(sndBed).catch(() => 0);
}
function sndStart() {                                             // kick-off: the match's sounds are made ready
  sndWake();
  if (SND.on && SND.ctx) for (const k in SND_FILES) for (let i = 1; i <= SND_FILES[k]; i++) sndLoad(k + i);
}
function sndLoad(name) {
  return SND.buf[name] ||= fetch(`/sounds/${name}.m4a?v=4`).then(r => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); })
    .then(b => new Promise((ok, no) => SND.ctx.decodeAudioData(b, ok, no))).catch(e => { delete SND.buf[name]; throw e; });
}
function sndTake(kind) {                                          // one of the takes, never the same twice running
  const n = SND_FILES[kind]; let i;
  do i = 1 + Math.floor(Math.random() * n); while (n > 1 && i === SND.last[kind]);
  SND.last[kind] = i;
  return sndLoad(kind + i);
}

// one sound now; the drums go down under a cheer or a boo, and come back as it dies away
async function sndPlay(kind) {
  if (!SND.on || !SND.ctx) return;
  if (kind === "whistle" && Date.now() - SND.red < 1600) return;        // a red card with a penalty: one whistle, the long one
  if (kind === "whistle_long") SND.red = Date.now();
  let b; try { b = await sndTake(kind); } catch { return; }
  if (!SND.on || !sndMatchOn()) return;
  const c = SND.ctx, src = c.createBufferSource(), g = c.createGain();
  src.buffer = b; g.gain.value = SND_GAIN[kind]; src.connect(g); g.connect(SND.out); src.start();
  if (kind !== "goal" && kind !== "boo") return;
  if (SND.crowd) { const old = SND.crowd; old.g.gain.setTargetAtTime(0, c.currentTime, .25); old.src.stop(c.currentTime + 1.5); }     // goals close together
  const now = SND.crowd = { src, g };
  src.onended = () => { if (SND.crowd === now) SND.crowd = null; };
  if (SND.bed) {
    const d = SND.bed.gain.gain, t = c.currentTime;
    d.cancelScheduledValues(t); d.setTargetAtTime(SND_GAIN.batucada * .12, t, .12); d.setTargetAtTime(SND_GAIN.batucada, t + b.duration * .7, .7);
  }
}

// ------------------------------------------------------------------ the drums, while the ball rolls (and in a shoot-out after the match)
const sndMatchOn = () => !!document.querySelector("#view > .live");
const sndDrums = () => SND.on && sndMatchOn() && !!LV && !["HT", "ETB"].includes(LV.phase) && (LV.phase !== "FT" || !!SHOOTOUT);
async function sndBed() {
  if (SND.bed || !SND.ctx || SND.ctx.state !== "running" || !sndDrums()) return;
  const c = SND.ctx, gain = c.createGain(), bed = SND.bed = { gain, src: null };
  gain.gain.value = 0; gain.connect(SND.out);
  let b; try { b = await sndTake("batucada"); } catch { if (SND.bed === bed) SND.bed = null; return; }
  if (SND.bed !== bed) return;
  const src = bed.src = c.createBufferSource();
  src.buffer = b; src.loop = true; src.loopStart = .5; src.loopEnd = .5 + SND_LOOP[SND.last.batucada - 1];     // the file goes on a little past its end
  src.connect(gain); gain.gain.setTargetAtTime(SND_GAIN.batucada, c.currentTime, .4); src.start();
}
function sndBedOff() {
  const bed = SND.bed; SND.bed = null;
  if (!bed) return;
  const t = SND.ctx.currentTime;
  bed.gain.gain.cancelScheduledValues(t); bed.gain.gain.setTargetAtTime(0, t, .25);
  setTimeout(() => { bed.src?.stop(); bed.gain.disconnect(); }, 1800);
}
function sndStop() {                                              // the match has left the screen, or the user wants silence: everything fades
  sndBedOff();
  if (!SND.crowd) return;
  const t = SND.ctx.currentTime;
  SND.crowd.g.gain.setTargetAtTime(0, t, .4); try { SND.crowd.src.stop(t + 2); } catch { /* ended */ }
  SND.crowd = null;
}
// the match's phase after each minute: the whistle for half time and for the end, once a last kick has been told (hold) and its cheer has passed
function sndPhase(phase, hold) {
  if (hold || phase === SND.phase) return;
  SND.phase = phase;
  const kind = phase === "FT" ? "whistle_end" : phase === "HT" || phase === "ETB" ? "whistle_half" : null;
  if (kind) setTimeout(() => { if (SND.phase === phase) sndPlay(kind); }, SND.crowd ? 2200 : 0);
  if (sndDrums()) sndBed(); else sndBedOff();
}
setInterval(() => { if (SND.bed && !sndMatchOn()) sndStop(); else if (SND.bed && !sndDrums()) sndBedOff(); else if (!SND.bed && sndDrums()) sndBed(); }, 400);
// a match opened again without its kick-off (the page reloaded, ...): the sound begins with the first click or key;
// the first click anywhere also makes sound possible for a title won without a match on the screen
for (const e of ["pointerdown", "keydown"]) document.addEventListener(e, () => { if (sndDrums() && !SND.bed) sndStart(); else if (!SND.ctx) sndWake(); }, true);

// ------------------------------------------------------------------ a title won (celebrate.js)
const SND_BANGS = 6;
function sndTitle() {                                             // the crowd sings; the bangs follow the fireworks. off(seconds): all of it fades
  sndWake();
  if (!SND.on || !SND.ctx) return { bang() {}, off() {} };
  const c = SND.ctx, all = c.createGain(), bangs = [];
  let last = 0, prev = -1, over = false;
  all.connect(SND.out);
  for (let i = 1; i <= SND_BANGS; i++) sndLoad("firework" + i).then(b => bangs.push(b)).catch(() => 0);
  sndLoad("title1").then(b => {
    if (over) return;
    const src = c.createBufferSource(), g = c.createGain();
    src.buffer = b; g.gain.value = .78; src.connect(g); g.connect(all); src.start();
  }).catch(() => 0);
  return {
    bang(x) {                                                     // x: where on the screen, 0 left to 1 right
      if (over || !bangs.length || c.state !== "running" || c.currentTime - last < .11) return;
      last = c.currentTime;
      let i; do i = Math.floor(Math.random() * bangs.length); while (bangs.length > 1 && i === prev);
      prev = i;
      const src = c.createBufferSource(), g = c.createGain(), p = c.createStereoPanner ? c.createStereoPanner() : null;
      src.buffer = bangs[i]; src.playbackRate.value = .85 + Math.random() * .3; g.gain.value = .25 + Math.random() * .25;
      src.connect(g); if (p) { p.pan.value = (x * 2 - 1) * .7; g.connect(p); p.connect(all); } else g.connect(all);
      src.start();
    },
    off(s) {
      if (over) return;
      over = true;
      all.gain.setTargetAtTime(0, c.currentTime, s / 4); setTimeout(() => all.disconnect(), s * 1000 + 500);
    },
  };
}

// the button beside the match's speeds
const sndButton = () => `<button id="lv-sound" aria-pressed="${SND.on}" title="Match sounds">${ic(SND.on ? "sound" : "mute")}</button>`;
function sndToggle() {
  SND.on = !SND.on;
  localStorage.setItem(SND_KEY, SND.on ? "1" : "0");
  if (SND.on) { sndStart(); sndBed(); } else sndStop();
  const b = document.getElementById("lv-sound");
  if (b) { b.innerHTML = ic(SND.on ? "sound" : "mute"); b.setAttribute("aria-pressed", SND.on); }
}
