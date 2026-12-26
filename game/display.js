// Extra labels shared by calendar, national squads and the honours archive.
for (const [key,pt,es] of [
  ["Who takes it?","Quem bate?","¿Quién lanza?"],["wins","vitórias","victorias"],
  ["Call-ups","Convocações","Convocatorias"],["Agenda","Agenda","Agenda"],["Month view","Mês","Mes"],
  ["Previous month","Mês anterior","Mes anterior"],["Next month","Próximo mês","Mes siguiente"],
  ["Choose month","Escolher mês","Elegir mes"],["Competition level","Âmbito da competição","Ámbito de la competición"],
  ["All levels","Todos os âmbitos","Todos los ámbitos"],["All competitions","Todas as competições","Todas las competiciones"],
  ["State competitions","Estaduais","Estatales"],["Regional competitions","Regionais","Regionales"],
  ["National leagues","Ligas nacionais","Ligas nacionales"],["National cups","Copas nacionais","Copas nacionales"],
  ["World competitions","Mundiais","Mundiales"],["Continental competitions","Continentais","Continentales"],
  ["Intercontinental","Intercontinental","Intercontinental"],
  ["Not called up yet: this is the squad you would call up now.","Esta é a lista provisória para a próxima convocação.","Esta es la lista provisional para la próxima convocatoria."],
  ["Pick the squad","Convocar jogadores","Convocar jugadores"],
  ["No matches scheduled.","Nenhum jogo marcado.","No hay partidos programados."],
  ["Optional sponsors can also be recoloured. Auto restores the original logo.","Também é possível recolorir os patrocinadores opcionais. Auto restaura o logotipo original.","También puedes cambiar el color de los patrocinadores opcionales. Auto restaura el logotipo original."]
]) I18N.add(key,{pt,es});

// Localized dates are rendered by Intl and are excluded from the dictionary walk.
document.addEventListener("langchange", () => document.getElementById("cal-grid")?.localizeDates?.());

function drawCalendarMonth(d, match, selected) {
  const [year, month] = d.days[0].date.split("-").map(Number);
  const locale = {pt:"pt-BR", es:"es", en:"en-GB"}[I18N.lang];
  const date = (m, day = 1) => new Date(year,m-1,day,12);
  const name = m => date(m).toLocaleDateString(locale,{month:"long",year:"numeric"}).replace(/^./, c => c.toUpperCase());
  const full = day => date(month, day).toLocaleDateString(locale,{dateStyle:"full"});
  const first = (date(month).getDay()+6)%7;
  const nav = $("#cal-month-nav"), grid = $("#cal-grid");
  nav.innerHTML = `<button aria-label="Previous month" ${month === 1 ? "disabled":""}>‹</button>
    <select data-raw>${Array.from({length:12},(_,i)=>`<option value="${i+1}" ${i+1===month?"selected":""}>${name(i+1)}</option>`).join("")}</select>
    <button aria-label="Next month" ${month === 12 ? "disabled":""}>›</button>`;
  const move = m => { CAL_MONTH = m; viewCalendar(); };
  nav.firstElementChild.onclick = () => move(month-1);
  nav.lastElementChild.onclick = () => move(month+1);
  nav.querySelector("select").ariaLabel = I18N.t("Choose month");
  nav.querySelector("select").onchange = e => move(+e.target.value);
  const week = Array.from({length:7},(_,i)=>date(month,i+1-first).toLocaleDateString(locale,{weekday:"short"}));
  grid.innerHTML = `<div class="month-grid" data-raw>${week.map(x=>`<b>${x}</b>`).join("")}
    ${"<i></i>".repeat(first)}${d.days.map((day,i)=>`<button class="month-day ${day.today?"today":""}" aria-label="${esc(full(i+1)+" "+day.events.map(e=>e.opp.name).join(", "))}">
      <b>${i+1}</b>${day.notes.length?'<i></i>':""}
      ${day.events.map(e=>`<span class="month-match">${e.opp.badge?`<img src="${esc(e.opp.badge)}" alt="">`:""}<span>${esc(e.opp.name)}</span><strong>${e.played?esc(e.score):""}</strong></span>`).join("")}</button>`).join("")}</div>
    <section class="month-focus" aria-live="polite"></section>`;
  const buttons = [...grid.querySelectorAll(".month-day")];
  let active = selected ?? Math.max(0,d.days.findIndex(x=>x.today));
  const focus = i => {
    active = i;
    buttons.forEach((b,k)=>b.setAttribute("aria-pressed",String(k===i)));
    const day=d.days[i];
    grid.querySelector(".month-focus").innerHTML=`<b data-raw>${full(i+1)}</b>
      ${day.events.map(match).join("") || '<span class="muted">No matches scheduled.</span>'}
      ${day.notes.map(n=>`<div class="cal-note">${esc(n.text)}</div>`).join("")}`;
  };
  buttons.forEach((b,i)=>b.onclick=()=>focus(i));
  grid.localizeDates = () => drawCalendarMonth(d, match, active);
  focus(active);
}

// Shared with both tactical boards and the weekly XI. Lines stay behind the player controls.
function miniLines(){
  const end = '<path d="M14 0V16.5H54V0 M25 0V5.5H43V0 M26.69 16.5A9.15 9.15 0 0 0 41.31 16.5"/><circle cx="34" cy="11" r=".7" fill="currentColor"/>';
  return `<svg class="mini-lines" viewBox="0 0 68 105" preserveAspectRatio="none" fill="none" stroke="currentColor" stroke-width=".4" aria-hidden="true">
    <path d="M0 52.5H68"/><circle cx="34" cy="52.5" r=".65" fill="currentColor"/>${end}<g transform="rotate(180 34 52.5)">${end}</g></svg><i class="mini-centre" aria-hidden="true"></i>`;
}

const sectionIcons = {pitch:"pitch",youth:"sprout",mgmt:"briefcase",world:"globe",office:"board"};
document.querySelectorAll("#groups [data-group]").forEach(b => {
  b.insertAdjacentHTML("afterbegin", ic(sectionIcons[b.dataset.group]));
});
