// Scouting tab (fm/scouting.py): hire scouts, send them on youth or transfer missions, read their reports.

let SC_SHOW = "youth";

const scStars = n => `<span class="stars" title="${n} of 5">${"★".repeat(n)}<span class="off">${"★".repeat(5 - n)}</span></span>`;
const scRange = r => Array.isArray(r) ? (r[0] === r[1] ? `${r[0]}` : `${r[0]}–${r[1]}`) : r;

async function scoutWatch(pid, btn) {
  try { const r = await api("/api/scout/watch", { pid }); if (btn) { btn.disabled = true; btn.textContent = r.msg; } }
  catch (e) { if (btn) btn.textContent = e.message; }
}

async function viewScouting() {
  const d = await api("/api/scouting");
  const opt = (xs, cur, lab = x => x) => xs.map(x => `<option value="${esc(x)}" ${x === cur ? "selected" : ""}>${esc(lab(x))}</option>`).join("");
  const lineLab = x => ({ any: "any line", GK: "goalkeepers", DF: "defenders", MF: "midfielders", FW: "forwards" })[x] || x;
  const scouts = d.scouts.length ? d.scouts.map(s => `<div class="scout card-in">
      <div class="row" style="gap:12px;flex-wrap:wrap"><b>${esc(s.name)}</b><span class="muted small">${esc(s.nat || "")}</span>
        <span class="small">Experience ${scStars(s.exp)}</span><span class="small">Judgement ${scStars(s.judge)}</span>
        <span class="muted small">${money(s.wage)}/yr</span><span class="spacer"></span>
        ${s.mission ? `<button data-recall="${s.id}">Recall</button>` : ""}<button class="danger" data-fire="${s.id}">Let go</button></div>
      ${s.mission ? `<div class="muted small" style="margin-top:6px">${esc(s.mission)}</div>` : `<div class="sc-send" data-scout="${s.id}">
        <div class="row" style="gap:6px;flex-wrap:wrap;margin-top:8px"><b class="small">Youth mission</b>
          <select data-k="country">${opt(d.countries, d.home)}</select>
          <select data-k="months">${opt(d.months.map(String), "3", m => m + " months")}</select>
          <select data-k="line">${opt(d.lines, "any", lineLab)}</select>
          <select data-k="trait">${opt(d.traits, "any", t => t === "any" ? "any quality" : t)}</select>
          <button class="primary" data-go="youth">Send</button><span class="muted small" data-cost></span></div>
        <div class="row" style="gap:6px;flex-wrap:wrap;margin-top:6px"><b class="small">Transfer search</b>
          <select data-k="sline">${opt(d.lines, "any", lineLab)}</select>
          <input data-k="pos" placeholder="position (e.g. ST)" size="9">
          <label class="small">age ≤ <input data-k="max_age" type="number" value="25" min="16" max="40" style="width:56px"></label>
          <label class="small">ovr ≥ <input data-k="min_rating" type="number" value="0" min="0" max="99" style="width:56px"></label>
          <label class="small">value ≤ €M <input data-k="max_value" type="number" value="0" min="0" step="0.5" style="width:66px"></label>
          <select data-k="scountry"><option value="any">anywhere</option>${opt(d.countries, "")}</select>
          <label class="small"><input data-k="fit_style" type="checkbox"> fits our style</label>
          <button class="primary" data-go="senior">Start</button></div></div>`}</div>`).join("")
    : `<p class="muted">No scouts yet. Hire one below.</p>`;
  const cands = d.scouts.length >= d.max ? `<p class="muted small">Your staff is full (${d.max} scouts).</p>` :
    `<table class="mtable"><tr><th>Candidate</th><th>Experience</th><th>Judgement</th><th class="num">Wage / yr</th><th class="num">Fee</th><th></th></tr>
      ${d.candidates.map(c => `<tr><td><b>${esc(c.name)}</b> <span class="muted small">${esc(c.nat || "")}</span></td><td>${scStars(c.exp)}</td><td>${scStars(c.judge)}</td>
        <td class="num">${money(c.wage)}</td><td class="num">${money(c.fee)}</td><td><button data-hire="${c.id}">Hire</button></td></tr>`).join("")}</table>`;
  const youth = d.youth.length ? `<table class="mtable"><tr><th>Prospect</th><th class="num">Age</th><th class="num">Ovr</th><th class="num">Potential</th><th>Found</th><th></th></tr>
      ${d.youth.map(r => `<tr><td><b>${esc(r.name)}</b>${r.trait ? ` <span class="chip">${esc(r.trait)}</span>` : ""}<div class="muted small">${r.pos} · ${esc(r.nat || "")}</div></td>
        <td class="num">${r.age}</td><td class="num">${scRange(r.ovr)}</td><td class="num"><b>${scRange(r.potential)}</b></td>
        <td class="muted small">${esc(r.country)}, ${fmtD(r.date)}<br>by ${esc(r.scout)}</td>
        <td class="row" style="gap:6px;justify-content:flex-end"><button class="primary" data-sign="${r.id}">Sign to academy</button><button data-dismiss="${r.id}">Dismiss</button></td></tr>`).join("")}</table>`
    : `<p class="muted">No youth reports yet.${hint("Send a scout on a youth mission: he reports every month.")}</p>`;
  const senior = d.senior.length ? `<table class="mtable"><tr><th>Player</th><th class="num">Age</th><th class="num">Ovr</th><th class="num">Pot</th><th>Club</th><th class="num">Value</th><th class="num" title="fit to your current style">Fit</th><th>Verdict</th><th></th></tr>
      ${d.senior.map(r => `<tr><td><a class="pname" data-card="${esc(r.pid)}">${esc(r.name)}</a><div class="muted small">${r.pos} · ${esc(r.nat || "")}</div></td>
        <td class="num">${r.age ?? "?"}</td><td class="num"><b>${r.rating}</b></td><td class="num">${r.potential}</td>
        <td>${r.club ? club(r.club) : '<span class="muted">free agent</span>'}</td><td class="num">${money(r.value)}</td>
        <td class="num ${r.fit >= 2 ? "good" : r.fit <= -2 ? "bad" : ""}">${r.fit > 0 ? "+" : ""}${r.fit.toFixed(1)}</td>
        <td class="small">${esc(r.verdict)}<div class="muted">${esc(r.scout)}, ${fmtD(r.date)}</div></td>
        <td class="row" style="gap:6px;justify-content:flex-end"><button data-nego="${esc(r.pid)}">Negotiate</button><button data-dismiss="${r.id}">×</button></td></tr>`).join("")}</table>`
    : `<p class="muted">No transfer reports yet.${hint("Start a transfer search: the scout reports every Monday. You can also send a scout to watch one player from his card.")}</p>`;
  view.innerHTML = `<div class="card"><h3>Scouting staff · ${d.scouts.length} of ${d.max}</h3>${scouts}
      ${d.watching.length ? `<p class="muted small">Watching: ${d.watching.map(w => `${esc(w.name)} (report by ${fmtD(w.due)})`).join(", ")}</p>` : ""}
      <div id="sc-msg" class="muted small"></div></div>
    <div class="card"><div class="subtabs"><button data-show="youth" class="${SC_SHOW === "youth" ? "on" : ""}">Youth reports · ${d.youth.length}</button>
      <button data-show="senior" class="${SC_SHOW === "senior" ? "on" : ""}">Transfer reports · ${d.senior.length}</button></div>
      ${SC_SHOW === "youth" ? youth : senior}</div>
    <div class="card"><h3>Hire a scout${hint("New candidates every month. Experience: how many players a scout finds. Judgement: how good they are, and how precisely he reads their potential.<br><br>As in FIFA, you do not know the exact potential of other clubs' players: it shows as a range until one of your scouts has seen him.")}</h3>${cands}</div>`;
  const msg = t => { $("#sc-msg").textContent = t; };
  const act = async (path, body, after = true) => { try { const r = await api(path, body); await viewScouting(); msg(r.msg || ""); } catch (e) { msg(e.message); } };
  view.querySelectorAll("[data-show]").forEach(b => b.onclick = () => { SC_SHOW = b.dataset.show; viewScouting(); });
  view.querySelectorAll("[data-hire]").forEach(b => b.onclick = () => act("/api/scout/hire", { id: b.dataset.hire }));
  view.querySelectorAll("[data-fire]").forEach(b => b.onclick = () => { if (confirm("Let this scout go?")) act("/api/scout/fire", { id: b.dataset.fire }); });
  view.querySelectorAll("[data-recall]").forEach(b => b.onclick = () => act("/api/scout/recall", { scout: b.dataset.recall }));
  view.querySelectorAll("[data-sign]").forEach(b => b.onclick = () => act("/api/scout/sign", { id: b.dataset.sign }));
  view.querySelectorAll("[data-dismiss]").forEach(b => b.onclick = () => act("/api/scout/dismiss", { id: b.dataset.dismiss }));
  view.querySelectorAll("[data-nego]").forEach(b => b.onclick = () => openNego(b.dataset.nego));
  view.querySelectorAll(".sc-send").forEach(box => {
    const v = k => box.querySelector(`[data-k="${k}"]`);
    const cost = () => { const c = d.costs[v("country").value] || 0; box.querySelector("[data-cost]").textContent = `cost ${money(c * +v("months").value)}`; };
    v("country").onchange = cost; v("months").onchange = cost; cost();
    box.querySelector('[data-go="youth"]').onclick = () => act("/api/scout/youth", { scout: box.dataset.scout, country: v("country").value,
      months: +v("months").value, line: v("line").value, trait: v("trait").value });
    box.querySelector('[data-go="senior"]').onclick = () => act("/api/scout/senior", { scout: box.dataset.scout, line: v("sline").value,
      pos: v("pos").value.trim(), max_age: +v("max_age").value, min_rating: +v("min_rating").value,
      max_value: +v("max_value").value * 1e6, country: v("scountry").value, fit_style: v("fit_style").checked });
  });
}
