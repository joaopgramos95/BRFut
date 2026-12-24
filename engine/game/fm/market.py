"""Transfers between existing clubs (there are no free agents or generated players: every player is real)."""
from __future__ import annotations

from datetime import date

WINDOWS = (((1, 1), (3, 31)), ((7, 1), (8, 31)))
SQUAD_MIN = 16          # a selling club will not drop below this many players
SQUAD_MAX = 40


def window_open(d: date) -> bool:
    return any(date(d.year, *a) <= d <= date(d.year, *b) for a, b in WINDOWS)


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
    if not window_open(game.date):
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
    if not window_open(game.date):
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
