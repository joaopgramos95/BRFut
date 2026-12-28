"""Market values and wages that depend on where a player plays, and the clubs' wage payments.

The same overall is not worth the same everywhere: a player's market value and the wage he can ask are

    value = VALUE_AT_70[league] * 10 ** (VALUE_SLOPE * (overall - 70)) * age * potential * renown * morale
    wage  = WAGE_AT_70[league]  * 10 ** (WAGE_SLOPE  * (overall - 70)) * age * renown * morale

VALUE_AT_70 and WAGE_AT_70 are a league's price of a 70-rated player. They were fitted on a 2036 save so that each
league's average value and average wage per player match these figures (EUR, per player):

  researched (searches of December 2026; every figure is an estimate by its source):
    values: CIES average squad value per club / 28 players: Premier League 17M, LaLiga 10M, Bundesliga 10M,
            Serie A 9.9M, Ligue 1 6.2M; league totals (Sportingpedia, Feb 2025): Brasileirão 3.0M,
            Liga Portugal 3.2M, MLS 1.5M, Argentina 1.15M
    wages:  Premier League 3.3M a year, LaLiga 2.3M, Serie A 2.1M, Bundesliga 1.9M, Ligue 1 1.4M,
            Saudi Pro League 2.5M (median far below the 6M average), Brasileirão 0.7M (ESPN R$ 3.0M a year,
            Salary Sport's average 0.86M), MLS 0.6M, Liga Portugal 0.43M, Eredivisie 0.41M
  estimated (no source found): second and lower divisions, the other leagues of the world.

Fitted on averages, the curve's slope decides how much of a league's price comes from its better players and how
much from the league itself. With the old curve (x10 every 10 points) Brazil came out dearer per overall than
England; at 0.065 (values) and 0.055 (wages, the spread of real payrolls: a Premier League star earns about 7
times the average) the order is the familiar one. Estimated levels are capped at the big-four level
(VALUE_CAP, WAGE_CAP) so that leagues whose players carry model ratings do not come out absurd.
"""
from __future__ import annotations

import hashlib
import math

from . import ratings, women

VALUE_SLOPE = 0.065
WAGE_SLOPE = 0.055

