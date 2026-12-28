"""Uniforms: the real kits read from colours-of-football.com's drawings, else the club colours.

Data. scripts/cof_index.py lists, for the clubs of the leagues the game draws real kits for, each club's newest home /
away / third kit drawing on colours-of-football.com; scripts/cof_kits.py reads those drawings (in memory, nothing is
stored but the description) into data/raw/cof/kits.json: per kit the shirt body as horizontal or vertical colour runs
(hoops, stripes, chest bands) or a diagonal sash, and the sleeves', shorts', socks' and trim colours. The page draws
that design (fm/web/static/kit.js, Kit.design); the game's own patterns are for the user's kits and for clubs the
site does not have, whose kits come from the club colours.
"""
from __future__ import annotations

import copy
import json
from dataclasses import asdict
from pathlib import Path

from .model import Kit

ROOT = Path(__file__).resolve().parents[2]
COF_KITS = ROOT / "data" / "raw" / "cof" / "kits.json"
PATTERNS = ("plain", "stripes", "hoops", "halves", "sash", "diagonal", "diagonals", "pinstripes", "chevron", "quarters",
            "sides")
# sash: a narrow band from the (viewer's) left shoulder; diagonal: a wide band from the right shoulder to the left hip,
# as Vasco's; diagonals: parallel diagonal stripes at the same slant.
VERSION = 4                       # 4: real sashes from the right shoulder use the "diagonal" pattern
# Clubs that wear their own emblem, not the crest, on the shirt: (country, name) -> emblem drawn by kit.js ("" = none):
# Flamengo's stylised CRF monogram, Vasco's Cruz de Malta.
NO_CREST = {("Brazil", "Flamengo"): "crf", ("Brazil", "Vasco"): "cross"}
EMBLEMS_VERSION = 1               # 1: Flamengo's kits get the CRF monogram
OWN_KITS = (ROOT / "data" / "scope" / "club_kits.json", ROOT / "data" / "legends" / "kits.json")
_cache: dict | None = None
_own: dict | None = None


def load_cof() -> dict:
    """club id -> {"home"/"away"/"third": the drawing's description} (data/raw/cof/kits.json)."""
    global _cache
    if _cache is None:
        _cache = json.loads(COF_KITS.read_text(encoding="utf-8")) if COF_KITS.exists() else {}
    return _cache


def own() -> dict:
    """club id -> {"colors", "home"/"away"/"third": Kit fields}: real clubs' kits read by hand from photos of
    their shirts (data/scope/club_kits.json) and fictional clubs' as the film or series shows them."""
    global _own
    if _own is None:
        _own = {}
        for path in OWN_KITS:
            if path.exists():
                _own.update(json.loads(path.read_text(encoding="utf-8")))
        _own.pop("_note", None)
    return _own


def _contrast(hexcolor: str) -> str:
    h = (hexcolor or "#888888").lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#000000" if 0.299 * r + 0.587 * g + 0.114 * b > 150 else "#ffffff"


def _main_colours(body: dict) -> tuple:
    """(main colour, second colour or None) of a described shirt body."""
    if body.get("type") == "sash":
        return body["colour"], body["sash"]
    if body.get("runs"):
        share: dict = {}
        rs = body["runs"]
        for i, (a, col) in enumerate(rs):
            share[col] = share.get(col, 0) + ((rs[i + 1][0] if i + 1 < len(rs) else 1) - a)
        order = sorted(share, key=share.get, reverse=True)
        return order[0], (order[1] if len(order) > 1 else None)
    return body.get("colour", "#ffffff"), None


