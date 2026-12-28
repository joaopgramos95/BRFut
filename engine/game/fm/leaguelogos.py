"""The leagues' logos (asked for by the user, 2026-12-27): one per league and state division, men's and women's.

The pictures are in data/leagues; data/scope/league_logos.json says for each competition id which picture it has, where it
came from, and "plate": true when the logo is drawn in dark ink and needs a light ground behind it on the game's dark
screens. The U20 leagues ("U20-BRA-A") use the logo of the clubs' own. A competition without one shows its name only.

The cups are here too (2026-12-27): national, continental and national-team cups, the U20 ones and the optional tournaments,
the invented ones (the city cups, the State Champions Trophy, ...) with a logo drawn after the neighbouring competitions
(scripts/cup_logos). candidates() says which entries can stand for a competition; static/leagues.js does the same."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "data" / "leagues"
_BOOK = None


def book() -> dict:
    """competition id -> {"file", "plate", "from"}, only those whose picture is on disk."""
    global _BOOK
    if _BOOK is None:
        p = ROOT / "data" / "scope" / "league_logos.json"
        d = json.load(open(p, encoding="utf-8")) if p.exists() else {}
        _BOOK = {k: e for k, e in d.items() if k != "_note" and (FOLDER / e["file"]).exists()}
    return _BOOK


def candidates(comp: str, women: bool = False) -> list:
    """The entries that can stand for a competition, the best first: its own ("U20-CUP-ENG-FAC", the FA Youth Cup), then the
    one it comes from (a U20 cup its senior cup, a play-off its league, "WORLDCUP-2030" the World Cup). In a women's career
    the tournaments that share the men's id ("WORLDCUP") have an entry of their own ("W!WORLDCUP")."""
    k = re.sub(r"-(?:19|20)\d\d$", "", (comp or "").split("#")[0])
    out = [k, re.sub(r"^(?:U20-CUP-|U20-|PO-)", "", k)]
    return (["W!" + x for x in out] if women else []) + out


def path(comp: str, women: bool = False) -> Path | None:
    e = next((book()[k] for k in candidates(comp, women) if k in book()), None)
    return FOLDER / e["file"] if e else None


def listing() -> dict:
    """What the page needs to draw them: id -> 1 when the logo stands on a light plate, else 0."""
    return {k: int(bool(e.get("plate"))) for k, e in book().items()}
