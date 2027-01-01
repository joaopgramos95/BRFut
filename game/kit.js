// Kit drawing: renderKit(kit, opts) -> SVG string.
const PATTERN_LABEL = { sash: "sash (narrow, from the left)", diagonal: "diagonal band (Vasco)", diagonals: "diagonal stripes" };
const patternOption = (p, cur) => `<option value="${p}" ${p === cur ? "selected" : ""}>${PATTERN_LABEL[p] || p}</option>`;
// kit = {shirt, shirt2, pattern, sleeves, sleeve_l, shorts, socks, socks2 (hoops), trim, number, crest_on, emblem,
//        design: {type: plain|h|v|sash, runs: [[from, colour]...], box: [x0, y0, x1, y1], sash, x0, x1, width}}
// The proportions follow the kit drawings of colours-of-football.com (a 159 x 215 frame: the shirt on top, the
// shorts under it, a pair of socks beside the shorts); the paths are our own, symmetric about the shirt's centre.
// design (read from the real kit, scripts/cof_kits.py) draws the shirt body as horizontal or vertical colour runs, or
// a sash, in the torso box it was measured in; without it the game's own pattern is drawn.
// opts: {crest: url, supplier: url, supplierName: text, sponsor: text, sponsorLogo: url, sleeveLogo: url, shortsLogo: url, width}
// kit.logo_colors: {supplier, sponsor, sleeve, shorts, back}: the colour of each single-colour logo (see logoPrint)
// kit.logo_pos: {slot: {dx, dy, s}}: a print moved from its usual place (in the drawing's units) and resized
// kit.logo_versions: {company: 1, 2...}: which logo the kit wears of a company with several (its url has n=how many)
const KIT_SHAPES = {
  la: "M38,7 C31,9 24,12 19,16 L1,35 L16,58 L31,50 C31,34 33,19 38,7 Z",
  ra: "M108,7 C115,9 122,12 127,16 L145,35 L130,58 L115,50 C115,34 113,19 108,7 Z",
  body: "M59,2 L38,7 C33,19 31,34 31,50 L32,56 L33,123 C50,131 62,135 73,135 C84,135 96,131 113,123 L114,56 L115,50 C115,34 113,19 108,7 L87,2 C83,8 78,11 73,12 C68,11 63,8 59,2 Z",
  shorts: "M42,135 C55,136 62,138 74.5,138 C87,138 94,136 107,135 L108,140 C116,152 124,175 128,196 L128,201 L124,205 L99,211 L82,213 L78,203 L74.5,194 L71,203 L67,213 L50,211 L25,205 L21,201 L21,196 C25,175 33,152 41,140 Z",
  sockb: "M144,66 L157,68 L155,84 L153,110 L151,126 L151,139 L154,148 L157,157 L157,165 Q155,171 149,170 L147,168 L146,140 L145,100 Z",
  sockf: "M136,67 L145,66 L145,100 L146,140 L147,169 Q146,172 141,172 L138,171 Q135,169 134,166 L130,151 L123,140 L127,130 L127,106 L131,85 L135,70 Z",
};
const KIT_NECK = "M59,2 C64,4 82,4 87,2 C83,8 78,11 73,12 C68,11 63,8 59,2 Z";
const KIT_NECKLINE = "M59,2 C63,8 68,11 73,12 C78,11 83,8 87,2";
function kitPattern(k, id) {
  const c = k.shirt2 || "#000";
  switch (k.pattern) {
    case "stripes": return `<pattern id="${id}p" width="10.5" height="10" patternUnits="userSpaceOnUse" x="36"><rect x="5.25" width="5.25" height="10" fill="${c}"/></pattern><rect width="159" height="140" fill="url(#${id}p)"/>`;
    case "pinstripes": return `<pattern id="${id}p" width="6" height="10" patternUnits="userSpaceOnUse" x="34"><rect width="1.1" height="10" fill="${c}"/></pattern><rect width="159" height="140" fill="url(#${id}p)"/>`;
    case "hoops": return `<pattern id="${id}p" width="10" height="22" patternUnits="userSpaceOnUse" y="16"><rect width="10" height="11" fill="${c}"/></pattern><rect width="159" height="140" fill="url(#${id}p)"/>`;
    case "halves": return `<rect x="73" y="0" width="50" height="140" fill="${c}"/>`;
    case "sash": return `<path d="M40,0 L62,0 L118,110 L118,140 L96,140 L30,10 Z" fill="${c}"/>`;
    case "diagonal": return `<path d="M98.4,-6 L120.4,-6 L42,142 L20,142 Z" fill="${c}"/>`;
    case "diagonals": return `<pattern id="${id}p" width="12" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(28)"><rect x="6" width="6" height="10" fill="${c}"/></pattern><rect x="-20" y="-20" width="200" height="180" fill="url(#${id}p)"/>`;
    case "chevron": return `<path d="M30,24 L73,58 L116,24 L116,40 L73,74 L30,40 Z" fill="${c}"/>`;
    case "quarters": return `<rect x="73" y="0" width="50" height="62" fill="${c}"/><rect x="25" y="62" width="48" height="80" fill="${c}"/>`;
    case "sides": return `<rect x="30" y="40" width="7" height="100" fill="${c}"/><rect x="109" y="40" width="7" height="100" fill="${c}"/>`;
    default: return "";
  }
}
// hooped socks: four bands of the second colour round both socks, the one behind a little darker
function kitHoops(col, id) {
  const S = KIT_SHAPES, band = (x, w, c) => [82, 98, 114, 130].map(y => `<rect x="${x}" y="${y}" width="${w}" height="8" fill="${c}"/>`).join("");
  return `<clipPath id="${id}sb"><path d="${S.sockb}"/></clipPath><clipPath id="${id}sf"><path d="${S.sockf}"/></clipPath>
  <g clip-path="url(#${id}sb)">${band(143, 16, shade(col, -0.12))}</g><g clip-path="url(#${id}sf)">${band(120, 30, col)}</g>`;
}
function kitDesign(d) {                                   // the real kit's body, in the frame it was measured in
  const [x0, y0, x1, y1] = d.box || [36, 23, 110, 125];
  const w = x1 - x0, h = y1 - y0;
  if (d.type === "h" || d.type === "v") {
    const r = d.runs;
    return r.map(([a, col], i) => {
      const s = i ? a : -1, e = i + 1 < r.length ? r[i + 1][0] : 2;
      return d.type === "h"
        ? `<rect x="0" y="${(y0 + s * h).toFixed(1)}" width="159" height="${((e - s) * h + 0.4).toFixed(1)}" fill="${col}"/>`
        : `<rect x="${(x0 + s * w).toFixed(1)}" y="0" width="${((e - s) * w + 0.4).toFixed(1)}" height="140" fill="${col}"/>`;
    }).join("");
  }
  if (d.type === "sash") {
    const ct = x0 + d.x0 * w, cb = x0 + d.x1 * w, s = (cb - ct) / h, hw = d.width * w / 2;
    const at = y => ct + s * (y - y0);
    return `<rect width="159" height="140" fill="${d.colour}"/><path d="M${at(-6) - hw},-6 L${at(-6) + hw},-6 L${at(142) + hw},142 L${at(142) - hw},142 Z" fill="${d.sash}"/>`;
  }
  return d.colour ? `<rect width="159" height="140" fill="${d.colour}"/>` : "";
}
// A club's own chest emblem, worn where its crest is not (fm/kits.NO_CREST): moved, resized and recoloured in the kit
// editor like a print (slot "emblem" of logo_pos and logo_colors).
const EMBLEMS = { cross: { label: "Cruz de Malta", colour: "#d71920" }, crf: { label: "CRF monogram", colour: "#ffffff", onLight: "#111111" } };
// the outline of Flamengo's CRF (potrace of the club's mark; units of a 1800 x 1800 picture, y up)
const CRF_PATH = "M5055 16738 c7 -21 185 -494 225 -598 10 -25 31 -81 48 -125 16 -44 46 -123 67 -175 53 -139 63 -166 79 -207 8 -21 22 -58 31 -83 9 -25 23 -61 30 -80 14 -36 96 -249 120 -310 8 -19 31 -79 52 -134 20 -54 43 -100 49 -103 7 -2 66 13 131 35 544 183 1029 287 1648 352 869 92 1877 -29 2595 -312 142 -56 175 -71 295 -129 1113 -543 1785 -1483 1979 -2769 51 -337 62 -861 26 -1190 -26 -244 -39 -317 -100 -590 -111 -497 -440 -1129 -761 -1465 -45 -47 -48 -62 -16 -70 12 -3 277 -4 589 -3 l567 3 52 50 c376 365 749 994 1025 1728 30 81 45 119 58 155 18 47 39 105 60 160 9 23 22 59 30 80 242 637 410 855 696 903 101 17 103 18 76 87 -165 417 -408 923 -667 1389 -356 639 -861 1273 -1359 1705 -629 545 -1387 932 -2257 1152 -346 87 -783 162 -1173 200 -374 37 -437 39 -1580 46 -767 5 -1190 11 -1260 18 -352 39 -506 65 -765 127 -112 27 -431 123 -515 154 -71 27 -83 27 -75 -1z M7860 15001 c-284 -12 -572 -45 -935 -107 -137 -23 -423 -86 -550 -121 -90 -24 -354 -102 -400 -118 -332 -115 -517 -191 -790 -325 -998 -493 -1877 -1264 -2558 -2246 -229 -329 -424 -686 -816 -1494 -247 -510 -436 -759 -660 -875 -49 -25 -159 -55 -203 -55 -20 0 -38 -5 -40 -12 -4 -11 33 -165 82 -343 12 -44 25 -89 27 -100 28 -112 173 -554 228 -695 7 -19 26 -66 40 -105 133 -347 407 -920 548 -1142 15 -24 27 -45 27 -48 0 -5 68 -118 105 -175 12 -19 62 -96 111 -170 611 -937 1459 -1731 2364 -2214 194 -104 560 -274 660 -306 14 -5 50 -18 80 -30 1009 -395 2280 -491 3400 -255 317 67 750 186 788 217 9 8 12 135 12 574 0 641 9 585 -87 543 -273 -119 -679 -235 -983 -283 -205 -32 -252 -38 -440 -51 -1082 -80 -2133 209 -2925 804 -583 437 -1025 1005 -1317 1690 -85 201 -173 465 -222 671 -109 462 -140 746 -133 1235 4 327 9 392 43 625 97 658 321 1259 662 1780 430 657 1014 1121 1697 1348 108 36 150 48 280 81 88 22 279 51 445 67 1005 98 1840 -384 2200 -1269 13 -31 29 -56 34 -54 36 10 149 362 181 562 4 22 13 74 20 115 56 311 70 501 70 960 0 408 -10 577 -46 800 -41 254 -98 458 -138 491 -33 27 -523 44 -861 30z M16883 14438 c-208 -324 -533 -549 -933 -644 -290 -68 -380 -75 -1132 -81 -706 -5 -686 -4 -645 -52 13 -15 153 -246 194 -321 11 -19 48 -87 83 -150 35 -63 125 -236 200 -385 l137 -269 129 -17 c148 -20 199 -34 305 -88 384 -192 596 -605 588 -1140 -3 -148 -1 -195 9 -199 14 -4 149 75 267 156 290 201 568 516 695 787 13 28 28 57 35 65 19 24 100 225 133 330 65 207 100 374 138 657 19 141 16 593 -5 743 -33 229 -62 382 -100 521 -40 147 -52 158 -98 87z M9136 14042 c-3 -5 24 -85 60 -178 74 -191 91 -238 104 -274 5 -14 17 -47 28 -75 11 -27 45 -117 77 -200 32 -82 66 -172 77 -200 11 -27 23 -61 28 -75 9 -26 11 -32 109 -285 35 -88 67 -176 72 -195 5 -20 9 -904 9 -2050 0 -1108 4 -2020 8 -2026 4 -7 50 -28 102 -49 162 -62 380 -166 495 -235 28 -16 57 -33 65 -37 8 -4 26 -14 40 -24 14 -9 61 -40 105 -69 203 -133 414 -310 703 -588 107 -103 201 -190 211 -194 9 -4 398 -7 864 -7 896 -1 970 -4 1137 -47 535 -139 812 -559 811 -1231 0 -84 4 -155 9 -158 18 -11 155 72 311 187 334 246 603 592 749 958 12 30 26 66 32 80 207 506 226 1296 47 1911 -26 90 -36 91 -111 7 -269 -302 -622 -466 -1098 -508 -87 -8 -563 -10 -1555 -8 l-1430 3 -3 2014 c-1 1480 1 2017 9 2027 9 11 84 14 395 14 269 0 385 3 390 11 7 12 1 36 -58 214 -106 317 -272 662 -435 901 l-34 51 -332 6 c-506 10 -798 37 -1162 108 -223 44 -392 90 -666 181 -158 52 -156 52 -163 40z M6300 13031 c-74 -10 -162 -24 -195 -31 -128 -26 -271 -62 -282 -72 -10 -8 -13 -741 -13 -3602 0 -2858 3 -3596 13 -3609 35 -48 557 -212 862 -271 250 -48 578 -84 601 -65 12 10 14 156 14 980 0 950 0 968 20 979 32 17 585 -12 855 -44 538 -65 940 -193 1375 -434 328 -183 732 -550 1096 -997 260 -319 571 -765 1062 -1525 313 -485 773 -1172 959 -1433 492 -693 949 -1208 1318 -1486 83 -63 108 -64 262 -10 647 225 1447 914 1803 1554 42 75 150 292 150 302 0 3 13 40 30 82 76 197 150 537 120 556 -6 4 -52 -20 -103 -53 -145 -93 -210 -130 -325 -187 -94 -46 -131 -63 -242 -107 -439 -175 -965 -176 -1380 -3 -498 208 -811 521 -1555 1560 -270 377 -346 481 -528 725 -105 140 -234 309 -286 374 -53 65 -107 133 -121 150 -302 380 -802 894 -1175 1207 -398 335 -859 577 -1405 738 -187 55 -193 57 -417 106 -160 34 -368 67 -563 89 -282 32 -373 38 -635 43 -148 3 -280 9 -292 14 l-23 8 -2 2192 -3 2192 -40 14 c-209 72 -664 103 -955 64z M9705 6318 c-3 -13 -6 -689 -8 -1503 -4 -1600 -2 -1540 -57 -1811 -94 -463 -275 -804 -547 -1027 -43 -35 -73 -67 -71 -76 4 -20 118 -116 221 -184 333 -223 780 -363 1397 -439 140 -17 688 -17 835 0 339 40 715 118 715 150 0 4 -28 28 -62 52 -411 288 -700 717 -831 1235 -9 33 -20 78 -26 101 -63 239 -81 498 -81 1155 l0 577 -113 168 c-522 780 -919 1266 -1288 1577 -63 53 -76 57 -84 25z M5816 3765 c-3 -9 -6 -56 -6 -103 0 -121 -26 -458 -44 -572 -48 -301 -111 -496 -237 -730 -63 -116 -208 -283 -352 -407 -57 -49 -57 -51 28 -124 614 -523 1934 -719 2992 -444 52 14 97 25 99 25 15 0 -1 33 -23 47 -201 126 -429 350 -568 558 -244 365 -363 773 -396 1355 -7 126 -17 220 -23 226 -7 7 -111 16 -276 23 -351 17 -719 64 -1020 131 -148 33 -166 35 -174 15z";
function emblemShape(name, col) {                         // the emblem centred on (0, 0), about 13 units across
  if (name === "cross") {                                 // a cross pattée (Vasco's Cruz de Malta)
    const a = 6.5, b = 1.6;
    return `<path fill="${col}" d="M${-b},${-b} L${-a * 0.55},${-a} L${a * 0.55},${-a} L${b},${-b} L${a},${-a * 0.55} L${a},${a * 0.55} L${b},${b} L${a * 0.55},${a} L${-a * 0.55},${a} L${-b},${b} L${-a},${a * 0.55} L${-a},${-a * 0.55} Z"/>`;
  }
  if (name === "crf") {                                   // Flamengo's CRF monogram, traced from the club's own mark
    return `<g transform="scale(${(14 / 1620).toFixed(6)}) translate(-900,-898.5)"><path fill="${col}" transform="translate(0,1800) scale(.1,-.1)" d="${CRF_PATH}"/></g>`;
  }
  return "";
}
// the chosen colour, else the emblem's own (on a light shirt, its dark version when it has one)
const emblemColour = k => { const e = EMBLEMS[k.emblem] || {};
  return (k.logo_colors && k.logo_colors.emblem) || (e.onLight && isLight(k.shirt || "#ffffff") ? e.onLight : e.colour) || "#ffffff"; };
