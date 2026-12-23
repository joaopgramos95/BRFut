"""Scouting, in the manner of FIFA's career mode: a youth scouting network and a global transfer network.

Scouts. The user hires up to MAX_SCOUTS scouts from a list of candidates that changes every month. Each has two
ratings out of five stars (FIFA): experience, how many players he finds, and judgement, how good they are and
how precisely he can tell their potential. Better scouts cost more: a hiring fee and a wage, paid monthly.

Youth missions. A scout goes to a country for 3, 6 or 9 months (the farther and the longer, the dearer), with
instructions: a line (keepers, defenders, midfielders, forwards, or any) and a quality to look for (pace,
technique, passing, shooting, defending, physical, aerial, or any). Every month he reports 14- to 16-year-olds;
how good they are depends on his judgement and on the country's football. A report gives the boy's overall and
potential as ranges (narrow for a scout with good judgement). The user can sign him into the academy
(fm/academy.py), free of charge (the user's rule, 2026-12-22), or let him go. A boy found for a quality has it: his attributes lean that way.

Transfer missions (global transfer network). A scout looks for senior players who match instructions: a line or
position, a maximum age, a minimum overall, a maximum value, a country (or anywhere), and, if asked, players who
suit the user's style of play. He reports some each week until recalled; a scout with good judgement finds the
best value for money, a poor one picks almost at random among those who match. Each report gives his verdict for
the user's club.

Potential. As in FIFA, the potential of a player outside the user's club is not known exactly: the game shows a
range (wider for the young) until a scout has looked at him, through a transfer mission or by being sent to watch
that one player (a few days). Then the range is the scout's (a five-star judge knows it to the point).
"""
from __future__ import annotations

import hashlib
import math
import random
from datetime import date, timedelta

MAX_SCOUTS = 4
MONTHS = (3, 6, 9)
LINES = ("any", "GK", "DF", "MF", "FW")
TRAITS = ("any", "pace", "technique", "passing", "shooting", "defending", "physical", "aerial")
TRAIT_BOOST = 6.0          # engine-attribute points a boy found for a quality has in it, the overall unchanged
YOUTH_REPORTS_MAX = 40
SENIOR_REPORTS_MAX = 60


def _h(*parts) -> float:
    return int(hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:12], 16) / float(1 << 48)


def state(g) -> dict:
    s = getattr(g, "scouting", None)
    if s is None:
        s = g.scouting = {"scouts": [], "candidates": [], "cand_month": "", "youth": [], "senior": [],
                          "known": {}, "watch": [], "seq": 0}
    return s


def _id(g, prefix: str) -> str:
    s = state(g)
    s["seq"] += 1
    return f"{prefix}{s['seq']}"


# ---------------------------------------------------------------------------------------------- scouts
from .women import scale as women_scale  # noqa: E402



def wage_of(exp: int, judge: int, k: float = 1.0) -> float:
    return round(5000 * k * (exp + judge) ** 1.6, -3 if k == 1.0 else -2)


def _candidates(g):
    """Five candidates a month: mostly modest, now and then a five-star scout."""
    from .academy import _nation_of, junior_name
    s = state(g)
    month = g.date.strftime("%Y-%m")
    if s["cand_month"] == month and s["candidates"]:
        return s["candidates"]
    rng = random.Random(f"scouts|{month}|{g.user}")
    club = g.w.clubs.get(g.user)
    out = []
    for _ in range(5):
        exp = max(1, min(5, int(round(rng.triangular(1, 5, 2.6)))))
        judge = max(1, min(5, int(round(rng.triangular(1, 5, 2.6)))))
        nation = _nation_of(g, club) if club and rng.random() < 0.6 else rng.choice(_countries(g))
        cand = {"id": _id(g, "S"), "name": junior_name(g, nation, rng), "nat": nation, "exp": exp, "judge": judge,
                "wage": wage_of(exp, judge, women_scale(g))}
        cand["fee"] = round(cand["wage"] / 4, -3)
        out.append(cand)
    s["candidates"], s["cand_month"] = out, month
    return out


