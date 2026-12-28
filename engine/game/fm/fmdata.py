"""Figures read from Football Manager, where the user has put them: data/fm/attributes.csv.

One row a player: his id in the game (scripts/fm_attributes.py writes it) or his name with dob (YYYY-MM-DD) or club, then
any of fm/mind.py's attributes under its own name, on Football Manager's 1-20 scale. A name alone is never enough.
Without the file nothing changes. A column "+name" holds instead points of the game's own scale above or below what is
usual for a player of his level (fm/mind.py: usual_of): his figure then grows with him, and Football Manager's different
scale (a keeper's flair, the best players' lower figures) does not weigh on anybody's strength.
"""
from __future__ import annotations

import csv
import re
import unicodedata
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "data" / "fm" / "attributes.csv"
_ROWS = None


def norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def to99(v: float) -> float:
    """Football Manager's 1-20 on the game's scale: 10 is an average professional (55), 20 the best there is (95)."""
    return max(5.0, min(97.0, 15.0 + 4.0 * float(v)))


def _load() -> dict:
    global _ROWS
    if _ROWS is None:
        rows = {}              # (kept to itself until it is complete: the server reads it in the background)
        if FILE.exists():
            from .mind import KEYS
            with FILE.open(encoding="utf-8", newline="") as fh:
                for r in csv.DictReader(fh):
                    got = {k: to99(r[k]) for k in KEYS if (r.get(k) or "").strip()}
                    got.update({k: float(v) for k, v in r.items() if k and k[0] == "+" and v})
                    if not got:
                        continue
                    if r.get("id"):
                        rows[r["id"]] = got
                        continue
                    n = norm(r.get("name"))
                    if r.get("dob"):
                        rows[n, r["dob"]] = got
                    if r.get("club"):
                        rows[n, norm(r["club"])] = got
        _ROWS = rows
    return _ROWS


def known(p):
    rows = _load()
    if not rows:
        return None
    got = rows.get(p.id)
    if got:
        return got
    n = norm(p.name)
    dob = str(getattr(p, "dob", "") or "")
    return rows.get((n, dob)) if dob else rows.get((n, norm(getattr(p, "club_name", "") or "")))
