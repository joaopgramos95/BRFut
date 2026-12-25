"""Youth academy (categorias de base) and retirement, in the manner of Brasfoot's juniors.

Academy. Every club has juniors aged 15 to 19 who are not yet in the professional squad. Tryouts (the
"peneira") at the end of each season bring new 15- and 16-year-olds; how good they are depends on the club's
level, and now and then a star turns up. Juniors grow every month towards their potential, a little faster than
players on the bench (Brasfoot: the longer they stay, the better their chances). Their potential is only known
as a range, which narrows as they grow up. They can be promoted to the squad at any time (on a three-year youth
contract) or released; at 20 they have to leave the academy: the user's are promoted automatically, the AI clubs'
promoted while the squad has room, released otherwise. AI clubs also promote their 19-year-olds and younger juniors
who are nearly ready (within 10 points of the club's level), while the squad has room: this is how the world
renews itself as real players retire.

The academy holds up to 30 juniors (24 at AI clubs) and is the U20 side's squad, with the professionals under 20
(fm/u20.py); his U20 minutes and form drive his growth and, at the end of the season, his potential.

Juniors are kept as small records on the club (club.academy), not as players of the world, so that no other part
of the game (free agents, transfers, searches) sees them until they are promoted.

Retirement. Each player has a personal retirement age (about 35, keepers about 37; fixed per player). From
there he wants to retire, and so may a player of 29 or more who has had too many injuries in the last three
seasons (a low yearly chance: injury_burden keeps the tally). The user can retire any of his players who wants to
retire or is within a year of his retirement age; each retirement brings one new junior to the academy, in the
retiring player's line, who may take his name (Brasfoot). A player who wants to retire and whose contract runs out
retires at the end of the season, with the same new junior.

Names of new juniors come from the club country's real player names: a first name of one player and the surname
of another, never the full name of a player in the game.
"""
from __future__ import annotations

import hashlib
import random
from collections import Counter

ACADEMY_MAX = {"user": 30, "ai": 24}       # the U20 side plays from the academy (fm/u20.py)
YOUTH_GAP = {14: 30.0, 15: 27.0, 16: 24.0, 17: 21.0, 18: 18.0, 19: 15.0,   # potential - rating at each age (mean)
             20: 12.0, 21: 10.0, 22: 8.0}                                  # (older: young players made by renewal.py)
MONTHLY_GROWTH = 0.30                                            # rating points a month, before the potential
STAR_CHANCE = 0.04
STRONG_NATIONS = {"Brazil": 2.0, "Argentina": 2.0, "France": 2.0, "Spain": 1.5, "Portugal": 1.5, "England": 1.0,
                  "Germany": 1.0, "Netherlands": 1.5, "Belgium": 1.0, "Uruguay": 1.0}
LINE_SHARE = (("GK", .10), ("DF", .34), ("MF", .34), ("FW", .22))
DETAIL_BY_LINE = {"GK": ["GK"], "DF": ["CB", "CB", "LB", "RB"], "MF": ["CDM", "CM", "CM", "CAM", "LM", "RM"],
                  "FW": ["ST", "ST", "LW", "RW"]}
AI_SQUAD_ROOM = 28       # AI clubs promote juniors while their squads are smaller than this
INJURY_WINDOW = 3          # seasons the injury tally looks back
EARLY_AGE = 29             # youngest age at which injuries may make a player want to stop


def _h(*parts) -> float:
    return int(hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:12], 16) / float(1 << 48)


# ---------------------------------------------------------------------------------------------- state
def ensure(g):
    """Academies for every club (older saves and new games)."""
    if getattr(g, "academy_ready", False):
        return
    rng = random.Random(f"academy-seed|{g.year}")
    for c in g.w.clubs.values():
        if not getattr(c, "academy", None):
            c.academy = []
            if _is_club(c.id):
                for _ in range(3 if c.id != g.user else 5):
                    c.academy.append(new_junior(g, c, rng, age=rng.choice([15, 16, 16, 17, 17, 18, 19])))
    g.academy_ready = True
    g.junior_seq = getattr(g, "junior_seq", 0)


def _is_club(cid: str) -> bool:
    return not cid.startswith("NAT:") and not cid.startswith("LEGN:")     # nor a legendary nation's holding club


def _uid(g) -> str:
    g.junior_seq = getattr(g, "junior_seq", 0) + 1
    return f"Y{g.junior_seq}"


# ---------------------------------------------------------------------------------------------- names
_POOLS: dict = {}


