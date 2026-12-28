"""The football world's rules: formats, calendar windows, promotion/relegation and continental places.

Everything that is a *rule of the game world* (not data about clubs/players) lives here, so it can be tuned
without touching the engine. Formats are simplified versions of the real ones; see FORMAT NOTES below.
"""
from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Optional

from .competition import (Competition, ConferencePlayoffs, ConferenceSeason, ConferencesPlayoffs, KnockoutStage,
                          LeaguePhaseStage, PhasedLeague, PhaseStage, RoundRobinStage, ZonesFinalReducido,
                          chunk_groups, conference_schedule, cross_schedule, round_robin, zones_single)

UF_NAMES = {
    "SP": "Paulista", "RJ": "Carioca", "MG": "Mineiro", "RS": "Gaúcho", "PR": "Paranaense", "SC": "Catarinense",
    "BA": "Baiano", "GO": "Goiano", "CE": "Cearense", "PE": "Pernambucano", "PA": "Paraense", "AL": "Alagoano",
    "MT": "Mato-Grossense", "AM": "Amazonense", "SE": "Sergipano", "PB": "Paraibano", "MA": "Maranhense",
    "RN": "Potiguar", "DF": "Brasiliense", "PI": "Piauiense", "ES": "Capixaba", "MS": "Sul-Mato-Grossense",
    "TO": "Tocantinense", "RO": "Rondoniense", "AC": "Acreano", "AP": "Amapaense", "RR": "Roraimense",
}
STATE_DIVISION_NAMES = {("SP", 1): "Série A1", ("SP", 2): "Série A2", ("SP", 3): "Série A3", ("SP", 4): "Série A4",
                        ("SP", 5): "Segunda Divisão", ("RJ", 3): "Série B1", ("RJ", 4): "Série B2"}


def state_comp_name(uf: str, div: int) -> str:
    base = "Campeonato " + UF_NAMES.get(uf, uf)
    if (uf, div) in STATE_DIVISION_NAMES:
        return f"{base} {STATE_DIVISION_NAMES[uf, div]}"
    return base if div == 1 else f"{base} – {div}ª Divisão"


# ---------------------------------------------------------------- promotion / relegation (upper, lower, n)
PROMOTION = [
    ("BRA-A", "BRA-B", 4), ("BRA-B", "BRA-C", 4), ("BRA-C", "BRA-D", 4),
    ("BRA-D", "BRA-E", 4),                            # optional (fm/leaguemodes.py)
    ("ENG-1", "ENG-2", 3), ("ENG-2", "ENG-3", 3), ("ENG-3", "ENG-4", 4), ("ENG-4", "ENG-5", 2),
    ("GER-1", "GER-2", 2), ("GER-2", "GER-3", 2),
    ("ESP-1", "ESP-2", 3), ("ESP-2", "ESP-3", 4),
    ("ITA-1", "ITA-2", 3), ("FRA-1", "FRA-2", 2), ("POR-1", "POR-2", 2),
    ("ARG-1", "ARG-2", 2), ("KSA-1", "KSA-2", 3),
    # leagues added 2026-12-25
    ("CHI-1", "CHI-2", 2), ("COL-1", "COL-2", 2), ("NED-1", "NED-2", 2), ("TUR-1", "TUR-2", 3), ("ITA-2", "ITA-3", 4),
    ("FRA-2", "FRA-3", 2), ("ENG-5", "ENG-6", 4), ("POR-2", "POR-3", 2), ("POR-3", "POR-4", 4),
    ("ISL-1", "ISL-2", 2),                            # 2026-12-27
    ("W-ENG-1", "W-ENG-2", 1),                        # women (fm/women.py)
    ("BRA-SP-2", "BRA-SP-3", 2), ("BRA-SP-3", "BRA-SP-4", 2), ("BRA-RJ-2", "BRA-RJ-3", 2),
    # added 2026-12-27
    ("BRA-SP-4", "BRA-SP-5", 2), ("BRA-RJ-3", "BRA-RJ-4", 2), ("BRA-MG-2", "BRA-MG-3", 2), ("BRA-RS-2", "BRA-RS-3", 2),
]
NATIONAL = ("BRA-A", "BRA-B", "BRA-C", "BRA-D", "BRA-E")          # Brazil's divisions (the Série E is optional)


def last_national(comp_ids) -> Optional[str]:
    """The division the state championships feed: the Série D, or the Série E where there is one."""
    return next((c for c in ("BRA-E", "BRA-D") if c in comp_ids), None)


STATE_PROMOTION = 2          # between division 1 and 2 of every state that has both


def promotion_rules(comp_ids: set[str]) -> list[tuple[str, str, int]]:
    rules = [r for r in PROMOTION if r[0] in comp_ids and r[1] in comp_ids]
    for c in comp_ids:
        p = c.split("-")
        if len(p) == 3 and p[0] == "BRA" and p[2] == "1" and f"BRA-{p[1]}-2" in comp_ids:
            rules.append((c, f"BRA-{p[1]}-2", STATE_PROMOTION))
    return rules


