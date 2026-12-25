"""Training as in Football Manager: the week day by day, individual work, mentors, new positions and playstyles.

The plan of fm/training.py (a focus and an intensity) stays, and is what a club does until its manager switches the
day-by-day programme on. Then the week is a table of 7 days with two sessions each, picked from SESSIONS, and

  growth     what grows is what was trained: the week's sessions are the focus (fm/development.py)
  energy     each day costs or gives back what its sessions do
  injuries   follow the load
  matches    sessions for the next match (PREP) in its last five days lift the side in it, a little
  style      the tactical sessions teach the style of play in use
  chemistry  team bonding counts as playing together (fm/chemistry.py)

With "around the matches" on, a match day is the match, the day after is for recovery, and the day before is light.

Individual work goes on in either case: one thing a player works on, how hard, a position he is learning (his natural
neighbours in about three months, a strange one in up to a year; playing there helps), or a playstyle. A mentor passes
his character on to up to three younger players, week by week (fm/mind.py).
"""
from __future__ import annotations

from datetime import timedelta

from . import mind, positions

# id -> (label, group, load, {attribute: weight}, prep points, style, hint)
SESSIONS = {
    "rest": ("Rest", "easy", -1.0, {}, 0, 0, "Legs come back."),
    "recovery": ("Recovery", "easy", -.6, {}, 0, 0, "Pool, massage, a light run."),
    "endurance": ("Endurance", "physical", 1.5, {"stamina": 3.0, "physical": .6}, 0, 0, "Legs for ninety minutes."),
    "speed": ("Speed", "physical", 1.2, {"pace": 3.0}, 0, 0, "Sprints and changes of direction."),
    "strength": ("Strength", "physical", 1.2, {"physical": 2.4, "aerial": 1.0}, 0, 0, "The gym."),
    "passing": ("Passing", "technical", .8, {"passing": 3.0, "technique": .6}, 0, 0, "Short, long and the last pass."),
    "dribbling": ("Dribbling", "technical", .8, {"technique": 3.0, "pace": .4}, 0, 0, "One against one."),
    "finishing": ("Finishing", "technical", .8, {"shooting": 3.0}, 0, 0, "From everywhere."),
    "crossing": ("Crosses and headers", "technical", .9, {"passing": 1.2, "aerial": 2.0}, 0, 0, "Wide men and the box."),
    "defending": ("Defending", "technical", 1.0, {"defending": 3.0, "aerial": .5}, 0, 0, "Marking and tackling."),
    "keepers": ("Goalkeepers", "technical", .5, {"goalkeeping": 3.0}, 0, 0, "The keepers work apart."),
    "attack": ("Attacking moves", "tactical", .8, {"technique": .8, "passing": .8, "shooting": .5}, 1.0, 1.0, "How we create chances."),
    "shape": ("Defensive shape", "tactical", .8, {"defending": 1.4}, 1.0, 1.0, "Lines close together."),
    "pressing": ("Pressing", "tactical", 1.3, {"stamina": 1.2, "defending": .6}, .8, 1.0, "When to jump, and who covers."),
    "possession": ("Possession", "tactical", .9, {"passing": 1.4, "technique": .8}, .6, 1.0, "Rondos and patience."),
    "setpieces": ("Set pieces", "tactical", .4, {"aerial": .5}, 1.2, 0, "Corners and free kicks, ours and theirs."),
    "opponent": ("The next opponent", "match", .3, {}, 2.0, .3, "Video and a walk-through."),
    "walk": ("Walk-through", "match", .2, {}, 1.2, .5, "The eleven, at walking pace."),
    "bonding": ("Team bonding", "team", -.3, {}, .3, 0, "A barbecue does more than it seems."),
    "community": ("Day with the supporters", "team", -.2, {}, 0, 0, "Open training, autographs, schools."),
}
GROUPS = {"easy": "Rest", "physical": "Physical", "technical": "Technique", "tactical": "Tactics", "match": "Match", "team": "Team"}
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
WEEKS = {
    "balanced": ("Balanced week", [["recovery", "rest"], ["passing", "shape"], ["endurance", "attack"], ["finishing", "pressing"],
                                   ["setpieces", "opponent"], ["walk", "rest"], ["rest", "rest"]]),
    "physical": ("Pre-season", [["endurance", "strength"], ["speed", "passing"], ["endurance", "shape"], ["strength", "attack"],
                                ["endurance", "bonding"], ["speed", "possession"], ["rest", "rest"]]),
    "technical": ("On the ball", [["recovery", "passing"], ["dribbling", "finishing"], ["possession", "crossing"], ["passing", "dribbling"],
                                  ["finishing", "setpieces"], ["walk", "rest"], ["rest", "rest"]]),
    "tactical": ("The tactics board", [["recovery", "shape"], ["attack", "possession"], ["pressing", "shape"], ["attack", "setpieces"],
                                       ["opponent", "shape"], ["walk", "rest"], ["rest", "rest"]]),
    "defensive": ("Keep them out", [["recovery", "defending"], ["shape", "strength"], ["defending", "pressing"], ["shape", "crossing"],
                                    ["setpieces", "opponent"], ["walk", "rest"], ["rest", "rest"]]),
    "attacking": ("Go for goal", [["recovery", "finishing"], ["attack", "dribbling"], ["speed", "crossing"], ["finishing", "attack"],
                                  ["setpieces", "opponent"], ["walk", "rest"], ["rest", "rest"]]),
    "light": ("A week to breathe", [["rest", "recovery"], ["passing", "rest"], ["shape", "bonding"], ["possession", "rest"],
                                    ["setpieces", "rest"], ["walk", "rest"], ["rest", "rest"]]),
}
PREP_FULL, PREP_LIFT = 7.0, .010              # prep points for the whole lift
USUAL_LOAD = .55                              # a session, on average

