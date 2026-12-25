"""The tactics board, as in Football Manager 26, on top of the game's formation, style and marking (nothing of those
changes: a side with an empty board plays exactly as before).

Tactic.board holds it, a plain dictionary; every part is optional:

  mentality   -3 (very defensive) ... 3 (very attacking)
  sliders     name -> -2 ... 2, the 11 of SLIDERS (tempo, width, passing, ...)
  off         the shape without the ball, a formation ("" = the same as with it)
  roles       place in the formation -> role with the ball (ROLES)
  roles_off   place -> role without the ball (ROLES_OFF)
  orders      player id -> {order: -1 | 1} (ORDERS): one player's own instructions
  mark        player id -> the opponent he follows (an opponent's player id)

What it does in a match (engine.py): params() is the side's style with the board's changes, and every change costs
something. Attacking more gives as much away; a high line catches slow attackers and dies against quick ones; hard
pressing tires; width helps the side that is stronger out wide than through the middle. So the board does not make a
side better, it makes it fit its players and its opponent. Familiarity scales the effects, as for the styles.
"""
from __future__ import annotations

import math
from functools import lru_cache

from .positions import FORMATION_SLOTS, LINE, slots_of
from .styles import STYLES

# slider -> (label, what -2 is called, what 2 is called, group, hint)
SLIDERS = {
    "tempo": ("Tempo", "Much lower", "Much higher", "with", "Faster: more attacks both ways, less of the ball, more tiring. Pays when the side passes better than the other presses."),
    "width": ("Width", "Very narrow", "Very wide", "with", "Wide helps a side with crossers and quick forwards; narrow one that is stronger through the middle."),
    "passing": ("Passing", "Much shorter", "Much more direct", "with", "Direct skips the opponent's press and gives the ball away more; it needs strength and heading up front."),
    "freedom": ("Freedom", "Stick to the plan", "Express yourselves", "with", "More freedom: dribblers win matches with it, and leave holes behind."),
    "crossing": ("Crosses", "Work it into the box", "Cross early", "with", "More balls into the box: more corners and headers."),
    "wasting": ("Time wasting", "Never", "All the time", "with", "Less football for both sides, and a few more bookings."),
    "counter": ("When we win the ball", "Hold shape", "Counter at once", "change", "Countering uses the space behind a high line, and leaves ours open."),
    "counterpress": ("When we lose the ball", "Regroup", "Win it back at once", "change", "Winning it back high tires the legs; regrouping gives them the ball."),
    "dline": ("Defensive line", "Much deeper", "Much higher", "without", "High squeezes the game and leaves space behind for quick forwards; deep the other way round."),
    "engage": ("Line of engagement", "Low block", "High press", "without", "Where we start to close them down."),
    "press": ("Pressing", "Much less", "Much more", "without", "Hard on a side that builds from the back, useless against long balls, and tiring."),
}
GROUPS = (("with", "With the ball"), ("change", "When the ball changes hands"), ("without", "Without the ball"))
MENTALITY = ("Very defensive", "Defensive", "Cautious", "Balanced", "Positive", "Attacking", "Very attacking")

