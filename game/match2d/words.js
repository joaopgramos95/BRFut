// What is said under the pitch, one line for a cue of the film (movement.js), in the three languages. Penalties and
// Freestyle's shootouts are told with kicks.js. {T} a club, {P} the player of the cue, {S} who shot, {G} the keeper,
// {TO} who gets the pass, {ON} who is fouled, {OUT} who goes off. No articles before clubs and nothing that tells he from she.
(() => {
const SAY = {
  en: {
    kickoff: ["{T} kick off."], onball: ["{P} on the ball.", "{P} looks up.", "{T} build patiently.", "{P} keeps it moving."],
    run: ["{P} runs at the defence…", "{P} carries it forward…", "{P} has space ahead…"],
    through: ["{P} finds {TO}…", "{P} plays in {TO}…", "Good ball from {P} to {TO}…"],
    cross: ["{P} crosses…", "{P} swings it in…"], across: ["{P} plays it across goal…"],
    corner: ["Corner to {T}. {P} will take it."], freekick: ["Free kick to {T}. {P} stands over it."],
    penalty: ["PENALTY to {T}! {P} is brought down."], given: ["PENALTY to {T}!"],
    shoot: ["{P} shoots…", "{P} strikes it…"], head: ["{P} heads it…"],
    save: ["Saved by {G}!", "{G} keeps it out!", "Good stop by {G}."],
    wide: ["{S} puts it wide.", "Wide from {S}."], over: ["{S} sends it over the bar.", "Over the bar from {S}."],
    post: ["{S} hits the post!", "Off the woodwork from {S}!"], block: ["{S}'s shot is blocked.", "Blocked by {P}."],
    claimed: ["{P} comes out and claims it."], cleared: ["{P} heads it clear."],
    foul: ["Foul by {P} on {ON}.", "{P} brings down {ON}."],
    yellow: ["Yellow card for {P}."], second: ["A second yellow for {P}…"], third: ["A third yellow for {P}…"], blue: ["Blue card for {P}: ten minutes off."],
    yellowMore: ["A yellow for {P}, after the blue…"], blueMore: ["A blue for {P}, already on a card…"], back: ["{P} is on: {T} are complete again."], red: ["RED CARD for {P}!"],
    injury: ["{P} is down and needs treatment."], noSub: ["{P} goes off. {T} have nobody to send on."], sub: ["{T}: {P} on for {OUT}."],
    net: ["The ball is in the net! Does it count?"], varcheck: ["The video referee is looking at it…"],
    pengiven: ["Penalty to {T}… but the video referee is looking at it."], penoff: ["VAR: no penalty."],
    offside: ["NO GOAL! Offside."], nofoul: ["NO GOAL! There was a foul before it."], handball: ["NO GOAL! Handball."],
    shownRed: ["The referee shows {P} the red card…"], shownYellow: ["Yellow card for {P}…"],
    appeal: ["{T} want a penalty! The referee waves play on."],
    challenge: ["{T} challenge the decision! The referee goes to the screen…"], won: ["The decision is overturned!"], lost: ["The decision stands."],
    half: ["Half time."], full: ["Full time."], extra: ["Still level: extra time."], etHalf: ["Half time in extra time."],
    goal: "GOAL! {P} scores for {T}!", fk: "GOAL! {P} scores for {T}, straight from the free kick!", fromcorner: "GOAL! {P} scores for {T} from the corner!",
    og: "GOAL for {T}! An own goal by {P}.", late: "The goal counts! {P} scores for {T}.", assist: " Assist: {A}.", double: " It counts double!", rebound: "GOAL! {P} scores from the rebound for {T}!",
    b: { goal: "GOAL!", og: "own goal", red: "Red card", blue: "Blue card", half: "Half time", full: "Full time", extra: "Extra time", var: "VAR", nogoal: "No goal", penalty: "Penalty!", challenge: "Challenge", won: "Overturned", lost: "Decision stands" },
  },
  pt: {
    kickoff: ["Saída de bola: {T}."], onball: ["{P} com a bola.", "{P} levanta a cabeça.", "{T} troca passes com calma.", "{P} toca a bola."],
    run: ["{P} parte para cima da defesa…", "{P} conduz para a frente…", "{P} tem espaço pela frente…"],
    through: ["{P} acha {TO}…", "{P} enfia para {TO}…", "Bom passe de {P} para {TO}…"],
    cross: ["{P} cruza…", "{P} manda para a área…"], across: ["{P} rola para o meio da área…"],
    corner: ["Escanteio, {T}. {P} vai bater."], freekick: ["Falta para cobrar, {T}. {P} na bola."],
    penalty: ["PÊNALTI, {T}! Derrubaram {P}."], given: ["PÊNALTI, {T}!"],
    shoot: ["{P} chuta…", "{P} bate para o gol…"], head: ["{P} cabeceia…"],
    save: ["Defende {G}!", "{G} salva!", "Boa defesa de {G}."],
    wide: ["{S} manda para fora.", "Para fora, {S}."], over: ["{S} manda por cima.", "Por cima do gol, {S}."],
    post: ["{S} acerta a trave!", "Na trave! {S}!"], block: ["O chute de {S} é travado.", "{P} trava o chute."],
    claimed: ["{P} sai do gol e fica com a bola."], cleared: ["{P} afasta de cabeça."],
    foul: ["Falta de {P} em {ON}.", "{P} derruba {ON}."],
    yellow: ["Cartão amarelo para {P}."], second: ["Segundo amarelo para {P}…"], third: ["Terceiro amarelo para {P}…"], blue: ["Cartão azul para {P}: dez minutos fora."],
    yellowMore: ["Amarelo para {P}, depois do azul…"], blueMore: ["Azul para {P}, que já tinha cartão…"], back: ["Entra {P}: {T} volta a jogar com todos."], red: ["CARTÃO VERMELHO para {P}!"],
    injury: ["{P} sente e pede atendimento."], noSub: ["{P} sai. {T} não tem ninguém para colocar."], sub: ["{T}: entra {P}, sai {OUT}."],
    net: ["A bola está na rede! Vale?"], varcheck: ["O VAR está revisando o lance…"],
    pengiven: ["Pênalti, {T}… mas o VAR está revisando."], penoff: ["VAR: não foi pênalti."],
    offside: ["NÃO VALEU! Impedimento."], nofoul: ["NÃO VALEU! Houve falta no lance."], handball: ["NÃO VALEU! Toque de mão."],
    shownRed: ["O juiz mostra o vermelho para {P}…"], shownYellow: ["Amarelo para {P}…"],
    appeal: ["{T} pede pênalti! O juiz manda seguir."],
    challenge: ["{T} desafia a decisão! O juiz vai à tela…"], won: ["Decisão anulada!"], lost: ["A decisão está mantida."],
    half: ["Intervalo."], full: ["Fim de jogo."], extra: ["Tudo igual: prorrogação."], etHalf: ["Intervalo da prorrogação."],
    goal: "GOL! {P} marca, {T}!", fk: "GOL! {P} marca direto da falta, {T}!", fromcorner: "GOL! {P} marca no escanteio, {T}!",
    og: "GOL, {T}! {P} marca contra.", late: "O gol valeu! {P} marca, {T}.", assist: " Assistência: {A}.", double: " Vale por dois!", rebound: "GOL! {P} marca no rebote, {T}!",
    b: { goal: "GOL!", og: "gol contra", red: "Cartão vermelho", blue: "Cartão azul", half: "Intervalo", full: "Fim de jogo", extra: "Prorrogação", var: "VAR", nogoal: "Gol anulado", penalty: "Pênalti!", challenge: "Desafio", won: "Decisão anulada", lost: "Decisão mantida" },
  },
  es: {
    kickoff: ["Saca {T}."], onball: ["{P} con el balón.", "{P} levanta la cabeza.", "{T} toca con calma.", "{P} mueve el balón."],
    run: ["{P} encara a la defensa…", "{P} conduce hacia delante…", "{P} tiene espacio por delante…"],
    through: ["{P} encuentra a {TO}…", "{P} filtra para {TO}…", "Buen pase de {P} a {TO}…"],
    cross: ["{P} centra…", "{P} la pone en el área…"], across: ["{P} la pone al corazón del área…"],
    corner: ["Córner, {T}. Lo lanza {P}."], freekick: ["Tiro libre, {T}. {P} ante el balón."],
    penalty: ["¡PENALTI, {T}! Derriban a {P}."], given: ["¡PENALTI, {T}!"],
    shoot: ["{P} dispara…", "{P} le pega…"], head: ["{P} cabecea…"],
    save: ["¡Para {G}!", "¡{G} la saca!", "Buena parada de {G}."],
    wide: ["{S} la manda fuera.", "Fuera el tiro de {S}."], over: ["{S} la manda por encima.", "Por encima del larguero, {S}."],
    post: ["¡{S} da en el palo!", "¡Al palo el tiro de {S}!"], block: ["Bloquean el tiro de {S}.", "{P} bloquea el disparo."],
    claimed: ["{P} sale y atrapa el balón."], cleared: ["{P} despeja de cabeza."],
    foul: ["Falta de {P} sobre {ON}.", "{P} derriba a {ON}."],
    yellow: ["Tarjeta amarilla para {P}."], second: ["Segunda amarilla para {P}…"], third: ["Tercera amarilla para {P}…"], blue: ["Tarjeta azul para {P}: diez minutos fuera."],
    yellowMore: ["Amarilla para {P}, después de la azul…"], blueMore: ["Azul para {P}, que ya tenía tarjeta…"], back: ["Entra {P}: {T} vuelve a estar al completo."], red: ["¡TARJETA ROJA para {P}!"],
    injury: ["{P} pide asistencia en el césped."], noSub: ["{P} se retira. {T} no tiene a nadie para entrar."], sub: ["{T}: entra {P}, sale {OUT}."],
    net: ["¡El balón está dentro! ¿Vale?"], varcheck: ["El VAR está revisando la jugada…"],
    pengiven: ["Penalti, {T}… pero el VAR lo está revisando."], penoff: ["VAR: no hay penalti."],
    offside: ["¡NO VALE! Fuera de juego."], nofoul: ["¡NO VALE! Hubo falta en la jugada."], handball: ["¡NO VALE! Mano."],
    shownRed: ["El árbitro le muestra la roja a {P}…"], shownYellow: ["Amarilla para {P}…"],
    appeal: ["¡{T} pide penalti! El árbitro deja seguir."],
    challenge: ["¡{T} desafía la decisión! El árbitro va a la pantalla…"], won: ["¡Decisión anulada!"], lost: ["La decisión se mantiene."],
    half: ["Descanso."], full: ["Final del partido."], extra: ["Sigue el empate: prórroga."], etHalf: ["Descanso de la prórroga."],
    goal: "¡GOL! ¡Marca {P}, {T}!", fk: "¡GOL! ¡Marca {P} de tiro libre, {T}!", fromcorner: "¡GOL! ¡Marca {P} en el córner, {T}!",
    og: "¡GOL, {T}! {P} marca en propia puerta.", late: "¡El gol vale! Marca {P}, {T}.", assist: " Asistencia: {A}.", double: " ¡Vale doble!", rebound: "¡GOL! ¡Marca {P} en el rechace, {T}!",
    b: { goal: "¡GOL!", og: "en propia puerta", red: "Tarjeta roja", blue: "Tarjeta azul", half: "Descanso", full: "Final", extra: "Prórroga", var: "VAR", nogoal: "Gol anulado", penalty: "¡Penalti!", challenge: "Desafío", won: "Decisión anulada", lost: "Decisión mantenida" },
  },
};
const any = (l, k) => l[(k * 7 + 3) % l.length];               // fixed by the cue's number: the same words whenever it is read
// c: the cue, k: its number, teams: the two names, info: the players by number, keeper: a function side -> name
function line(c, k, teams, info, keeper) {
  const D = SAY[I18N.lang], n = i => i >= 0 && info[i] ? info[i].short : "", T = teams[c.side];
  const put = s => s.replaceAll("{TO}", n(c.to)).replaceAll("{T}", T).replaceAll("{P}", n(c.p)).replaceAll("{S}", n(c.by))
    .replaceAll("{G}", n(c.p)).replaceAll("{ON}", n(c.on)).replaceAll("{OUT}", n(c.out)).replaceAll("{A}", n(c.assist));
  const kick = l => {                                          // a penalty or a shootout: kicks.js, with who is who
    const who = info[c.by ?? c.p], g = keeper(1 - c.side);
    const s = kickHer(any(l, k), I18N.her(who.name), I18N.her(g)).replaceAll("{n}", who.short).replaceAll("{k}", g);
    return s.replace(/^([^\p{L}]*)(\p{L})/u, (m, a, b) => a + b.toUpperCase());
  };
  const { PEN_TXT, SO_TXT } = KICKS[I18N.lang];
  if (c.t === "penready") return kick(PEN_TXT.start);
  if (c.t === "soready") return kick(SO_TXT.start);
  if (c.t === "sorun") return kick(SO_TXT.run);
  if (c.t === "somiss") return kick(SO_TXT[`${c.way}_${c.end}`] || SO_TXT.run_time);
  if ((c.pen || c.so) && ["goal", "save", "wide", "post"].includes(c.t)) {
    const how = { goal: "goal", save: "saved", wide: c.over ? "over" : "wide", post: "post" }[c.t];
    return c.so ? kick(SO_TXT[`${c.way}_${how}`] || SO_TXT[how] || PEN_TXT[how]) : kick(PEN_TXT[how]);
  }
  if (c.t === "shoot" && c.src === "pen") return kick(PEN_TXT.run);
  if (c.t === "shoot" && c.src === "so") return "";
  if (c.t === "goal") return put(D[c.og ? "og" : c.late ? "late" : c.src === "fk" ? "fk" : c.src === "corner" ? "fromcorner" : c.src === "rebound" ? "rebound" : "goal"] + (c.assist >= 0 ? D.assist : "") + (c.worth > 1 ? D.double : ""));
  const key = c.t === "shoot" && c.head ? "head" : c.t === "wide" && c.over ? "over" : c.t === "yellow" && c.second ? (c.second === "yellow" ? "yellowMore" : c.second === "third" ? "third" : "second") : c.t === "blue" && c.second ? "blueMore" :
    c.t === "penalty" && c.quiet ? "given" : c.t === "var" ? "varcheck" : c.t === "verdict" ? (c.won ? "won" : "lost") :
    c.t === "shown" ? (c.card === "red" ? "shownRed" : "shownYellow") : c.t === "nogoal" ? { offside: "offside", foul: "nofoul" }[c.why] || "handball" : c.t;
  const l = D[key];
  return Array.isArray(l) ? put(any(l, k)) : "";
}
const banner = k => SAY[I18N.lang].b[k];
Object.assign(M2D, { line, banner, SAY });
})();
