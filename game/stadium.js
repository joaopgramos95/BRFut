// The Stadium tab: ticket price (crowd, gate, the fans' mood, the home edge), an expansion with a rented ground.
let ST_SEL = null;
async function viewStadium(msg) {
  const d = await api("/api/stadium");
  const pct = x => Math.round(x * 100) + "%";
  const w = d.works;
  const curve = d.curve.map(c => `<tr class="${Math.abs(c.price - d.price) < 0.05 ? "on" : ""}"><td>€${c.price.toFixed(1)}</td>
    <td>${c.crowd.toLocaleString("en")}</td><td>${pct(c.fill)}</td><td>${eur(c.gate)}</td><td>+${c.home_edge.toFixed(1)}%</td>
    <td><button data-price="${c.price}">Use</button></td></tr>`).join("");
  const log = d.log.map(x => `<tr><td>${fmtDate(x.date)}</td><td>${esc(x.opp_name)}</td><td class="muted">${esc(x.comp)}</td>
    <td>${x.crowd.toLocaleString("en")} / ${x.capacity.toLocaleString("en")}</td><td>€${(+x.price).toFixed(1)}</td>
    <td>${eur(x.gross)}${x.rent ? ` <span class="muted">− rent ${eur(x.rent)}</span>` : ""}</td></tr>`).join("");
  const moodTxt = d.mood >= 80 ? "delighted" : d.mood >= 65 ? "happy" : d.mood >= 45 ? "content" : d.mood >= 30 ? "unhappy" : "angry";
  view.innerHTML = `<div class="grid2 stadium">
  <div class="card"><h3>${esc(d.stadium)}</h3>
    <p class="big-num">${d.capacity.toLocaleString("en")} <span class="muted">seats${d.estimated ? " (estimated)" : ""}${d.city ? " · " + esc(d.city) : ""}</span></p>
    ${d.fans ? `<p>Fan base <b class="stars">${fanStars(d.fans.size)}</b>${fanTrend(d.fans.trend)} <span class="muted">(${ordinal(d.fans.rank)} in ${esc(d.fans.country)})</span> · loyalty <b class="stars">${fanStars(d.fans.loyalty)}</b>${hint("Your supporters, not your seats: an ordinary home match draws about " + d.fans.crowd.toLocaleString("en") + " today. Loyal fans take their share of the ground whatever the match while they trust the club (all of it at loyalty 5 with the fans' confidence at 70 or more); beyond that, the opponent, the competition, the mood and the price decide, and a bigger ground (an expansion, a rented one) fills only as far as the supporters reach. The size grows with the last five seasons' results and falls slowly in bad times, the more slowly the more loyal the fans; loyalty does not change for now.")}</p>` : ""}
    <p>Fans' mood: <b>${d.mood}</b> / 100 · ${moodTxt}${hint("Results and ticket prices move it; the board does not mind.")}</p>
    <p>Next ordinary league match at this price: about <b>${d.now.crowd.toLocaleString("en")}</b> fans (${pct(d.now.fill)} full), gate ${eur(d.now.gate)}, crowd boost to home goals +${d.now.home_edge.toFixed(1)}%.</p>
    <h4>Ticket price${hint("Dearer tickets thin the crowd and annoy the fans; cheaper ones fill seats. A full ground helps the team (a crowd adds about 10% to home goals; how full it is matters little).")}</h4>
    <div class="row"><label>€ <input id="st-price" type="number" step="0.5" min="${(d.suggested * 0.2).toFixed(1)}" max="${(d.suggested * 5).toFixed(1)}" value="${d.price}" style="width:90px"></label>
      <button class="primary" id="st-set">Set price</button><button id="st-sug">Back to suggested (€${d.suggested.toFixed(1)})</button></div>
    <p class="muted" id="st-msg">${msg || ""}</p>
    <table class="tight"><tr><th>Price</th><th>Crowd</th><th>Full</th><th>Gate</th><th>Crowd boost</th><th></th></tr>${curve}</table>
  </div>
  <div class="card"><h3>Expansion</h3>${w ? `
    <p>Works under way: <b>+${w.seats.toLocaleString("en")}</b> seats (${eur(w.cost)}), from ${fmtDate(w.start)} to about <b>${fmtDate(w.end)}</b>.</p>
    <p>Home matches meanwhile at <b>${esc(w.venue_stadium || w.venue_name)}</b> (${esc(w.venue_name)}), rent ${eur(w.rent)} a match.</p>` : `
    <p class="muted">Cost about ${eur(d.cost_per_seat)} a seat plus fixed costs.${hint("The club pays up front. While the works go on, home matches are played at a rented ground.")}</p>
    <table class="tight"><tr><th>Seats</th><th>New capacity</th><th>Cost</th><th>Time</th><th></th></tr>${d.options.map(o => `<tr class="${ST_SEL && ST_SEL.seats === o.seats ? "on" : ""}">
      <td>+${o.seats.toLocaleString("en")}</td><td>${o.new_capacity.toLocaleString("en")}</td><td>${eur(o.cost)}</td><td>${o.months} months</td>
      <td><button data-seats="${o.seats}" ${o.cost > d.money ? "disabled title='not enough money'" : ""}>Choose</button></td></tr>`).join("")}</table>
    <p class="muted">Club money: ${eur(d.money)}</p>`}
  </div></div>
  <div class="card" id="st-rent" style="margin-top:16px" hidden></div>
  <div class="card" style="margin-top:16px"><h3>Recent home gates</h3><table class="tight"><tr><th>Date</th><th>Opponent</th><th></th><th>Crowd</th><th>Price</th><th>Gate</th></tr>${log || "<tr><td colspan=6 class='muted'>No home match yet at this ground.</td></tr>"}</table></div>`;
  view.insertAdjacentHTML("beforeend", '<div id="st-ground" style="margin-top:16px"></div>'); groundCards($("#st-ground"));
  const setMsg = t => { $("#st-msg").textContent = t; };
  $("#st-set").onclick = async () => { const r = await api("/api/stadium/price", { price: +$("#st-price").value }); if (!r.ok) return setMsg(r.msg); viewStadium("Price set."); };
  $("#st-sug").onclick = async () => { await api("/api/stadium/price", { price: null }); viewStadium("Back to the suggested price."); };
  view.querySelectorAll("[data-price]").forEach(b => b.onclick = async () => { await api("/api/stadium/price", { price: +b.dataset.price }); viewStadium("Price set."); });
  view.querySelectorAll("[data-seats]").forEach(b => b.onclick = async () => {
    ST_SEL = d.options.find(o => o.seats === +b.dataset.seats);
    view.querySelectorAll("[data-seats]").forEach(x => x.closest("tr").classList.toggle("on", x === b));
    const venues = await api("/api/stadium/venues");
    $("#st-rent").hidden = false;
    $("#st-rent").innerHTML = `<h3>Where to play meanwhile (+${ST_SEL.seats.toLocaleString("en")} seats, ${ST_SEL.months} months, ${eur(ST_SEL.cost)})${hint("Each ground has a standard rent per home match; the owner must agree (a city rival seldom does). Fans travel less the further away it is.")}</h3>
      <table class="tight"><tr><th>Ground</th><th>Owner</th><th>Seats</th><th>Rent / match</th><th>Where</th><th>Fans</th><th></th></tr>${venues.map(v => `<tr>
        <td>${esc(v.stadium)}</td><td>${esc(v.name)}</td><td>${v.capacity.toLocaleString("en")}</td><td>${eur(v.rent)}</td><td class="muted">${v.where}${v.city ? " · " + esc(v.city) : ""}</td><td class="muted">${v.fans}% of fans follow</td>
        <td><button class="primary" data-venue="${esc(v.club)}">Ask and build</button></td></tr>`).join("")}</table><p id="st-ans"></p>`;
    $("#st-rent").scrollIntoView({ behavior: "smooth", block: "start" });
    view.querySelectorAll("[data-venue]").forEach(x => x.onclick = async () => {
      const r = await api("/api/stadium/expand", { seats: ST_SEL.seats, venue: x.dataset.venue });
      if (!r.ok) { $("#st-ans").innerHTML = `<span class="warnline">${esc(r.msg)}</span>`; x.disabled = true; return; }
      ST_SEL = null; await refresh(); viewStadium(r.msg);
    });
  });
}
