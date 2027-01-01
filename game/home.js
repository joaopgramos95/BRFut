// Home screen: continue, new game (browse leagues or search), load game, club editor.

function atHome(on) {
  document.body.classList.toggle("athome", on);
  if (on) { $("#clubhead").innerHTML = ""; $("#date").textContent = ""; }
}

async function home() {
  atHome(true);
  if (typeof LV !== "undefined" && LV) { pause(); document.body.classList.remove("inlive"); LV = null; }
  const d = await api("/api/saves");
  const cur = d.current;
  const icons = {
    plus: "M12 4v16M4 12h16",
    cup: "M7 4h10v5a5 5 0 0 1-10 0ZM7 6H3v1a4 4 0 0 0 4 4M17 6h4v1a4 4 0 0 1-4 4M12 14v4M8 20h8M10 18h4",
    folder: "M3 19V5h7l2 3h9v3M3 19l3-8h16l-3 8Z",
    edit: "M5 15 17 3l4 4L9 19l-6 2ZM14 6l4 4M14 21h7",
    note: "M9 18V5l11-2v13M9 9l11-2M6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6M17 19a3 3 0 1 0 0-6 3 3 0 0 0 0 6"
  };
  const tile = (id, icon, title, sub) => `<button class="htile" id="${id}"><span class="hicon"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[icon]}"/></svg></span><b>${title}</b><span class="muted small">${sub}</span></button>`;
  view.innerHTML = `<div class="home">
    <div class="hero"><div class="overline">Football manager</div><h1><span>BR</span>Fut</h1><p>Manage over 2,000 clubs, men's and women's, from the Brazilian state leagues to the Champions League.</p></div>
    <button type="button" id="h-download" aria-haspopup="dialog">
      <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5"/></svg>
      <span>Download</span>
    </button>
    ${cur ? `<div class="hcont card"><div class="row" style="gap:14px">${cur.badge ? `<img src="${cur.badge}" class="hcrest" alt="">` : ""}
        <div><div class="muted small">Career in progress${cur.manager ? ` · ${esc(cur.manager)}` : ""}</div><b>${esc(cur.club || "Without a club")}</b> · ${fmtDate(cur.date)}</div>
        <div class="spacer"></div><button id="h-save">Save</button><button class="primary" id="h-cont">Continue ▸</button></div><div id="h-msg" class="muted small"></div></div>` : ""}
    ${d.deviceNote ? `<p class="device-note">${esc(d.deviceNote)}</p>` : ""}
    <div id="usage" data-raw></div>
    <div class="htiles">${tile("h-new", "plus", "New game", "Pick a club by country and league, or search")}
      ${tile("h-chal", "cup", "Challenges", "A career with one goal, from easy to super hard")}
      ${tile("h-load", "folder", "Load game", `${d.saves.length} saved career${d.saves.length === 1 ? "" : "s"}`)}
      ${tile("h-edit", "edit", "Club editor", "Clubs, kits, squads and ratings; create your own clubs and players")}
      ${tile("h-music", "note", "Music", MUSIC.service ? "Connected" : "FIFA classics while you play")}</div></div>`;
  window.brfutStats?.panel();
  if (!cur && d.resume) {
    const last = d.resume;
    const box = document.createElement("div");
    box.className = "hcont card row";
    box.innerHTML = `<div><div class="muted small">Latest save · ${esc(last.name)}</div><b>${esc(last.club || "Without a club")}</b> · ${fmtDate(last.date)}</div>
      <div class="spacer"></div><button class="primary">Continue ▸</button>`;
    box.querySelector("button").onclick = () => busy("Loading…", async () => {
      await api("/api/load", {name:last.name});
      atHome(false); TAB = "club"; LV = null; $("#btn-next").disabled = false; await refresh();
    });
    view.querySelector(".htiles").before(box);
  }
  if (cur) {
    $("#h-cont").onclick = () => { atHome(false); refresh(); };
    $("#h-save").onclick = async () => { const name = await prompt("Save name", "career"); if (name) $("#h-msg").textContent = (await api("/api/save", { name })).msg; };
  }
  const won = chTrophies(d.trophies);           // challenges won (challenges.js): their trophies stay here for good
  if (won.length) {
    view.querySelector(".home").insertAdjacentHTML("beforeend", `<section class="card ch-won"><h3>Challenge trophies</h3>${chShelf(won)}</section>`);
  }
  $("#h-download").onclick = showDownloads;
  $("#h-new").onclick = () => newGameView(cur);
  $("#h-chal").onclick = () => challengesView(cur);
  $("#h-load").onclick = () => loadView(cur, d.saves);
  $("#h-edit").onclick = () => editorView();
  $("#h-music").onclick = () => musicView();
}

I18N.add("Download", {pt:"Baixar", es:"Descargar"});
I18N.add("Download BRFut", {pt:"Baixar BRFut", es:"Descargar BRFut"});
I18N.add("Other Linux distributions", {pt:"Outras distribuições Linux", es:"Otras distribuciones Linux"});

function showDownloads() {
  const base = "https://github.com/joaopgramos95/BRFut/releases/download/v1.0.9/BRFut-1.0.9-";
  const link = (name, file) => `<a href="${base}${file}" target="_blank" rel="noopener noreferrer">
    <span>${name}</span><b data-raw>${file.split(".").pop().toUpperCase()} ↓</b></a>`;
  const box = document.createElement("dialog");
  box.id = "downloads";
  box.className = "card";
  box.setAttribute("aria-labelledby", "download-title");
  box.innerHTML = `<div class="row"><h2 id="download-title">Download BRFut</h2>
    <form method="dialog"><button autofocus>Close</button></form></div>
    <h3>Mac</h3>
    ${link("Apple silicon · M1, M2, M3…", "mac-arm64.dmg")}
    ${link("Intel", "mac-x64.dmg")}
    <h3>Windows</h3>
    ${link("Windows 10 / 11 · 64-bit", "win-x64.exe")}
    <h3>Linux</h3>
    ${link("Ubuntu / Debian · 64-bit", "linux-amd64.deb")}
    ${link("Other Linux distributions", "linux-x86_64.AppImage")}`;
  box.addEventListener("close", () => box.remove(), {once:true});
  document.body.append(box);
  box.showModal();
}

const backHome = `<button class="linkbtn" onclick="home()">‹ Main menu</button>`;

