// The leagues' and cups' logos (fm/leaguelogos.py; LEAGUE_LOGOS comes from /league-logos.js). leagueLogo(id) is the picture, or "" for a competition without one; size "big"
// is the one at the head of a page. A logo in dark ink stands on a light plate.
const leagueLogo = (id, size) => {
  const own = String(id || "").split("#")[0].replace(/-(?:19|20)\d\d$/, ""), from = own.replace(/^(?:U20-CUP-|U20-|PO-)/, "");   // as leaguelogos.candidates
  const women = typeof S !== "undefined" && S && S.women === "all";
  const key = [...(women ? ["W!" + own, "W!" + from] : []), own, from].find(k => Object.hasOwn(LEAGUE_LOGOS, k)), plate = LEAGUE_LOGOS[key];
  return plate == null ? "" : `<img class="lg-logo${size ? " " + size : ""}${plate ? " plate" : ""}" src="/league/${LEAGUE_FILES[key]}" alt="">`;
};
