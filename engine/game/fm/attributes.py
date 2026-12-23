"""Player attributes: from EA FC sub-attributes when the player is in the EA export, otherwise estimated
from position and overall rating (flagged attrs_source == "estimated"). Also potential and decline age."""
from __future__ import annotations

import csv
import hashlib
import random
from pathlib import Path

from .model import ATTRIBUTES, weighted_rating

EA_CSV = Path(__file__).resolve().parents[2] / "data" / "raw" / "ea" / "fc27_players_lukaflegar.csv"

# Typical offset of each attribute from the overall rating, by position (estimated players only).
ARCHETYPE = {
    "GK": {"pace": -25, "shooting": -45, "passing": -22, "technique": -25, "defending": -35, "physical": -10,
           "stamina": -22, "aerial": -15, "goalkeeping": 0},
    "DF": {"pace": -4, "shooting": -25, "passing": -8, "technique": -10, "defending": 4, "physical": 2,
           "stamina": 0, "aerial": 2, "goalkeeping": -55},
    "MF": {"pace": -2, "shooting": -6, "passing": 3, "technique": 2, "defending": -8, "physical": -3,
           "stamina": 2, "aerial": -10, "goalkeeping": -55},
    "FW": {"pace": 3, "shooting": 3, "passing": -6, "technique": 1, "defending": -30, "physical": -2,
           "stamina": -3, "aerial": -4, "goalkeeping": -55},
}


def _f(row, k, default=50.0):
    try:
        return float(row[k])
    except (KeyError, TypeError, ValueError):
        return default


def load_efootball_cards() -> dict:
    """eFootball cards with their 26 attributes (pesdb.net), keyed by card path as in the ledger."""
    import json
    fn = EA_CSV.parents[1] / "pesdb" / "efootball_players.jsonl"
    if not fn.exists():
        return {}
    out = {}
    for l in open(fn, encoding="utf-8"):
        d = json.loads(l)
        out[d["card"]] = d
    return out


def load_ea_rows() -> dict:
    if not EA_CSV.exists():
        return {}
    return {r["player_id"]: r for r in csv.DictReader(open(EA_CSV, encoding="utf-8"))}


def from_ea(r: dict) -> dict:
    g = lambda k: _f(r, k)  # noqa: E731
    return {
        "pace": (g("movement_acceleration") + g("movement_sprint_speed")) / 2,
        "shooting": .6 * g("attacking_finishing") + .2 * g("power_shot_power") + .2 * g("mentality_composure"),
        "passing": .5 * g("attacking_short_passing") + .3 * g("mentality_vision") + .2 * g("skill_long_passing"),
        "technique": .5 * g("skill_dribbling") + .5 * g("skill_ball_control"),
        "defending": .4 * g("defending_awareness") + .3 * g("defending_standing_tackle")
                     + .15 * g("defending_sliding_tackle") + .15 * g("mentality_interceptions"),
        "physical": .7 * g("power_strength") + .3 * g("mentality_aggression"),
        "stamina": g("power_stamina"),
        "aerial": .5 * g("attacking_heading_accuracy") + .5 * g("power_jumping"),
        "goalkeeping": (g("goalkeeping_diving") + g("goalkeeping_handling") + g("goalkeeping_kicking")
                        + g("goalkeeping_positioning") + g("goalkeeping_reflexes")) / 5,
    }


def _rng(pid: str, salt: str) -> random.Random:
    return random.Random(int(hashlib.sha1(f"{pid}|{salt}".encode()).hexdigest()[:12], 16))


def estimate(position: str, rating: float, pid: str) -> dict:
    r = _rng(pid, "attrs")
    return {a: max(15.0, min(95.0, rating + ARCHETYPE[position][a] + r.uniform(-6, 6))) for a in ATTRIBUTES}


