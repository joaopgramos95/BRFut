// Academy tab: the youth academy (juniors 15-19, promote or release) and retirements (fm/academy.py).

async function viewAcademy() {
  const d = await api("/api/academy");
  const potBar = (j) => {
    const [lo, hi] = j.potential;
    const x = v => Math.max(0, Math.min(100, (v - 30) / 69 * 100));
    return `<div class="potbar" title="Scouts' estimate of his potential: ${lo}–${hi}">
      <span class="now" style="width:${x(j.rating)}%"></span><span class="range" style="left:${x(lo)}%;width:${Math.max(2, x(hi) - x(lo))}%"></span></div>
      <span class="small muted">${lo}–${hi}</span>`;
  };
  const juniors = d.juniors.length ? `<table class="mtable acad">
      <tr><th>Junior</th><th class="num">Age</th><th class="num">Ovr</th><th>Potential</th><th>Since</th><th></th></tr>
      ${d.juniors.map(j => `<tr><td><b>${esc(j.name)}</b>${j.star ? ' <span class="chip star" title="The scouts rate him very highly">★ prospect</span>' : ""}
          <div class="muted small">${j.pos} · ${esc(j.nat || "")}</div></td>
        <td class="num">${j.age}</td><td class="num"><b>${j.rating}</b></td><td>${potBar(j)}</td><td>${j.since}</td>
        <td class="row" style="justify-content:flex-end;gap:6px"><button class="primary" data-promote="${j.id}">Promote</button>
          <button data-release="${j.id}" data-name="${esc(j.name)}">Release</button></td></tr>`).join("")}</table>`
    : `<p class="muted">The academy is empty.${hint("New juniors arrive at the end-of-season tryouts, and one with every player you retire.")}</p>`;
  const why = v => v.wish === "injuries" ? `<span class="chip bad">wants to stop: injuries</span>`
    : v.wish === "age" ? `<span class="chip">wants to retire</span>`
    : v.can_retire ? `<span class="chip">near retirement</span>` : `<span class="muted small">retires at about ${v.retire_age}</span>`;
  const inj = v => v.injuries ? `${v.injuries} · ${v.injury_days} days${v.too_many_injuries ? ' <span class="chip bad">too many</span>' : ""}` : '<span class="muted">none</span>';
  const vets = d.veterans.length ? `<table class="mtable">
      <tr><th>Player</th><th class="num">Age</th><th class="num">Ovr</th><th>Injuries (3 seasons)</th><th>Status</th><th></th></tr>
      ${d.veterans.map(v => `<tr data-row="${esc(v.id)}"><td><a class="pname" data-card="${esc(v.id)}">${esc(v.name)}</a><div class="muted small">${v.pos}</div></td>
        <td class="num">${v.age}</td><td class="num">${v.rating}</td><td>${inj(v)}</td><td>${why(v)}</td>
        <td style="text-align:right">${v.can_retire ? `<button data-retire="${esc(v.id)}" data-name="${esc(v.name)}">Retire…</button>` : ""}</td></tr>`).join("")}</table>`
    : `<p class="muted">Nobody in the squad is near retirement.</p>`;
  view.innerHTML = `<div class="grid" style="grid-template-columns:1fr">
    <div class="card"><h3>Youth academy · ${d.juniors.length} of ${d.max} places · squad ${d.squad}${hint(`Juniors grow every month towards their potential (the scouts give a range that narrows as they grow up).
      Promote one to the squad at any time, on a three-year youth contract. At 20 they leave the academy and are promoted automatically.
      Tryouts at the end of each season bring new 15- and 16-year-olds; the better the club, the better the juniors.`)}</h3>
      ${juniors}<div id="ac-msg" class="muted small"></div></div>
    <div class="card"><h3>Retirement${hint(`Players want to retire at about 35 (keepers about 37), sooner, now and then, if injuries have worn them down
      (from 29, after many injuries in three seasons). You can retire a player who wants to stop or is within a year of his retirement age:
      a new junior in his line joins the academy, and you can give him a name (his own, if you like). A player who wants to stop and
      whose contract ends retires at the end of the season.`)}</h3>
      ${vets}<div id="rt-msg" class="muted small"></div></div></div>`;
  const msg = (id, t) => { $(id).textContent = t; };
  view.querySelectorAll("[data-promote]").forEach(b => b.onclick = async () => {
    try { msg("#ac-msg", (await api("/api/academy/promote", { id: b.dataset.promote })).msg); viewAcademy(); }
    catch (e) { msg("#ac-msg", e.message); }
  });
  view.querySelectorAll("[data-release]").forEach(b => b.onclick = async () => {
    if (!confirm(`Release ${b.dataset.name} from the academy? He will not come back.`)) return;
    try { await api("/api/academy/release", { id: b.dataset.release }); viewAcademy(); }
    catch (e) { msg("#ac-msg", e.message); }
  });
  view.querySelectorAll("[data-retire]").forEach(b => b.onclick = () => {
    const row = b.closest("tr");
    if (row.nextElementSibling && row.nextElementSibling.classList.contains("retire-form")) return;
    const f = document.createElement("tr");
    f.className = "retire-form";
    f.innerHTML = `<td colspan="6"><div class="row" style="gap:8px;flex-wrap:wrap">
      <span>Retire <b>${esc(b.dataset.name)}</b>? A new junior joins the academy. His name:</span>
      <input id="rt-name" placeholder="random name" style="min-width:200px">
      <button class="linkbtn" id="rt-keep">use ${esc(b.dataset.name)}</button>
      <span class="spacer"></span><button id="rt-no">Cancel</button><button class="primary" id="rt-yes">Retire him</button></div></td>`;
    row.after(f);
    $("#rt-keep").onclick = () => { $("#rt-name").value = b.dataset.name; };
    $("#rt-no").onclick = () => f.remove();
    $("#rt-yes").onclick = async () => {
      try { const r = await api("/api/retire", { pid: b.dataset.retire, name: $("#rt-name").value }); await viewAcademy(); msg("#rt-msg", r.msg); }
      catch (e) { msg("#rt-msg", e.message); }
    };
  });
}
