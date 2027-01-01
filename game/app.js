const $ = s => document.querySelector(s);
const view = $("#view");
let S = null, OPT = null, TAB = "club";
const eur = x => "€" + Math.round(x || 0).toLocaleString("en");
const esc = s => String(s ?? "").replace(/[<>&"]/g, c => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;" }[c]));
// an ⓘ button: what a screen or an action does, shown on hover, focus or tap (html: trusted markup of the page)
const hint = html => `<span class="ibtn" tabindex="0" role="button" aria-label="More information">i<span class="tipbox">${html}</span></span>`;
(() => {
  let tip = null, owner = null;
  const hide = () => { if (tip) tip.hidden = true; owner = null; };
  const show = b => {
    if (!tip) { tip = document.createElement("div"); tip.id = "tipfloat"; document.body.appendChild(tip); }
    const box = b.querySelector(".tipbox");
    tip.innerHTML = box ? box.innerHTML : esc(b.dataset.tip || "");
    tip.hidden = false; owner = b;
    const r = b.getBoundingClientRect(), w = Math.min(360, innerWidth - 16);
    tip.style.maxWidth = w + "px"; tip.style.left = "0px"; tip.style.top = "0px";
    const t = tip.getBoundingClientRect();
    tip.style.left = Math.max(8, Math.min(r.left + r.width / 2 - t.width / 2, innerWidth - t.width - 8)) + "px";
    tip.style.top = (r.bottom + 6 + t.height > innerHeight ? r.top - t.height - 6 : r.bottom + 6) + "px";
  };
  document.addEventListener("mouseover", e => { const b = e.target.closest?.(".ibtn"); if (b) show(b); else if (owner && !owner.contains(document.activeElement)) hide(); });
  document.addEventListener("focusin", e => { const b = e.target.closest?.(".ibtn"); b ? show(b) : hide(); });
  document.addEventListener("click", e => { const b = e.target.closest?.(".ibtn"); if (b) { e.preventDefault(); e.stopPropagation(); owner === b && !tip.hidden ? hide() : show(b); } else hide(); }, true);
  document.addEventListener("scroll", hide, true);
  document.addEventListener("keydown", e => { if (e.key === "Escape") hide(); });
})();

async function busy(text, fn) {
  $("#overlay-text").textContent = text; $("#overlay").hidden = false;
  try { return await fn(); } catch (e) { alert(e.message); } finally { $("#overlay").hidden = true; }
}
// what the kit drawing shows: crest, supplier logo, and the shirt sponsors (logos when we have them)
const kitSponsors = c => { const s = c.shirt_sponsors || {};
  return { crest: c.badge, supplier: c.supplier_logo, supplierName: c.supplier, sponsor: c.master, sponsorLogo: s.master && s.master.logo,
           sleeveName: s.sleeve?.name, shortsName: s.shorts?.name, sleeveLogo: s.sleeve && s.sleeve.logo, shortsLogo: s.shorts && s.shorts.logo,
           extras: Object.fromEntries(["lowback", "shoulder", "hem", "side", "nape", "shorts_back", "socks"].filter(k => s[k]).map(k => [k, { name: s[k].name, logo: s[k].logo }])) }; };
const crest = c => c && c.badge ? `<img class="crest" src="${c.badge}" alt="">` : (c && c.flag ? `<span class="flag">${flagImg(c.flag)}</span>` : "");
// a rivalry between the two clubs of a fixture (fm/rivalry.py): its name, how fierce, its rating out of 10
const derbyChip = d => `<span class="derby" title="rivalry ${d.rating}/10 (how strong it is nowadays)">${ic("swords")} ${d.name ? esc(d.name) : "Rivals"} · ${d.feel} · ${d.rating.toFixed(1)}/10</span>`;
const club = c => `<span class="club" ${c && c.id && !String(c.id).startsWith("NAT:") ? `data-club="${esc(c.id)}"` : ""}>${crest(c)}${esc(c.name)}</span>`;
const styleName = id => { const s = OPT && OPT.styles.find(x => x.id === id); return s ? s.en : id; };

let WOMEN_N = 0;                              // she and he in the texts (i18n.js): a women's career, or women among the men
async function womenTexts(n) {
  if (n === "all" || !n) { WOMEN_N = 0; return I18N.women(n); }
  if (n !== WOMEN_N) { WOMEN_N = n; I18N.women("names", await api("/api/women/names")); }
}

async function refresh() {
  S = await api("/api/state");
  if (!S.game) { musicRelease(); I18N.women(0); return home(); }
  await womenTexts(S.women);
  atHome(false);
  document.body.classList.toggle("haschallenge", !!S.challenge);       // the Challenge tab (challenges.js)
  if (!S.live) {
    maybeCelebrate(S.celebrate);                    // a title won: confetti and fireworks (celebrate.js)
    musicRelease();                                 // no match on: a song held back at kick-off plays again, after the celebration
  }
  OPT = OPT || await api("/api/options");
  if (S.unemployed && S.live && !LV) { LV = await api("/api/live"); SEEN_EVENTS = LV.match.events.length; drawLive(); return; }
  if (S.unemployed) return unemployedView();
  document.querySelectorAll("#tabs button").forEach(b => b.disabled = false);
  const jb = document.querySelector('#tabs [data-tab="jobs"]');
  jb.innerHTML = "Jobs" + (S.manager && S.manager.offers ? ` <span class="badge">${S.manager.offers}</span>` : "");
  document.querySelector('#tabs [data-tab="market"]').innerHTML = "Transfers" + (S.inbox ? ` <span class="badge">${S.inbox}</span>` : "");
  updateMsgBadge(S.messages || 0);
  const c = S.club;
  $("#clubhead").innerHTML = `${c.badge ? `<img src="${c.badge}" alt="">` : ""}<span class="cname">${esc(c.name)}</span>`;
  $("#date").textContent = fmtDate(S.date);
  $("#btn-next").textContent = nextLabel();
  if (S.live && !LV) { LV = await api("/api/live"); SEEN_EVENTS = LV.match.events.length; drawLive(); return; }
  show(TAB);
}

function newGame() {
  $("#clubhead").innerHTML = ""; $("#btn-next").disabled = true;
  view.innerHTML = `<div class="card"><h3>New career</h3><div class="row">
    <input id="q" placeholder="Club name…" autofocus> <button id="go">Search</button></div><div id="hits"></div></div>`;
  const search = async () => {
    if (!$("#q").value.trim()) return;
    $("#hits").innerHTML = `<p class="muted">Searching…</p>`;
    const hits = await api("/api/clubs?q=" + encodeURIComponent($("#q").value));
    if (!hits.length) { $("#hits").innerHTML = `<p class="muted">No club matches “${esc($("#q").value)}”.</p>`; return; }
    $("#hits").innerHTML = `<table><tr><th>Club</th><th>Country</th><th class="num">Players</th><th class="num">Strength</th><th></th></tr>` +
      hits.map(h => `<tr><td>${esc(h.name)}</td><td>${esc(h.country)}${h.state ? " · " + h.state : ""}</td><td class="num">${h.players}</td>
      <td class="num">${h.strength}</td><td><button data-id="${esc(h.id)}" class="primary">Manage</button></td></tr>`).join("") + "</table>";
    $("#hits").querySelectorAll("button").forEach(b => b.onclick = () =>
      busy("Setting up the world…", async () => { await api("/api/new", { club: b.dataset.id }); $("#btn-next").disabled = false; await refresh(); }));
  };
  $("#go").onclick = search; $("#q").onkeydown = e => { if (e.key === "Enter") search(); };
}