def hire(g, cid: str) -> dict:
    s = state(g)
    if len(s["scouts"]) >= MAX_SCOUTS:
        return {"error": f"You already have {MAX_SCOUTS} scouts: let one go first."}
    cand = next((c for c in _candidates(g) if c["id"] == cid), None)
    if not cand:
        return {"error": "That scout is no longer available."}
    club = g.w.clubs[g.user]
    club.money -= cand["fee"]
    s["candidates"].remove(cand)
    s["scouts"].append(dict(cand, hired=g.date.isoformat(), mission=None))
    return {"msg": f"{cand['name']} joins your scouting staff (fee €{cand['fee']:,.0f}, wage €{cand['wage']:,.0f} a year)."}


def fire(g, sid: str) -> dict:
    s = state(g)
    sc = next((x for x in s["scouts"] if x["id"] == sid), None)
    if not sc:
        return {"error": "No such scout."}
    s["scouts"].remove(sc)
    s["watch"] = [w for w in s["watch"] if w["scout"] != sid]
    return {"msg": f"{sc['name']} leaves the club."}


def _scout(g, sid):
    return next((x for x in state(g)["scouts"] if x["id"] == sid), None)


# ---------------------------------------------------------------------------------------------- countries
_LEVEL: dict = {}


def _countries(g) -> list:
    return sorted({c.country for c in g.w.clubs.values() if c.country and not c.id.startswith("NAT:")})


def country_level(g, country: str) -> float:
    """How good a country's football is: mean strength of its 20 best clubs."""
    key = (id(g.w), g.year, country)
    if key not in _LEVEL:
        reps = sorted((c.reputation for c in g.w.clubs.values() if c.country == country), reverse=True)[:20]
        _LEVEL[key] = sum(reps) / len(reps) if reps else 55.0
    return _LEVEL[key]


def mission_cost(g, country: str, months: int) -> float:
    from .nations import conf_of_country
    home = g.w.clubs[g.user].country
    far = 1.0 if country == home else 1.6 if conf_of_country(country) == conf_of_country(home) else 2.5
    from .women import scale
    k = scale(g)
    return round(6000 * k * months * far, -3 if k == 1.0 else -2)


# ---------------------------------------------------------------------------------------------- missions
def send_youth(g, sid: str, country: str, months: int, line: str = "any", trait: str = "any") -> dict:
    sc = _scout(g, sid)
    if not sc:
        return {"error": "No such scout."}
    if country not in _countries(g):
        return {"error": "Unknown country."}
    months = months if months in MONTHS else 3
    cost = mission_cost(g, country, months)
    g.w.clubs[g.user].money -= cost
    end = g.date + timedelta(days=30 * months)
    sc["mission"] = {"kind": "youth", "country": country, "months": months, "line": line if line in LINES else "any",
                     "trait": trait if trait in TRAITS else "any", "start": g.date.isoformat(), "end": end.isoformat(),
                     "found": 0}
    return {"msg": f"{sc['name']} leaves for {country} for {months} months (cost €{cost:,.0f})."}


def send_senior(g, sid: str, f: dict) -> dict:
    sc = _scout(g, sid)
    if not sc:
        return {"error": "No such scout."}
    flt = {"line": f.get("line") if f.get("line") in LINES else "any", "pos": (f.get("pos") or "").upper()[:4],
           "max_age": int(f.get("max_age") or 40), "min_rating": float(f.get("min_rating") or 0),
           "max_value": float(f.get("max_value") or 0), "country": f.get("country") or "any",
           "fit_style": bool(f.get("fit_style"))}
    sc["mission"] = {"kind": "senior", "filters": flt, "start": g.date.isoformat(), "found": 0}
    return {"msg": f"{sc['name']} starts looking for players."}