FOCI = {
    "quick": ("Quickness", {"pace": 3.0}), "legs": ("Endurance", {"stamina": 3.0}), "power": ("Strength", {"physical": 3.0}),
    "air": ("Heading", {"aerial": 3.0}), "pass": ("Passing", {"passing": 3.0}), "ball": ("Dribbling and control", {"technique": 3.0}),
    "shot": ("Finishing", {"shooting": 3.0}), "def": ("Marking and tackling", {"defending": 3.0}), "gk": ("Shot-stopping", {"goalkeeping": 3.0}),
    "weak": ("The weaker foot", {}),
}
LOADS = {"half": ("Half load", .6, 1.15), "normal": ("As the squad", 1.0, 1.0), "extra": ("Extra sessions", 1.25, .88)}   # growth, energy
STYLE_WEEKS, WEAK_WEEKS = 22, 40
MENTEES, GROUPS_MAX = 3, 4


def state(g) -> dict:
    s = getattr(g, "camp", None)
    if not isinstance(s, dict) or s.get("club") != g.user:
        s = g.camp = {"club": g.user, "on": False, "around": True, "week": [list(d) for d in WEEKS["balanced"][1]], "name": "balanced", "done": [],
                      "own": {}, "mentors": []}
    return s


# ------------------------------------------------------------------------------------------------ the days
def _match_days(g, a, b) -> set:
    return {f.date for f in g.user_fixtures() if a <= f.date <= b and not getattr(f, "played", False)} if g.user else set()


def day_plan(g, d, matches: set, last=None) -> list:
    """The two sessions of a day."""
    s = state(g)
    base = list(s["week"][d.weekday()])
    if not s["around"]:
        return ["match", base[1]] if d in matches else base
    if d in matches:
        return ["walk", "match"]
    if d - timedelta(1) in matches or last == d - timedelta(1):
        return ["recovery", "rest"]
    if d + timedelta(1) in matches:
        return [x if SESSIONS[x][2] <= .5 else "opponent" if i == 0 else "rest" for i, x in enumerate(base)]
    return base