# fitted (fm/economy.py docstring); EUR for a 70-rated player in his prime
VALUE_AT_70 = {
    "ITA-1": 6.52e6, "GER-1": 6.08e6, "ENG-1": 5.46e6, "ESP-1": 4.70e6, "KSA-1": 4.46e6, "TUR-1": 4.18e6,
    "FRA-1": 4.13e6, "BRA-A": 3.96e6, "USA-1": 3.12e6, "ENG-2": 3.06e6, "MEX-1": 3.06e6, "BEL-1": 2.94e6,
    "NED-1": 2.83e6, "RSA-1": 2.11e6, "JPN-1": 2.10e6, "GER-2": 1.96e6, "SUI-1": 1.95e6, "SCO-1": 1.89e6,
    "POR-1": 1.88e6, "COL-1": 1.86e6, "ARG-1": 1.73e6, "BRA-B": 1.39e6, "ESP-2": 1.32e6, "ITA-2": 1.27e6,
    "KSA-2": 1.23e6, "AUS-1": 1.22e6, "CHI-1": 1.18e6, "FRA-2": 1.14e6, "PER-1": 1.12e6, "URU-1": 1.04e6,
    "BOL-1": 0.95e6, "BRA-C": 0.93e6, "PAR-1": 0.93e6, "ENG-3": 0.89e6, "USA-2": 0.78e6, "GER-3": 0.71e6,
    "BRA-D": 0.66e6, "BRA-E": 0.50e6, "ENG-4": 0.64e6, "VEN-1": 0.63e6, "ARG-2": 0.55e6, "ENG-5": 0.44e6, "ESP-3": 0.38e6,
    "POR-2": 0.36e6, "RUS-1": 4.70e6, "CHN-1": 3.69e6,
    # leagues added 2026-12-25: estimates, from their countries' first divisions and leagues of the same standing
    "CHI-2": 0.55e6, "COL-2": 0.60e6, "NED-2": 1.00e6, "TUR-2": 1.30e6, "ITA-3": 0.55e6, "FRA-3": 0.55e6, "ENG-6": 0.32e6,
    "POR-3": 0.28e6, "POR-4": 0.18e6, "SRB-1": 1.50e6, "HUN-1": 1.60e6, "FIN-1": 0.90e6, "ISL-1": 0.70e6, "ISL-2": 0.30e6, "FRO-1": 0.35e6, "MAD-1": 0.15e6, "GRL-1": 0.05e6, "ISR-1": 1.50e6,
    "QAT-1": 2.00e6, "UAE-1": 2.00e6,
    # women (fm/women.py): estimates; the record fees of 2025 were about 1.5M for players EA rates near 90
    "W-ENG-1": 52e3, "W-USA-1": 50e3, "W-ESP-1": 42e3, "W-GER-1": 40e3, "W-FRA-1": 40e3, "W-ITA-1": 32e3,
    "W-MEX-1": 30e3, "W-ENG-2": 28e3, "W-JPN-1": 26e3, "W-SWE-1": 26e3, "W-NED-1": 26e3, "W-BRA-1": 28e3,
    "W-AUS-1": 24e3, "W-NOR-1": 20e3, "W-ARG-1": 16e3,
}
WAGE_AT_70 = {
    "KSA-1": 4.47e6, "ITA-1": 1.30e6, "TUR-1": 1.29e6, "GER-1": 1.13e6, "ESP-1": 1.13e6, "ENG-1": 1.12e6,
    "MEX-1": 1.06e6, "KSA-2": 1.02e6, "USA-1": 0.95e6, "FRA-1": 0.90e6, "BRA-A": 0.83e6, "ENG-2": 0.68e6,
    "JPN-1": 0.64e6, "SUI-1": 0.63e6, "BEL-1": 0.56e6, "GER-2": 0.52e6, "SCO-1": 0.48e6, "NED-1": 0.40e6,
    "AUS-1": 0.37e6, "BRA-B": 0.32e6, "ARG-1": 0.32e6, "RSA-1": 0.32e6, "ESP-2": 0.30e6, "ITA-2": 0.26e6,
    "POR-1": 0.26e6, "BRA-C": 0.25e6, "CHI-1": 0.23e6, "ENG-5": 0.21e6, "FRA-2": 0.21e6, "ENG-3": 0.21e6,
    "COL-1": 0.21e6, "GER-3": 0.20e6, "USA-2": 0.20e6, "BRA-D": 0.19e6, "BRA-E": 0.15e6, "PER-1": 0.18e6, "ENG-4": 0.18e6,
    "BOL-1": 0.18e6, "PAR-1": 0.12e6, "URU-1": 0.10e6, "VEN-1": 0.08e6, "ARG-2": 0.08e6, "ESP-3": 0.07e6,
    "POR-2": 0.05e6, "RUS-1": 1.13e6, "CHN-1": 1.13e6,
    "CHI-2": 0.10e6, "COL-2": 0.08e6, "NED-2": 0.15e6, "TUR-2": 0.40e6, "ITA-3": 0.12e6, "FRA-3": 0.09e6, "ENG-6": 0.12e6,
    "POR-3": 0.04e6, "POR-4": 0.03e6, "SRB-1": 0.20e6, "HUN-1": 0.32e6, "FIN-1": 0.12e6, "ISL-1": 0.09e6, "ISL-2": 0.03e6, "FRO-1": 0.05e6, "MAD-1": 0.01e6, "GRL-1": 0.004e6, "ISR-1": 0.35e6,
    "QAT-1": 1.20e6, "UAE-1": 1.00e6,
    "W-USA-1": 42e3, "W-ENG-1": 36e3, "W-ESP-1": 20e3, "W-GER-1": 20e3, "W-FRA-1": 20e3, "W-ITA-1": 18e3,
    "W-ENG-2": 17e3, "W-MEX-1": 17e3, "W-JPN-1": 18e3, "W-SWE-1": 15e3, "W-NED-1": 15e3, "W-BRA-1": 15e3,
    "W-AUS-1": 16e3, "W-NOR-1": 13e3, "W-ARG-1": 6e3,
}
W_DEFAULT_LEVEL = (18e3, 8e3)            # a women's club outside these leagues
# clubs outside these leagues (Brazilian state-league clubs, clubs of countries with no league in the game)
STATE_FACTOR = 0.7                       # a Brazilian state league: Série D prices, a little lower
COUNTRY_LEVEL = {                        # (value, wage) at 70; estimates
    "Qatar": (2.0e6, 1.2e6), "United Arab Emirates": (2.0e6, 1.0e6), "Egypt": (1.0e6, 0.15e6),
    "Morocco": (1.2e6, 0.15e6), "Tunisia": (0.8e6, 0.1e6), "South Korea": (1.5e6, 0.4e6), "Iran": (0.8e6, 0.25e6),
    "India": (0.6e6, 0.15e6), "Ecuador": (1.5e6, 0.2e6),
}
EUROPE_DEFAULT = (2.2e6, 0.35e6)
DEFAULT_LEVEL = (1.2e6, 0.2e6)
EUROPE = {"Austria", "Croatia", "Czech Republic", "Czechia", "Denmark", "Finland", "Greece", "Hungary", "Norway", "Poland",
          "Serbia", "Slovakia", "Slovenia", "Sweden", "Ukraine", "Wales", "Ireland", "Romania", "Bulgaria",
          "Cyprus", "Israel", "Iceland", "Faroe Islands"}

