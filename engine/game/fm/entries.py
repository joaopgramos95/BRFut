"""Who plays the optional cups (2026-12-31). A club may leave one out when its season is too crowded, or send its second team
or its U20 side; the next club in line takes a place left free.

The cups: the optional tournaments (fm/extras.py) and the federation cups (fm/regional.py). A club puts them in this order
(ORDER): continental, national, regional (several states), state, city, the Torneio Início; one club in twenty has another order.

AI clubs decide when a cup is drawn. `weight` counts the matches a season asks of a club: those drawn, and each knockout round
still ahead at half the chance of the one before. While the cups it likes better and this one fit under its `limit` (about 57 to
68 matches for a big squad, less for a small one; SLACK more for a continental or national cup) it sends its first team. Past that, PLAY_ALL of the clubs still enter everything, mostly
with the second team or the U20 side; the others stay out. The EFL Trophy is compulsory for its clubs, as in reality: they never
stay out, but may send another side. A cup is never left with too few clubs: whoever would leave it short sends another side.

The user's club is entered in everything; until the first match of a cup the manager can withdraw it (and enter it again), and
he can change who plays at any time (Calendar, fm/web/static/entries.js).

g.entries = {"year", "salt", "out": {cup: [clubs that stay out]}, "side": {cup: {AI club: "first" | "second" | "u20"}},
             "gone": {cup: {"name", "start"}} for the cups the user left}
"""
from __future__ import annotations

import random
from collections import defaultdict
from datetime import date

from .extras import PREFIX

CITY, EFL, STATES48 = PREFIX + "CITY-", PREFIX + "EFLT", PREFIX + "STATES"
ORDER = ["X-MERCOSUL", "X-SUPERCOPA", "X-CONMEBOL", "X-CWC", "X-INTERTOTO", STATES48, EFL, "BRA-NE", "BRA-NORTE", "BRA-COESTE",
         "BRA-SSE", "X-RIOSP", "X-SULMINAS", "BRA-RIO", "BRA-PAULISTA", "BRA-FGF", CITY, "X-INICIO"]
LEVELS = ["continental"] * 5 + ["national"] * 2 + ["regional"] * 6 + ["state"] * 3 + ["city", "opening"]
PLAY_ALL = 0.6                                   # share of clubs that enter everything, however crowded the season
ODD = 0.05                                       # share of clubs with an order of their own
SIDES = {True: (("second", 0.60), ("u20", 0.32), ("first", 0.08)),         # past the limit: a continental, national or regional cup
         False: (("second", 0.35), ("u20", 0.57), ("first", 0.08))}        # and a smaller one
SLACK = {"continental": 6, "national": 3}        # matches beyond its limit a club takes on for these
CROWDED = 64                                     # the user's club: about this many matches (a small squad: fewer)


def key(cid) -> str:
    return CITY if str(cid).startswith(CITY) else cid


def is_optional(cid) -> bool:
    return key(cid) in ORDER


def level(cid) -> str:
    return LEVELS[ORDER.index(key(cid))]


def state(g) -> dict:
    s = getattr(g, "entries", None)
    if s is None or s["year"] != g.year:
        s = g.entries = {"year": g.year, "salt": s["salt"] if s else random.Random(repr(g.rng.getstate())).getrandbits(32),
                         "out": {}, "side": {}, "gone": {}}
    return s


def reset(g):
    """The season's cups are about to be drawn (again): nobody has decided anything yet."""
    salt = state(g)["salt"]
    g.entries = None
    g.entries = {"year": g.year, "salt": salt, "out": {}, "side": {}, "gone": {}}


def out(g, cid) -> set:
    """The clubs that stay out of cup cid this season: its draw (fm/extras.py, fm/regional.py) passes over them."""
    return set(state(g)["out"].get(cid, ()))


# ------------------------------------------------------------------------------------------------ how crowded a season is
def weight(comp, club: str) -> float:
    """The matches comp asks of club this season (see the top)."""
    from .competition import KnockoutStage
    n = float(sum(club in (f.home, f.away) for f in comp.fixtures))
    chance = 1.0
    for st in comp.stages:
        if not isinstance(st, KnockoutStage):
            groups = getattr(st, "groups", None) or []
            mine = next((x for x in groups if club in x), None)
            if mine and getattr(st, "advance", 0):
                chance = min(1.0, st.advance / len(mine))
            continue
        if getattr(st, "winner", None):
            continue
        first, p = 0, chance
        if st.fixtures:
            if any(club in lost for lost in st.eliminated):
                continue
            drawn = [f.round for f in st.fixtures if club in (f.home, f.away)]
            if not drawn and club not in st.clubs:
                continue
            first = max(drawn) + 1 if drawn else 0
            p = 0.5 if drawn else 1.0
        for r, e in enumerate(getattr(st, "entries", None) or []):
            if club in e and r > first:
                first, p = r, 1.0
        for r in range(first, st.n_rounds):
            n += p * st.round_legs(r)
            p /= 2
    return n