def recall(g, sid: str) -> dict:
    sc = _scout(g, sid)
    if not sc or not sc["mission"]:
        return {"error": "He is not on a mission."}
    sc["mission"] = None
    return {"msg": f"{sc['name']} is back at the club."}


def watch(g, pid: str) -> dict:
    """Send a scout to watch one player: his potential is known a few days later."""
    s = state(g)
    p = g.w.players.get(pid)
    if not p or p.club_id == g.user:
        return {"error": "Not a player to scout."}
    if not s["scouts"]:
        return {"error": "Hire a scout first (Scouting tab)."}
    if any(w["pid"] == pid for w in s["watch"]):
        return {"msg": "A scout is already watching him."}
    busy = {w["scout"] for w in s["watch"]}
    sc = min(s["scouts"], key=lambda x: (x["id"] in busy, x["mission"] is not None, -x["judge"]))
    due = g.date + timedelta(days=max(2, 8 - sc["exp"]))
    s["watch"].append({"pid": pid, "scout": sc["id"], "due": due.isoformat()})
    return {"msg": f"{sc['name']} will report on {p.name} by {due.isoformat()}."}


# ---------------------------------------------------------------------------------------------- daily work
def daily(g):
    if not g.user or g.user not in g.w.clubs:
        return
    s = state(g)
    if not s["scouts"]:
        return
    today = g.date
    for w in list(s["watch"]):
        if date.fromisoformat(w["due"]) <= today:
            s["watch"].remove(w)
            sc = _scout(g, w["scout"])
            p = g.w.players.get(w["pid"])
            if sc and p:
                _senior_report(g, sc, p)
    for sc in s["scouts"]:
        m = sc["mission"]
        if not m:
            continue
        rng = random.Random(f"scout|{sc['id']}|{today}")
        if m["kind"] == "youth":
            if today.day == 1 and today.isoformat() != m["start"]:
                for _ in range(_poisson(rng, 0.3 + 0.35 * sc["exp"])):
                    _youth_report(g, sc, m, rng)
            if today >= date.fromisoformat(m["end"]):
                from . import messages
                messages.note(g, "scouting", f"{sc['name']} is back from {m['country']} ({m['found']} "
                              f"report{'s' if m['found'] != 1 else ''}).", subject=f"{sc['name']} is back",
                              sender=sc["name"])
                sc["mission"] = None
        elif today.weekday() == 0:
            for _ in range(_poisson(rng, 0.25 + 0.3 * sc["exp"])):
                p = _pick_senior(g, sc, m["filters"], rng)
                if p:
                    _senior_report(g, sc, p)
                    m["found"] += 1
    if today.day == 1:
        g.w.clubs[g.user].money -= sum(sc["wage"] for sc in s["scouts"]) / 12.0


def _poisson(rng, lam: float) -> int:
    k, t = 0, math.exp(-lam)
    p = rng.random()
    while p > t:
        k += 1
        p *= rng.random()
    return k