# morale (fm/morale.py), as factors on value and wage
MORALE_VALUE = (0.06, 0.09)              # log10 effect of the team's and the player's morale at their extremes
MORALE_WAGE = (0.03, 0.05)


def _h(key: str) -> float:
    return int(hashlib.sha1(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


# ---------------------------------------------------------------------------------------------- price levels
def league_map(g) -> dict:
    """club id -> main league id (league before state league, lower tier first), built once per day."""
    cache = getattr(g, "_league_map", None)
    if cache and cache[0] == (g.date, len(g.comps)):
        return cache[1]
    out: dict = {}
    for cid, comp in g.comps.items():
        if comp.kind not in ("league", "state"):
            continue
        info = g.w.comps.get(cid)
        tier = (0 if comp.kind == "league" else 10) + (info.tier if info and info.tier else 5)
        for c in comp.clubs:
            if c not in out or tier < out[c][0]:
                out[c] = (tier, cid)
    m = {c: v[1] for c, v in out.items()}
    g._league_map = ((g.date, len(g.comps)), m)
    return m


def level(g, club_id) -> tuple[float, float]:
    """(value, wage) of a 70-rated player at this club."""
    c = g.w.clubs.get(club_id) if club_id else None
    if c is None:
        return DEFAULT_LEVEL
    lid = league_map(g).get(club_id)
    if lid in VALUE_AT_70:
        return VALUE_AT_70[lid], WAGE_AT_70[lid]
    if women.women(g):
        return W_DEFAULT_LEVEL
    if c.country == "Brazil":
        return VALUE_AT_70["BRA-D"] * STATE_FACTOR, WAGE_AT_70["BRA-D"] * STATE_FACTOR
    if c.country in COUNTRY_LEVEL:
        return COUNTRY_LEVEL[c.country]
    if c.country in EUROPE:
        return EUROPE_DEFAULT
    return DEFAULT_LEVEL


def _age_value(age) -> float:
    if not age:
        return 1.0
    if age <= 21:
        return 1.5
    return max(0.15, 1.0 - 0.12 * (age - 29)) if age >= 30 else 1.0


def _age_wage(age) -> float:
    if not age:
        return 1.0
    if age <= 20:
        return 0.6
    if age <= 23:
        return 0.85
    return max(0.5, 1 - 0.08 * (age - 30)) if age >= 31 else 1.0


def _morale(g, p, weights) -> float:
    from . import morale
    team = morale.team(g, p.club_id) if p.club_id else 50.0
    tm, pm = (team - 50.0) / 50.0, (morale.player(p) - 50.0) / 50.0
    return 10 ** (weights[0] * tm + weights[1] * pm)


def market_value(g, p) -> float:
    v70, _ = level(g, p.club_id)
    v = v70 * 10 ** (VALUE_SLOPE * (p.rating - 70.0)) * _age_value(p.age)
    if p.age and p.age <= 23 and p.potential and p.potential > p.rating:
        v *= 10 ** (0.02 * min(15.0, p.potential - p.rating))       # room to grow
    v *= (1 + (p.renown or 0) / 250) * _morale(g, p, MORALE_VALUE)
    v *= 0.85 + 0.35 * _h(p.id + "|val")                           # the market's own view of him
    return round(max(1000.0, v), -3)


def market_wage(g, p, club_id=None) -> float:
    """The yearly wage he would ask at club_id (default: his own club)."""
    _, w70 = level(g, club_id or p.club_id)
    w = w70 * 10 ** (WAGE_SLOPE * (p.rating - 70.0)) * _age_wage(p.age)
    w *= (1 + (p.renown or 0) / 250) * _morale(g, p, MORALE_WAGE)
    return max(ratings.WAGE_FLOOR, round(w, -2 if w < 1e5 else -3))


def refresh_values(g):
    """Everyone's market value, now (monthly, and after the season's changes)."""
    for p in g.w.players.values():
        if not p.retired:
            p.value_eur = market_value(g, p)


# ---------------------------------------------------------------------------------------------- club money
def operating_cost(club, receipts):
    """Small clubs keep 80% of recurring commercial income. No charge on gates, awards or sales of players."""
    from . import fans
    if receipts <= 0 or club.id.startswith("NAT:") or fans.of(club)["size"] > 1.0:
        return 0.0
    return receipts * 0.20


def pay_wages(g):
    """Monthly: every club pays a twelfth of its wage bill (national teams do not)."""
    from . import transfers
    for c in g.w.clubs.values():
        if not c.id.startswith("NAT:"):
            c.money -= transfers.wage_bill(g, c.id) / 12.0


def season_end(g):
    """Money AI clubs would have spent on staff, grounds and debts (transfers among themselves are in
    fm/aimarket.py) leaves the club: 60% of what lies above one year of wages. A club deep in debt is rescued (new
    investors, a sold training ground) to minus one year of wages."""
    from . import transfers
    for c in g.w.clubs.values():
        if c.id.startswith("NAT:") or c.id == g.user:
            continue
        bill = transfers.wage_bill(g, c.id)
        if c.money > bill:
            c.money -= 0.6 * (c.money - bill)
        elif c.money < -bill:
            c.money = -bill
        c.money = round(c.money, -3)


VERSION = 1


def migrate(g):
    """Once per save: wages and values by league, and balances brought down to a year of the new wages."""
    if getattr(g, "economy_version", 0) >= VERSION or not g.w.players:
        return
    from . import transfers
    for p in g.w.players.values():
        if p.retired:
            continue
        if p.club_id:
            p.wage = max(ratings.WAGE_FLOOR, round(market_wage(g, p) * (0.85 + 0.3 * _h(p.id + "|wage")), -2))
    refresh_values(g)
    lines = []
    for c in g.w.clubs.values():
        if c.id.startswith("NAT:"):
            continue
        bill = transfers.wage_bill(g, c.id)
        cap = max(bill, 2e5 * women.scale(g))
        if c.money > cap:
            if c.id == g.user:
                lines.append(f"{g.date}: The club's accounts are put straight: wages now follow the league "
                             f"(a year of wages: €{bill:,.0f}); the balance goes from €{c.money:,.0f} to €{cap:,.0f}.")
            c.money = round(cap, -3)
    g.news.extend(lines)
    g.economy_version = VERSION