function nextLabel() {
  if (!S || !S.game) return "Next match ▸";
  if (S.live) return "Resume match ▸";
  if (S.season_break) return `Start ${S.year + 1} season ▸`;
  if (TAB === "prematch" && PM) return "Kick off ▸";
  return matchDay() ? "Next match ▸" : "Advance ▸";
}
// today is one of the user's match days (the match not played yet)
function matchDay() { return !!(S && S.next && !S.next.played && S.next.date === S.date); }
// After advancing (a day, to the next match, to a date: the top button or the Calendar) the game shows Home, where
// the inbox and the next match are; the Calendar page can turn that off (then you stay where you were, and the
// next match opens its pre-match screen as before).
const homeAfterAdvance = () => localStorage.getItem("brfut.homeAfterAdvance") !== "0";
async function advanceDay() {
  const r = await busy("A day goes by…", () => api("/api/day", {}));
  if (!r) return;
  if (r.sacked || r.season_break || r.stopped || (r.ok && homeAfterAdvance())) TAB = "club";
  await refresh();
  if (!r.ok && r.msg && !r.match_today && !r.season_break) toast(r.msg);
  stoppedNote(r);
}
// the pre-match screen of today's match (or, with nothing today, of the next one: the days in between are played)
async function goToMatch() {
  await busy(S && (S.next || S.still_in) ? "Advancing to your next match…" : "Advancing to 30 December…", goPrematch);
}
async function advanceToNextMatch() {
  if (S.season_break) return startNextSeason();
  if (!homeAfterAdvance()) return goToMatch();
  const r = await busy(S && (S.next || S.still_in) ? "Advancing to your next match…" : "Advancing to 30 December…",
    () => api("/api/advance", { to: "match" }));
  if (!r) return;
  if (r.replay) return goToMatch();
  TAB = "club"; await refresh(); stoppedNote(r);
}
async function advanceToDate(day, sim) {
  const r = await busy(`Advancing to ${fmtDate(day)}…`, () => api("/api/advance", { to: "date", date: day, sim }));
  if (!r) return;
  if (!r.ok) { if (r.replay) return goToMatch(); return toast(r.msg); }
  if (homeAfterAdvance() || r.stopped || r.sacked || r.season_break) TAB = "club";
  await refresh();
  if (r.stopped) stoppedNote(r);
  else if (r.reason === "match_day") toast(`Stopped on ${dShort(r.date)}: you have a match today.`);
  else if (r.reason === "season_break") toast("The season is over: renew contracts, then start the next one.");
}
function show(tab) {
  if (tab !== TAB) window.scrollTo(0, 0);
  TAB = tab;
  if (tab !== "prematch") { LU_HOST = null; PM = null; }
  LU_NAT = tab === "natlineup" || (tab === "prematch" && !!(PM && PM.national));
  LU_U20 = tab === "prematch" && !!(PM && PM.u20);
  LU_2 = tab === "lineup2";
  if (S && S.game && !S.unemployed) $("#btn-next").textContent = nextLabel();
  view.toggleAttribute("data-fem", !!(S && S.club && S.club.women && /^(lineup2?|squad|tactics|training|prematch|academy|u20|room)$/.test(tab)));   // her club's own players
  if (LV) { pause(); document.body.classList.remove("inlive"); LV = null; PANEL = false; }
  document.querySelectorAll("#tabs button").forEach(b => b.classList.toggle("on", b.dataset.tab === tab));
  ({ club: viewClub, challenge: () => viewChallenge(), squad: viewSquad, tactics: viewTactics, training: viewTraining, sponsors: viewSponsors, stadium: () => viewStadium(),
     kits: () => viewKits(), tables: () => viewTables(), fixtures: () => viewFixtures(), market: viewMarket, lineup: viewLineup, lineup2: viewLineup, natlineup: viewLineup, natcall: () => viewCallups(), jobs: () => viewJobs(),
     world: viewWorld, referees: () => viewReferees(), trophies: viewTrophies, awards: () => viewAwards(), inbox: () => viewInbox(), mycareer: viewMyCareer, history: () => viewHistory(), calendar: () => viewCalendar(), academy: viewAcademy, u20: () => viewU20(), rivalries: () => viewRivalries(), scouting: viewScouting, clubs: () => { CLUB_BACK = null; viewClubs(); }, fans: () => viewFanRanking(), room: () => viewRoom(), staff: () => viewStaff(), members: () => viewMembers(), partners: () => viewPartners(), roundup: () => viewRoundup(), money: () => viewMoney(), vision: () => viewVision(), deadline: () => viewDeadline(), prematch: viewPrematch })[tab]();
}
document.querySelectorAll("#tabs button").forEach(b => b.onclick = () => show(b.dataset.tab));
// two rows: the groups, then the tabs of the open group. Every place that marks or disables a tab (#tabs buttons)
// keeps working: the groups follow the tabs through syncGroups.
const LAST_IN_GROUP = {};
function syncGroups() {
  const tabs = [...document.querySelectorAll("#tabs button")];
  const on = tabs.find(b => b.classList.contains("on"));
  const g = on ? on.dataset.g : null;
  if (on) LAST_IN_GROUP[g] = on.dataset.tab;
  const shown = g || document.querySelector("#groups button.on")?.dataset.group;
  document.querySelectorAll("#groups button").forEach(b => {
    const mine = tabs.filter(t => t.dataset.g === b.dataset.group);
    b.classList.toggle("on", b.dataset.group === g);
    b.disabled = mine.every(t => t.disabled);
    b.classList.toggle("hasbadge", mine.some(t => t.querySelector(".badge")));
  });
  const mine = tabs.filter(t => t.dataset.g === shown);
  tabs.forEach(t => t.hidden = t.dataset.g !== shown);
  document.querySelector("#tabs").classList.toggle("single", mine.length < 2);
  // Keep the selected section visible on narrow screens, including after a calendar stop.
  for (const active of [on, document.querySelector("#groups button.on")]) {
    if (!active || active.hidden) continue;
    const row = active.parentElement;
    const rect = active.getBoundingClientRect(), area = row.getBoundingClientRect();
    if (rect.left < area.left || rect.right > area.right)
      row.scrollLeft += rect.left - area.left - (area.width - rect.width) / 2;
  }
}
document.querySelectorAll("#groups button").forEach(b => b.onclick = () => {
  const tabs = [...document.querySelectorAll(`#tabs button[data-g="${b.dataset.group}"]`)].filter(t => !t.disabled);
  const last = tabs.find(t => t.dataset.tab === LAST_IN_GROUP[b.dataset.group]);
  if (tabs.length) show((last || tabs[0]).dataset.tab);
});
new MutationObserver(syncGroups).observe(document.querySelector("#tabs"),
  { subtree: true, childList: true, attributes: true, attributeFilter: ["class", "disabled"] });
