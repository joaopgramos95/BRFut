// Music (main menu): a playlist of songs from the old FIFA games, played in the background by Spotify, YouTube Music or Apple Music.
// Spotify and Apple Music are driven by the server (fm/music.py); YouTube Music by the BRFut app, in a window behind the game
// (packaging/macos/MusicPlayer.swift). The service chosen is kept on this device and starts by itself with the game.
// Each service has its playlist (fm/music.py); the user may put another in its place, kept on this device too (MUSIC_OWN).
const MUSIC_KEY = "brfut-music", MUSIC_SHOWN = 7500;             // how long a song's card stays, in ms
let MUSIC = { service: localStorage.getItem(MUSIC_KEY) || "", status: "off", track: null }, MUSIC_LIST = null, MUSIC_LAST = "", MUSIC_TIMER = 0, MUSIC_CARD = 0;
const MUSIC_OWN_KEY = "brfut-music-playlists";
let MUSIC_OWN = {}, MUSIC_EDIT = null;                           // service -> the user's playlist; the row whose playlist is being changed
try { MUSIC_OWN = JSON.parse(localStorage.getItem(MUSIC_OWN_KEY)) || {}; } catch { /* the services' own */ }
const musicApp = window.webkit?.messageHandlers?.brfutMusic;     // the Mac app; undefined in a browser
const musicPost = m => musicApp && musicApp.postMessage(m);

// YouTube's own titles: "John Newman - Love Me Again (Official Video)" by some channel
function musicNames(title, artist) {
  const by = artist.replace(/ - Topic$/, ""), bare = s => s.toLowerCase().replace(/^the |[^\p{L}\p{N}]/gu, "");
  let t = title.replace(/\s*\[[^\]]*\]/g, "").replace(/\s*\([^)]*\b(official|video|audio|lyrics?|soundtrack|visuali[sz]er|sub)\b[^)]*\)/gi, "")
    .replace(/\s+(lyrics|music video|as heard in .*)$/i, "").replace(/[\s~|-]+$/, "").trim() || title;
  const m = t.match(/^(.+?)(?:\s+[-–~|]\s+|-\s+)(.+)$/);
  if (!m || /^[^(]*\b(re)?mix$|^(live|remaster\w*|edit|version|radio edit|acoustic)\b/i.test(m[2])) return { artist: by, title: t };
  const [left, right] = [m[1], m[2].replace(/^"(.+)"$/, "$1")];
  return by && bare(right) === bare(by) ? { artist: right, title: left } : { artist: left, title: right };
}

// The songs stop while a match is played and a new one starts when it is over. Only what was playing at kick-off comes back;
// the note is kept for this session, so a page reloaded during the match knows about it too.
const MUSIC_HOLD = "brfut-music-held", musicHeld = () => !!sessionStorage.getItem(MUSIC_HOLD);
function musicHold() {
  if (musicHeld() || !["playing", "starting"].includes(MUSIC.status)) return;
  sessionStorage.setItem(MUSIC_HOLD, "1");
  document.getElementById("song-card")?.remove(); clearTimeout(MUSIC_CARD);
  musicSend("pause");
}
function musicRelease() {
  if (!musicHeld() || (CELEB_ON && SND.on)) return;               // a title's celebration first (celebrate.js)
  sessionStorage.removeItem(MUSIC_HOLD);
  if (MUSIC.service) musicSend("next").then(() => setTimeout(() => { if (!musicHeld() && MUSIC.service) musicSend("play"); }, 1200)).catch(() => 0);
}
async function musicSend(what) {
  if (MUSIC.service === "youtube") return musicPost({ do: what });
  if (MUSIC.service) await desktopRequest("/api/music", { do: what });
}