# --------------------------------------------------------------------------- full EA-style attribute set
SUBS = ("attacking_crossing", "attacking_finishing", "attacking_heading_accuracy", "attacking_short_passing",
        "attacking_volleys", "skill_dribbling", "skill_curve", "skill_fk_accuracy", "skill_long_passing",
        "skill_ball_control", "movement_acceleration", "movement_sprint_speed", "movement_agility",
        "movement_reactions", "movement_balance", "power_shot_power", "power_jumping", "power_stamina",
        "power_strength", "power_long_shots", "mentality_aggression", "mentality_interceptions",
        "mentality_positioning", "mentality_vision", "mentality_penalties", "mentality_composure",
        "defending_awareness", "defending_standing_tackle", "defending_sliding_tackle", "goalkeeping_diving",
        "goalkeeping_handling", "goalkeeping_kicking", "goalkeeping_positioning", "goalkeeping_reflexes")
FACE = ("pace", "shooting", "passing", "dribbling", "defending", "physicality")
FACE_LABELS = {"outfield": ("PAC", "SHO", "PAS", "DRI", "DEF", "PHY"), "gk": ("DIV", "HAN", "KIC", "REF", "SPD", "POS")}
# which sub-attributes make each engine attribute (weights sum to 1, as in from_ea)
COMPONENTS = {
    "pace": {"movement_acceleration": .5, "movement_sprint_speed": .5},
    "shooting": {"attacking_finishing": .6, "power_shot_power": .2, "mentality_composure": .2},
    "passing": {"attacking_short_passing": .5, "mentality_vision": .3, "skill_long_passing": .2},
    "technique": {"skill_dribbling": .5, "skill_ball_control": .5},
    "defending": {"defending_awareness": .4, "defending_standing_tackle": .3, "defending_sliding_tackle": .15,
                  "mentality_interceptions": .15},
    "physical": {"power_strength": .7, "mentality_aggression": .3},
    "stamina": {"power_stamina": 1.0},
    "aerial": {"attacking_heading_accuracy": .5, "power_jumping": .5},
    "goalkeeping": {k: .2 for k in ("goalkeeping_diving", "goalkeeping_handling", "goalkeeping_kicking",
                                    "goalkeeping_positioning", "goalkeeping_reflexes")},
}
# eFootball attributes that measure the same thing as each EA sub-attribute (calibrated in analysis/attribute_profiles.py)
EF_MAP = {
    "attacking_crossing": ["Lofted Pass", "Curl"], "attacking_finishing": ["Finishing"],
    "attacking_heading_accuracy": ["Heading"], "attacking_short_passing": ["Low Pass"],
    "attacking_volleys": ["Finishing", "Kicking Power"], "skill_dribbling": ["Dribbling", "Tight Possession"],
    "skill_curve": ["Curl"], "skill_fk_accuracy": ["Set Piece Taking", "Curl"], "skill_long_passing": ["Lofted Pass"],
    "skill_ball_control": ["Ball Control"], "movement_acceleration": ["Acceleration"], "movement_sprint_speed": ["Speed"],
    "movement_agility": ["Acceleration", "Balance", "Tight Possession"], "movement_reactions": ["Attacking Awareness"],
    "movement_balance": ["Balance"], "power_shot_power": ["Kicking Power"], "power_jumping": ["Jumping"],
    "power_stamina": ["Stamina"], "power_strength": ["Physical Contact"], "power_long_shots": ["Kicking Power", "Finishing"],
    "mentality_aggression": ["Aggression"], "mentality_interceptions": ["Defensive Awareness", "Defensive Engagement"],
    "mentality_positioning": ["Attacking Awareness"], "mentality_vision": ["Low Pass", "Lofted Pass"],
    "mentality_penalties": ["Finishing", "Set Piece Taking"], "mentality_composure": ["Attacking Awareness", "Ball Control"],
    "defending_awareness": ["Defensive Awareness"], "defending_standing_tackle": ["Tackling"],
    "defending_sliding_tackle": ["Tackling", "Defensive Engagement"], "goalkeeping_diving": ["GK Parrying", "GK Reach"],
    "goalkeeping_handling": ["GK Catching"], "goalkeeping_kicking": ["Lofted Pass", "Kicking Power"],
    "goalkeeping_positioning": ["GK Awareness"], "goalkeeping_reflexes": ["GK Reflexes"],
}
POS_GROUP = {"GK": "GK", "CB": "DF", "LB": "DF", "RB": "DF", "LWB": "DF", "RWB": "DF", "CDM": "MF", "CM": "MF",
             "CAM": "MF", "LM": "MF", "RM": "MF", "LW": "FW", "RW": "FW", "ST": "FW", "CF": "FW"}