syncGroups();

$("#btn-next").onclick = async () => {
  if (S && S.unemployed && S.live) { LV = await api("/api/live"); SEEN_EVENTS = LV.match.events.length; drawLive(); return; }
  if (S && S.unemployed && TAB === "prematch" && PM) return kickOff();
  if (S && S.unemployed && matchDay()) return goToMatch();      // the national team he coaches plays today
  if (S && S.unemployed) { const r = await busy("A week goes by…", () => api("/api/wait", { days: 7 })); TAB = "jobs"; await refresh();
    if (r && r.match_day) toast("Your national team plays today."); else stoppedNote(r); return; }
  if (S && S.live) { LV = await api("/api/live"); SEEN_EVENTS = LV.match.events.length; drawLive(); return; }
  if (S && S.season_break) return startNextSeason();
  if (TAB === "prematch" && PM) return kickOff();
  if (!matchDay()) return advanceDay();
  await goToMatch();
};

function matchHtml(m) {
  const ev = { goal: ic("ball"), yellow: ic("yellow"), blue: ic("blue"), red: ic("red"), injury: ic("injury"), sub: ic("sub"), pens: ic("target"), penmiss: ic("miss"), somiss: ic("miss"), ...EV_ICON };
  const extra = e => e[2] === "sub" ? " for " + `<span data-raw>${esc(e[4])}</span>` : e[2] === "goal" ? goalTag(e) + (e[5] === "SO" && e[7] ? ` <span class="muted">${soText(e[7])}</span>` : "") + (e[4] ? ` <span class="muted">assist ${esc(e[4])}</span>` : "") + (e[6] != null ? ` <span class="muted">xG ${(+e[6]).toFixed(2)}</span>` : "")
    : e[2] === "penmiss" ? ` (P) ${({ saved: "saved", post: "hit the post", over: "over the bar" })[e[4]] || "missed"}`
    : e[2] === "somiss" ? ` (SO) ${soText(e[4])}` : e[2] === "blue" ? ` <span class="muted">${BLUE_WHY[e[4]] || ""}, ten minutes off</span>` : e[2] === "back" ? ` <span class="muted">${backTxt(e)}</span>` : e[4] ? " · " + esc(e[4]) : "";
  const sideName = id => id === m.home.id ? m.home.name : id === m.away.id ? m.away.name : "";
  const st = m.stats || {};
  return `<div class="card"><h3>${leagueLogo(m.comp)}${esc(m.comp_name)} · ${m.date}</h3>
   <div class="match-head"><div class="club">${m.home.badge ? `<img src="${m.home.badge}">` : m.home.flag ? `<span class="flag">${flagImg(m.home.flag)}</span> ` : ""}${esc(m.home.name)}</div>
   <div class="score">${m.hg} – ${m.ag}${m.pens ? `<div class="muted" style="font-size:13px">pens ${m.pens[0]}–${m.pens[1]}</div>` : ""}</div>
   <div class="club">${esc(m.away.name)}${m.away.badge ? `<img src="${m.away.badge}">` : m.away.flag ? ` <span class="flag">${flagImg(m.away.flag)}</span>` : ""}</div></div>
   ${st.possession != null ? `<p class="muted" style="text-align:center">Possession ${Math.round(st.possession * 100)}% – ${100 - Math.round(st.possession * 100)}%
     · xG ${st.xg[0]} – ${st.xg[1]} · ${styleName(st.styles[0])} v ${styleName(st.styles[1])}</p>` : ""}
   <ul class="events">${(m.events || []).filter(e => e[2] !== "sub" || e[1] === S.club.id).map(e =>
     EV_CALL[e[2]] ? `<li>${evText(e)} <span class="muted">${esc(sideName(e[1]))}</span></li>` : `<li>${e[2] === "pens" ? "" : e[0] + "'"} ${ev[e[2]] || e[2]} <b data-raw>${esc(e[3])}</b>${extra(e)} <span class="muted">${esc(sideName(e[1]))}</span></li>`).join("")}</ul>
   ${st.fouls ? `<p class="muted" style="text-align:center">Shots ${st.shots[0]}–${st.shots[1]} · corners ${st.corners[0]}–${st.corners[1]} · fouls ${st.fouls[0]}–${st.fouls[1]}${st.added && (st.added[0] || st.added[1]) ? ` · added time ${st.added[0]}' + ${st.added[1]}'` : ""}</p>` : ""}
   ${st.kicks ? `<div class="muted" style="text-align:center">Shoot-out: ${st.kicks.map(k => `${k[2] ? ic("ball") : ic("miss")} <span data-raw>${esc(k[1])}</span>`).join(" · ")}</div>` : ""}</div>`;
}
function showMatch(m) { view.innerHTML = `<div id="press-card"></div>` + matchHtml(m) + `<p><button onclick="show('club')">Back to Home</button></p>`; pressCard($("#press-card"), "post", m.date); }

for (const [key, pt, es] of [
  ["Matchday", "Rodada", "Jornada"], ["First leg", "Ida", "Ida"],
  ["Second leg", "Volta", "Vuelta"], ["Single leg", "Jogo único", "Partido único"],
  ["Series game", "Jogo", "Partido"]
]) I18N.add(key, {pt, es});

function fixtureRound(n) {
  const parts = n.phase ? [`<span>${esc(n.phase)}</span>`] : [];
  if (n.matchday) parts.push(`<span><span>Matchday</span> ${n.matchday}</span>`);
  if (n.leg) parts.push(`<span>${n.leg === 1 ? "First leg" : "Second leg"}</span>`);
  if (n.single_leg) parts.push("<span>Single leg</span>");
  if (n.series_game) parts.push(`<span><span>Series game</span> ${n.series_game}</span>`);
  return parts.length ? `<div class="fixture-round">${parts.join('<span aria-hidden="true">·</span>')}</div>` : "";
}

