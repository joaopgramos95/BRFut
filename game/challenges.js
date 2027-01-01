// Challenges (fm/challenges.py): the main menu's list by difficulty, starting one, the trophies won, and in a
// challenge career the Challenge tab and its card on Home.

const CH_LEVELS = { easy: "Easy", medium: "Medium", hard: "Hard", superhard: "Super hard" };
// The trophies, in trophies.js's own language: bronze for the easy ones, silver for medium, gold for hard, crystal for super hard.
Object.assign(trophyBook, {
  "CHALLENGE-first-silver": ["The First Silver", "classic", "B", "1", "chalice", "loop", "wood", "", "S", "", 0.9],
  "CHALLENGE-giant": ["The Giant's Alarm Clock", "classic", "B", "ZZZ", "bell", "high", "ebony", "ball", "G", "", 1.05],
  "CHALLENGE-safe-hands": ["The Safe Gloves", "modern", "B", "SAFE", "cradle", "S", "wood", "B", 16, 1],
  "CHALLENGE-fortress": ["The Fortress Gate", "modern", "B", "20", "pillars", "B", "marble", "S", 13, 1.05],
  "CHALLENGE-statement": ["The Statement", "classic", "B", "3–0", "flute", "horn", "ebony", "", "G", "R", 1],
  "CHALLENGE-passport": ["The First Passport", "modern", "S", "VISA", "fork", "planet", "steel", "B", 17, 0.95],
  "CHALLENGE-derby-king": ["Derby King", "classic", "G", "7.0", "urn", "swan", "ebony", "crown", "G", "R", 0.95],
  "CHALLENGE-breaking-spell": ["The Broken Spell", "modern", "S", "1ST", "flame", "C", "marble", "C", 16, 1],
  "CHALLENGE-emperors": ["The Emperor's Globe", "modern", "S", "WORLD", "sweep", "planet", "blue", "G", 21, 1],
  "CHALLENGE-first-star": ["The First Star", "classic", "S", "★", "vase", "ear", "wood", "spire", "G", "N", 0.95],
  "CHALLENGE-dynasty": ["The Three Crowns", "classic", "S", "III", "amphora", "scroll", "marble", "crown", "G", "", 1],
  "CHALLENGE-state-lord": ["The State Sceptre", "modern", "S", "UF", "spire", "G", "green", "E", 12, 0.85],
  "CHALLENGE-out-of-red": ["The Paid Bill", "classic", "S", "€0", "slab", "square", "red", "", "R", "", 0.95],
  "CHALLENGE-not-a-penny": ["The Empty Wallet", "modern", "S", "FREE", "vessel", "none", "steel", "S", 14, 1],
  "CHALLENGE-profit": ["The Golden Ledger", "classic", "S", "+€", "bowl", "low", "green", "ball", "G", "E", 1],
  "CHALLENGE-double-up": ["The Staircase", "modern", "S", "2", "beams", "S", "wood", "G", 14, 0.95],
  "CHALLENGE-city-mayor": ["The Key to the City", "classic", "C", "CITY", "amphora", "swan", "marble", "crown", "S", "N", 1],
  "CHALLENGE-zero-to-hero": ["The Hero's Ladder", "modern", "G", "0–1", "twist", "G", "wood", "S", 17, 1],
  "CHALLENGE-untouchable": ["The Unbroken Crown", "classic", "G", "0", "chalice", "high", "ebony", "crown", "G", "", 0.95],
  "CHALLENGE-treble": ["The Triple Crown", "modern", "G", "3", "lyre", "G", "marble", "S", 16, 1],
  "CHALLENGE-five-continents": ["The Five Rings of the World", "modern", "C", "5", "column", "planet", "blue", "G", 20, 0.95],
  "CHALLENGE-four-flags": ["The Four Flags", "modern", "G", "4", "fan", "G", "ebony", "R", 15, 1],
  "CHALLENGE-homegrown": ["The Family Tree", "modern", "G", "HOME", "fork", "G", "green", "E", 17, 1],
  "CHALLENGE-long-shot": ["The Long Shot", "classic", "G", "500", "flute", "square", "wood", "player", "S", "", 1],
  "CHALLENGE-cup-dreams": ["The Cup of Dreams", "classic", "G", "CUP", "bowl", "scroll", "blue", "", "C", "N", 1.05],
  "CHALLENGE-kids": ["The Golden Cradle", "modern", "S", "U23", "cradle", "G", "wood", "C", 14, 1],
  "CHALLENGE-anthem": ["The Anthem", "classic", "G", "WC", "urn", "ear", "green", "player", "G", "G", 1],
  "CHALLENGE-city-cups-5": ["The Worn-Out Doorbell", "classic", "B", "DING", "bell", "low", "wood", "knob", "S", "R", 0.95],
  "CHALLENGE-city-cups-10": ["The Impossible Keyring", "classic", "S", "10", "slab", "loop", "steel", "crown", "G", "N", 1],
  "CHALLENGE-city-cups-15": ["The Suitcase Without a Handle", "modern", "G", "15 KG", "vessel", "S", "wood", "R", 18, 1],
  "CHALLENGE-city-cups-20": ["The Wanted Poster", "modern", "C", "WANTED", "column", "G", "ebony", "R", 18, 1],
  "CHALLENGE-oiapoque-chui": ["The Folded Road Map", "modern", "G", "N–S", "sweep", "map", "green", "S", 17, 1],
  "CHALLENGE-states-5": ["The Fridge Magnet", "classic", "B", "5 UF", "bowl", "ear", "steel", "", "S", "N", 0.95],
  "CHALLENGE-states-10": ["The Last Seat by the Toilet", "classic", "S", "10 UF", "slab", "high", "blue", "", "G", "", 1],
  "CHALLENGE-states-15": ["The Lorry Bumper", "modern", "G", "15 UF", "beams", "S", "wood", "R", 15, 1],
  "CHALLENGE-states-27": ["The Flag with No Star Missing", "classic", "G", "27 ★", "urn", "scroll", "blue", "spire", "S", "E", 1],
  "CHALLENGE-states-first-27": ["The Presidential Sash", "classic", "C", "27", "amphora", "swan", "green", "crown", "G", "E", 1],
  // the rebuilds (fm/rebuilds.py)
  "CHALLENGE-back-to-back-20": ["The Twin Cups of Patience", "classic", "S", "×2", "urn", "high", "marble", "ball", "G", "E", 1],
  "CHALLENGE-long-climb": ["The Ice Axe", "modern", "S", "↑", "spire", "S", "marble", "N", 12, 0.9],
  "CHALLENGE-realistic": ["The Balance Sheet", "modern", "S", "50/50", "fork", "S", "wood", "E", 15, 0.95],
  "CHALLENGE-back-to-back-10": ["The Twin Cups", "classic", "G", "×2", "urn", "swan", "blue", "ball", "G", "N", 1],
  "CHALLENGE-low-20": ["The Basement Key", "modern", "G", "–1", "column", "S", "wood", "G", 15, 0.95],
  "CHALLENGE-fallen-giant": ["The Dusted Crown", "classic", "S", "OLD", "slab", "scroll", "wood", "crown", "G", "", 1],
  "CHALLENGE-little-brother": ["The Big Brother's Chair", "classic", "S", "No 2", "vase", "low", "red", "player", "G", "R", 0.95],
  "CHALLENGE-one-per-nation": ["The Stamped Atlas", "modern", "S", "1×1", "sweep", "map", "blue", "G", 18, 0.95],
  "CHALLENGE-a-to-z": ["The Dictionary", "classic", "S", "A–Z", "bowl", "square", "ebony", "", "G", "N", 1],
  "CHALLENGE-compatriots": ["The Homeland Cup", "classic", "S", "HOME", "chalice", "ear", "green", "spire", "G", "E", 1],
  "CHALLENGE-old-guard": ["The Grandfather Clock", "modern", "S", "30+", "pillars", "G", "wood", "W", 13, 1],
  "CHALLENGE-back-to-back-5": ["The Twin Cups of Haste", "classic", "C", "×2", "urn", "horn", "red", "ball", "S", "R", 1],
  "CHALLENGE-low-10": ["The Golden Lift", "modern", "C", "–1", "beams", "G", "steel", "S", 14, 0.95],
  "CHALLENGE-speed-rebuild": ["The Stopwatch", "modern", "C", "3", "vessel", "S", "steel", "R", 17, 1],
  "CHALLENGE-relegated-giant": ["The Phoenix", "modern", "C", "RISE", "flame", "G", "ebony", "R", 16, 1.05],
  "CHALLENGE-sell-the-star": ["The Price Tag", "classic", "G", "SOLD", "flute", "curl", "red", "spire", "S", "", 1]
});
// A challenge whose difficulty follows the club gives a trophy of that level's metal.
const CH_METAL = { easy: "B", medium: "S", hard: "G", superhard: "C" };
const chTrophy = (id, size, level) => {
  const base = trophyBook["CHALLENGE-" + id], key = `CHALLENGE-${id}@${level}`;
  if (!base || !CH_METAL[level] || base[2] === CH_METAL[level]) return trophySvg("cup", size, "gold", "CHALLENGE-" + id);
  trophyBook[key] ||= base.with(2, CH_METAL[level]);
  return trophySvg("cup", size, "gold", key);
};
const chLevel = l => `<span class="ch-level ${l}" data-ctx="challenge">${CH_LEVELS[l]}</span>`;