def _nation_of(g, c) -> str:
    key = ("nation", id(g.w), c.country)
    if key not in _POOLS:
        cnt = Counter(g.w.players[p].nationality for k in g.w.clubs.values() if k.country == c.country
                      for p in k.player_ids if p in g.w.players and g.w.players[p].nationality)
        from .nations import canonical
        top = cnt.most_common(1)[0][0] if cnt else c.country
        _POOLS[key] = canonical(top) or canonical(c.country) or top
    return _POOLS[key]


from .nations import canonical as canonical_  # noqa: E402

FALLBACK_FIRST = ["Lucas", "Mateo", "Leo", "Noah", "Gabriel", "Rafael", "Daniel", "Adam", "Samuel", "Tomás"]
FALLBACK_LAST = ["Silva", "García", "Müller", "Rossi", "Martin", "Smith", "Costa", "Novak", "Jensen", "Kowalski"]


def _pool(g,nation,women=False):
    """First names and surnames of a nation's players; in a men's world, women's clubs draw theirs from the women."""
    if _POOLS.get("world")!=id(g.w):
        from .nations import canonical
        _POOLS.clear()
        groups={}
        first,last=[],[]
        _POOLS.update(world=id(g.w),original={p.name for p in g.w.players.values()},groups=groups,first=first,last=last)
        mixed=not getattr(g.w,"women",False)
        for p in g.w.players.values():
            if mixed and getattr(p,"woman",False):
                continue
            parts=p.name.split()
            if len(parts)<2:continue
            a,b=parts[0],parts[-1]
            first.append(a)
            last.append(b)
            if min(len(a),len(b))>1:
                x,y=groups.setdefault(canonical(p.nationality) or p.nationality,([],[]))
                x.append(a)
                y.append(b)
    women=women and not getattr(g.w,"women",False)
    key=(id(g.w),nation,women)
    if key not in _POOLS:
        if women:
            names=[p.name.split() for p in g.w.players.values() if getattr(p,"woman",False) and p.nationality]
            own=[p.name.split() for p in g.w.players.values() if getattr(p,"woman",False) and
                 (canonical_(p.nationality) or p.nationality)==nation]
            names=[n for n in (own if len(own)>=30 else own+names) if len(n)>1 and len(n[0])>1]
            x,y=[n[0] for n in names],[n[-1] for n in names]
        else:
            x,y=_POOLS["groups"].get(nation,([],[]))
            if len(x)<30:
                x=x+_POOLS['first']
                y=y+_POOLS['last']
        if len(x)<10:
            x=x+FALLBACK_FIRST
            y=y+FALLBACK_LAST
        _POOLS[key]=(x,y,set())
    return _POOLS[key]



def junior_name(g, nation: str, rng: random.Random, women: bool = False) -> str:
    firsts, lasts, taken = _pool(g, nation, women)
    for _ in range(50):
        f, l = rng.choice(firsts), rng.choice(lasts)
        if f == l:
            continue
        name = f if nation == "Brazil" and rng.random() < 0.15 else f"{f} {l}"   # Brazilian single names
        if name not in taken and name not in _POOLS["original"]:
            taken.add(name)
            return name
    return f"{rng.choice(firsts)} {rng.choice(lasts)} Jr."


# ---------------------------------------------------------------------------------------------- juniors
def new_junior(g, c, rng: random.Random, age: int = None, line: str = None, name: str = None) -> dict:
    age = age or rng.choice([15, 16, 16])
    if line is None:
        x, line = rng.random(), "MF"
        for ln, share in LINE_SHARE:
            x -= share
            if x <= 0:
                line = ln
                break
    nation = _nation_of(g, c)
    pot = c.reputation + STRONG_NATIONS.get(nation, 0.0) + rng.gauss(-5.0, 6.0) - getattr(g, "level_excess", 0.0)
    star = rng.random() < STAR_CHANCE
    if star:
        pot += rng.uniform(7.0, 12.0)
    if pot > 80.0:                                   # world-class talent is rare at any club
        pot = 80.0 + 0.6 * (pot - 80.0)
    pot = max(42.0, min(95.0, pot))
    gap = YOUTH_GAP.get(age, 15.0) + rng.gauss(0.0, 3.0)
    rating = max(25.0, min(pot - 2.0, pot - gap))
    return {"id": _uid(g), "name": name or junior_name(g, nation, rng, bool(getattr(c, "women", False))), "line": line,
            "pos": rng.choice(DETAIL_BY_LINE[line]), "age": age, "nat": nation, "rating": round(rating, 1),
            "potential": round(pot, 1), "star": star, "since": g.year, "seed": rng.random()}


