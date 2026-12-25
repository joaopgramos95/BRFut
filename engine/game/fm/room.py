"""The dressing room: what each player thinks of the manager, the role he was promised, complaints, transfer requests,
fines and promises.

Relationship (g.relations: player id -> 0-100, 50 a stranger) belongs to the manager, not to the club: a player he got
on with is easier to sign years later. It moves with minutes, results, talks, fines and promises kept or broken, by the
player's personality (fm/mind.py). It counts when a contract is negotiated (fm/transfers.py), when he asks to leave,
and as a point of chemistry (fm/chemistry.py).

Squad role (p.squad_role): what he was told he would be, ROLES below, each with the share of the football he expects.
Who has not been told anything takes himself for what his place in the squad says. Every week those who play much less
than their role promises grow restless; the impatient ones knock on the door: a case.

A case waits for the manager's word in the inbox (an "action": the calendar stops on the day it arrives). Its kinds:
minutes, leave, raise, late, misconduct, red, fight, broken (a promise not kept). Left alone for ANSWER_DAYS, silence is the
answer, and never a good one. At most one new case a week, so that the inbox stays readable.
"""
from __future__ import annotations

from datetime import date, timedelta

from . import mind

# role -> (label, the share of the minutes he expects, how it reads)
ROLES = {"star": ("Star player", .85, "Plays whenever fit; the side is built around him."),
         "important": ("Important player", .70, "In the eleven most weeks."),
         "regular": ("Regular starter", .55, "Starts more often than not."),
         "rotation": ("Squad rotation", .34, "Starts now and then, comes on often."),
         "backup": ("Backup", .10, "Plays when someone is missing."),
         "prospect": ("Prospect", .08, "Learns for now, his turn will come.")}
ORDER = list(ROLES)
WINDOW = 10                    # matches looked back at
ANSWER_DAYS = 14
QUIET = 45                     # days between two cases of the same player
START = 50.0


# ------------------------------------------------------------------------------------------------ relationship
def relations(g) -> dict:
    if not isinstance(getattr(g, "relations", None), dict):
        g.relations = {}
    return g.relations


def rel(g, p) -> float:
    return relations(g).get(p.id, START)


def word(v: float) -> str:
    return "Would run through a wall for you" if v >= 85 else "Very good" if v >= 70 else "Good" if v >= 57 else \
        "Neutral" if v >= 43 else "Strained" if v >= 28 else "Bad" if v >= 14 else "Broken"


def move(g, p, d: float, why: str = ""):
    r = relations(g)
    v = r.get(p.id, START)
    room = (100 - v) if d > 0 else v
    v = max(1.0, min(99.0, v + d * (.35 + .65 * min(1.0, room / 50.0))))
    r[p.id] = round(v, 1)
    if why and abs(d) >= 1.5:
        log = state(g)["why"].setdefault(p.id, [])
        log.append([g.date.isoformat(), why, round(d, 1)])
        del log[:-6]


WHY = {"captain": "Named captain", "armband": "Lost the armband", "praise": "You praised the form", "criticise": "You criticised the performances",
       "encourage": "You offered support", "fine": "Fined", "warn": "Warned", "forgive": "You let it go", "promise": "You promised minutes",
       "kept": "You kept your promise", "broken": "You broke a promise", "refused": "You refused to let go", "listed": "You agreed to a move",
       "silence": "You never answered", "role_up": "Given a bigger role", "role_down": "Given a smaller role", "bench": "Not playing enough",
       "minutes": "Playing regularly", "renewed": "New contract", "press": "Your words to the press", "press_bad": "Your words to the press",
       "raise": "You promised a new contract", "no_raise": "No new contract", "defended": "You stood by your player", "mentor": "Working with a mentor",
       "bid": "You turned down a big club's bid", "signed": "You brought him to the club", "cut": "Took a wage cut", "meeting": "Team meeting"}


