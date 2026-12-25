"""The club's vision: what the owners want over the next years, told to the manager when he arrives.

The owners have a character (THEMES), drawn once for each club, and from it and from where the club stands come four to six
aims, each with its weight ("required", "preferred", "welcome") and the season by which it should be met. Aims about the way
of doing things (playing the young, keeping the books) are judged every season; those about getting somewhere (a
division, a title, a bigger ground) when they are met or when their time is up. The board's trust moves with them, and when the plan
runs out the owners draw up another. The season's objectives (fm/confidence.py) stay as they are: this is the
long run.

The manager may ask the owners once to drop an aim that is not required.
"""
from __future__ import annotations

import hashlib

from . import confidence as CF

THEMES = {
    "winners": ("Winners", "The owners bought this club to see it lift cups. Patience is not their strong point."),
    "builders": ("Builders", "The owners think in decades: a bigger ground, a wider support, a club that lasts."),
    "academy": ("A school of football", "The owners want a side that grows its own players and is proud of it."),
    "traders": ("Traders", "Buy young, make them better, sell them dear: the owners see the squad as a portfolio."),
    "careful": ("Careful hands", "The owners have seen clubs go under. Not a euro is to be spent that has not been earned."),
    "showmen": ("Showmen", "The owners would rather lose 4-3 than draw 0-0. They want the ground to rise to its feet."),
}
WEIGHT = {"required": 1.0, "preferred": .6, "welcome": .3}
SPAN = 4


def _h(*k) -> int:
    return int(hashlib.sha1("|".join(map(str, k)).encode()).hexdigest()[:10], 16)


def state(g) -> dict:
    v = getattr(g, "vision", None)
    if not isinstance(v, dict) or v.get("club") != g.user:
        v = g.vision = draw(g)
        _tell(g, v)
    return v


def _league(g):
    from .economy import league_map
    return g.comps.get(league_map(g).get(g.user) or "")


def _upper(g, cid: str):
    from . import structure
    return next((u for u, lo, n in structure.promotion_rules(set(g.comps)) if lo == cid), None)


def theme_of(g) -> str:
    from . import startmode
    m = startmode.state(g)
    if m.get("club") == g.user and m["mode"] == "billionaire":
        return "winners"
    if m.get("club") == g.user and m["mode"] == "rags" and not m.get("cleared"):
        return "careful"
    return list(THEMES)[_h("theme", g.user) % len(THEMES)]


