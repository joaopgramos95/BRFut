"""Which kit each side wears in the user's match.

The user picks his own kit (home / away / third) on the pre-match screen, or leaves it to the kit man ("auto"):
at home the home kit; away, the home kit unless it clashes with the hosts', then the away kit, else the third. The opponent
then wears its home kit, unless that clashes with the user's choice: its away kit, then its third. Two kits clash
when their shirts' main colours are close (CLASH, a distance in RGB) or one's main colour is close to the other's
second colour on a shirt that is mostly that second colour (halves, quarters).

g.kit_pick = {"key": the fixture, "kit": "home" | "away" | "third"}: the choice holds for that match only.
Every other club, in every other match, wears its home kit.
"""
from __future__ import annotations

KITS = ("home", "away", "third")
CLASH = 120.0


def key(f) -> str:
    return f"{f.date.isoformat()}|{f.comp}|{f.home}|{f.away}"


def _rgb(h):
    h = (h or "#888888").lstrip("#")[:6].ljust(6, "8")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _dist(a, b) -> float:
    return sum((x - y) ** 2 for x, y in zip(_rgb(a), _rgb(b))) ** 0.5


def _colours(k):
    """The colours that cover the shirt: the main one, and the second where it covers about half."""
    if k is None:
        return []
    out = [k.shirt]
    if getattr(k, "pattern", "plain") in ("halves", "quarters", "stripes", "hoops", "diagonals") and k.shirt2:
        out.append(k.shirt2)
    return out


def clash(k1, k2) -> bool:
    if k1 is None or k2 is None:
        return False
    if _dist(k1.shirt, k2.shirt) < CLASH:
        return True
    return any(_dist(a, b) < CLASH * 0.7 for a in _colours(k1) for b in _colours(k2))


def _club(g, cid):
    return g.w.clubs.get(cid) if cid in getattr(g.w, "clubs", {}) else None


def user_fixture(g):
    """The user's match: the live one, else the next one."""
    lv = getattr(g, "live", None)
    if lv and lv.get("games"):
        try:
            return lv["games"][lv["user"]]["f"]
        except (KeyError, IndexError, TypeError):
            pass
    try:
        return g.next_user_fixture()
    except Exception:
        return None


def _auto(c, home: bool, against) -> str:
    """The first of the club's kits that does not clash with `against` (home first; a visitor's away before its
    third)."""
    order = ("home", "away", "third") if not home else ("home", "third", "away")
    for name in order:
        k = c.kits.get(name)
        if k is not None and not clash(k, against):
            return name
    return "home"


def choice(g, f=None):
    """The user's pick for the fixture ("auto" when he has not chosen)."""
    f = f or user_fixture(g)
    p = getattr(g, "kit_pick", None)
    if f is None or not p or p.get("key") != key(f):
        return "auto"
    return p.get("kit", "auto")


def wear(g, cid, f=None) -> str:
    """The kit club cid wears in the user's match (home for anyone not in it)."""
    f = f or user_fixture(g)
    c = _club(g, cid)
    if c is None or f is None or g.user not in (f.home, f.away) or cid not in (f.home, f.away):
        return "home"
    me = _club(g, g.user)
    opp_id = f.away if f.home == g.user else f.home
    opp = _club(g, opp_id)
    if me is None:
        return "home"
    mine = choice(g, f)
    if mine not in KITS or mine not in me.kits:
        mine = "home" if f.home == g.user else _auto(me, False, opp.kits.get("home") if opp else None)
    if cid == g.user:
        return mine
    return _auto(c, f.home == cid, me.kits.get(mine))


def pick(g, kit: str):
    f = user_fixture(g)
    if f is None:
        raise ValueError("There is no match to choose a kit for.")
    if kit == "auto":
        g.kit_pick = None
        return
    if kit not in KITS or kit not in g.w.clubs[g.user].kits:
        raise ValueError("No such kit.")
    g.kit_pick = {"key": key(f), "kit": kit}