def state(g) -> dict:
    s = getattr(g, "room", None)
    if not isinstance(s, dict):
        s = g.room = {"seq": 0, "cases": [], "promises": [], "play": {}, "why": {}, "last": {}, "talked": {}, "discipline": 50.0,
                      "club": g.user, "fines": 0.0}
    if s.get("club") != g.user:                     # a new club: a new dressing room (the relationships stay)
        s.update(cases=[], promises=[], play={}, last={}, talked={}, discipline=50.0, club=g.user, fines=0.0)
    return s


# ------------------------------------------------------------------------------------------------ squad roles
def natural_role(g, p, squad=None) -> str:
    """What his place in the squad says."""
    squad = squad if squad is not None else g.w.squad(p.club_id)
    ahead = sum(1 for q in squad if q.rating > p.rating and q.id != p.id)
    same = sum(1 for q in squad if q.rating > p.rating and q.position == p.position and q.id != p.id)
    if p.position == "GK":
        return "important" if same == 0 else "prospect" if (p.age or 26) <= 21 else "backup"
    if ahead < 3:
        return "star"
    if ahead < 9:
        return "important"
    if ahead < 14:
        return "regular"
    if (p.age or 26) <= 20:
        return "prospect"
    return "rotation" if ahead < 21 else "backup"


def role(g, p, squad=None) -> str:
    r = getattr(p, "squad_role", "")
    return r if r in ROLES else natural_role(g, p, squad)


def set_role(g, pid: str, r: str) -> dict:
    p = g.w.players.get(pid)
    if p is None or p.club_id != g.user or r not in ROLES:
        return {"ok": False, "msg": "Pick one of your players."}
    old = role(g, p)
    p.squad_role = r
    k = ORDER.index(old) - ORDER.index(r)
    if k > 0:
        move(g, p, 3.0 * min(3, k), "role_up")
        p.morale = min(95.0, p.morale + 2.0 * min(3, k))
        return {"ok": True, "msg": f"{p.name} is glad of the bigger role, and will expect the minutes that go with it."}
    if k < 0:
        hurt = 4.0 * min(3, -k) * (1.5 - mind.get(p, "professionalism") / 100.0)
        move(g, p, -hurt, "role_down")
        p.morale = max(5.0, p.morale - hurt)
        return {"ok": True, "msg": f"{p.name} does not like it, but knows what to expect now."}
    return {"ok": True, "msg": ""}


def expected(g, p, squad=None) -> float:
    return ROLES[role(g, p, squad)][1]


def share(g, p):
    """His share of the minutes of the last matches he could play, or None before MIN of them."""
    row = state(g)["play"].get(p.id) or []
    return sum(row) / len(row) if len(row) >= 4 else None


# ------------------------------------------------------------------------------------------------ after a match
def after_match(g, comp, f, m, res, i: int):
    if comp is None or getattr(comp, "kind", "") == "extra":
        return
    s = state(g)
    from . import intl
    side = m.sides[i]
    won = side.goals > m.sides[1 - i].goals
    squad = g.w.squad(g.user)
    for p in squad:
        mins = res.player_minutes.get(p.id, 0)
        if not mins and (not p.available or intl.on_duty(g, p.id, g.date)):
            continue
        row = s["play"].setdefault(p.id, [])
        row.append(round(min(1.0, mins / 90.0), 2))
        del row[:-WINDOW]
        if mins:
            r = res.ratings.get(p.id, 6.4)
            move(g, p, (.35 if won else -.05) + (.6 if r >= 7.8 else 0.0) + .25 * min(1.0, mins / 90.0))
    for pid in res.reds:
        p = g.w.players.get(pid)
        if p is not None and p.club_id == g.user and not getattr(g, "replay", None):
            second = any(e[2] == "red" and e[3] == p.name and e[4] for e in m.events)
            if not second or mind.get(p, "temperament") < 40:
                open_case(g, "red", p, opp=f.away if f.home == g.user else f.home)