SOFASCORE_POS = {"GK": "GK", "DC": "CB", "DL": "LB", "DR": "RB", "DM": "CDM", "MC": "CM", "AM": "CAM", "ML": "LM",
                 "MR": "RM", "LW": "LW", "RW": "RW", "ST": "ST"}
EFOOTBALL_POS = {"GK": "GK", "CB": "CB", "LB": "LB", "RB": "RB", "DMF": "CDM", "CMF": "CM", "AMF": "CAM", "LMF": "LM",
                 "RMF": "RM", "LWF": "LW", "RWF": "RW", "SS": "ST", "CF": "ST"}
PROFILES = Path(__file__).resolve().parents[2] / "data" / "model" / "attribute_profiles.json"


def age_terms(x) -> tuple[float, float]:
    """(years under 24, years past 29) from an age or an ISO birth date (age taken at 2026-09)."""
    age = None
    if isinstance(x, (int, float)):
        age = float(x)
    elif isinstance(x, str) and len(x) >= 4 and x[:4].isdigit():
        age = 2026.7 - int(x[:4]) - (int(x[5:7]) - 1) / 12 if len(x) >= 7 else 2026.5 - int(x[:4])
    if age is None:
        age = 26.0
    return max(0.0, 24.0 - age), max(0.0, age - 29.0)


def _list(s: str, sep: str) -> list:
    return [x.strip() for x in (s or "").split(sep) if x.strip()]


def full_from_ea(r: dict) -> dict:
    """The exact EA FC 27 set of a matched player."""
    gk = r["position"] == "GK"
    return {"source": "ea", "position": r["position"], "alt_positions": _list(r["alternate_positions"], " "),
            "foot": r["preferred_foot"] or None, "weak_foot": int(_f(r, "weak_foot", 2)),
            "skill_moves": int(_f(r, "skill_moves", 2)), "playstyles": _list(r["playstyles"], ","),
            "height_cm": int(_f(r, "height_cm", 0)) or None,
            "face": {f: int(_f(r, f)) for f in FACE}, "face_labels": FACE_LABELS["gk" if gk else "outfield"],
            "sub": {s: int(_f(r, s)) for s in SUBS}}


def _frac(key: str, salt: str) -> float:
    """Deterministic number in [0, 1) from a key (cheaper than seeding a Random)."""
    return int(hashlib.sha1(f"{key}|{salt}".encode()).hexdigest()[:12], 16) / float(1 << 48)


def _age_of(x) -> float:
    y, o = age_terms(x)
    return 24.0 - y if y else 29.0 + o if o else 26.5