// what is playing now, from the server or from the app: a new song shows its card
function musicNow(status, track) {
  const was = MUSIC.status;
  MUSIC.status = status; MUSIC.track = track || null;
  if (musicHeld()) { if (status === "playing") musicSend("pause").catch(() => 0); track = null; }    // it had only begun to load at kick-off
  if (status === "playing" && track && track.title) {
    const key = track.title + "|" + track.artist;
    if (key !== MUSIC_LAST && !musicCovered()) { MUSIC_LAST = key; musicCard(track); }
  }
  if (document.getElementById("mu-list") && (was !== status || document.getElementById("mu-song")?.dataset.k !== (track ? track.title : ""))) musicDraw();
}
function musicReport(d) {                                         // called by the app every 2 seconds
  if (MUSIC.service !== "youtube") return;
  if (d.closed) return musicNow("closed", null);
  if (d.ad) return musicNow("playing", null);
  musicNow(d.playing ? "playing" : d.title ? "paused" : "starting", d.title ? musicNames(d.title, d.artist || "") : null);
}

// something lies over the page (the title screen, a dialog, a title's fireworks): the card waits until it has gone
const musicCovered = () => document.hidden || !!document.querySelector("dialog[open], .celeb");
function musicCard(t) {
  document.getElementById("song-card")?.remove();
  clearTimeout(MUSIC_CARD);
  const el = document.createElement("div");
  el.id = "song-card"; el.setAttribute("role", "status");
  el.innerHTML = `<div class="waves" aria-hidden="true">${"<i></i>".repeat(15)}</div><div class="sc-artist" data-raw>${esc(t.artist)}</div><div class="sc-title" data-raw>${esc(t.title)}</div>`;
  document.body.appendChild(el);
  requestAnimationFrame(() => requestAnimationFrame(() => el.classList.add("on")));
  MUSIC_CARD = setTimeout(() => { el.classList.remove("on"); setTimeout(() => el.remove(), 1000); }, MUSIC_SHOWN);
}

async function musicPoll() {
  clearTimeout(MUSIC_TIMER);
  if (!["spotify", "apple"].includes(MUSIC.service)) return;
  try { const d = await desktopRequest("/api/music"); if (d.service === MUSIC.service) musicNow(d.status, d.track); } catch { /* the next one */ }
  MUSIC_TIMER = setTimeout(musicPoll, 2500);
}
async function musicServices() { return MUSIC_LIST = await desktopRequest("/api/music/services"); }

// connect: the user has just pressed the button; otherwise the game is starting and carries on by itself
async function musicStart(connect) {
  const id = MUSIC.service;
  if (!id) return;
  if (id === "youtube") {
    const s = { ...(MUSIC_LIST || await musicServices()).find(x => x.id === id), ...MUSIC_OWN[id] };
    if (!musicApp) { if (connect) window.open(s.url, "_blank"); return musicNow("browser", null); }
    MUSIC.status = "starting";
    const v = s.first[Math.floor(Math.random() * s.first.length)];
    return musicPost({ do: "open", keep: !connect, url: `https://music.youtube.com/watch?${v ? `v=${v}&` : ""}list=${s.list}` });
  }
  const now = await desktopRequest("/api/music");
  if (connect || now.service !== id) await desktopRequest("/api/music", { do: connect ? "connect" : "start", service: id, playlist: MUSIC_OWN[id] || null });
  musicPoll();
}
async function musicConnect(id) {
  if (MUSIC.service && MUSIC.service !== id) await musicStop();
  MUSIC = { service: id, status: "starting", track: null }; MUSIC_LAST = "";
  localStorage.setItem(MUSIC_KEY, id);
  musicDraw();
  await musicStart(true);
}
async function musicStop() {
  const id = MUSIC.service;
  sessionStorage.removeItem(MUSIC_HOLD);
  MUSIC = { service: "", status: "off", track: null }; MUSIC_LAST = "";
  localStorage.removeItem(MUSIC_KEY); clearTimeout(MUSIC_TIMER);
  if (id === "youtube") musicPost({ do: "close" }); else if (id) await desktopRequest("/api/music", { do: "disconnect" });
}
function musicDo(what) {
  sessionStorage.removeItem(MUSIC_HOLD);                          // the user's own choice, even during a match
  if (MUSIC.service !== "youtube") return desktopRequest("/api/music", { do: what }).then(() => setTimeout(musicPoll, 400));
  if (what === "play" && MUSIC.status === "closed") return musicStart(true);
  musicPost({ do: what });
}

