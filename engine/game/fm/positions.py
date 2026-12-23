"""FIFA-style positions (GK, CB, RB, LB, RWB, LWB, CDM, CM, CAM, RM, LM, RW, LW, CF, ST).

Every player has a detailed position (EA FC's, or estimated from Sofascore/eFootball hints, see attributes.py)
and possibly alternative positions. Formations are lists of named slots; how well a player fits a slot depends on
how close the slot is to his positions. The engine still groups slots in four lines (GK/DF/MF/FW) for the team
metrics; a role can be a slot name (e.g. "RB") or, in old saves and simple uses, a line ("DF").
"""
from __future__ import annotations

ORDER = ("GK", "CB", "RB", "LB", "RWB", "LWB", "CDM", "CM", "CAM", "RM", "LM", "RW", "LW", "CF", "ST")
LINE = {"GK": "GK", "CB": "DF", "RB": "DF", "LB": "DF", "RWB": "DF", "LWB": "DF",
        "CDM": "MF", "CM": "MF", "CAM": "MF", "RM": "MF", "LM": "MF",
        "RW": "FW", "LW": "FW", "CF": "FW", "ST": "FW",
        "DF": "DF", "MF": "MF", "FW": "FW"}
DEFAULT = {"GK": "GK", "DF": "CB", "MF": "CM", "FW": "ST"}

# Slots per formation, line by line from defence to attack, each line from left to right (as drawn on the
# pitch, attacking upwards). The lines match the formation string ('4-2-3-1' -> 4, 2, 3, 1).
FORMATION_SLOTS = {
    "4-4-2":   ["GK", "LB", "CB", "CB", "RB", "LM", "CM", "CM", "RM", "ST", "ST"],
    "4-3-3":   ["GK", "LB", "CB", "CB", "RB", "CM", "CDM", "CM", "LW", "ST", "RW"],
    "4-2-3-1": ["GK", "LB", "CB", "CB", "RB", "CDM", "CDM", "LW", "CAM", "RW", "ST"],
    "3-5-2":   ["GK", "CB", "CB", "CB", "LWB", "CM", "CDM", "CM", "RWB", "ST", "ST"],
    "5-3-2":   ["GK", "LWB", "CB", "CB", "CB", "RWB", "CM", "CDM", "CM", "ST", "ST"],
    "4-5-1":   ["GK", "LB", "CB", "CB", "RB", "LM", "CM", "CDM", "CM", "RM", "ST"],
    "3-4-3":   ["GK", "CB", "CB", "CB", "LM", "CM", "CM", "RM", "LW", "ST", "RW"],
    "5-4-1":   ["GK", "LWB", "CB", "CB", "CB", "RWB", "LM", "CM", "CM", "RM", "ST"],
    "4-1-4-1": ["GK", "LB", "CB", "CB", "RB", "CDM", "LM", "CM", "CM", "RM", "ST"],
    "4-4-1-1": ["GK", "LB", "CB", "CB", "RB", "LM", "CM", "CM", "RM", "CF", "ST"],
    "4-1-2-1-2": ["GK", "LB", "CB", "CB", "RB", "CDM", "CM", "CM", "CAM", "ST", "ST"],      # the diamond
    "4-3-1-2": ["GK", "LB", "CB", "CB", "RB", "CM", "CDM", "CM", "CAM", "ST", "ST"],
    "4-2-2-2": ["GK", "LB", "CB", "CB", "RB", "CDM", "CDM", "CAM", "CAM", "ST", "ST"],      # the Brazilian box
    "4-3-2-1": ["GK", "LB", "CB", "CB", "RB", "CM", "CDM", "CM", "CAM", "CAM", "ST"],       # Christmas tree
    "4-2-4":   ["GK", "LB", "CB", "CB", "RB", "CM", "CM", "LW", "ST", "ST", "RW"],
    "4-1-3-2": ["GK", "LB", "CB", "CB", "RB", "CDM", "LM", "CM", "RM", "ST", "ST"],
    "3-4-1-2": ["GK", "CB", "CB", "CB", "LM", "CM", "CM", "RM", "CAM", "ST", "ST"],
    "3-4-2-1": ["GK", "CB", "CB", "CB", "LM", "CM", "CM", "RM", "CAM", "CAM", "ST"],
    "3-1-4-2": ["GK", "CB", "CB", "CB", "CDM", "LM", "CM", "CM", "RM", "ST", "ST"],
    "5-2-3":   ["GK", "LWB", "CB", "CB", "CB", "RWB", "CM", "CM", "LW", "ST", "RW"],
    "5-2-1-2": ["GK", "LWB", "CB", "CB", "CB", "RWB", "CM", "CM", "CAM", "ST", "ST"],
}

# How well a player of one position plays another (symmetric; missing pairs: by line, below).
_NEAR = {
    ("RB", "RWB"): .97, ("LB", "LWB"): .97, ("RB", "LB"): .90, ("RWB", "LWB"): .90, ("RB", "LWB"): .87,
    ("LB", "RWB"): .87, ("CB", "RB"): .86, ("CB", "LB"): .86, ("CB", "CDM"): .88, ("RB", "RM"): .88,
    ("LB", "LM"): .88, ("RWB", "RM"): .93, ("LWB", "LM"): .93, ("CB", "RWB"): .80, ("CB", "LWB"): .80,
    ("CDM", "CM"): .96, ("CM", "CAM"): .95, ("CDM", "CAM"): .88, ("CM", "RM"): .90, ("CM", "LM"): .90,
    ("RM", "LM"): .92, ("RM", "RW"): .96, ("LM", "LW"): .96, ("RM", "LW"): .90, ("LM", "RW"): .90,
    ("RW", "LW"): .93, ("CAM", "CF"): .94, ("CAM", "RW"): .89, ("CAM", "LW"): .89, ("CAM", "RM"): .88,
    ("CAM", "LM"): .88, ("CF", "ST"): .97, ("RW", "ST"): .89, ("LW", "ST"): .89, ("RW", "CF"): .91,
    ("LW", "CF"): .91, ("CAM", "ST"): .87, ("CDM", "RB"): .82, ("CDM", "LB"): .82,
}
NEAR = {**_NEAR, **{(b, a): v for (a, b), v in _NEAR.items()}}
_BY_LINE = {("DF", "DF"): .84, ("MF", "MF"): .86, ("FW", "FW"): .88, ("DF", "MF"): .80, ("MF", "DF"): .80,
            ("MF", "FW"): .83, ("FW", "MF"): .83, ("DF", "FW"): .70, ("FW", "DF"): .70}
