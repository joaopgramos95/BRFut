// Shirt numbers (fm/numbers.py): a grid from 1 to 99 for one of the user's players. A taken number shows who wears it;
// choosing it swaps the two. Opened from the Squad page (the No. column) and from the player's card.
async function numberPicker(id, name, now, done) {
  const d = await api("/api/numbers");
  const ov = document.createElement("div");
  ov.className = "cardov num-ov";
  ov.innerHTML = `<div class="card num-box" role="dialog" aria-label="Shirt number"><button class="pc-x" title="close">×</button>
    <h3>Shirt number</h3><p class="num-who"><b data-raw>${esc(name)}</b></p>
    <div class="num-grid">${Array.from({ length: 99 }, (_, i) => i + 1).map(n => { const t = d.taken[n], me = n === now;
      return `<button data-n="${n}" class="${me ? "on" : t ? "taken" : ""}" ${t && !me ? `data-who="${esc(t.name)}"` : ""}><b>${n}</b>${t && !me ? `<small data-raw>${esc(shortName(t.name))}</small>` : ""}</button>`; }).join("")}</div>
    <p class="muted small num-msg">A number with a name is taken: choose it and the two players swap.</p></div>`;
  document.body.appendChild(ov);
  const close = () => { ov.remove(); document.removeEventListener("keydown", key, true); };
  const key = ev => { if (ev.key === "Escape") { ev.stopPropagation(); close(); } };   // only the picker, not the card under it
  document.addEventListener("keydown", key, true);
  ov.onclick = async ev => {
    if (ev.target === ov || ev.target.classList.contains("pc-x")) return close();
    const b = ev.target.closest("[data-n]");
    if (!b) return;
    const r = await api("/api/number", { pid: id, number: +b.dataset.n });
    if (!r.ok) return void (ov.querySelector(".num-msg").textContent = r.msg);
    SQUAD_CACHE = null; LU = null; close(); done(r);
  };
  (ov.querySelector(".num-grid .on") || ov.querySelector("[data-n]")).focus();
}