// another playlist for a service (null: its own again); when it is the one connected, the new playlist starts at once
async function musicChoose(id, playlist) {
  if (playlist) MUSIC_OWN[id] = playlist; else delete MUSIC_OWN[id];
  localStorage.setItem(MUSIC_OWN_KEY, JSON.stringify(MUSIC_OWN));
  MUSIC_EDIT = null;
  if (MUSIC.service === id) await musicConnect(id); else musicDraw();
}
// what the form asks of the server: the playlist at a link, or the names in the user's library in Music
async function musicAsk(body) {
  const e = MUSIC_EDIT;
  e.busy = body.do; e.error = ""; musicDraw();
  try { return await desktopRequest("/api/music", body); } catch (x) { e.error = x.message; return null; }
  finally { e.busy = ""; if (MUSIC_EDIT === e) musicDraw(); }
}
async function musicLink() {
  const e = MUSIC_EDIT, d = e.busy || !e.link.trim() ? null : await musicAsk({ do: "look", service: e.id, link: e.link });
  if (d && MUSIC_EDIT === e) await musicChoose(e.id, d.found);
}
async function musicLibrary() {
  const e = MUSIC_EDIT, d = await musicAsk({ do: "library" });
  if (d && MUSIC_EDIT === e) { e.names = d.names; if (!d.names.length) e.error = "There are no playlists in your library in Music."; musicDraw(); }
}

const MUSIC_TEXT = {
  starting: "Starting the music…", playing: "Playing", paused: "Paused", stopped: "Stopped", off: "The app was closed.",
  closed: "The player's window was closed.", browser: "Opened in your browser. It only starts by itself and shows each song in the BRFut app.",
  add: "Add the playlist to your library in Music, which has just opened. It then starts by itself, now and every time you play.",
  gone: "This playlist is no longer in your library in Music. Choose another one.",
  denied: "Your Mac did not let BRFut control the app. Allow it in System Settings, Privacy & Security, Automation, and connect again.",
  missing: "This app is not installed on this Mac.", error: "The app did not answer. Try to connect again." };
const MUSIC_HOW = {
  spotify: "Plays in the Spotify app, in the background. You need to be signed in there.",
  youtube: "Plays in a window behind the game. No account needed; sign in there if you have one.",
  apple: "Plays in the Music app, in the background. Needs an Apple Music subscription. The first time, you add the playlist to your library." };

const MUSIC_LINKS = { spotify: "https://open.spotify.com/playlist/…", youtube: "https://music.youtube.com/playlist?list=…", apple: "https://music.apple.com/…/playlist/…" };
function musicForm(s) {
  const e = MUSIC_EDIT, off = e.busy ? "disabled" : "";
  return `<form class="mu-form" id="mu-form"><label for="mu-link">Link of the playlist</label>
    <div class="mu-line"><input id="mu-link" type="text" autocomplete="off" spellcheck="false" placeholder="${MUSIC_LINKS[s.id]}" value="${esc(e.link)}">
      <button class="primary" type="submit" ${off}>${e.busy === "look" ? "Looking for it…" : "Use this playlist"}</button></div>
    <div class="small muted">In the service, open the playlist and use Share, Copy link. Then paste it here.</div>
    ${s.id !== "apple" ? "" : e.names?.length ? `<label for="mu-lib">Or one from your library in Music</label>
      <select id="mu-lib"><option value="">Choose a playlist</option>${e.names.map((n, i) => `<option value="${i}" data-raw>${esc(n)}</option>`).join("")}</select>`
      : `<div><button type="button" data-mu="library" ${off}>${e.busy === "library" ? "Reading your library…" : "Choose from your library in Music"}</button></div>`}
    ${e.error ? `<div class="small bad" role="alert">${esc(e.error)}</div>` : ""}
    <div class="mu-line">${MUSIC_OWN[s.id] ? `<button type="button" data-mu="default" ${off}>Back to the original playlist</button>` : ""}<button type="button" data-mu="cancel">Cancel</button></div></form>`;
}