def fixed(g) -> dict:
    """club -> the matches of everything that is not optional."""
    n = defaultdict(float)
    for cid, comp in g.comps.items():
        if cid != "REPLAY" and not is_optional(cid) and getattr(comp, "kind", None) != "friendly":
            for c in comp.clubs:
                n[c] += weight(comp, c)
    return n


def _traits(g, club: str) -> dict:
    """What kind of club it is this season: how many matches it takes on, whether it plays everything, its order."""
    rng = random.Random(f"{state(g)['salt']}|{g.year}|{club}")
    squad = len(g.w.squad(club))
    order = list(range(len(ORDER)))
    everything, limit, odd = rng.random() < PLAY_ALL, rng.uniform(57, 68), rng.random() < ODD
    if odd:
        rng.shuffle(order)
    return {"all": everything, "limit": limit - max(0, 30 - squad) * 0.8, "order": order}


def limit(g) -> float:
    return CROWDED - max(0, 30 - len(g.w.squad(g.user))) * 0.8


# ------------------------------------------------------------------------------------------------ the draws
def begun(g, comp) -> bool:
    days = [f.date for f in comp.fixtures if f.date]
    return not days or min(days) <= g.date or any(f.played for f in comp.fixtures)


def build(g, cid):
    """Cup cid drawn (again) without the clubs that stay out, or None when it cannot be held."""
    from . import extras, regional
    if cid.startswith(CITY):
        comp = extras.city_cups(g, late=getattr(g.comps.get(cid), "late", False), only=cid).get(cid)
    elif cid == STATES48:
        comp = extras.states_trophy(g)
    elif cid in regional.NAMES and cid != regional.OPEN:
        comp = regional.federation(g, cid)
    else:
        comp = next(fn for k, fn in extras.BUILDERS.items() if extras.CUP_IDS[k] == cid)(g)
    return comp


def _sides(g, cid):
    """The second teams and U20 sides of the AI clubs, on the competition (extras.lineup reads them there)."""
    comp = g.comps.get(cid)
    side = state(g)["side"].get(cid, {})
    if comp is None:
        return
    fixed_u20 = set(getattr(comp, "academy", ()))
    comp.youth = (set(getattr(comp, "youth", ())) - {c for c, s in side.items() if s != "u20"}) | \
        {c for c, s in side.items() if s == "u20"} | fixed_u20
    comp.second = {c for c, s in side.items() if s == "second"}


def _draw(g, cid, leave: list) -> list:
    """The clubs of `leave` stay out of the cup, if it can be held without them. Returns those that have to stay in."""
    st, old = state(g), g.comps[cid]
    was = list(st["out"].get(cid, []))
    need = 4 if cid.startswith(CITY) else len(old.clubs)

    def attempt(clubs) -> bool:
        st["out"][cid] = was + clubs
        new = build(g, cid)
        if new is None or len(new.clubs) < need or any(c in new.clubs for c in clubs):
            st["out"][cid] = was
            return False
        g.comps[cid] = new
        return True

    if attempt(leave):
        return []
    stay = []
    for c in leave:                              # as many as the cup can do without
        if attempt([c]):
            was = st["out"][cid]
        else:
            stay.append(c)
    return stay


def settle(g, keys=None):
    """The AI clubs answer the invitations to the cups that have not begun, the ones they like best first."""
    from . import regional
    if getattr(g, "live", None) or getattr(g, "replay", None):
        return
    base = fixed(g)
    traits: dict = {}
    todo = sorted((k for k in g.comps if is_optional(k) and (keys is None or k in keys)), key=lambda k: ORDER.index(key(k)))
    redrawn = False
    for cid in todo:
        if cid in regional.STATES and not redrawn:          # who plays abroad is known now: that decides the regional cups
            redrawn = True
            for k in regional.STATES:
                if k in g.comps and not begun(g, g.comps[k]):
                    new = build(g, k)
                    if new is not None:
                        g.comps[k] = new
        _settle(g, cid, base, traits)
        if cid not in g.comps:
            continue
        _sides(g, cid)