function kitEmblem(k, d) {
  const name = k.emblem;
  if (!EMBLEMS[name]) return "";
  let cx = 93, cy = 27;                                   // where the crest would be; the cross sits on the sash
  if (name === "cross" && d && d.type === "sash") { const [x0, y0, x1, y1] = d.box; cx = x0 + (d.x0 + (d.x1 - d.x0) * (cy - y0) / (y1 - y0)) * (x1 - x0); }
  const p = kitLogoPos(k, "emblem");
  const x = Math.max(4, Math.min(142, cx + p.dx)), y = Math.max(4, Math.min(130, cy + p.dy));
  return `<g class="kit-print" data-slot="emblem"><title>${EMBLEMS[name].label}</title>
    <g transform="translate(${x.toFixed(2)},${y.toFixed(2)}) scale(${p.s})">${emblemShape(name, emblemColour(k))}</g></g>`;
}
// the emblem as a small picture (the editors' logo list)
const emblemUrl = k => "data:image/svg+xml;utf8," + encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-8 -8 16 16">${emblemShape(k.emblem, emblemColour(k))}</svg>`);
// the editors' logo-list row for the emblem, and the menu that chooses it
const emblemLogo = k => EMBLEMS[k.emblem] ? [["emblem", "Chest emblem", EMBLEMS[k.emblem].label, emblemUrl(k)]] : [];
const emblemSelect = k => `<label>Chest emblem <select data-emblem><option value="">none</option>${Object.entries(EMBLEMS).map(([v, e]) =>
  `<option value="${v}" ${v === k.emblem ? "selected" : ""}>${e.label}</option>`).join("")}</select></label>`;