# roles with the ball: id -> (label, slots, shots, creation, how far he goes forward, what he needs, description)
_CB, _FB = ("CB",), ("LB", "RB", "LWB", "RWB")
_DM, _CM, _AM = ("CDM",), ("CM", "CDM"), ("CAM", "CF")
_WM, _WF, _ST = ("LM", "RM"), ("LW", "RW", "LM", "RM"), ("ST", "CF")
ROLES = {
    "gk": ("Goalkeeper", ("GK",), 1, 1, 0, ("goalkeeping_positioning", "goalkeeping_handling"), "Saves, and plays it safe."),
    "bpgk": ("Ball-playing keeper", ("GK",), 1, 1.3, .3, ("goalkeeping_kicking", "attacking_short_passing", "mentality_composure"), "The first passer of the side."),
    "nngk": ("No-nonsense keeper", ("GK",), 1, .7, -.2, ("goalkeeping_reflexes", "goalkeeping_kicking"), "Long, and away from the goal."),
    "cb": ("Centre-back", _CB, 1, 1, 0, ("defending_awareness", "defending_standing_tackle"), "Stays, heads, clears."),
    "bpcb": ("Ball-playing centre-back", _CB, .9, 1.7, .3, ("attacking_short_passing", "skill_long_passing", "mentality_composure"), "Starts the attacks."),
    "nncb": ("No-nonsense centre-back", _CB, .9, .6, -.4, ("defending_standing_tackle", "power_strength", "attacking_heading_accuracy"), "Ball to the stands."),
    "wcb": ("Wide centre-back", _CB, .9, 1.3, .3, ("movement_sprint_speed", "defending_standing_tackle", "attacking_short_passing"), "Covers the flank, carries it out."),
    "ocb": ("Overlapping centre-back", _CB, 1.2, 1.8, 1.0, ("movement_sprint_speed", "power_stamina", "attacking_crossing"), "Goes past his own winger."),
    "acb": ("Advanced centre-back", _CB, 1.2, 1.5, .8, ("mentality_interceptions", "attacking_short_passing", "movement_reactions"), "Steps into midfield with the ball."),
    "fb": ("Full-back", _FB, 1, 1, 0, ("defending_standing_tackle", "power_stamina"), "Defends first, helps when he can."),
    "hfb": ("Holding full-back", _FB, .6, .7, -.7, ("defending_awareness", "defending_standing_tackle", "power_strength"), "A third centre-back when the side attacks."),
    "ifb": ("Inverted full-back", _FB, .9, 1.3, .1, ("attacking_short_passing", "mentality_interceptions", "mentality_composure"), "Comes inside next to the holding midfielder."),
    "wb": ("Wing-back", _FB, 1.1, 1.4, .7, ("attacking_crossing", "power_stamina", "movement_sprint_speed"), "Up and down the flank all day."),
    "awb": ("Advanced wing-back", _FB, 1.4, 1.8, 1.3, ("attacking_crossing", "skill_dribbling", "power_stamina"), "A winger who also defends, sometimes."),
    "pwb": ("Playmaking wing-back", _FB, 1.0, 1.9, .7, ("mentality_vision", "attacking_short_passing", "attacking_crossing"), "Makes the play from the flank."),
    "dm": ("Defensive midfielder", _DM, .8, .8, -.3, ("mentality_interceptions", "defending_standing_tackle"), "Sits, breaks up play."),
    "dlp": ("Deep-lying playmaker", _CM, .8, 1.6, -.1, ("mentality_vision", "skill_long_passing", "attacking_short_passing"), "The play starts at his feet."),
    "hb": ("Half-back", _DM, .4, .8, -.8, ("defending_awareness", "mentality_interceptions", "power_strength"), "Drops between the centre-backs."),
    "b2b": ("Box-to-box midfielder", _CM, 1.4, 1.1, .5, ("power_stamina", "movement_reactions", "power_long_shots"), "In both boxes."),
    "cm": ("Central midfielder", _CM, 1, 1, 0, ("attacking_short_passing", "power_stamina"), "A bit of everything."),
    "mpm": ("Midfield playmaker", _CM, 1, 1.7, .2, ("mentality_vision", "attacking_short_passing", "skill_ball_control"), "Everything goes through him."),
    "chm": ("Channel midfielder", _CM, 1.6, 1.2, .8, ("mentality_positioning", "movement_acceleration", "attacking_finishing"), "Runs into the space between full-back and centre-back."),
    "wcm": ("Wide central midfielder", _CM, .9, 1.4, .3, ("attacking_crossing", "power_stamina", "attacking_short_passing"), "Drifts out to make two against one."),
    "am": ("Attacking midfielder", _AM, 1, 1, .2, ("mentality_vision", "attacking_finishing"), "Between the lines."),
    "apm": ("Advanced playmaker", _AM + ("CM",) + _WF, .8, 1.7, .3, ("mentality_vision", "attacking_short_passing", "skill_ball_control"), "Finds the last pass."),
    "ss": ("Second striker", _AM, 1.7, .8, .9, ("attacking_finishing", "mentality_positioning", "movement_acceleration"), "Arrives in the box behind the striker."),
    "free": ("Free role", _AM + _WF + _ST, 1.25, 1.4, .7, ("skill_dribbling", "mentality_vision", "skill_ball_control"), "Goes where he likes."),
    "wm": ("Wide midfielder", _WM, 1, 1, 0, ("power_stamina", "attacking_crossing"), "Works the flank."),
    "w": ("Winger", _WF, .9, 1.4, .5, ("movement_sprint_speed", "skill_dribbling", "attacking_crossing"), "To the line and cross."),
    "iw": ("Inside winger", _WF, 1.3, 1.2, .5, ("skill_dribbling", "attacking_finishing", "skill_curve"), "Cuts in on the stronger foot."),
    "if": ("Inside forward", _WF, 1.6, .9, .9, ("attacking_finishing", "movement_acceleration", "mentality_positioning"), "A striker who starts out wide."),
    "wf": ("Wide forward", _WF, 1.35, 1.1, .8, ("movement_sprint_speed", "attacking_finishing", "skill_dribbling"), "Stays high and wide, runs in behind."),
    "wpm": ("Wide playmaker", _WF, .8, 1.7, .2, ("mentality_vision", "attacking_short_passing", "skill_dribbling"), "Makes the play from the flank."),
    "cf": ("Centre-forward", _ST, 1, 1, .2, ("attacking_finishing", "skill_ball_control"), "The complete number nine."),
    "p": ("Poacher", _ST, 1.45, .5, .8, ("attacking_finishing", "mentality_positioning", "movement_reactions"), "Lives in the box."),
    "tf": ("Target forward", _ST, 1.05, 1.2, .3, ("power_strength", "attacking_heading_accuracy", "power_jumping"), "Wins it in the air, lays it off."),
    "f9": ("False nine", _ST, .85, 1.7, -.2, ("mentality_vision", "skill_ball_control", "attacking_short_passing"), "Drops off, and the centre-backs do not know whom to mark."),
    "dlf": ("Deep-lying forward", _ST, .95, 1.4, 0, ("skill_ball_control", "attacking_short_passing", "power_strength"), "Links midfield and attack."),
    "chf": ("Channel forward", _ST, 1.25, 1.0, .8, ("movement_sprint_speed", "movement_acceleration", "attacking_finishing"), "Runs the channels all day."),
}
# roles without the ball: id -> (label, slots, pressing, cover, threat on the break, what he needs, description)
ROLES_OFF = {
    "swk": ("Sweeper keeper", ("GK",), .5, .3, 0, ("goalkeeping_positioning", "movement_acceleration"), "Comes off the line behind a high defence."),
    "lgk": ("Line-holding keeper", ("GK",), 0, 0, 0, ("goalkeeping_reflexes",), "Stays on the line."),
    "stop": ("Stopping centre-back", _CB, .8, -.4, 0, ("mentality_aggression", "defending_standing_tackle"), "Steps out to win it early."),
    "cov": ("Covering centre-back", _CB, -.4, .8, 0, ("movement_sprint_speed", "defending_awareness"), "Drops off behind the others."),
    "cbo": ("Centre-back", _CB, 0, 0, 0, ("defending_awareness",), "Holds the line."),
    "fbp": ("Pressing full-back", _FB, 1, -.6, 0, ("power_stamina", "defending_standing_tackle"), "Jumps on the winger."),
    "fbh": ("Holding full-back", _FB, -.5, .8, 0, ("defending_awareness",), "Tucks in and waits."),
    "fbo": ("Full-back", _FB, 0, 0, 0, ("defending_standing_tackle",), "Holds the line."),
    "scr": ("Screening midfielder", _CM, -.3, 1, 0, ("mentality_interceptions", "defending_awareness"), "Closes the lane to the striker."),
    "prm": ("Pressing midfielder", _CM + _WM, 1.1, -.5, 0, ("power_stamina", "mentality_aggression"), "Hunts the ball."),
    "drm": ("Dropping midfielder", _CM, -.6, 1.3, -.2, ("defending_awareness", "power_strength"), "Falls back into the defence."),
    "mid": ("Midfielder", _CM + _WM, 0, 0, 0, ("power_stamina",), "Holds the line."),
    "trk": ("Tracking back", _AM + _WF + _ST, .3, .9, -.6, ("power_stamina", "mentality_interceptions"), "Follows his full-back or drops into midfield."),
    "out": ("Outlet", _AM + _WF + _ST, -.6, -.8, 1.2, ("movement_sprint_speed", "movement_acceleration"), "Stays up for the counter."),
    "prf": ("Pressing forward", _AM + _WF + _ST, 1.2, 0, 0, ("power_stamina", "mentality_aggression"), "The first defender."),
    "fwd": ("Forward", _AM + _WF + _ST, 0, 0, 0, ("power_stamina",), "Closes the passing lanes."),
}
DEFAULT_ROLE = {"GK": "gk", "CB": "cb", "LB": "fb", "RB": "fb", "LWB": "wb", "RWB": "wb", "CDM": "dm", "CM": "cm",
                "CAM": "am", "LM": "wm", "RM": "wm", "LW": "w", "RW": "w", "CF": "am", "ST": "cf"}