# ------------------------------------------------------------------------------------------------ cases
def _short(g, p) -> dict:
    return {"id": p.id, "name": p.name, "pos": p.position}


def open_case(g, kind: str, p, **more):
    s = state(g)
    if any(c["pid"] == p.id and c["open"] for c in s["cases"]):
        return None
    s["seq"] += 1
    c = {"id": s["seq"], "kind": kind, "pid": p.id, "date": g.date.isoformat(), "open": True, **more}
    s["cases"].append(c)
    del s["cases"][:-60]
    s["last"][p.id] = g.date.isoformat()
    subject, text = _words(g, c, p)
    from . import messages
    messages.post(g, "squad", subject, text, {"kind": "room", "ref": c["id"], "pid": p.id},
                  sender=p.name if kind in ("minutes", "leave", "raise", "broken") else None)
    return c


LATE = ("arrived 40 minutes late for training", "missed the morning session and did not call", "was late for the team bus",
        "overslept and missed the video session")
NIGHT = ("was photographed in a nightclub two nights before a match", "posted a video mocking a team-mate",
         "gave an interview complaining about the club's facilities", "liked a post that asked for your head",
         "came back overweight from the days off")


def _words(g, c, p) -> tuple:
    k, n = c["kind"], p.name
    if k == "minutes":
        r = ROLES[role(g, p)][0]
        return (f"{n} wants to play more",
                f"“You told me what my place here would be: {r}. "
                f"I have played {round(100 * (share(g, p) or 0))}% of the minutes lately. What is the plan for me?”")
    if k == "leave":
        why = {"minutes": "I need to play, and it will not happen here.", "ambition": "I want to play at a higher level while I can.",
               "relation": "We do not get on, boss. It is better for everyone if I go.",
               "bid": "That offer was the chance of a lifetime, and you turned it down."}[c.get("why", "relation")]
        return f"{n} asks to leave", f"“{why} Please put me on the transfer list.”"
    if k == "raise":
        return (f"{n} wants a new contract",
                "“I earn less than players who do not do half of what I do here. I think I deserve better terms.”")
    if k == "late":
        return f"{n} breaks the rules", f"{n} {LATE[c['id'] % len(LATE)]}. The rest of the squad is watching how you deal with it."
    if k == "misconduct":
        return f"{n} in trouble", f"{n} {NIGHT[c['id'] % len(NIGHT)]}. The rest of the squad is watching how you deal with it."
    if k == "red":
        return (f"{n}'s red card", f"{n} left the side a player short against {_team(g, c.get('opp'))}. "
                "The captain says some in the squad expect you to do something about it.")
    if k == "fight":
        q = g.w.players.get(c.get("other"))
        return (f"A row in training: {n} and {q.name if q else 'a team-mate'}",
                f"{n} and {q.name if q else 'a team-mate'} came to blows after a hard tackle. They had to be pulled apart.")
    return (f"{n}: you gave me your word", "“You promised me more minutes. I waited, and nothing changed. Why should I believe you now?”")


def _team(g, cid) -> str:
    c = g.w.clubs.get(cid)
    return c.name if c else "the last opponent"


# kind -> [(choice, label)]
CHOICES = {
    "minutes": (("promise", "Promise more minutes"), ("explain", "Explain that others are ahead for now"),
                ("harder", "Tell him to earn it in training"), ("list", "Offer to put him on the transfer list")),
    "leave": (("list", "Agree: put him on the transfer list"), ("convince", "Try to change his mind"), ("refuse", "Refuse: he stays")),
    "raise": (("raise", "Promise new terms within two months"), ("later", "At the end of the season"), ("refuse", "He is paid what he is worth")),
    "late": (("forgive", "Let it go this time"), ("warn", "A formal warning"), ("fine1", "Fine: a week's wages"), ("fine2", "Fine: two weeks' wages")),
    "misconduct": (("forgive", "Stand by him in public"), ("warn", "A formal warning"), ("fine1", "Fine: a week's wages"), ("fine2", "Fine: two weeks' wages")),
    "red": (("forgive", "It happens: stand by him"), ("warn", "A formal warning"), ("fine1", "Fine: a week's wages"), ("fine2", "Fine: two weeks' wages")),
    "fight": (("both", "Fine both a week's wages"), ("one", "Fine only the one who started it"), ("talk", "Sit them down and talk it out"), ("ignore", "Leave them to it")),
    "broken": (("promise", "Give your word again"), ("sorry", "Apologise: it will not happen"), ("list", "Offer to put him on the transfer list")),
}
GRAVITY = {"late": .45, "misconduct": .70, "red": .55}        # how much each deserves