function kitColourAt(k, x, y) {                          // the shirt's colour at a point of the chest
  const d = k.design;
  if (!d) {
    const second = k.shirt2 || "#000000";
    switch (k.pattern) {
      case "stripes": return (x-36) % 10.5 >= 5.25 ? second : k.shirt;
      case "pinstripes": return (x-34) % 6 < 1.1 ? second : k.shirt;
      case "hoops": return (y-16) % 22 < 11 ? second : k.shirt;
      case "halves": return x >= 73 ? second : k.shirt;
      case "quarters": return (x >= 73) === (y < 62) ? second : k.shirt;
      case "sash": return x >= 30 + (y-10)*66/130 && x <= 62 + y*56/110 ? second : k.shirt;
      case "diagonal": return Math.abs(x - (94 - (y - 23) * 54 / 102)) < 11 ? second : k.shirt;
      case "diagonals": { const u = x * Math.cos(28 * Math.PI / 180) + y * Math.sin(28 * Math.PI / 180); return ((u % 12) + 12) % 12 >= 6 ? second : k.shirt; }
      default: return k.shirt;
    }
  }
  const [x0, y0, x1, y1] = d.box || [36, 23, 110, 125];
  if (d.type === "h" || d.type === "v") {
    const f = d.type === "h" ? (y - y0) / (y1 - y0) : (x - x0) / (x1 - x0);
    let c = d.runs[0][1];
    d.runs.forEach(([a, col]) => { if (a <= f) c = col; });
    return c;
  }
  if (d.type === "sash") {
    const w = x1 - x0, c = x0 + (d.x0 + (d.x1 - d.x0) * (y - y0) / (y1 - y0)) * w;
    return Math.abs(x - c) < d.width * w / 2 ? d.sash : d.colour;
  }
  return d.colour || k.shirt;
}
function isLight(hex) {
  const n = parseInt((hex || "#888888").slice(1), 16);
  return 0.299 * (n >> 16) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255) > 150;
}
function shade(hex, f) {                                  // darker (f < 0) or lighter (f > 0) shade of a colour
  const n = parseInt((hex || "#888").slice(1), 16), c = [n >> 16, (n >> 8) & 255, n & 255];
  return "#" + c.map(v => Math.round(f < 0 ? v * (1 + f) : v + (255 - v) * f).toString(16).padStart(2, "0")).join("");
}
// ------------------------------------------------------------------------------------------------ logos on the kit
// Every partner logo (kit maker, shirt sponsors) is printed on the fabric itself, never on a white panel. Each file
// is read once per session: a solid background (a panel or white paper around the mark) is taken out, the mark is
// cropped, and it is classed as single-colour (it can be printed in any colour: the kit's logo_colors, or by
// default its own colour where it stands out on the fabric, else white or black) or multicoloured (printed as it
// is, with a thin white or black outline so that it shows on any shirt).
const LOGO_INFO = new Map();          // url -> {res} once read (res null if the file cannot be read), or {promise}
const luma = hex => { const n = parseInt((hex || "#888888").slice(1), 16); return .299 * (n >> 16) + .587 * ((n >> 8) & 255) + .114 * (n & 255); };
const toHex = (r, g, b) => "#" + [r, g, b].map(v => Math.round(v).toString(16).padStart(2, "0")).join("");