class Estimator:
    """Full attribute sets for players EA does not rate: fitted position profile + one real player's quirks."""

    def __init__(self, ea_rows: dict, women: bool = False):
        """women=True: the quirks (and heights) come from the women EA rates."""
        import bisect
        import json
        self._bisect = bisect
        self.ok = PROFILES.exists()
        if not self.ok:
            return
        prof = json.load(open(PROFILES))
        self.pos = {p: [(s, *prof["positions"][p][s][:4]) for s in SUBS] for p in prof["positions"]}
        self.face = prof["face"]
        self.face_w = {k: {f: (w["const"], [(s, c) for s, c in w.items() if s != "const"]) for f, w in v.items()}
                       for k, v in self.face.items()}
        self.freq = prof["position_freq"]
        self.ef = prof.get("efootball", {})
        donors = {}               # (position, overall) -> [(age, residuals, row)] sorted by age
        for r in ea_rows.values():
            if (r.get("gender") == "Women's Football") != women or r["position"] not in self.pos:
                continue
            ovr = int(_f(r, "overall_rating"))
            y, o = age_terms(r["birthdate"])
            res = {s: _f(r, s) - (a + b * ovr + c * y + d * o) for s, a, b, c, d in self.pos[r["position"]]}
            donors.setdefault((r["position"], ovr), []).append((_age_of(r["birthdate"]), res, r))
        self.donors = {k: sorted(v, key=lambda d: d[0]) for k, v in donors.items()}
        self.ages = {k: [d[0] for d in v] for k, v in self.donors.items()}
        self.ovr_range = {}
        for (p, ovr) in self.donors:
            lo, hi = self.ovr_range.get(p, (99, 0))
            self.ovr_range[p] = (min(lo, ovr), max(hi, ovr))

    def detailed_position(self, group: str, hints: list, key: str) -> str:
        for h in hints:
            for code in (h or "").replace(",", "/").split("/"):
                code = code.strip().upper()
                ea = SOFASCORE_POS.get(code) or (code if code in POS_GROUP else None)
                if ea and POS_GROUP[ea] == group and ea in self.pos:
                    return ea
        options = sorted((p for p, g in POS_GROUP.items() if g == group and p in self.freq), key=lambda p: -self.freq[p])
        x = _frac(key, "detail") * sum(self.freq[p] for p in options)
        for p in options:
            x -= self.freq[p]
            if x <= 0:
                return p
        return options[0]

    def donor(self, pos, rating, age, key):
        """One of the ~12 EA players of this position closest in overall, then in age."""
        lo, hi = self.ovr_range[pos]
        target = int(round(min(hi, max(lo, rating))))
        pool = []
        for w in (0, 1, 2, 3, 5, 8, 12, 20, 40):
            pool = []
            for ovr in range(target - w, target + w + 1):
                k = (pos, ovr)
                if k in self.donors:
                    ages = self.ages[k]
                    i = self._bisect.bisect_left(ages, age)
                    pool += self.donors[k][max(0, i - 6): i + 6]
            if len(pool) >= 12:
                break
        pool.sort(key=lambda d: abs(d[0] - age))
        pool = pool[:12]
        return pool[int(_frac(key, "donor") * len(pool))]

    def estimate(self, group: str, rating: float, age, key: str, hints: list, foot=None, height=None) -> dict:
        pos = self.detailed_position(group, hints, key)
        y, o = age_terms(age)
        _a, res, row = self.donor(pos, rating, _age_of(age), key)
        sub = {s: int(round(max(5.0, min(99.0, a + b * rating + c * y + d * o + res[s]))))
               for s, a, b, c, d in self.pos[pos]}
        kind = "gk" if pos == "GK" else "outfield"
        return {"source": "estimated", "position": pos, "alt_positions": _list(row["alternate_positions"], " "),
                "foot": foot or row["preferred_foot"] or None, "weak_foot": int(_f(row, "weak_foot", 2)),
                "skill_moves": int(_f(row, "skill_moves", 2)), "playstyles": _list(row["playstyles"], ","),
                "height_cm": height or int(_f(row, "height_cm", 0)) or None,
                "face": self.face_stats(sub, kind), "face_labels": FACE_LABELS[kind], "sub": sub}

    def from_efootball(self, card: dict, group: str, rating: float, age, key: str, hints: list, foot=None,
                       height=None) -> dict:
        """Players with an eFootball card but no EA card: sub-attributes from their own eFootball attributes
        (calibrated on players rated by both); weak foot, skill moves, playstyles from a similar EA player."""
        ef_pos = EFOOTBALL_POS.get((card.get("pos") or "").upper())
        full = self.estimate(group, rating, age, key, ([ef_pos] if ef_pos else []) + hints, foot=foot, height=height)
        if not self.ef:
            return full
        pos = full["position"]
        y, o = age_terms(age)
        for s, a, b, c, d in self.pos[pos]:
            m = self.ef[s]
            v = m["coef"][0] + m["coef"][1] * (a + b * rating + c * y + d * o)
            v += sum(w * float(card["attrs"].get(x, 50)) for w, x in zip(m["coef"][2:], m["inputs"]))
            full["sub"][s] = int(round(max(5.0, min(99.0, v))))
        kind = "gk" if pos == "GK" else "outfield"
        full["face"] = self.face_stats(full["sub"], kind)
        full["source"] = "efootball"
        return full

    def face_stats(self, sub: dict, kind: str) -> dict:
        out = {}
        for f, (const, ws) in self.face_w[kind].items():
            v = const
            for s, c in ws:
                v += c * sub[s]
            out[f] = int(round(max(1.0, min(99.0, v))))
        return out