DEFAULT_OFF = {"GK": "lgk", "CB": "cbo", "LB": "fbo", "RB": "fbo", "LWB": "fbo", "RWB": "fbo", "CDM": "mid", "CM": "mid",
               "LM": "mid", "RM": "mid", "CAM": "fwd", "LW": "fwd", "RW": "fwd", "CF": "fwd", "ST": "fwd"}
# one player's orders: id -> (label, -1, 1)
ORDERS = {"shoot": ("Shots", "Shoot less", "Shoot more"), "dribble": ("Dribbling", "Dribble less", "Dribble more"),
          "risk": ("Passing", "Keep it simple", "Try the killer pass"), "cross": ("Crosses", "Cross less", "Cross more"),
          "run": ("Runs", "Hold position", "Get forward"), "press": ("Pressing", "Close down less", "Close down more"),
          "tackle": ("Tackling", "Stay on your feet", "Get stuck in")}

ROLE_EFFECT = 0.0012          # a point his role's attributes are above his rating: +0.12% of his level
ROLE_SPAN = 12.0


def roles_for(slot: str, off: bool = False) -> list:
    """The roles a slot of the formation offers, the usual one first."""
    table, default = (ROLES_OFF, DEFAULT_OFF) if off else (ROLES, DEFAULT_ROLE)
    d = default.get(slot)
    return sorted((k for k, v in table.items() if slot in v[1]), key=lambda k: k != d)


