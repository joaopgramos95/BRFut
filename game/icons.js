// BRFut's icons and flags, instead of emoji: one drawing style everywhere (24 x 24, round 1.8 line in the text's own colour, like the
// main menu's tiles). ic("trophy") is the icon; flagImg(code) a country's flag (flags/*.svg, see flags/CREDITS.txt).
const IC = {
  ball: '<circle cx="12" cy="12" r="9"/><path d="m12 7.6 4.2 3-1.6 4.9H9.4l-1.6-4.9ZM12 3v4.6M20.5 9.3l-4.3 1.3M17.2 19.3l-2.6-3.8M6.8 19.3l2.6-3.8M3.5 9.3l4.3 1.3"/>',
  yellow: '<rect class="f" x="6" y="3" width="12" height="18" rx="2.2"/>',
  blue: '<rect class="f" x="6" y="3" width="12" height="18" rx="2.2"/>',
  red: '<rect class="f" x="6" y="3" width="12" height="18" rx="2.2"/>',
  injury: '<rect x="3.5" y="3.5" width="17" height="17" rx="4.5"/><path d="M12 8v8M8 12h8"/>',
  sub: '<path d="M4 8.5h14M14.5 5 18 8.5 14.5 12M20 15.5H6M9.5 12 6 15.5 9.5 19"/>',
  medal: '<circle cx="12" cy="15" r="6"/><path d="M8.5 10 5 3h4.5L12 8l2.5-5H19l-3.5 7"/><path class="f" d="m12 11.8 1 2.1 2.3.3-1.7 1.6.4 2.3-2-1.1-2 1.1.4-2.3-1.7-1.6 2.3-.3Z"/>',
  glove: '<path d="M7.5 21v-4.5L4.6 13a1.7 1.7 0 0 1 2.6-2.2l1 1.1V5.2a1.4 1.4 0 0 1 2.8 0V4.4a1.4 1.4 0 0 1 2.8 0v.8a1.4 1.4 0 0 1 2.8 0v1.4a1.4 1.4 0 0 1 2.8 0V14c0 1.4-.7 2.4-1.4 3.2V21ZM7.5 18.2h10.5"/>',
  target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4.5"/><circle class="f" cx="12" cy="12" r="1"/>',
  miss: '<circle cx="12" cy="12" r="9"/><path d="m8.8 8.8 6.4 6.4M15.2 8.8l-6.4 6.4"/>',
  chance: '<circle cx="12" cy="12" r="9" stroke-dasharray="3.4 3.67"/><circle class="f" cx="12" cy="12" r="2"/>',
  trophy: '<path d="M7 4h10v5a5 5 0 0 1-10 0ZM7 6H3v1a4 4 0 0 0 4 4M17 6h4v1a4 4 0 0 1-4 4M12 14v4M8 20h8M10 18h4"/>',
  fire: '<path d="M12 3c.6 3.4 5.5 5.6 5.5 10.8A5.6 5.6 0 0 1 12 20.5a5.6 5.6 0 0 1-5.5-6.2c0-2.3 1.2-3.8 2.3-5 .3 1.5.9 2.3 1.8 2.7C10.2 8.7 10.6 5.4 12 3Z"/><path d="M12 20.5c-1.6 0-2.6-1.2-2.6-2.6 0-1.5 1.4-2.2 2.6-3.7 1.2 1.5 2.6 2.2 2.6 3.7 0 1.4-1 2.6-2.6 2.6Z"/>',
  swords: '<path d="M5 4h3l9.5 9.5M19 4h-3l-3.2 3.2M9.7 10.3 6.5 13.5M5 4v3l3 3M19 4v3L9.5 16.5M14.5 16.5l4-4M16.5 14.5 20 18l-2 2-3.5-3.5M5.5 12.5l4 4M7.5 14.5 4 18l2 2 3.5-3.5"/>',
  tie: '<path d="M9.5 3h5l-1.2 4h-2.6ZM10.7 7 8 16.5l4 4.5 4-4.5L13.3 7"/>',
  training: '<path d="M8 12h8M6 6.5h2v11H6ZM16 6.5h2v11h-2ZM3 9.5v5M21 9.5v5"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.7 2.5 4 5.5 4 9s-1.3 6.5-4 9c-2.7-2.5-4-5.5-4-9s1.3-6.5 4-9Z"/>',
  star: '<path d="m12 3.5 2.6 5.4 5.9.8-4.3 4.1 1 5.9-5.2-2.8-5.2 2.8 1-5.9-4.3-4.1 5.9-.8Z"/>',
  people: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.3-4 2.8-6 6.5-6s6.2 2 6.5 6M15.5 4.8a3.5 3.5 0 0 1 0 6.4M17.5 14.4c2.4.6 3.8 2.5 4 5.6"/>',
  briefcase: '<rect x="3" y="7.5" width="18" height="12" rx="2"/><path d="M9 7.5V5.5A1.5 1.5 0 0 1 10.5 4h3A1.5 1.5 0 0 1 15 5.5v2M3 12.5h18M12 11.5v2"/>',
  board: '<path d="M3.5 9 12 4l8.5 5ZM5.5 9v8M10 9v8M14 9v8M18.5 9v8M4 17h16M3 20h18"/>',
  scout: '<circle cx="7" cy="15.5" r="4"/><circle cx="17" cy="15.5" r="4"/><path d="M11 15.5h2M3.3 14 5.5 6.5A2 2 0 0 1 9.5 7v5.5M20.7 14l-2.2-7.5a2 2 0 0 0-4 .5v5.5M9.5 9h5"/>',
  sprout: '<path d="M12 20.5V11M12 13.5c0-3.7-2.4-6-7.5-6 0 4.2 2.6 6.5 7.5 6ZM12 11c0-4 2.5-6.5 7.5-6.5 0 4.5-2.7 6.9-7.5 6.5Z"/>',
  pitch: '<rect x="3" y="5" width="18" height="14" rx="1.5"/><path d="M12 5v14M3 9.5h2.5v5H3M21 9.5h-2.5v5H21"/><circle cx="12" cy="12" r="2.4"/>',
  boot: '<path d="M4 6v9.5h16.5c0-3-2-4.3-5-4.8L11 6.5 9.5 8 7 6ZM5.5 15.5V18M10 15.5V18M14.5 15.5V18M19 15.5V18"/>',
  stadium: '<ellipse cx="12" cy="9.5" rx="9" ry="4"/><path d="M3 9.5V15c0 2.3 4 4 9 4s9-1.7 9-4V9.5M8.5 13.2v5.4M15.5 13.2v5.4"/><ellipse cx="12" cy="9.5" rx="4" ry="1.4"/>',
  book: '<path d="M12 6.5C10 4.8 7 4.3 3.5 4.5v13.5c3.5-.2 6.5.3 8.5 2 2-1.7 5-2.2 8.5-2V4.5C17 4.3 14 4.8 12 6.5ZM12 6.5V20"/>',
  coin: '<circle cx="12" cy="12" r="9"/><path d="M15.3 8.7a4.3 4.3 0 1 0 0 6.6M7.5 11h5M7.5 13.2h4.5"/>',
  clock: '<circle cx="12" cy="13.5" r="7.5"/><path d="M12 9.5v4l2.5 1.5M10 3h4M12 3v3M18 6.5l1.5 1.5"/>',
  play: '<path class="f" d="M8 5.2v13.6a.8.8 0 0 0 1.2.7l10.4-6.8a.8.8 0 0 0 0-1.4L9.2 4.5a.8.8 0 0 0-1.2.7Z"/>',
  pause: '<rect class="f" x="6.5" y="4.5" width="4" height="15" rx="1.2"/><rect class="f" x="13.5" y="4.5" width="4" height="15" rx="1.2"/>',
  sound: '<path d="M4 9.5v5h3.5L12 18.5v-13L7.5 9.5ZM15.5 9a4.2 4.2 0 0 1 0 6M18 6.5a7.8 7.8 0 0 1 0 11"/>',
  mute: '<path d="M4 9.5v5h3.5L12 18.5v-13L7.5 9.5ZM16 9.7l4.6 4.6M20.6 9.7 16 14.3"/>',
  close: '<path d="m6.5 6.5 11 11M17.5 6.5l-11 11"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  dot: '<circle class="f" cx="12" cy="12" r="2.5"/>',
};
function ic(name, title) {
  return `<svg class="ic ic-${name}" viewBox="0 0 24 24"${title ? ` role="img" aria-label="${title}"` : ' aria-hidden="true"'}>${title ? `<title>${title}</title>` : ""}${IC[name] || IC.dot}</svg>`;
}
// f: a country's code ("BR", "GB-ENG") as the server sends it, or the emoji an older save kept
function flagCode(f) {
  if (/^[A-Z]{2}(-[A-Z]{3})?$/.test(f)) return f;
  const c = [...f].map(x => x.codePointAt(0));
  if (c[0] === 0x1F3F4) return "GB-" + c.slice(3, -1).map(x => String.fromCharCode(x - 0xE0000)).join("").toUpperCase();
  return c.length >= 2 && c[0] >= 0x1F1E6 && c[0] <= 0x1F1FF ? String.fromCharCode(c[0] - 0x1F1E6 + 65, c[1] - 0x1F1E6 + 65) : "none";
}
const flagImg = f => f ? `<img class="fl" src="/flags/${flagCode(f)}.svg" alt="">` : "";