# ---------------------------------------------------------------- continental places
# Each entry: (source competition, number of places). Sources are ranked by final position; a club already
# qualified for an earlier cup in this dict (or earlier in the same list) is skipped and the next one takes it.
CONTINENTAL = {
    "LIBERTADORES": {
        "name": "Copa Libertadores", "region": "CONMEBOL",
        "slots": [("CUP:BRA-CUP", 1, "RU"), ("CUP2:BRA-CUP", 1, "BRA-A"), ("BRA-A", 5), ("CUP:ARG-CUP", 1, "RU"),
                  ("ARG-1", 4), ("COL-1", 3), ("CUP:CHI-CUP", 1, "CHI-1"), ("CHI-1", 2), ("PER-1", 3),
                  ("CUP:URU-CUP", 1, "URU-1"), ("URU-1", 2), ("CUP:PAR-CUP", 1, "RU"), ("PAR-1", 2),
                  ("CUP:BOL-CUP", 1, "BOL-1"), ("BOL-1", 1), ("VEN-1", 1), ("ECU-1", 2)],
    },
    "SUDAMERICANA": {
        "name": "Copa Sul-Americana", "region": "CONMEBOL",
        "slots": [("BRA-A", 6), ("ARG-1", 6), ("CUP:COL-CUP", 1, "COL-1"), ("COL-1", 2), ("CHI-1", 3),
                  ("PER-1", 3), ("URU-1", 3), ("PAR-1", 3), ("CUP2:BOL-CUP", 1, "BOL-1"), ("BOL-1", 1),
                  ("VEN-1", 1), ("ECU-1", 2)],
    },
    "CHAMPIONS": {
        "name": "Champions League", "region": "UEFA", "size": 36, "format": "league", "games": 8, "pots": 4,
        "slots": [("ENG-1", 5), ("ESP-1", 5), ("GER-1", 4), ("ITA-1", 4), ("FRA-1", 4), ("POR-1", 3),
                  ("NED-1", 3), ("BEL-1", 2), ("TUR-1", 2), ("SCO-1", 1), ("GRE-1", 1), ("CRO-1", 1),
                  ("UKR-1", 1)],
    },
    "EUROPA": {
        "name": "Europa League", "region": "UEFA", "size": 36, "format": "league", "games": 8, "pots": 4,
        # the national cup winners' places first (a winner already in the Champions League passes it to the
        # next club of its league), then the leagues'
        "slots": [("HUN-1", 1), ("SVK-1", 1), ("SVN-1", 1), ("FIN-1", 1),
                  ("CUP:ENG-FAC", 1, "ENG-1"), ("ENG-1", 1), ("CUP:ESP-CDR", 1, "ESP-1"), ("ESP-1", 1),
                  ("CUP:GER-POK", 1, "GER-1"), ("GER-1", 1), ("CUP:ITA-CI", 1, "ITA-1"), ("ITA-1", 1),
                  ("CUP:FRA-CDF", 1, "FRA-1"), ("FRA-1", 1), ("CUP:POR-TP", 1, "POR-1"), ("POR-1", 1),
                  ("CUP:NED-KNVB", 1, "NED-1"), ("NED-1", 1), ("CUP:BEL-CUP", 1, "BEL-1"), ("BEL-1", 1),
                  ("CUP:TUR-CUP", 1, "TUR-1"), ("TUR-1", 1), ("CUP:SCO-SC", 1, "SCO-1"), ("SCO-1", 1),
                  ("GRE-1", 2), ("CUP:SUI-CUP", 1, "SUI-1"), ("SUI-1", 1),
                  ("CRO-1", 1), ("UKR-1", 1), ("AUT-1", 1), ("CZE-1", 1), ("DEN-1", 1), ("NOR-1", 1),
                  ("SWE-1", 1), ("POL-1", 1), ("SRB-1", 1)],
    },
    "CONFERENCE": {
        "name": "Conference League", "region": "UEFA", "size": 36, "format": "league", "games": 6, "pots": 6,
        "slots": [("NOR-1", 1), ("SWE-1", 1), ("POL-1", 1), ("SRB-1", 1), ("SCO-1", 1), ("BEL-1", 1),
                  ("NED-1", 1), ("CUP:ENG-EFL", 1, "ENG-1"), ("ESP-1", 1), ("GER-1", 1), ("ITA-1", 1), ("FRA-1", 1), ("POR-1", 1),
                  ("ISR-1", 1), ("BEL-1", 1), ("TUR-1", 1), ("SCO-1", 1), ("GRE-1", 1), ("SUI-1", 1),
                  ("CRO-1", 1), ("UKR-1", 1), ("NOR-1", 1), ("SWE-1", 1), ("POL-1", 1), ("SRB-1", 1),
                  ("AUT-1", 1), ("CZE-1", 1), ("DEN-1", 1), ("ROU-1", 1),
                  ("HUN-1", 1), ("SVK-1", 1), ("SVN-1", 1), ("FIN-1", 1), ("BIH-1", 1), ("IRL-1", 1),
                  ("WAL-1", 1), ("ISL-1", 1), ("FRO-1", 1)],
    },
    "CONCACAF": {
        "name": "CONCACAF Champions Cup", "region": "CONCACAF", "size": 16, "format": "knockout",
        "slots": [("MEX-1", 6), ("CUP:USA-USOC", 1, "USA-1"), ("USA-1", 5), ("CAN-1", 1), ("CRC-1", 1),
                  ("PAN-1", 1)],
    },
    "AFC": {
        "name": "AFC Champions League Elite", "region": "AFC", "size": 24, "format": "league", "games": 8,
        "pots": 4, "advance": 8, "knockout_legs": [2, 1, 1, 1],
        "regions": {"West": ("Saudi Arabia", "Qatar", "United Arab Emirates", "Iran", "India"),
                    "East": ("Japan", "South Korea", "China", "Australia")},
        "slots": [("KSA-1", 4), ("QAT-1", 3), ("UAE-1", 3), ("IRN-1", 2), ("JPN-1", 4), ("KOR-1", 3), ("CUP:CHN-FAC", 1, "CHN-1"), ("CHN-1", 2),
                  ("AUS-1", 2)],
    },
    "CAF": {
        "name": "CAF Champions League", "region": "CAF", "size": 16,
        "slots": [("EGY-1", 3), ("MAR-1", 3), ("TUN-1", 2), ("RSA-1", 2), ("ALG-1", 1), ("SEN-1", 1),
                  ("COD-1", 1), ("CIV-1", 1), ("CMR-1", 1), ("NGA-1", 1), ("MAD-1", 1)],
    },
}
# The women's career (fm/women.py). The Champions League as since 2025-26: a league phase of 18 clubs, six matches each;
# the top four wait in the quarter-finals, 5th to 12th play off. Places: an outline of the real ones; the Europa Cup
# and the Libertadores Femenina with the clubs the game has.
WOMEN_CONTINENTAL = {
    "W-CHAMPIONS": {
        "name": "UEFA Women's Champions League", "region": "UEFA", "size": 18, "format": "league", "games": 6,
        "pots": 3, "advance": 12,
        "slots": [("W-ENG-1", 3), ("W-ESP-1", 3), ("W-GER-1", 3), ("W-FRA-1", 3), ("W-ITA-1", 2), ("W-NED-1", 1),
                  ("W-SWE-1", 1), ("W-NOR-1", 1), ("W-TOP-POR", 1)]},
    "W-EUROPACUP": {
        "name": "UEFA Women's Europa Cup", "region": "UEFA", "size": 16, "format": "knockout",
        "slots": [("W-SWE-1", 2), ("W-NOR-1", 2), ("W-NED-1", 2), ("W-ITA-1", 1), ("W-ENG-1", 1), ("W-ESP-1", 1),
                  ("W-GER-1", 1), ("W-FRA-1", 1), ("W-TOP-BEL", 1), ("W-TOP-AUS", 1), ("W-TOP-SWI", 1),
                  ("W-TOP-DEN", 1), ("W-SWE-1", 1)]},
    "W-LIBERTADORES": {
        "name": "Copa Libertadores Femenina", "region": "CONMEBOL", "size": 16, "legs": 1,
        "slots": [("W-BRA-1", 2), ("W-ARG-1", 2), ("W-TOP-COL", 2), ("W-TOP-CHI", 2), ("W-TOP-PAR", 2),
                  ("W-TOP-ECU", 2), ("W-TOP-PER", 1), ("W-TOP-URU", 1), ("W-TOP-VEN", 1), ("W-TOP-BOL", 1)]},
    "W-CONCACAF": {
        "name": "CONCACAF W Champions Cup", "region": "CONCACAF", "size": 8, "legs": 1,
        "slots": [("W-USA-1", 4), ("W-MEX-1", 4)]},
    "W-AFC": {
        "name": "AFC Women's Champions League", "region": "AFC", "size": 8, "legs": 1,
        "slots": [("W-JPN-1", 5), ("W-AUS-1", 3)]},
}
CONTINENTAL.update(WOMEN_CONTINENTAL)


def continental(g) -> dict:
    """The continental cups of this game: the men's, or in a women's career the women's."""
    from .women import women
    w = women(g)
    return {k: v for k, v in CONTINENTAL.items() if (k in WOMEN_CONTINENTAL) == w}


CONTINENTAL_FORMAT = {"groups": 8, "group_size": 4, "advance": 2, "legs": 2, "final_legs": 1}

# Copa do Brasil: Séries A-C plus the best-placed clubs of each state's first division outside A-C.
CUP_BRA_STATE_PLACES = 2

# Série D intake from the states (clubs outside A-C, by final position in the state first division).
SERIE_D_SIZE_FALLBACK = 64

# ---------------------------------------------------------------- calendar
# (start month, start day, end month, end day, primary weekdays, secondary weekdays); Monday = 0.
WINDOWS = {
    "state": ((1, 14), (4, 4), {6, 2}, {5}),
    "BRA-national": ((4, 10), (12, 5), {6}, {2}),
    # the Brasileirão over more weeks than the other three divisions, so that fewer of its rounds fall in midweek
    "BRA-A": ((4, 5), (12, 19), {6}, {2}),
    "BRA-CUP": ((2, 18), (11, 25), {3}, {4}),
    "continental": ((3, 2), (11, 28), {1}, {4}),
    "league": ((2, 6), (11, 28), {5}, {2}),
    # Liga BetPlay: two tournaments of 19 rounds, cuadrangulares and finals each, from mid-January (2026-I began
    # on 16 January) to mid-December; the generic window leaves no room for the Copa Colombia and continental nights
    "COL-1": ((1, 16), (12, 13), {5}, {2}),
    "COL-2": ((1, 23), (12, 6), {6}, {2}),
    "GRL-1": ((7, 18), (9, 5), {5, 1}, {3, 6}),       # Greenland: the snowless weeks
}


# Leagues whose first tournament is played out before the mid-year club break: the number of stages it takes.
# (Spread over the whole year, Colombia's Apertura final would have its legs either side of the break.)
FIRST_HALF_STAGES = {"COL-1": 3, "COL-2": 3}