# ---------------------------------------------------------------------------------------------- youth reports
def _youth_report(g, sc, m, rng):
    from .academy import DETAIL_BY_LINE, LINE_SHARE, STRONG_NATIONS, junior_name
    s = state(g)
    country = m["country"]
    nation = _nation_for_country(g, country)
    line = m["line"]
    if line == "any":
        x, line = rng.random(), "MF"
        for ln, share in LINE_SHARE:
            x -= share
            if x <= 0:
                line = ln
                break
    age = rng.choice([14, 15, 15, 16, 16])
    pot = country_level(g, country) - 6 + STRONG_NATIONS.get(nation, 0.0) + 3.5 * (sc["judge"] - 3) + rng.gauss(0, 7)
    if rng.random() < 0.01 + 0.015 * sc["judge"]:
        pot += rng.uniform(8, 13)
    pot = max(45.0, min(95.0, pot))
    gap = {14: 30.0, 15: 27.0, 16: 24.0}[age] + rng.gauss(0, 3)
    rating = max(22.0, min(pot - 2, pot - gap))
    trait = m["trait"] if m["trait"] != "any" else ""
    s["youth"].insert(0, {"id": _id(g, "R"), "scout": sc["id"], "scout_name": sc["name"], "date": g.date.isoformat(),
                          "country": country, "name": junior_name(g, nation, rng), "nat": nation, "age": age,
                          "line": line, "pos": rng.choice(DETAIL_BY_LINE[line]), "rating": round(rating, 1),
                          "potential": round(pot, 1), "trait": trait, "seed": rng.random(),
                          "half": round(max(1.0, 10.0 - 1.8 * sc["judge"]), 1)})
    del s["youth"][YOUTH_REPORTS_MAX:]
    m["found"] += 1
    from . import messages
    r = s["youth"][0]
    messages.post(g, "scouting", f"Youth report: {r['name']} ({r['pos']}, {age})",
                  f"A {age}-year-old {r['pos']} in {country}. The report is in Academy & Scouts › Scouting.",
                  sender=sc["name"])


def _nation_for_country(g, country: str) -> str:
    from .academy import _nation_of
    club = next((c for c in g.w.clubs.values() if c.country == country and c.player_ids), None)
    return _nation_of(g, club) if club else country


def youth_view(r: dict) -> dict:
    half = r["half"]
    centre = r["potential"] + (r["seed"] - 0.5) * half
    ovr_c = r["rating"] + (r["seed"] - 0.5) * half / 2
    return {"id": r["id"], "scout": r["scout_name"], "date": r["date"], "country": r["country"], "name": r["name"],
            "nat": r["nat"], "age": r["age"], "pos": r["pos"], "line": r["line"], "trait": r["trait"],
            "ovr": [int(round(ovr_c - half / 2)), int(round(ovr_c + half / 2))],
            "potential": [int(round(centre - half)), int(round(min(99, centre + half)))]}


def _old_signing_fee(potential: float) -> float:
    """What signing a scouted boy cost before 2026-12-22 (now free): for the one-time refund below."""
    return round(max(5000.0, 400 * max(0.0, potential - 50) ** 1.7), -3)


def refund_signing_fees(g) -> None:
    """Once per save: give back the fees paid for scouted boys, in the academy or since promoted."""
    import re
    c = g.w.clubs.get(g.user) if g.user else None
    paid = []                                            # (name, potential) of the boys still to refund
    if not getattr(g, "youth_fee_refunded", False):      # first pass: scouted boys still in the academy
        g.youth_fee_refunded = True
        if c:
            paid += [(j["name"], j["potential"]) for j in (getattr(c, "academy", None) or []) if j.get("half") is not None]
    if not getattr(g, "youth_fee_refunded2", False):     # second pass: those already promoted to the squad
        g.youth_fee_refunded2 = True
        if c:
            # only a scout signing writes "Name (POS, age, from Country) joins the academy." (sign_youth)
            signed = {m.group(1) for n in g.news
                      for m in [re.match(r"\d{4}-\d\d-\d\d: (.+) \([A-Z]+, \d+, from [^)]+\) joins the academy\.$", n)] if m}
            promoted = {e["pid"] for e in getattr(g, "transfer_log", []) if e.get("kind") == "academy" and e.get("to") == c.id}
            paid += [(p.name, p.potential) for p in (g.w.players.get(pid) for pid in c.player_ids)
                     if p and p.id in promoted and p.name in signed]
    total = sum(_old_signing_fee(pot) for _, pot in paid)
    if total:
        c.money += total
        g.news.append(f"{g.date}: Academy signings are free: €{total:,.0f} paid for {len(paid)} scouted "
                      f"boy{'s' if len(paid) != 1 else ''} is refunded ({', '.join(n for n, _ in paid)}).")


