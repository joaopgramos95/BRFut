// The Referees page (Around the world): the referees of a country and how strict each one is (fm/referees.py).
let REF_COUNTRY = "", REF_Q = "", REF_SORT = "known";
async function viewReferees() {
  const d = await api("/api/referees?country=" + encodeURIComponent(REF_COUNTRY));
  REF_COUNTRY = d.country;
  view.innerHTML = `<div class="card"><h3>Referees${hint("Real referees, in the order of how well known they are. Strictness goes from 1 to 5 and comes from the cards each one showed in real matches of 2025 and 2026, against the average of his league. Where no card data was found, the level is the game's own and is marked as an estimate.")}</h3>
    <div class="ref-pick"><label>Country ${flagImg((d.countries.find(c => c.name === d.country) || {}).flag)} <select id="ref-c">${d.countries.map(c => `<option value="${esc(c.name)}" ${c.name === d.country ? "selected" : ""}>${esc(c.name)} (${c.n})</option>`).join("")}</select></label>
      <label>Order <select id="ref-s"><option value="known">Best known</option><option value="strict">Strictest first</option><option value="lenient">Most lenient first</option><option value="name">Name</option></select></label>
      <input id="ref-q" placeholder="Search a referee…" autocomplete="off" value="${esc(REF_Q)}">
      <span class="muted small">${d.total.toLocaleString("en")} referees in ${d.countries.length} countries</span></div>
    <table class="mtable" id="ref-t"></table></div>`;
  const fold = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const draw = () => {
    const q = fold(REF_Q.trim()), by = { strict: (a, b) => b.strict - a.strict || a.est - b.est, lenient: (a, b) => a.strict - b.strict || a.est - b.est, name: (a, b) => a.name.localeCompare(b.name) }[REF_SORT];
    let rows = d.referees.filter(r => !q || fold(r.name).includes(q));
    if (by) rows = rows.slice().sort(by);
    $("#ref-t").innerHTML = `<tr><th>Referee</th><th>Strictness</th><th>International</th><th class="num">Real matches found, 2025–26</th></tr>` +
      (rows.map(r => `<tr><td><b data-raw>${esc(r.name)}</b></td><td>${refLevel(r)}</td><td>${r.fifa ? "FIFA" : ""}</td><td class="num">${r.matches || ""}</td></tr>`).join("") || `<tr><td colspan="4" class="muted">No referee found.</td></tr>`);
  };
  $("#ref-s").value = REF_SORT;
  $("#ref-c").onchange = e => { REF_COUNTRY = e.target.value; REF_Q = ""; viewReferees(); };
  $("#ref-s").onchange = e => { REF_SORT = e.target.value; draw(); };
  $("#ref-q").oninput = e => { REF_Q = e.target.value; draw(); };
  draw();
}