function logoAnalysis(url) {
  if (!url) return Promise.resolve(null);
  let e = LOGO_INFO.get(url);
  if (!e) {
    e = {};
    e.promise = analyseLogo(url).catch(() => null).then(res => { e.res = res; e.done = true; return res; });
    LOGO_INFO.set(url, e);
  }
  return e.promise;
}
function logoReady(url) { const e = LOGO_INFO.get(url); return e && e.done ? e : null; }

async function analyseLogo(url) {
  const img = new Image();
  img.src = url;
  await img.decode();
  const sc = Math.min(1, 420 / Math.max(img.naturalWidth, img.naturalHeight));
  const w = Math.max(1, Math.round(img.naturalWidth * sc)), h = Math.max(1, Math.round(img.naturalHeight * sc));
  const cv = document.createElement("canvas"); cv.width = w; cv.height = h;
  const ctx = cv.getContext("2d");
  ctx.drawImage(img, 0, 0, w, h);
  const data = ctx.getImageData(0, 0, w, h), p = data.data;
  const dist = (i, c) => Math.hypot(p[i] - c[0], p[i + 1] - c[1], p[i + 2] - c[2]);
  // a solid background: most of the border opaque and of one colour -> that colour goes, wherever it is
  const border = [];
  for (let x = 0; x < w; x++) border.push(x * 4, ((h - 1) * w + x) * 4);
  for (let y = 0; y < h; y++) border.push(y * w * 4, (y * w + w - 1) * 4);
  const solid = border.filter(i => p[i + 3] > 200);
  if (solid.length > border.length * .6) {
    const med = [0, 1, 2].map(c => solid.map(i => p[i + c]).sort((a, b) => a - b)[solid.length >> 1]);
    if (solid.filter(i => dist(i, med) < 40).length > solid.length * .8) {
      const before = p.slice();
      let was = 0, left = 0;
      for (let i = 0; i < p.length; i += 4) {
        if (p[i + 3] > 200) was++;
        const d = dist(i, med);
        if (d < 40) p[i + 3] = 0; else if (d < 100) p[i + 3] *= (d - 40) / 60;
        if (p[i + 3] > 200) left++;
      }
      if (left < was * .01) p.set(before);               // a badge with see-through letters: the "background" is the logo
    }
  }
  // crop to the mark
  let x0 = w, y0 = h, x1 = -1, y1 = -1;
  for (let i = 0; i < p.length; i += 4) {
    if (p[i + 3] < 40) continue;
    const x = (i >> 2) % w, y = Math.floor((i >> 2) / w);
    if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
  }
  if (x1 < x0) return null;
  // single colour or several: the main colour of the opaque pixels, and how many stand far from it
  const bins = new Map();
  let n = 0;
  for (let i = 0; i < p.length; i += 4) {
    if (p[i + 3] < 200) continue;
    n++;
    const key = (p[i] >> 5) << 6 | (p[i + 1] >> 5) << 3 | p[i + 2] >> 5;
    const b = bins.get(key) || [0, 0, 0, 0];
    b[0]++; b[1] += p[i]; b[2] += p[i + 1]; b[3] += p[i + 2];
    bins.set(key, b);
  }
  const top = [...bins.values()].sort((a, b) => b[0] - a[0])[0];
  const main = top ? [top[1] / top[0], top[2] / top[0], top[3] / top[0]] : [0, 0, 0];
  let far = 0;
  for (let i = 0; i < p.length; i += 4) if (p[i + 3] >= 200 && dist(i, main) > 90) far++;
  const out = document.createElement("canvas");
  out.width = x1 - x0 + 3; out.height = y1 - y0 + 3;
  out.getContext("2d").putImageData(data, 1 - x0, 1 - y0);
  return { src: out.toDataURL(), mono: n > 0 && far / n < .05, colour: toHex(...main), ratio: out.width / out.height };
}