ALT = .94          # one of the player's listed alternative positions


def detail(p) -> str:
    """The player's FIFA position."""
    pos = (getattr(p, "ea", None) or {}).get("position")
    return pos if pos in LINE and pos not in ("DF", "MF", "FW") else DEFAULT[p.position]


def alts(p) -> list:
    return [x for x in (getattr(p, "ea", None) or {}).get("alt_positions", []) if x in LINE]


def pos_fit(main: str, alt: list, slot: str) -> float:
    if slot == main:
        return 1.0
    if slot == "GK" or main == "GK":
        return 0.45
    if slot in ("DF", "MF", "FW"):            # a line, not a slot: the best slot of that line
        return max(pos_fit(main, alt, s) for s in ORDER if LINE[s] == slot)
    best = max([NEAR.get((main, slot), _BY_LINE[(LINE[main], LINE[slot])])] +
               [ALT if slot == a else NEAR.get((a, slot), 0) * .97 for a in alt if a != "GK"])
    return best


_FIT_CACHE: dict = {}


def fit(p, slot: str) -> float:
    """How well player p fits slot (a FIFA position or a line), 0.45..1."""
    ea = getattr(p, "ea", None) or {}
    key = (ea.get("position"), p.position, tuple(ea.get("alt_positions") or ()), slot)
    v = _FIT_CACHE.get(key)
    if v is None:
        v = _FIT_CACHE[key] = pos_fit(detail(p), alts(p), slot)
    return v


def slots_of(formation: str) -> list:
    """The slots of a formation; a free (user-drawn) formation not in the list: generic slots line by line."""
    if formation in FORMATION_SLOTS:
        return list(FORMATION_SLOTS[formation])
    try:
        parts = [int(x) for x in formation.split("-")]
    except ValueError:
        parts = []
    if len(parts) < 2 or sum(parts) != 10:
        return list(FORMATION_SLOTS["4-4-2"])
    out = ["GK"]
    for li, n in enumerate(parts):
        last, first = li == len(parts) - 1, li == 0
        if first:
            row = {3: ["CB"] * 3, 4: ["LB", "CB", "CB", "RB"], 5: ["LWB", "CB", "CB", "CB", "RWB"]}.get(n, ["CB"] * n)
        elif last:
            row = {1: ["ST"], 2: ["ST", "ST"], 3: ["LW", "ST", "RW"], 4: ["LW", "ST", "ST", "RW"]}.get(n, ["ST"] * n)
        else:
            mid = "CDM" if li == 1 and len(parts) > 3 else "CAM" if li == len(parts) - 2 and len(parts) > 3 else "CM"
            row = [mid] * n if n <= 3 else ["LM"] + [mid] * (n - 2) + ["RM"]
        out += row
    return out


# ---------------------------------------------------------------- free positioning (Lineup tab, match panel)
# The pitch as drawn: x 0-100 from left to right, y 0-100 from the opponents' goal line (top) to one's own (bottom).
# Thirds decide the line (defence below 66, attack above 33); the width decides full-back/wing-back, wide
# midfielder or winger; depth inside the middle third decides holding, central or attacking midfielder.
WIDE = 24.0


def role_at(x: float, y: float, forward: str = "ST") -> str:
    """The role of an outfield player standing at (x, y); forward: 'ST' or 'CF' for a central attacker."""
    wide = x < WIDE or x > 100 - WIDE
    left = x < 50
    if y >= 66:                                   # defensive third
        if wide:
            return ("LWB" if left else "RWB") if y < 69 else ("LB" if left else "RB")
        return "CB"
    if y >= 33:                                   # middle third
        if wide:
            return "LM" if left else "RM"
        return "CDM" if y >= 56 else "CM" if y >= 43 else "CAM"
    if wide:                                      # final third
        return "LW" if left else "RW"
    return forward if forward in ("ST", "CF") else "ST"


def formation_name(points: list) -> str:
    """The formation of ten outfield players at (x, y): lines from defence to attack, a new line where the gap in
    depth between neighbours is large (at most five lines), e.g. '4-2-3-1'."""
    ys = sorted((y for _, y in points), reverse=True)
    if len(ys) < 2:
        return "-".join(["1"] * len(ys)) or "4-4-2"
    gaps = sorted(((ys[i] - ys[i + 1], i) for i in range(len(ys) - 1)), reverse=True)
    cuts = sorted(i for g, i in gaps[:4] if g >= 7.0)
    if len(cuts) < 2:                                # always at least defence, midfield, attack
        cuts = sorted(i for _, i in gaps[:2])
    out, start = [], 0
    for c in cuts + [len(ys) - 1]:
        out.append(c - start + 1)
        start = c + 1
    return "-".join(str(n) for n in out)


def sort_key(p):
    return (ORDER.index(detail(p)), -p.rating)
