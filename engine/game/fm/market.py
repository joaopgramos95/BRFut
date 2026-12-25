"""Transfers between existing clubs (there are no free agents or generated players: every player is real)."""
from __future__ import annotations

from datetime import date

# Each country has its own two windows, as in 2026: Brazil (CBF) 5 Jan-3 Mar and 20 Jul-11 Sep, England 15 Jun-1 Sep, Italy and
# France from 29 June, Germany until 31 August, the USA (MLS) 26 Jan-26 Mar and 13 Jul-2 Sep, Mexico 1 Jan-9 Feb and
# 2 Jul-11 Sep, the Netherlands' winter until 3 February. For the others: the usual dates of countries that play from August
# (WINDOWS_EUROPE) or over the calendar year (WINDOWS_YEAR). The buying club's country decides.
WINDOWS_EUROPE = (((1, 1), (2, 2)), ((7, 1), (9, 1)))
WINDOWS_YEAR = (((1, 5), (3, 20)), ((7, 5), (8, 31)))
WINDOWS = {
    "Brazil": (((1, 5), (3, 3)), ((7, 20), (9, 11))), "England": (((1, 1), (2, 2)), ((6, 15), (9, 1))),
    "Spain": (((1, 1), (2, 2)), ((7, 1), (9, 1))), "Italy": (((1, 1), (2, 2)), ((6, 29), (9, 1))),
    "Germany": (((1, 1), (2, 2)), ((7, 1), (8, 31))), "France": (((1, 1), (2, 2)), ((6, 29), (9, 1))),
    "Netherlands": (((1, 1), (2, 3)), ((7, 1), (9, 1))), "Mexico": (((1, 1), (2, 9)), ((7, 2), (9, 11))),
    "USA": (((1, 26), (3, 26)), ((7, 13), (9, 2))), "Canada": (((1, 26), (3, 26)), ((7, 13), (9, 2))),
    "Argentina": (((1, 1), (2, 20)), ((7, 1), (8, 31))),
    # summer 2026 (FIFA's calendar, by way of ESPN); the winter window as in most of Europe
    "Portugal": (((1, 1), (2, 2)), ((7, 1), (9, 15))), "Turkey": (((1, 1), (2, 2)), ((6, 22), (9, 4))),
}
YEAR_COUNTRIES = {"Uruguay", "Chile", "Paraguay", "Peru", "Colombia", "Ecuador", "Bolivia", "Venezuela", "Japan", "South Korea", "China",
                  "Norway", "Sweden", "Finland", "Iceland", "Ireland", "Republic of Ireland", "Estonia", "Latvia", "Lithuania", "Kazakhstan",
                  "Belarus", "Georgia", "Faroe Islands"}
SQUAD_MIN = 16          # a selling club will not drop below this many players
SQUAD_MAX = 40


def windows(country: str | None) -> tuple:
    return WINDOWS.get(country) or (WINDOWS_YEAR if country in YEAR_COUNTRIES else WINDOWS_EUROPE)


def window_open(d: date, country: str | None = None) -> bool:
    k = (d.month, d.day)
    return any(a <= k <= b for a, b in windows(country))


def window_end(d: date, country: str | None = None):
    """The day the window open now closes, or None."""
    k = (d.month, d.day)
    return next((date(d.year, *b) for a, b in windows(country) if a <= k <= b), None)


def window_text(country: str | None = None) -> str:
    """"5 Jan–3 Mar and 20 Jul–11 Sep"."""
    f = lambda x: date(2025, *x).strftime("%-d %b")
    (a, b), (c, e) = windows(country)
    return f"{f(a)}–{f(b)} and {f(c)}–{f(e)}"


def asking_price(game, pid: str) -> float:
    from . import transfers
    return transfers.asking_price(game, pid)


def _old_asking_price(game, pid: str) -> float:
    p = game.w.players[pid]
    club = game.w.clubs[p.club_id]
    squad = sorted(game.w.squad(club.id), key=lambda q: -q.rating)
    key_player = p in squad[:5]
    return round((p.value_eur or 0.0) * (1.6 if key_player else 1.2), -3)


def search(game, text: str, limit: int = 25) -> list:
    from . import search as _search
    return _search.players(game.w, text, exclude_club=game.user, limit=limit)


def move(game, pid: str, to_club: str, fee: float):
    p = game.w.players[pid]
    src = game.w.clubs[p.club_id]
    dst = game.w.clubs[to_club]
    src.player_ids.remove(pid)
    dst.player_ids.append(pid)
    src.money += fee
    dst.money -= fee
    p.club_id = to_club
    from . import numbers
    numbers.on_join(game, to_club, p)
    game.news.append(f"{game.date}: {p.name} moves from {src.name} to {dst.name} for €{fee:,.0f}.")


def buy(game, pid: str, offer: float) -> str:
    if not window_open(game.date, game.w.clubs[game.user].country):
        return "The transfer window is closed."
    p = game.w.players[pid]
    seller = game.w.clubs[p.club_id]
    me = game.w.clubs[game.user]
    if len(me.player_ids) >= SQUAD_MAX:
        return f"Your squad already has {SQUAD_MAX} players."
    if offer > me.money:
        return "Not enough money."
    if len(seller.player_ids) <= SQUAD_MIN:
        return f"{seller.name} will not sell: their squad is too short."
    ask = asking_price(game, pid)
    if offer < ask:
        return f"{seller.name} rejects the offer. They want about €{ask:,.0f}."
    move(game, pid, game.user, offer)
    from . import confidence
    confidence.player_signed(game, p)
    return f"Done: {p.name} joins for €{offer:,.0f}."


def sell(game, pid: str) -> str:
    """Sell to the richest club in the same country that can afford the player and has room."""
    if not window_open(game.date, game.w.clubs[game.user].country):
        return "The transfer window is closed."
    p = game.w.players[pid]
    me = game.w.clubs[game.user]
    if len(me.player_ids) <= SQUAD_MIN:
        return f"You cannot go below {SQUAD_MIN} players."
    fee = round((p.value_eur or 0.0) * 0.9, -3)
    buyers = [c for c in game.w.clubs.values() if c.id != me.id and c.country == me.country and c.money >= fee
              and len(c.player_ids) < SQUAD_MAX and c.reputation + 6 >= p.rating]
    if not buyers:
        return "No club wants to pay that much right now."
    buyer = max(buyers, key=lambda c: (c.reputation, c.money))
    move(game, pid, buyer.id, fee)
    from . import confidence
    confidence.player_sold(game, p)
    return f"Sold: {p.name} to {buyer.name} for €{fee:,.0f}."