def split_dates(year: int, cid: str, slots: list[int], window: tuple, exclude, brk: tuple) -> list[date]:
    """pick_dates over the whole window, or, for FIRST_HALF_STAGES, the first tournament before the break
    (brk = ((month, day), (month, day)) of the club break) and the rest after it."""
    k = FIRST_HALF_STAGES.get(cid)
    if not k:
        return pick_dates(year, sum(slots), window, exclude)
    (sm, sd), (em, ed), primary, secondary = window
    before = date(year, *brk[0]) - timedelta(1)
    after = date(year, *brk[1]) + timedelta(1)
    first = pick_dates(year, sum(slots[:k]), ((sm, sd), (before.month, before.day), primary, secondary), exclude)
    rest = pick_dates(year, sum(slots[k:]), ((after.month, after.day), (em, ed), primary, secondary), exclude)
    return first + rest


def window_for(cid: str, kind: str) -> tuple:
    if kind == "state":
        return WINDOWS["state"]
    if cid in ("BRA-B", "BRA-C", "BRA-D", "BRA-E"):
        return WINDOWS["BRA-national"]
    if cid == "BRA-CUP":
        return WINDOWS["BRA-CUP"]
    if kind == "continental":
        return WINDOWS["continental"]
    return WINDOWS.get(cid, WINDOWS["league"])