// The trophies won stay on this device even if the save is deleted; the page keeps its own copy for the browser version.
function chTrophies(list) {
  let mine = [];
  try { mine = JSON.parse(localStorage.getItem("brfut-challenges") || "[]"); } catch (e) { mine = []; }
  const all = [...(list || [])];
  mine.forEach(t => { if (!all.some(x => x.uid === t.uid)) all.push(t); });
  if (all.length !== mine.length) try { localStorage.setItem("brfut-challenges", JSON.stringify(all)); } catch (e) {}
  return all.sort((a, b) => (a.date < b.date ? -1 : 1));
}
// "Derby King" with its club: one per trophy won
const chShelf = won => `<div class="ch-shelf">${won.map(t => `<figure title="${esc(t.why || "")}">${chTrophy(t.id, 74, t.level)}
  <figcaption><b>${esc(t.trophy)}</b><span class="muted small">${esc([t.club, t.manager].filter(Boolean).join(" · "))}<br>${fmtDate(t.date)}</span></figcaption></figure>`).join("")}</div>`;

let CH_LEVEL = "all";
// "Easy to hard, by club": the challenges whose difficulty follows the club
const chSpan = c => c.levels && c.levels.length > 1 ? `${CH_LEVELS[c.levels[0]]} to ${CH_LEVELS[c.levels[c.levels.length - 1]].toLowerCase()}, by club` : "";
async function challengesView(cur) {
  atHome(true);
  view.innerHTML = `<div class="card">${backHome}<p class="muted">Loading…</p></div>`;
  const D = await api("/api/challenges"), won = chTrophies(D.trophies);
  const times = id => won.filter(t => t.id === id).length;
  const draw = () => {
    const only = CH_LEVEL === "rebuilds", all = D.challenges.filter(c => !only || c.rebuild);
    const shown = l => all.filter(c => c.level === l), many = l => D.challenges.filter(c => c.level === l).length;
    const card = c => `<button class="ch-card${times(c.id) ? " won" : ""}" data-id="${c.id}">
      <span class="ch-cup">${chTrophy(c.id, 72)}</span>
      <span class="ch-body"><b>${esc(c.title)}</b><span class="ch-blurb">${esc(c.blurb)}</span>
        <span class="ch-foot muted small">${times(c.id) ? `<span class="ch-done">Won${times(c.id) > 1 ? ` ${times(c.id)} times` : ""}</span> · ` : ""}${esc(c.trophy)}${chSpan(c) ? `<br><span>${chSpan(c)}</span>` : ""}</span></span></button>`;
    view.innerHTML = `<div class="ch-page"><div class="card">${backHome}<h2>Challenges</h2>
      <p class="muted">A career built around one goal. Reach it and its trophy stays on the main menu for good: bronze for the easy ones, silver for medium, gold for hard, crystal for super hard.</p>
      <div class="ch-filter" data-ctx="challenge" role="group" aria-label="Difficulty">${[["all", "All", D.challenges.length], ...D.levels.map(l => [l, CH_LEVELS[l], many(l)]), ["rebuilds", "Rebuilds", D.challenges.filter(c => c.rebuild).length]]
        .map(([k, n, x]) => `<button data-l="${k}" class="${CH_LEVEL === k ? "on" : ""}" aria-pressed="${CH_LEVEL === k}">${n} <span>${x}</span></button>`).join("")}</div></div>
      ${won.length ? `<div class="card"><h3>Trophies won</h3>${chShelf(won)}</div>` : ""}
      ${D.levels.filter(l => only || CH_LEVEL === "all" || CH_LEVEL === l).map(l => `<section class="ch-sec"><header>${chLevel(l)}</header>
        <div class="ch-grid">${shown(l).map(card).join("")}</div></section>`).join("")}</div>`;
    view.querySelectorAll(".ch-filter button").forEach(b => b.onclick = () => { CH_LEVEL = b.dataset.l; draw(); });
    view.querySelectorAll(".ch-card").forEach(b => b.onclick = () => { window.scrollTo(0, 0); challengeView(cur, D.challenges.find(c => c.id === b.dataset.id)); });
  };
  draw();
}