def daily(g):
    """What was trained today, and what it did to the legs."""
    if not g.user or getattr(g, "replay", None):
        return
    s = state(g)
    c = g.w.clubs[g.user]
    if not s["on"]:
        c.training.pop("custom", None)
        return
    last = s.get("last_match")
    from datetime import date
    today = _match_days(g, g.date, g.date + timedelta(1))
    played = any(f.date == g.date and f.played for comp in g.comps.values() for f in comp.fixtures if g.user in (f.home, f.away))
    if played:
        s["last_match"] = g.date.isoformat()
    plan = ["walk", "match"] if played else day_plan(g, g.date, today, date.fromisoformat(last) if last else None)
    s["done"].append([g.date.isoformat(), plan])
    del s["done"][:-28]
    load = sum(SESSIONS[x][2] for x in plan if x in SESSIONS)
    prep = sum(SESSIONS[x][4] for x in plan if x in SESSIONS)
    s["prep"] = 0.0 if played else min(PREP_FULL, .82 * s.get("prep", 0.0) + prep)
    from . import chemistry, staff
    for x in plan:
        if x == "bonding":
            chemistry.bond(g, .25)
            for p in g.w.squad(g.user):
                p.morale = min(95.0, p.morale + .4)
        elif x == "community":
            from . import confidence
            confidence._move(confidence.state(g), "fans", .35)
    w = {}
    for _, day in s["done"][-7:]:
        for x in day:
            for a, k in SESSIONS.get(x, (0, 0, 0, {}))[3].items():
                w[a] = w.get(a, 0.0) + k
    loads = [sum(SESSIONS[x][2] for x in d if x in SESSIONS) for _, d in s["done"][-7:]]
    mean = sum(loads) / max(1, len(loads)) / 2.0
    # weights as a focus: what is trained most grows up to about 2.5 times as fast as what is not trained at all
    top = max(w.values(), default=0.0)
    from .model import ATTRIBUTES
    focus = {a: .5 + (2.0 * w.get(a, 0.0) / top if top else .5) for a in ATTRIBUTES}
    k = sum(focus.values()) / len(focus)
    c.training["custom"] = {"weights": {a: round(v / k * 1.15, 3) for a, v in focus.items()},
                            "mult": round(max(.35, min(1.6, .55 + .85 * mean / USUAL_LOAD * .55)), 3),
                            "recovery": round(max(.70, min(1.35, 1.12 - .20 * load)), 3), "injury": round(max(.0008, .0030 * (max(.1, mean) / USUAL_LOAD) ** 1.5), 5),
                            "style": sum(SESSIONS[x][5] for _, d in s["done"][-7:] for x in d if x in SESSIONS)}


def match_lift(g) -> float:
    """The next match's share of the week's work."""
    s = getattr(g, "camp", None)
    if not isinstance(s, dict) or not s.get("on") or s.get("club") != g.user:
        return 1.0
    return 1.0 + PREP_LIFT * (min(PREP_FULL, s.get("prep", 0.0)) / PREP_FULL - .35)


# ------------------------------------------------------------------------------------------------ one player
def own(g, pid: str) -> dict:
    s = getattr(g, "camp", None)
    return (s["own"].get(pid) or {}) if isinstance(s, dict) and s.get("club") == g.user else {}


def own_focus(g, p, focus: dict) -> tuple:
    """(what grows, how fast) for one of the user's players: the club's focus, and his own work on top."""
    o = own(g, p.id)
    k = 1.0
    if o.get("focus") in FOCI and FOCI[o["focus"]][1]:
        focus = {a: .75 * focus.get(a, .45) for a in ("pace", "stamina", "physical", "aerial", "passing", "technique", "shooting", "defending", "goalkeeping")}
        for a, w in FOCI[o["focus"]][1].items():
            focus[a] = focus.get(a, 0.0) + w * .8
    if o.get("load") in LOADS:
        k = LOADS[o["load"]][1]
        if k > 1:                                    # extra sessions only help who takes them seriously
            k = 1 + (k - 1) * (.4 + 1.2 * mind.get(p, "professionalism") / 100.0)
    from . import staff
    extra = staff.growth(g)
    if extra:
        focus = {a: v * extra.get(a, 1.0) for a, v in focus.items()}
        k *= sum(extra.get(a, 1.0) for a in focus) / max(1, len(focus))
    return focus, k


def position_weeks(p, pos: str) -> int:
    f = positions.fit(p, pos)
    w = 9 + 95 * (1 - f)
    return int(round(max(8, w * (.8 if (p.age or 26) <= 21 else 1.0 if (p.age or 26) <= 27 else 1.35))))