def sign_youth(g, rid: str) -> dict:
    from .academy import ACADEMY_MAX, ensure
    s = state(g)
    r = next((x for x in s["youth"] if x["id"] == rid), None)
    if not r:
        return {"error": "No such report."}
    ensure(g)
    c = g.w.clubs[g.user]
    if len(c.academy) >= ACADEMY_MAX["user"]:
        return {"error": "The academy is full: promote or release a junior first."}
    s["youth"].remove(r)
    from .academy import _uid
    c.academy.append({"id": _uid(g), "name": r["name"], "line": r["line"], "pos": r["pos"], "age": r["age"],
                      "nat": r["nat"], "rating": r["rating"], "potential": r["potential"], "star": False,
                      "since": g.year, "seed": r["seed"], "trait": r["trait"], "half": r["half"]})
    g.news.append(f"{g.date}: {r['name']} ({r['pos']}, {r['age']}, from {r['country']}) joins the academy.")
    return {"msg": f"{r['name']} joins the academy."}


def dismiss(g, rid: str) -> dict:
    s = state(g)
    s["youth"] = [x for x in s["youth"] if x["id"] != rid]
    s["senior"] = [x for x in s["senior"] if x["id"] != rid]
    return {"msg": "Report removed."}


# ---------------------------------------------------------------------------------------------- senior reports
def _matches(g, p, f) -> bool:
    from .positions import LINE, detail
    if p.retired or p.club_id == g.user or (p.age or 30) > f["max_age"] or p.rating < f["min_rating"]:
        return False
    if p.club_id and p.club_id.startswith("NAT:"):
        return False
    if f["pos"] and detail(p) != f["pos"]:
        return False
    if f["line"] != "any" and LINE[detail(p)] != f["line"]:
        return False
    if f["max_value"] and (p.value_eur or 0) > f["max_value"]:
        return False
    if f["country"] != "any":
        c = g.w.clubs.get(p.club_id)
        if not c or c.country != f["country"]:
            return False
    return True


def _pick_senior(g, sc, f, rng):
    from .stylefit import bonus
    done = {r["pid"] for r in state(g)["senior"]}
    pool = [p for p in g.w.players.values() if p.id not in done and _matches(g, p, f)]
    if not pool:
        return None
    if len(pool) > 400:
        pool = rng.sample(pool, 400)
    style = g.tactic(g.user).style if f["fit_style"] else None
    temp = 7.0 - 1.2 * sc["judge"]        # judgement 5: picks the best; judgement 1: almost at random

    def score(p):
        v = p.rating + 0.6 * max(0.0, p.potential - p.rating)
        if f["max_value"]:
            v -= 4.0 * math.log(max(1.0, (p.value_eur or 1.0)) / f["max_value"] + 0.2)
        if style:
            v += 1.5 * bonus(p, style)
        return v
    best = max(score(p) for p in pool)
    weights = [math.exp((score(p) - best) / temp) for p in pool]
    return rng.choices(pool, weights)[0]


def _senior_report(g, sc, p):
    s = state(g)
    half = round(max(0.0, 5.0 - 1.0 * sc["judge"]), 1)
    s["known"][p.id] = min(s["known"].get(p.id, 99.0), half)
    s["senior"] = [r for r in s["senior"] if r["pid"] != p.id]
    s["senior"].insert(0, {"id": _id(g, "R"), "pid": p.id, "scout": sc["id"], "scout_name": sc["name"],
                           "date": g.date.isoformat(), "half": half})
    del s["senior"][SENIOR_REPORTS_MAX:]
    from . import messages
    messages.post(g, "scouting", f"Scout report: {p.name}",
                  f"{sc['name']} has watched {p.name}. The report is in Academy & Scouts › Scouting.", sender=sc["name"])


def verdict(g, p, half: float) -> str:
    rep = g.w.clubs[g.user].reputation
    pot = _centre(g, p, half)
    if p.rating >= rep + 3:
        return "Would be one of our best"
    if p.rating >= rep - 1:
        return "Would start for us"
    if (p.age or 30) <= 21 and pot >= rep + 4:
        return "One for the future"
    if p.rating >= rep - 6:
        return "Squad player"
    return "Not good enough for us"