function viewClub() {
  const c = S.club, n = S.next;
  const partner = (label, name, logo) => `<button class="identity" onclick="show('sponsors')">
    ${partnerMark(name,logoVersionUrl(c.kits.home,name,logo))}<span><small>${label}</small><b>${esc(name || "View offers")}</b></span></button>`;
  const ord = k => k + ([, "st", "nd", "rd"][(k % 100 >> 3 ^ 1) && k % 10] || "th");
  const team = (t, side) => `<div class="fixture-team">${club(t)}${n && n.places ? `<span class="fixture-place" title="place in the table, of ${n.places.of}">${ord(n.places[side])}</span>` : ""}</div>`;
  view.innerHTML = `<div class="dashboard">${S.replay ? `<div class="card sbreak"><h3>Replay · ${esc(S.replay.name)}</h3>
      <p>Round ${S.replay.round} of ${S.replay.rounds}, two legs each. After the final you return to <b>${esc(S.replay.home)}</b>.
      Transfers, jobs and deals are closed until then.</p></div>` : ""}${S.season_break ? '<div class="card sbreak" id="sbreak"><h3>Loading…</h3></div>' : ""}
    <div class="dashboard-main">
      <section class="matchday">
        <div class="fixture">
          <div class="overline">Next match${n ? " · " + fmtDate(n.date) : ""}</div>
          ${n ? `<div class="fixture-teams">${team(n.home, "home")}<em>VS</em>${team(n.away, "away")}</div><div class="fixture-competition">${leagueLogo(n.comp, "mid")}<b>${esc(n.comp_name)}</b>${fixtureRound(n)}</div>${n.derby ? `<div class="derby-line">${derbyChip(n.derby)}</div>` : ""}`
            : `<p>${S.season_break ? "Season over. Renew contracts, then start the new season." : S.still_in ? "Your next match will be set when the round ends." : "No more matches this season. The calendar stops on 30 December."}</p>`}
        </div>
        <div class="match-links">${n && S.nat_tactic ? `<button onclick="show('natlineup')"><small>${esc(S.nat_tactic.team)} tactic</small>${[S.nat_tactic.formation && esc(S.nat_tactic.formation), S.nat_tactic.style && styleName(S.nat_tactic.style)].filter(Boolean).join(" · ") || "the assistant's choice"}</button>`
          : `<button onclick="show('tactics')"><small>Tactic</small>${esc(S.tactic.formation)} · ${styleName(S.tactic.style)}</button>`}
        <button onclick="show('training')"><small>Training</small>${esc(S.training.focus)} · ${esc(S.training.intensity)}</button></div>
      </section>
      ${challengeCard()}
      <div id="press-card"></div>
      <section class="card home-inbox" id="home-inbox"><p class="muted">Loading the inbox…</p></section>
      ${confCard()}
    </div>
    <aside class="dashboard-side">
      <section class="card outfit"><header><h2>Home kit</h2><button class="text-action" onclick="show('kits')">Edit kit ›</button></header>
        <div class="outfit-body">${renderKit(c.kits.home, { ...kitSponsors(c), width: 136 })}
          <div>${partner("Kit supplier",c.supplier,c.supplier_logo)}${partner("Master sponsor",c.master,c.shirt_sponsors?.master?.logo)}</div></div></section>
      <section class="card balance"><header><h3>Finances</h3><button class="text-action" onclick="show('money')">Money ›</button> <button class="text-action" onclick="saveGame()">Save game</button></header>
        <div class="big">${eur(c.money)}</div><div class="stats-line">Annual wages <b>${eur(c.wages)}</b></div>
        ${c.morale != null ? `<div class="stats-line" title="the squad's morale moves with results; it raises or lowers players' values and wage demands">Squad morale <b>${esc(c.morale_txt)} (${c.morale})</b></div>` : ""}
        ${S.budget ? `<div class="stats-line">For transfers <b>${money(S.budget.transfer)}</b></div><div class="stats-line">Room for wages <b>${money(S.budget.wages)}</b></div>` : ""}
        <div class="stats-line">Transfer window <b class="${S.window ? "ok" : ""}">${S.window ? "Open" : "Closed"}</b></div></section>
      <section class="card reach"><header><h3>Exposure</h3><b>${c.exposure}</b></header>
        <div class="meter"><i style="width:${c.exposure}%"></i></div>
        <details><summary>Five-season history ${hint(`Results over five seasons (level ${c.level?.toFixed(1)}) account for 70% and squad renown for 30%. Playing better-known clubs raises exposure. Only a drop in level can lower it.`)}</summary>
        <table>${(c.exposure_history || []).map(h => `<tr><td>${h.year}</td><td class="num">Level ${h.level.toFixed(1)}</td><td class="num">Score ${h.score.toFixed(1)}</td></tr>`).join("")}</table></details></section>
      ${S.fans ? `<button class="card fanbase" onclick="show('fans')" title="the fan-base ranking of every club in the game">
        <header><h3>Fan base</h3><b class="stars">${fanStars(S.fans.size)}</b></header>
        <div class="stats-line">Supporters <b>${fmtFans(S.fans.supporters)}</b></div>
        <div class="stats-line">Loyalty <b class="stars">${fanStars(S.fans.loyalty)}</b></div>
        <div class="stats-line">${ordinal(S.fans.world_rank)} in the world · ${ordinal(S.fans.rank)} in ${esc(S.fans.country)}${fanTrend(S.fans.trend)}</div>
        <div class="stats-line">Ordinary home crowd <b>${S.fans.crowd.toLocaleString("en")}</b></div>
        <span class="text-action">Where they are · world ranking ›</span></button>` : ""}
    </aside>
    <section class="card bulletin"><h3>Club news</h3>${S.news.map(x => {
      const parts = x.match(/^(\d{4}-\d\d-\d\d):?\s*(.*)$/);
      return parts ? `<div><time>${fmtDate(parts[1])}</time><span>${esc(parts[2])}</span></div>` : `<div>${esc(x)}</div>`;
    }).join("") || '<p class="muted">No news yet.</p>'}</section>
    </div>`;
  if (S.season_break) {
    const box = $("#sbreak");
    seasonBreakCard(box).catch(err => {
      box.textContent = "Could not load contracts. " + err.message;
      const retry = document.createElement("button");
      retry.textContent = "Retry";
      retry.onclick = () => refresh();
      box.append(retry);
    });
  }
  homeInbox($("#home-inbox"));
  if (!S.replay) pressCard($("#press-card"), "post");
}

async function saveGame() { const name = await prompt("Save name", "career"); if (name) alert((await api("/api/save", { name })).msg); }

