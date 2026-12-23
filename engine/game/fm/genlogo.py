"""Logos for the made-up sponsors (fm/namegen.company_name): a small emblem and the name, drawn as SVG from a hash of
the name, so a generated company looks printed on the shirt rather than typed on it. Real companies never get one
(is_generic); their logos come from data/brands. Files are cached in data/brands/genlogos/<slug>.svg."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "brands" / "genlogos"
VERSION = 1
PALETTES = [("#c62828", "#1a1a1a"), ("#1565c0", "#0d2a4a"), ("#2e7d32", "#123b16"), ("#ef6c00", "#3a2200"),
            ("#6a1b9a", "#24093a"), ("#00838f", "#06353a"), ("#ad1457", "#3d0820"), ("#f9a825", "#2b2b2b"),
            ("#283593", "#c62828"), ("#00695c", "#f9a825"), ("#4e342e", "#d84315"), ("#37474f", "#0288d1")]
FONTS = [("Arial, Helvetica, sans-serif", "900", "normal"), ("Georgia, 'Times New Roman', serif", "700", "normal"),
         ("'Trebuchet MS', Arial, sans-serif", "700", "italic"), ("Futura, 'Avenir Next', Arial, sans-serif", "700", "normal"),
         ("Arial, Helvetica, sans-serif", "700", "italic"), ("Rockwell, Georgia, serif", "700", "normal")]
_KNOWN: set = set()


def _hash(name: str) -> int:
    return int(hashlib.md5(name.encode("utf-8")).hexdigest(), 16)


def slug(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:60] + "_" + format(_hash(name) % 0xFFFF, "04x")


def initials(name: str) -> str:
    words = [w for w in re.findall(r"[^\W\d_]+", name) if len(w) > 2 or len(re.findall(r"[^\W\d_]+", name)) == 1]
    return ("".join(w[0] for w in words[:2]) or name[:1]).upper()


def _symbol(kind: int, c1: str, c2: str, ini: str) -> str:
    t = (f'<text x="30" y="{39 if len(ini) == 1 else 37}" text-anchor="middle" font-family="Arial, sans-serif" '
         f'font-weight="900" font-size="{26 if len(ini) == 1 else 20}" fill="#fff">{escape(ini)}</text>')
    shapes = [
        f'<circle cx="30" cy="30" r="26" fill="{c1}"/><circle cx="30" cy="30" r="21" fill="none" stroke="#fff" stroke-width="2"/>',
        f'<polygon points="30,3 54,16.5 54,43.5 30,57 6,43.5 6,16.5" fill="{c1}"/>',
        f'<path d="M8 6 H52 V30 C52 44 42 52 30 57 C18 52 8 44 8 30 Z" fill="{c1}"/>',
        f'<rect x="8" y="8" width="44" height="44" rx="4" fill="{c1}" transform="rotate(45 30 30)"/>',
        f'<rect x="5" y="5" width="50" height="50" rx="12" fill="{c1}"/><rect x="5" y="40" width="50" height="15" rx="0" fill="{c2}" opacity=".35"/>',
        f'<circle cx="30" cy="30" r="26" fill="{c2}"/><path d="M30 4 A26 26 0 0 1 30 56 Z" fill="{c1}"/>',
        f'<polygon points="30,2 37,21 57,21 41,33 47,53 30,41 13,53 19,33 3,21 23,21" fill="{c1}"/>',
        f'<path d="M6 54 C6 24 24 6 54 6 C54 36 36 54 6 54 Z" fill="{c1}"/>',
    ]
    s = shapes[kind % len(shapes)]
    return s + ("" if kind % len(shapes) in (6,) else t)


def svg(name: str) -> str:
    h = _hash(name)
    c1, c2 = PALETTES[h % len(PALETTES)]
    family, weight, style = FONTS[(h >> 8) % len(FONTS)]
    kind = (h >> 16) % 8
    layout = (h >> 24) % 3                          # 0: emblem + name; 1: name in a band; 2: emblem over name
    text = name.upper() if (h >> 28) % 2 else name
    n = max(3, len(text))
    if layout == 1:
        w = 24 + n * 15
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 60" width="{w * 2}" height="120">'
                f'<rect x="2" y="6" width="{w - 4}" height="48" rx="8" fill="{c1}"/>'
                f'<rect x="2" y="44" width="{w - 4}" height="10" rx="0" fill="{c2}" opacity=".45"/>'
                f'<text x="{w / 2}" y="39" text-anchor="middle" font-family="{family}" font-weight="{weight}" '
                f'font-style="{style}" font-size="27" fill="#fff" textLength="{w - 24}" lengthAdjust="spacingAndGlyphs">'
                f'{escape(text)}</text></svg>')
    if layout == 2:
        w = max(80, 10 + n * 11)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 96" width="{w * 2}" height="192">'
                f'<g transform="translate({w / 2 - 30} 0)">{_symbol(kind, c1, c2, initials(name))}</g>'
                f'<text x="{w / 2}" y="88" text-anchor="middle" font-family="{family}" font-weight="{weight}" '
                f'font-style="{style}" font-size="22" fill="{c2}" textLength="{min(w - 6, n * 12.5)}" '
                f'lengthAdjust="spacingAndGlyphs">{escape(text)}</text></svg>')
    w = 70 + n * 16
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 60" width="{w * 2}" height="120">'
            f'{_symbol(kind, c1, c2, initials(name))}'
            f'<text x="68" y="41" font-family="{family}" font-weight="{weight}" font-style="{style}" font-size="30" '
            f'fill="{c2}" textLength="{n * 15.5}" lengthAdjust="spacingAndGlyphs">{escape(text)}</text></svg>')


def known_real(market) -> set:
    """Every name the game knows as a real company (catalogue, real deals, company pools, kit makers)."""
    if not _KNOWN:
        from . import commercial
        _KNOWN.update(commercial.international())
        for d in market.club_deals.values():
            for v in d.values():
                n = commercial.clean_partner(v) if isinstance(v, str) else None
                if n:
                    _KNOWN.add(n)
        for comps in market.companies.values():
            _KNOWN.update(c["name"] for c in comps)
        _KNOWN.update(k["name"] for k in market.kit_makers)
    return _KNOWN


def is_generic(market, name: str) -> bool:
    return bool(name) and name not in known_real(market) and not market.logo(name)


def file_for(name: str) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / f"v{VERSION}_{slug(name)}.svg"
    if not p.exists():
        p.write_text(svg(name), encoding="utf-8")
    return p