def from_cof(a: dict, default: tuple) -> Kit:
    body = {k: v for k, v in (a.get("body") or {}).items() if k != "conf"}
    main, second = _main_colours(body)
    pattern = {"h": "hoops", "v": "stripes", "sash": "sash"}.get(body.get("type"), "plain")
    if pattern == "sash" and body.get("x0", 0) > body.get("x1", 0):      # from the right shoulder (Vasco)
        pattern = "diagonal"
    trim = a.get("trim") or second or _contrast(main)
    return Kit(shirt=main, shirt2=second or trim, pattern=pattern, sleeves=a.get("sleeves") or main,
               shorts=a.get("shorts") or default[1], socks=a.get("socks") or main, trim=trim,
               number=_contrast(main), design=body if body.get("type") in ("h", "v", "sash") else None)


def _plain(shirt: str, other: str) -> Kit:
    return Kit(shirt=shirt, shirt2=other, sleeves=shirt, shorts=other, socks=shirt, trim=other,
               number=_contrast(shirt))


def initial(club, cof: dict | None):
    """The club's kits: the real ones where the site has them, else made from the club colours."""
    c1, c2 = club.colors
    for name, default in (("home", (c1, c2)), ("away", (c2, c1)), ("third", ("#222222", c1))):
        a = (cof or {}).get(name)
        club.kits[name] = from_cof(a, default) if a and a.get("body") else _plain(*default)
    for name, fields in (own().get(getattr(club, "id", None)) or {}).items():
        if name in ("home", "away", "third"):
            club.kits[name] = Kit(**copy.deepcopy(fields))
    emblem = NO_CREST.get((getattr(club, "country", None), getattr(club, "name", None)))
    if emblem is not None:
        for k in club.kits.values():
            k.crest_on, k.emblem = False, emblem
    if cof and (cof.get("home") or {}).get("body"):          # the club colours, from the real home kit
        h = club.kits["home"]
        club.colors = (h.shirt, h.shirt2 if h.shirt2 != h.shirt else h.shorts)


def fresh(club) -> dict:
    """The club's kits as the data has them (the club itself is not changed)."""
    probe = type("C", (), {"id": club.id, "colors": club.colors, "kits": {}, "country": club.country, "name": club.name})()
    initial(probe, load_cof().get(club.id))
    return probe.kits


def renew(club, colors):
    """The club takes these colours and the kits made from them; a kit the user has edited stays."""
    club.colors = tuple(colors)
    for name, kit in fresh(club).items():
        if name not in club.kits or not getattr(club.kits[name], "custom", False):
            club.kits[name] = kit


def migrate(game):
    """Saves made before the colours-of-football kits: every kit the user has not edited becomes the real one."""
    _migrate_emblems(game)
    if getattr(game, "kits_version", 0) >= VERSION:
        return
    cof = load_cof()
    if not cof:                       # the kit data is not there yet: keep the kits, migrate once it is
        return
    for cid, c in game.w.clubs.items():
        new = fresh(c)
        for name, kit in new.items():
            old = c.kits.get(name)
            if old is None or not getattr(old, "custom", False):
                c.kits[name] = kit
        if (cof.get(cid) or {}).get("home", {}).get("body"):
            h = c.kits["home"]
            if not getattr(h, "custom", False):
                c.colors = (h.shirt, h.shirt2 if h.shirt2 != h.shirt else h.shorts)
    game.kits_version = VERSION


def _migrate_emblems(game):
    """Saves made before a club's chest emblem was drawn: its kits that wear no crest get the emblem (once, so an
    emblem the user takes off in the kit editor stays off)."""
    if getattr(game, "emblems_version", 0) >= EMBLEMS_VERSION:
        return
    for c in game.w.clubs.values():
        emblem = NO_CREST.get((getattr(c, "country", None), getattr(c, "name", None)))
        if emblem:
            for k in c.kits.values():
                if not getattr(k, "crest_on", True) and not getattr(k, "emblem", ""):
                    k.emblem = emblem
    game.emblems_version = EMBLEMS_VERSION


def to_json(k: Kit) -> dict:
    d = asdict(k)
    d.pop("wiki", None)
    d.pop("pattern2", None)
    d["crest_on"] = getattr(k, "crest_on", True)
    d["emblem"] = getattr(k, "emblem", "")
    d["design"] = getattr(k, "design", None)
    return d
