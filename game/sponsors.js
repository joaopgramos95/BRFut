// Logo stations reserve the same space for wide wordmarks, square marks and generated names.
function partnerMark(name, url) {
  if (!name) return '<span class="partner-mark vacant-mark" aria-hidden="true">+</span>';
  const initials = (name || "").trim().split(/\s+/).slice(0,2).map(w=>w[0]).join("").toUpperCase();
  const hue = [...(name || "")].reduce((n,c) => (n*31+c.codePointAt(0))%360,0);
  return `<span class="partner-mark" aria-hidden="true">${url
    ? `<img src="${esc(url)}" alt="" onerror="this.remove()">` : ""}
    <i style="--h:${hue}">${esc(initials)}</i></span>`;
}

const capFirst = s => s ? s[0].toUpperCase() + s.slice(1) : "";

async function viewSponsors() {
  const d = await api("/api/commercial");
  if (TAB !== "sponsors" || document.body.classList.contains("athome")) return;
  const c = S.club;
  const slots = Object.keys(d.labels), extraSlots = d.extra_slots || [];
  const usual = slots.filter(x => !extraSlots.includes(x)), M = d.merch;
  const active = d.contracts.filter(k => k.status === "active");
  const total = active.reduce((sum,k) => sum + k.annual, 0);
  const pct = value => Math.round(value * 100) + "%";
  const duration = k => `${k.start}${k.years > 1 ? "–" + (k.start+k.years-1) : ""}`;
  const details = k => `<div class="clauses">
    <div>Title bonus <b>${eur(k.title_bonus)}</b></div>
    <div>Continental bonus <b>${eur(k.continental_bonus)}</b></div>
    <div>Club exit fee <b>${pct(k.club_exit_fee)} of remaining value</b></div>
    <div>Partner exit fee <b>${pct(k.partner_exit_fee)} of remaining value</b></div>
    <div>Relegation <b>${k.relegation_cut == null ? "Partner may leave" : pct(k.relegation_cut) + " cut"}</b></div></div>`;
  // kit makers: tier from their reputation, which follows how the clubs they dress do
  const kitTag = k => k.kit_tier ? ` · <span class="kit-tier" title="Kit maker reputation ${k.kit_rep} of 100: it rises when the clubs it dresses win, and falls when they go down">Tier ${k.kit_tier} · reputation ${k.kit_rep}</span>` : "";
  const on = slot => active.find(k => k.slot === slot || k.also === slot);       // a front-and-back deal is on both
  const contract = slot => {
    const k = on(slot);
    if (!k) return `<button class="vacancy" data-open="${slot}"><b>${esc(d.labels[slot])}</b>Compare offers ↓</button>`;
    if (k.also === slot) return `<div class="deal same-deal">${partnerMark(k.partner,logoVersionUrl(c.kits.home,k.partner,k.logo_url))}
      <span><small>${esc(d.labels[slot])}</small><b>${esc(k.partner)}</b></span><small class="muted">In the same deal as the front</small></div>`;
    return `<details class="deal"><summary>${partnerMark(k.partner,logoVersionUrl(c.kits.home,k.partner,k.logo_url))}
      <span><small>${esc(k.also ? k.label : d.labels[slot])}</small><b>${esc(k.partner)}</b></span>
      <span class="deal-amount"><b>${eur(k.annual)}</b><small>${duration(k)} · ${k.years} season${k.years === 1 ? "" : "s"}${kitTag(k)}</small>${k.renewal == null ? "" : `<small class="renewal">Chance to renew: ${pct(k.renewal)}</small>`}</span>
      <span class="chevron" aria-hidden="true"></span></summary>
      ${details(k)}<div class="exit"><button class="danger" data-id="${esc(k.id)}" data-cost="${k.exit_cost}">Break contract · ${eur(k.exit_cost)}</button></div></details>`;
  };
  // Show each candidate on the selected strip without changing any saved kit or contract.
  function sample(o) {
    const opts = {...kitSponsors(c), width:90, shirtOnly:o.slot !== "shorts"};
    if (o.also) {                          // both sides of the shirt, next to each other
      const both = {...opts, width:66, sponsor:o.partner, sponsorLogo:o.logo_url, backName:o.partner, backLogo:o.logo_url};
      return `<span class="two-sides">${[false,true].map(rear => renderKit(c.kits[$("#studio-kit").value], {...both, back:rear})).join("")}</span>`;
    }
    const slots = {
      master:{ sponsor:o.partner, sponsorLogo:o.logo_url },
      back:{ back:true, backName:o.partner, backLogo:o.logo_url },
      sleeve:{ sleeveName:o.partner, sleeveLogo:o.logo_url },
      shorts:{ shortsName:o.partner, shortsLogo:o.logo_url },
      kit:{ supplierName:o.partner, supplier:o.logo_url }
    };
    if (extraSlots.includes(o.slot))       // an extra spot: on the back (nape, shorts back) or the whole kit (socks)
      return renderKit(c.kits[$("#studio-kit").value], {...opts, shirtOnly: !["socks", "shorts_back"].includes(o.slot),
        back: ["nape", "lowback", "shorts_back"].includes(o.slot), extras: {...opts.extras, [o.slot]: {name: o.partner, logo: o.logo_url}}});
    return renderKit(c.kits[$("#studio-kit").value], {...opts,...slots[o.slot]});
  }
  const offer = (o,i) => `<article class="card proposal">
    <div class="sample"><div>${partnerMark(o.partner,o.logo_url)}<b>${esc(o.partner)}</b>
      <small>${duration(o)} · ${o.years} season${o.years === 1 ? "" : "s"}${kitTag(o)}${o.local != null ? ` · <span class="intl-tag" title="a company from this country">Local · ${esc(o.sector)}${o.local ? ` · ${esc(o.local)}` : ""}</span>` : o.sector ? ` · <span class="intl-tag" title="international partner: ${esc(o.sector)}, from ${esc(o.partner_country)}">International · ${esc(o.sector)} · ${esc(o.partner_country)}</span>` : o.real_company ? " · Real company" : ""}</small></div>${sample(o)}</div>
    ${o.also ? `<p class="renews both-sides"><b>Front and back</b> <span>One deal for both sides of the shirt.</span></p>`
      : o.same_side ? `<p class="renews both-sides"><b>Already on the other side</b> <span>It wants the front and the back.</span></p>` : ""}
    ${o.renews ? `<p class="renews"><b>Wants to renew</b> <span>The last deal paid ${eur(o.renews)} a year.</span> <span>You are free to choose another offer.</span></p>` : ""}
    <div class="quote">${eur(o.annual)} <small>per year</small></div>${details(o)}
    <button class="primary" data-slot="${o.slot}" data-i="${i}">${o.renews ? "Renew with" : "Sign"} ${esc(o.partner)}</button></article>`;
  const free = slots.filter(slot => !on(slot));
  const again = slot => (d.offers[slot] || []).some(o => o.renews);      // the last partner wants another deal
  view.innerHTML = `<div class="page-title"><h1>Sponsors</h1><span>${esc(c.name)} · Exposure ${d.exposure}</span></div>
    <div class="commercial">
      <section class="kit-studio"><header><h2>Kit preview</h2>
        <select id="studio-kit" data-ctx="kit" aria-label="Preview kit">${Object.keys(c.kits).map(n=>`<option value="${esc(n)}">${esc(n[0].toUpperCase()+n.slice(1))}</option>`).join("")}</select></header>
        <div id="studio" data-ctx="kit"></div><footer><span>Annual income</span><strong>${eur(total)}</strong></footer></section>
      <section class="card contracts" data-ctx="kit"><header><h2>Current deals${hint("In a deal's last season you see the chance that the partner offers you another one. It follows the club's results in the last three seasons, the latest most, measured against its size and its own league: winning the Série C counts as success, ending mid-table in the Série A does not. Nothing renews by itself: the offer waits here at the start of the new season, next to the others, and you may sign a better one.")}</h2><span>${usual.filter(on).length} of ${usual.length} signed</span></header>
        ${usual.map(contract).join("")}
        ${extraSlots.length ? `<header class="extra-head"><h2>Extra spots</h2><span>${M.extras} of ${extraSlots.length} sold</span></header>
          <p class="muted small extra-note">${hint("Spots beyond the usual ones pay little, and a busy shirt sells less: one extra is fine, two cost 8% of shirt sales, three 13%, four or more 20–28%.")}${M.extras ? ` Now: <b>${M.clutter < 1 ? "−" + Math.round((1 - M.clutter) * 100) + "% shirt sales" : "no effect on shirt sales"}</b>.` : ""}</p>
          ${extraSlots.map(contract).join("")}` : ""}</section>
      ${M ? `<section class="card merch"><header><h2>Shirt sales${hint("A big name, a player whose renown is at least 1.5 times the club's exposure, sends sales up when he signs; the boost fades slowly, so selling him later does not bring sales down at once. Paid monthly, most in July–August and December.")}</h2><span>${eur(M.price)} a shirt · the club earns ${eur(M.margin)} on each</span></header>
        <div class="merch-price"><label for="shirt-price">Price of a shirt</label>
          <span class="merch-eur">€<input id="shirt-price" type="number" min="${M.cost}" max="${M.price_max}" step="1" value="${M.price}"></span>
          <button id="shirt-price-set">Set price</button>
          ${M.price !== M.usual_price ? `<button id="shirt-price-reset">Back to €${M.usual_price}</button>` : ""}
          <span class="muted small">Usual price €${M.usual_price} · making and licensing a shirt costs €${M.cost}, the lowest price${hint("Above the cost the price is yours. The club earns the price minus the cost on each shirt, and the price moves sales: dearer shirts sell fewer, cheaper ones more. 10% above the usual price sells about a third fewer shirts; 10% below, about half as many more. Shirts below the usual price please the fans: up to +3 trust a season at cost, about +2 halfway, earned month by month.")}</span></div>
        <div class="merch-grid">
          <div><small>This season so far</small>${M.started ? `<b>${M.units.toLocaleString("en-GB")}</b><span>shirts · ${eur(M.revenue)}</span>`
            : `<b>—</b><span>paid on the 1st of each month: the first on the 1st of next month</span>`}</div>
          <div><small>A full season at this pace</small><b>${M.season_units.toLocaleString("en-GB")}</b><span>shirts · ${eur(M.season_revenue)}</span></div>
        </div>
        <ul class="merch-why">
          <li>Exposure ${M.exposure}: the club's pull with fans</li>
          <li>Kit maker: ${M.maker >= 1 ? "+" : "−"}${Math.abs(Math.round((M.maker - 1) * 100))}% (its reach in the shops)</li>
          <li>Big-name hype: ${M.hype > 0 ? "+" + Math.round(M.hype * 100) + "%" : "none"}${M.big_names.length ? ` · ${M.big_names.map(b => esc(b.name)).join(", ")} keep${M.big_names.length === 1 ? "s" : ""} it up` : ""}</li>
          <li>Extra sponsor spots: ${M.clutter < 1 ? "−" + Math.round((1 - M.clutter) * 100) + "%" : "no effect"}</li>
          <li>Price ${eur(M.price)}: ${M.demand === 1 ? "the usual price" : (M.demand > 1 ? "+" : "−") + Math.abs(Math.round((M.demand - 1) * 100)) + "% shirts"}</li>
          ${M.fans_trust > 0 ? `<li>Cheaper than usual: the fans' trust +${M.fans_trust} a season</li>` : ""}
        </ul>
</section>` : ""}
    </div>
    ${free.length ? `<section class="opportunities">
      <div class="sector-search"><label for="sector-pick">Look for sponsors in</label>
        <select id="sector-pick">${(d.sectors || []).map(x => `<option value="${esc(x.sector)}" ${!x.companies && x.sector !== "local businesses" ? "disabled" : ""}${x.sector === d.offers_sector ? " selected" : ""}>${esc(capFirst(x.sector))} · ${x.companies ? x.companies + (x.sector === "music" ? (x.companies === 1 ? " band or artist" : " bands and artists") : x.companies === 1 ? " company" : " companies") : x.sector === "local businesses" ? "small local firms" : "none at your exposure"}</option>`).join("")}</select>
        <button id="sector-go">Get offers</button>
        <span class="muted small" id="sector-note"></span></div>
      <div class="archive-head" data-ctx="kit"><h2>Offers${d.offers_sector ? ` · ${esc(capFirst(d.offers_sector))}` : ""}</h2>
      ${free.map(k=>`<button data-free="${k}"${again(k) ? ' class="has-renewal"' : ""}>${esc(d.labels[k])}</button>`).join("")}</div>
      <div class="proposal-grid"></div>
      <div class="new-round"><button id="newoffers">Ask for new offers</button>
      <span class="muted small">${d.asks ? `Requests this season · ${d.asks}. ` : ""}Each new round brings weaker offers.</span></div></section>`
      : '<p class="muted full-slots">All slots are filled. Open a deal to see bonuses and exit terms.</p>'}`;
  const draw = () => {
    const back = on("back");
    const opts = {...kitSponsors(c), backName:back?.partner, backLogo:back?.logo_url, width:196};
    const kit = c.kits[$("#studio-kit").value];
    $("#studio").innerHTML = [false,true].map(rear =>
      `<figure>${renderKit(kit,{...opts,back:rear})}<figcaption>${rear ? "Back" : "Front"}</figcaption></figure>`).join("");
  };
  $("#studio-kit").value = "home";
  $("#studio-kit").onchange = () => {
    draw();
    const selected = view.querySelector('[data-free][aria-pressed="true"]');
    if (selected) compare(selected.dataset.free);
  };
  draw();
  const request = (action, body) => busy("Updating deals…", async () => {
    const r = await api("/api/commercial/" + action,body);
    if (r.ok === false) throw new Error(r.msg);
    await refresh();
  });
  const setPrice = price => busy("Setting the price…", async () => {
    const r = await api("/api/commercial/price", {price});
    if (r.ok === false) throw new Error(r.msg);
    await refresh();
  });
  if ($("#shirt-price-set")) {
    $("#shirt-price-set").onclick = () => setPrice(+$("#shirt-price").value);
    $("#shirt-price").onkeydown = e => { if (e.key === "Enter") setPrice(+e.target.value); };
  }
  if ($("#shirt-price-reset")) $("#shirt-price-reset").onclick = () => setPrice(null);
  view.querySelectorAll(".exit button").forEach(b => b.onclick = () => {
    if (confirm(`Break this contract? The exit fee is ${eur(+b.dataset.cost)}.`))
      request("break", {id:b.dataset.id});
  });
  function compare(slot) {
    view.querySelectorAll("[data-free]").forEach(b => b.setAttribute("aria-pressed", b.dataset.free === slot));
    const warn = extraSlots.includes(slot) && M ? `<p class="extra-warn ${M.next_clutter < M.clutter ? "bad" : ""}">${M.next_clutter < M.clutter
        ? `Selling this spot makes it ${M.extras + 1} extra spots: shirt sales −${Math.round((1 - M.next_clutter) * 100)}% in all, about ${eur(M.next_cost)} less a season.`
        : "One extra spot does not hurt shirt sales."}</p>` : "";
    $(".proposal-grid").innerHTML = warn + (d.offers[slot]?.map(offer).join("") || '<p class="muted">No offers for this slot yet.</p>');
    view.querySelectorAll(".proposal button").forEach(b => b.onclick = () =>
      request("accept", {slot, index:+b.dataset.i}));
  }
  if (free.length) {
    compare(free.find(again) || free[0]);
    view.querySelectorAll("[data-free]").forEach(b => b.onclick = () => compare(b.dataset.free));
    view.querySelectorAll("[data-open]").forEach(b => b.onclick = () => {
      compare(b.dataset.open);
      $(".opportunities").scrollIntoView({block:"nearest"});
    });
    $("#newoffers").onclick = () => request("refresh",{});
    // looking for sponsors by category: every free sponsor spot gets offers from that sector (the kit is left alone);
    // the first search of a category each season brings full offers, every repeat a weaker round
    const pick = $("#sector-pick"), note = () => {
      const n = (d.sector_asks || {})[pick.value] || 0;
      $("#sector-note").textContent = n ? `Searched ${n === 1 ? "once" : n + " times"} this season: the next offers are weaker.`
        : pick.value === "local businesses" ? "Offers for every free spot from the country's own businesses."
        : "Offers for every free spot from this category.";
    };
    if (!d.offers_sector) pick.value = (d.sectors || []).find(x => x.companies)?.sector || pick.value;
    pick.onchange = note; note();
    $("#sector-go").onclick = () => request("search", {sector: pick.value});
  }
}