def clean(board, pool=None) -> dict:
    """A board from anywhere (the page, a save): only what makes sense stays. pool: the ids of the squad."""
    if not isinstance(board, dict):
        return {}
    out = {}
    num = lambda v, lo, hi: int(max(lo, min(hi, round(float(v)))))
    try:
        if board.get("mentality"):
            out["mentality"] = num(board["mentality"], -3, 3)
        sl = {k: num(v, -2, 2) for k, v in (board.get("sliders") or {}).items() if k in SLIDERS}
        sl = {k: v for k, v in sl.items() if v}
        if sl:
            out["sliders"] = sl
        if board.get("off") in FORMATION_SLOTS:
            out["off"] = board["off"]
        for part, table in (("roles", ROLES), ("roles_off", ROLES_OFF)):
            r = {str(int(k)): v for k, v in (board.get(part) or {}).items() if v in table and 0 <= int(k) < 11}
            if r:
                out[part] = r
        od = {}
        for pid, o in (board.get("orders") or {}).items():
            o = {k: (1 if v > 0 else -1) for k, v in (o or {}).items() if k in ORDERS and v}
            if o and (pool is None or pid in pool):
                od[str(pid)] = o
        if od:
            out["orders"] = od
        mk = {str(a): str(b) for a, b in (board.get("mark") or {}).items() if b and (pool is None or a in pool)}
        if mk:
            out["mark"] = mk
    except (TypeError, ValueError):
        pass
    return out