def case(g, cid):
    return next((c for c in state(g)["cases"] if c["id"] == cid), None)


def is_open(g, cid) -> bool:
    c = case(g, cid)
    p = g.w.players.get(c["pid"]) if c else None
    return bool(c and c["open"] and p is not None and p.club_id == g.user)


def choices(g, cid) -> list:
    c = case(g, cid)
    if not c:
        return []
    p = g.w.players.get(c["pid"])
    out = [list(x) for x in CHOICES[c["kind"]]]
    week = (p.wage or 0) / 52.0 if p else 0
    for x in out:
        if x[0] in ("fine1", "fine2", "both", "one"):
            x.append(round(week * (2 if x[0] == "fine2" else 1)))
    return out


def answer(g, cid, choice: str) -> dict:
    c = case(g, cid)
    if not is_open(g, cid) or choice not in dict(CHOICES[c["kind"]]):
        return {"ok": False, "msg": "That is settled already."}
    p = g.w.players[c["pid"]]
    c["open"] = False
    c["choice"] = choice
    s, n = state(g), p.name
    cool = mind.get(p, "temperament") / 100.0
    pro = mind.get(p, "professionalism") / 100.0
    k = c["kind"]
    if choice == "promise":
        s["promises"].append({"pid": p.id, "kind": "minutes", "until": (g.date + timedelta(45)).isoformat(), "from": len(s["play"].get(p.id) or [])})
        s["play"][p.id] = []
        again = k == "broken"
        move(g, p, 3 if again else 7, "promise")
        p.morale = min(95.0, p.morale + (3 if again else 6))
        return {"ok": True, "msg": f"{n} takes your word for it: more minutes over the next six weeks."}
    if choice in ("explain", "harder", "sorry", "convince", "later"):
        chance = {"explain": .30 + .5 * cool, "harder": .10 + .45 * pro + .35 * mind.get(p, "determination") / 100.0,
                  "sorry": .25 + .5 * cool, "later": .20 + .55 * mind.get(p, "loyalty") / 100.0,
                  "convince": .05 + .006 * rel(g, p) + .30 * mind.get(p, "loyalty") / 100.0}[choice]
        if g.rng.random() < chance:
            move(g, p, 2.5, "encourage")
            p.morale = min(95.0, p.morale + 2)
            return {"ok": True, "msg": {"explain": f"{n} understands, and will fight for the place.",
                                        "harder": f"{n} nods: “I will show you.”",
                                        "sorry": f"{n} appreciates your honesty.",
                                        "later": f"{n} can wait until the end of the season.",
                                        "convince": f"{n} agrees to stay and give it another go."}[choice]}
        move(g, p, -7, "bench" if choice != "later" else "no_raise")
        p.morale = max(5.0, p.morale - 7)
        if choice == "convince":
            p.listed = "sale"
            _price(g, p)
            return {"ok": True, "msg": f"{n} will not be moved, and is on the transfer list."}
        return {"ok": True, "msg": f"{n} walks out unconvinced."}
    if choice == "list":
        p.listed = "sale"
        _price(g, p)
        move(g, p, 4, "listed")
        p.morale = min(95.0, p.morale + 3)
        return {"ok": True, "msg": f"{n} is on the transfer list and thanks you for not standing in the way."}
    if choice == "refuse":
        hurt = 10 * (1.4 - .8 * pro)
        move(g, p, -hurt, "refused" if k == "leave" else "no_raise")
        p.morale = max(5.0, p.morale - hurt)
        return {"ok": True, "msg": f"{n} leaves your office without a word."}
    if choice == "raise":
        s["promises"].append({"pid": p.id, "kind": "raise", "until": (g.date + timedelta(60)).isoformat(), "wage": p.wage, "contract": p.contract_until})
        move(g, p, 5, "raise")
        return {"ok": True, "msg": f"{n} expects to hear from you within two months (Transfers › Contracts & list)."}
    if k == "fight":
        return _fight(g, c, p, choice)
    return _discipline(g, c, p, choice)