def potential_range(j: dict) -> tuple:
    """What the scouts can tell: a range around the true potential that narrows with age."""
    half = max(2.0, 9.0 - 1.6 * (j["age"] - 15))
    if j.get("half") is not None:                      # signed from a scout's report: his precision
        half = min(half, max(1.0, j["half"]))
    centre = j["potential"] + (j["seed"] - 0.5) * half          # the estimate is off by a fixed amount
    return int(round(max(j["rating"], centre - half))), int(round(min(99, centre + half)))


def monthly(g):
    """Juniors grow every month, by their U20 football that month (fm/u20.py): playing time (0.6 of the pace
    without a match, 1.4 for a regular: three full matches), form (1 + 1.5 x (average rating - median), within
    0.6..1.6, weighed by playing time); a regular in great form may grow past his potential, which follows."""
    from .u20 import U20_MEDIAN
    from . import staff
    for c in g.w.clubs.values():
        k = 1 + .07 * staff.edge(g, "youth") if c.id == g.user else 1.0      # the youth coach (fm/staff.py)
        for j in getattr(c, "academy", None) or ():
            mins, apps, rs = j.pop("m_mins", 0), j.pop("m_apps", 0), j.pop("m_rs", 0.0)
            j.pop("mins", None)
            share = min(1.0, mins / 270.0)
            form = 1.0 if not apps else max(0.6, min(1.6, 1.0 + 1.5 * (rs / apps - U20_MEDIAN)))
            form = 1.0 + (form - 1.0) * share
            over = 0.5 * min(1.0, (form - 1.0) / 0.3) if form > 1.0 and share >= 0.5 else 0.0
            room = j["potential"] - j["rating"]
            room_f = min(1.0, max(0.0, room) / 4 + over)
            if room_f > 0:
                pts = k * MONTHLY_GROWTH * (0.5 + j["seed"]) * (0.6 + 0.8 * share) * form * room_f
                j["rating"] = round(j["rating"] + (pts if over else min(pts, room)), 2)
                if j["rating"] > j["potential"]:
                    j["potential"] = round(j["rating"], 1)


_ESTIMATOR = None


def _estimator(women: bool = False):
    global _ESTIMATOR
    if _ESTIMATOR is None:
        _ESTIMATOR = {}
    if women not in _ESTIMATOR:
        from . import attributes
        _ESTIMATOR[women] = attributes.Estimator(attributes.load_ea_rows(), women=women)
    return _ESTIMATOR[women]


def to_player(g, c, j: dict):
    """The junior as a professional player of club c."""
    from . import attributes, ratings, transfers
    from .model import Player
    pid = f"{c.id}#Y{j['id'][1:]}"
    p = Player(pid, j["name"], j["line"], j["age"], j["nat"], round(j["rating"], 1), "academy", c.id)
    p.woman = bool(getattr(c, "women", False))
    est = _estimator(p.woman)
    if est.ok:
        p.ea = est.estimate(j["line"], p.rating, p.age, pid, [j["pos"]])
        p.attrs = attributes.engine_attrs(p.ea)
    else:
        p.attrs = attributes.estimate(j["line"], p.rating, pid)
    if j.get("trait") and j["trait"] in p.attrs:     # found by a scout for this quality (fm/scouting.py)
        from .scouting import TRAIT_BOOST
        p.attrs[j["trait"]] = min(99.0, p.attrs[j["trait"]] + TRAIT_BOOST)
        attributes.sync_full(p)
    attributes.finish(p)
    p.potential = max(p.rating, j["potential"])
    p.youth_club = c.id
    from . import economy
    p.value_eur = economy.market_value(g, p)
    used = {g.w.players[x].number for x in c.player_ids if x in g.w.players}
    p.number = next((n for n in list(range(13, 100)) if n not in used), None)
    p.wage = max(ratings.WAGE_FLOOR, round(transfers.market_wage(g, p, c.id) * 0.7, -2))
    p.contract_until = g.year + 3
    return p


def promote(g, cid: str, jid: str, auto: bool = False) -> dict:
    from . import transfers
    c = g.w.clubs[cid]
    j = next((x for x in getattr(c, "academy", []) if x["id"] == jid), None)
    if not j:
        return {"error": "No such junior."}
    p = to_player(g, c, j)
    c.academy.remove(j)
    g.w.players[p.id] = p
    from . import u20
    u20.rekey(g, j["id"], p.id)
    transfers._joined(g, cid, p.id)
    if cid == g.user:
        transfers._log(g, p, None, cid, 0.0, "academy")
        text = f"{p.name} ({j['pos']}, {p.age}) is promoted from the academy" + (" (too old for the juniors)." if auto else ".")
        if auto:
            from . import messages
            messages.note(g, "academy", text, subject=f"Promoted: {p.name}")
        else:
            g.news.append(f"{g.date}: {text}")
    return {"msg": f"{p.name} joins the squad on a youth contract until {p.contract_until}.", "pid": p.id}