def can_learn(p, pos: str) -> bool:
    return pos in positions.ORDER and pos != positions.detail(p) and pos not in positions.alts(p) and pos != "GK" and p.position != "GK"


def styles_for(p) -> list:
    """Playstyles he could learn, the likeliest first."""
    sub = (p.ea or {}).get("sub") or {}
    have = {str(x).rstrip("+") for x in (p.ea or {}).get("playstyles") or []}
    out = []
    for name, need in (KEEPER_STYLES if p.position == "GK" else STYLE_NEEDS).items():
        if name in have:
            continue
        v = sum(sub.get(k, 50) for k in need) / len(need)
        out.append((v - p.rating, name))
    return [n for d, n in sorted(out, reverse=True)[:8]]


STYLE_NEEDS = {
    "Finesse Shot": ("skill_curve", "attacking_finishing"), "Power Shot": ("power_shot_power", "power_long_shots"), "Dead Ball": ("skill_fk_accuracy", "skill_curve"),
    "Chip Shot": ("attacking_finishing", "skill_ball_control"), "Incisive Pass": ("mentality_vision", "attacking_short_passing"),
    "Pinged Pass": ("attacking_short_passing", "power_shot_power"), "Long Ball Pass": ("skill_long_passing", "mentality_vision"),
    "Tiki Taka": ("attacking_short_passing", "skill_ball_control"), "Whipped Pass": ("attacking_crossing", "skill_curve"),
    "First Touch": ("skill_ball_control", "movement_reactions"), "Technical": ("skill_dribbling", "skill_ball_control"), "Rapid": ("movement_sprint_speed", "skill_dribbling"),
    "Press Proven": ("power_strength", "mentality_composure"), "Quick Step": ("movement_acceleration", "movement_agility"), "Relentless": ("power_stamina", "movement_reactions"),
    "Jockey": ("defending_standing_tackle", "movement_agility"), "Block": ("defending_awareness", "movement_reactions"), "Intercept": ("mentality_interceptions", "movement_reactions"),
    "Anticipate": ("defending_standing_tackle", "mentality_interceptions"), "Slide Tackle": ("defending_sliding_tackle", "mentality_aggression"),
    "Bruiser": ("power_strength", "mentality_aggression"), "Aerial Fortress": ("attacking_heading_accuracy", "power_jumping"),
    "Precision Header": ("attacking_heading_accuracy", "mentality_positioning"), "Low Driven Shot": ("attacking_finishing", "power_shot_power"),
    "Enforcer": ("power_strength", "skill_dribbling"), "Inventive": ("skill_curve", "mentality_vision"), "Gamechanger": ("skill_curve", "attacking_volleys"),
    "Acrobatic": ("attacking_volleys", "movement_balance"), "Trickster": ("skill_dribbling", "movement_agility"), "Long Throw": ("power_strength", "attacking_crossing")}
KEEPER_STYLES = {
    "Far Reach": ("goalkeeping_diving", "goalkeeping_reflexes"), "Footwork": ("goalkeeping_reflexes", "movement_reactions"),
    "Cross Claimer": ("goalkeeping_handling", "goalkeeping_positioning"), "Rush Out": ("goalkeeping_positioning", "movement_acceleration"),
    "Far Throw": ("goalkeeping_kicking", "power_strength"), "Deflector": ("goalkeeping_reflexes", "goalkeeping_handling")}


def set_own(g, pid: str, body: dict) -> dict:
    p = g.w.players.get(pid)
    if p is None or p.club_id != g.user:
        return {"ok": False, "msg": "Pick one of your players."}
    s = state(g)
    o = dict(s["own"].get(pid) or {})
    if "focus" in body:
        o["focus"] = body["focus"] if body["focus"] in FOCI else ""
    if "load" in body:
        o["load"] = body["load"] if body["load"] in LOADS else ""
    if "pos" in body:
        pos = body["pos"]
        if pos and not can_learn(p, pos):
            return {"ok": False, "msg": f"{p.name} cannot learn that position."}
        if (o.get("pos") or {}).get("id") != pos:
            o["pos"] = {"id": pos, "done": 0.0} if pos else None
    if "style" in body:
        st = body["style"]
        if st and st not in styles_for(p):
            return {"ok": False, "msg": f"{p.name} cannot learn that playstyle."}
        if (o.get("style") or {}).get("id") != st:
            o["style"] = {"id": st, "done": 0.0} if st else None
    o = {k: v for k, v in o.items() if v}
    if o:
        s["own"][pid] = o
    else:
        s["own"].pop(pid, None)
    return {"ok": True, "msg": ""}