def _price(g, p):
    from . import transfers
    if not p.list_price:
        try:
            p.list_price = round(transfers.asking_price(g, p.id), -3)
        except Exception:
            p.list_price = round(p.value_eur or 0, -3)


def _fine(g, p, weeks: float) -> float:
    x = round((p.wage or 0.0) / 52.0 * weeks)
    g.w.clubs[g.user].money += x
    state(g)["fines"] = state(g).get("fines", 0.0) + x
    return x


def eur(x) -> str:
    from .transfers import eur as e
    return e(x)


def _discipline(g, c, p, choice: str) -> dict:
    """A breach of the rules: how the player takes it, and what the others learn from it."""
    s, n = state(g), p.name
    deserved = GRAVITY[c["kind"]]
    given = {"forgive": 0.0, "warn": .35, "fine1": .65, "fine2": 1.0}[choice]
    pro, cool = mind.get(p, "professionalism") / 100.0, mind.get(p, "temperament") / 100.0
    s["discipline"] = max(0.0, min(100.0, s["discipline"] + 14.0 * (given - .35)))
    harsh = given - deserved
    msg = f"{n} gets away with it." if choice == "forgive" else f"{n} accepts the warning." if choice == "warn" else ""
    if choice == "forgive":
        move(g, p, 5, "defended")
        p.morale = min(95.0, p.morale + 2)
        if pro < .5:
            msg = f"{n} thanks you. Not everybody in the squad is happy about it."
            _squad(g, -1.0, skip=p.id)
    elif choice == "warn":
        move(g, p, -1.5, "warn")
    else:
        x = _fine(g, p, 2 if choice == "fine2" else 1)
        hurt = max(2.0, 10.0 * harsh + 9.0 * (1 - cool) + 3.0 * (1 - pro))
        move(g, p, -hurt, "fine")
        p.morale = max(5.0, p.morale - .7 * hurt)
        if harsh > .3:
            _squad(g, -1.5, skip=p.id)
        else:
            _squad(g, .6, skip=p.id)
        mind.shift(p, "professionalism", .8 * pro)
        msg = f"{n} pays a fine of {eur(x)}" + (", and thinks it is too much." if harsh > .3 or cool < .35 else ".")
        if hurt >= 13 and rel(g, p) < 25:
            open_case(g, "leave", p, why="relation")
    return {"ok": True, "msg": msg}


def _fight(g, c, p, choice: str) -> dict:
    q = g.w.players.get(c.get("other"))
    if q is None:
        return {"ok": True, "msg": ""}
    s = state(g)
    if choice == "both":
        x = _fine(g, p, 1) + _fine(g, q, 1)
        for a in (p, q):
            move(g, a, -3, "fine")
        s["discipline"] = min(100.0, s["discipline"] + 5)
        return {"ok": True, "msg": f"Both pay a week's wages ({eur(x)} in all) and shake hands."}
    if choice == "one":
        x = _fine(g, p, 1)
        move(g, p, -8, "fine")
        move(g, q, 3, "defended")
        return {"ok": True, "msg": f"{p.name} pays {eur(x)} and feels singled out."}
    lead = max((mind.get(a, "leadership") for a in g.w.squad(g.user)), default=50)
    if choice == "talk" and g.rng.random() < .35 + lead / 200.0:
        for a in (p, q):
            move(g, a, 3, "meeting")
        _squad(g, 1.0)
        return {"ok": True, "msg": "They laugh about it in the end. The squad is closer for it."}
    s["discipline"] = max(0.0, s["discipline"] - 5)
    _squad(g, -1.5)
    return {"ok": True, "msg": "The bad blood stays, and the others feel it."}