def release(g, cid: str, jid: str) -> dict:
    c = g.w.clubs[cid]
    j = next((x for x in getattr(c, "academy", []) if x["id"] == jid), None)
    if not j:
        return {"error": "No such junior."}
    c.academy.remove(j)
    return {"msg": f"{j['name']} leaves the academy."}


def season_end(g):
    """Birthdays, the oldest leave (promoted or released), AI clubs promote the ready, then the tryouts."""
    ensure(g)
    rng = random.Random(f"tryouts|{g.year}")
    for c in list(g.w.clubs.values()):
        if not _is_club(c.id):
            continue
        acad = c.academy
        for j in acad:
            j["age"] += 1
        user = c.id == g.user
        for j in [x for x in acad if x["age"] >= 20]:
            if user or len(c.player_ids) < AI_SQUAD_ROOM:
                promote(g, c.id, j["id"], auto=True)
            else:
                acad.remove(j)
        if not user:      # AI clubs: the 19-year-olds, and younger ones who are nearly ready, while there is room
            ready = [x for x in acad if x["age"] >= 19 or (x["age"] >= 17 and x["rating"] >= c.reputation - 10)]
            for j in sorted(ready, key=lambda x: -x["rating"]):
                if len(c.player_ids) >= AI_SQUAD_ROOM:
                    break
                promote(g, c.id, j["id"])
        cap = ACADEMY_MAX["user" if user else "ai"]
        n = 4 + (1 if c.reputation >= 70 else 0) + (1 if rng.random() < 0.4 else 0) + (1 if rng.random() < 0.3 else 0)
        if not user:              # enough juniors for the U20 side; a thinning squad holds bigger tryouts
            from .u20 import AI_ACADEMY_TARGET
            n = max(n, AI_ACADEMY_TARGET - len(acad))
            n += (1 if len(c.player_ids) < 26 else 0) + (1 if len(c.player_ids) < 23 else 0)
        n = max(0, min(n, cap - len(acad)))
        for _ in range(n):
            acad.append(new_junior(g, c, rng))
        if user:
            from . import messages
            messages.note(g, "academy", f"academy tryouts: {n} new junior{'s' if n != 1 else ''} join the academy"
                          + (" (it is full)." if not n else "."), subject="Academy tryouts")
    from . import renewal
    renewal.top_up(g)


# ---------------------------------------------------------------------------------------------- retirement
def retire_age(p) -> float:
    if p.position == "GK":
        return round(max(35.0, min(40.0, 37.0 + 1.2 * _gauss(p.id))), 1)
    return round(max(33.0, min(38.0, 35.3 + 1.1 * _gauss(p.id))), 1)


def _gauss(key: str) -> float:
    u1, u2 = max(1e-9, _h(key, "ret1")), _h(key, "ret2")
    import math
    return math.sqrt(-2 * math.log(u1)) * math.cos(2 * math.pi * u2)


def log_injury(p, days: int, year: int):
    """Keep the tally of injuries per season (count, days) for the retirement wish."""
    if days <= 0:
        return
    log = getattr(p, "injury_log", None)
    if log is None:
        log = p.injury_log = {}
    n, d = log.get(year, (0, 0))
    log[year] = (n + 1, d + days)


def injury_burden(p, year: int) -> tuple:
    """(injuries, days out) over this season and the two before."""
    log = getattr(p, "injury_log", None) or {}
    n = sum(log.get(y, (0, 0))[0] for y in range(year - INJURY_WINDOW + 1, year + 1))
    d = sum(log.get(y, (0, 0))[1] for y in range(year - INJURY_WINDOW + 1, year + 1))
    return n, d


def too_many_injuries(p, year: int) -> bool:
    n, d = injury_burden(p, year)
    return d >= 150 or n >= 6


def wish(p, g) -> str:
    """'' if the player is happy to go on; 'age' or 'injuries' if he wants to retire."""
    if getattr(p, "frozen", False):
        return ""
    w = getattr(p, "wants_retire", "")
    if w:
        return w
    if p.age is not None and p.age >= retire_age(p):
        return "age"
    return ""


