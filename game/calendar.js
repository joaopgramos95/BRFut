// The Calendar (Office): the next days one by one, as in InfiniChess's career calendar. The card on top moves the
// calendar a single day, or on a match day takes you to the match; each day lists your match or what else happens.
let CAL_DAYS = 15, CAL_MONTH = null, CAL_REQUEST = 0;
const nextDay = iso => { const t = new Date(iso + "T12:00:00"); t.setDate(t.getDate() + 1); return t.toISOString().slice(0, 10); };

async function viewCalendar(msg) {
  const request = ++CAL_REQUEST;
  const d = await api("/api/calendar?" + (CAL_MONTH ? "month=" + CAL_MONTH : "days=" + CAL_DAYS));
  if (request !== CAL_REQUEST || TAB !== "calendar" || document.body.classList.contains("athome")) return;
  const icon = { training: ic("training"), window: ic("sub"), money: ic("coin"), intl: ic("globe"), season: ic("star") };
  const res = e => e.played ? ` <b class="cal-res ${e.res}">${e.score}</b>` : "";
  const match = e => `<div class="cal-ev cal-match">${e.opp.badge ? `<img src="${e.opp.badge}" alt="">` : '<span class="nobadge"></span>'}
      <span><b>${e.home ? "v" : "at"} ${esc(e.opp.name)}</b>${res(e)}<br><span class="muted small">${leagueLogo(e.comp)}${esc(e.comp_name)} · ${e.home ? "home" : "away"}${e.opp_strength != null ? " · strength " + e.opp_strength : ""}</span></span></div>`;
  const next = d.next;
  const card = d.live ? `<p>A match is in progress.</p><button class="primary" id="cal-go">Back to the match</button>`
    : d.replay ? `<p>Finish the replay first.</p>`
    : d.match_today ? `<h2>Match day</h2><p>${next.home ? "v" : "at"} <b>${esc(next.opp.name)}</b> · ${leagueLogo(next.comp)}${esc(next.comp_name)}</p>
        <button class="primary" id="cal-go">Go to the match ▸</button>`
    : `<h2>Advance calendar</h2><p>${next ? `Next match in <b>${d.days_to_next}</b> day${d.days_to_next === 1 ? "" : "s"}: ${next.home ? "v" : "at"} ${esc(next.opp.name)} (${esc(next.comp_name)}).` : "No match of yours on the calendar."}
        ${hint("Move forward one day: training, the market and the rest of the world go on.")}</p>
        <button class="primary" id="cal-day">Advance one day</button> <button id="cal-next">${next ? "Advance to the next match" : "Advance to 30 December"}</button>`;
  const until = d.live || d.replay ? "" : `<div class="cal-to"><label>Advance to <input type="date" id="cal-date" min="${nextDay(d.date)}" max="${d.date.slice(0, 4)}-12-30"></label>
      <button id="cal-to">Go ▸</button>
      <label class="chk"><input type="checkbox" id="cal-sim"> let the assistant play my matches on the way</label>${hint("Otherwise the calendar stops on your match days. It always stops when a message needs a decision (a bid for a player, a job offer…).")}</div>`;
  view.innerHTML = `<div class="card advance-card">${card}${until}
    <label class="chk small"><input type="checkbox" id="cal-home" ${homeAfterAdvance() ? "checked" : ""}> show Home after advancing</label>
    ${msg ? `<p class="muted small">${esc(msg)}</p>` : ""}</div>
    <div id="cal-cups"></div>
    <div class="card" style="margin-top:16px"><div class="row cal-controls">
      <div class="subtabs"><button id="cal-agenda" aria-pressed="${!CAL_MONTH}">Agenda</button><button id="cal-month" aria-pressed="${!!CAL_MONTH}">Month view</button></div>
      <div id="cal-month-nav"></div></div>
      <div id="cal-grid"></div><h3 ${CAL_MONTH ? "hidden" : ""}>Next ${CAL_DAYS} days
      <select id="cal-n" style="margin-left:10px">${[15, 30, 60].map(n => `<option ${n === CAL_DAYS ? "selected" : ""}>${n}</option>`).join("")}</select></h3>
    <div class="calendar-list" ${CAL_MONTH ? "hidden" : ""}>${(CAL_MONTH ? [] : d.days).map(day => `<div class="calendar-day ${day.today ? "today" : ""} ${day.events.length ? "has-match" : ""}">
      <div class="cal-date"><b>${day.weekday}</b> ${fmtDate(day.date)}${day.today ? ' <span class="chip">today</span>' : ""}</div>
      <div class="cal-body">${day.events.map(match).join("")}
        ${day.notes.map(n => `<div class="cal-note"><span class="cal-i">${icon[n.kind] || ic("dot")}</span> ${esc(n.text)}</div>`).join("")}
        ${!day.events.length && !day.notes.length ? '<div class="muted">Training / rest</div>' : ""}</div></div>`).join("")}</div></div>`;
  cupEntries($("#cal-cups"));
  $("#cal-agenda").onclick = () => { CAL_MONTH = null; viewCalendar(); };
  $("#cal-month").onclick = () => { CAL_MONTH = CAL_MONTH || +d.date.slice(5,7); viewCalendar(); };
  if (CAL_MONTH) drawCalendarMonth(d, match);
  $("#cal-n").onchange = e => { CAL_DAYS = +e.target.value; viewCalendar(); };
  if ($("#cal-go")) $("#cal-go").onclick = () => d.live ? $("#btn-next").click() : goToMatch();
  if ($("#cal-next")) $("#cal-next").onclick = () => advanceToNextMatch();
  if ($("#cal-day")) $("#cal-day").onclick = () => advanceDay();
  if ($("#cal-to")) $("#cal-to").onclick = () => { const v = $("#cal-date").value; if (!v) return toast("Pick a date first.");
    advanceToDate(v, $("#cal-sim").checked); };
  $("#cal-home").onchange = e => localStorage.setItem("brfut.homeAfterAdvance", e.target.checked ? "1" : "0");
}