let SQ_CHAIN = Promise.resolve(), SQ_PENDING = 0;
async function viewSquad() {
  const sq = await api("/api/squad");
  SQUAD_CACHE = sq;
  const A = ["pace", "shooting", "passing", "technique", "defending", "physical", "stamina", "aerial", "goalkeeping"];
  const ab = { pace: "PAC", shooting: "SHO", passing: "PAS", technique: "TEC", defending: "DEF", physical: "PHY", stamina: "STA", aerial: "AER", goalkeeping: "GK" };
  view.innerHTML = `<div class="card scroll"><h3>Squad · ticked players are in the starting eleven (see Lineup)</h3><table><tr><th></th><th title="Shirt number: click one to change it">No.</th><th>Pos</th><th>Player</th><th class="num">Age</th>
    <th class="num">Rating</th><th class="num">Pot.</th><th class="num">Renown</th>${A.map(a => `<th class="num">${ab[a]}</th>`).join("")}
    <th class="num">Energy</th><th class="num" title="match sharpness: rises with minutes played, fades without them; sharp players play above their rating">Sharp</th><th class="num">Apps</th><th class="num">Gls</th><th class="num">Avg</th><th>Status</th></tr>` +
    sq.map(p => `<tr><td><input type="checkbox" data-id="${esc(p.id)}" ${p.starter ? "checked" : ""}></td><td><button class="num-btn" data-num="${esc(p.id)}" title="Change the shirt number">${p.num ?? "–"}</button></td><td>${p.pos}</td>
      <td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a> ${p.src === "model" ? '<span class="chip prov" title="no EA rating: estimated from the club\'s results and the player\'s place in the squad">est.</span>' : p.src === "provisional" ? '<span class="chip prov" title="rating is a placeholder">prov.</span>' : ""}</td>
      <td class="num">${p.age ?? "?"}</td><td class="num"><b>${p.rating}</b></td><td class="num">${p.potential}</td><td class="num">${p.renown}</td>
      ${A.map(a => `<td class="num">${p.attrs[a]}</td>`).join("")}<td class="num">${p.energy}</td><td class="num">${sharpTxt(p.sharp)}</td><td class="num">${p.apps}</td>
      <td class="num">${p.goals}</td><td class="num">${p.avg ?? ""}</td>
      <td>${p.injured ? `<span class="chip inj" title="${esc(p.injury || "injured")}">${p.injury ? esc(p.injury) + " · " : "injured "}${p.injured}d</span>` : p.suspended ? `<span class="chip inj" title="${esc(banTxt(p))}">suspended</span>` : (p.bans || []).length ? `<span class="chip" title="${esc(banTxt(p))}">ban: ${esc(p.bans.map(b => b[0]).join(", "))}</span>` : ""}</td></tr>`).join("") +
    `</table><p><button id="savestart" class="primary">Open the pitch</button> <button id="clearstart">Let the assistant pick</button></p></div>`;
  // ticks run one after another, each on the line-up the previous one saved; the list redraws once they are all in
  view.querySelectorAll("input[data-id]").forEach(c => c.onchange = () => {
    SQ_PENDING++;
    SQ_CHAIN = SQ_CHAIN.catch(() => {}).then(async () => { LU = null; await squadToggle(c.dataset.id); })
      .finally(() => { if (--SQ_PENDING === 0 && TAB === "squad") viewSquad(); });
  });
  view.querySelectorAll("[data-num]").forEach(b => b.onclick = () => { const p = sq.find(x => x.id === b.dataset.num);
    numberPicker(p.id, p.name, p.num, r => { if (r.msg) toast(r.msg); viewSquad(); }); });
  $("#savestart").onclick = () => show("lineup");
  $("#clearstart").onclick = async () => { await api("/api/lineup/auto", {}); viewSquad(); };
}

async function viewTactics() {
  OPT = await api("/api/options");
  view.innerHTML = `<div class="card"><h3>Formation</h3><select id="form">${OPT.formations.map(f => `<option ${f === S.tactic.formation ? "selected" : ""}>${f}</option>`).join("")}</select></div>
   <div class="card" style="margin-top:16px"><h3>Style of play · familiarity grows with training (tactical focus is fastest)</h3><div class="styles">${OPT.styles.map(s =>
    `<div class="style ${s.id === S.tactic.style ? "on" : ""}" data-id="${s.id}"><b>${s.en}</b>
      <p>${esc(s.desc)}</p><div class="muted">Familiarity ${Math.round(s.familiarity * 100)}%</div>
      <div class="meter"><i style="width:${s.familiarity * 100}%"></i></div></div>`).join("")}</div></div>
   <div class="card" style="margin-top:16px" id="bd-card"><p class="muted">Loading…</p></div>`;
  boardCard($("#bd-card"));
  $("#form").onchange = async e => { await api("/api/tactic", { formation: e.target.value }); await refresh(); };
  view.querySelectorAll(".style").forEach(d => d.onclick = async () => { await api("/api/tactic", { style: d.dataset.id }); await refresh(); });
}