def can_retire(p, g) -> bool:
    if p.retired or p.club_id != g.user or p.age is None:
        return False
    return bool(wish(p, g)) or p.age >= max(33.0, retire_age(p) - 1)


def update_wishes(g):
    """At the end of a season (after birthdays): who wants to stop. Injuries can make a 29+ player want to."""
    rng = random.Random(f"wishes|{g.year}")
    for p in g.w.players.values():
        if p.retired or p.age is None or getattr(p, "frozen", False):
            continue
        if p.age >= retire_age(p):
            p.wants_retire = "age"
        elif p.age >= EARLY_AGE and not getattr(p, "wants_retire", "") and too_many_injuries(p, g.year):
            n, d = injury_burden(p, g.year)
            chance = min(0.25, 0.04 + 0.0004 * max(0, d - 150) + 0.01 * max(0, n - 6) + 0.01 * (p.age - EARLY_AGE))
            if rng.random() < chance:
                p.wants_retire = "injuries"
                if p.club_id == g.user:
                    from . import messages
                    messages.note(g, "squad", f"{p.name} ({p.age}), worn down by injuries ({n} in three seasons, "
                                  f"{d} days out), is thinking of retiring.", subject=f"{p.name} is thinking of retiring")
        if p.club_id == g.user and getattr(p, "wants_retire", "") == "age" and p.age == int(retire_age(p) + 0.999):
            from . import messages
            messages.note(g, "squad", f"{p.name} ({p.age}) is thinking of retiring.",
                          subject=f"{p.name} is thinking of retiring")


def retire(g, pid: str, junior_name_: str = "") -> dict:
    """The user retires one of his players; a new junior of the same line joins the academy."""
    from . import transfers
    p = g.w.players.get(pid)
    if not p or p.club_id != g.user:
        return {"error": "Not one of your players."}
    if not can_retire(p, g):
        return {"error": f"{p.name} ({p.age}) is not thinking of retiring yet."}
    ensure(g)
    c = g.w.clubs[g.user]
    transfers._left(g, c.id, p.id)
    transfers._drop_offers(g, p.id)
    transfers._log(g, p, c.id, None, 0.0, "retired")
    p.club_id, p.retired, p.listed, p.loan = None, True, "", None
    rng = random.Random(f"retire-junior|{pid}|{g.date}")
    name = (junior_name_ or "").strip()[:40] or None
    j = new_junior(g, c, rng, age=rng.choice([16, 17]), line=p.position, name=name)
    c.academy.append(j)
    g.news.append(f"{g.date}: {p.name} retires at {p.age}. {j['name']} ({j['pos']}, {j['age']}) joins the academy.")
    return {"msg": f"{p.name} retires. {j['name']} ({j['pos']}, {j['age']}) joins your academy.", "junior": j["id"]}


def retire_at_season_end(g, p) -> bool:
    """Called for the user's players whose contract ends: those who want to stop retire, with a new junior."""
    if p.club_id != g.user or not wish(p, g):
        return False
    return "error" not in retire(g, p.id)


# ---------------------------------------------------------------------------------------------- json
def junior_json(j: dict) -> dict:
    lo, hi = potential_range(j)
    return {"id": j["id"], "name": j["name"], "pos": j["pos"], "line": j["line"], "age": j["age"], "nat": j["nat"],
            "rating": round(j["rating"]), "potential": [lo, hi], "since": j["since"], "star": hi >= 85}


def retirement_json(g, p) -> dict:
    n, d = injury_burden(p, g.year)
    return {"wish": wish(p, g), "retire_age": int(retire_age(p)), "can_retire": can_retire(p, g),
            "injuries": n, "injury_days": d, "too_many_injuries": too_many_injuries(p, g.year)}


def academy_json(g) -> dict:
    from .positions import detail
    ensure(g)
    c = g.w.clubs[g.user]
    squad = [g.w.players[x] for x in c.player_ids if x in g.w.players]
    veterans = [dict(id=p.id, name=p.name, pos=detail(p), age=p.age, rating=round(p.rating), **retirement_json(g, p))
                for p in squad if p.age and (p.age >= 31 or wish(p, g) or too_many_injuries(p, g.year))]
    veterans.sort(key=lambda v: (not v["can_retire"], -(v["age"] or 0)))
    return {"juniors": sorted((junior_json(j) for j in c.academy), key=lambda j: (-j["age"], -j["rating"])),
            "max": ACADEMY_MAX["user"], "squad": len(c.player_ids), "veterans": veterans,
            "reputation": round(c.reputation, 1)}