function musicDraw() {
  const box = document.getElementById("mu-list");
  if (!box || !MUSIC_LIST) return;
  const old = document.getElementById("mu-link"), at = old && old === document.activeElement ? [old.selectionStart, old.selectionEnd] : null;
  box.innerHTML = MUSIC_LIST.map(d => {
    const s = { ...d, ...MUSIC_OWN[d.id] }, edit = MUSIC_EDIT?.id === d.id;
    const on = MUSIC.service === s.id, live = ["playing", "paused"].includes(MUSIC.status);
    return `<div class="mu-row ${on ? "on" : ""}"><div class="mu-what"><b data-raw>${esc(s.name)}</b>
        <div class="small"><span class="muted">Playlist</span> ${s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener" data-raw>${esc(s.playlist)}</a>` : `<span data-raw>${esc(s.playlist)}</span>`}${s.by ? ` <span class="muted" data-raw>· ${esc(s.by)}</span>` : ""}</div>
        ${on ? `<div class="small mu-state" role="status"><span>${MUSIC_TEXT[MUSIC.status] || MUSIC_TEXT.starting}</span>${MUSIC.track ? ` <span id="mu-song" data-raw data-k="${esc(MUSIC.track.title)}">${esc(MUSIC.track.artist)} · ${esc(MUSIC.track.title)}</span>` : ""}</div>`
          : `<div class="small muted">${s.available ? MUSIC_HOW[s.id] : MUSIC_TEXT.missing}</div>`}${edit ? musicForm(s) : ""}</div>
      <div class="mu-btns">${!on ? (s.available ? `<button class="primary" data-mu="connect" data-id="${s.id}">Connect</button>` : s.get ? `<a href="${esc(s.get)}" target="_blank" rel="noopener">Download page</a>` : "") :
        `${live ? `<button data-mu="${MUSIC.status === "playing" ? "pause" : "play"}">${MUSIC.status === "playing" ? "Pause" : "Resume the music"}</button><button data-mu="next">Next song</button>`
          : ["closed", "off", "stopped", "denied", "error", "add", "gone"].includes(MUSIC.status) ? `<button class="primary" data-mu="connect" data-id="${s.id}">Connect again</button>` : ""}
        ${s.id === "youtube" && musicApp && MUSIC.status !== "closed" ? `<button data-mu="show">Show the player</button>` : ""}<button data-mu="off">Disconnect</button>`}
        ${edit || !s.available ? "" : `<button data-mu="edit" data-id="${s.id}">Change playlist</button>`}</div></div>`;
  }).join("");
  const link = document.getElementById("mu-link"), lib = document.getElementById("mu-lib");
  if (link) {
    if (at) { link.focus(); link.setSelectionRange(...at); }
    link.oninput = () => { MUSIC_EDIT.link = link.value; };
    document.getElementById("mu-form").onsubmit = ev => { ev.preventDefault(); musicLink(); };
  }
  if (lib) lib.onchange = () => lib.value && musicChoose("apple", { playlist: MUSIC_EDIT.names[+lib.value], by: "", url: "" });
  box.querySelectorAll("[data-mu]").forEach(b => b.onclick = async () => {
    const what = b.dataset.mu;
    if (what === "connect") return musicConnect(b.dataset.id);
    if (what === "edit") { MUSIC_EDIT = { id: b.dataset.id, link: "", error: "", busy: "", names: null }; musicDraw(); return document.getElementById("mu-link").focus(); }
    if (what === "cancel") { MUSIC_EDIT = null; return musicDraw(); }
    if (what === "library") return musicLibrary();
    if (what === "default") return musicChoose(MUSIC_EDIT.id, null);
    if (what === "off") { await musicStop(); return musicDraw(); }
    musicDo(what);
  });
}
async function musicView() {
  atHome(true); MUSIC_EDIT = null;
  view.innerHTML = `<div class="card ng-card">${backHome}<h2>Music</h2>
    <p class="muted">Songs from the old FIFA games while you play. Connect one service: its playlist then starts by itself with the game, in the background, and each song shows its name on the right for a few seconds. You can put a playlist of your own in the place of each one.</p>
    <div id="mu-list"><p class="muted">Loading…</p></div></div>`;
  await musicServices();
  musicDraw();
}
musicStart(false).catch(() => 0);