async function viewTraining() {
  const d = await api("/api/training");
  const focus = d.focus, opts = d.options[focus] || [];
  const cur = d.targets[focus] ?? (opts[0] ? opts[0].id : "");
  const label = { tactical: "Style to drill", recovery: "Programme", set_pieces: "Drill" }[focus] || "Emphasis";
  const NOTE = {
    balanced: "Every attribute grows a little.",
    physical: "Pace, strength and stamina. Physical work also softens the decline of the veterans.",
    technical: "Passing, dribbling and ball control, shooting technique.",
    attacking: "Finishing, the game in the air, runs in behind.",
    defending: "Marking and tackling, aerial duels, recovery runs.",
    goalkeeping: "Keepers only: shot-stopping or distribution.",
    tactical: "Drills a style of play. The style you play your matches in is learned from the matches too; drilling a second one (more attacking or more defensive) gets it ready for a switch during a match, where the team plays it as well as it knows it.",
    set_pieces: "Penalties, free kicks, corners and crosses. Everyone improves a little, your chosen takers (Lineup tab) three times as fast; older players keep learning.",
    recovery: "Rest restores energy; rehabilitation also takes two days off every injury each week (on top of the normal healing).",
  };
  const bar = f => `<span class="ebar" style="width:110px"><i style="width:${Math.round(f * 100)}%"></i></span>`;
  view.innerHTML = `<div id="cp-card" style="margin-bottom:16px"></div><div class="card"><h3>Weekly training plan${hint(`Players develop every month, as in EA FC: the young fastest, those who play and play well much faster than those on the bench,
   until they reach their potential. The focus decides which attributes grow. Hard training grows more but players get their energy back more slowly and get injured more often;
   light training does the opposite.<br><br>Energy works as in EA FC: a full match takes about a quarter of it and it comes back over the next
   days (a week for a full recovery), faster with light training or the Recovery focus, so playing the same eleven twice a week wears them down.<br><br>
   Match sharpness, also as in EA FC, rises with minutes played and fades without them towards the level training keeps (light 45, normal 55, hard 65, Recovery focus 5 less): a sharp player plays up to about 4% above his rating, a rusty one below it. From about 35 (keepers about 38) players decline month by month, pace and stamina first.<br><br>
   At the end of each season the potential moves with the season's form: up for those who played well, down for youngsters who hardly played or played badly.`)}</h3>
   <div class="row"><label>Focus <select id="focus">${OPT.focus.map(f => `<option value="${f.id}" ${f.id === focus ? "selected" : ""}>${f.label}</option>`).join("")}</select></label>
   ${opts.length ? `<label>${label} <select id="target">${opts.map(o => `<option value="${o.id}" ${o.id === (cur || "") ? "selected" : ""}>${esc(o.label)}${focus === "tactical" && o.id === d.style ? " (in use)" : ""}</option>`).join("")}</select></label>` : ""}
   <label>Intensity <select id="int">${OPT.intensity.map(i => `<option ${i === d.intensity ? "selected" : ""}>${i}</option>`).join("")}</select></label>${NOTE[focus] ? hint(NOTE[focus]) : ""}</div>
</div>
   <div class="card" style="margin-top:16px"><h3>Familiarity with each style${hint("How well the team knows a style: its strengths apply at 40% for an unknown style and in full for one it knows by heart, in matches and when you switch during one. Styles neither played nor drilled fade slowly.")}</h3>
   <table>${d.familiarity.map(s => `<tr><td>${esc(s.en)}${s.id === d.style ? ' <span class="chip">in use</span>' : ""}${focus === "tactical" && s.id === (cur || d.style) ? ' <span class="chip">drilled</span>' : ""}</td>
     <td>${bar(s.fam)}</td><td class="num">${Math.round(s.fam * 100)}%</td></tr>`).join("")}</table></div>`;
  campCard($("#cp-card"));
  $("#focus").onchange = e => api("/api/training", { focus: e.target.value }).then(refresh);
  $("#int").onchange = e => api("/api/training", { intensity: e.target.value }).then(refresh);
  if ($("#target")) $("#target").onchange = e => api("/api/training", { target: e.target.value }).then(viewTraining);
}

function viewKits(msg) {
  const c = S.club;
  const names = Object.keys(c.kits);
  let cur = viewKits.cur && names.includes(viewKits.cur) ? viewKits.cur : names[0];
  const LBL = { shirt: "Shirt", sleeve_l: "Left sleeve", sleeves: "Right sleeve", shorts: "Shorts", socks: "Socks",
                trim: "Collar & trim", shirt2: "Pattern colour", number: "Numbers & sponsor" };
  const draw = note => {
    viewKits.cur = cur;
    const k = c.kits[cur];
    if (!k.sleeve_l) k.sleeve_l = "";
    const real = !!k.design;
    const ks = kitSponsors(c), sh = c.shirt_sponsors || {};
    const logos = [...(k.crest_on !== false && c.badge ? [["crest", "Club crest", c.name, c.badge]] : []), ...emblemLogo(k), ["supplier", "Kit maker", ks.supplierName, ks.supplier], ["sponsor", "Master sponsor", ks.sponsor, ks.sponsorLogo],
      ["sleeve", "Sleeve sponsor", ks.sleeveName, ks.sleeveLogo], ["shorts", "Shorts sponsor", ks.shortsName, ks.shortsLogo],
      ["back", "Back sponsor", sh.back?.name, sh.back?.logo],
      // Every occupied optional slot supports size and colour controls.
      ...[["lowback", "Lower back"], ["shoulder", "Shoulder"], ["hem", "Hem (lower front)"], ["side", "Side of the shirt"], ["nape", "Nape"], ["shorts_back", "Shorts (back)"], ["socks", "Socks"]]
        .filter(([s]) => sh[s]?.name || sh[s]?.logo).map(([s, label]) => [s, label, sh[s].name, sh[s].logo])].filter(x => x[2] || x[3]);
    // the big drawing: front or back (the back shows the back sponsor and the number)
    const prevOpts = () => ({ ...kitSponsors(c), backName: sh.back?.name, backLogo: sh.back?.logo, back: !!viewKits.back, width: 250 });
    view.innerHTML = `<div class="page-title"><h1>Kits</h1><span>${esc(c.name)}</span></div><div class="card kits-card">
     <div class="kitwrap"><div><div id="kitprev">${renderKit(k, prevOpts())}</div>
       <div class="kit-side" data-ctx="kit"><button class="${viewKits.back ? "" : "on"}" data-side="0">Front</button><button class="${viewKits.back ? "on" : ""}" data-side="1">Back</button></div></div>
     <div class="kitform">
     <div class="kit-strip" data-ctx="kit">${names.map(n => `<button class="kit-pick ${n === cur ? "on" : ""}" data-k="${n}">${renderKit(c.kits[n], { width: 72, shirtOnly:true, ...kitSponsors(c) })}<span>${n}</span></button>`).join("")}</div>
       <div class="kitgrid">${["shirt", "sleeve_l", "sleeves", "shorts", "socks", "trim", "number"].map(f =>
         `<label>${LBL[f]}<input type="color" data-f="${f}" value="${(f === "sleeve_l" ? (k.sleeve_l || k.sleeves) : k[f]).slice(0, 7)}"></label>`).join("")}</div>
       <div class="row" style="margin-top:10px"><label>Pattern <select data-f="pattern">${OPT.patterns.map(p => patternOption(p, k.pattern)).join("")}</select></label>
         <label>${LBL.shirt2} <input type="color" data-f="shirt2" value="${(k.shirt2 || "#000000").slice(0, 7)}"></label></div>
       ${k.design || k._design ? `<label class="chk"><input type="checkbox" id="kit-real" ${real ? "checked" : ""}> Real design (the club's own kit)</label>` : ""}
       <label class="chk"><input type="checkbox" id="kit-crest" ${k.crest_on !== false ? "checked" : ""}> Crest on the shirt</label>
       ${emblemSelect(k)}
       ${logoPanelHtml(logos)}
       <p class="small">${hint(real ? "The shirt is drawn as the real kit is; the sleeves, shorts, socks and trim take the colours above. Untick it to draw your own pattern." : "Choose the colours and pattern. Printed names use the number colour where contrast allows.")} <span class="muted">How the kit is drawn</span></p>
       <p class="row"><button class="primary" id="savekit">Save ${cur} kit</button><button id="resetkit">Back to the real kit</button><span class="muted" id="kitmsg">${note || ""}</span></p></div></div></div>`;
    view.querySelectorAll("[data-k]").forEach(b => b.onclick = () => { cur = b.dataset.k; draw(); });
    view.querySelectorAll("[data-side]").forEach(b => b.onclick = () => { viewKits.back = b.dataset.side === "1"; draw(); });
    const redraw = () => { $("#kitprev").innerHTML = renderKit(k, prevOpts()); enableLogoDrag($("#kitprev"), k, redraw, !!viewKits.back);
      view.querySelector(`.kit-pick.on`).innerHTML = renderKit(k, { width: 72, shirtOnly:true, ...kitSponsors(c) }) + `<span>${cur}</span>`; };
    view.querySelectorAll("[data-f]").forEach(i => i.oninput = () => {
      k[i.dataset.f] = i.dataset.f === "sleeve_l" && i.value === k.sleeves ? "" : i.value; redraw(); });
    const rc = $("#kit-real");
    if (rc) rc.onchange = () => { if (rc.checked) { k.design = k._design || k.design; } else { k._design = k.design; k.design = null; } draw(); };
    $("#kit-crest").onchange = e => { k.crest_on = e.target.checked; draw(); };
    view.querySelector("[data-emblem]").onchange = e => { k.emblem = e.target.value; draw(); };
    wireLogoPanel(view, k, logos, redraw, () => viewKits.cur === cur);
    enableLogoDrag($("#kitprev"), k, redraw, !!viewKits.back);
    $("#savekit").onclick = async () => {
      const body = { ...k }; delete body.img; delete body._img; delete body._design;
      await api("/api/kits", { name: cur, kit: body }); await refresh(); viewKits(`${cur} kit saved.`);
    };
    $("#resetkit").onclick = async () => { const r = await api("/api/kits", { name: cur, reset: true }); c.kits[cur] = r.kit; await refresh(); viewKits("Back to the real kit."); };
  };
  draw(msg);
}

const zone = (s, i) => !s.zones || !s.zones.length ? "" : i < s.zones[0] ? "z1" : (s.zones.length > 1 && i < s.zones[1]) ? "z2" : "";
const zoneLegend = s => !s.zones || !s.zones.length ? "" : s.zone_labels
  ? `<div class="zlegend"><span class="z1">${s.zones[0] === 1 ? "1st" : "1–" + s.zones[0]}: ${s.zone_labels[0]}</span>${s.zones.length > 1 ? `<span class="z2">${s.zones[0] + 1 === s.zones[1] ? s.zones[1] : (s.zones[0] + 1) + "–" + s.zones[1]}: ${s.zone_labels[1]}</span>` : ""}</div>`
  : s.zones.length > 1
  ? `<div class="zlegend"><span class="z1">1–${s.zones[0]}: round of 16</span><span class="z2">${s.zones[0] + 1}–${s.zones[1]}: knockout play-off</span><span>${s.zones[1] + 1}+: out</span></div>`
  : `<div class="zlegend"><span class="z1">top ${s.zones[0]}: through</span></div>`;

let TABLE_YEAR = null, TABLE_YOUNG = false;     // the season shown, and whether on the U20 tab's page (each page starts on this season)
// suspensions count in their own competition only: where the player is banned, and for how many matches
const banTxt = p => (p.bans || []).map(([c, n]) => `${c}: ${n} match${n > 1 ? "es" : ""}`).join(" · ") || "suspended";

// With a host: the U20 tab's Tables page (u20.js), drawn inside it, with the U20 competitions only.
async function viewTables(cid, year, host) {
  const young = !!host;
  if (young !== TABLE_YOUNG) { TABLE_YEAR = null; TABLE_YOUNG = young; }
  const go = (c, y) => viewTables(c, y, host);
  const seasons = await api("/api/seasons");
  year = year || TABLE_YEAR || seasons[0];
  if (!seasons.includes(+year)) year = seasons[0];
  TABLE_YEAR = +year === seasons[0] ? null : +year;
  const yq = TABLE_YEAR ? "&year=" + TABLE_YEAR : "";
  const comps = (await api("/api/comps?x=1" + yq)).filter(c => !young || c.u20);
  const seasonSel = `<label>Season <select id="season">${seasons.map(y => `<option ${+y === +(TABLE_YEAR || seasons[0]) ? "selected" : ""}>${y}</option>`).join("")}</select></label>`;
  if (young && !comps.length) {
    if (!host.isConnected) return;
    host.innerHTML = `<div class="card"><div class="row">${seasonSel}</div><p class="muted">No U20 competitions in this season.</p></div>`;
    host.querySelector("#season").onchange = e => go(null, +e.target.value);
    return;
  }
  if (!comps.some(c => c.id === cid)) cid = comps[0]?.id;
  const t = await api("/api/table?comp=" + encodeURIComponent(cid) + yq);
  if (young && !host.isConnected) return;          // another page was opened meanwhile
  const opt = c => `<option value="${c.id}" ${c.id === cid ? "selected" : ""}>${c.mine ? "★ " : ""}${esc(c.name)}</option>`;
  // the picker: a country (or International, or National teams), then that region's competitions
  const regionOf = c => c.region || (c.intl ? "National teams" : "International");
  const home = (comps.find(c => c.mine && !c.intl && (young || !c.u20) && regionOf(c) !== "International") || {}).region;
  const rank = r => r === home ? 0 : r === "International" ? 1 : r === "National teams" ? 3 : 2;
  const regions = [...new Set(comps.map(regionOf))].sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
  const cur = comps.find(c => c.id === cid);
  const region = cur ? regionOf(cur) : regions[0];
  const inRegion = comps.filter(c => regionOf(c) === region);
  const isState = c => /^(U20-)?BRA-[A-Z]{2}-\d/.test(c.id);     // Brazil's state championships, apart
  const compGroups = [["First team", inRegion.filter(c => !c.u20 && !isState(c))],
                      ["State championships", inRegion.filter(c => !c.u20 && isState(c))],
                      ["U20", inRegion.filter(c => c.u20 && !isState(c))],
                      ["U20 state championships", inRegion.filter(c => c.u20 && isState(c))]].filter(([, l]) => l.length);
  const regionLabel = r => (r === home ? "★ " : "") + r + ` (${comps.filter(c => regionOf(c) === r).length})`;
  const me = S.club ? S.club.id : null;
  const leaders = (title, rows, what) => `<div class="card lead"><h3>${title}</h3>${rows.length ? `<table>${rows.map((r, i) => `<tr><td class="muted">${i + 1}</td>
      <td>${r.pid ? `<a class="pname" data-card="${esc(r.pid)}">${esc(r.name)}</a>` : esc(r.name)}<div class="small">${r.club ? club(r.club) : ""}</div></td>
      <td class="num"><b>${r.n}</b></td></tr>`).join("")}</table>` : `<p class="muted">No ${what} yet.</p>`}</div>`;
  (host || view).innerHTML = `<div class="card"><div class="row">${seasonSel}
     <select id="region" title="Country or international">${regions.map(r => `<option value="${esc(r)}" ${r === region ? "selected" : ""}>${esc(regionLabel(r))}</option>`).join("")}</select>
     <select id="comp">${compGroups.length > 1 ? compGroups.map(([label, list]) => `<optgroup label="${label}">${list.map(opt).join("")}</optgroup>`).join("")
        : inRegion.map(opt).join("")}</select>
     ${TABLE_YEAR ? `<span class="chip">past season</span>` : ""}</div>
     ${t.partial_until ? `<p class="muted small">This competition was recorded up to ${fmtDate(t.partial_until)}: the matches after that day were played before season archives existed.</p>` : ""}</div>
   <div class="tbl-wrap"><div class="card tbl-main">${leagueLogo(cid) ? `<div class="tbl-title">${leagueLogo(cid, "big")}<h2>${esc(t.name)}</h2></div>` : ""}${cupEntriesNote(t.entries)}${(t.rules || []).map(r => `<p class="muted small"><span>${r}</span></p>`).join("")}
   ${t.stages.map((s, sk) => s.type === "table" ? s.groups.map((g, gi) => `<h3 style="margin-top:14px">${esc(s.name)}${s.groups.length > 1 ? " · " + (s.group_names ? esc(s.group_names[gi]) : "group " + String.fromCharCode(65 + gi)) : ""}</h3>
     <table class="standings"><tr><th>#</th><th>Club</th><th class="num">P</th><th class="num">W</th><th class="num">D</th><th class="num">L</th><th class="num">GF</th><th class="num">GA</th><th class="num">GD</th><th class="num">Pts</th></tr>
     ${g.map((r, i) => `<tr class="${r.club.id === me ? "me" : ""} ${s.plain_last && gi === s.groups.length - 1 ? "" : zone(s, i)}"><td>${i + 1}</td><td>${club(r.club)}</td><td class="num">${r.p}</td><td class="num">${r.w}</td>
       <td class="num">${r.d}</td><td class="num">${r.l}</td><td class="num">${r.gf}</td><td class="num">${r.ga}</td><td class="num">${r.gf - r.ga}</td><td class="num"><b>${r.pts}</b></td></tr>`).join("")}</table>`).join("")
       + zoneLegend(s) + resultsHtml(s, cid, sk)
     : koHtml(s, cid)).join("")}</div>
   <div class="tbl-side">${leaders("Top scorers", t.scorers, "goals")}${leaders("Most assists", t.assists, "assists")}${awardsCard(t.awards, t.year, region)}</div></div>`;
  wireResults(t, cid);
  $("#comp").onchange = e => go(e.target.value, TABLE_YEAR);
  $("#region").onchange = e => {                 // a region's first competition (the user's, if any, comes first)
    const list = comps.filter(c => regionOf(c) === e.target.value);
    const pick = list.find(c => c.mine && !c.u20) || list.find(c => !c.u20) || list[0];
    if (pick) go(pick.id, TABLE_YEAR);
  };
  $("#season").onchange = e => go(cid, +e.target.value);
}

let FIX_YEAR = null;
async function viewFixtures(year) {
  const seasons = await api("/api/seasons");
  FIX_YEAR = year && +year !== seasons[0] ? +year : null;
  const fx = await api("/api/fixtures" + (FIX_YEAR ? "?year=" + FIX_YEAR : ""));
  view.innerHTML = `<div class="grid"><div class="card scroll" style="grid-column:span 2"><h3>${FIX_YEAR ? "Your " + FIX_YEAR + " season" : "Your season"}
    ${seasons.length > 1 ? `<select id="fyear" style="margin-left:10px">${seasons.map(y => `<option ${+y === (FIX_YEAR || seasons[0]) ? "selected" : ""}>${y}</option>`).join("")}</select>` : ""}</h3><table>${fx.map((f, i) =>
    `<tr><td>${f.date}</td><td class="muted">${leagueLogo(f.comp)}${esc(f.comp_name)}</td><td>${club(f.home)}</td><td class="num">${f.played ? `<a href="#" data-i="${i}">${f.hg} – ${f.ag}</a>` : "v"}</td><td>${club(f.away)}</td></tr>`).join("")}</table></div>
   <div class="card"><h3>Book a friendly${hint("Friendlies count for exposure at 30% of an official match.")}</h3>
     <input id="fq" placeholder="Opponent…"> <button id="fs">Search</button><div id="fh"></div>
     <p><label>Date <input type="date" id="fd" min="${S.date}"></label> <label><input type="checkbox" id="fhome" checked> at home</label></p></div></div>`;
  view.querySelectorAll("a[data-i]").forEach(a => a.onclick = e => { e.preventDefault(); showMatch(fx[+a.dataset.i]); });
  if ($("#fyear")) $("#fyear").onchange = e => viewFixtures(+e.target.value);
  const fsearch = async () => {
    if (!$("#fq").value.trim()) return;
    $("#fh").innerHTML = `<p class="muted">Searching…</p>`;
    const hits = (await api("/api/clubs?q=" + encodeURIComponent($("#fq").value))).filter(h => h.id !== S.club.id);
    if (!hits.length) { $("#fh").innerHTML = `<p class="muted">No club matches “${esc($("#fq").value)}”.</p>`; return; }
    $("#fh").innerHTML = hits.slice(0, 10).map(h => `<div class="row"><span>${esc(h.name)} <span class="muted">${esc(h.country)}</span></span><button data-id="${esc(h.id)}">Book</button></div>`).join("");
    $("#fh").querySelectorAll("button").forEach(b => b.onclick = async () => {
      if (!$("#fd").value) return alert("Pick a date first.");
      alert((await api("/api/friendly", { opponent: b.dataset.id, date: $("#fd").value, home: $("#fhome").checked })).msg); viewFixtures(); });
  };
  $("#fs").onclick = fsearch; $("#fq").onkeydown = e => { if (e.key === "Enter") fsearch(); };
}


$("#top .brand").onclick = () => home(); $("#btn-menu").onclick = () => home();
// The native Mac kickoff overlays the page until .home #h-new exists.
// On the web the kickoff finishes in this page, before the modal is shown.
function showTitleScreen() {
  const screen = document.getElementById("title-screen");
  const play = document.getElementById("title-play");
  let exiting = false;
  function enterMenu(event) {
    event.preventDefault();
    if (exiting) return;
    exiting = true;
    let fallback;
    const done = () => {
      clearTimeout(fallback);
      if (!screen.isConnected) return;
      window.removeEventListener("keydown", key, true);
      screen.close();
      screen.remove();
    };
    if (matchMedia("(prefers-reduced-motion: reduce)").matches || !screen.animate) return done();
    // Aim at the ball in the visible artwork, including letterboxing.
    const photo = play.querySelector("img").getBoundingClientRect();
    const portrait = photo.width < photo.height;
    const x = photo.left + photo.width * (portrait ? .81 : .85);
    const y = photo.top + photo.height * (portrait ? .77 : .89);
    play.style.transformOrigin = x + "px " + y + "px";
    const pan = "translate(" + (innerWidth/2-x) + "px," + (innerHeight/2-y) + "px)";
    const timing = {duration: 700, fill: "forwards"};
    // WebKit can suspend the animation clock in an occluded window.
    fallback = setTimeout(done, timing.duration + 120);
    play.animate([{transform:"scale(1)"}, {transform:pan+" scale(6.5)"}],
      {...timing, easing:"cubic-bezier(.62,0,.86,.52)"});
    screen.animate([{opacity:1}, {opacity:1,offset:.28}, {opacity:0}], timing)
      .finished.then(done, done);
  }
  function key(event) {
    if (event.metaKey || event.ctrlKey || event.altKey || event.repeat) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    enterMenu(event);
  }
  play.addEventListener("click", enterMenu, {once:true});
  screen.addEventListener("cancel", enterMenu);
  screen.showModal();
  window.addEventListener("keydown", key, true);
}

home().then(async () => {
  if (window.brfutSplash) await window.brfutSplash.finish();
  document.getElementById("view").removeAttribute("inert");
  showTitleScreen();
}).catch(launchFailed);
