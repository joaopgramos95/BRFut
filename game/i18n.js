// The game in three languages: English (what it is written in), Brazilian Portuguese and Spanish.
//
// The page and the server write English; what reaches the screen is translated here, as it is put on the page, so the
// save holds the same text whatever the language, and old messages and news change language too. The dictionaries are
// in lang/{pt,es,en}.js: the English text -> its translation, {0} {1}... standing for the values. In a translation:
//   {0}            the value, translated if it is a text of the game (a name stays as it is)
//   {0?one~many}   one of the two words, by the number in {0}
//   {0:do}         Portuguese: the value with its article ("do Flamengo", "da Portuguesa", "da Itália"): o, do, no, ao,
//                  pelo. Spanish, for competitions: el, del ("de la Copa del Rey")
//   {0#}           (in the English) a number
//   {0:kit} {0:foot} {0:up}  words of their own (home / away / third kit; left / right foot); first letter in capitals
// A text not found whole is tried sentence by sentence, then piece by piece; what is still not found stays in English
// (I18N.missing lists those, in the browser's console). Elements inside [data-raw] are left alone; inside [data-ctx="kit"]
// an entry "kit|Home" comes before "Home" (the same English word, another word here).
//
// The women's game (fm/women.py): lang/women.js has, in each language (English too: he -> she), the texts that change when
// they are about women. A women's career reads them everywhere; when women's clubs play among the men, only a text with
// the name of one of the women, or inside [data-fem], does.
const I18N_DICT = {}, I18N_GENDER = {}, I18N_WOMEN = {};
const I18N = (() => {
  const LANGS = { pt: "Português", en: "English", es: "Español" };
  let lang = localStorage.getItem("brfut.lang");
  if (!LANGS[lang]) lang = "en";
  let D = {}, pats = [], byWord = new Map(), loose = [], cache = new Map();
  let sets = [null, null], fem = 0, women = 0, herNames = new Map();       // the two dictionaries; the one in use; 0 | "all" | names
  const missing = new Set(), more = {}, said = new Set();   // said: the long texts already in this language (a box may pass here twice)

  // ---------------------------------------------------------------- the dictionary, ready to be searched
  const reEsc = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const SLOT = /\{(\w+)#?\}/;
  function use(w) {                                       // 0 the usual words, 1 those about women
    if (w === fem) return;
    sets[fem] = [D, pats, byWord, loose, cache]; fem = w;
    if (sets[w]) [D, pats, byWord, loose, cache] = sets[w]; else fill();
  }
  function load() {
    sets = [null, null]; fem = 0; fill(); said.clear();
    for (const v of [...Object.values(I18N_DICT[lang] || {}), ...Object.values(I18N_WOMEN[lang] || {})]) if (lang !== "en" && v.length > 60 && !v.includes("{")) said.add(v);
  }
  function fill() {
    D = new Map(Object.entries({ ...I18N_DICT[lang], ...(fem ? I18N_WOMEN[lang] : null), ...more[lang] })); pats = []; byWord = new Map(); loose = []; cache = new Map();
    for (const [k, v] of D) {
      if (!SLOT.test(k)) continue;
      const bits = k.split(/\{(\w+)#?\}/), names = [], nums = new Set([...v.matchAll(/\{(\w+)\?/g), ...k.matchAll(/\{(\w+)#/g)].map(m => m[1]));
      let re = "^";
      bits.forEach((b, i) => {
        if (i % 2 === 0) { re += reEsc(b); return; }
        names.push(b);
        // right after a letter: a plural's ending, or the rest of the text ("Jobs{0}")
        re += /[a-z]$/i.test(bits[i - 1]) ? "((?:s|es|y|ies)?|[^a-z].*?)" : nums.has(b) ? "([\\d.,]+)" : "(.*?)";
      });
      const lits = bits.filter((_, i) => i % 2 === 0), n = lits.join("").replace(/[^\p{L}]/gu, "").length;
      if (!n) { if (k !== v) console.debug("i18n: no words in", k); continue; }
      pats.push({ quoted: names.map((x, i) => /“$/.test(bits[2 * i])), re: new RegExp(re + "$"), names, v, n, all: lits.join("").length, lits });
    }
    pats.sort((a, b) => b.all - a.all);
    pats.forEach((p, i) => {
      let best = "";                                     // its longest whole word: only texts with it are tried
      p.lits.forEach((l, j) => {
        for (const m of l.matchAll(/[\p{L}]+/gu)) {
          const cut = (m.index === 0 && j > 0) || (m.index + m[0].length === l.length && j < p.lits.length - 1);
          if (!cut && m[0].length > best.length) best = m[0];
        }
      });
      if (!best) return loose.push(i);
      const w = best.toLowerCase();
      byWord.has(w) ? byWord.get(w).push(i) : byWord.set(w, [i]);
    });
  }

  // ---------------------------------------------------------------- articles
  const FEM_CLUB = /^(Portuguesa(?!-)|Ponte Preta|Chapecoense|Ferroviária|Inter(nazionale)?( de Limeira| Milan)?$|Juventus$|Roma$|Lazio|Fiorentina|Sampdoria|Udinese|Atalanta|Salernitana|Cremonese|Reggiana|Real Sociedad|LDU|Liga de Quito|Universidad|Juazeirense|Jacuipense|Aparecidense|Cabofriense|Anapolina|Caldense|Tuna Luso|Académica|Desportiva|Cultural|Seleção)/;
  const FEM_COMP = /^(Copa|Série|Serie|Liga|LaLiga|Taça|Supercopa|Supertaça|Recopa|Eurocopa|Premier|Champions|Bundesliga|2\. Bundesliga|3\. Liga|Ligue|FA Cup|FA Youth|MOL Cup|MLS|Major League|USL|EFL|Eredivisie|Primera|Primeira|Segunda|Coppa|Coupe|J1|J\.|A-League|Süper|Finalissima|Libertadores|Sudamericana|Sul-Americana|División|National League|Scottish|Nedbank|U\.S\. Open|Belgian|Russian|Saudi|Swiss|Chinese|Intertoto|Final|Confer)/;
  const MASC_ES = /^(Campeonato|Mundial|Torneo|Torneio|Trofeo|Troféu|Brasileirão|EFL Trophy|Bundesliga Rel)/;
  const PT = {   //  m   f   m pl.  f pl.  no article
    o: ["o ", "a ", "os ", "as ", ""], do: ["do ", "da ", "dos ", "das ", "de "], no: ["no ", "na ", "nos ", "nas ", "em "],
    ao: ["ao ", "à ", "aos ", "às ", "a "], pelo: ["pelo ", "pela ", "pelos ", "pelas ", "por "] };
  const KIT = { pt: { home: "titular", away: "reserva", third: "alternativo" }, es: { home: "primera", away: "segunda", third: "tercera" } };
  const FOOT = { pt: { right: "direito", left: "esquerdo" }, es: { right: "derecho", left: "izquierdo" } };
  const up = s => s.replace(/^([^\p{L}]*)(\p{L})/u, (m, a, b) => a + b.toUpperCase());
  // "quartas de final da Copa...", "semifinales de la Copa..."
  const PHASE = { pt: [["fp", /^(quartas|oitavas|semifinais|finais)/], ["f", /^(final|fase|repescagem|barragem|disputa|primeira|grande|semifinal)/], ["mp", /^playoffs/], ["m", /^(playoff|mata)/]],
                  es: [["los ", /^(cuartos|octavos|dieciseisavos|treintaidosavos|playoffs)/], ["las ", /^(semifinales|eliminatorias|finales)/], ["la ", /^(final|fase|ronda|pelea|primera|gran|semifinal)/]] };
  function form(f, raw) {
    const cap = /^[A-Z]/.test(f), g = f.toLowerCase();
    if (g === "raw") return raw;
    if (g === "up") return up(tr(raw));
    if (g === "kit" || g === "foot") { const w = (g === "kit" ? KIT : FOOT)[lang][raw.toLowerCase()] || tr(raw); return cap ? up(w) : w; }
    if (/(, | and )the /.test(raw)) {                      // "the X, the Y and the Z"
      const l = raw.split(/(, | and )(?=the )/), w = { ", ": ", ", " and ": lang === "pt" ? " e " : " y " };
      const out = l.map((x, i) => i % 2 ? w[x] : form(g, x)).join("");
      return cap ? up(out) : out;
    }
    const t = tr(raw.replace(/^the /i, ""));
    if (!t) return t;
    let s;
    if (PT[g]) {
      const G = (PHASE.pt.find(x => x[1].test(t)) || [])[0] || (I18N_GENDER.pt || {})[t] || (FEM_CLUB.test(t) || FEM_COMP.test(t) ? "f" : "m");
      s = PT[g][["m", "f", "mp", "fp", "n"].indexOf(G)] + t;
    } else {
      const ph = (PHASE.es.find(x => x[1].test(t)) || [])[0], fem = !MASC_ES.test(t) && FEM_COMP.test(t);
      s = ph ? (g === "del" ? "de " : "") + ph + t : (g === "del" ? (fem ? "de la " : "del ") : fem ? "la " : "el ") + t;
    }
    return cap ? up(s) : s;
  }

  // ---------------------------------------------------------------- finding a text
  const SENT = /(?<=(?:[\p{Ll}\d)”"%'][.!?]|[.!?]”|\p{L}{4}[.!?]|\d[MmKk]\.|(?:Série|Serie|Group|Grupo|Zone|Zona|League|Liga|USA|[A-Z]\d|SA) ?[A-Z\d]?\.))(?<!(?:^| )[1-4]\.) +(?=[\p{Lu}“¡¿€]|\d+–\d)/u;   // between two sentences
  function put(p, m) {
    const val = {}; p.names.forEach((n, i) => val[n] = m[i + 1]);
    return p.v.replace(/\{(\w+)(?::(\w+)|\?([^~}]*)~([^}]*))?\}/g, (all, n, f, one, many) => {
      const x = val[n] || "", c = x.trim();
      if (one !== undefined) return c === "1" || !c ? one : many;
      return c && (f ? x.match(/^\s*/)[0] + form(f, c) + x.match(/\s*$/)[0] : tr(x));
    });
  }
  // the entry of the dictionary that fits the whole text: the one with most words of its own
  function look(s) {
    if (D.has(s)) return { all: 1e6, text: D.get(s) };
    // A news headline may be the exact inbox subject with a full stop appended.
    if (s.endsWith(".") && D.has(s.slice(0, -1))) {
      const label = D.get(s.slice(0, -1));
      if (label) return { all: 1e6, text: label + (/[.!?…]$/.test(label) ? "" : ".") };
    }
    // Prefer a named item and its numeric suffix to a generic phrase such as “X and Y”.
    const counted = s.match(/^(.+) (\([+−-]?[\d.,]+\))$/);
    if (counted && D.has(counted[1])) return { all: 1e6, text: D.get(counted[1]) + " " + counted[2] };
    const y = s.match(/^(.+) (\d{4}(?:[–/-]\d{2,4})?)$/);                     // "Africa Cup of Nations 2027"
    if (y && D.has(y[1])) return { all: 1e6, text: D.get(y[1]) + " " + y[2] };
    const ids = [];
    for (const w of new Set(s.toLowerCase().match(/[\p{L}]+/gu) || [])) { const x = byWord.get(w); if (x) ids.push(...x); }
    ids.push(...loose); ids.sort((a, b) => a - b);
    for (const i of ids) {
      const p = pats[i];
      if (p.all > s.length) continue;
      const m = p.re.exec(s);
      if (!m) continue;
      const caps = m.slice(1);
      if (caps.some((c, i) => (SENT.test(c) && !p.quoted[i]) || (p.n < 6 && (!c || c.length > 60 || / · |: |; /.test(c))))) continue;
      return { all: p.all, p, m };
    }
    return null;
  }
  const say = r => r.p ? put(r.p, r.m).replace(/  +/g, " ") : r.text;
  function find(s) {                                      // as it is, or with the other kind of first letter
    const r = look(s), c = s[0], cap = c !== c.toLowerCase();
    if ((!r || r.all < 1e6) && s.length > 3 && c.toLowerCase() !== c.toUpperCase()) {
      const r2 = look((cap ? c.toLowerCase() : c.toUpperCase()) + s.slice(1));
      if (r2 && r2.all > (r ? r.all : 0) && (!r2.p || r2.p.n >= 6)) return cap ? up(say(r2)) : say(r2).replace(/^\p{Lu}(?=\p{Ll}| )/u, x => x.toLowerCase());
    }
    return r && say(r);
  }
  const SEP = [" · ", " → ", "; ", ": ", " – ", " — ", " / ", ", "];
  function pieces(s) {
    if (s.includes("; ")) return s.split("; ").map(tr).join("; ");
    if (/^[A-Z]{2,3}(\/[A-Z]{2,3})+$/.test(s)) return s.split("/").map(tr).join("/");      // positions
    if (/^(GK|[LR]W?B|CB|C[DA]?M|[LR][MW]|CF|ST)( (GK|[LR]W?B|CB|C[DA]?M|[LR][MW]|CF|ST))+$/.test(s)) return s.split(" ").map(tr).join(" ");
    let m = s.match(/^([^\p{L}\p{N}(€]+)(.+)$/u);         // signs before and after the words
    if (m) return m[1] + tr(m[2]);
    m = s.match(/^(.+?)([\s›▸↓↑:;,.!?…*’'"”]+)$/u);
    if (m) return tr(m[1]) + m[2];
    m = s.match(/^(.*?)( ?)\(([^()]*)\)(.*)$/);
    if (m && (m[1] || m[4])) return tr(m[1]) + m[2] + "(" + tr(m[3]) + ")" + tr(m[4]);
    if (m) { const x = tr(m[3]); return x ? "(" + x + ")" : ""; }
    m = s.match(/^(.+?) (\d+[–-]\d+(?: \(\d+[–-]\d+\))?) (.+)$/); if (m && !s.includes(" · ")) return tr(m[1]) + " " + m[2] + " " + tr(m[3]);   // a match
    for (const x of SEP) if (s.includes(x)) {
      if (x === ", ") { const l = s.match(/^(.*), (.+) and (.+)$/); if (l) return tr(l[1]) + ", " + tr(l[2]) + (lang === "pt" ? " e " : lang === "es" ? " y " : " and ") + tr(l[3]); }
      return s.split(x).map(tr).join(x);
    }
    m = s.match(/^([€$+−-]?[\d.,]+[MmkK%]?) (.+)$/) ; if (m) return m[1] + " " + tr(m[2]);
    m = s.match(/^(.+) (\d{4}(?:[/–-]\d{2,4})?|\d+)$/); if (m) return tr(m[1]) + " " + m[2];
    
    if (lang !== "en" && s.split(/[ ’'-]/).some(w => /^[a-z]{2,}$/.test(w) && !/^(de|do|da|dos|das|del|di|du|la|le|el|van|von|der|den|ter|bin|al|ibn|of|st|km|xG|pts)$/.test(w))) missing.add(s);
    return s;
  }
  const DATE = /^\s*(\d+ )?(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d+\s*$|^\s*\d+ (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s*$/;
  // a text of the page in the language chosen (numbers and dates still in the English way)
  function tr(text) {
    if (!text || !/\p{L}/u.test(text)) return text;
    const hit = cache.get(text); if (hit !== undefined) return hit;
    if (/\n\n/.test(text.trim())) return text.split("\n\n").map(tr).join("\n\n");    // paragraphs
    const day = text.match(/^\s*(\d{4}(?:-\d\d-\d\d)?: )(.+)$/s); if (day) return day[1] + tr(day[2]);
    // Press headlines put the final full stop outside the quoted statement.
    const quote = text.match(/^([^“”]+: )?(“[^“”]+”)([.!?])$/);
    if (quote) return tr(quote[1] || "") + tr(quote[2]) + quote[3];
    if (DATE.test(text)) return text;                      // (local() does the dates)
    if (text.length > 60 && said.has(text.trim())) return text;
    const a = text.match(/^\s*/)[0], b = text.match(/\s*$/)[0], s = text.trim().replace(/[ \t\n]+/g, " ");
    // Match complete replies before splitting quoted sentences. Keep authored quotes in the dictionary.
    if (/^“[^“”]+”$/u.test(s) && !D.has(s)) {
      const inside = s.slice(1, -1);
      const reply = find(inside);
      if (reply !== null) return a + "“" + reply + "”" + b;
    }
    // Old inbox entries include the numeral even for a single suspension.
    const source = s.replace(/ is suspended for the next 1 match(?= in the |\.)/, " is suspended for the next match");
    let r = find(source);
    if (r === null && /^“[^“”]+”$/u.test(s)) r = "“" + tr(s.slice(1, -1)) + "”";

    if (r === null && /[^.…]…$/.test(s)) { r = find(s.slice(0, -1).trim()); if (r !== null) r += "…"; }      // "Saving…"
    if (r === null) {
      const seg = source.split(SENT);
      if (seg.length > 1) {
        const out = [];
        for (let i = 0; i < seg.length;) {                // the longest run of sentences the dictionary knows
          let j = Math.min(seg.length, i + 5), t = null;
          for (; j > i; j--) { t = find(seg.slice(i, j).join(" ")); if (t !== null) break; }
          if (t === null) { t = pieces(seg[i]); j = i + 1; }
          out.push(/^\p{Lu}/u.test(seg[i]) ? up(t) : t); i = j;
        }
        r = out.filter(Boolean).join(" ");
      } else r = pieces(s);
    }
    r = r && a + r + b;
    if (cache.size > 40000) cache.clear();
    cache.set(text, r);
    return r;
  }

  // ---------------------------------------------------------------- numbers and dates
  const EN_M = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const EN_D = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
  const NAMES = {
    pt: [["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"],
         ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"], "º"],
    es: [["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
         ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"], ".º"] };
  const MM = "(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)";
  const R_DAY = new RegExp(`(?:\\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun)([a-z]*),? )?\\b(\\d{1,2}) ${MM}(?![\\p{L}\\d])(?: (\\d{4}))?`, "gu");
  const R_MON = new RegExp(`\\b${MM} (\\d{4})\\b`, "g");
  function local(s) {
    if (lang === "en" || !/\d/.test(s)) return s;
    s = s.replace(/\b(\d{4})-(\d\d)-(\d\d)\b/g, "$3/$2/$1");
    const [mo, da, ord] = NAMES[lang];
    const month = w => { const i = EN_M.findIndex(x => x.startsWith(w.slice(0, 3))); return w.length > 4 || w === "June" || w === "July" ? [mo[i], true] : [mo[i].slice(0, 3), EN_M[i] === "May" ? null : false]; };
    s = s.replace(R_DAY, (m, wd, wl, d, w, y) => {
      const [n, long] = month(w), D1 = wd ? da[EN_D.findIndex(x => x.startsWith(wd))] : "";
      const of = long || (long === null && /de \w+$/.test(m)) ? " de " : " ";
      return (wd ? (wl ? D1 : D1.slice(0, 3)) + ", " : "") + d + of + n + (y ? (long ? " de " : " ") + y : "");
    });
    s = s.replace(R_MON, (m, w, y) => { const l = month(w)[1], long = l !== false, n = long ? mo[EN_M.findIndex(x => x.startsWith(w.slice(0, 3)))] : month(w)[0]; return n + (long ? " de " : " ") + y; });
    s = s.replace(/\b(\d+)(st|nd|rd|th)\b/g, "$1" + ord);
    s = s.replace(/(minuto \d+)\.º/g, "$1").replace(/(aos \d+)º(?= minutos)/g, "$1");
    s = s.replace(/(^|[^\d.,\w])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?![\d.]*\.\d|\d)/g, (m, p, i, f) => p + i.replace(/,/g, ".") + (f ? "," + f.slice(1) : ""));
    return s.replace(/(€[\d.,]+) ?([mM]|[kK])\b/g, (m, n, u) => n + " " + (/k/i.test(u) ? "mil" : lang === "pt" ? "mi" : "M"));
  }
  // is this name, or a text with a name in it, about a woman?
  function her(s) {
    if (women !== "names") return women === "all";
    for (const w of s.match(/[\p{L}]+/gu) || []) if ((herNames.get(w) || []).some(n => s.includes(n))) return true;
    return false;
  }
  function setWomen(w, names) {                           // "all", 0, or the names of those playing among the men
    const now = w === "all" ? "all" : names && names.length ? "names" : 0;
    if (now === women && now !== "names") return;
    women = now; herNames = new Map();
    for (const n of names || []) { const l = n.match(/[\p{L}]+/gu); if (l) { const k = l[l.length - 1]; herNames.has(k) ? herNames.get(k).push(n) : herNames.set(k, [n]); } }
    walk(document.documentElement);
  }
  const t = (s, ctx, about) => {
    if (!s || !(/\p{L}/u.test(s) || /\d[.,-]\d/.test(s))) return s;
    use(about || (women && her(s)) ? 1 : 0);
    // Translate the position only. The opponent's name is a proper name.
    if (ctx === "mark") return s.replace(/^([A-Z]{2,3})(?= )/, code => D.get("position|" + code) || tr(code));
    const own = ctx && D.get(ctx + "|" + s.trim());
    if (own) return s.replace(s.trim(), own);
    if (ctx === "my-offer") return t(s, null, about).replace(/^(You|Você|Tú) /, "");
    if (ctx === "inbox-body" && s.includes("\n")) return s.split("\n").map(line => t(line, null, about)).join("\n");
    if (ctx === "inbox-summary") {
      const full = t(s, null, about);
      return full.length > 70 ? full.slice(0, 67).replace(/\s+\S*$/, "") + "…" : full;
    }
    // In an injury report or bid, DF is a pitch position, not a Brazilian state.
    const out = tr(s.replace(/\(DF(?=\) has suffered |, \d+, \d+\))/, "(" + (D.get("position|DF") || "DF")));
    return local(/^\s*\p{Lu}/u.test(s) && !/^\s*\d/.test(out) ? up(out) : out);
  };
  const femOf = el => women === "names" && !!el.closest("[data-fem]");
  const ctxOf = el => { if (el.matches(".pos, .aw-pos, .bd-dot b")) return "position"; const c = el.closest("[data-ctx]"); return c && c.dataset.ctx; };

  // ---------------------------------------------------------------- the page
  const ATTRS = ["title", "placeholder", "aria-label", "aria-valuetext", "alt", "label"], SKIP = /^(SCRIPT|STYLE|TEXTAREA)$/;
  const texts = new WeakMap(), attrs = new WeakMap();     // what each was in English, and what we wrote
  function doText(n) {
    const p = n.parentElement;
    if (!p || SKIP.test(p.tagName) || p.closest("[data-raw]")) return;
    if (p.classList.contains("nm") && !p.closest(".emptytok") || p.classList.contains("pname") && p.hasAttribute("data-card")) return;     // a player's name
    const old = texts.get(n), src = old && old[1] === n.data ? old[0] : n.data;
    if (p.tagName === "OPTION" && !p.hasAttribute("value")) p.setAttribute("value", src.trim());   // its value stays
    const out = t(src, ctxOf(p), femOf(p));
    texts.set(n, [src, out]);
    if (out !== n.data) n.data = out;
  }
  function doAttr(el, a) {
    const v = el.getAttribute(a); if (!v || el.closest("[data-raw]")) return;
    const m = attrs.get(el) || {}, src = m[a] && m[a][1] === v ? m[a][0] : v, out = t(src, null, femOf(el));
    m[a] = [src, out]; attrs.set(el, m);
    if (out !== v) el.setAttribute(a, out);
  }
  function walk(root) {
    if (root.nodeType === 3) return doText(root);
    if (root.nodeType !== 1) return;
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    for (let n = root; n; n = w.nextNode()) {
      if (n.nodeType === 3) doText(n); else for (const a of ATTRS) if (n.hasAttribute(a)) doAttr(n, a);
    }
  }
  const seen = new MutationObserver(list => {
    for (const m of list) {
      if (m.type === "childList") m.addedNodes.forEach(n => n.isConnected && walk(n));
      else if (m.type === "characterData") doText(m.target);
      else doAttr(m.target, m.attributeName);
    }
  });
  for (const f of ["alert", "confirm", "prompt"]) { const old = window[f].bind(window); window[f] = (s, ...r) => old(t(String(s ?? "")), ...r); }

  // ---------------------------------------------------------------- the choice: a flag at the right of the header
  const FLAG = {
    pt: '<rect width="30" height="20" fill="#009b3a"/><path d="M15 2.4 27 10 15 17.6 3 10Z" fill="#fedf00"/><circle cx="15" cy="10" r="4.3" fill="#002776"/><path d="M10.9 9.1Q15.4 8.3 19 11.6" stroke="#fff" stroke-width=".9" fill="none"/>',
    en: '<rect width="30" height="20" fill="#012169"/><path d="M0 0 30 20M30 0 0 20" stroke="#fff" stroke-width="4"/><path d="M0 0 30 20M30 0 0 20" stroke="#c8102e" stroke-width="1.5"/><path d="M15 0V20M0 10H30" stroke="#fff" stroke-width="6.6"/><path d="M15 0V20M0 10H30" stroke="#c8102e" stroke-width="4"/>',
    es: '<rect width="30" height="20" fill="#aa151b"/><rect y="5" width="30" height="10" fill="#f1bf00"/><rect x="7" y="7.6" width="3.6" height="4.6" rx="1" fill="#aa151b"/>' };
  const flag = l => `<img class="lang-flag" src="/flags/${{ pt: "BR", en: "GB", es: "ES" }[l]}.svg" alt="">`;
  const box = document.getElementById("lang");
  function draw() {
    document.documentElement.lang = lang === "pt" ? "pt-BR" : lang;
    box.innerHTML = `<button id="lang-btn" class="ghost" aria-haspopup="listbox" aria-expanded="false" aria-label="${LANGS[lang]}">${flag(lang)}<b>${lang.toUpperCase()}</b><span class="lang-arrow">▾</span></button>
      <div id="lang-menu" role="listbox" hidden>${["pt", "en", "es"].map(l => `<button role="option" aria-selected="${l === lang}" class="${l === lang ? "on" : ""}" data-lang="${l}">${flag(l)}<b>${l.toUpperCase()}</b><span>${LANGS[l]}</span></button>`).join("")}</div>`;
    const btn = box.querySelector("#lang-btn"), menu = box.querySelector("#lang-menu");
    const open = on => { menu.hidden = !on; btn.setAttribute("aria-expanded", on); };
    btn.onclick = e => { e.stopPropagation(); open(menu.hidden); };
    menu.querySelectorAll("button").forEach(b => b.onclick = () => { open(false); if (b.dataset.lang !== lang) set(b.dataset.lang); });
    box.onkeydown = e => { if (e.key === "Escape") { open(false); btn.focus(); } };
  }
  document.addEventListener("click", e => { if (!box.contains(e.target)) { const m = box.querySelector("#lang-menu"); if (m && !m.hidden) { m.hidden = true; box.querySelector("#lang-btn").setAttribute("aria-expanded", false); } } });
  function set(l) {
    lang = l; localStorage.setItem("brfut.lang", l); missing.clear(); load(); draw();
    walk(document.documentElement);                       // everything on the page, from its English text
    document.dispatchEvent(new CustomEvent("langchange", { detail: l }));
  }
  function start() {
    load(); draw(); walk(document.documentElement);
    seen.observe(document.documentElement, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS });
  }
  // a text the server sends with its translations: { pt: ..., es: ... }
  function add(text, by) {
    for (const l in by) (more[l] = more[l] || {})[text] = by[l];
    if (by[lang]) for (const s of [[D, 0, 0, 0, cache], sets[1 - fem]]) if (s) { s[0].set(text, by[lang]); s[4].delete(text); }
  }
  return { start, set, t, add, missing, her, women: setWomen, get lang() { return lang; } };
})();