def weekly(g):
    """Monday: individual work, mentors."""
    if not g.user or getattr(g, "replay", None):
        return
    s = state(g)
    from . import messages
    ids = set(g.w.clubs[g.user].player_ids)
    s["own"] = {k: v for k, v in s["own"].items() if k in ids}
    slots = {}
    lu = getattr(g, "user_lineup", None) or {}
    for pid, slot in zip(lu.get("slots") or [], lu.get("slot_roles") or positions.slots_of(g.tactic(g.user).formation)):
        slots[pid] = slot
    for pid, o in s["own"].items():
        p = g.w.players[pid]
        if p.injured_days > 6 or p.loan and p.club_id != g.user:
            continue
        pro = .7 + .6 * mind.get(p, "professionalism") / 100.0
        busy = 1.0 / max(1, sum(1 for k in ("pos", "style") if o.get(k)) + (o.get("focus") == "weak"))
        if o.get("pos"):
            pos = o["pos"]["id"]
            o["pos"]["done"] = o["pos"]["done"] + 100.0 / position_weeks(p, pos) * pro * (.6 + .4 * busy) * (1.5 if slots.get(pid) == pos else 1.0)
            if o["pos"]["done"] >= 100:
                if p.ea is not None:
                    p.ea["alt_positions"] = positions.alts(p) + [pos]
                messages.post(g, "squad", f"{p.name} has learned a new position", f"{p.name} can now play as {pos} as an alternative position.",
                              {"kind": "talks", "pid": pid})
                o["pos"] = None
        if o.get("style"):
            age = p.age or 26
            o["style"]["done"] = o["style"]["done"] + 100.0 / STYLE_WEEKS * pro * (.6 + .4 * busy) * (1.15 if age <= 21 else 1.0 if age <= 27 else .6)
            if o["style"]["done"] >= 100:
                name = o["style"]["id"]
                if p.ea is not None:
                    p.ea["playstyles"] = list(p.ea.get("playstyles") or []) + [name]
                p.learned = list(p.learned or []) + [name]
                messages.post(g, "squad", f"{p.name} has a new playstyle", f"{p.name} has made it part of his game: {name}.", {"kind": "talks", "pid": pid})
                o["style"] = None
        if o.get("focus") == "weak" and p.ea is not None and (p.ea.get("weak_foot") or 3) < 5:
            o["weak"] = o.get("weak", 0.0) + 100.0 / WEAK_WEEKS * pro * busy * (1.2 if (p.age or 26) <= 21 else .8)
            if o["weak"] >= 100:
                p.ea["weak_foot"] = int(p.ea.get("weak_foot") or 3) + 1
                o["weak"] = 0.0
                messages.post(g, "squad", f"{p.name}'s weaker foot", f"Months of extra work have paid off: {p.name}'s weaker foot is worth {p.ea['weak_foot']} stars now.",
                              {"kind": "talks", "pid": pid})
    s["own"] = {k: {a: b for a, b in v.items() if b} for k, v in s["own"].items()}
    keep = []
    for grp in s["mentors"]:
        m = g.w.players.get(grp["mentor"])
        grp["pupils"] = [x for x in grp["pupils"] if x in ids]
        if m is None or m.id not in ids or not grp["pupils"]:
            continue
        keep.append(grp)
        a = mind.of(m)
        pull = .010 + .00025 * a["leadership"]
        for pid in grp["pupils"]:
            p = g.w.players[pid]
            b = mind.of(p)
            slow = 1.0 if (p.age or 26) <= 20 else .7 if (p.age or 26) <= 23 else .4
            for k in ("professionalism", "determination", "ambition", "temperament", "pressure", "loyalty"):
                if k in a:
                    mind.shift(p, k, pull * slow * (a[k] - b[k]))
    s["mentors"] = keep


