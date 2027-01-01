// The optional cups of your club this season (fm/entries.py), on the Calendar: who plays each one, or stay out of it.
const CUP_LEVELS = { continental: "Continental cup", national: "National cup", regional: "Regional cup", state: "State cup", city: "City cup", opening: "Opening tournament" };
const CUP_ROLES = [["first", "First team"], ["second", "Second team"], ["u20", "U20 side"], ["out", "Stay out"]];

async function cupEntries(box) {
  if (!box || !S.club) return;
  const d = await api("/api/entries");
  if (!box.isConnected) return;
  if (!d.cups || !d.cups.length) { box.innerHTML = ""; return; }
  const row = c => `<div class="cup-entry${c.role === "out" ? " is-out" : ""}">
      <span class="cup-entry-name"><span class="cup-entry-logo">${leagueLogo(c.id)}</span><span><b>${esc(c.name)}</b><br><span class="muted small"><span>${CUP_LEVELS[c.level]}</span> · <span>about ${c.matches} match${c.matches === 1 ? "" : "es"}</span>${c.start ? ` · <span>${c.open ? "starts" : "started"} ${fmtDate(c.start)}</span>` : ""}</span></span></span>
      <select data-cup="${esc(c.id)}" aria-label="${esc(c.name)}">${CUP_ROLES.map(([k, l]) => `<option value="${k}" ${k === c.role ? "selected" : ""} ${!c.open && (k === "out") !== (c.role === "out") ? "disabled" : ""}>${l}</option>`).join("")}</select></div>`;
  box.innerHTML = `<div class="card cup-entries" style="margin-top:16px"><h3>Optional cups${hint("Your club can stay out of a cup until its first match: the next club takes the place. Who plays it can change at any time. The other clubs choose too: when a season is crowded they put continental cups first, then national, regional, state and city ones, and stay out of the rest or send the second team or the U20 side.")}</h3>
    <p><span>About ${d.matches} matches this season, ${d.first} for the first team.</span>${d.crowded ? ' <span class="chip prov">crowded season</span>' : ""}</p>
    ${d.cups.map(row).join("")}</div>`;
  box.querySelectorAll("[data-cup]").forEach(s => s.onchange = async () => {
    const r = await api("/api/entries", { id: s.dataset.cup, role: s.value });
    toast(r.msg || "Saved.");
    refresh();                                          // the calendar behind it changed: drawn again
  });
}

// a cup's page: who stays out of it, and who sends another side
function cupEntriesNote(e) {
  if (!e) return "";
  const line = (label, l) => l && l.length ? `<div><span class="muted">${label}</span> ${l.map(c => club(c)).join(" ")}</div>` : "";
  const t = line("Staying out this year:", e.out) + line("Playing with their second team:", e.second) + line("Playing with their U20 side:", e.u20);
  return t && `<div class="cup-who small">${t}</div>`;
}