// the fabric under a print: is it light, and is it of several colours (stripes, a sash...)?
function fabricUnder(k, x, y, w, h, fabric) {
  if (fabric) return { light: isLight(fabric), mixed: false, luma: luma(fabric) };
  let light = 0, sum = 0, m = 0;
  for (let i = 0; i <= 6; i++) for (let j = 0; j <= 3; j++) {
    const c = kitColourAt(k, x - w / 2 + w * i / 6, y - h / 2 + h * j / 3);
    const l = luma(c); sum += l; m++; if (l > 150) light++;
  }
  return { light: light > m / 2, mixed: light > 2 && light < m - 2, luma: sum / m };
}
// the colour a single-colour logo (or a name) is printed in
function logoColour(k, slot, res, fab) {
  const chosen = k.logo_colors && k.logo_colors[slot];
  if (chosen) return chosen;
  if (res && res.colour && !fab.mixed && Math.abs(luma(res.colour) - fab.luma) >= 90) return res.colour;
  return fab.light ? "#111111" : "#ffffff";
}
// one print: the mark (or the name), recoloured or outlined
function logoMarkup(fid, k, slot, url, name, x, y, w, h, fab) {
  const e = url ? logoReady(url) : null, res = e && e.res;
  const edge = fab.light ? "#111111" : "#ffffff";
  const outline = (r, c) => `<feMorphology in="SourceAlpha" operator="dilate" radius="${r}" result="d"/><feFlood flood-color="${c}"/>
      <feComposite in2="d" operator="in" result="o"/>`;
  if (url && (res || !e)) {
    const img = `<image href="${escapeXml(res ? res.src : url)}" x="${x - w / 2}" y="${y - h / 2}" width="${w}" height="${h}" preserveAspectRatio="xMidYMid meet" filter="url(#${fid})"/>`;
    const thin = Math.max(.25, h / 40).toFixed(2);
    if (res && (res.mono || (OPTIONAL_PRINTS.has(slot) && k.logo_colors?.[slot]))) {
      const col = logoColour(k, slot, res, fab);
      const ring = fab.mixed ? outline(thin, Math.abs(luma(col) - 128) > 60 && luma(col) > 128 ? "#111111" : "#ffffff") : "";
      return `<defs><filter id="${fid}" x="-15%" y="-15%" width="130%" height="130%" color-interpolation-filters="sRGB">
        ${ring}<feFlood flood-color="${col}"/><feComposite in2="SourceAlpha" operator="in" result="c"/>
        <feMerge>${ring ? '<feMergeNode in="o"/>' : ""}<feMergeNode in="c"/></feMerge></filter></defs>${img}`;
    }
    return `<defs><filter id="${fid}" x="-15%" y="-15%" width="130%" height="130%" color-interpolation-filters="sRGB">
      ${outline(thin, edge)}<feMerge><feMergeNode in="o"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>${img}`;
  }
  // no logo (or it could not be read): the name, in the chosen colour
  const col = logoColour(k, slot, null, fab);
  const size = Math.min(h * .8, w / Math.max(1, (name || "").length * .68));
  const ring = fab.mixed || (k.logo_colors && k.logo_colors[slot] && Math.abs(luma(col) - fab.luma) < 60);
  return `<text x="${x}" y="${y + size * .34}" text-anchor="middle" font-family="Arial, sans-serif" font-weight="900" font-size="${size.toFixed(2)}"
    fill="${col}"${ring ? ` stroke="${Math.abs(luma(col) - 255) < 100 ? "#111" : "#fff"}" stroke-width="${(size / 9).toFixed(2)}" paint-order="stroke"` : ""}>${escapeXml(name || "")}</text>`;
}
// a print slot of the kit; the logo is read in the background the first time and the print redrawn then
function logoPrint(gid, k, slot, url, name, x, y, w, h, fabric) {
  if (!name && !url) return "";
  const fab = fabricUnder(k, x, y, w, h, fabric);
  if (url && !logoReady(url)) logoAnalysis(url).then(() => {
    const host = document.getElementById(gid);
    if (host) host.innerHTML = logoMarkup(gid + "f", k, slot, url, name, x, y, w, h, fab);
  });
  return `<g id="${gid}" class="kit-print" data-slot="${slot}"><title>${escapeXml(name || "")}</title>${logoMarkup(gid + "f", k, slot, url, name, x, y, w, h, fab)}</g>`;
}

