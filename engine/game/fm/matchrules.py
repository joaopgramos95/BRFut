"""The rules of a match that may be changed: Experimental mode, of which Freestyle (fm/freestyle.py) is one ready-made choice.

RULES lists them, each with its choices: the usual one (football as it is), Freestyle's, and the others. A match gets a full
dict {rule: choice} (engine.Match, `freestyle`); engine.Match._set_rules turns it into what the engine plays by. The points a
league match brings beyond 3-1-0 (a shoot-out after a draw, the bonus for goals) are kept on the fixture (Fixture.pts_extra)
and counted by competition.table, so that rules changed half-way through a season leave the matches played before alone.
"""
from __future__ import annotations

# (rule, title, what it is, [(choice, its name, how the summary puts it)], the usual choice, Freestyle's)
GROUPS = [
    ("On the pitch", [
        ("half", "Length of each half", "Shorter matches bring fewer goals and tire the players less. Extra time gets shorter too.",
         [("45", "45 minutes", ""), ("30", "30 minutes", "30-minute halves"), ("20", "20 minutes", "20-minute halves")], "45", "45"),
        ("clock", "Clock", "If it stops whenever play stops, every minute is a minute of football: there is no added time, about 60% more play in the same halves, more goals and more tired players. Halves of 30 minutes then have about as much play as a usual match.",
         [("run", "Keeps running, with added time", ""), ("stop", "Stops when play stops", "a clock that stops when play stops, with no added time")], "run", "run"),
        ("offside", "Offside", "Without it there are more goals, above all against sides that defend high up the pitch.",
         [("on", "Offside", ""), ("off", "No offside", "no offside")], "on", "on"),
        ("keeper", "Goalkeepers", "A keeper who may not hold the ball can only parry or punch it, so rebounds fall to the attackers. One who may not use their hands stops far fewer shots.",
         [("usual", "May hold the ball", ""), ("nohold", "May not hold the ball", "keepers may not hold the ball"),
          ("nohands", "May not use their hands", "keepers may not use their hands")], "usual", "usual"),
        ("goals", "Size of the goals", "An idea FIFA had in the 1990s: goals half a metre wider and a quarter of a metre higher.",
         [("usual", "Usual size", ""), ("big", "Bigger", "bigger goals")], "usual", "usual"),
        ("double", "Goals worth two", "Shots from outside the box and direct free kicks, or every goal from the 81st minute on (the last ten minutes, in shorter matches too). Players still get one goal in their statistics.",
         [("no", "None", ""), ("far", "From outside the box", "goals from outside the box count double"),
          ("late", "In the last ten minutes", "goals in the last ten minutes count double"),
          ("both", "Both", "goals from outside the box or in the last ten minutes count double")], "no", "no"),
        ("subs", "Substitutions", "Rolling: as many as you like, and a player who came off may go back on, rested.",
         [("rolling", "Unlimited, rolling", "unlimited rolling substitutions"), ("5", "Five", ""), ("3", "Three", "three substitutions"),
          ("0", "No substitutions", "no substitutions")], "5", "rolling")]),
    ("Fouls and cards", [
        ("fouls", "Shootout after many fouls", "A side's 5th, 7th or 10th foul of a half gives the other side a run at the keeper from 35 yards, five seconds to score.",
         [("0", "No", ""), ("10", "At the 10th foul", "a shootout at the 10th foul of a half"), ("7", "At the 7th foul", "a shootout at the 7th foul of a half"),
          ("5", "At the 5th foul", "a shootout at the 5th foul of a half")], "0", "10"),
        ("penalty", "Penalties", "The run from 35 yards goes in about 4 times in 10, a penalty kick about 8 in 10.",
         [("kick", "Kick from the spot", ""), ("run", "Run from 35 yards", "penalties are runs from 35 yards")], "kick", "kick"),
        ("blue", "Blue card", "Ten minutes off the pitch, for dissent, a tactical foul or a second yellow.",
         [("off", "No", ""), ("on", "Yes", "blue cards")], "off", "on"),
        ("red", "Red card", "The player is out of the match either way. With a replacement, the side is a player short for ten minutes only.",
         [("usual", "A player short to the end", ""), ("ten", "Replacement after ten minutes", "a sent-off player is replaced after ten minutes")], "usual", "usual"),
        ("calls", "Big decisions", "A challenge: each side may ask for one replay a half.",
         [("usual", "Video referee, where there is one", ""), ("var", "Video referee in every match", "a video referee in every match"),
          ("challenge", "Coaches' challenges", "coaches' challenges"), ("none", "The referee alone", "no video referee")], "usual", "challenge")]),
    ("Results", [
        ("draws", "Draws in leagues and groups", "With a shootout there are no draws: every level match goes on to one, and its winner gets 2 points and the loser 1, or the winner all 3. Friendlies and first legs still end level.",
         [("usual", "Allowed", ""), ("so2", "No: shootout for 2 points or 1", "no draws: a shootout gives its winner 2 points and its loser 1"),
          ("so3", "No: shootout for 3 points or 0", "no draws: a shootout gives its winner all 3 points")], "usual", "usual"),
        ("decider", "Deciding shootouts", "How a level match or tie is decided. In the 35-yard shootout each player runs at the keeper, with five seconds to score.",
         [("pens", "Penalty kicks", ""), ("run", "Runs from 35 yards", "deciding shootouts are runs from 35 yards")], "pens", "pens"),
        ("et", "Extra time", "In the ties whose rules have it. Golden goal: the first goal ends the match.",
         [("usual", "As usual", ""), ("golden", "Golden goal", "golden goal in extra time"), ("none", "No extra time", "no extra time")], "usual", "usual"),
        ("bonus", "Bonus point", "One more point in the table for a side that scores three or more, whatever the result.",
         [("no", "No", ""), ("three", "For three goals", "a bonus point for three goals")], "no", "no")]),
]
RULES = {r[0]: r for _, rs in GROUPS for r in rs}
NORMAL = {k: r[4] for k, r in RULES.items()}
FREE = {k: r[5] for k, r in RULES.items()}