def _squad(g, d: float, skip=None):
    for q in g.w.squad(g.user):
        if q.id != skip:
            q.morale = max(5.0, min(95.0, q.morale + d))


# ------------------------------------------------------------------------------------------------ the weeks
def weekly(g):
    """Restless players, promises that fall due, the odd breach of the rules. One new case at most."""
    if not g.user or getattr(g, "replay", None):
        return
    s = state(g)
    today = g.date.isoformat()
    squad = [p for p in g.w.squad(g.user) if not getattr(p, "frozen", False)]
    ids = {p.id: p for p in squad}
    for c in s["cases"]:                              # silence is an answer too
        if c["open"] and (g.date - date.fromisoformat(c["date"])).days >= ANSWER_DAYS:
            c["open"] = False
            p = ids.get(c["pid"])
            if p is not None:
                move(g, p, -6, "silence")
                p.morale = max(5.0, p.morale - 5)
    keep = []
    for pr in s["promises"]:
        p = ids.get(pr["pid"])
        if p is None:
            continue
        done = None
        if pr["kind"] == "minutes":
            got = share(g, p)
            if got is not None and len(s["play"][p.id]) >= 5 and got >= .8 * expected(g, p, squad):
                done = True
            elif pr["until"] <= today:
                done = got is None                   # (hurt or no matches: nobody's fault)
        elif pr["kind"] == "raise":
            if p.wage > 1.02 * pr["wage"] or p.contract_until > pr["contract"]:
                done = True
            elif pr["until"] <= today:
                done = False
        if done is None:
            keep.append(pr)
        elif done:
            move(g, p, 6, "kept")
        else:
            move(g, p, -16, "broken")
            p.morale = max(5.0, p.morale - 12)
            open_case(g, "broken" if pr["kind"] == "minutes" else "leave", p, **({} if pr["kind"] == "minutes" else {"why": "relation"}))
    s["promises"] = keep
    promised = {pr["pid"] for pr in keep}
    if len(squad) < 14:
        return
    want = []
    for p in squad:
        got = share(g, p)
        if got is None or p.id in promised:
            continue
        gap = expected(g, p, squad) - got
        if gap > .22:
            heat = gap * (1.2 + .8 * mind.get(p, "ambition") / 100 - .7 * mind.get(p, "professionalism") / 100 - .3 * mind.get(p, "loyalty") / 100)
            move(g, p, -2.2 * heat, "bench" if heat > .8 else "")
            p.morale = max(5.0, p.morale - 1.6 * heat)
            want.append((heat, "minutes", p, {}))
        elif gap < .05:
            move(g, p, .35)
        if rel(g, p) < 22 and p.listed != "sale":
            want.append((1.2, "leave", p, {"why": "relation"}))
    quiet = lambda p: (g.date - date.fromisoformat(s["last"].get(p.id, "2000-01-01"))).days < QUIET
    # ambition: too good for this club, year after year
    level = sorted((q.rating for q in squad), reverse=True)[:16]
    mean = sum(level) / len(level)
    for p in squad:
        if p.rating > mean + 7 and mind.get(p, "ambition") >= 72 and mind.get(p, "loyalty") < 55 and p.listed != "sale" and (p.age or 26) >= 20:
            want.append((.45, "leave", p, {"why": "ambition"}))
        elif p.wage and _underpaid(g, p) and mind.get(p, "loyalty") < 80:
            want.append((.40, "raise", p, {}))
    slack = (62.0 - s["discipline"]) / 100.0
    for p in squad:
        v = mind.of(p)
        x = (45 - v["professionalism"]) / 100.0 + (v["controversy"] - 45) / 160.0 + slack * .35
        if x > .10:
            want.append((min(.5, .8 * x), "late" if g.rng.random() < .6 else "misconduct", p, {}))
    cold = [p for p in squad if mind.get(p, "temperament") < 34 and p.available]
    if len(cold) >= 2 and g.rng.random() < .10:
        a, b = g.rng.sample(cold, 2)
        want.append((.5, "fight", a, {"other": b.id}))
    want = [w for w in want if not quiet(w[2])]
    if not want or any(c["open"] for c in s["cases"]):
        return
    if g.rng.random() < min(.55, .10 + .30 * max(w[0] for w in want)):
        x = g.rng.random() * sum(w[0] for w in want)
        for heat, kind, p, more in want:
            x -= heat
            if x <= 0:
                open_case(g, kind, p, **more)
                break