const chFold = s => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
async function challengeView(cur, c) {
  const used = JSON.parse(localStorage.getItem("brfut-managers") || "[]");
  view.innerHTML = `<div class="ch-page"><div class="card ch-head"><button class="linkbtn" id="ch-back">‹ Challenges</button>
      <div class="ch-intro"><span class="ch-cup big">${chTrophy(c.id, 130)}</span><div>${(c.levels || [c.level]).map(chLevel).join(" ")}<h2>${esc(c.title)}</h2><p>${esc(c.blurb)}</p>
        <ul>${c.rules.map(r => `<li>${esc(r)}</li>`).join("")}
          <li>${c.free ? "The challenge follows you from club to club." : "Leaving the club, or being sacked, ends the challenge. The career goes on."}</li></ul>
        <p class="muted small">Trophy: ${esc(c.trophy)}</p></div></div></div>
    <div class="card"><h3>The manager</h3>
      <div class="row ng-name"><input id="ch-name" maxlength="40" placeholder="First name and surname" value="${esc(used[0] || "")}"></div>
      ${used.length ? `<div class="muted small">Managers on this device: ${used.map(n => `<button class="chip ng-used" data-n="${esc(n)}">${esc(n)}</button>`).join(" ")}</div>` : ""}</div>
    <div class="card"><h3>The club</h3><div id="ch-clubs"><p class="muted">Loading…</p></div></div></div>`;
  $("#ch-back").onclick = () => challengesView(cur);
  view.querySelectorAll(".ng-used").forEach(b => b.onclick = () => { $("#ch-name").value = b.dataset.n; });
  const all = await api("/api/challenges/clubs?id=" + encodeURIComponent(c.id));
  if (!$("#ch-clubs")) return;                       // left the page meanwhile
  const lvls = Object.keys(CH_LEVELS).filter(l => all.some(x => x.level === l)), vary = (c.levels || []).length > 1;
  const by = {}; all.forEach(x => { by[x.country] = (by[x.country] || 0) + 1; });
  let shown = 48;
  $("#ch-clubs").innerHTML = `<div class="row"><input id="ch-q" placeholder="Search a club…" aria-label="Search a club"><select id="ch-country" aria-label="Country"><option value="">Every country (${all.length})</option>
    ${Object.keys(by).sort().map(k => `<option value="${esc(k)}">${esc(k)} (${by[k]})</option>`).join("")}</select>${vary ? `<select id="ch-lv" aria-label="Difficulty" data-ctx="challenge"><option value="">Every difficulty</option>${lvls.map(l => `<option value="${l}">${CH_LEVELS[l]}</option>`).join("")}</select>` : ""}</div><div id="ch-list" class="cp-list"></div><p id="ch-more"></p>`;
  const draw = () => {
    const q = chFold($("#ch-q").value.trim()), co = $("#ch-country").value, lv = vary ? $("#ch-lv").value : "";
    const hits = all.filter(x => (!co || x.country === co) && (!lv || x.level === lv) && (!q || chFold(x.name).includes(q)));
    $("#ch-list").innerHTML = hits.slice(0, shown).map(x => `<button class="cp-club" data-id="${esc(x.id)}">${x.badge ? `<img src="${x.badge}" alt="" loading="lazy">` : `<span class="nobadge"></span>`}
      <span class="cp-n"><span data-raw>${esc(x.name)}</span>${vary ? ` ${chLevel(x.level)}` : ""}</span><span class="muted small">${esc(x.league)}${x.detail ? `<br>${esc(x.detail)}` : ""}</span><span class="cp-act">Choose ›</span></button>`).join("")
      || '<p class="muted">No club here can take this challenge.</p>';
    $("#ch-more").innerHTML = hits.length > shown ? `<button class="linkbtn">Show ${Math.min(48, hits.length - shown)} more of ${hits.length}</button>` : "";
    if (hits.length > shown) $("#ch-more button").onclick = () => { shown += 48; draw(); };
    $("#ch-list").querySelectorAll(".cp-club").forEach(b => b.onclick = () => pick(all.find(x => x.id === b.dataset.id)));
  };
  $("#ch-q").oninput = $("#ch-country").onchange = () => { shown = 48; draw(); };
  if (vary) $("#ch-lv").onchange = $("#ch-q").oninput;
  const pick = x => {
    const name = $("#ch-name").value.trim().replace(/\s+/g, " ");
    if (name.length < 2) { toast("Write the manager's name first."); $("#ch-name").scrollIntoView({ block: "center" }); return $("#ch-name").focus(); }
    if (x.rivals.length > 1) return chRival(x, r => ask(x, name, r));
    ask(x, name, x.rivals[0]);
  };
  const ask = (x, name, rival) => confirmBox(cur, `${esc(c.title)}: ${esc(name)} takes charge of ${esc(x.name)}${rival ? `, against ${esc(rival.name)}` : ""}?`, () =>
    busy("Setting up the world…", async () => {
      const r = await api("/api/new", { club: x.id, name, challenge: { id: c.id, rival: rival ? rival.id : null } });
      if (r && r.error) throw new Error(r.error);
      localStorage.setItem("brfut-managers", JSON.stringify([name, ...used.filter(n => n !== name)].slice(0, 6)));
      atHome(false); TAB = "club"; LV = null; $("#btn-next").disabled = false; await refresh();
    }));
  draw();
}