def _settle(g, cid, base, traits):
    st = state(g)
    side = st["side"].setdefault(cid, {})
    if begun(g, g.comps[cid]):
        return
    big = level(cid) in ("continental", "national", "regional")
    for _ in range(40):
        comp = g.comps[cid]
        academy = getattr(comp, "academy", ())
        new = [c for c in comp.clubs if c != g.user and c not in side and c not in academy and c in g.w.clubs]
        if not new:
            return
        leave = []
        for club in new:
            t = traits.get(club) or traits.setdefault(club, _traits(g, club))
            rng = random.Random(f"{st['salt']}|{g.year}|{club}|{cid}")
            if base[club] + _liked(g, club, cid, t["order"]) + weight(comp, club) <= t["limit"] + SLACK.get(level(cid), 0):
                side[club] = "u20" if club in getattr(comp, "youth", ()) else "first"
            elif t["all"] or cid == EFL:
                side[club] = _pick(rng, SIDES[big])
            else:
                leave.append(club)
        if not leave:
            return
        for club in _draw(g, cid, leave):
            side[club] = "u20" if rng.random() < 0.5 else "second"


def _pick(rng, shares) -> str:
    x = rng.random()
    for name, p in shares:
        x -= p
        if x < 0:
            return name
    return shares[0][0]


def _liked(g, club, cid, order) -> float:
    """The first team's matches in the optional cups the club puts before cid."""
    at, side = order[ORDER.index(key(cid))], state(g)["side"]
    return sum(weight(c, club) for k, c in g.comps.items() if k != cid and is_optional(k) and club in c.clubs
               and order[ORDER.index(key(k))] < at and club not in getattr(c, "academy", ())
               and side.get(k, {}).get(club, "first") == "first")


def late_seat(g, cid):
    """The State Champions Trophy is drawn in April, when smaller cups may be under way: the AI clubs that got a seat and
    now have too much send another side to those they like less."""
    base, st = fixed(g), state(g)
    for club in g.comps[cid].clubs:
        if club == g.user or club not in g.w.clubs:
            continue
        t = _traits(g, club)
        mine = sorted((k for k, c in g.comps.items() if is_optional(k) and club in c.clubs),
                      key=lambda k: t["order"][ORDER.index(key(k))])
        n = base[club]
        for k in mine:
            side = st["side"].setdefault(k, {})
            if side.get(club, "first") != "first":
                continue
            n += weight(g.comps[k], club)
            if k != cid and n > t["limit"] + SLACK.get(level(k), 0):
                side[club] = _pick(random.Random(f"{st['salt']}|{g.year}|{club}|{k}"), SIDES[False])
                _sides(g, k)


# ------------------------------------------------------------------------------------------------ the user's club
def role(g, cid) -> str:
    from . import extras, secondteam
    if g.user in out(g, cid):
        return "out"
    if extras.user_u20(g, cid):
        return "u20"
    return "second" if cid in secondteam.state(g)["comps"] else "first"


def mine(g) -> list:
    return sorted((k for k, c in g.comps.items() if is_optional(k) and g.user in c.clubs), key=lambda k: ORDER.index(key(k)))


def status(g) -> dict:
    """The optional cups of the user's club this season, for the Calendar."""
    if not g.user:
        return {"cups": [], "matches": 0, "fixed": 0, "first": 0, "crowded": False}
    st, own = state(g), mine(g)
    base = sum(weight(c, g.user) for k, c in g.comps.items() if k != "REPLAY" and not is_optional(k) and g.user in c.clubs)
    cups = []
    for k in own:
        c = g.comps[k]
        days = [f.date for f in c.fixtures if f.date]
        cups.append({"id": k, "name": c.name, "level": level(k), "role": role(g, k), "matches": round(weight(c, g.user)),
                     "start": min(days).isoformat() if days else None, "open": not begun(g, c)})
    total = base + sum(weight(g.comps[k], g.user) for k in own)
    first = base + sum(weight(g.comps[k], g.user) for k in own if role(g, k) == "first")
    for k, x in st["gone"].items():
        if g.user == x["club"] and g.user in out(g, k):
            c = g.comps.get(k)
            cups.append({"id": k, "name": x["name"], "level": level(k), "role": "out", "matches": x["matches"], "start": x["start"],
                         "open": not begun(g, c) if c is not None else x["start"] > g.date.isoformat()})
    cups.sort(key=lambda x: ORDER.index(key(x["id"])))
    return {"cups": cups, "matches": round(total), "fixed": round(base), "first": round(first), "crowded": first > limit(g)}


