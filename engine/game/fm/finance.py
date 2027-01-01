"""Club money: gate receipts, wages, TV money and prizes. Amounts in EUR; deliberately simple."""
from __future__ import annotations

from . import ratings
from . import women as W

# yearly TV/central money by competition (first matching prefix wins)
TV_MONEY = [("ENG-1", 120e6), ("ESP-1", 60e6), ("GER-1", 55e6), ("ITA-1", 50e6), ("FRA-1", 30e6),
            ("BRA-A", 25e6), ("ENG-2", 10e6), ("BRA-B", 4e6), ("BRA-C", 1.2e6), ("BRA-D", 0.3e6), ("BRA-E", 0.15e6), ("ISL-1", 0.4e6), ("ISL-2", 0.1e6),
            ("FRO-1", 0.25e6), ("MAD-1", 0.05e6), ("GRL-1", 0.01e6)]
TV_DEFAULT_TIER = {1: 8e6, 2: 2e6, 3: 0.8e6, 4: 0.4e6, 5: 0.2e6, 6: 0.1e6}
STATE_TV = {1: 60e3, 2: 12e3}          # Brazilian state leagues: BRA-UF-n
# what a winner takes in all (paid round by round: fm/prizes.py)
PRIZES = {"BRA-A": 10e6, "BRA-CUP": 15e6, "LIBERTADORES": 20e6, "SUDAMERICANA": 6e6, "CHAMPIONS": 80e6,
          "ENG-1": 20e6, "ESP-1": 15e6, "GER-1": 15e6, "ITA-1": 15e6, "EUROPA": 25e6, "CONFERENCE": 10e6,
          "CONCACAF": 6e6, "AFC": 10e6, "CAF": 4e6, "CLUBWC": 40e6, "INTERCONTINENTAL": 5e6,
          "SUPERCUP-UEFA": 4e6, "RECOPA": 2e6}
W_PRIZES = {"W-CHAMPIONS": 2e6, "W-EUROPACUP": 0.4e6, "W-LIBERTADORES": 1.8e6, "W-CONCACAF": 0.5e6, "W-AFC": 0.9e6,
            "CLUBWC": 2e6, "INTERCONTINENTAL": 2e6, "W-USA-1": 0.3e6, "W-ENG-1": 0.6e6, "W-ESP-1": 0.2e6,
            "W-GER-1": 0.2e6, "W-FRA-1": 0.2e6, "W-BRA-1": 0.35e6}      # estimates
TICKET_PRICE = {"Brazil": 15.0, "England": 60.0, "Spain": 45.0, "Germany": 35.0, "Italy": 35.0, "France": 30.0}


def wage_bill(game, club_id: str) -> float:
    from . import transfers
    return transfers.wage_bill(game, club_id)


def central_money(cid: str, info) -> float:
    """What a league club gets a year from its league (a women's one also from the men's club behind it)."""
    from .women import CENTRAL
    if cid in CENTRAL:
        return CENTRAL[cid]
    amount = next((v for k, v in TV_MONEY if cid == k), None)
    if amount is None:
        amount = TV_DEFAULT_TIER.get(info.tier if info and info.tier else 3, 0.3e6)
    return amount


def season_start(game):
    for cid, comp in game.comps.items():
        if cid.startswith("BRA-") and cid.count("-") == 2 and cid.split("-")[2].isdigit():
            for c in comp.clubs:
                game.w.clubs[c].money += STATE_TV.get(int(cid.split("-")[2]), 0.0)
            continue
        if comp.kind != "league":
            continue
        info = game.w.comps.get(cid)
        amount = central_money(cid, info)
        for c in comp.clubs:
            game.w.clubs[c].money += amount


def monthly(game):
    """Every club pays one twelfth of its yearly wage bill (fm/economy.py); the AI clubs in debt look for one more
    sponsor (fm/commercial.py, ai_in_debt)."""
    from . import commercial, economy
    economy.pay_wages(game)
    commercial.ai_in_debt(game)


def attendance(game, comp, f) -> int:
    from . import stadium
    return stadium.attendance(game, comp, f)


def capacity(game, f) -> int:
    from . import stadium
    return stadium.capacity(game, f)


NEUTRAL_SHARE = 0.25          # at a neutral venue (a final) the organisers keep the gate; each finalist gets this share


def matchday(game, comp, f, neutral: bool = False):
    from . import stadium
    if f.comp == "X-INICIO":
        # One ticket for the festival. Split gate receipts equally, once.
        if not getattr(comp, "paid_gate", False):
            host = game.w.clubs[comp.host]
            crowd = min(stadium.capacity_of(host), stadium.neutral_crowd(game, comp, f))
            share = crowd * stadium.price_of(game, comp.host) / len(comp.clubs)
            for cid in comp.clubs:
                game.w.clubs[cid].money += share
            comp.paid_gate = True
        return
    if neutral:
        stadium.neutral_match(game, comp, f, stadium.neutral_crowd(game, comp, f), NEUTRAL_SHARE)
        return
    stadium.after_home_match(game, comp, f, attendance(game, comp, f))
    stadium.away_result_mood(game, f)