def draw(g) -> dict:
    """A new plan for the user's club."""
    from . import members, stadium
    t = theme_of(g)
    c = g.w.clubs[g.user]
    y0 = g.year if g.date.month < 7 else g.year + 1
    end = y0 + SPAN - 1
    aims = []

    def add(kind, weight, by=None, **more):
        aims.append({"kind": kind, "weight": weight, "by": by or end, "each": by is None, **more})
    lg = _league(g)
    if lg is not None:
        rank, n = CF.expected_rank(g, lg, g.user), len(lg.clubs)
        up = _upper(g, lg.id)
        if up:
            years = 2 if rank <= max(4, n // 5) else 3 if rank <= n // 2 else SPAN
            add("reach", "required" if rank <= n // 2 or t == "winners" else "preferred", y0 + years - 1, comp=up, name=g.comps[up].name)
        elif rank <= max(2, n // 10):
            add("title", "required", y0 + (1 if rank == 1 else 2), comp=lg.id, name=lg.name)
        elif rank <= n // 3 or t == "winners":
            add("place", "required" if t == "winners" else "preferred", y0 + 2, comp=lg.id, name=lg.name, place=max(3, n // 5))
        else:
            add("stay", "required", None, comp=lg.id, name=lg.name)
    cup = next((k for k in ("BRA-CUP",) if k in g.comps and g.user in g.comps[k].clubs), None) or \
        next((k for k, x in g.comps.items() if x.kind == "cup" and g.user in x.clubs), None)
    if cup and t in ("winners", "showmen"):
        add("cup", "preferred", end, comp=cup, name=g.comps[cup].name)
    if t in ("academy", "traders"):
        add("young", "required" if t == "academy" else "preferred", share=20 if t == "academy" else 15)
    if t == "academy":
        add("promote", "preferred", n=2)
    if t in ("traders", "academy"):
        add("buy_young", "required" if t == "traders" else "welcome", age=24)
    if t == "traders":
        add("profit", "preferred")
    if t in ("careful", "builders", "traders"):
        add("balance", "required" if t == "careful" else "preferred")
    if t == "careful":
        add("wages", "preferred", share=65)
    if t == "showmen":
        add("attack", "required")
        add("goals", "preferred", per=1.6)
    if t in ("builders", "careful"):
        now = round(sum(members.targets(g)[1:]))
        add("members", "preferred", end, n=int(round(max(200, 1.5 * now), -2)), start=now)
    if t == "builders":
        add("ground", "required", end, n=int(round(1.25 * stadium.capacity_of(c), -2)))
    if t in ("showmen", "winners", "builders"):
        add("standing", "welcome", end, n=round(c.exposure + 6))
    if t == "winners":
        add("star", "welcome", end)
    for i, a in enumerate(aims):
        a["id"] = i
        a["state"] = "open"
    return {"club": g.user, "theme": t, "from": y0, "to": end, "aims": aims, "asked": False, "log": []}


def words(g, a: dict) -> str:
    k, by = a["kind"], a["by"]
    return {
        "reach": lambda: f"Reach the {a['name']} by {by}",
        "title": lambda: f"Win the {a['name']} by {by}",
        "place": lambda: f"Finish in the top {a['place']} of the {a['name']} by {by}",
        "stay": lambda: f"Never be relegated from the {a['name']}",
        "cup": lambda: f"Win the {a['name']} by {by}",
        "young": lambda: f"Give at least {a['share']}% of the minutes to players of 21 or younger",
        "promote": lambda: f"Bring {a['n']} juniors up from the academy every season",
        "buy_young": lambda: f"Sign players of {a['age']} or younger: at least two in three",
        "profit": lambda: "Earn more from sales than is spent on signings",
        "balance": lambda: "End every season without debts",
        "wages": lambda: f"Keep the wages below {a['share']}% of the income",
        "attack": lambda: "Play attacking football",
        "goals": lambda: f"Score at least {a['per']} goals a match",
        "members": lambda: f"Have {a['n']:,} members by {by}",
        "ground": lambda: f"Have a ground for {a['n']:,} by {by}",
        "standing": lambda: f"Raise the club's exposure to {a['n']} by {by}",
        "star": lambda: f"Bring a big name to the club by {by}",
    }[k]()


def _tell(g, v: dict):
    from . import messages
    name, line = THEMES[v["theme"]]
    must = [words(g, a) for a in v["aims"] if a["weight"] == "required"]
    messages.post(g, "board", f"The owners' vision, {v['from']}–{v['to']}",
                  f"{line} " + (f"What they will not give up: {'; '.join(must)}. " if must else "") + "The whole plan is in Office › Vision.",
                  sender="The owners")


# ------------------------------------------------------------------------------------------------ how it goes
def _minutes(g) -> tuple:
    young = every = 0
    for p in g.w.squad(g.user):
        m = p.season_stats.get("minutes", 0)
        every += m
        young += m if (p.age or 26) <= 21 else 0
    return young, every


def _moves(g, year: int) -> list:
    return [e for e in g.transfer_log if e["date"][:4] == str(year) and g.user in (e["from"], e["to"])]


def progress(g, a: dict) -> tuple:
    """(met now?, a short text) for the season under way."""
    from . import budgets, members, stadium
    c, k = g.w.clubs[g.user], a["kind"]
    if k in ("reach", "stay"):
        lg = _league(g)
        ok = lg is not None and (lg.id == a["comp"] or k == "reach" and _tier(g, lg.id) < _tier(g, a["comp"]))
        return ok, lg.name if lg is not None else "—"
    if k in ("title", "place"):
        pos = CF.position(g, a["comp"], g.user)
        return bool(pos and pos <= a.get("place", 1)), f"{pos}" if pos else "—"
    if k == "cup":
        return False, ""
    if k == "young":
        y, e = _minutes(g)
        s = 100 * y / e if e else 0
        return s >= a["share"], f"{round(s)}%"
    if k == "promote":
        n = sum(1 for e in _moves(g, g.year) if e["kind"] == "academy" and e["to"] == g.user)
        return n >= a["n"], f"{n}"
    if k == "buy_young":
        e = [x for x in _moves(g, g.year) if x["to"] == g.user and x["kind"] in ("transfer", "free", "pre-contract", "loan → transfer", "buy-back")]
        y = sum(1 for x in e if (x["age"] or 30) <= a["age"])
        return not e or 3 * y >= 2 * len(e), f"{y}/{len(e)}"
    if k == "profit":
        net = sum((x["fee"] or 0) * (1 if x["from"] == g.user else -1) for x in _moves(g, g.year) if (x["fee"] or 0) > 0)
        return net > 0, budgets._eur(net)
    if k == "balance":
        return c.money >= 0, budgets._eur(c.money)
    if k == "wages":
        s = 100 * budgets.bill(g) / max(1.0, budgets.income(g))
        return s <= a["share"], f"{round(s)}%"
    if k in ("attack", "goals"):
        n = gf = att = 0
        for comp in g.comps.values():
            for f in comp.fixtures:
                if f.played and g.user in (f.home, f.away) and f.date.year == g.year and comp.kind != "extra":
                    n += 1
                    gf += f.home_goals if f.home == g.user else f.away_goals
        if k == "goals":
            return bool(n) and gf / n >= a["per"], f"{gf / n:.1f}" if n else "—"
        from .styles import STYLES
        t = g.tactic(g.user)
        lift = STYLES[t.style]["tempo"] * (1 + .05 * ((getattr(t, "board", None) or {}).get("mentality", 0)))
        return lift >= 1.0, f"{gf / n:.1f}" if n else "—"
    if k == "members":
        n = sum(members.state(g)["n"])
        return n >= a["n"], f"{round(n):,}"
    if k == "ground":
        w = getattr(c, "works", None)
        n = stadium.capacity_of(c)
        return n >= a["n"], f"{n:,}" + (f" (+{w['seats']:,})" if w and w.get("seats") else "")
    if k == "standing":
        return c.exposure >= a["n"], f"{round(c.exposure)}"
    if k == "star":
        ok = any(x["to"] == g.user and x["rating"] >= g.w.clubs[g.user].reputation + 6 for x in g.transfer_log if int(x["date"][:4]) >= g.vision["from"] - 1)
        return ok, ""
    return False, ""


def _tier(g, cid: str) -> int:
    i = g.w.comps.get(cid)
    return getattr(i, "tier", None) or 9


def season_end(g, rankings: dict, champions: dict, relegated: set, promoted: set):
    """Judge the year. Called before the clubs change division."""
    if not g.user or getattr(g, "replay", None):
        return
    v = state(g)
    if g.year < v["from"]:
        return
    c = CF.state(g)
    lines = []
    for a in v["aims"]:
        if a["state"] != "open":
            continue
        k, w = a["kind"], WEIGHT[a["weight"]]
        if k in ("title", "cup"):
            ok = champions.get(a["comp"]) == g.user
        elif k == "place":
            r = rankings.get(a["comp"]) or []
            ok = g.user in r and r.index(g.user) + 1 <= a["place"]
        elif k == "reach":
            ok = progress(g, a)[0] or g.user in promoted and _next_up(g) == a["comp"]
        elif k == "stay":
            ok = g.user not in relegated
        else:
            ok = progress(g, a)[0]
        if a["each"]:
            CF._move(c, "board", (4.0 if ok else -7.0) * w)
            a["last"] = [g.year, ok]
            lines.append(("Kept" if ok else "Not kept") + ": " + words(g, a))
            if k == "stay" and not ok:
                a["state"] = "failed"
        elif ok:
            a["state"] = "met"
            CF._move(c, "board", 16.0 * w)
            lines.append("Met: " + words(g, a))
        elif g.year >= a["by"]:
            a["state"] = "failed"
            CF._move(c, "board", -18.0 * w)
            lines.append("Not met in time: " + words(g, a))
    v["log"].append([g.year, lines])
    if lines:
        from . import messages
        messages.post(g, "board", f"The owners look back on {g.year}", "\n".join(x + "." for x in lines), sender="The owners")
    if g.year >= v["to"]:
        v["over"] = True


def _next_up(g):
    lg = _league(g)
    return _upper(g, lg.id) if lg is not None else None


def season_start(g):
    """A plan that has run its course gives way to another."""
    if not g.user or getattr(g, "replay", None):
        return
    v = getattr(g, "vision", None)
    if isinstance(v, dict) and v.get("club") == g.user and v.get("over"):
        old = v["log"]
        g.vision = draw(g)
        g.vision["log"] = old[-8:]
        _tell(g, g.vision)


def drop(g, aid: int) -> dict:
    """Ask the owners to give up one aim, once a plan."""
    v = state(g)
    a = next((a for a in v["aims"] if a["id"] == aid and a["state"] == "open"), None)
    if not a:
        return {"ok": False, "msg": "That aim is settled."}
    if a["weight"] == "required":
        return {"ok": False, "msg": "The owners will not discuss what they require."}
    if v["asked"]:
        return {"ok": False, "msg": "You have already asked the owners once in this plan."}
    v["asked"] = True
    if g.rng.random() < .25 + .008 * CF.state(g)["board"]:
        a["state"] = "dropped"
        return {"ok": True, "msg": f"The owners agree to give it up: “{words(g, a)}”."}
    CF._move(CF.state(g), "board", -2.0)
    return {"ok": True, "msg": "The owners listen politely, and change nothing."}


def to_json(g) -> dict:
    v = state(g)
    name, line = THEMES[v["theme"]]
    out = []
    for a in v["aims"]:
        ok, now = progress(g, a) if a["state"] == "open" else (a["state"] == "met", "")
        out.append({"id": a["id"], "text": words(g, a), "weight": a["weight"], "each": a["each"], "by": a["by"], "state": a["state"],
                    "ok": ok, "now": now, "last": a.get("last")})
    return {"theme": name, "line": line, "from": v["from"], "to": v["to"], "aims": out, "asked": v["asked"], "log": list(reversed(v["log"])),
            "board": round(CF.state(g)["board"])}
