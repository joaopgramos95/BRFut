"""What the injury is: a name that fits the time out (a knock heals in days, a torn ACL takes most of a season).

kind(p, days, year) picks one from the band of its days out, the same for the same injury every time it is asked;
Player.hurt stores it (p.injury_kind), for the medical reports in the inbox and the player's card.
"""
from __future__ import annotations

import hashlib

# (most days out, [injuries that typically keep a player out that long])
BANDS = [
    (6, ["a dead leg", "a bruised ankle", "a knee knock", "a back spasm", "a tight calf", "a bruised foot",
         "muscle fatigue", "a minor groin strain", "a cut that needed stitches"]),
    (13, ["a mild hamstring strain", "a calf strain", "a groin strain", "a mild ankle sprain", "a concussion",
          "bruised ribs", "an adductor strain", "a hip flexor strain", "a thigh strain"]),
    (27, ["a hamstring strain", "a sprained ankle", "a quadriceps strain", "a grade 1 knee ligament (MCL) sprain",
          "a cracked rib", "a calf tear", "a pulled abductor", "a back injury", "a broken nose and a facial cut"]),
    (55, ["a hamstring tear", "ankle ligament damage", "a grade 2 MCL sprain", "a dislocated shoulder", "a broken toe",
          "a torn adductor", "a thigh muscle tear", "a broken wrist", "a high ankle sprain"]),
    (99, ["a broken metatarsal", "a stress fracture in the foot", "a torn MCL", "a broken collarbone",
          "a fractured fibula", "a torn quadriceps", "a severe hamstring tear that needed surgery"]),
    (179, ["a torn meniscus that needed surgery", "a broken leg", "a fractured ankle", "a torn hamstring tendon",
           "a broken kneecap"]),
    (10 ** 6, ["a ruptured anterior cruciate ligament (ACL)", "a ruptured Achilles tendon",
               "a torn ACL and meniscus", "a double leg fracture"]),
]


def kind(p, days: int, year: int) -> str:
    for most, names in BANDS:
        if days <= most:
            n = (getattr(p, "injury_log", None) or {}).get(year, (0, 0))[0]
            h = int(hashlib.sha1(f"{p.id}|{year}|{n}|{days}".encode()).hexdigest()[:8], 16)
            return names[h % len(names)]
    return "an injury"


def ensure(p) -> str:
    """The injury's name; a player hurt before injuries had names gets one fitting the days he still has out."""
    if not p.injured_days:
        return ""
    k = getattr(p, "injury_kind", "") or ""
    if not k:
        k = p.injury_kind = kind(p, p.injured_days, 0)
    return k


def label(p) -> str:
    """'hamstring tear' (no article), for short lines; '' if not injured."""
    k = ensure(p)
    if not k:
        return ""
    for a in ("a ", "an "):
        if k.startswith(a):
            return k[len(a):]
    return k