# ---------------------------------------------------------------------------------------------- potential fog
def _centre(g, p, half: float) -> float:
    return p.potential + (_h(p.id, g.user, "pot") - 0.5) * half


def potential_view(g, p):
    """The potential as the user knows it: a number, or 'lo–hi' for a player nobody has scouted."""
    jr = getattr(p, "junior_range", None)
    if jr is not None and p.id not in g.w.players:      # an academy junior (fm/u20.py): the academy's range
        return jr
    if p.club_id == g.user or (p.age or 30) >= 30:
        return round(p.potential)
    known = state(g)["known"].get(p.id)
    half = known if known is not None else max(2.0, 8.0 - 0.5 * ((p.age or 24) - 17))
    if half < 0.5:
        return round(p.potential)
    c = _centre(g, p, half)
    lo, hi = int(round(max(p.rating, c - half))), int(round(min(99, c + half)))
    return lo if lo >= hi else f"{lo}–{hi}"


def scout_status(g, p) -> dict:
    s = state(g)
    return {"known": p.club_id == g.user or (p.age or 30) >= 30 or p.id in s["known"],
            "watching": any(w["pid"] == p.id for w in s["watch"]), "has_scouts": bool(s["scouts"])}


# ---------------------------------------------------------------------------------------------- json
def scouting_json(g, server) -> dict:
    from .positions import detail
    from .stylefit import bonus
    s = state(g)
    style = g.tactic(g.user).style
    seniors = []
    for r in s["senior"]:
        p = g.w.players.get(r["pid"])
        if not p:
            continue
        seniors.append({"id": r["id"], "pid": p.id, "name": p.name, "pos": detail(p), "age": p.age,
                        "nat": p.nationality, "rating": round(p.rating), "potential": potential_view(g, p),
                        "value": p.value_eur, "club": server.club_json(p.club_id) if p.club_id in g.w.clubs else None,
                        "fit": bonus(p, style), "verdict": verdict(g, p, r["half"]), "scout": r["scout_name"],
                        "date": r["date"]})
    scouts = []
    for sc in s["scouts"]:
        m = sc["mission"]
        desc = None
        if m and m["kind"] == "youth":
            desc = (f"Youth mission in {m['country']} until {m['end']}: "
                    f"{'any line' if m['line'] == 'any' else m['line']}, "
                    f"{'any quality' if m['trait'] == 'any' else m['trait']} · {m['found']} found")
        elif m:
            f = m["filters"]
            bits = [f["pos"] or ("any position" if f["line"] == "any" else f["line"]), f"age ≤ {f['max_age']}"]
            if f["min_rating"]:
                bits.append(f"overall ≥ {f['min_rating']:.0f}")
            if f["max_value"]:
                bits.append(f"value ≤ €{f['max_value'] / 1e6:.1f}M")
            if f["country"] != "any":
                bits.append(f["country"])
            if f["fit_style"]:
                bits.append("fits our style")
            desc = "Transfer search: " + ", ".join(bits) + f" · {m['found']} found"
        scouts.append(dict({k: sc[k] for k in ("id", "name", "nat", "exp", "judge", "wage")}, mission=desc,
                           kind=m["kind"] if m else None))
    return {"scouts": scouts, "max": MAX_SCOUTS, "candidates": _candidates(g), "countries": _countries(g),
            "home": g.w.clubs[g.user].country, "months": MONTHS, "lines": LINES, "traits": TRAITS,
            "youth": [youth_view(r) for r in s["youth"]], "senior": seniors, "money": round(g.w.clubs[g.user].money),
            "watching": [{"name": g.w.players[w["pid"]].name, "due": w["due"]} for w in s["watch"]
                         if w["pid"] in g.w.players],
            "costs": {c: mission_cost(g, c, 1) for c in _countries(g)}}
