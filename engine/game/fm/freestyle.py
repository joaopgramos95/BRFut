"""Freestyle mode: the game as it is, with these changes in the match (fm/engine.py does the playing):

  * unlimited substitutions;
  * rolling substitutions: a player who came off may come back on, as often as the manager likes (one sent off or
    injured may not), and he gets his legs back while he sits on the bench;
  * a side's tenth foul of each half (only the tenth, not those after it) gives the other side a shootout in the
    American style (NASL 1977-84, MLS 1996-99): its shootout taker runs at the keeper from 35 yards with five seconds
    to score, about 40% of them going in (fm/matchmodel.shootout_conversion);
  * the blue card, between the yellow and the red: for dissent or for a foul that stops a promising attack a player sits
    out ten minutes and his side plays a player short meanwhile. Two yellows make a blue; three yellows, a blue and a
    yellow, or two blues, are a red. A blue does not count towards a suspension (fm/engine.py _book, _blue, _back);
  * the assistant (an AI side's, or the user's when he lets the assistant make the changes) rotates every minute,
    as often as it helps: for a player who plays the role better now, or to rest a tired one (fm/engine.py _rotate).

It is switched on in one of two ways:
  (A) at New game, for the whole career: every match in that world, the AI's included, is played this way;
  (B) match by match, for the user's matches in the optional tournaments (fm/extras.py: the cups that no longer
      exist and the invented ones), on the pre-match screen.

Experimental mode is the same with rules of the user's own choice (fm/matchrules.py, where Freestyle is one ready-made set),
switched on in the same two ways: g.experimental, the rules of a whole career; g.experimental_fx, single matches played by
g.match_rules. A career's rules may be changed at any time, from the next match on.
"""
from __future__ import annotations

from . import matchrules as MR


def career_rules(g):
    """The changed rules of the whole career, or None."""
    x = getattr(g, "experimental", None)
    return MR.full(x) if x is not None else MR.FREE if getattr(g, "freestyle", False) else None


def career(g) -> bool:
    return career_rules(g) is not None


def key(f) -> str:
    return f"{f.comp}|{f.stage}|{f.round}|{f.home}|{f.away}|{f.date}"


def optional(comp) -> bool:
    return getattr(comp, "kind", None) == "extra"


def _set(g, name: str) -> set:
    s = getattr(g, name, None)
    if s is None:
        s = set()
        setattr(g, name, s)
    return s


def chosen(g) -> set:
    return _set(g, "freestyle_fx")


def rules_for(g, comp, f):
    """The changed rules this match is played by, or None: the usual ones."""
    r = career_rules(g)
    if r is not None or not optional(comp):
        return r
    k = key(f)
    if k in _set(g, "experimental_fx"):            # one match: no bonus points, which the others could not win
        return dict(MR.full(getattr(g, "match_rules", None) or MR.FREE), bonus="no")
    return MR.FREE if k in chosen(g) else None


def for_match(g, comp, f) -> bool:
    """Is this match played by changed rules (Freestyle or Experimental)?"""
    return rules_for(g, comp, f) is not None


def shootouts(rules) -> bool:
    """May a match by these rules have a run at the keeper from 35 yards while it is played?"""
    return bool(rules) and (rules["fouls"] != "0" or rules["penalty"] == "run")


def mode(g, comp, f) -> str:
    if career(g):
        return "experimental" if getattr(g, "experimental", None) is not None else "freestyle"
    k = key(f)
    return "" if not optional(comp) else "experimental" if k in _set(g, "experimental_fx") else "freestyle" if k in chosen(g) else ""


def choose(g, comp, f, on) -> bool:
    """(B): the user's match in an optional tournament: "" (the usual rules), "freestyle" (or True) or "experimental".
    Returns whether its rules are changed now."""
    if career(g) or not optional(comp) or g.user not in (f.home, f.away):
        return for_match(g, comp, f)
    want = on if isinstance(on, str) else "freestyle" if on else ""
    for name, s in (("freestyle", chosen(g)), ("experimental", _set(g, "experimental_fx"))):
        (s.add if want == name else s.discard)(key(f))
    return for_match(g, comp, f)


def set_rules(g, rules: dict):
    """The rules chosen on the screen: the career's own, or those of single matches."""
    if getattr(g, "experimental", None) is not None:
        g.experimental = MR.full(rules)
    else:
        g.match_rules = MR.full(rules)


def json(g, comp, f) -> dict:
    r, m = rules_for(g, comp, f), mode(g, comp, f)
    own = getattr(g, "experimental", None) or getattr(g, "match_rules", None) or MR.FREE
    return {"career": career(g), "can": not career(g) and optional(comp), "on": r is not None, "mode": m,
            "summary": MR.summary(r) if r and m == "experimental" else [], "rules": MR.full(own)}