def _underpaid(g, p) -> bool:
    from . import transfers
    try:
        return p.wage < .62 * transfers.market_wage(g, p, g.user)
    except Exception:
        return False


def bid_rejected(g, p, club, fee: float):
    """The user turned down a good offer from a bigger club: an ambitious player takes it badly."""
    mine = g.w.clubs[g.user]
    if club is None or club.reputation < mine.reputation + 2:
        return
    a = mind.get(p, "ambition") - .5 * mind.get(p, "loyalty")
    if a > 25:
        move(g, p, -.25 * a, "bid")
        p.morale = max(5.0, p.morale - .2 * a)
        if a > 40 and g.rng.random() < .5:
            open_case(g, "leave", p, why="bid")


# ------------------------------------------------------------------------------------------------ talks he starts
TALKS = (("praise", "Praise the form"), ("criticise", "Criticise the performances"), ("encourage", "Offer support"))
TALK_DAYS = 21


def form(p) -> float | None:
    st = p.season_stats
    return st["rating_sum"] / st["apps"] if st.get("apps", 0) >= 3 else None


def talk(g, pid: str, what: str) -> dict:
    p = g.w.players.get(pid)
    if p is None or p.club_id != g.user or what not in dict(TALKS):
        return {"ok": False, "msg": "Pick one of your players."}
    s = state(g)
    last = s["talked"].get(pid)
    if last and (g.date - date.fromisoformat(last)).days < TALK_DAYS:
        return {"ok": False, "msg": f"You spoke to {p.name} not long ago. Give it three weeks."}
    s["talked"][pid] = g.date.isoformat()
    f = form(p) or 6.4
    pro, det, cool = (mind.get(p, k) / 100.0 for k in ("professionalism", "determination", "temperament"))
    n = p.name
    if what == "praise":
        d = 6.0 if f >= 6.9 else 2.5 if f >= 6.3 else -2.0
        move(g, p, d, "praise")
        p.morale = max(5.0, min(95.0, p.morale + 1.2 * d))
        return {"ok": True, "msg": f"{n} leaves with a smile." if d > 3 else f"{n} thanks you." if d > 0 else f"{n} knows it is not true, and wonders why you said it."}
    if what == "criticise":
        if f >= 6.7:
            move(g, p, -8, "criticise")
            p.morale = max(5.0, p.morale - 7)
            return {"ok": True, "msg": f"{n} cannot believe it: the form has been good."}
        if g.rng.random() < .2 + .4 * det + .3 * pro:
            p.morale = min(95.0, p.morale + 4)
            mind.shift(p, "determination", .6)
            return {"ok": True, "msg": f"{n} takes it on the chin and wants to put it right."}
        move(g, p, -5 - 4 * (1 - cool), "criticise")
        p.morale = max(5.0, p.morale - 5)
        return {"ok": True, "msg": f"{n} takes it badly."}
    low = p.morale < 45 or f < 6.3
    move(g, p, 4 if low else 1, "encourage")
    p.morale = min(95.0, p.morale + (6 if low else 1.5))
    return {"ok": True, "msg": f"{n} needed that." if low else f"{n} is fine, but thanks you."}