def is_plain(board) -> bool:
    return not board or not any(board.values())


# ------------------------------------------------------------------------------------------------ in the match
def _shape(formation: str) -> tuple:
    """(defenders, midfielders, forwards) of a formation."""
    n = {"GK": 0, "DF": 0, "MF": 0, "FW": 0}
    for s in slots_of(formation):
        n[LINE[s]] += 1
    return n["DF"], n["MF"], n["FW"]


def params(style: str, board, formation: str = "4-4-2", duty: dict | None = None, orders: dict | None = None) -> dict:
    """The style's numbers (styles.STYLES) with the board's changes. duty: player id -> (role with the ball, role
    without it) of the players on the pitch now."""
    base = STYLES[style]
    if is_plain(board):
        return base
    P = dict(base)
    P["edge"] = []                       # [(how much, own metrics, the opponent's)]: matchups the board looks for
    P["fouls"] = P["yellow"] = 1.0
    sl = {k: v / 2.0 for k, v in (board.get("sliders") or {}).items()}
    x = lambda k: sl.get(k, 0.0)
    lt = la = 0.0                        # log of the own and of the opponent's chances
    m = board.get("mentality", 0) / 3.0
    lt += .17 * m
    la += .16 * m
    line, press, poss, runs = .30 * m, .10 * m, .10 * m, 0.0
    drain = 1.0
    if x("tempo"):
        t = x("tempo")
        lt += .06 * t
        la += .055 * t
        poss -= .12 * t
        drain *= 1 + .08 * t
        P["edge"].append((.004 * t, ("build",), ("press",)))
    if x("width"):
        w = .005 * x("width")
        P["edge"] += [(w, ("delivery", "speed"), ("back_pace", "air_def")), (-w, ("create", "build"), ("block",))]
    if x("passing"):
        t = x("passing")
        poss -= .30 * t
        P["build"] = max(0.0, min(1.2, base["build"] * (1 - .45 * t) - .1 * t))
        P["edge"] += [(.005 * t, ("power", "air_att"), ("air_def",)), (-.005 * t, ("create", "build"), ("block",))]
    if x("freedom"):
        t = x("freedom")
        lt += .02 * t
        la += .03 * t
        P["edge"].append((.004 * t, ("flair",), ("block",)))
    if x("crossing"):
        t = x("crossing")
        P["cross"] = max(0.0, base.get("cross", 0.0) + .5 * t)
        P["corners"] = base.get("corners", 1.0) * (1 + .13 * t)
        P["edge"].append((.004 * t, ("delivery", "air_att"), ("air_def", "block")))
    if x("wasting") > 0:
        t = x("wasting")
        lt -= .10 * t
        la -= .085 * t
        P["yellow"] *= 1 + .12 * t
    if x("counter"):
        t = x("counter")
        runs += .30 * t
        lt += .02 * t
        la += .03 * t
        poss -= .10 * t
    if x("counterpress"):
        t = x("counterpress")
        press += .18 * t
        poss += .08 * t
        drain *= 1 + .06 * t
        P["edge"].append((.0025 * t, ("press",), ("build",)))
        la += .01 * t
    if x("dline"):
        t = x("dline")
        line += .50 * t
        la -= .03 * t
        poss += .08 * t
        lt += .01 * t
    if x("engage"):
        t = x("engage")
        press += .20 * t
        line += .12 * t
        drain *= 1 + .05 * t
    if x("press"):
        t = x("press")
        press += .35 * t
        drain *= 1 + .12 * t
        P["fouls"] *= 1 + .10 * t
    # the shape without the ball: more men behind it, fewer to go forward when it is won, and a longer way to run
    off = board.get("off")
    if off and off != formation:
        a, b = _shape(formation), _shape(off)
        back = (b[0] - a[0]) + .5 * (b[1] - a[1])
        la -= .035 * max(-3.0, min(3.0, back))
        lt -= .022 * max(-3.0, min(3.0, back))
        moved = sum(abs(i - j) for i, j in zip(a, b)) / 2.0
        drain *= 1 + .015 * moved
        la += .008 * moved                       # caught between the two shapes
    # the roles: how many go forward, who presses, who covers, who waits for the counter
    go = pr = cover = out = 0.0
    for ip, oop in (duty or {}).values():
        go += ROLES[ip][4] if ip in ROLES else 0.0
        if oop in ROLES_OFF:
            _, _, a, b, c, _, _ = ROLES_OFF[oop]
            pr, cover, out = pr + a, cover + b, out + c
    for pid, o in (orders or {}).items():
        if duty is not None and pid not in duty:
            continue
        go += .5 * o.get("run", 0)
        pr += .5 * o.get("press", 0)
        P["fouls"] *= 1 + .025 * o.get("tackle", 0)
    if duty or orders:
        base_go = _usual_go(formation)
        go = max(-5.0, min(6.0, go - base_go))
        lt += .016 * go
        la += .016 * go
        press += .05 * pr
        drain *= 1 + .008 * pr
        lt -= .008 * cover
        la -= .009 * cover
        runs += .06 * out
        lt += .010 * out
        la += .012 * out
    P["tempo"] = base["tempo"] * math.exp(lt)
    P["allow"] = base["allow"] * math.exp(la)
    P["line"] = max(-1.4, min(1.4, base["line"] + line))
    P["press"] = max(0.0, min(1.5, base["press"] + press))
    P["runs"] = max(0.0, min(1.4, base["runs"] + runs))
    P["poss"] = max(-1.6, min(1.6, base["poss"] + poss))
    P["drain"] = base["drain"] * max(.8, drain)
    return P


