"""Freestyle mode: the game as it is, with three changes in the match (fm/engine.py does the playing):

  * unlimited substitutions;
  * rolling substitutions: a player who came off may come back on, as often as the manager likes (one sent off or
    injured may not), and he gets his legs back while he sits on the bench;
  * a side's tenth foul of each half (only the tenth, not those after it) gives the other side a shootout in the
    American style (NASL 1977-84, MLS 1996-99): its shootout taker runs at the keeper from 35 yards with five seconds
    to score, about 40% of them going in (fm/matchmodel.shootout_conversion);
  * the assistant (an AI side's, or the user's when he lets the assistant make the changes) rotates every minute,
    as often as it helps: for a player who plays the role better now, or to rest a tired one (fm/engine.py _rotate).

It is switched on in one of two ways:
  (A) at New game, for the whole career: every match in that world, the AI's included, is played this way;
  (B) match by match, for the user's matches in the optional tournaments (fm/extras.py: the cups that no longer
      exist and the invented ones), on the pre-match screen.
"""
from __future__ import annotations


def career(g) -> bool:
    return bool(getattr(g, "freestyle", False))


def key(f) -> str:
    return f"{f.comp}|{f.stage}|{f.round}|{f.home}|{f.away}|{f.date}"


def optional(comp) -> bool:
    return getattr(comp, "kind", None) == "extra"


def chosen(g) -> set:
    s = getattr(g, "freestyle_fx", None)
    if s is None:
        s = g.freestyle_fx = set()
    return s


def for_match(g, comp, f) -> bool:
    """Is this match played Freestyle?"""
    if career(g):
        return True
    return optional(comp) and key(f) in chosen(g)


def choose(g, comp, f, on: bool) -> bool:
    """(B): the user's match in an optional tournament, Freestyle or not. Returns the setting now."""
    if career(g) or not optional(comp) or g.user not in (f.home, f.away):
        return for_match(g, comp, f)
    s = chosen(g)
    (s.add if on else s.discard)(key(f))
    return key(f) in s


def json(g, comp, f) -> dict:
    return {"career": career(g), "can": not career(g) and optional(comp), "on": for_match(g, comp, f)}
