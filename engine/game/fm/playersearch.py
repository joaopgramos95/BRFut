"""The player search: Transfers › Find players, Transfers › Free agents and the Clubs tab.

Every player who matches is counted and can be reached, page by page, and any column sorts the whole result (not only
the page on screen). Nothing here changes the game.
"""
from __future__ import annotations

from . import nations, scouting, search, transfers
from .positions import LINE, alts, detail

PER_PAGE = (25, 50, 100)
LINES = ("GK", "DF", "MF", "FW")
POS_ORDER = {p: i for i, p in enumerate(
    ("GK", "RB", "RWB", "CB", "LB", "LWB", "CDM", "CM", "CAM", "RM", "LM", "RW", "LW", "CF", "ST"))}
UP_FIRST = ("name", "pos", "age", "club", "ask", "until")     # the way a column sorts at the first click


def nation(p) -> str:
    return nations.canonical(p.nationality) or p.nationality or ""


def options(g) -> dict:
    """The choices of the filters: the countries that have clubs with players, the nations that have players."""
    return {"countries": sorted({c.country for c in g.w.clubs.values()
                                 if c.country and c.player_ids and not transfers.is_nat(c.id)}),
            "nations": sorted({n for n in (nations.canonical(p.nationality) for p in g.w.players.values()
                                           if not p.retired) if n})}


def _span(pv) -> tuple:
    """The potential as shown, a number or 'lo–hi', as (lo, hi)."""
    if isinstance(pv, (int, float)):
        return pv, pv
    lo, hi = str(pv).split("–")
    return int(lo), int(hi)


def asking_prices(g, players) -> dict:
    """player id -> what his club asks of the user (transfers.asking_price), with each squad sorted only once."""
    top, out = {}, {}
    for p in players:
        if p.club_id not in top:
            top[p.club_id] = {q.id for q in sorted(g.w.squad(p.club_id), key=lambda q: -q.rating)[:5]}
        out[p.id] = transfers.asking_price(g, p.id, key=p.id in top[p.club_id])
    return out


def find(g, arg, among=None) -> dict:
    """One page of the players who match. `arg(name)` gives a text ('' when missing):
    q (part of a name), who ('' everybody, 'clubs' no free agents, 'free' only free agents), mine ('1': the user's
    players too), pos (a line or a position, his main one or another he plays), amin/amax (age), omin/omax (overall),
    pmin/pmax (potential as the user knows it: a range matches when it overlaps), vmin/vmax (value), askmax (asking
    price; a free agent costs nothing), nat, country (of his club), expiring ('1': his contract ends this season);
    sort (a column), dir ('up' or 'down'), page (from 1), per (rows in a page).
    among: look only among these players, the user's own included, and without prices (the call-ups: fm/natjob.py)."""
    def num(k):
        try:
            x = float(arg(k))
            return x if x == x else None
        except ValueError:
            return None

    text, who, pos, ctry = arg("q"), arg("who"), arg("pos"), arg("country")
    mine, expiring = arg("mine") == "1", arg("expiring") == "1"
    nat = nations.canonical(arg("nat")) or arg("nat")
    amin, amax, omin, omax = num("amin"), num("amax"), num("omin"), num("omax")
    pmin, pmax, vmin, vmax, askmax = num("pmin"), num("pmax"), num("vmin"), num("vmax"), num("askmax")
    if who == "free":                       # these say something about a club
        expiring, ctry, askmax = False, "", None
    user = g.user or None
    out = []
    for p in g.w.players.values() if among is None else among:
        if p.retired:
            continue
        cid = p.club_id
        if cid is None:
            if who == "clubs" or ctry or expiring:
                continue
        elif who == "free" or among is None and ((cid == user and not mine) or transfers.is_nat(cid)):
            continue
        if amin is not None and (p.age is None or p.age < amin) or amax is not None and (p.age is None or p.age > amax):
            continue
        if omin is not None and round(p.rating) < omin or omax is not None and round(p.rating) > omax:
            continue
        if vmin is not None and p.value_eur < vmin or vmax is not None and p.value_eur > vmax:
            continue
        if pos and (LINE[detail(p)] != pos if pos in LINES else detail(p) != pos and pos not in alts(p)):
            continue
        if expiring and p.contract_until > g.year:
            continue
        if nat and nation(p) != nat:
            continue
        if ctry and g.w.clubs[cid].country != ctry:
            continue
        if text and not search.score(text, [p.name]):
            continue
        if pmin is not None or pmax is not None:
            lo, hi = _span(scouting.potential_view(g, p))
            if pmin is not None and hi < pmin or pmax is not None and lo > pmax:
                continue
        out.append(p)

    sort = arg("sort") or "rating"
    priced = lambda ps: {} if among is not None else asking_prices(g, [p for p in ps if p.club_id is not None and p.club_id != user and not p.loan])
    asks = priced(out) if askmax is not None or sort == "ask" else None
    if askmax is not None:
        out = [p for p in out if p.club_id is None or p.id in asks and asks[p.id] <= askmax]
    free = lambda p: p.club_id is None
    keys = {"name": lambda p: search.fold(p.name), "pos": lambda p: POS_ORDER.get(detail(p), 99), "age": lambda p: p.age,
            "rating": lambda p: p.rating, "potential": lambda p: (sum(_span(scouting.potential_view(g, p))) / 2),
            "club": lambda p: None if free(p) else search.fold(g.w.clubs[p.club_id].name),
            "value": lambda p: p.value_eur, "wage": lambda p: p.wage,
            "ask": lambda p: 0 if free(p) else asks.get(p.id),          # no price: the user's own players, and those on loan
            "until": lambda p: None if free(p) else p.contract_until}
    if sort not in keys:
        sort = "rating"
    down = (arg("dir") or ("up" if sort in UP_FIRST else "down")) == "down"
    out.sort(key=lambda p: (-p.rating, search.fold(p.name), p.id))      # equal ones: the best first, always in one order
    known = [(keys[sort](p), p) for p in out]
    ranked = [x for x in known if x[0] is not None]
    ranked.sort(key=lambda x: x[0], reverse=down)
    out = [p for _, p in ranked] + [p for k, p in known if k is None]   # those without one come last both ways

    per = int(num("per") or 50)
    per = per if per in PER_PAGE else 50
    pages = max(1, -(-len(out) // per))
    page = min(pages, max(1, int(num("page") or 1)))
    rows = out[(page - 1) * per:page * per]
    if asks is None:
        asks = priced(rows)
    return {"total": len(out), "page": page, "pages": pages, "per": per, "sort": sort, "dir": "down" if down else "up",
            "rows": [{"id": p.id, "name": p.name, "pos": detail(p), "alts": [a for a in alts(p) if a != detail(p)],
                      "age": p.age, "rating": round(p.rating),
                      "potential": scouting.potential_view(g, p), "value": round(p.value_eur), "nat": nation(p),
                      "club_id": p.club_id, "mine": bool(user) and p.club_id == user, "loan": bool(p.loan), "ask": asks.get(p.id),
                      "until": None if free(p) else p.contract_until, "expiring": not free(p) and p.contract_until <= g.year,
                      "listed": p.listed or "", "wage": round(p.wage or 0),
                      **({} if among is None else {"line": p.position, "injured": p.injured_days})} for p in rows]}