@lru_cache(maxsize=256)
def _usual_go(formation: str) -> float:
    return sum(ROLES[DEFAULT_ROLE[s]][4] for s in slots_of(formation) if s in DEFAULT_ROLE)


def edge(P: dict, own: dict, opp: dict) -> float:
    """Log of what the matchups the board looks for are worth against this opponent."""
    s = 0.0
    for c, a, b in P.get("edge") or ():
        s += c * max(-18.0, min(18.0, sum(own[k] for k in a) / len(a) - sum(opp[k] for k in b) / len(b)))
    return max(-.16, min(.16, s))


def duty_of(starters: list, board) -> dict:
    """Player id -> (role with the ball, role without it), from the places of the formation."""
    if is_plain(board) or not (board.get("roles") or board.get("roles_off")):
        return {}
    r, o = board.get("roles") or {}, board.get("roles_off") or {}
    out = {}
    for k, (p, slot) in enumerate(starters):
        ip, oop = r.get(str(k)), o.get(str(k))
        ip = ip if ip in ROLES and slot in ROLES[ip][1] else DEFAULT_ROLE.get(slot, "cm")
        oop = oop if oop in ROLES_OFF and slot in ROLES_OFF[oop][1] else DEFAULT_OFF.get(slot, "mid")
        out[p.id] = (ip, oop)
    return out


def suits(p, role: str, off: bool = False) -> float:
    """How well a role suits a player: his attributes for it against his rating (points)."""
    row = (ROLES_OFF if off else ROLES).get(role)
    sub = (getattr(p, "ea", None) or {}).get("sub") or {}
    if not row or not sub:
        return 0.0
    v = [sub.get(k, p.rating) for k in row[5]]
    return max(-ROLE_SPAN, min(ROLE_SPAN, sum(v) / len(v) - p.rating))


def role_factor(p, duty) -> float:
    if not duty:
        return 1.0
    return 1.0 + ROLE_EFFECT * (.7 * suits(p, duty[0]) + .3 * suits(p, duty[1], True))


def touch(pid: str, duty: dict, orders: dict) -> tuple:
    """(how often the shot is his, how often the last pass is, how good his shots are)."""
    d = duty.get(pid)
    o = orders.get(pid) or {}
    sh = ROLES[d[0]][2] if d else 1.0
    mk = ROLES[d[0]][3] if d else 1.0
    q = 1.0
    if o:
        sh *= 1 + .35 * o.get("shoot", 0) + .10 * o.get("run", 0) + .06 * o.get("dribble", 0)
        q *= 1 - .07 * o.get("shoot", 0)                    # more shots, from worse places
        mk *= 1 + .25 * o.get("risk", 0) + .15 * o.get("cross", 0) + .10 * o.get("dribble", 0)
    return sh, mk, q