def _evenly(items: list, k: int) -> list:
    """k distinct items spread evenly over the list (k <= len(items))."""
    return [items[i * len(items) // k] for i in range(k)]


def pick_dates(year: int, n: int, window: tuple, exclude=frozenset()) -> list[date]:
    """n distinct dates inside the window, evenly spread: primary weekdays first, then secondary, then any day.
    Days in `exclude` (international breaks, see intl.py) are never used.

    If the window has fewer than n days (only for oversized competitions in incomplete data), rounds share days.
    """
    if n == 0:
        return []
    (sm, sd), (em, ed), primary, secondary = window
    # a window that ends before it starts runs over New Year (Europe's August-May season: fm/eurosplit.py)
    start, end = date(year, sm, sd), date(year + (1 if (em, ed) < (sm, sd) else 0), em, ed)
    days = [start + timedelta(k) for k in range((end - start).days + 1)]
    days = [d for d in days if d not in exclude] or days
    chosen: list[date] = []
    for pool in ([d for d in days if d.weekday() in primary],
                 [d for d in days if d.weekday() in secondary],
                 [d for d in days if d.weekday() not in primary | secondary]):
        need = n - len(chosen)
        if need <= 0:
            break
        chosen += _evenly(pool, min(need, len(pool))) if pool else []
    if len(chosen) < n:
        return [days[i * len(days) // n] for i in range(n)]
    return sorted(chosen)


# ---------------------------------------------------------------- formats
# FORMAT NOTES (simplifications of the real competitions):
#  * national leagues: double round robin (Série A-C, all foreign leagues not listed here);
#  * MLS: two conferences, 34 games, MLS Cup Playoffs (CONFERENCES);
#  * ESP-3: two groups of the ledger's order, double round robin;
#  * Primera Nacional (ARG-2, AFA rules 2025-26): two zones (Zona A / Zona B), double round robin each; the zone
#    winners play a one-match final at a neutral ground for the 1st promotion; 2nd-8th of each zone plus the
#    final's loser play the Reducido for the 2nd promotion (single matches at the better-placed club, two-legged
#    semi-finals and final; a draw goes to penalties, the AFA's "ventaja deportiva" is not modelled);
#  * Série D: groups of 8 by state, double round robin, top 2 to a two-legged knockout (final two legs);
#  * state first divisions: their 2026 formats (STATE_FORMATS); other state divisions:
#    up to 12 clubs -> single round robin, else groups of <=8 (double RR when <=6);
#    then top 8 (top 4 when fewer than 8 clubs... none below 4) to a two-legged knockout with a two-legged final;
#  * national cups (Copa do Brasil, FA Cup, ...): their current rulebooks, fm/cups.py;
#  * continental cups: 8 groups of 4, top 2 to a two-legged knockout, single final.


ZONES_FINAL_REDUCIDO = {"ARG-2": {"zones": 2, "reducido_per_zone": 7}}


def zones_final_reducido(cid, name, country, clubs) -> Competition:
    spec = ZONES_FINAL_REDUCIDO[cid]
    groups = chunk_groups(clubs, -(-len(clubs) // spec["zones"]), pots=True)
    zones = RoundRobinStage("Zones", groups, 2, advance=1)
    zones.group_names = [f"Zona {chr(65 + i)}" for i in range(len(groups))]
    per_zone = max(0, min(spec["reducido_per_zone"], min(len(g) for g in groups) - 1))
    final = KnockoutStage("Final (1st promotion)", 2, legs=1, final_legs=1)
    final.round_labels = ["Final"]
    red = KnockoutStage("Reducido (2nd promotion)", len(groups) * per_zone + 1, legs=1, final_legs=2)
    red.legs_by_round = [1] * max(0, red.n_rounds - 2) + [2] * min(2, red.n_rounds)
    red.round_labels = ["First round"] * (red.n_rounds - 3) + ["Quarter-finals", "Semi-finals", "Final"][-red.n_rounds:]
    comp = ZonesFinalReducido(cid, name, country, clubs, [zones, final, red], "league")
    comp.reducido_per_zone = per_zone
    return comp


# MLS (2024 onwards): Eastern and Western Conference of 15; 34 games (conference opponents twice, 6 of the other
# conference once); the top 9 of each conference to the MLS Cup Playoffs (see competition.ConferencePlayoffs).
CONFERENCES = {
    "USA-1": {"names": ["Eastern Conference", "Western Conference"], "cross": 6, "playoffs": 9,
              "members": [["Atlanta United", "Charlotte", "Chicago Fire", "Cincinnati", "Columbus Crew", "D.C. United",
                           "Inter Miami", "Montréal", "Nashville", "New England", "New York City", "Red Bull New York",
                           "Orlando City", "Philadelphia Union", "Toronto"],
                          ["Austin", "Colorado Rapids", "Dallas", "Houston Dynamo", "LA Galaxy", "LAFC",
                           "Minnesota United", "Portland Timbers", "Real Salt Lake", "San Diego", "San Jose",
                           "Seattle Sounders", "Sporting Kansas City", "St. Louis", "Vancouver"]]},
    "USA-2": {"names": ["Eastern Conference", "Western Conference"], "playoffs": 8,
              "members": [["Birmingham", "Brooklyn", "Charleston", "Detroit", "Hartford", "Indy Eleven", "Lexington",
                           "Loudoun", "Louisville", "Miami FC", "North Carolina", "Pittsburgh", "Rhode Island",
                           "Sporting JAX", "Tampa Bay"],
                          ["Colorado Springs", "El Paso", "Tulsa", "Las Vegas", "Monterey Bay", "New Mexico",
                           "Oakland", "Orange County", "Phoenix", "Sacramento", "San Antonio"]]},
}


def conference_split(cid: str, clubs: list[str], name_of) -> list[list[str]]:
    """The clubs by conference (seeded order kept); a club no list names joins the smaller conference."""
    spec = CONFERENCES[cid]
    out: list[list[str]] = [[] for _ in spec["members"]]
    for c in clubs:
        nm = (name_of(c) or "").lower()
        k = next((i for i, ms in enumerate(spec["members"]) if any(m.lower() in nm for m in ms)), None)
        if k is None:
            k = min(range(len(out)), key=lambda i: len(out[i]))
        out[k].append(c)
    return out


def conferences_playoffs(cid, name, country, clubs, rng, name_of) -> Competition:
    spec = CONFERENCES[cid]
    confs = conference_split(cid, clubs, name_of)
    rounds = conference_schedule(confs, spec["cross"], rng)
    season = ConferenceSeason("Regular season", confs, rounds, spec["playoffs"])
    season.group_names = list(spec["names"])
    season.wildcard = 7                      # places 8 and 9 play the Wild Card
    return ConferencesPlayoffs(cid, name, country, clubs, [season, ConferencePlayoffs("MLS Cup Playoffs")], "league")


# ---------------------------------------------------------------- leagues in phases (real formats, 2025-26)
# Promotion play-offs after a double round robin: (first place, last place, legs of each round, automatic places,
# final at a neutral ground). The play-off's winner takes the last promotion place (PROMOTION counts it).
PROMOTION_PLAYOFFS = {
    "ENG-2": (3, 6, [2, 1], 2, True),          # Championship: two-legged semi-finals, Wembley final
    "ENG-3": (3, 6, [2, 1], 2, True),          # League One
    "ENG-4": (4, 7, [2, 1], 3, True),          # League Two
    "ENG-5": (2, 7, [1, 1, 1], 1, True),       # National League: 4 v 7 and 5 v 6, then 2 and 3 host the semis
    "ESP-2": (3, 6, [2, 2], 2, False),         # Segunda: semi-finals and final over two legs
    "ITA-2": (3, 8, [1, 2, 2], 2, False),      # Serie B: 5 v 8 and 6 v 7 at the better club, then two legs
    "KSA-2": (3, 6, [1, 1], 2, True),          # Saudi First Division: single matches
    "FRA-2": (3, 5, [1, 1], 2, False),         # Ligue 2: 4 v 5, the winner at 3; then the barrage (BARRAGES)
    # leagues added 2026-12-25
    "CHI-2": (2, 8, [2, 2, 2], 1, False),      # Liga de Ascenso: the liguilla, the runner-up waiting in the semi-finals
    "NED-2": (3, 8, [2, 2, 2], 2, False),      # Eerste Divisie (real: the period winners); then the 16th of the Eredivisie
    "TUR-2": (3, 7, [1, 2, 1], 2, True),       # 1. Lig (outline): 6 v 7 for the last place in the last four
    "FRA-3": (3, 6, [1, 1], 2, False),         # Ligue 3: then the barrage against Ligue 2's 16th
}
# A split after the regular season: (rounds of the regular season as round-robin legs, sizes of the groups,
# legs in the groups, carry). Scotland and Switzerland (12 clubs: 33 games, then 5 in a top and a bottom six,
# every point kept); Belgium (the Champions', Europe and relegation play-offs, points halved).
SPLITS = {
    "SCO-1": (3, [6, 6], 1, "all", ["Championship group", "Relegation group"]),
    "SUI-1": (3, [6, 6], 1, "all", ["Championship group", "Relegation group"]),
    "BEL-1": (2, [6, 6, None], 2, "half", ["Champions' play-offs", "Europe play-offs", "Relegation play-offs"]),
    # leagues added 2026-12-21 (outlines of their recent seasons)
    "DEN-1": (2, [6, 6], 2, "all", ["Championship round", "Relegation round"]),
    "AUT-1": (2, [6, 6], 2, "half", ["Championship group", "Qualifying group"]),
    "ROU-1": (2, [6, 10], 1, "half", ["Play-off", "Play-out"]),
    "GRE-1": (2, [4, 4, None], 2, "all", ["Championship play-offs", "Play-offs 5-8", "Relegation play-outs"]),
    "CZE-1": (2, [6, 4, None], 1, "all", ["Championship group", "Europe play-off group", "Relegation group"]),
    "KOR-1": (3, [6, 6], 1, "all", ["Final A", "Final B"]),
    "ECU-1": (2, [6, 6, None], 2, "all", ["Championship hexagonal", "Sudamericana hexagonal", "Relegation group"]),
    # leagues added 2026-12-25 (Israel's top six meet twice more, the others once: a number per group)
    "SRB-1": (2, [6, None], 1, "all", ["Championship round", "Relegation round"]),
    "FIN-1": (2, [6, 6], 1, "all", ["Championship round", "Relegation round"]),
    "ISL-1": (2, [6, 6], 1, "all", ["Championship round", "Relegation round"]),
    "ISR-1": (2, [6, None], [2, 1], "all", ["Championship round", "Relegation round"]),
}
# A plain league played over more than two round robins: Croatia's HNL (10 clubs, four rounds of nine games),
# Hungary's NB I (12 clubs, three of eleven), the Faroese Premier League (10 clubs, three of nine).
LEAGUE_LEGS = {"CRO-1": 4, "HUN-1": 3, "FRO-1": 3}
# Play-offs between divisions: upper league -> (name, lower league, lower club hosts the second leg). The upper
# league's club just above the automatic relegation places meets the lower league's club just below the
# automatic promotion places (for Ligue 2, the winner of its own play-off, which its ranking places there).
BARRAGES = {
    "GER-1": ("Bundesliga Relegation", "GER-2", True),
    "GER-2": ("2. Bundesliga Relegation", "GER-3", True),
    "FRA-1": ("Ligue 1 barrage", "FRA-2", False),
    "POR-1": ("Liga Portugal play-off", "POR-2", False),
    "POR-2": ("Liga Portugal 2 play-off", "POR-3", False),
    "FRA-2": ("Ligue 2 barrage", "FRA-3", False),
    "NED-1": ("Eredivisie play-off", "NED-2", False),
}
BARRAGE_WINDOW = ((12, 2), (12, 16), {2, 6}, {3, 5})

# Two tournaments a year (Apertura and Clausura), each a champion of its own.
TOURNAMENTS = {"MEX-1", "ARG-1", "COL-1", "COL-2", "PAR-1", "PER-1", "URU-1"}


def _ko(name, n, legs_by_round, hosted_final=False, labels=None, feed=None):
    ko = KnockoutStage(name, n, legs=2, final_legs=1)
    ko.legs_by_round = list(legs_by_round)
    ko.feed = feed
    if hosted_final:
        ko.hosted_final = True
    if labels:
        ko.round_labels = labels
    return ko


def _rr(name, groups, legs, advance=0, rounds=None):
    st = RoundRobinStage(name, groups, legs, advance)
    st.feed = None
    if rounds is not None:                       # a regular season shorter than its round robin
        st._rounds = [r[:rounds] for r in st._rounds]
    return st


def promotion_playoffs(cid, name, country, clubs, name_of=None) -> Competition:
    a, b, legs, auto, neutral = PROMOTION_PLAYOFFS[cid]
    n = b - a + 1
    league = _rr("League", [clubs], 2)
    league.zone_spec = ([auto, b], ["promotion", "promotion play-offs"])
    ko = _ko("Promotion play-offs", n, legs, hosted_final=not neutral, feed=("places", 0, a, b))
    ko.n_rounds_expected = len(legs)
    comp = PhasedLeague(cid, name, country, clubs, [league, ko], "league")
    comp.title_rules = [("", "", ("table", 0))]
    comp.rank = ("promo", (0, 1, auto))
    if cid == "NED-2" and name_of is not None:       # Jong Ajax and the others can neither go up nor play for it
        comp.barred = {c for c in clubs if (name_of(c) or "").startswith("Jong ")}
    return comp


def split_league(cid, name, country, clubs) -> Competition:
    legs, sizes, glegs, carry, names = SPLITS[cid]
    sizes = [s if s is not None else len(clubs) - sum(x for x in sizes if x) for s in sizes]
    sizes = [s for s in sizes if s > 0]
    regular = _rr("Regular season", [clubs], legs)
    regular.zone_spec = ([sizes[0]], [names[0].lower()])
    split = PhaseStage("Split", sizes, glegs, carry=carry, group_names=names[:len(sizes)])
    split.feed = ("split", 0)
    comp = PhasedLeague(cid, name, country, clubs, [regular, split], "league")
    comp.title_rules = [("", "", ("table", 1))]
    comp.rank = ("split", [0, 1])
    return comp


def finals_series(cid, name, country, clubs) -> Competition:
    """A-League Men: 26 rounds (a double round robin and the first rounds of a third), then the finals series of
    the top 6 (elimination finals 3 v 6 and 4 v 5, two-legged semi-finals against 1 and 2, a Grand Final at the
    better club). The Grand Final's winner is the champion; the table's leader takes the Premiers' Plate."""
    regular = _rr("Regular season", [clubs], 3, rounds=26 if len(clubs) == 12 else None)
    regular.zone_spec = ([2, 6], ["semi-finals", "elimination finals"])
    ko = _ko("Finals series", 6, [1, 2, 1], hosted_final=True, feed=("places", 0, 1, 6),
             labels=["Elimination finals", "Semi-finals", "Grand Final"])
    comp = PhasedLeague(cid, name, country, clubs, [regular, ko], "league")
    comp.title_rules = [("#premiers", "Premiers' Plate", ("table", 0)), ("", "", ("ko", 1))]
    comp.rank = ("finals", (0, 1))
    return comp


# Women's leagues with finals (fm/women.py): the table's top k play a knockout for the title.
# cid -> (round robins, k, legs of each round, final at the better club, title of the table's leader or None, round names)
FINALS = {
    "W-USA-1": (2, 8, [1, 1, 1], False, "Shield", ["Quarter-finals", "Semi-finals", "Championship"]),
    "W-BRA-1": (1, 8, [2, 2, 2], False, None, ["Quarter-finals", "Semi-finals", "Final"]),
    "W-AUS-1": (2, 6, [1, 2, 1], True, "Premiers' Plate", ["Elimination finals", "Semi-finals", "Grand Final"]),
}
# Two tournaments a year, each a single round robin and a knockout of its top k: (names, k, legs)
TWO_FINALS = {
    "W-MEX-1": (("Clausura", "Apertura"), 8, [2, 2, 2]),
    "W-ARG-1": (("Apertura", "Clausura"), 8, [1, 1, 1]),
}


def table_and_finals(cid, name, country, clubs) -> Competition:
    legs, k, ko_legs, hosted, plate, labels = FINALS[cid]
    regular = _rr("Regular season", [clubs], legs)
    regular.zone_spec = ([2, 6], ["semi-finals", "elimination finals"]) if k == 6 else ([k], ["play-offs"])
    ko = _ko("Play-offs", k, ko_legs, hosted_final=hosted, feed=("places", 0, 1, k), labels=labels)
    comp = PhasedLeague(cid, name, country, clubs, [regular, ko], "league")
    comp.title_rules = ([("#shield" if "Shield" in plate else "#premiers", plate, ("table", 0))] if plate else []) + \
        [("", "", ("ko", 1))]
    comp.rank = ("finals", (0, 1))
    return comp


def two_tournaments(cid, name, country, clubs) -> Competition:
    names, k, legs = TWO_FINALS[cid]
    st = []
    for t in names:
        st.append(_rr(f"{t} · regular phase", [clubs], 1))
        st[-1].zone_spec = ([k], ["Liguilla" if cid == "W-MEX-1" else "knockout"])
        st.append(_ko(f"{t} · Liguilla" if cid == "W-MEX-1" else f"{t} · knockout", k, legs,
                      feed=("places", len(st) - 1, 1, k), labels=["Quarter-finals", "Semi-finals", "Final"]))
    comp = PhasedLeague(cid, name, country, clubs, st, "league")
    comp.title_rules = [("#" + names[0].lower(), names[0], ("ko", 1)), ("", names[1], ("ko", 3))]
    comp.rank = ("annual", [0, 2])
    return comp


def tournaments(cid, name, country, clubs, rng) -> Competition:
    """Liga MX: Clausura (January-May) and Apertura (July-December), each a single round robin, then the Play-In
    (7 v 10, 8 v 9) and the Liguilla (quarter-finals, semi-finals and final over two legs).
    Argentina: Apertura and Clausura in two zones of 15 (one interzonal match each), the top 8 of each zone to a
    knockout of single matches at the better club, final at a neutral ground.
    Colombia (both divisions): Apertura and Finalización, a single round robin, then the cuadrangulares (the top 8 in two groups
    of 4, home and away), the group winners in a two-legged final.
    Paraguay: Apertura and Clausura, each a double round robin; the leader is champion.
    Peru: Apertura and Clausura, each a single round robin; their winners play a two-legged final (one club
    winning both is champion against the best other club of the season table).
    Uruguay: Apertura and Clausura (single round robins) with the Intermedio between them (two groups of 8, the
    group winners in a final); the winners of the Apertura and Clausura meet in the semi-final, the season
    table's leader waits in the two-legged final."""
    n = len(clubs)
    st = []
    if cid == "MEX-1":
        for t in ("Clausura", "Apertura"):
            st.append(_rr(f"{t} · regular phase", [clubs], 1))
            st[-1].zone_spec = ([6, min(10, n)], ["Liguilla", "Play-In"])
            st.append(_ko(f"{t} · Play-In and Liguilla", min(10, n), [1, 2, 2, 2], feed=("places", len(st) - 1, 1, min(10, n)),
                          labels=["Play-In", "Quarter-finals", "Semi-finals", "Final"]))
        rules = [("#clausura", "Clausura", ("ko", 1)), ("", "Apertura", ("ko", 3))]
        regular = [0, 2]
    elif cid == "ARG-1":
        zones = chunk_groups(clubs, -(-n // 2), pots=True)
        if len(zones) != 2 or len(zones[0]) != len(zones[1]) or len(zones[0]) % 2 == 0:
            raise ValueError("two zones of the same odd size")
        for t in ("Apertura", "Clausura"):
            z = ConferenceSeason(f"{t} · zones", zones, zones_single(zones, rng), 8)
            z.group_names = ["Zona A", "Zona B"]
            z.zone_spec = ([8], ["knockout"])
            z.overall_label = "Both zones"
            z.feed = None
            st.append(z)
            st.append(_ko(f"{t} · knockout", 16, [1, 1, 1, 1], feed=("zones", len(st) - 1, 8)))
        rules = [("#apertura", "Apertura", ("ko", 1)), ("", "Clausura", ("ko", 3))]
        regular = [0, 2]
    elif cid in ("COL-1", "COL-2"):
        for t in ("Apertura", "Finalización"):
            st.append(_rr(f"{t} · regular phase", [clubs], 1))
            st[-1].zone_spec = ([8], ["cuadrangulares"])
            cu = PhaseStage(f"{t} · cuadrangulares", [4, 4], 2, advance=1, group_names=["Group A", "Group B"])
            cu.feed = ("snake", len(st) - 1)
            st.append(cu)
            st.append(_ko(f"{t} · final", 2, [2], feed=("winners", len(st) - 1)))
        rules = [("#apertura", "Apertura", ("ko", 2)), ("", "Finalización", ("ko", 5))]
        regular = [0, 3]
    elif cid == "PAR-1":
        st = [_rr("Apertura", [clubs], 2), _rr("Clausura", [clubs], 2)]
        rules = [("#apertura", "Apertura", ("table", 0)), ("", "Clausura", ("table", 1))]
        regular = [0, 1]
    elif cid == "PER-1":
        st = [_rr("Apertura", [clubs], 1), _rr("Clausura", [clubs], 1),
              _ko("Final", 2, [2], feed=("decider", "two", [("table", 0), ("table", 1)], [0, 1]))]
        rules = [("#apertura", "Apertura", ("table", 0)), ("#clausura", "Clausura", ("table", 1)),
                 ("", "", ("ko", 2))]
        regular = [0, 1]
    elif cid == "URU-1":
        inter = PhaseStage("Intermedio", [-(-n // 2), n // 2], 1, advance=1, group_names=["Serie A", "Serie B"])
        inter.feed = ("snake", 0)
        st = [_rr("Apertura", [clubs], 1), inter, _ko("Intermedio · final", 2, [1], feed=("winners", 1)),
              _rr("Clausura", [clubs], 1),
              _ko("Championship", 3, [1, 2], feed=("decider", "uru", [("table", 0), ("table", 3)], [0, 1, 3]),
                  labels=["Semi-final", "Final"])]
        rules = [("#apertura", "Apertura", ("table", 0)), ("#intermedio", "Intermedio", ("ko", 2)),
                 ("#clausura", "Clausura", ("table", 3)), ("", "", ("ko", 4))]
        regular = [0, 1, 3]
    else:
        raise ValueError(cid)
    comp = PhasedLeague(cid, name, country, clubs, st, "league")
    comp.title_rules = rules
    comp.rank = ("annual", regular)
    return comp


def serie_c(cid, name, country, clubs) -> Competition:
    """Série C: a single round robin; the top 8 in two groups of 4 (home and away), the top 2 of each promoted,
    the group winners in a two-legged final; the bottom 4 of the first phase go down."""
    first = _rr("First phase", [clubs], 1)
    first.zone_spec = ([8], ["second phase"])
    second = PhaseStage("Second phase", [4, 4], 2, advance=2, group_names=["Group B", "Group C"])
    second.feed = ("snake", 0)
    second.zone_spec = ([1, 2], ["final and promotion", "promotion"])
    final = _ko("Final", 2, [2], feed=("winners", 1))
    comp = PhasedLeague(cid, name, country, clubs, [first, second, final], "league")
    comp.title_rules = [("", "", ("ko", 2))]
    comp.rank = ("phases", [0, 1, 2])
    return comp


def primera_federacion(cid, name, country, clubs) -> Competition:
    """Primera Federación: two groups of 20 (home and away); the group winners go up, and 2nd-5th of each group
    play two promotion paths (2nd v 5th and 3rd v 4th of the other group; semi-final and final over two legs)."""
    n = len(clubs)
    groups = chunk_groups(clubs, (n + 1) // 2, pots=False)
    st = [_rr("Groups", groups, 2)]
    st[0].group_names = ["Group 1", "Group 2"]
    st[0].zone_spec = ([1, 5], ["promotion", "promotion play-offs"])
    if len(groups) == 2 and min(len(g) for g in groups) >= 5:
        st += [_ko("Promotion path A", 4, [2, 2], feed=("cross4", 0, 0)),
               _ko("Promotion path B", 4, [2, 2], feed=("cross4", 0, 1))]
    comp = PhasedLeague(cid, name, country, clubs, st, "league")
    comp.title_rules = [("", "", ("table", 0))]
    comp.rank = ("esp3", None)
    return comp


# ---------------------------------------------------------------- lower divisions played in regional groups (2026-12-25)
# Clubs of a division played by region go to its groups from north to south (Portugal's fourth: the clubs of the
# islands in the south). The first season uses the real groups of 2026-27 (data/fm/groups.json);
# later ones the clubs' latitudes (stadium.latitude), cut into groups of the same size.
REGIONS = {
    "ITA-3": ["Girone A", "Girone B", "Girone C"],
    "ENG-6": ["National League North", "National League South"],
    "POR-3": ["Série A", "Série B"],
    "POR-4": ["Série A", "Série B", "Série C", "Série D"],
}


def regional_groups(cid: str, clubs: list[str]) -> list[list[str]]:
    from . import stadium
    k, n = len(REGIONS[cid]), len(clubs)
    real = stadium.real_groups()
    got = [[c for c in clubs if real.get(c, (None, 0)) == (cid, i)] for i in range(k)]
    if cid != "POR-3" and sum(map(len, got)) == n and max(map(len, got)) - min(map(len, got)) <= 1:
        return got
    south = sorted(clubs, key=lambda c: (-stadium.latitude(c, cid), c))
    cuts = [i * n // k for i in range(k + 1)]
    seed = {c: i for i, c in enumerate(clubs)}
    return [sorted(south[a:b], key=seed.get) for a, b in zip(cuts, cuts[1:])]


def serie_c_italy(cid, name, country, clubs) -> Competition:
    """Serie C: three groups of 20 (home and away); the group winners go up, and the 2nd to 9th of each group play for
    the fourth place: 24 clubs, the eight best waiting in the round of 16, two legs from there on (really 28: the 10ths
    and the cup's winner too). Nobody goes down: Serie D is not in the game."""
    st = [_rr("Groups", regional_groups(cid, clubs), 2)]
    k = min(9, min(len(g) for g in st[0].groups) - 1)
    st[0].group_names = REGIONS[cid]
    st[0].zone_spec = ([1, k], ["promotion", "promotion play-offs"])
    ko = _ko("Promotion play-offs", 3 * (k - 1), [1, 2, 2, 2, 2], feed=("runners", 0, 2, k))
    comp = PhasedLeague(cid, name, country, clubs, st + [ko], "league")
    comp.title_rules = [("", "", ("overall", 0))]
    comp.rank = ("groups", [1])
    return comp


def national_league_ns(cid, name, country, clubs) -> Competition:
    """National League North and South: 24 clubs each, home and away; the champions go up, and in each the 2nd to
    7th play single matches at the better club (4 v 7 and 5 v 6, then 2nd and 3rd) for the other place."""
    st = [_rr("Groups", regional_groups(cid, clubs), 2)]
    st[0].group_names = REGIONS[cid]
    st[0].zone_spec = ([1, 7], ["promotion", "promotion play-offs"])
    for i, nm in enumerate(("North", "South")):
        st.append(_ko(f"{nm} play-offs", 6, [1, 1, 1], hosted_final=True, feed=("group", 0, i, 2, 7),
                      labels=["Eliminators", "Semi-finals", "Final"]))
    comp = PhasedLeague(cid, name, country, clubs, st, "league")
    comp.title_rules = [("", "", ("overall", 0))]
    comp.rank = ("groups", [1, 2])
    return comp


def liga_3_portugal(cid, name, country, clubs) -> Competition:
    """Liga 3 (2026-27): two series of ten, home and away; the top four of each in a promotion group of eight that
    starts from zero (the first two go up, the third meets the 16th of Liga 2); the other twelve in two groups of six for
    their place."""
    st = _rr("First phase", regional_groups(cid, clubs), 2)
    st.group_names = REGIONS[cid]
    st.zone_spec = ([4], ["promotion phase"])
    rest = len(clubs) - 8
    up = PhaseStage("Promotion phase", [8], 2, group_names=["Promotion phase"])
    up.feed = ("series", 0, 1, 4)
    up.zone_spec = ([2, 3], ["promotion", "promotion play-off"])
    down = PhaseStage("Relegation phase", [rest - rest // 2, rest // 2], 2, group_names=["Série 1", "Série 2"])
    down.feed = ("series", 0, 5, 99)
    comp = PhasedLeague(cid, name, country, clubs, [st, up, down], "league")
    comp.title_rules = [("", "", ("table", 1))]
    comp.rank = ("pools", [1, 2])
    return comp


def campeonato_de_portugal(cid, name, country, clubs) -> Competition:
    """Campeonato de Portugal (2026-27): four series of 14, home and away; the top two of each in two-legged
    quarter-finals whose four winners go up, then semi-finals and a final at a neutral ground for the title. Nobody goes
    down (the district leagues are not in the game)."""
    st = [_rr("First phase", regional_groups(cid, clubs), 2)]
    st[0].group_names = REGIONS[cid]
    st[0].zone_spec = ([2], ["promotion phase"])
    st.append(_ko("Promotion phase", 8, [2, 2, 1], feed=("zones", 0, 2), labels=["Quarter-finals", "Semi-finals", "Final"]))
    comp = PhasedLeague(cid, name, country, clubs, st, "league")
    comp.title_rules = [("", "", ("ko", 1))]
    comp.rank = ("phases", [0, 1])
    return comp


REGIONAL = {"ITA-3": serie_c_italy, "ENG-6": national_league_ns, "POR-3": liga_3_portugal, "POR-4": campeonato_de_portugal}


def usl_championship(cid, name, country, clubs, name_of) -> Competition:
    """USL Championship: Eastern and Western Conference (home and away inside the conference), the top 8 of each
    to single-match play-offs at the better club: conference quarter-finals, semi-finals, finals, and the final
    between the two conference champions at the club with more points."""
    confs = conference_split(cid, clubs, name_of)
    ra, rb = round_robin(confs[0], 2), round_robin(confs[1], 2)
    rounds = [(ra[i] if i < len(ra) else []) + (rb[i] if i < len(rb) else []) for i in range(max(len(ra), len(rb)))]
    season = ConferenceSeason("Regular season", confs, rounds, 8)
    season.group_names = list(CONFERENCES[cid]["names"])
    season.overall_label = "Players' Shield (overall)"
    season.zone_spec = ([8], ["play-offs"])
    k = min(8, min(len(c) for c in confs))
    po = ConferencePlayoffs("Play-offs", per_conf=k, wildcard=False)
    return ConferencesPlayoffs(cid, name, country, clubs, [season, po], "league")


# ---------------------------------------------------------------- state championships (2026 formats)
# First phase: ("single",) a single round robin; ("cross", g, rounds) g groups whose clubs meet only the other
# groups' clubs (rounds None: all of them); ("groups", g, legs) g groups each playing its own round robin.
# Knockout: (feed, legs of each round, final at the better club's ground). Feeds as in PhasedLeague; ("top", k)
# is the first phase's places 1..k (a knockout of 6 gives 1st and 2nd a bye, 3 v 6 and 4 v 5 play; of 7, the 1st).
# Sources: the federations' 2026 regulations as reported by Terra/Esporte News Mundo, Lance, O Povo, FGF, FMF,
# FNF (January-March 2026). Clubs counts differ in this world: the formats adapt (groups of near-equal size).
STATE_FORMATS = {
    "AC": (("single",), ("top", 4), [2, 1], True),
    "AL": (("single",), ("top", 4), [2, 2], False),
    "AP": (("single",), ("top", 4), [2, 1], True),
    "AM": (("groups", 2, 2), ("zones", 3), [1, 2, 2], False),     # leaders to the semis; 2nd v 3rd of the other
    "BA": (("single",), ("top", 4), [1, 1], True),
    "CE": (("groups", 2, 1), ("pairs2",), [2, 2], False),        # then the top 3 of each group meet across
    "DF": (("single",), ("top", 4), [2, 1], True),
    "ES": (("single",), ("top", 8), [1, 2, 2], False),
    "GO": (("cross", 3, None), ("top", 8), [2, 2, 2], False),
    "MA": (("single",), ("top", 4), [2, 2], False),
    "MT": (("single",), ("top", 6), [1, 2, 2], False),
    "MS": (("single",), ("top", 6), [1, 2, 2], False),
    "MG": (("cross", 3, None), ("leaders_plus", 1), [2, 1], True),
    "PA": (("cross", 2, None), ("zones", 4), [1, 1, 2], False),
    "PB": (("single",), ("top", 4), [2, 2], False),
    "PR": (("cross", 2, None), ("zones", 4), [1, 2, 2], False),
    "PE": (("single",), ("top", 6), [1, 2, 2], False),
    "PI": (("single",), ("top", 4), [2, 2], False),
    "RJ": (("cross", 2, None), ("zones", 4), [1, 2, 1], True),   # Taça Guanabara: the best first-phase record
    "RN": (("single",), ("top", 6), [2, 2, 2], False),
    "RS": (("cross", 2, None), ("zones", 4), [1, 2, 2], False),
    "RO": (("single",), ("top", 4), [2, 2], False),
    "RR": (("single",), ("top", 4), [1, 1], True),
    "SC": (("cross", 2, None), ("zones", 4), [1, 2, 2], False),
    "SP": (("cross", 4, 8), ("zones", 2), [1, 1, 2], False),
    "SE": (("single",), ("top", 7), [1, 2, 2], False),
    "TO": (("single",), ("top", 4), [2, 2], False),
}
GROUP_LETTERS = "ABCDEFGH"


def state_championship(cid, name, country, clubs, rng) -> Competition:
    uf = cid.split("-")[1]
    first, ko_feed, legs, hosted = STATE_FORMATS[uf]
    n = len(clubs)
    if first[0] == "single":
        st0 = _rr("First phase", [clubs], 1)
        qual = None
    else:
        g = first[1]
        groups = chunk_groups(clubs, -(-n // g), pots=True)
        if len(groups) != g or min(len(x) for x in groups) < 3:
            raise ValueError("too few clubs for the groups")
        names = [f"Grupo {GROUP_LETTERS[i]}" for i in range(g)]
        if first[0] == "cross":
            rounds = first[2] if first[2] and first[2] <= n - max(len(x) for x in groups) else None
            st0 = ConferenceSeason("First phase", groups, cross_schedule(groups, rounds, rng), 0)
            st0.overall_label = "Classificação geral"
        else:
            st0 = _rr("First phase", groups, first[2])
        st0.feed = None
        st0.group_names = names
    stages = [st0]
    if uf == "CE":                               # Ceará: the top 3 of each group, crossed, then semi-finals
        second = PhaseStage("Second phase", [3, 3], 1, group_names=["Grupo C", "Grupo D"])
        second.cross = True
        second.feed = ("snake", 0)
        st0.zone_spec = ([3], ["second phase"])
        stages.append(second)
        feed = ("pairs2", 1)
        k = 4
    elif ko_feed[0] == "top":
        k = ko_feed[1]
        feed = ("places", 0, 1, k)
        st0.zone_spec = ([k], ["knockout"]) if k not in (6, 7) else \
            ([k - 4 if k == 6 else 1, k], ["semi-finals", "quarter-finals"])
    elif ko_feed[0] == "zones":
        k = ko_feed[1] * len(st0.groups)
        feed = ("zones", 0, ko_feed[1])
        st0.zone_spec = ([ko_feed[1]], ["knockout"]) if uf != "AM" else ([1, 3], ["semi-finals", "play-offs"])
    elif ko_feed[0] == "leaders_plus":
        k = len(st0.groups) + ko_feed[1]
        feed = ("leaders_plus", 0, ko_feed[1])
        st0.zone_spec = ([1], ["semi-finals (with the best runner-up)"])
    else:
        raise ValueError(ko_feed)
    if k > n:
        raise ValueError("knockout larger than the championship")
    ko = _ko("Knockout", k, legs, hosted_final=hosted, feed=feed)
    if len(legs) != ko.n_rounds:
        raise ValueError("legs do not match the knockout")
    stages.append(ko)
    comp = PhasedLeague(cid, name, country, clubs, stages, "state")
    comp.title_rules = [("", "", ("ko", len(stages) - 1))]
    if uf == "RJ":
        comp.title_rules = [("#tg", "Taça Guanabara", ("overall", 0))] + comp.title_rules
    comp.rank = ("phases", list(range(len(stages))))
    return comp


def league_phase(cid, name, country, clubs, spec, rng, country_of=None) -> Optional[Competition]:
    """UEFA-style league phase (one table, or one per region), then a knockout: with 36 clubs and 24 going on,
    the top 8 wait in the round of 16 while 9th-24th play a two-legged play-off (KnockoutStage's preliminary
    round). None when the clubs do not fit the format (the caller falls back to groups)."""
    games, pots = spec["games"], spec["pots"]
    regions = spec.get("regions")
    if regions and country_of:
        groups = [[c for c in clubs if country_of.get(c) in cs] for cs in regions.values()]
        names = list(regions)
    else:
        groups, names = [list(clubs)], [""]
    for grp in groups:
        if len(grp) % 2 or len(grp) % pots or len(grp) // pots * pots < games + 1 or len(grp) <= games:
            return None
    advance = spec.get("advance", 24 if len(groups) == 1 and len(groups[0]) >= 32 else len(groups[0]) // 2)
    phase = LeaguePhaseStage("League phase" if len(groups) == 1 else "League stage", groups, games, pots,
                             advance, rng)
    phase.group_names = names
    ko = KnockoutStage("Knockout", advance * len(groups), legs=2, final_legs=1)
    if spec.get("knockout_legs"):
        ko.legs_by_round = spec["knockout_legs"]
    return Competition(cid, name, country, clubs, [phase, ko], "continental")


# ---------------------------------------------------------------- Greenland and Madagascar (2026-12-27)
def summer_championship(cid, name, country, clubs) -> Competition:
    """The Greenlandic championship: a short summer tournament. Two groups, everyone in the group once; the top two of each to the
    semi-finals; one match, neutral final."""
    st = _rr("Group phase", chunk_groups(clubs, (len(clubs) + 1) // 2, pots=True), 1)
    st.group_names = ["Group A", "Group B"]
    st.zone_spec = ([2], ["semi-finals"])
    ko = _ko("Knockout", 4, [1, 1], feed=("zones", 0, 2), labels=["Semi-finals", "Final"])
    comp = PhasedLeague(cid, name, country, clubs, [st, ko], "league")
    comp.title_rules = [("", "", ("ko", 1))]
    comp.rank = ("phases", [0, 1])
    return comp


def malagasy_league(cid, name, country, clubs) -> Competition:
    """The Malagasy Pro League of 2026-27, in outline: groups (home and away), a second phase of the eight best in one pool (one
    match each), and the Poule des As: the top four, one match each, for the title."""
    k = 4 if len(clubs) >= 20 else 2
    st = _rr("Group phase", chunk_groups(clubs, -(-len(clubs) // k), pots=True), 2)
    st.group_names = [f"Group {chr(65 + i)}" for i in range(k)]
    st.zone_spec = ([8 // k], ["second phase"])
    second = PhaseStage("Second phase", [8], 1)
    second.feed = ("series", 0, 1, 8 // k)
    second.zone_spec = ([4], ["Poule des As"])
    last = PhaseStage("Poule des As", [4], 1)
    last.feed = ("split", 1)
    comp = PhasedLeague(cid, name, country, clubs, [st, second, last], "league")
    comp.title_rules = [("", "", ("table", 2))]
    comp.rank = ("phases", [0, 1, 2])
    return comp


# ---------------------------------------------------------------- the optional play-off mode (fm/leaguemodes.py)
def playoff_groups(cid: str, clubs: list[str], state_of=None, name_of=None) -> list[list[str]]:
    """Two groups of equal strength; by conference in the USA; the divisions of more than 36 clubs in four or eight, by region."""
    n = len(clubs)
    if cid in CONFERENCES and name_of is not None:
        return conference_split(cid, clubs, name_of)
    k = 2 if n <= 36 else 4 if n <= 56 else 8
    if cid in ("BRA-D", "BRA-E") and k > 2:
        order = sorted(clubs, key=lambda c: ((state_of or {}).get(c) or "", clubs.index(c)))
    elif cid in REGIONS:
        from . import stadium
        order = sorted(clubs, key=lambda c: (-stadium.latitude(c, cid), c))
    else:
        return chunk_groups(clubs, -(-n // k), pots=True)
    cuts = [i * n // k for i in range(k + 1)]
    seed = {c: i for i, c in enumerate(clubs)}
    return [sorted(order[a:b], key=seed.get) for a, b in zip(cuts, cuts[1:])]


def playoff_league(cid, name, country, clubs, state_of=None, name_of=None) -> Competition:
    """The Brasileirão until 2002, for every league: groups (home and away against everyone in the group; twice so in
    groups of nine or fewer, for a season of ordinary length), then the round of 16 (20 clubs or more), the quarter-finals (12 or
    more) or the semi-finals, all over two legs with the second at the better-placed club. The champion wins the final;
    the last of the groups go down."""
    n = len(clubs)
    groups = playoff_groups(cid, clubs, state_of, name_of)
    k = len(groups)
    field_ = 16 if n >= 20 else 8 if n >= 12 else 4
    adv = field_ // k
    if min(len(g) for g in groups) <= adv or n < 6:
        raise ValueError("too few clubs for play-offs")
    st = _rr("Group phase", groups, 4 if k == 2 and max(len(g) for g in groups) <= 9 else 2)
    st.group_names = list(CONFERENCES[cid]["names"]) if cid in CONFERENCES and k == 2 and name_of is not None else \
        [f"Group {chr(65 + i)}" for i in range(k)]
    st.zone_spec = ([adv], ["play-offs"])
    labels = ["Round of 16", "Quarter-finals", "Semi-finals", "Final"][{16: 0, 8: 1, 4: 2}[field_]:]
    ko = _ko("Play-offs", field_, [2] * len(labels), feed=("zones", 0, adv), labels=labels)
    comp = PhasedLeague(cid, name, country, clubs, [st, ko], "league")
    comp.title_rules = [("", "", ("ko", 1))]
    comp.rank = ("phases", [0, 1])
    return comp


def build(cid: str, name: str, country: str, clubs: list[str], kind: str, rng: random.Random,
          state_of: Optional[dict] = None, country_of: Optional[dict] = None, name_of=None, playoffs: bool = False) -> Competition:
    """clubs are seeded best-first. name_of(club id) -> club name (needed by formats that place clubs by name).
    playoffs: the optional play-off mode, for the leagues."""
    n = len(clubs)
    if kind == "pool" or n < 2:
        return Competition(cid, name, country, clubs, [], "pool")
    if kind == "league":
        try:
            if playoffs and n >= 6 and cid != "GRL-1":        # (Greenland already plays that way, in a month)
                return playoff_league(cid, name, country, clubs, state_of, name_of)
        except (ValueError, RuntimeError):
            pass
        try:
            if cid in FINALS and n > FINALS[cid][1]:
                return table_and_finals(cid, name, country, clubs)
            if cid in TWO_FINALS and n > TWO_FINALS[cid][1]:
                return two_tournaments(cid, name, country, clubs)
            if cid == "USA-2" and name_of is not None:
                return usl_championship(cid, name, country, clubs, name_of)
            if cid in CONFERENCES and name_of is not None:
                return conferences_playoffs(cid, name, country, clubs, rng, name_of)
            if cid in PROMOTION_PLAYOFFS and n > PROMOTION_PLAYOFFS[cid][1]:
                return promotion_playoffs(cid, name, country, clubs, name_of)
            if cid in SPLITS and n >= 12:
                return split_league(cid, name, country, clubs)
            if cid == "AUS-1" and n >= 8:
                return finals_series(cid, name, country, clubs)
            if cid in TOURNAMENTS and n >= 10:
                return tournaments(cid, name, country, clubs, rng)
            if (cid == "BRA-C" or cid == "BRA-D" and n <= 24) and n >= 10:
                return serie_c(cid, name, country, clubs)
            if cid == "GRL-1" and n >= 6:
                return summer_championship(cid, name, country, clubs)
            if cid == "MAD-1" and n >= 10:
                return malagasy_league(cid, name, country, clubs)
            if cid == "ESP-3":
                return primera_federacion(cid, name, country, clubs)
            if cid in REGIONAL and n >= 16:
                return REGIONAL[cid](cid, name, country, clubs)
        except (ValueError, RuntimeError):
            pass                             # clubs that do not fit the format: a plain league
        if cid in ZONES_FINAL_REDUCIDO:
            return zones_final_reducido(cid, name, country, clubs)
        if cid in ("BRA-D", "BRA-E"):
            by_state = sorted(clubs, key=lambda c: ((state_of or {}).get(c) or "", clubs.index(c)))
            groups = chunk_groups(by_state, 8, pots=False)
            adv = 2
            ko = KnockoutStage("Knockout", adv * len(groups), legs=2, final_legs=2)
            return Competition(cid, name, country, clubs, [RoundRobinStage("Groups", groups, 2, adv), ko], kind)
        return Competition(cid, name, country, clubs, [RoundRobinStage("League", [clubs], LEAGUE_LEGS.get(cid, 2))], kind)
    if kind == "state":
        p = cid.split("-")
        if len(p) == 3 and p[2] == "1" and p[1] in STATE_FORMATS:
            try:
                return state_championship(cid, name, country, clubs, rng)
            except (ValueError, RuntimeError):
                pass                         # clubs that do not fit: the generic format below
        if n <= 12:
            groups, legs = [clubs], 1
        else:
            groups = chunk_groups(clubs, 8, pots=True)
            legs = 2 if max(len(g) for g in groups) <= 6 else 1
        target = 8 if n >= 10 else 4
        if n < 4:
            return Competition(cid, name, country, clubs, [RoundRobinStage("League", [clubs], 2)], kind)
        adv = max(1, -(-target // len(groups)))
        qualified = min(n, adv * len(groups))
        stages = [RoundRobinStage("First phase", groups, legs, adv), KnockoutStage("Knockout", qualified, 2, 2)]
        return Competition(cid, name, country, clubs, stages, kind)
    if kind == "cup":
        ko = KnockoutStage("Knockout", n, legs=2, final_legs=2)
        return Competition(cid, name, country, clubs, [ko], kind)
    if kind == "continental":
        f = CONTINENTAL_FORMAT
        spec = CONTINENTAL.get(cid, {})
        if spec.get("format") == "knockout":
            ko = KnockoutStage("Knockout", n, legs=2, final_legs=1)
            ko.drawn = True
            return Competition(cid, name, country, clubs, [ko], kind)
        if spec.get("format") == "league":
            comp = league_phase(cid, name, country, clubs, spec, rng, country_of)
            if comp is not None:
                return comp
        groups = chunk_groups(clubs, f["group_size"], pots=True)
        adv = f["advance"]
        stages = [RoundRobinStage("Group stage", groups, spec.get("legs", f["legs"]), adv),
                  KnockoutStage("Knockout", adv * len(groups), legs=2, final_legs=f["final_legs"])]
        stages[1].drawn = True                   # group winners drawn against runners-up, as the Libertadores does
        return Competition(cid, name, country, clubs, stages, kind)
    raise ValueError(kind)
