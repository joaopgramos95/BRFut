// The table of players found (Transfers › Find players and Free agents, the Clubs tab): pages, and a click on a
// column sorts every player who matches, not only the page on screen. Server side: fm/playersearch.py.
const PT_COLS = {                                 // key: [title, right-aligned, up first, what it says]
  name: ["Player", 0, 1, "sort by name"], pos: ["Pos", 0, 1, "sort by position"], age: ["Age", 1, 1, "sort by age"], fit: ["Fitness"],
  rating: ["Ovr", 1, 0, "sort by overall"], potential: ["Pot", 1, 0, "sort by potential"], club: ["Club", 0, 1, "sort by club"],
  value: ["Value", 1, 0, "sort by value"], ask: ["Asking", 1, 1, "sort by asking price"], wage: ["Wage/yr", 1, 0, "sort by wage"],
  until: ["Until", 1, 1, "sort by end of contract"] };
const PT_CELL = {
  name: p => `<td><a class="pname" data-card="${esc(p.id)}">${esc(p.name)}</a>${p.nat ? `<div class="muted small">${esc(p.nat)}</div>` : ""}</td>`,
  pos: p => `<td>${p.pos}${p.alts.length ? ` <span class="muted small pt-alt">${p.alts.join(" ")}</span>` : ""}</td>`,
  fit: p => `<td>${p.injured ? `<span class="chip inj">inj ${p.injured}d</span>` : ""}</td>`,
  age: p => `<td class="num">${p.age ?? "?"}</td>`,
  rating: p => `<td class="num"><b>${p.rating}</b></td>`,
  potential: p => `<td class="num muted">${p.potential}</td>`,
  club: p => `<td>${p.club ? club(p.club) : '<span class="muted">free agent</span>'}${p.loan ? ' <span class="chip">on loan</span>' : ""}${p.listed === "sale" ? ' <span class="chip gold">listed</span>' : p.listed === "loan" ? ' <span class="chip">loan</span>' : ""}</td>`,
  value: p => `<td class="num">${money(p.value)}</td>`,
  ask: p => `<td class="num">${p.ask ? money(p.ask) : p.club ? "" : '<span class="muted">free</span>'}</td>`,
  wage: p => `<td class="num">${money(p.wage)}</td>`,
  until: p => `<td class="num${p.expiring ? " neg" : ""}">${p.until ?? ""}</td>` };