function renderKit(k, o) {
  o = o || {};
  const id = "k" + Math.random().toString(36).slice(2, 8);
  const S = KIT_SHAPES, d = k.design;
  const sleeveL = k.sleeve_l || k.sleeves;
  const outline = `stroke="rgba(0,0,0,.42)" stroke-width="0.9" fill="none" stroke-linejoin="round"`;
  // the prints: partner logos straight on the fabric (see logoPrint), where the kit's logo_pos puts them
  const print = (slot, x, y, w, h, name, url, fabric) => {
    const p = kitLogoPos(k, slot);
    const mx = o.back && slot === "sleeve" ? -1 : 1;        // the back view mirrors the sleeve
    x = Math.max(4, Math.min(155, x + mx * p.dx)); y = Math.max(3, Math.min(212, y + p.dy));
    return logoPrint(id + slot, k, slot, logoVersionUrl(k, name, url), name, x, y, w * p.s, h * p.s, fabric);
  };
  const sp = o.back
    ? print("back",73,27,52,13,o.backName,o.backLogo) + `
      <path fill="${k.number}" stroke="${isLight(k.number) ? "#14212d" : "#fff"}" stroke-width="1.2" fill-rule="evenodd" stroke-linejoin="round"
        d="M46 52L56 44H63V98H53V57L46 62Z M70 52L78 44H92L100 52V90L92 98H78L70 90Z M80 56V86L83 89H87L90 86V56L87 53H83Z"/>`
    : print("sponsor",73,56,55,19,o.sponsor,o.sponsorLogo);
  // the extra sponsor spots (fm/commercial.EXTRA_SLOTS): o.extras = {slot: {name, logo}}
  const ex = o.extras || {}, xp = (slot, x, y, w, h, fabric, rot) => {
    const e = ex[slot];
    if (!e || (!e.name && !e.logo)) return "";
    const pr = print(slot, x, y, w, h, e.name, e.logo, fabric);
    return rot ? `<g transform="rotate(${rot} ${x} ${y})">${pr}</g>` : pr;
  };
  const extrasFront = o.back ? "" : xp("shoulder", 46, 11, 19, 7, null, -14) + xp("hem", 73, 112, 38, 9) + xp("side", 109, 92, 24, 7, null, -90);
  const extrasBack = o.back ? xp("nape", 73, 12, 24, 6) + xp("lowback", 73, 109, 42, 10) : "";
  const extrasLegs = o.shirtOnly ? "" : (o.back ? xp("shorts_back", 52, 182, 22, 9, k.shorts) : xp("socks", 139, 122, 19, 6, k.socks, -90));
  const crestOn = !o.back && k.crest_on !== false;
  return `<svg viewBox="${o.shirtOnly ? "-3 -2 152 141" : "0 0 159 215"}" xmlns="http://www.w3.org/2000/svg" width="${o.width || 220}" class="kitsvg">
  <defs>
    <clipPath id="${id}body"><path d="${S.body}"/></clipPath><clipPath id="${id}socks"><path d="${S.sockb} ${S.sockf}"/></clipPath>
    <linearGradient id="${id}sh" x1="0" x2="1"><stop offset="0" stop-color="#000" stop-opacity=".14"/><stop offset=".3" stop-color="#fff" stop-opacity=".08"/>
      <stop offset=".7" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".16"/></linearGradient></defs>
  ${o.shirtOnly ? "" : `<path d="${S.sockb}" fill="${shade(k.socks, -0.12)}"/><path d="${S.sockb}" ${outline}/>
  <path d="M144,66 L157,68 L156.3,78 L144.6,77 Z" fill="${shade(k.socks, -0.2)}"/>
  <path d="${S.sockf}" fill="${k.socks}"/>
  ${k.socks2 ? kitHoops(k.socks2, id) : ""}<path d="M136,67 L145,66 L145,78 L133.2,78 Z" fill="${shade(k.socks, -0.08)}"/><path d="M133.2,78 L145,78" stroke="rgba(0,0,0,.3)" stroke-width="0.6"/>
  <path d="${S.sockf}" ${outline}/>
  <path d="${S.shorts}" fill="${k.shorts}"/>
  <path d="M42,135 C55,136 62,138 74.5,138 C87,138 94,136 107,135 L108,140 C95,141.5 87,143 74.5,143 C62,143 54,141.5 41,140 Z" fill="${shade(k.shorts, -0.18)}"/>
  <path d="${S.shorts}" fill="url(#${id}sh)"/><path d="${S.shorts}" ${outline}/>
  ${o.back ? "" : print("shorts",97,179,24,11,o.shortsName,o.shortsLogo,k.shorts)}`}
  <g${o.back ? ' transform="translate(146) scale(-1 1)"' : ""}>
  <path d="${S.la}" fill="${sleeveL}"/><path d="${S.ra}" fill="${k.sleeves}"/>
  <path d="${S.body}" fill="${k.shirt}"/>
  <g clip-path="url(#${id}body)">${d ? kitDesign(d) : kitPattern(k, id)}</g>
  <path d="${KIT_NECK}" fill="${shade(d && d.runs ? d.runs[0][1] : (d && d.colour) || k.shirt, -0.35)}"/>
  <path d="${KIT_NECKLINE}" fill="none" stroke="${k.trim}" stroke-width="2.4" stroke-linecap="round"/>
  <path d="M1,35 L16,58" stroke="${k.trim}" stroke-width="2.6"/><path d="M145,35 L130,58" stroke="${k.trim}" stroke-width="2.6"/>
  <path d="${S.la} ${S.body} ${S.ra}" fill="url(#${id}sh)"/>
  <path d="${S.la}" ${outline}/><path d="${S.ra}" ${outline}/><path d="${S.body}" ${outline}/>
  </g>
  ${o.back ? `<path d="${KIT_NECK}" fill="${k.shirt}"/><path d="M59 2Q73 6 87 2" fill="none" stroke="${k.trim}" stroke-width="2.4"/>` : ""}
  ${crestOn && o.crest ? kitCrest(id, k, o.crest) : ""}
  ${!o.back && k.emblem ? kitEmblem(k, d) : ""}
  ${o.back ? "" : print("supplier",51,26,15,10,o.supplierName,o.supplier)}
  ${sp}${extrasFront}${extrasBack}${extrasLegs}
  <g transform="rotate(${o.back ? -34 : 34} ${o.back ? 20 : 126} 34)">${print("sleeve",o.back ? 20 : 126,34,17,9,o.sleeveName,o.sleeveLogo,k.sleeves)}</g>
  <g clip-path="url(#${id}body)" fill="none">
    <path d="M32 119Q73 138 114 119" stroke="#0003" stroke-width=".7" stroke-dasharray="1.3 1"/>
    <path d="M32 45L39 77L35 103M115 48L108 89L113 118" stroke="#000" stroke-opacity=".058" stroke-width="4"/>
    <path d="M36 46L42 77L38 103M110 48L105 89L110 118" stroke="#fff" stroke-opacity=".12" stroke-width="2"/>
  </g>
</svg>`;
}
// the club's crest on the chest: where the kit's logo_pos.crest puts it, at its size (moved and resized like a print)
function kitCrest(id, k, url) {
  const p = kitLogoPos(k, "crest"), w = 15 * p.s;
  const x = Math.max(4, Math.min(140, 86 + p.dx)), y = Math.max(3, Math.min(130, 19 + p.dy));
  return `<g id="${id}crest" class="kit-print" data-slot="crest"><image href="${url}" x="${x.toFixed(2)}" y="${y.toFixed(2)}" width="${w.toFixed(2)}" height="${w.toFixed(2)}" preserveAspectRatio="xMidYMid meet"/></g>`;
}
function escapeXml(s) { return String(s).replace(/[<>&"]/g, c => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;" }[c])); }