def full(rules) -> dict:
    """Every rule, those missing or unknown as in Freestyle (True: Freestyle; None or False: the usual ones)."""
    if not isinstance(rules, dict):
        return FREE if rules else NORMAL
    return {k: rules[k] if rules.get(k) in {c[0] for c in r[3]} else r[5] for k, r in RULES.items()}


def summary(rules: dict) -> list:
    """What differs from the usual rules, in words."""
    return [c[2] for k, r in RULES.items() for c in r[3] if c[0] == rules[k] and c[2]]


def json() -> list:
    return [{"title": t, "rules": [{"id": k, "title": ti, "sub": sub, "usual": u, "free": fr,
                                    "choices": [[c[0], c[1]] for c in ch]} for k, ti, sub, ch, u, fr in rs]} for t, rs in GROUPS]


# ------------------------------------------------------------------------------------------ after the match
def decides(rules, stage) -> bool:
    """May a match of this stage not end level (and is a shoot-out what the rule adds to it)?"""
    return bool(rules) and rules["draws"] != "usual" and hasattr(stage, "tables") and not getattr(stage, "shootouts", False)


def points(rules, stage, f):
    """The points of this league match beyond three for a win and one for a draw, noted on it."""
    if not rules or not hasattr(stage, "tables"):
        return
    x = [0, 0]
    if f.home_goals == f.away_goals and f.pens and decides(rules, stage):
        w = 0 if f.pens[0] > f.pens[1] else 1
        x[w] += 1 if rules["draws"] == "so2" else 2
        x[1 - w] -= 0 if rules["draws"] == "so2" else 1
    if rules["bonus"] == "three":
        x[0] += f.home_goals >= 3
        x[1] += f.away_goals >= 3
    if any(x):
        f.pts_extra = tuple(x)