def choose(g, cid: str, who: str) -> dict:
    """The manager's word on one cup: "first", "second", "u20", or "out"."""
    from . import extras, secondteam
    if not g.user or getattr(g, "live", None) or getattr(g, "replay", None):
        return {"ok": False, "msg": "Not during a match."}
    x = next((c for c in status(g)["cups"] if c["id"] == cid), None)
    if x is None or who not in ("first", "second", "u20", "out"):
        return {"ok": False, "msg": "Your club is not in this cup."}
    if who == x["role"]:
        return {"ok": True, "msg": ""}
    msg = ""
    if "out" in (who, x["role"]):
        if not x["open"]:
            return {"ok": False, "msg": "This cup has already begun: you can only change who plays it."}
        msg = _withdraw(g, cid, x) if who == "out" else _enter(g, cid)
        if msg is None:
            return {"ok": False, "msg": "There is no place left for you in this cup."}
    if cid in g.comps and g.user in g.comps[cid].clubs:
        second, u20 = secondteam.state(g), extras.state(g)["u20"]
        in_ = {k for k, c in g.comps.items() if g.user in c.clubs}
        second["comps"] = [k for k in second["comps"] if k != cid] + ([cid] if who == "second" else [])
        extras.set_u20(g, [k for k in u20 if k != cid] + ([cid] if who == "u20" else []), in_)
    secondteam.sync(g)
    return {"ok": True, "msg": msg}


def _withdraw(g, cid, x) -> str:
    from . import extras, secondteam
    st = state(g)
    before, had = set(g.comps[cid].clubs), set(mine(g))
    st["gone"][cid] = {"name": x["name"], "start": x["start"], "matches": x["matches"], "club": g.user}
    st["out"].setdefault(cid, []).append(g.user)
    new = build(g, cid)
    if new is None:
        del g.comps[cid]
    else:
        g.comps[cid] = new
    second = secondteam.state(g)
    second["comps"] = [k for k in second["comps"] if k != cid]
    extras.state(g)["u20"] = [k for k in extras.state(g)["u20"] if k != cid]
    _after(g, cid)
    if new is None:
        return f"{x['name']}: without your club there are too few, so it is not played this year."
    came = [g.w.clubs[c].name for c in g.comps[cid].clubs if c not in before]
    text = f"{x['name']}: your club stays out" + (f" and {came[0]} takes its place." if len(came) == 1 else ".")
    more = [g.comps[k].name for k in mine(g) if k not in had]
    return text + (f" You now have a place in the {more[0]}." if more else "")


def _enter(g, cid):
    st = state(g)
    old = g.comps.get(cid)
    st["out"][cid] = [c for c in st["out"][cid] if c != g.user]
    new = build(g, cid)
    if new is None or g.user not in new.clubs:
        st["out"][cid].append(g.user)
        return None
    g.comps[cid] = new
    st["gone"].pop(cid, None)
    _after(g, cid)
    return f"{new.name}: your club plays it after all."


def _after(g, cid):
    """A cup was drawn again for the user: a club that now plays abroad (or no longer does) changes the regional cups, the
    clubs that came in answer, and the matches get their days."""
    from . import confidence, cupgoals, extraspacing
    settle(g, None if level(cid) == "continental" else {cid})
    extraspacing.space(g, news=False)
    c = confidence.state(g)
    c["objectives"] = [o for o in c["objectives"] if not cupgoals.is_goal(o) or
                       (o["comp"] in g.comps and g.user in g.comps[o["comp"]].clubs)]
    cupgoals.sync(g)


def announce(g):
    """The season's invitations, in the inbox."""
    from . import messages
    if not g.user:
        return
    s = status(g)
    box = messages.box(g)
    box[:] = [m for m in box if not ((m.get("action") or {}).get("kind") == "cups" and m["action"]["ref"] == g.year)]
    cups = [c for c in s["cups"] if c["role"] != "out"]
    if not cups:
        return
    many = "one optional cup" if len(cups) == 1 else f"{len(cups)} optional cups"
    text = f"Your club is entered in {many}. That makes about {s['matches']} matches this season." + \
        (" It is a crowded season." if s["crowded"] else "") + \
        " Until a cup begins you can stay out of it; you can also send the second team or the U20 side."
    messages.post(g, "competitions", f"Optional cups in {g.year}", text, {"kind": "cups", "ref": g.year})


def absent(g, cid) -> dict:
    """For the cup's page: who stays out, and which clubs send another side."""
    comp = g.comps.get(cid)
    if comp is None or not is_optional(cid):
        return {}
    alive = lambda ids: sorted(c for c in ids if c in g.w.clubs)
    me = role(g, cid) if g.user in comp.clubs else None
    second = {c for c in getattr(comp, "second", ()) if c != g.user} | ({g.user} if me == "second" else set())
    u20 = {c for c in getattr(comp, "youth", ()) if c != g.user} | ({g.user} if me == "u20" else set())
    return {"out": alive(out(g, cid)), "second": alive(second), "u20": alive(u20)}