// where each print sits (x, y, width, height, and the kit part that is its fabric when it is not the shirt's chest)
const OPTIONAL_PRINTS = new Set(["shoulder","hem","side","nape","shorts_back","socks","lowback"]);
const LOGO_SLOTS = { supplier: [51, 26, 15, 10], sponsor: [73, 56, 55, 19], back: [73, 27, 52, 13],
                     sleeve: [126, 34, 17, 9, "sleeves"], shorts: [97, 179, 24, 11, "shorts"],
                     shoulder: [46, 11, 19, 7], hem: [73, 112, 38, 9], side: [109, 92, 24, 7], nape: [73, 12, 24, 6], lowback: [73, 109, 42, 10],
                     shorts_back: [52, 182, 22, 9, "shorts"], socks: [139, 122, 19, 6, "socks"] };
// for the kit editor: can this print take a colour, and which one does it have now?
async function logoChoice(k, slot, url) {
  const res = url ? await logoAnalysis(url) : null;
  const [x, y, w, h, part] = LOGO_SLOTS[slot];
  const fab = fabricUnder(k, x, y, w, h, part ? k[part] : null);
  return { mono: OPTIONAL_PRINTS.has(slot) || !res || res.mono, colour: logoColour(k, slot, res, fab), chosen: !!(k.logo_colors && k.logo_colors[slot]) };
}

const logoCount = url => +(((url || "").match(/[?&]n=(\d+)/) || [])[1] || 1);
function logoVersionUrl(k, name, url) {
  const v = (k && k.logo_versions && k.logo_versions[name]) || 0;
  return v > 0 && v < logoCount(url) ? url.split('&alts=')[1].split(',')[v] : url;
}
const kitLogoPos = (k, slot) => ({ dx: 0, dy: 0, s: 1, ...((k.logo_pos && k.logo_pos[slot]) || {}) });
function setLogoPos(k, slot, p) {
  const lp = { ...(k.logo_pos || {}) };
  if (!p || (Math.abs(p.dx) < .05 && Math.abs(p.dy) < .05 && Math.abs(p.s - 1) < .01)) delete lp[slot];
  else lp[slot] = { dx: +p.dx.toFixed(1), dy: +p.dy.toFixed(1), s: +p.s.toFixed(2) };
  k.logo_pos = Object.keys(lp).length ? lp : null;
}