// A careful start: a career in progress loses what was not saved.
function confirmBox(cur, what, go) {
  const box = document.createElement("div");
  box.className = "cardov";
  box.innerHTML = `<div class="pcard-wrap confirmbox"><h3>${what}</h3>
    ${cur ? `<p>The career with <b>${esc(cur.club || "no club")}</b> (${fmtDate(cur.date)}) will be closed. Anything not saved is lost.</p>` : "<p>Ready?</p>"}
    <div class="row" style="justify-content:flex-end;gap:8px"><button id="cb-no">Cancel</button>
      ${cur ? `<button id="cb-save">Save it first</button>` : ""}<button class="primary" id="cb-yes">Go</button></div><div class="muted small" id="cb-msg"></div></div>`;
  document.body.appendChild(box);
  const close = () => box.remove();
  box.querySelector("#cb-no").onclick = close;
  box.onclick = e => { if (e.target === box) close(); };
  if (cur) box.querySelector("#cb-save").onclick = async () => {
    const name = await prompt("Save name", "career"); if (name) box.querySelector("#cb-msg").textContent = (await api("/api/save", { name })).msg; };
  box.querySelector("#cb-yes").onclick = () => { close(); go(); };
}

// ------------------------------------------------------------------------------- picking a club
let PICK_STATE = null;      // last country/league browsed in the Clubs tab
async function clubPicker(el, onPick, actionLabel, opts = {}) {
  if (opts.map) {                          // the world map (map.js) or the list, as the user left it
    const key = "brfut.picker." + opts.map, now = localStorage.getItem(key) || (opts.map === "new" && !matchMedia("(max-width:700px), (max-width:960px) and (max-height:520px) and (pointer:coarse)").matches ? "map" : "list");
    el.innerHTML = `<div class="mp-switch" role="group"><button type="button" data-v="map">World map</button><button type="button" data-v="list">List</button></div><div class="mp-host"></div>`;
    const host = el.querySelector(".mp-host"), open = v => {
      el.querySelectorAll(".mp-switch button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === v));
      return v === "map" ? clubMap(host, onPick, opts) : clubPicker(host, onPick, actionLabel, { ...opts, map: null });
    };
    el.querySelectorAll(".mp-switch button").forEach(b => b.onclick = () => { localStorage.setItem(key, b.dataset.v); open(b.dataset.v); });
    return open(now);
  }
  const fresh = (opts.fresh ? "&fresh=1" : "") + (opts.women ? "&women=1" : "") + ((opts.swaps || []).length ? "&swaps=" + encodeURIComponent(JSON.stringify(opts.swaps)) : "");
  el.innerHTML = `<div class="row"><input id="cp-q" placeholder="Search a club…" style="min-width:240px"><button id="cp-go">Search</button>
    <span class="muted">or browse</span><select id="cp-country"><option>Loading…</option></select><select id="cp-comp"></select><span id="cp-logo"></span></div><div id="cp-list" class="cp-list"></div>`;
  const B = await api("/api/browse?x=1" + fresh);
  const cs = $("#cp-country"), cc = $("#cp-comp");
  const keep = opts.keep && PICK_STATE;
  const home = keep ? PICK_STATE.country : (!opts.fresh && S && S.club ? S.club.country : "Brazil");
  cs.innerHTML = B.map(x => `<option ${x.country === home ? "selected" : ""}>${esc(x.country)}</option>`).join("");
  const comps = (first) => { const x = B.find(b => b.country === cs.value);
    const pick = first && keep ? PICK_STATE.comp : null;
    cc.innerHTML = x.comps.map(c => `<option value="${esc(c.id)}" ${c.id === pick ? "selected" : ""}>${esc(c.name)} (${c.clubs})</option>`).join(""); list(); };
  const draw = clubs => {
    $("#cp-list").innerHTML = clubs.length ? clubs.map(c => `<button class="cp-club" data-id="${esc(c.id)}">
      ${c.badge ? `<img src="${c.badge}" alt="">` : `<span class="nobadge"></span>`}<span class="cp-n">${esc(c.name)}</span>
      <span class="muted small">${esc([c.city, c.state || c.country].filter(Boolean).join(" · "))}${c.strength != null ? ` · strength ${c.strength}` : ""}</span>
      <span class="cp-act">${actionLabel} ›</span></button>`).join("") : '<p class="muted">No club found.</p>';
    $("#cp-list").querySelectorAll(".cp-club").forEach(b => b.onclick = () => onPick(clubs.find(c => c.id === b.dataset.id)));
  };
  const list = async () => { $("#cp-logo").innerHTML = leagueLogo(cc.value, "mid"); if (opts.keep) PICK_STATE = { country: cs.value, comp: cc.value };
    $("#cp-list").innerHTML = '<p class="muted">Loading…</p>'; draw(await api("/api/browse?comp=" + encodeURIComponent(cc.value) + fresh)); };
  const search = async () => {
    const t = $("#cp-q").value.trim(); if (!t) return;
    $("#cp-list").innerHTML = '<p class="muted">Searching…</p>';
    draw((await api("/api/clubs?q=" + encodeURIComponent(t) + (opts.women ? "&women=1" : ""))).map(h => ({ ...h, badge: clubBadge(h.id) })));
  };
  cs.onchange = () => comps(false); cc.onchange = list; $("#cp-go").onclick = search; $("#cp-q").onkeydown = e => { if (e.key === "Enter") search(); };
  comps(true);
}

// New game: who is managing (each player names their own manager), the level of play, the optional items, then the club.
const WHO = [["men", "Men's football", "Over 1,800 clubs of the men's game. You can also let women's teams into these leagues, on the next screen."],
  ["women", "Women's football", "A world of women's clubs only: NWSL, WSL and WSL2, Brasileirão Feminino, Liga F, Frauen-Bundesliga and nine more leagues, the Champions League, the Libertadores and the World Cup."]];
const modeIcon = d => `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
const MODES = [
  { id: "billionaire", icon: "M3 7h18v10H3ZM12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5M6.5 10v4M17.5 10v4", title: "Billionaire", sub: "New owners have just bought your club and put a fortune into it. The board expects a lot more for it." },
  { id: "realism", icon: "M12 4v16M7 20h10M5 8h14M5 8l-3 6h6ZM19 8l-3 6h6Z", title: "Realism", sub: "The club as it really is: its money, its squad, its sponsors." },
  { id: "rags", icon: "M3 20h18M4 16l5-5 4 3 7-8M15 6h5v5", title: "Rags to riches", sub: "The club is broke: deep in debt, sponsors gone, no money for fees. Rebuild it into a stable, winning club." }];

function newGameView(cur, step = 1, pick = {}) {
  atHome(true);
  if (step === 1) {
    const used = JSON.parse(localStorage.getItem("brfut-managers") || "[]");
    view.innerHTML = `<div class="card ng-card">${backHome}<h2>New game</h2>
      <p class="muted">Who is the manager? Their name is used in the news and the history.</p>
      <div class="row ng-name"><input id="ng-name" maxlength="40" placeholder="First name and surname" value="${esc(pick.name || "")}" autofocus>
        <button class="primary" id="ng-next">Next ▸</button></div>
      <div class="ng-who">${WHO.map(([k, t, sub]) => `<button class="ng-whob${(pick.women ? "women" : "men") === k ? " on" : ""}" data-w="${k}"><b>${t}</b><span class="muted small">${sub}</span></button>`).join("")}</div>
      ${used.length ? `<div class="muted small">Managers on this device: ${used.map(n => `<button class="chip ng-used" data-n="${esc(n)}">${esc(n)}</button>`).join(" ")}</div>` : ""}
      <div class="muted small" id="ng-msg"></div></div>`;
    const go = () => {
      const name = $("#ng-name").value.trim().replace(/\s+/g, " ");
      if (name.length < 2) { $("#ng-msg").textContent = "Write the manager's name first."; return $("#ng-name").focus(); }
      newGameView(cur, 2, { ...pick, name });
    };
    view.querySelectorAll(".ng-whob").forEach(b => b.onclick = () => { const w = b.dataset.w === "women"; if (w !== !!pick.women) pick.swaps = [];      // (another world of clubs)
      pick.women = w;
      view.querySelectorAll(".ng-whob").forEach(x => x.classList.toggle("on", x === b)); });
    $("#ng-next").onclick = go;
    $("#ng-name").onkeydown = e => { if (e.key === "Enter") go(); };
    view.querySelectorAll(".ng-used").forEach(b => b.onclick = () => { $("#ng-name").value = b.dataset.n; go(); });
    return;
  }
  if (step === 2) {
    view.innerHTML = `<div class="card ng-card"><button class="linkbtn" id="ng-back">‹ Back</button><h2>Level of play</h2>
      <p class="muted">Manager: <b>${esc(pick.name)}</b>. How does the career begin?</p>
      <div class="htiles ng-modes">${MODES.map(m => `<button class="htile ng-mode${pick.mode === m.id ? " on" : ""}" data-m="${m.id}">
        <span class="hicon">${modeIcon(m.icon)}</span><b>${m.title}</b><span class="muted small">${m.sub}</span></button>`).join("")}</div></div>`;
    $("#ng-back").onclick = () => newGameView(cur, 1, pick);
    view.querySelectorAll(".ng-mode").forEach(b => b.onclick = () => newGameView(cur, 3, { ...pick, mode: b.dataset.m }));
    return;
  }
  if (step === 3) return optionsView(cur, pick);
  if (step === "legends") return legendsView(cur, pick);
  if (step === "women") return womenView(cur, pick);
  if (step === "swaps") return swapsView(cur, pick);
  const mode = MODES.find(m => m.id === pick.mode);
  const mine = (pick.legendData || []).filter(x => x.kind !== "nation" && (pick.legends || []).includes(x.key));
  const nLeg = pick.women ? 0 : (pick.legends || []).length;
  const nSw = (pick.swaps || []).length;
  const wIds = pick.women ? [] : (pick.womenClubs || []), wMine = (pick.womenData || []).flatMap(l => l.clubs).filter(c => wIds.includes(c.id));
  view.innerHTML = `<div class="card"><button class="linkbtn" id="ng-back">‹ Back</button><h2>New game</h2>
    <p class="muted">${esc(pick.name)} · ${mode.title}${pick.women ? " · Women's football" : ""}${pick.extras && !pick.women ? " · optional tournaments" : ""}${pick.freestyle ? " · Freestyle" : ""}${pick.experimental ? " · Experimental" : ""}${pick.fairPlay && !pick.women ? " · financial fair play" : ""}${pick.playoffs ? " · play-offs" : ""}${pick.serieE && !pick.women ? " · Série E" : ""}${nLeg ? ` · ${nLeg} fictional or legendary team${nLeg > 1 ? "s" : ""}` : ""}${wIds.length ? ` · ${wIds.length} women's team${wIds.length > 1 ? "s" : ""}` : ""}${nSw ? ` · ${nSw} league swap${nSw > 1 ? "s" : ""}` : ""}. Choose the club${pick.mode === "billionaire" ? " the new owners have bought" : pick.mode === "rags" ? " to rescue" : ""}. Seasons follow the calendar year, starting in 2027.${pick.playoffs || pick.serieE && !pick.women ? " The league chosen here is the club's own today; with the options you ticked it may start in another division." : ""}</p>
    ${wMine.length ? `<div class="lg-mine"><span class="muted small">Manage one of the women's teams you added:</span> ${wMine.map(c => `<button class="chip wm-pick" data-id="${esc(c.id)}">${c.badge ? `<img class="crest" src="${c.badge}" alt="">` : ""} ${esc(c.name)}</button>`).join(" ")}</div>` : ""}
    ${mine.length && !pick.women ? `<div class="lg-mine"><span class="muted small">Manage one of the teams you added:</span> ${mine.map(x => `<button class="chip lg-pick" data-k="${esc(x.key)}">${flagImg(x.flag)} ${esc(x.name)}</button>`).join(" ")}</div>` : ""}
    <div id="picker"></div></div>`;
  $("#ng-back").onclick = () => newGameView(cur, 3, pick);
  const start = c => confirmBox(cur, `${esc(pick.name)} takes charge of ${esc(c.name)}${pick.mode === "realism" ? "" : ` (${mode.title})`}?`, () =>
    busy("Setting up the world…", async () => {
      const r = await api("/api/new", { club: c.id, name: pick.name, mode: pick.mode, extras: !!pick.extras, freestyle: !!pick.freestyle, experimental: pick.experimental ? pick.rules || {} : false, fair_play: !!pick.fairPlay && !pick.women, playoffs: !!pick.playoffs, serie_e: !!pick.serieE && !pick.women, legends: pick.legends || [], women: !!pick.women, womenClubs: wIds, swaps: pick.swaps || [] });
      if (r && r.error) throw new Error(r.error);
      const used = JSON.parse(localStorage.getItem("brfut-managers") || "[]").filter(n => n !== pick.name);
      localStorage.setItem("brfut-managers", JSON.stringify([pick.name, ...used].slice(0, 6)));
      atHome(false); TAB = "club"; $("#btn-next").disabled = false; await refresh();
    }));
  view.querySelectorAll(".lg-pick").forEach(b => b.onclick = () => { const x = mine.find(m => m.key === b.dataset.k); start({ id: "LEG:" + x.key, name: x.name }); });
  view.querySelectorAll(".wm-pick").forEach(b => b.onclick = () => start(wMine.find(c => c.id === b.dataset.id)));
  clubPicker($("#picker"), start, "Manage", { fresh: true, women: !!pick.women, swaps: pick.swaps, map: "new" });
}

// New game: everything that is optional, on a screen of its own. All off is the game as it is.
function optionsView(cur, pick) {
  const tick = (id, key, title, sub, more) => `<label class="ng-opt"><input type="checkbox" id="${id}" data-key="${key}" ${pick[key] ? "checked" : ""}>
    <span><b>${title}</b> ${more}<br><span class="muted small">${sub}</span></span></label>`;
  const choose = (id, n, title, sub, more) => `<div class="ng-opt"><span><b>${title}</b> ${more}<br><span class="muted small">${sub}</span></span>
    <span class="ng-pick"><span class="muted small">${n ? `${n} chosen` : "none"}</span> <button id="${id}">Choose…</button></span></div>`;
  const men = !pick.women, nSwaps = (pick.swaps || []).length;
  const group = (title, items) => { const xs = items.filter(Boolean); return xs.length ? `<section class="ng-group"><h3>${title}</h3><div class="ng-opts">${xs.join("")}</div></section>` : ""; };
  view.innerHTML = `<div class="card ng-card"><button class="linkbtn" id="ng-back">‹ Back</button><h2>Optional items</h2>
    <p class="muted">Nothing here is needed: leave it all as it is for the normal game.</p>
    ${group("Competitions", [
      men && tick("ng-extras", "extras", "Optional tournaments", "Cups of the past, city cups and other extra tournaments.", hint("Cups that no longer exist, with the rules of their last edition (Copa Sul-Minas, Torneio Rio-São Paulo, Copa Mercosul, Copa CONMEBOL, Supercopa Libertadores, UEFA Cup Winners' Cup, UEFA Intertoto Cup, FIFA Confederations Cup), the EFL Trophy, and invented ones: a cup for the clubs of each big capital city and the State Champions Trophy. You choose which of them to play before every season.")),
      tick("ng-po", "playoffs", "Play-offs in every league", "Bigger divisions in two groups, then knockout rounds up to a final.", hint("As the Brasileirão was decided until 2002, now in every league. Divisions grow to as many as 28 clubs, with the strongest of the divisions below. The clubs are split into two groups and play everyone in their group home and away; then come the round of 16 (in leagues of 20 clubs or more), the quarter-finals, the semi-finals and the final, over two legs. In groups of nine clubs or fewer, everyone meets four times. The last divisions with the most clubs have four or eight groups.")),
      men && tick("ng-se", "serieE", "Brasileirão Série E", "A fifth national division in Brazil.", hint("The fifth division that Brazilian clubs proposed to the CBF in 2025 and that never came to be: the Série D shrinks to 20 clubs, played like the Série C, and below it comes a Série E of 64 clubs, filled through the state championships."))])}
    ${group("Clubs", [
      choose("ng-swp", nSwaps, "Clubs in other leagues", "Move clubs to another league or division before the career starts.", hint("Two clubs trade places, so every league keeps its size. They may be from different countries.")),
      men && choose("ng-leg", (pick.legends || []).length, "Fictional and legendary teams", "Clubs of films and TV, and the great sides of history.", hint("Clubs of films and TV (AFC Richmond, Tabajara FC, ...), the great club sides of history (Flamengo 1981, Milan 1989, ...) and the great national teams (every World Cup winner). They join the competitions of their country; their players never age and can be bought like anyone.")),
      men && choose("ng-wom", (pick.womenClubs || []).length, "Women's teams in the men's leagues", "Women's clubs enter the top division of their country.", hint("No realism, just fun: women's clubs enter the top division of their country and play against the men. The weakest clubs go down a division to make room. The players' ratings are EA's own, on the same scale as the men's."))])}
    ${group("Rules", [
      tick("ng-free", "freestyle", "Freestyle mode", "Unlimited rolling substitutions, blue cards, and shootouts after ten fouls.", hint("The same game, with these changes in every match of the career: unlimited substitutions; rolling substitutions (a player who came off may go back on, as often as you like, and he gets his legs back on the bench; one sent off or injured may not); a side's 10th foul of each half gives the other side a shootout in the American style (a run at the keeper from 35 yards, five seconds to score; about 4 in 10 go in); a blue card, between the yellow and the red, for dissent or for a foul that stops a promising attack: the player sits out ten minutes, nobody may come on for him meanwhile, two yellows make a blue, and three yellows, or a blue and a yellow, are a red; and the assistant, when he makes the changes, rotates every minute as often as it helps, to bring on a player who plays the role better or to rest a tired one. Without it, you can still play single matches of the optional tournaments this way, on their pre-match screen.")),
      `<div class="ng-opt"><label><input type="checkbox" id="ng-exp" data-key="experimental" ${pick.experimental ? "checked" : ""}></label>
        <span><label for="ng-exp"><b>Experimental mode</b></label> ${hint("Freestyle with rules of your own: every rule of Freestyle can be switched on or off, and there are more, from no offside to a golden goal. They hold in every match of the career, for all clubs. You can change them later, before any match. Without it, you can still play single matches of the optional tournaments this way, on their pre-match screen.")}<br><span class="muted small">Freestyle with rules of your own: offside, goalkeepers, shootouts instead of draws and more.</span></span>
        <span class="ng-pick"><button id="ng-rules">Choose the rules…</button></span></div>`,
      men && tick("ng-ffp", "fairPlay", "Financial fair play", "A limit on what the squad may cost, with fines and transfer bans.", hint("In the leagues that have the rule, the squad may cost only a share of the club's income. The accounts are checked at the end of every season: a warning first, then fines and a ban on paying transfer fees. Without it you spend as you like, within the club's budgets."))])}
    <div class="row ng-foot"><button class="primary" id="ng-next">Choose the club ▸</button></div></div>`;
  $("#ng-back").onclick = () => newGameView(cur, 2, pick);
  $("#ng-next").onclick = () => newGameView(cur, 4, pick);
  view.querySelectorAll(".ng-opt input").forEach(i => i.onchange = () => {
    pick[i.dataset.key] = i.checked;
    const other = { freestyle: "experimental", experimental: "freestyle" }[i.dataset.key];       // one or the other
    if (other && i.checked) { pick[other] = false; view.querySelector(`[data-key="${other}"]`).checked = false; }
  });
  $("#ng-rules").onclick = () => rulesBox(pick.rules, r => { pick.rules = r; pick.experimental = true; pick.freestyle = false;
    $("#ng-exp").checked = true; $("#ng-free").checked = false; });
  for (const [id, to] of [["#ng-swp", "swaps"], ["#ng-leg", "legends"], ["#ng-wom", "women"]]) if ($(id)) $(id).onclick = () => newGameView(cur, to, pick);
}

// New game: clubs that trade leagues (fm/leagueswap.py). A list on each side; one club of each, and they change places.
const SW_AT = [{}, {}];          // the league shown on each side
async function swapsView(cur, pick) {
  const base = "/api/browse?fresh=1" + (pick.women ? "&women=1" : "");
  const url = more => base + ((pick.swaps || []).length ? "&swaps=" + encodeURIComponent(JSON.stringify(pick.swaps)) : "") + more;
  view.innerHTML = '<div class="card"><p class="muted">Loading…</p></div>';
  const B = await api(base), done = () => newGameView(cur, 3, pick), sel = [null, null];
  const here = c => B.find(b => b.country === c) || B[0];
  [["Brazil", 0], ["Brazil", 1]].forEach(([c, n], i) => {
    if (!B.some(b => b.country === SW_AT[i].country && b.comps.some(x => x.id === SW_AT[i].comp))) {
      const x = here(c); SW_AT[i] = { country: x.country, comp: (x.comps[n] || x.comps[0]).id }; } });
  const crest = c => c.badge ? `<img class="crest" src="${c.badge}" alt="" loading="lazy">` : "";
  view.innerHTML = `<div class="card"><button class="linkbtn" id="sw-back">‹ Back</button><h2>Clubs in other leagues</h2>
    <p class="muted">Pick a club on each side and swap them: each takes the other's place, so every league keeps its size. Between countries, Brazilian clubs give up their state championship too. Clubs keep their city, players and money.</p>
    <div class="sw-cols">${[0, 1].map(i => `<section data-side="${i}"><div class="row"><select class="sw-country" aria-label="Country">${B.map(b => `<option value="${esc(b.country)}">${esc(b.country)}</option>`).join("")}</select>
      <select class="sw-comp" aria-label="League"></select></div>
      <input class="sw-q" placeholder="Search a club…" aria-label="Search a club"><div class="sw-list" role="listbox"></div></section>`).join("")}</div>
    <div class="sw-bar"><div class="sw-now" id="sw-now"></div><button class="primary" id="sw-go" disabled>Swap</button></div>
    <p class="neg small" id="sw-msg" role="alert"></p>
    <div id="sw-made"></div>
    <div class="row wm-foot"><button class="primary" id="sw-done">Done ▸</button> <span class="muted small" id="sw-n"></span></div></div>`;
  const side = i => view.querySelector(`[data-side="${i}"]`);
  const now = () => {
    $("#sw-now").innerHTML = [0, 1].map(i => sel[i] ? `<span>${crest(sel[i])} <b>${esc(sel[i].name)}</b> <span class="muted small">${esc(sel[i].comp_name)}</span></span>` : '<span class="muted">pick a club</span>').join('<span class="sw-x" aria-hidden="true">⇄</span>');
    $("#sw-go").disabled = !(sel[0] && sel[1]);
  };
  const rows = (i, clubs, found) => {
    const box = side(i).querySelector(".sw-list");
    box.innerHTML = clubs.length ? clubs.map(c => `<button role="option" data-id="${esc(c.id)}" aria-selected="${!!sel[i] && sel[i].id === c.id}">${crest(c)}<span><b>${esc(c.name)}</b>
      <span class="muted small">${found ? esc(c.comp_name) : `strength ${c.strength}`}</span></span></button>`).join("") : '<p class="muted">No club found.</p>';
    box.querySelectorAll("button").forEach(b => b.onclick = () => { sel[i] = clubs.find(c => c.id === b.dataset.id); $("#sw-msg").textContent = "";
      box.querySelectorAll("button").forEach(x => x.setAttribute("aria-selected", x === b)); now(); });
  };
  const asked = [0, 0];
  const list = async i => {
    const n = ++asked[i], at = SW_AT[i], q = side(i).querySelector(".sw-q").value.trim();
    const comp = here(at.country).comps.find(c => c.id === at.comp);
    const clubs = await api(url(q ? "&find=" + encodeURIComponent(q) : "&comp=" + encodeURIComponent(at.comp)));
    if (n !== asked[i] || !side(i)) return;                         // a newer list is on its way
    rows(i, q ? clubs : clubs.map(c => ({ ...c, comp: comp.id, comp_name: comp.name })), !!q);
  };
  const comps = i => { side(i).querySelector(".sw-comp").innerHTML = here(SW_AT[i].country).comps.map(c => `<option value="${esc(c.id)}" ${c.id === SW_AT[i].comp ? "selected" : ""}>${esc(c.name)}</option>`).join(""); };
  const made = R => {
    pick.swaps = R.swaps;
    $("#sw-n").textContent = R.rows.length ? `${R.rows.length} chosen` : "none chosen";
    $("#sw-made").innerHTML = R.rows.length ? `<h3>Swaps made</h3><div class="sw-made">${R.rows.map((r, k) => `<div>${[r.a, r.b].map(c => `<span>${crest(c)} <b>${esc(c.name)}</b> <span class="muted small">to</span> <span class="small">${esc(c.comp)}</span></span>`).join("")}
      <button class="linkbtn" data-undo="${k}">Undo</button></div>`).join("")}</div>${R.rows.length > 1 ? '<button class="linkbtn" id="sw-none">Undo all</button>' : ""}` : "";
    view.querySelectorAll("[data-undo]").forEach(b => b.onclick = () => ask(pick.swaps.filter((_, k) => k !== +b.dataset.undo)));
    if ($("#sw-none")) $("#sw-none").onclick = () => ask([]);
  };
  const ask = async swaps => {
    const R = await api("/api/new/swaps", { swaps, women: !!pick.women });
    if (!$("#sw-go")) return;
    const added = R.swaps.length > (pick.swaps || []).length;
    made(R);
    $("#sw-msg").textContent = R.error || "";
    if (added || !R.error) { sel[0] = sel[1] = null; view.querySelectorAll(".sw-q").forEach(x => { x.value = ""; }); }
    now(); list(0); list(1);
  };
  [0, 1].forEach(i => {
    const cs = side(i).querySelector(".sw-country"), cc = side(i).querySelector(".sw-comp"), q = side(i).querySelector(".sw-q");
    const fresh = () => { sel[i] = null; q.value = ""; now(); list(i); };
    cs.value = SW_AT[i].country; comps(i);
    cs.onchange = () => { SW_AT[i] = { country: cs.value, comp: here(cs.value).comps[0].id }; comps(i); fresh(); };
    cc.onchange = () => { SW_AT[i].comp = cc.value; fresh(); };
    typeSearch(q, () => { sel[i] = null; now(); list(i); });
  });
  $("#sw-go").onclick = () => ask([...(pick.swaps || []), [sel[0].id, sel[0].comp, sel[1].id, sel[1].comp]]);
  $("#sw-back").onclick = done; $("#sw-done").onclick = done;
  now(); ask(pick.swaps || []);
}

// New game: which fictional clubs and legendary sides join the world (fm/legends.py)
const LEG_KINDS = [["fictional", "Fictional clubs", "From films, series and TV shows. Each joins the division its story puts it in."],
  ["club", "Legendary club sides", "The great sides of history. Each takes its club's ground, colours and crest and joins the top division of its country (a Brazilian side also its state's first division); the weakest clubs go down a division to make room."],
  ["nation", "Legendary national teams", "Every World Cup winner, and Hungary 1954, the Netherlands 1974 and Brazil 1982. Each plays as a national team of its confederation; its players belong to a club of the same name that plays no competition."]];
async function legendsView(cur, pick) {
  if (!pick.legendData) { view.innerHTML = '<div class="card"><p class="muted">Loading…</p></div>'; pick.legendData = await api("/api/legends"); }
  const D = pick.legendData, on = new Set(pick.legends || []);
  const item = x => `<label class="lg-item${on.has(x.key) ? " on" : ""}" title="${esc(x.note)}"><input type="checkbox" data-k="${esc(x.key)}" ${on.has(x.key) ? "checked" : ""}>
    <span><b>${flagImg(x.flag)} ${esc(x.name)}</b>${x.nickname ? ` <i class="muted">${esc(x.nickname)}</i>` : ""}<br>
    <span class="muted small">${esc(x.kind === "fictional" ? x.from : x.note)}</span><br>
    <span class="muted small">${esc(x.place)} · strength ${x.strength}</span></span></label>`;
  view.innerHTML = `<div class="card"><button class="linkbtn" id="lg-back">‹ Back</button><h2>Fictional and legendary teams</h2>
    <p class="muted">Tick the teams that enter this career. Their players never age, grow or retire; you can buy or loan them like any player, and their club then loses them. Other clubs do not buy them.</p>
    ${LEG_KINDS.map(([k, title, sub]) => { const xs = D.filter(x => x.kind === k); return `<section class="lg-sec"><header><h3>${title} <span class="muted small">(${xs.length})</span></h3>
      <button class="linkbtn lg-all" data-k="${k}">All</button> · <button class="linkbtn lg-none" data-k="${k}">None</button></header>
      <p class="muted small">${sub}</p><div class="lg-grid">${xs.map(item).join("")}</div></section>`; }).join("")}
    <div class="row"><button class="primary" id="lg-done">Done ▸</button> <span class="muted small" id="lg-n"></span></div></div>`;
  const count = () => { $("#lg-n").textContent = on.size ? `${on.size} chosen` : "none chosen"; };
  const sync = () => { view.querySelectorAll(".lg-item input").forEach(i => { i.checked = on.has(i.dataset.k); i.closest(".lg-item").classList.toggle("on", i.checked); }); count(); };
  view.querySelectorAll(".lg-item input").forEach(i => i.onchange = () => { i.checked ? on.add(i.dataset.k) : on.delete(i.dataset.k); sync(); });
  view.querySelectorAll(".lg-all").forEach(b => b.onclick = () => { D.filter(x => x.kind === b.dataset.k).forEach(x => on.add(x.key)); sync(); });
  view.querySelectorAll(".lg-none").forEach(b => b.onclick = () => { D.filter(x => x.kind === b.dataset.k).forEach(x => on.delete(x.key)); sync(); });
  const done = () => newGameView(cur, 3, { ...pick, legends: D.map(x => x.key).filter(k => on.has(k)) });
  $("#lg-back").onclick = done; $("#lg-done").onclick = done;
  count();
}

// New game: which women's clubs join the men's leagues (fm/women.py)
async function womenView(cur, pick) {
  if (!pick.womenData) { view.innerHTML = '<div class="card"><p class="muted">Loading…</p></div>'; pick.womenData = await api("/api/women"); }
  const D = pick.womenData, on = new Set(pick.womenClubs || []);
  const item = c => `<label class="lg-item wm-item${on.has(c.id) ? " on" : ""}"><input type="checkbox" data-k="${esc(c.id)}" ${on.has(c.id) ? "checked" : ""}>
    ${c.badge ? `<img class="crest" src="${c.badge}" alt="" loading="lazy">` : ""}<span><b>${esc(c.name)}</b><br><span class="muted small">${c.city ? `${esc(c.city)} · ` : ""}strength ${c.strength}</span></span></label>`;
  view.innerHTML = `<div class="card"><button class="linkbtn" id="lg-back">‹ Back</button><h2>Women's teams in the men's leagues</h2>
    <p class="muted">Tick the teams that enter this career. Each joins the top division of its country and plays against the men; the weakest clubs go down a division to make room. The players age, move and retire like anyone.</p>
    <div class="row"><button class="wm-top" data-n="1">The best of each league</button><button class="wm-top" data-n="3">The best three of each league</button><button class="linkbtn" id="wm-clear">None</button></div>
    ${D.map(l => `<section class="lg-sec"><header><h3>${flagImg(l.flag)} ${esc(l.name)} <span class="muted small">(${l.clubs.length})</span></h3>
      <button class="linkbtn wm-all" data-k="${esc(l.id)}">All</button> · <button class="linkbtn wm-none" data-k="${esc(l.id)}">None</button></header>
      <p class="muted small">Into: ${esc(l.into)} (${l.size} clubs)</p><div class="lg-grid wm-grid">${l.clubs.map(item).join("")}</div></section>`).join("")}
    <div class="row wm-foot"><button class="primary" id="lg-done">Done ▸</button> <span class="muted small" id="lg-n"></span></div></div>`;
  const sync = () => { view.querySelectorAll(".wm-item input").forEach(i => { i.checked = on.has(i.dataset.k); i.closest(".lg-item").classList.toggle("on", i.checked); });
    $("#lg-n").textContent = on.size ? `${on.size} chosen` : "none chosen"; };
  view.querySelectorAll(".wm-item input").forEach(i => i.onchange = () => { i.checked ? on.add(i.dataset.k) : on.delete(i.dataset.k); sync(); });
  const league = b => D.find(l => l.id === b.dataset.k).clubs;
  view.querySelectorAll(".wm-all").forEach(b => b.onclick = () => { league(b).forEach(c => on.add(c.id)); sync(); });
  view.querySelectorAll(".wm-none").forEach(b => b.onclick = () => { league(b).forEach(c => on.delete(c.id)); sync(); });
  view.querySelectorAll(".wm-top").forEach(b => b.onclick = () => { on.clear(); D.forEach(l => l.clubs.slice(0, +b.dataset.n).forEach(c => on.add(c.id))); sync(); });
  $("#wm-clear").onclick = () => { on.clear(); sync(); };
  const done = () => newGameView(cur, 3, { ...pick, womenClubs: [...on] });
  $("#lg-back").onclick = done; $("#lg-done").onclick = done;
  sync();
}

function loadView(cur, saves) {
  atHome(true);
  view.innerHTML = `<div class="card">${backHome}<h2>Load game</h2>
    ${saves.length ? `<div class="scrollx"><table class="saves"><tr><th></th><th>Save</th><th>Manager</th><th>Club</th><th>In the game</th><th>Saved</th><th></th></tr>
    ${saves.map(s => `<tr><td>${s.badge ? `<img class="crest" src="${s.badge}" alt="">` : ""}</td><td><b>${esc(s.name)}</b></td><td>${esc(s.manager || "")}</td><td>${esc(s.club || "—")}</td>
      <td>${s.date ? fmtDate(s.date) : '<span class="muted">?</span>'}</td><td class="muted small">${new Date(s.time * 1000).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</td>
      <td><button class="primary" data-n="${esc(s.name)}">Load</button></td></tr>`).join("")}</table></div>` : '<p class="muted">No saved games yet.</p>'}</div>`;
  view.querySelectorAll("button[data-n]").forEach(b => b.onclick = () => confirmBox(cur, `Load “${esc(b.dataset.n)}”?`, () =>
    busy("Loading…", async () => { await api("/api/load", { name: b.dataset.n }); atHome(false); TAB = "club"; LV = null; $("#btn-next").disabled = false; await refresh(); })));
}

// ------------------------------------------------------------------------------- club editor
function editorView() {
  atHome(true);
  view.innerHTML = `<div class="card">${backHome}<div class="row"><h2>Club editor${hint("Changes are saved at once and apply to every <b>new game</b>; careers already in progress keep their clubs as they were.")}</h2><div class="spacer"></div><button class="primary" id="ed-create">Create a club</button></div>
    <div id="ed-own"></div><div id="picker"></div></div><div id="ed"></div>`;
  $("#ed-create").onclick = () => clubForm(id => { drawCreated(); editClub(id); });
  drawCreated();
  clubPicker($("#picker"), c => editClub(c.id), "Edit", { fresh: true });
}

async function editClub(id) {
  const E = await api("/api/editor/club?id=" + encodeURIComponent(id));
  const kitNames = Object.keys(E.kits);
  let curKit = kitNames[0];
  const KF = { shirt: "Shirt", shirt2: "Pattern colour", sleeves: "Sleeves", shorts: "Shorts", socks: "Socks", trim: "Trim", number: "Numbers" };
  const patterns = ["plain", "stripes", "hoops", "halves", "sash", "diagonal", "diagonals", "pinstripes", "chevron", "quarters"];
  // the real kit maker and sponsors a new game gives the club, drawn on its kits
  const sp = E.sponsors || {};
  const logos = [...(E.badge ? [["crest", "Club crest", E.name, E.badge]] : []), ["supplier", "Kit maker", sp.kit?.name, sp.kit?.logo], ["sponsor", "Master sponsor", sp.master?.name, sp.master?.logo],
    ["sleeve", "Sleeve sponsor", sp.sleeve?.name, sp.sleeve?.logo], ["shorts", "Shorts sponsor", sp.shorts?.name, sp.shorts?.logo],
    ["back", "Back sponsor", sp.back?.name, sp.back?.logo], ["lowback", "Lower back", sp.lowback?.name, sp.lowback?.logo]].filter(x => x[2] || x[3]);
  let back = false;
  const kitOpts = () => ({ crest: E.badge, supplier: sp.kit?.logo, supplierName: sp.kit?.name, sponsor: sp.master?.name, sponsorLogo: sp.master?.logo,
    sleeveName: sp.sleeve?.name, sleeveLogo: sp.sleeve?.logo, shortsName: sp.shorts?.name, shortsLogo: sp.shorts?.logo,
    backName: sp.back?.name, backLogo: sp.back?.logo, extras: sp.lowback ? { lowback: sp.lowback } : {}, back });
  const draw = msg => {
    const k = E.kits[curKit];
    $("#ed").innerHTML = `<div class="card edcard">
      <div class="row" style="gap:12px">${E.badge ? `<img src="${E.badge}" class="hcrest" alt="">` : ""}<h2 style="margin:0">${esc(E.name)}</h2>
        <span class="muted">${esc(E.country)}${E.state ? " · " + esc(E.state) : ""}</span>${E.created ? '<span class="chip">created by you</span><button class="linkbtn" id="ed-badge">Change the badge…</button><button class="linkbtn" id="ed-del">Delete this club…</button>' : E.edited ? '<span class="chip">edited</span>' : ""}
        <div class="spacer"></div><span class="muted small" id="ed-msg">${msg || ""}</span><button id="ed-reset">Undo all edits of this club</button><button class="primary" id="ed-save">Save changes</button></div>
      <div class="edgrid">
        <div><h3>Club</h3>
          <label>Name <input data-c="name" value="${esc(E.name)}"></label>
          <label>City <input data-c="city" value="${esc(E.city || "")}"></label>
          <label>Stadium <input data-c="stadium" value="${esc(E.stadium || "")}"></label>
          <label>Capacity <input data-c="capacity" type="number" min="0" value="${E.capacity ?? ""}"></label>
          <label>Club colours <input type="color" data-col="0" value="${E.colors[0]}"> <input type="color" data-col="1" value="${E.colors[1]}"></label></div>
        <div><h3>Kits</h3><div class="row" data-ctx="kit">${kitNames.map(n => `<button class="${n === curKit ? "primary" : ""}" data-k="${n}">${n}</button>`).join("")}</div>
          <div class="kitwrap" style="margin-top:8px"><div><div id="ed-kit">${renderKit(k, kitOpts())}</div>
            <div class="kit-side" data-ctx="kit"><button class="${back ? "" : "on"}" data-side="0">Front</button><button class="${back ? "on" : ""}" data-side="1">Back</button></div></div>
          <div class="kitform">${Object.entries(KF).map(([f, l]) => `<label>${l} <input type="color" data-f="${f}" value="${k[f]}"></label>`).join("")}
            <label>Pattern <select data-f="pattern">${patterns.map(p => patternOption(p, k.pattern)).join("")}</select></label>
            ${emblemSelect(k)}</div></div>${logoPanelHtml(logos.concat(emblemLogo(k)))}</div>
      </div>
      <div class="row"><h3>Squad <span class="muted small">${E.players.length} players · a new overall moves all the player's attributes by the same amount</span></h3>
        <div class="spacer"></div><button class="primary" id="ed-newp">Create a player</button></div>
      <table class="edsquad"><tr><th>Pos</th><th>Name</th><th class="num">No.</th><th class="num">Age</th><th class="num">Overall</th><th></th></tr>
      ${E.players.map((p, i) => p.created ? `<tr class="edited"><td>${p.pos}</td>
        <td><b>${esc(p.name)}</b> <span class="muted small">${esc(p.nat || "")}</span> <span class="chip">created by you</span></td>
        <td class="num">${p.num ?? ""}</td><td class="num">${p.age ?? ""}</td><td class="num">${p.rating}</td>
        <td><button class="linkbtn" data-ch="${i}">Change…</button> <button class="linkbtn" data-mv="${i}">Move to another club…</button> <button class="linkbtn" data-rmp="${i}">Delete</button></td></tr>` : `<tr class="${p.edited ? "edited" : ""}"><td><select data-p="${i}" data-f="pos">${E.positions.map(x => `<option ${x === p.pos ? "selected" : ""}>${x}</option>`).join("")}</select></td>
        <td><input data-p="${i}" data-f="name" value="${esc(p.name)}"> <span class="muted small">${esc(p.nat || "")}</span></td>
        <td class="num"><input data-p="${i}" data-f="number" type="number" min="1" max="99" value="${p.num ?? ""}" class="w3"></td>
        <td class="num"><input data-p="${i}" data-f="age" type="number" min="15" max="45" value="${p.age ?? ""}" class="w3"></td>
        <td class="num"><input data-p="${i}" data-f="rating" type="number" min="20" max="99" value="${p.rating}" class="w3"></td>
        <td><button class="linkbtn" data-mv="${i}">Move to another club…</button></td></tr>`).join("")}</table></div>`;
    $("#ed").querySelectorAll("[data-c]").forEach(x => x.oninput = () => { E[x.dataset.c] = x.value; });
    $("#ed").querySelectorAll("[data-col]").forEach(x => x.oninput = () => { E.colors[+x.dataset.col] = x.value; });
    $("#ed").querySelectorAll("[data-k]").forEach(b => b.onclick = () => { curKit = b.dataset.k; draw(); });
    const redraw = () => { E.kitsChanged = true; $("#ed-kit").innerHTML = renderKit(k, kitOpts()); enableLogoDrag($("#ed-kit"), k, redraw, back); };
    $("#ed").querySelectorAll(".kitform [data-f]").forEach(x => x.oninput = () => { k[x.dataset.f] = x.value; redraw(); });
    $("#ed").querySelectorAll("[data-side]").forEach(b => b.onclick = () => { back = b.dataset.side === "1"; draw(); });
    $("#ed").querySelector("[data-emblem]").onchange = e => { k.emblem = e.target.value; E.kitsChanged = true; draw(); };
    wireLogoPanel($("#ed"), k, logos.concat(emblemLogo(k)), redraw, () => E.kits[curKit] === k);
    enableLogoDrag($("#ed-kit"), k, redraw, back);
    $("#ed").querySelectorAll("[data-p]").forEach(x => x.oninput = () => { const p = E.players[+x.dataset.p];
      p[x.dataset.f === "number" ? "num" : x.dataset.f] = x.value; p.changed = true; });
    $("#ed").querySelectorAll("[data-mv]").forEach(b => b.onclick = () => movePlayer(E, E.players[+b.dataset.mv]));
    $("#ed").querySelectorAll("[data-ch]").forEach(b => b.onclick = () => playerForm(E, E.players[+b.dataset.ch].id));
    $("#ed").querySelectorAll("[data-rmp]").forEach(b => b.onclick = () => deleteCreated(E, E.players[+b.dataset.rmp]));
    $("#ed-newp").onclick = () => playerForm(E);
    if (E.created) { $("#ed-badge").onclick = () => badgeForm(E); $("#ed-del").onclick = () => deleteClub(E); }
    $("#ed-save").onclick = async () => {
      const body = { id: E.id, name: E.name, city: E.city, stadium: E.stadium, capacity: E.capacity, colors: E.colors,
        players: E.players.filter(p => p.changed).map(p => ({ id: p.id, name: p.name, number: p.num, age: p.age, pos: p.pos, rating: p.rating })) };
      if (E.kitsChanged) body.kits = E.kits;
      const r = await api("/api/editor/save", body);
      Object.assign(E, r); E.kitsChanged = false; draw("Saved. New games will use these changes.");
    };
    $("#ed-reset").onclick = async () => { if (!confirm(`Undo every edit of ${E.name} and its players? Players you created stay.`)) return;
      await busy("Reloading the original data…", async () => { Object.assign(E, await api("/api/editor/reset", { id: E.id })); E.kitsChanged = false; }); draw("Back to the original data."); };
  };
  draw();
  $("#ed").scrollIntoView({ behavior: "smooth" });
}

function movePlayer(E, p) {
  const box = document.createElement("div");
  box.className = "cardov";
  box.innerHTML = `<div class="pcard-wrap confirmbox"><h3>Move ${esc(p.name)} to…</h3>
    <div class="row"><input id="mv-q" placeholder="Club name" autofocus><button id="mv-go">Search</button></div><div id="mv-hits" class="cp-list"></div>
    <div class="row" style="justify-content:flex-end"><button id="mv-no">Cancel</button></div></div>`;
  document.body.appendChild(box);
  const close = () => box.remove();
  box.querySelector("#mv-no").onclick = close;
  box.onclick = e => { if (e.target === box) close(); };
  const go = async () => {
    const hits = (await api("/api/editor/search?q=" + encodeURIComponent(box.querySelector("#mv-q").value))).filter(c => c.id !== E.id);
    box.querySelector("#mv-hits").innerHTML = hits.map(c => `<button class="cp-club" data-id="${esc(c.id)}">${c.badge ? `<img src="${c.badge}" alt="">` : `<span class="nobadge"></span>`}
      <span class="cp-n">${esc(c.name)}</span><span class="muted small">${esc(c.country)}</span><span class="cp-act">Move ›</span></button>`).join("") || '<p class="muted">No club found.</p>';
    box.querySelectorAll(".cp-club").forEach(b => b.onclick = async () => {
      const r = await api("/api/editor/move", { player: p.id, to: b.dataset.id });
      close(); if (r.error) return alert(r.error);
      E.players = r.players; editClubRedraw(E, `${p.name} moved.`);
    });
  };
  box.querySelector("#mv-go").onclick = go; box.querySelector("#mv-q").onkeydown = e => { if (e.key === "Enter") go(); };
}
// after a move, re-open the editor with the fresh squad
function editClubRedraw(E, msg) { editClub(E.id).then(() => { const m = $("#ed-msg"); if (m) m.textContent = msg; }); }
