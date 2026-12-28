// Before kick-off: the next match, both sides' form, the opponent's likely eleven and your own line-up.
// And the season break: the calendar stops on 30 December, before the roll-over.
let PM = null, LU_HOST = null;

async function goPrematch() {
  if (S?.club && !matchDay() && !S.live && !S.replay && !S.season_break) {
    const r = await api("/api/advance", {to:"match"});
    if (!r.match_today || r.paused || r.stopped || r.sacked || r.season_break) {
      TAB = "club"; await refresh(); stoppedNote(r); return;
    }
  }
  const d = await api("/api/prematch", {});
  if (d.live) { await refresh(); return; }
  if (d.replay_over) { toast(d.replay_over); TAB = "club"; await refresh(); return; }
  if (d.season_break || d.season_over || d.sacked || d.stopped) { TAB = "club"; await refresh(); stoppedNote(d); return; }
  S = await api("/api/state");          // the days played up to the match: the date and the next match changed
  PM = d; TAB = "prematch"; markTab(null);
  $("#date").textContent = fmtDate(d.date);
  await viewPrematch();
}

async function viewPrematch() {
  if (!PM) return show("club");
  const d = PM, f = d.fixture;
  $("#btn-next").textContent = "Kick off ▸";
  const form = r => r.length ? r.slice().reverse().map(x => `<span title="${esc(x.comp)} · ${x.home ? "home" : "away"} v ${esc(x.opp.name)} ${x.gf}–${x.ga}">${resChip(x.res)}</span>`).join("") : '<span class="muted">no matches yet</span>';
  const comps = cs => cs.filter(e => e.place).map(e => `<div class="muted small">${esc(e.name)}: ${ordinal(e.place)} of ${e.of}, ${e.pts} pts in ${e.played}</div>`).join("");
  const where = ws => (ws || []).map(e => `<div class="muted small">${esc(e.name)}: ${esc(e.where)}</div>`).join("");
  const K = d.kits;                   // the kits both sides wear (fm/matchkits.py); the user's to pick from
  // the kit as the club wears it: crest, kit maker and shirt sponsors (the clubs' full data, as on the Kits page)
  const kitClub = s => { const c = (s === "home") === !!d.home ? d.me : d.opp; return c && c.id ? kitSponsors(c) : {}; };
  const wornKit = s => K && K.wear[s] && K.wear[s].kit ? `<div class="pm-kit" title="${esc(K.wear[s].name)} kit">${renderKit(K.wear[s].kit, { ...kitClub(s), width: 92 })}</div>` : "";
  const picker = () => `<div class="pm-kitpick" data-ctx="kit">${["auto", "home", "away", "third"].filter(n => n === "auto" || K.mine[n]).map(n =>
      `<button data-kit="${n}" class="${K.choice === n ? "on" : ""}" title="${n === "auto" ? "Let the kit man choose: home, or a kit that does not clash" : "Wear the " + n + " kit"}">${n === "auto" ? "Auto" : n[0].toUpperCase() + n.slice(1)}</button>`).join("")}</div>`;
  // a kit on the outside of each crest, between it and the banner's edge; the user's with its picker underneath
  const kitCol = s => K ? `<div class="pm-kitcol kit-${s}">${wornKit(s)}</div>` : "";
  const side = c => `<div class="pm-side">${c.badge ? `<img src="${c.badge}" alt="">` : c.flag ? `<span class="pm-flag">${flagImg(c.flag)}</span>` : ""}<b>${esc(c.name)}</b></div>`;
  view.innerHTML = `<div class="card pm-head">
      <div class="muted">${leagueLogo(f.comp, "mid")}${esc(f.comp_name)}${f.round ? " · " + esc(f.round) : ""} · ${fmtDate(f.date)} · ${d.home ? "home" : "away"}</div>
      <div class="pm-vs${K ? " with-kits" : ""}">${kitCol("home")}${side(f.home)}<span class="pm-v">v</span>${side(f.away)}${kitCol("away")}</div>
      ${K ? `<div class="pm-kitrow"><span class="muted small">Your kit</span>${picker()}</div>` : ""}
      ${d.referee ? `<div class="ref-line"><span class="muted">Referee</span> ${refName(d.referee)} ${refLevel(d.referee)}${hint("How strict the referee is, from 1 to 5. A strict one shows more cards, so heavy marking costs you more with him; a lenient one lets you mark harder.")}</div>` : ""}
      ${d.day ? dayLine(d.day.weather, d.day.var) + (d.day.advice ? `<div class="muted small">${d.day.advice}</div>` : "") : ""}
      ${d.derby ? `<div class="derby-line">${derbyChip(d.derby)}</div>` : ""}
      ${d.freestyle && d.freestyle.can ? `<label class="pm-free"><input type="checkbox" id="pm-free" ${d.freestyle.on ? "checked" : ""}> <b>Freestyle</b> <span class="muted small">this match: unlimited rolling substitutions, and a side's 10th foul of a half gives the other a 35-yard shootout</span></label>`
        : d.freestyle && d.freestyle.career ? `<div class="muted small pm-free">Freestyle career: unlimited rolling substitutions; the 10th foul of a half gives a 35-yard shootout</div>` : ""}
      <div class="pm-go"><div class="pm-play"><button class="big" id="pm-qs" title="Play the match at once, without watching it. The assistant makes your substitutions.">Quick sim</button><button class="primary big" id="pm-ko">Kick off ▸</button></div>${d.u20 ? `<button id="pm-u20">Let the U20 coach play it</button>` : ""}<span class="muted small">${d.u20 ? `Your U20 side: set its eleven, bench, formation and style below, or leave the match to ${esc(d.coach)}.` : d.national ? `You coach ${esc(d.me.name)}: set the eleven, bench, formation and style below first.${d.club_today ? " Your club has played today already." : ""}` : "Set your eleven, bench, formation and style below first."}</span></div></div>
    <div id="press-card"></div>
    <div class="grid pm-grid">
      <div class="card"><h3>Form · last five</h3>
        <div class="pm-form"><b>${esc(d.me.name)}</b> ${form(d.me_recent)}</div>${comps(d.me_comps)}${where(d.me_where)}
        <div class="pm-form" style="margin-top:10px"><b>${esc(d.opp.name)}</b> ${form(d.opp_recent)}</div>${comps(d.opp_comps)}${where(d.opp_where)}</div>
      <div class="card"><h3>${esc(d.opp.name)} · likely eleven</h3>
        <div class="muted small" style="margin-bottom:6px">${esc(d.opp_tactic.formation)} · ${esc(d.opp_tactic.style_name)}</div>
        <table class="mtable">${d.opp_xi.map(p => `<tr><td><span class="pos ${LINE_OF[p.slot] || ""}">${p.slot}</span></td>
          <td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a></td><td class="num">${p.age ?? ""}</td><td class="num"><b class="${attrClass(p.rating)}">${p.rating}</b></td></tr>`).join("")}</table>
        ${d.opp_missing.length ? `<p class="muted small">Missing: ${d.opp_missing.map(p => `${esc(p.name)} (${p.why})`).join(", ")}</p>` : ""}</div>
      ${histPrematch(d.history)}
    </div>
    <div id="pm-lineup"><p class="muted">Loading your line-up…</p></div>
    ${d.youth ? "" : `<div class="card" style="margin-top:16px" id="pm-board"><button id="pm-bd">Tactics board…</button> <span class="muted small">mentality, shapes and roles for each phase, player orders, man-marking</span></div>`}`;
  if ($("#pm-bd")) $("#pm-bd").onclick = () => boardCard($("#pm-board"), d.u20 ? "u20" : d.national ? "nat" : "");
  if (!d.u20 && !d.national && !d.youth) pressCard($("#press-card"), "pre");
  $("#pm-ko").onclick = kickOff;
  $("#pm-qs").onclick = quickSim;
  if ($("#pm-free")) $("#pm-free").onchange = async e => { const r = await api("/api/prematch/freestyle", { on: e.target.checked }); if (r && r.on != null) { PM.freestyle = r; e.target.checked = r.on; } };
  view.querySelectorAll(".pm-kitpick button").forEach(b => b.onclick = async () => {
    const r = await api("/api/prematch/kit", { kit: b.dataset.kit });
    if (r && r.wear) { PM.kits = r; const y = window.scrollY; await viewPrematch(); window.scrollTo(0, y); }
  });
  wireHist(view);
  LU_2 = false;
  LU_NAT = !!d.national;
  LU_U20 = !!(d.u20 || d.youth);                    // youth: a first-team match given to the U20 side
  if (d.u20) $("#pm-u20").onclick = u20Delegate;
  LU_HOST = $("#pm-lineup");
  await viewLineup();
}

// the match played out at once: its result and report, as after a match watched to the end
async function quickSim() {
  if (typeof luSave === "function" && LU && LU.custom) { try { await luSave(); } catch (e) {} }
  const r = await busy("Playing the match…", () => api("/api/live/quick", {}));
  LU_HOST = null; PM = null; LU_U20 = false; LU_NAT = false; TAB = "club";
  if (r && r.msg) toast(r.msg);
  await refresh();
  if (r && r.match && !S.unemployed) showMatch(r.match);
}

async function kickOff() {
  musicHold(); sndStart();                         // the songs stop (music.js) and the crowd may begin (sounds.js): at the click itself
  if (typeof luSave === "function" && LU && LU.custom) { try { await luSave(); } catch (e) {} }
  LU_HOST = null; PM = null;
  await busy("Kick-off…", startLive);
}

// ------------------------------------------------------------------ the season break (30 December)
async function seasonBreakCard(el) {
  if (!el) return;
  const t = await api("/api/transfers");
  const exp = t.squad.filter(p => p.expiring && !p.loan);
  const back = t.squad.filter(p => p.loan), out = t.lent;
  el.innerHTML = `<h3>Season ${S.year} is over · ${fmtDate(S.date)}</h3>
    <p>Before the new season starts on 1 January: ${exp.length ? `<b>${exp.length}</b> contract${exp.length > 1 ? "s end" : " ends"} now. Renew whoever you want to keep; the others leave as free agents.` : "no contracts end this season."}</p>
    ${exp.length ? `<table class="mtable">${exp.map(p => `<tr><td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a> <span class="muted small">${p.pos} · ${p.age ?? "?"} years · ${p.apps} apps</span></td>
      <td class="num"><b>${p.rating}</b></td><td class="num">${money(p.wage)}/yr</td><td><button data-renew="${esc(p.id)}">Renew…</button></td></tr>`).join("")}</table>` : ""}
    ${back.length ? `<p class="muted small">Loans ending: ${back.map(p => esc(p.name)).join(", ")} go back to their clubs unless a buy clause applies.</p>` : ""}
    ${out.length ? `<p class="muted small">Your players out on loan: ${out.map(p => esc(p.name)).join(", ")}.</p>` : ""}
    ${t.pre.length ? `<p class="muted small">Joining on 1 January: ${t.pre.map(p => esc(p.name)).join(", ")}.</p>` : ""}
    <div id="sb-extras"></div>
    <p><button class="primary" id="sb-go">Start the ${S.year + 1} season ▸</button></p>`;
  el.querySelectorAll("[data-renew]").forEach(b => b.onclick = () => openNego(b.dataset.renew, "renew"));
  $("#sb-go").onclick = startNextSeason;
  extrasPicker($("#sb-extras"));
}

// the optional tournaments (fm/extras.py): on or off for the career, and which of them next season has
async function extrasPicker(box) {
  if (!box) return;
  const x = await api("/api/extras");
  const save = async body => { await api("/api/extras", body); extrasPicker(box); };
  box.innerHTML = `<div class="xpick"><label><input type="checkbox" id="xp-on" ${x.on ? "checked" : ""}> <b>Optional tournaments in ${x.year + 1}</b></label>
    ${hint("Cups that no longer exist, with the rules of their last edition, and invented ones. They keep their dates whatever else your club plays: on the Second team tab you choose who plays them (first team, second team or U20 side).")}
    ${x.on ? `<div class="xpick-list">${x.catalog.map(c => `<label class="xpick-item"><input type="checkbox" data-x="${c.id}" ${x.next.includes(c.id) ? "checked" : ""}> <span style="display:inline-flex;vertical-align:middle">${trophySvg("cup",30,"gold",c.id === "city" ? "X-CITY-SÃO-PAULO" : c.name)}</span> ${leagueLogo({ city: "X-CITY-SÃO-PAULO", efl: "X-EFLT", confed: "CONFED" }[c.id] || "X-" + c.id.toUpperCase())}${esc(c.name)}
      ${hint(esc(c.desc))}</label>`).join("")}</div>` : ""}</div>`;
  if (x.berths?.length) {
    box.insertAdjacentHTML("afterbegin", `<label>${esc(trophyBook[x.berths[0]][0])} · <select id="regional-choice"><option value="D">Série D</option><option value="cup">Copa do Brasil</option></select></label>`);
    const choice = box.querySelector("#regional-choice");
    choice.value = x.preference;
    choice.onchange = () => save({preference: choice.value});
  }
  $("#xp-on").onchange = e => save({ on: e.target.checked });
  box.querySelectorAll("[data-x]").forEach(i => i.onchange = () =>
    save({ next: [...box.querySelectorAll("[data-x]")].filter(y => y.checked).map(y => y.dataset.x) }));
}

let startingSeason=false
async function startNextSeason() {
  if(startingSeason || !S?.season_break)return
  startingSeason=true
  try {
    const t=await api("/api/transfers")
    const n=t.squad.filter(p=>p.expiring&&!p.loan).length
    if(n&&!confirm(`${n} contract${n>1?"s end":" ends"} today and ${n>1?"those players leave":"that player leaves"} for free. Start the new season anyway?`))return
    const button=$("#sb-go")
    if(button)button.disabled=true
    $("#btn-next").disabled=true
    await busy("Preparing the new season…",async()=>{
      const result=await api("/api/season",{})
      if(!result.ok)throw Error(result.msg||"The season cannot start yet.")
      TAB="club"
      await refresh()
      window.scrollTo(0,0)
    })
  } catch(error){alert(error.message)}
  finally{
    startingSeason=false
    if($("#sb-go"))$("#sb-go").disabled=false
    $("#btn-next").disabled=false
  }
}