MEETING_DAYS = 45


def meeting(g, tone: str) -> dict:
    """A meeting with the whole squad: "calm", "fire" or "demand". Too many of them and nobody listens."""
    s = state(g)
    last = s.get("meeting")
    if last and (g.date - date.fromisoformat(last)).days < MEETING_DAYS:
        return {"ok": False, "msg": "You called a meeting not long ago: another one now would wear thin."}
    if tone not in ("calm", "fire", "demand"):
        return {"ok": False, "msg": "Pick what to say."}
    s["meeting"] = g.date.isoformat()
    squad = g.w.squad(g.user)
    mean = sum(p.morale for p in squad) / max(1, len(squad))
    up = 0
    for p in squad:
        v = mind.of(p)
        if tone == "calm":
            d = 4.0 if p.morale < 45 else 1.0
        elif tone == "fire":
            d = 6.0 * (v["determination"] / 100.0) - 1.5 * (v["pressure"] < 40)
        else:
            d = 5.0 * (v["professionalism"] - 48) / 50.0 + (1.5 if mean < 45 else -1.5)
            mind.shift(p, "determination", .2 if d > 0 else 0)
        p.morale = max(5.0, min(95.0, p.morale + d))
        move(g, p, .3 * d, "meeting" if abs(d) > 5 else "")
        up += d > 0
    return {"ok": True, "msg": f"{up} of {len(squad)} players leave the meeting with their heads up."}


# ------------------------------------------------------------------------------------------------ the page
def player_json(g, p, squad=None) -> dict:
    v = rel(g, p)
    r = role(g, p, squad)
    got = share(g, p)
    s = state(g)
    return {"id": p.id, "name": p.name, "pos": p.position, "age": p.age, "rating": round(p.rating), "rel": round(v), "rel_word": word(v),
            "role": r, "role_label": ROLES[r][0], "told": bool(getattr(p, "squad_role", "")), "expects": round(100 * ROLES[r][1]),
            "plays": round(100 * got) if got is not None else None, "morale": round(p.morale),
            "type": mind.kind(p)[1], "promise": next((pr["kind"] for pr in s["promises"] if pr["pid"] == p.id), None),
            "why": [[d, WHY.get(w, w), x] for d, w, x in reversed(s["why"].get(p.id, []))]}


def to_json(g) -> dict:
    from . import chemistry
    s = state(g)
    squad = g.w.squad(g.user)
    lead = sorted(squad, key=lambda p: -(mind.get(p, "leadership") + .4 * (p.rating - 60)))[:4]
    a = chemistry.armband(g)
    return {"players": sorted((player_json(g, p, squad) for p in squad), key=lambda x: -x["rating"]),
            "roles": [[k, v[0], v[2], round(100 * v[1])] for k, v in ROLES.items()], "captain": a["captain"], "vice": a["vice"],
            "leaders": [{"id": p.id, "name": p.name, "lead": mind.get(p, "leadership")} for p in lead],
            "discipline": round(s["discipline"]), "fines": s.get("fines", 0.0), "talks": [list(x) for x in TALKS],
            "cases": [{"id": c["id"], "subject": _words(g, c, g.w.players[c["pid"]])[0], "text": _words(g, c, g.w.players[c["pid"]])[1],
                       "date": c["date"], "choices": choices(g, c["id"])} for c in s["cases"] if c["open"] and is_open(g, c["id"])],
            "meeting": not s.get("meeting") or (g.date - date.fromisoformat(s["meeting"])).days >= MEETING_DAYS}