// ------------------------------------------------------------------------------------------------ logo editing
// Shared by the kit editor (app.js) and the Club editor (home.js). logos: [[slot, label, name, url], ...].
// Each print can be dragged on the drawing (enableLogoDrag), resized and, when it has one colour, recoloured.
function logoPanelHtml(logos) {
  if (!logos.length) return "";
  return `<div class="kit-logos"><h4>Logos</h4>${logos.map(([slot, label, name, url]) => `<div class="logo-row">
      <span class="logo-prev">${url ? `<img src="${escapeXml(url)}" alt="">` : ""}</span><span class="logo-name"><b>${escapeXml(name || "")}</b><small>${label}</small></span>
      <span class="logo-ctl" data-ls="${slot}"><span class="muted small">…</span></span>
      <label class="logo-size" title="size">⤢ <input type="range" min="0.5" max="1.8" step="0.05" data-lsz="${slot}"></label>
      <button class="linkbtn" data-lreset="${slot}" title="back to its usual place and size">Reset</button>
      ${logoCount(url) > 1 ? `<span class="logo-vers"><small>Which logo</small>${Array.from({ length: logoCount(url) }, (_, v) => `<button type="button" data-lver="${slot}" data-v="${v}"
        aria-label="Logo ${v + 1}"><img src="${escapeXml(url.split('&alts=')[1].split(',')[v])}" alt=""></button>`).join("")}</span>` : ""}</div>`).join("")}
    <p class="small">${hint(`Drag the crest or a logo on the shirt to move it; the slider sets its size. Single-colour logos and names take any colour (Auto: their own colour where it
      stands out on the fabric, otherwise white or black); multicoloured logos are printed as they are, with a thin outline.`)} <span class="muted">How to place the logos</span> <span class="muted">Optional sponsors can also be recoloured. Auto restores the original logo.</span></p></div>`;
}
function wireLogoPanel(root, k, logos, redraw, alive = () => true) {
  const ctl = () => logos.forEach(async ([slot, , name, url0]) => {
    const url = logoVersionUrl(k, name, url0);
    if (slot === "crest") { const el = root.querySelector('[data-ls="crest"]'); if (el) el.innerHTML = '<span class="muted small">as it is</span>'; return; }
    if (slot === "emblem") {                              // the club's own emblem: any colour, Auto = its usual one
      const el = root.querySelector('[data-ls="emblem"]');
      if (!el) return;
      const chosen = !!(k.logo_colors && k.logo_colors.emblem);
      el.innerHTML = `<input type="color" value="${emblemColour(k)}" title="colour of the emblem"><button class="linkbtn" ${chosen ? "" : "disabled"}>Auto</button>`;
      const prev = () => { const img = el.closest(".logo-row")?.querySelector(".logo-prev img"); if (img) img.src = emblemUrl(k); };
      prev();
      el.querySelector("input").oninput = e => { k.logo_colors = { ...(k.logo_colors || {}), emblem: e.target.value };
        el.querySelector("button").disabled = false; prev(); redraw(); };
      el.querySelector("button").onclick = () => { const lc = { ...(k.logo_colors || {}) }; delete lc.emblem;
        k.logo_colors = Object.keys(lc).length ? lc : null; prev(); redraw(); ctl(); };
      return;
    }
    const el = root.querySelector(`[data-ls="${slot}"]`), ch = await logoChoice(k, slot, url);
    if (!el || !alive()) return;
    el.innerHTML = ch.mono ? `<input type="color" value="${ch.colour}" title="colour of the logo">
        <button class="linkbtn" ${ch.chosen ? "" : "disabled"}>Auto</button>` : `<span class="muted small">multicoloured · as it is, outlined</span>`;
    if (!ch.mono) return;
    el.querySelector("input").oninput = e => { k.logo_colors = { ...(k.logo_colors || {}), [slot]: e.target.value };
      el.querySelector("button").disabled = false; redraw(); };
    el.querySelector("button").onclick = () => { const lc = { ...(k.logo_colors || {}) }; delete lc[slot];
      k.logo_colors = Object.keys(lc).length ? lc : null; redraw(); ctl(); };
  });
  // a company with several logos: the one this kit wears
  const vers = root.querySelectorAll("[data-lver]");
  const mark = () => vers.forEach(b => {
    const [, , name, url] = logos.find(l => l[0] === b.dataset.lver), on = +b.dataset.v === ((k.logo_versions || {})[name] || 0);
    b.classList.toggle("on", on); b.setAttribute("aria-pressed", on);
    if (on) { const img = b.closest(".logo-row").querySelector(".logo-prev img"); if (img) img.src = logoVersionUrl(k, name, url); }
  });
  vers.forEach(b => b.onclick = () => {
    const name = logos.find(l => l[0] === b.dataset.lver)[2], lv = { ...(k.logo_versions || {}) };
    if (+b.dataset.v) lv[name] = +b.dataset.v; else delete lv[name];
    k.logo_versions = Object.keys(lv).length ? lv : null; mark(); redraw(); ctl();
  });
  mark();
  root.querySelectorAll("[data-lsz]").forEach(r => { const slot = r.dataset.lsz; r.value = kitLogoPos(k, slot).s;
    r.oninput = () => { setLogoPos(k, slot, { ...kitLogoPos(k, slot), s: +r.value }); redraw(); }; });
  root.querySelectorAll("[data-lreset]").forEach(b => b.onclick = () => { const slot = b.dataset.lreset;
    setLogoPos(k, slot, null); const lc = { ...(k.logo_colors || {}) }; delete lc[slot]; k.logo_colors = Object.keys(lc).length ? lc : null;
    const r = root.querySelector(`[data-lsz="${slot}"]`); if (r) r.value = 1; redraw(); ctl(); });
  ctl();
}
// drag the prints of a drawn kit (host holds the SVG); back: the drawing is the back view
function enableLogoDrag(host, k, done, back = false) {
  host.querySelectorAll("g.kit-print").forEach(g => {
    g.style.cursor = "move"; g.style.touchAction = "none"; g.classList.add("draggable");
    g.onpointerdown = ev => {
      ev.preventDefault();
      const slot = g.dataset.slot, inv = g.parentNode.getScreenCTM().inverse();
      const at = e => new DOMPoint(e.clientX, e.clientY).matrixTransform(inv);
      const a = at(ev), p0 = kitLogoPos(k, slot), mx = back && slot === "sleeve" ? -1 : 1;
      let moved = false;
      g.setPointerCapture(ev.pointerId);
      g.onpointermove = e => { const b = at(e); moved = true;
        g.setAttribute("transform", `translate(${(b.x - a.x).toFixed(2)} ${(b.y - a.y).toFixed(2)})`);
        setLogoPos(k, slot, { dx: p0.dx + mx * (b.x - a.x), dy: p0.dy + (b.y - a.y), s: p0.s }); };
      g.onpointerup = g.onpointercancel = () => { g.onpointermove = g.onpointerup = g.onpointercancel = null; if (moved) done(); };
    };
  });
}