// Ruler of the Derby: several great rivals, one to rule
function chRival(x, go) {
  const box = document.createElement("div");
  box.className = "cardov";
  box.innerHTML = `<div class="pcard-wrap confirmbox"><h3>${esc(x.name)} against whom?</h3><div class="ch-rivals">
    ${x.rivals.map((r, i) => `<button data-i="${i}"><img src="${clubBadge(r.id)}" alt=""><span><b>${esc(r.name)}</b><span class="muted small">${esc(r.derby || "Rivals")} · ${r.rating.toFixed(1)}${r.apart ? " · in another division: you may seldom meet" : ""}</span></span></button>`).join("")}</div>
    <div class="row" style="justify-content:flex-end"><button id="cr-no">Cancel</button></div></div>`;
  document.body.appendChild(box);
  box.querySelector("#cr-no").onclick = () => box.remove();
  box.onclick = e => { if (e.target === box) box.remove(); };
  box.querySelectorAll("[data-i]").forEach(b => b.onclick = () => { box.remove(); go(x.rivals[+b.dataset.i]); });
}

// ------------------------------------------------------------------------------- in the career
const CH_STATUS = { active: "In progress", won: "Complete", failed: "Failed" };
const chMeter = p => p.of ? `<div class="meter" role="progressbar" aria-valuemin="0" aria-valuemax="${p.of}" aria-valuenow="${p.value}"><i style="width:${Math.round(100 * p.value / p.of)}%"></i></div>` : "";
function challengeCard() {
  const c = S.challenge;
  if (!c || c.status === "failed") return "";
  return `<button class="card ch-home ${c.status}" onclick="show('challenge')"><span class="ch-cup">${chTrophy(c.id, 58, c.level)}</span><span class="ch-body">
    <span class="overline">Challenge${c.status === "won" ? " complete" : ""}</span><b>${esc(c.title)}</b>
    ${c.status === "won" ? `<span class="muted small">${esc(c.why)}</span>` : `${chMeter(c.progress)}<span class="muted small">${esc([c.progress.text || c.blurb, c.left].filter(Boolean).join(" · "))}</span>`}</span></button>`;
}
function viewChallenge() {
  const c = S.challenge;
  if (!c) return show("club");
  const badge = x => `<span class="club">${x.badge ? `<img class="crest" src="${x.badge}" alt="">` : ""}${esc(x.name)}</span>`;
  view.innerHTML = `<div class="ch-page"><div class="card ch-head"><div class="ch-intro"><span class="ch-cup big ${c.status}">${chTrophy(c.id, 130, c.level)}</span><div>
      ${chLevel(c.level)} <span class="ch-status ${c.status}">${CH_STATUS[c.status]}</span><h2>${esc(c.title)}</h2><p>${esc(c.blurb)}</p>
      ${c.status === "active" ? `<div class="ch-now">${chMeter(c.progress)}${c.progress.text ? `<b>${esc(c.progress.text)}</b>` : ""}${c.left ? `<span class="muted small">${esc(c.left)}</span>` : ""}</div>`
        : `<p><b>${esc(c.why)}</b> <span class="muted">${fmtDate(c.ended)}</span></p>`}
      <ul>${c.rules.map(r => `<li>${esc(r)}</li>`).join("")}<li>${c.free ? "The challenge follows you from club to club." : "Leaving the club, or being sacked, ends the challenge."}</li></ul></div></div></div>
    <div class="grid"><div class="card"><h3>${c.rivals.length > 1 ? `The rivals${c.city ? ` in ${esc(c.city)}` : ""}` : c.rivals.length ? "The rival" : "The club"}</h3>
        <div class="ch-names">${(c.rivals.length ? c.rivals : c.club).map(badge).join("")}</div><p class="muted small">Started on ${fmtDate(c.started)}${c.free ? ` with ${esc(c.club[0]?.name || "")}` : ""}</p></div>
      ${c.free ? "" : `<div class="card"><h3>Season by season</h3>${c.seasons.length ? `<ol class="ch-seasons">${c.seasons.map(s => `<li><b>${esc(s.label)}</b><span>${esc(s.text)}</span>${s.ok == null ? "" : `<span class="ch-ok ${s.ok ? "yes" : "no"}">${s.ok ? "Counts" : "Does not count"}</span>`}</li>`).join("")}</ol>`
        : '<p class="muted">The first season is under way.</p>'}</div>`}
      <div class="card"><h3>Titles since the start</h3>${c.won.length ? `<ol class="ch-seasons">${c.won.map(t => `<li><b>${fmtDate(t.date)}</b><span>${esc(t.name)}</span><span class="muted">${esc(t.club)}</span></li>`).join("")}</ol>` : '<p class="muted">None yet.</p>'}</div></div></div>`;
}