// st: { sort, up, page, per }, kept by the caller so the list is found as it was left; opt.cols: the columns;
// opt.path: where to ask, if not the market; opt.pick: {has(id), full(), set(player, on)}, a box to tick on each row;
// opt.params(): the filters now; opt.deal: a button to negotiate; opt.lastWage(): all without a club, so the
// wage is the last one they had.
// Returns load(page): show that page.
function playerTable(box, st, opt) {
  let asked = 0;
  const load = async page => {
    const mine = ++asked, cols = opt.cols();
    if (!cols.includes(st.sort)) { st.sort = "rating"; st.up = false; }
    st.page = page || 1;
    if (!box.firstChild) box.innerHTML = '<p class="muted">Searching…</p>';
    box.classList.add("pt-wait");
    let r;
    try { r = await api((opt.path || "/api/players") + "?" + new URLSearchParams({ ...opt.params(), sort: st.sort, dir: st.up ? "up" : "down", page: st.page, per: st.per })); }
    catch (e) { if (mine === asked) { box.classList.remove("pt-wait"); box.innerHTML = `<p class="muted">The search failed: ${esc(e.message)}</p>`; } return; }
    if (mine !== asked || !box.isConnected) return;          // a newer search is on its way
    box.classList.remove("pt-wait");
    st.page = r.page;
    if (!r.total) { box.innerHTML = '<p class="muted">No player matches.</p>'; return; }
    const from = (r.page - 1) * r.per + 1, n = x => x.toLocaleString("en");
    const at = [...new Set([1, r.page - 2, r.page - 1, r.page, r.page + 1, r.page + 2, r.pages])].filter(x => x >= 1 && x <= r.pages);
    const nums = at.map((x, i) => (i && x - at[i - 1] > 1 ? '<span class="muted">…</span>' : "") +
      `<button data-pg="${x}" class="${x === r.page ? "on" : ""}" ${x === r.page ? 'aria-current="page"' : ""}>${n(x)}</button>`).join("");
    const pager = r.pages > 1 ? `<nav class="pt-pages" aria-label="Pages"><button data-pg="${r.page - 1}" ${r.page === 1 ? "disabled" : ""}>Previous page</button>
      ${nums}<button data-pg="${r.page + 1}" ${r.page === r.pages ? "disabled" : ""}>Next page</button></nav>` : "";
    const th = k => { const [label, num, , tip] = PT_COLS[k], on = st.sort === k;
      if (!tip) return `<th>${label}</th>`;
      return `<th class="${num ? "num" : ""}" aria-sort="${on ? (st.up ? "ascending" : "descending") : "none"}"><button class="pt-sort${on ? " on" : ""}" data-by="${k}" title="${tip}"><span>${(k === "wage" && opt.lastWage && opt.lastWage() ? "Last wage" : label)}</span><i>${on ? (st.up ? "▲" : "▼") : ""}</i></button></th>`; };
    box.innerHTML = `<div class="pt-bar"><span class="muted small">${r.total === 1 ? "1 player" : `<span>${n(r.total)} players</span> · <span>${n(from)}–${n(from + r.rows.length - 1)}</span>`}</span>
        <label class="small">Per page <select class="pt-per">${[25, 50, 100].map(x => `<option value="${x}" ${x === r.per ? "selected" : ""}>${x}</option>`).join("")}</select></label>${pager}</div>
      <div class="scrollx"><table class="mtable pt"><tr>${opt.pick ? "<th></th>" : ""}${cols.map(th).join("")}${opt.deal ? "<th></th>" : ""}</tr>
      ${r.rows.map(p => `<tr>${opt.pick ? `<td class="pt-tick"><input type="checkbox" data-pick="${esc(p.id)}" aria-label="${esc(p.name)}" ${opt.pick.has(p.id) ? "checked" : opt.pick.full() ? "disabled" : ""}></td>` : ""}${cols.map(k => PT_CELL[k](p)).join("")}${opt.deal ? `<td>${p.mine ? '<span class="muted small">yours</span>' : `<button data-nego="${esc(p.id)}">${p.club ? "Negotiate" : "Talk"}</button>`}</td>` : ""}</tr>`).join("")}</table></div>
      ${pager ? `<div class="pt-bar">${pager}</div>` : ""}`;
    box.querySelectorAll("[data-pg]").forEach(b => b.onclick = async () => {
      const low = b.closest(".pt-bar") === box.lastElementChild;
      await load(+b.dataset.pg);
      if (low) box.scrollIntoView({ block: "start" });       // from the pages below the table: back to its top
    });
    box.querySelectorAll("[data-by]").forEach(b => b.onclick = () => {
      const k = b.dataset.by;
      if (st.sort === k) st.up = !st.up; else { st.sort = k; st.up = !!PT_COLS[k][2]; }
      load(1).then(() => { const again = box.querySelector(`[data-by="${k}"]`); if (again) again.focus({ preventScroll: true }); });
    });
    box.querySelector(".pt-per").onchange = e => { const first = (st.page - 1) * st.per; st.per = +e.target.value; load(Math.floor(first / st.per) + 1); };
    box.querySelectorAll("[data-pick]").forEach(b => b.onchange = () => {
      opt.pick.set(r.rows.find(p => p.id === b.dataset.pick), b.checked);
      box.querySelectorAll("[data-pick]").forEach(x => { x.disabled = !x.checked && opt.pick.full(); });
    });
    box.querySelectorAll("[data-nego]").forEach(b => b.onclick = () => openNego(b.dataset.nego));
  };
  return load;
}

// search as he types, a moment after the last letter; Enter searches at once
function typeSearch(input, go) {
  let timer;
  input.oninput = () => { clearTimeout(timer); timer = setTimeout(() => input.isConnected && go(), 300); };
  input.onkeydown = e => { if (e.key === "Enter") { clearTimeout(timer); go(); } };
}