def mentor_ok(g, m, p) -> str:
    if m.id == p.id:
        return "A player cannot be his own mentor."
    if (m.age or 26) < (p.age or 26) + 3:
        return f"{m.name} is not old enough to teach {p.name}."
    return ""


def set_mentors(g, groups: list) -> dict:
    s, ids, seen, out = state(g), set(g.w.clubs[g.user].player_ids), set(), []
    for grp in (groups or [])[:GROUPS_MAX]:
        m = grp.get("mentor")
        if m not in ids or m in seen:
            continue
        seen.add(m)
        pupils = []
        for x in (grp.get("pupils") or [])[:MENTEES]:
            if x in ids and x not in seen:
                why = mentor_ok(g, g.w.players[m], g.w.players[x])
                if why:
                    return {"ok": False, "msg": why}
                seen.add(x)
                pupils.append(x)
        out.append({"mentor": m, "pupils": pupils})
    s["mentors"] = out
    return {"ok": True, "msg": ""}


# ------------------------------------------------------------------------------------------------ the page
def set_week(g, body: dict) -> dict:
    s = state(g)
    if "on" in body:
        s["on"] = bool(body["on"])
        if not s["on"]:
            g.w.clubs[g.user].training.pop("custom", None)
    if "around" in body:
        s["around"] = bool(body["around"])
    if body.get("name") in WEEKS:
        s["week"], s["name"] = [list(d) for d in WEEKS[body["name"]][1]], body["name"]
    if "day" in body and body.get("session") in SESSIONS:
        d, h = int(body["day"]), int(body.get("half", 0))
        if 0 <= d < 7 and h in (0, 1):
            s["week"][d][h] = body["session"]
            s["name"] = ""
    return {"ok": True, "msg": ""}


def to_json(g) -> dict:
    s = state(g)
    from . import staff
    ahead = _match_days(g, g.date, g.date + timedelta(10))
    from datetime import date
    last = date.fromisoformat(s["last_match"]) if s.get("last_match") else None
    nxt = [{"date": (g.date + timedelta(i)).isoformat(), "plan": day_plan(g, g.date + timedelta(i), ahead, last)} for i in range(7)]
    squad = sorted(g.w.squad(g.user), key=positions.sort_key)
    rows = []
    for p in squad:
        o = s["own"].get(p.id) or {}
        rows.append({"id": p.id, "name": p.name, "pos": positions.detail(p), "alts": positions.alts(p), "age": p.age, "rating": round(p.rating),
                     "potential": round(p.potential), "focus": o.get("focus", ""), "load": o.get("load", ""),
                     "newpos": o.get("pos"), "weeks": position_weeks(p, o["pos"]["id"]) if o.get("pos") else None, "style": o.get("style"),
                     "weak": round(o["weak"]) if o.get("weak") else None, "weak_foot": (p.ea or {}).get("weak_foot"),
                     "learn": [x for x in positions.ORDER if can_learn(p, x)], "styles": styles_for(p), "gk": p.position == "GK",
                     "type": mind.kind(p)[1], "lead": mind.get(p, "leadership"), "pro": mind.get(p, "professionalism")})
    cu = g.w.clubs[g.user].training.get("custom") or {}
    return {"on": s["on"], "around": s["around"], "week": s["week"], "name": s["name"], "next": nxt, "days": list(DAYS),
            "sessions": [{"id": k, "label": v[0], "group": v[1], "load": v[2], "prep": v[4], "hint": v[6]} for k, v in SESSIONS.items()],
            "groups": GROUPS, "weeks": [{"id": k, "label": v[0]} for k, v in WEEKS.items()], "prep": round(100 * min(1.0, s.get("prep", 0.0) / PREP_FULL)),
            "load": cu.get("mult"), "players": rows, "foci": [[k, v[0]] for k, v in FOCI.items()], "loads": [[k, v[0]] for k, v in LOADS.items()],
            "mentors": s["mentors"], "mentees": MENTEES, "groups_max": GROUPS_MAX}