def engine_attrs(full: dict) -> dict:
    """The engine's nine attributes, from a full set (same weights as from_ea)."""
    sub = full["sub"]
    return {a: float(sum(w * sub[s] for s, w in comps.items())) for a, comps in COMPONENTS.items()}


_FACE_W = None


def _face_weights():
    global _FACE_W
    if _FACE_W is None:
        import json
        _FACE_W = json.load(open(PROFILES))["face"] if PROFILES.exists() else {}
    return _FACE_W


def sync_full(p):
    """Bring the full set in line with the engine attributes after training/ageing moved them.

    Each engine attribute is a weighted mean of its sub-attributes (weights sum to 1), so adding the same
    amount to all of them moves it by exactly that amount. Face stats move with the learned formulas."""
    full = getattr(p, "ea", None)
    if not full or not p.attrs:
        return full
    now = engine_attrs(full)
    moved = {}
    for a, comps in COMPONENTS.items():
        d = p.attrs.get(a, now[a]) - now[a]
        if abs(d) >= 0.5:
            for s in comps:
                old = full["sub"][s]
                full["sub"][s] = int(round(max(1.0, min(99.0, old + d))))
                moved[s] = full["sub"][s] - old
    if moved and _face_weights():
        kind = "gk" if full["position"] == "GK" else "outfield"
        for f in FACE:
            w = _face_weights()[kind][f]
            full["face"][f] = int(round(max(1, min(99, full["face"][f] + sum(w.get(s, 0.0) * d for s, d in moved.items())))))
    return full


def headroom(age) -> float:
    if age is None:
        return 2.0
    return 12.0 if age <= 18 else 9.0 if age <= 20 else 6.0 if age <= 22 else 3.0 if age <= 24 else 1.0


def finish(p):
    """Fix the rating offset (so the overall stays as loaded), the potential and the personal decline age."""
    p.attrs = {a: round(v, 1) for a, v in p.attrs.items()}
    p.rating_offset = p.rating - weighted_rating(p.position, p.attrs)
    r = _rng(p.id, "career")
    p.potential = round(p.rating + headroom(p.age) * r.uniform(0.6, 1.3), 1)
    p.decline_age = _decline_age(p.position, r)


def _decline_age(position: str, r: random.Random) -> float:
    """EA FC's decline starts about 32; here the same scheme three years later: about 35 for outfield players
    (a spread of 0.8, kept within 33..37), about 38.5 for keepers (0.7, within 37..40)."""
    if position == "GK":
        return round(max(37.0, min(40.0, r.gauss(38.5, 0.7))), 1)
    return round(max(33.0, min(37.0, r.gauss(35.0, 0.8))), 1)


def reset_decline_ages(g):
    """Every player's decline age by the current scheme (the same draw as finish(), so it is idempotent):
    older saves still carry the earlier ages, about 32."""
    for p in g.w.players.values():
        r = _rng(p.id, "career")
        r.uniform(0.6, 1.3)
        p.decline_age = _decline_age(p.position, r)