def marking_strength(marker, target) -> float:
    """What a man-marker takes from the player he follows (0.05-0.5 of his part in the attack)."""
    a, b = marker.attrs, target.attrs
    mine = .6 * a.get("defending", 50) + .25 * a.get("pace", 50) + .15 * a.get("stamina", 50)
    his = .5 * b.get("technique", 50) + .5 * b.get("pace", 50)
    return max(.05, min(.50, .28 + .010 * (mine - his)))


# ------------------------------------------------------------------------------------------------ saved tactics
MAX_SAVED = 12


def book(g) -> list:
    if not isinstance(getattr(g, "tactic_book", None), list):
        g.tactic_book = []
    return g.tactic_book


def save_as(g, name: str, tactic, lineup=None) -> str:
    name = (name or "").strip()[:40]
    if not name:
        return "Give the tactic a name."
    b = book(g)
    row = {"name": name, "formation": tactic.formation, "style": tactic.style, "marking": getattr(tactic, "marking", 50),
           "board": clean(getattr(tactic, "board", None)), "pos": (lineup or {}).get("pos"),
           "slot_roles": (lineup or {}).get("slot_roles")}
    old = next((i for i, t in enumerate(b) if t["name"].lower() == name.lower()), None)
    if old is not None:
        b[old] = row
        return ""
    if len(b) >= MAX_SAVED:
        return f"The book holds {MAX_SAVED} tactics: delete one first."
    b.append(row)
    return ""


def delete(g, name: str):
    g.tactic_book = [t for t in book(g) if t["name"] != name]


def find(g, name: str):
    return next((t for t in book(g) if t["name"] == name), None)


PRESETS = (
    ("Gegenpress", {"mentality": 1, "sliders": {"tempo": 1, "counterpress": 2, "counter": 1, "dline": 1, "engage": 1, "press": 2}}),
    ("Control the ball", {"mentality": 1, "sliders": {"tempo": -1, "passing": -2, "counterpress": 1, "counter": -1, "dline": 1, "width": 1}}),
    ("Fluid counter-attack", {"mentality": -1, "sliders": {"tempo": 1, "passing": 1, "counter": 2, "counterpress": -1, "dline": -1, "engage": -1}}),
    ("Wing play", {"mentality": 0, "sliders": {"width": 2, "crossing": 2, "tempo": 1}}),
    ("Route one", {"mentality": 0, "sliders": {"passing": 2, "tempo": 1, "crossing": 1, "dline": -1}}),
    ("Low block", {"mentality": -2, "sliders": {"dline": -2, "engage": -2, "press": -1, "passing": 1, "counter": 1}}),
    ("Park the bus", {"mentality": -3, "sliders": {"dline": -2, "engage": -2, "press": -2, "tempo": -2, "wasting": 2, "counter": -1}}),
    ("Everybody forward", {"mentality": 3, "sliders": {"tempo": 2, "dline": 1, "passing": 1, "crossing": 1}}),
)


def options() -> dict:
    """What the page needs to draw the board."""
    return {"sliders": [{"id": k, "label": v[0], "lo": v[1], "hi": v[2], "group": v[3], "hint": v[4]} for k, v in SLIDERS.items()],
            "groups": [list(x) for x in GROUPS], "mentality": list(MENTALITY),
            "roles": {k: {"label": v[0], "desc": v[6]} for k, v in ROLES.items()},
            "roles_off": {k: {"label": v[0], "desc": v[6]} for k, v in ROLES_OFF.items()},
            "for": {s: roles_for(s) for s in DEFAULT_ROLE}, "for_off": {s: roles_for(s, True) for s in DEFAULT_ROLE},
            "orders": [{"id": k, "label": v[0], "lo": v[1], "hi": v[2]} for k, v in ORDERS.items()],
            "formations": list(FORMATION_SLOTS), "presets": [{"name": n, "board": b} for n, b in PRESETS]}
