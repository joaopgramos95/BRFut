"""Challenges: careers built around one goal, chosen on the main menu by difficulty (easy, medium, hard, super hard).

A challenge career is an ordinary career with g.challenge set: which challenge, the club (and the rival, for the
derby one), what has been counted so far. The game calls the hooks below; each returns at once when the career has no
challenge running, and none of them can stop a match or a season (errors are printed and swallowed):
    on_match     Game.finish_match        every official match of the user's club
    on_title     jobs.bank_titles         every title decided, whoever won it
    on_transfer  transfers._log           every move of a player
    on_leave     jobs._leave              the manager leaves his club, or is sacked
    on_season    eurosplit.close (1 July) and Game.end_season_steps (31 December)
    daily        Game._daily              the rest: debts, continental places, national titles

A season is a season of the club's league: August to May in Europe once the calendars split (fm/eurosplit.py), the
calendar year elsewhere. "Unbeaten" means no defeat over 90 or 120 minutes: a shoot-out lost is a draw. Optional
tournaments (fm/extras.py; but the city cups in CITY_CUPS), friendlies and the titles of a league's stages (Taça Guanabara, ...) do not count, except
the Apertura and Clausura where each is a national title of its own (TWO_A_YEAR).

The rebuild challenges (back to back, basement to throne, relegated and bankrupt...) are in fm/rebuilds.py: their rows, their clubs
and their rules. The difficulty of some of those follows the club chosen.

A challenge won leaves a trophy on the main menu for good, whatever becomes of the save: record() writes it to
saves/challenge_trophies.json. The career goes on after a win or a failure.
"""
from __future__ import annotations

import functools
import json
import os
import traceback
import uuid
from datetime import date, timedelta

from . import challenge_data as D, rebuilds as R

LEVELS = ("easy", "medium", "hard", "superhard")
MAIN_CONTINENTAL = {"CHAMPIONS": "UEFA", "LIBERTADORES": "CONMEBOL", "CONCACAF": "CONCACAF", "AFC": "AFC", "CAF": "CAF"}
ALL_CONTINENTAL = ("CHAMPIONS", "EUROPA", "CONFERENCE", "LIBERTADORES", "SUDAMERICANA", "CONCACAF", "AFC", "CAF")
CONT_NAME = {"UEFA": "Champions League", "CONMEBOL": "Copa Libertadores", "CONCACAF": "CONCACAF Champions Cup",
             "AFC": "AFC Champions League", "CAF": "CAF Champions League"}
CONT_WORD = {"UEFA": "Europe", "CONMEBOL": "South America", "CONCACAF": "North America", "AFC": "Asia", "CAF": "Africa"}
TWO_A_YEAR = {"ARG-1", "COL-1", "PAR-1", "MEX-1"}
STRONG_STATES = {"SP", "RJ", "MG", "RS", "PR"}      # their first divisions are not a "weak" state championship
NOT_SIGNINGS = {"academy", "retired", "released", "contract ended", "loan recall", "loan → transfer"}
COUNTED = {"world", "continental", "second", "league", "cup", "state", "state2", "super"}   # an official title
DERBY = 7.0                 # the rivalry rating a derby needs
SPELL_FANS = 3.5            # the fan base (stars) of a traditional club
GIANT_FANS = 3.0
KIDS_AGE = 23.0
FORTRESS = 20
CITY_CUPS = {"city-cups-5": 5, "city-cups-10": 10, "city-cups-15": 15, "city-cups-20": 20}      # different cities to win
CITY_RULES = ["Start with any club that plays a city cup, and move from city to city: each city counts once.",
              "The city cups are always on in this career. Win them with the first team, the second team or the U20 side. "
              "No time limit."]

STATE_TITLES = {"states-5": 5, "states-10": 10, "states-15": 15, "states-27": 27, "states-first-27": 27}     # different states to win
STATE_RULES = ["Start with any Brazilian club in a state championship, and move from state to state: each state counts once.",
               "The title of any division of a state counts. No time limit."]
STATE_ONE = "The Federal District counts as a state. There is one state championship a year for you to win: pack for a long career."

# id, level, title, trophy, one line, the rules; limit: seasons allowed; free: the manager may change clubs
_ROWS = [
    ("first-silver", "easy", "First Silver", "The First Silver",
     "Win any official trophy within two seasons.",
     ["Any official title counts: a league of any division, a cup, a state championship, a super cup.",
      "The three strongest clubs of each division are not available."], 2, False),
    ("giant", "easy", "Waking the Giant", "The Giant's Alarm Clock",
     "Take a big club stuck in the lower divisions back to the top flight within three seasons.",
     ["Clubs with a fan base of 3 stars or more outside their country's first division.",
      "Reach the first division within three seasons."], 3, False),
    ("safe-hands", "easy", "Safe Hands", "The Safe Gloves",
     "Keep one of the weakest sides of a first division up for a season.",
     ["Clubs: the three weakest squads of every first division that has relegation.",
      "Finish your first league season without going down."], 1, False),
    ("fortress", "easy", "Fortress", "The Fortress Gate",
     "Go 20 official home matches in a row without defeat.",
     ["League, state and cup matches at home count; finals on neutral ground do not.",
      "A home defeat sends the count back to zero. No time limit."], None, False),
    ("statement", "easy", "Statement Win", "The Statement",
     "Win a derby rated 7.0 or higher by three goals or more.",
     ["Any official match against a rival whose derby is rated 7.0 or higher on the day.", "No time limit."], None, False),
    ("passport", "medium", "Passport Stamped", "The First Passport",
     "Take a club from the bottom half of a first division into continental football within three seasons.",
     ["Clubs: the weaker half of every first division.",
      "Play in any continental cup from your second year on (a place won before you arrived does not count)."], 3, False),
    ("city-cups-5", "easy", "Local Nuisance", "The Worn-Out Doorbell",
     "Win 5 different city cups, with as many clubs as you like.", CITY_RULES, None, True),
    ("states-5", "easy", "Fridge Magnet Collector", "The Fridge Magnet",
     "Win the state championship in 5 different states of Brazil.", STATE_RULES, None, True),

    ("derby-king", "hard", "Ruler of the Derby", "Derby King",
     "Stay unbeaten against your great rival for five seasons.",
     ["Pick a club with a derby rated 7.0 or higher, and the rival.",
      "Go five seasons in a row without losing to them. A season with no derby neither counts nor breaks the run.",
      "One defeat and the count starts again next season. No time limit."], None, False),
    ("breaking-spell", "medium", "Breaking the Spell", "The Broken Spell",
     "Make a traditional club champions of their continent for the first time.",
     ["Clubs with a fan base of 3.5 stars or more that have never won their continent's main cup.",
      "Win it: the Champions League, the Copa Libertadores or their equivalent. No time limit."], None, False),
    ("emperors", "medium", "Emperors of the World", "The Emperor's Globe",
     "Win the FIFA Club World Cup.",
     ["Start with any club; you may change clubs on the way.",
      "The Club World Cup is played in 2029 and every four years after. The Intercontinental Cup does not count."],
     None, True),
    ("first-star", "medium", "The First Star", "The First Star",
     "Win the national league with a club that has never won it.",
     ["Clubs of the first two divisions of England, Scotland, Spain, Italy, Germany, France, Portugal, the "
      "Netherlands, Brazil and Argentina that have never been national champions.", "No time limit."], None, False),
    ("dynasty", "medium", "Dynasty", "The Three Crowns",
     "Win three national league titles in a row with the same club.",
     ["First-division titles in three consecutive seasons.",
      "A season without the title starts the count again. No time limit."], None, False),
    ("state-lord", "medium", "Lord of the State", "The State Sceptre",
     "Win three Brazilian state championships in a row.",
     ["Clubs of a state's first division, except its strongest.",
      "Three first-division state titles in consecutive years. A year without it starts the count again."], None, False),
    ("out-of-red", "medium", "Out of the Red", "The Paid Bill",
     "Take over a bankrupt club and clear its debt within three seasons, without going down.",
     ["The career begins on the Rags to riches level: in debt, no sponsors, no money for fees.",
      "Pay the debt off within three seasons. Relegation ends the challenge."], 3, False),
    ("not-a-penny", "medium", "Not a Penny", "The Empty Wallet",
     "Win a first division without ever paying a transfer fee.",
     ["Free agents, free loans and your own academy only: the first fee you pay, for a transfer or a loan, ends the "
      "challenge.", "The two strongest clubs of each first division are not available. No time limit."], None, False),
    ("profit", "medium", "Champions at a Profit", "The Golden Ledger",
     "Win a first division having earned more from transfers than you spent.",
     ["On the day of the title, the fees received since day one must exceed the fees paid, loans included.",
      "The three strongest clubs of each first division are not available. No time limit."], None, False),
    ("double-up", "medium", "Up and Up Again", "The Staircase",
     "Win promotion in two consecutive seasons.",
     ["Clubs from the third division down.",
      "Two promotions in a row. A season without one starts the count again. No time limit."], None, False),
    ("city-cups-10", "medium", "Ten Keys, No Home", "The Impossible Keyring",
     "Win 10 different city cups, with as many clubs as you like.", CITY_RULES, None, True),
    ("states-10", "medium", "Always at the Bus Station", "The Last Seat by the Toilet",
     "Win the state championship in 10 different states of Brazil.", STATE_RULES, None, True),

    ("city-mayor", "superhard", "City Mayor", "The Key to the City",
     "For five seasons, be better than every rival of your own city at everything.",
     ["Pick a club from a city with at least two clubs in the game.",
      "In each of five consecutive seasons: no defeat against any of them, and a better league result than all of them "
      "(a higher division, or a better place in the same one).",
      "Over those five seasons, win more official titles than any one of them.",
      "A season that falls short starts the count again. No time limit."], None, False),
    ("zero-to-hero", "hard", "From Zero to Hero", "The Hero's Ladder",
     "Take a small club from the bottom to the title of the continent.",
     ["In Europe: a club outside its first division, to win the Champions League.",
      "In South America: a Brazilian club outside Série A and B that plays a weaker state championship, or a lower "
      "division of São Paulo, Rio, Minas Gerais, Rio Grande do Sul or Paraná; or an Argentine second-division club. "
      "The goal is the Copa Libertadores.", "The same club all the way. No time limit."], None, False),
    ("untouchable", "hard", "Untouchable", "The Unbroken Crown",
     "Win a first division without losing a league match all season.",
     ["Every league match of the season counts, play-offs included.",
      "A shoot-out lost is not a defeat. No time limit."], None, False),
    ("treble", "hard", "The Treble", "The Triple Crown",
     "Win the league, the national cup and the continent in the same season.",
     ["The first division, the country's main cup (league cups and super cups do not count) and the continent's main "
      "cup, all in one season with one club.", "No time limit."], None, False),
    ("five-continents", "superhard", "Five Continents", "The Five Rings of the World",
     "Win the main club cup of all five continents.",
     ["Champions League, Libertadores, CONCACAF Champions Cup, AFC Champions League and CAF Champions League.",
      "In any order, with as many clubs as you need. No time limit."], None, True),
    ("four-flags", "hard", "Four Flags", "The Four Flags",
     "Win the national league in four different countries.",
     ["First-division titles only, in any order, with as many clubs as you need. No time limit."], None, True),
    ("homegrown", "hard", "Children of the House", "The Family Tree",
     "Win a major trophy without signing a single player.",
     ["Only the squad you inherit and your own academy: any signing or loan, even a free one, ends the challenge.",
      "Win the first division, the country's main cup or the continent's main cup. No time limit."], None, False),
    ("long-shot", "hard", "Long Shot", "The Long Shot",
     "Win a first division within five seasons with one of its weakest clubs.",
     ["Clubs: the weakest quarter of every first division.", "Five seasons to become national champions."], 5, False),
    ("cup-dreams", "hard", "Cup of Dreams", "The Cup of Dreams",
     "Win the national cup from outside the first division.",
     ["Clubs of a second division or lower, in countries whose main cup is open to them.",
      "You must still be outside the first division on the day of the final. No time limit."], None, False),
    ("kids", "medium", "You Win Things with Kids", "The Golden Cradle",
     "Win a first division with a side whose average age is 23 or less.",
     ["The average is weighted by the minutes each player plays in that season's league matches.",
      "Any first-division club. No time limit."], None, False),
    ("anthem", "hard", "The Anthem", "The Anthem",
     "Win the World Cup as a national team's coach.",
     ["Start with any club, build a name, and take a national job.",
      "Win the FIFA World Cup in charge of the team. No time limit."], None, True),
    ("city-cups-15", "hard", "Fifteen Cities and One Suitcase", "The Suitcase Without a Handle",
     "Win 15 different city cups, with as many clubs as you like.", CITY_RULES, None, True),
    ("city-cups-20", "superhard", "Wanted in Twenty Town Halls", "The Wanted Poster",
     "Win 20 different city cups, with as many clubs as you like.", CITY_RULES, None, True),
    ("oiapoque-chui", "hard", "Do Oiapoque ao Chuí", "The Folded Road Map",
     "Win all four regional cups of Brazil: Norte, Nordeste, Centro-Oeste and Sul-Sudeste.",
     ["From one end of the country to the other: the Copa Norte, the Copa do Nordeste, the Copa Centro-Oeste and the Copa "
      "Sul-Sudeste, in any order.",
      "Start with any Brazilian club, and change clubs to change region.",
      "A club with an international competition that year does not play in them. No time limit."], None, True),
    ("states-15", "hard", "More States Than a Lorry Driver", "The Lorry Bumper",
     "Win the state championship in 15 different states of Brazil.", STATE_RULES, None, True),
    ("states-27", "hard", "Every Star on the Flag", "The Flag with No Star Missing",
     "Win the state championship in all 27 states of Brazil, in any division.", STATE_RULES + [STATE_ONE], None, True),
    ("states-first-27", "superhard", "The Whole Republic", "The Presidential Sash",
     "Win the first division of the state championship in all 27 states of Brazil, in the same career.",
     ["Start with any Brazilian club in a state championship, and move from state to state: each state counts once.",
      "First divisions only: the title of a lower division does not count. No time limit.", STATE_ONE], None, True),
]
CATALOGUE = [dict(id=i, level=lv, title=t, trophy=tr, blurb=b, rules=r, limit=lim, free=fr)
             for i, lv, t, tr, b, r, lim, fr in _ROWS]
CATALOGUE += [dict(id=i, level=lv, title=t, trophy=tr, blurb=b, rules=r, limit=lim, free=fr, rebuild=True,
                   levels=R.levels(i)) for i, lv, t, tr, b, r, lim, fr in R.ROWS]
MODES = {"out-of-red": "rags", "relegated-giant": "rags"}      # the career's start mode (fm/startmode.py); else realism
CATALOGUE.sort(key=lambda c: LEVELS.index(c["level"]))       # (in the order written, within a level)
BY_ID = {c["id"]: c for c in CATALOGUE}


# ------------------------------------------------------------------------------------------------ the clubs to pick
class _World:
    """The fresh world, indexed once for the club lists."""

    def __init__(self, w):
        from . import fans, reserves
        self.w = w
        self.league, self.state, self.rank, self.size = {}, {}, {}, {}
        spare = set(reserves.parents(w))
        for cid, info in w.comps.items():
            clubs = [c for c in w.members.get(cid, []) if c in w.clubs]
            if info.kind == "league":
                for i, c in enumerate(sorted(clubs, key=lambda c: -w.clubs[c].reputation)):
                    # a Brazilian club can be listed in Série C and D: the higher division is its league
                    if c in self.league and (w.comps[self.league[c]].tier or 9) <= (info.tier or 9):
                        continue
                    self.league[c], self.rank[c], self.size[c] = cid, i + 1, len(clubs)
            elif info.kind == "state":
                for c in clubs:
                    if c not in self.state or _div(cid) < _div(self.state[c]):
                        self.state[c] = cid
        self.clubs = [c for c in w.clubs if (c in self.league or c in self.state) and c not in spare]
        self.playable = set(self.clubs)
        self.fans = lambda c: fans.of(w.clubs[c])["size"]

    def tier(self, c):
        return (self.w.comps[self.league[c]].tier or 9) if c in self.league else None

    def named(self, table):
        """The ids of a {country: [names]} table."""
        want = {(co, n) for co, names in table.items() for n in names}
        return {c.id for c in self.w.clubs.values() if (c.country, c.name) in want}


def _div(cid: str) -> int:
    tail = str(cid).split("-")[-1]
    return int(tail) if tail.isdigit() else 9


def _stars(x: float) -> str:
    return f"{x:g}-star fan base" if x == round(x * 2) / 2 else f"{x:.1f}-star fan base"


def city_of(w, club: str):
    """(city, the ids of its other clubs in the world) for a club of a listed city, or None."""
    from . import extras
    me = w.clubs[club]
    for country, uf, city, names in D.CITIES + extras.CITIES:
        if me.country != country or me.name not in names or (uf and (me.state or uf) != uf):
            continue
        ids = [c.id for c in w.clubs.values() if c.country == country and c.name in names and (not uf or (c.state or uf) == uf)
               and c.id != club]
        return city, ids
    return None


def _main_cups() -> dict:
    """{country: the id of its main cup}"""
    from . import cups
    out = {}
    for cid, spec in cups.CUPS.items():
        if cid not in cups.LEAGUE_CUPS and cid not in cups.SUPER_CUPS:
            out.setdefault(spec["country"], cid)
    return out


def _derbies(W, c) -> list:
    from . import rivalry
    return [(o, r, n) for o, r, n in rivalry.rivals_of(W.w, c) if r >= DERBY and o in W.playable
            and W.w.clubs[o].country == W.w.clubs[c].country]


def _pick(W, key: str, c: str):
    """None when the club is not available for the challenge; else (a line about it, rivals to choose from)."""
    from . import nations, structure
    w, me, t = W.w, W.w.clubs[c], W.tier(c)
    r, n = W.rank.get(c), W.size.get(c)
    nth = lambda i: "Strongest" if i == 1 else f"{_ord(i)} strongest"
    place = f"{nth(r)} squad of {n}" if r else ""
    if key in R.IDS:
        return R.pick(W, key, c, place)
    if key == "first-silver":
        return (place or "State championship only", []) if (r is None or r > 3) else None
    if key == "giant":
        return (_stars(W.fans(c)), []) if t and t > 1 and W.fans(c) >= GIANT_FANS else None
    if key == "safe-hands":
        down = {u for u, _, _ in structure.promotion_rules(set(w.comps))}
        return (place, []) if t == 1 and W.league[c] in down and r > n - 3 else None
    if key in ("fortress", "emperors", "five-continents", "four-flags", "anthem"):
        return (place, []) if t else None
    if key == "statement":
        d = _derbies(W, c)
        return (f"{w.clubs[d[0][0]].name} · {d[0][1]:.1f}", []) if d else None
    if key == "passport":
        return (place, []) if t == 1 and r > n / 2 and nations.conf_of_country(me.country) in CONT_NAME else None
    if key == "derby-king":
        d = _derbies(W, c)
        return (f"{w.clubs[d[0][0]].name} · {d[0][1]:.1f}" + (f" and {len(d) - 1} more" if len(d) > 1 else ""),
                [{"id": o, "name": w.clubs[o].name, "derby": nm, "rating": rt,
                  "apart": W.league.get(o) != W.league.get(c) and W.state.get(o) != W.state.get(c)}
                 for o, rt, nm in d]) if d else None
    if key == "breaking-spell":
        if t and W.fans(c) >= SPELL_FANS and c not in W.named(D.CONTINENTAL_WINNERS):
            conf = nations.conf_of_country(me.country)
            return (f"{_stars(W.fans(c))} · never won the {CONT_NAME[conf]}", []) if conf in CONT_NAME else None
        return None
    if key == "first-star":
        ok = me.country in D.LEAGUE_WINNERS and t in (1, 2) and me.name not in D.LEAGUE_WINNERS[me.country]
        return (place, []) if ok else None
    if key in ("dynasty", "untouchable", "kids"):
        return (place, []) if t == 1 else None
    if key == "state-lord":
        s = W.state.get(c)
        if me.country != "Brazil" or not s or _div(s) != 1:
            return None
        order = sorted((x for x in w.members[s] if x in w.clubs), key=lambda x: -w.clubs[x].reputation)
        i = order.index(c) + 1
        return (f"{nth(i)} squad of {len(order)} in the state", []) if i > 1 else None
    if key in CITY_CUPS:
        from . import extras
        got = extras.city_cup_of(me)
        return (f"{got[0]} Cup, {got[1]} clubs", []) if got else None
    if key in STATE_TITLES or key == "oiapoque-chui":
        from . import regional
        s = W.state.get(c)
        if me.country != "Brazil" or not s:
            return None
        return (w.comps[s].name if key in STATE_TITLES else
                next((regional.NAMES[k] for k, ufs in regional.STATES.items() if s.split("-")[1] in ufs), ""), [])
    if key == "out-of-red":
        return (place, []) if t and t <= 3 else None
    if key == "not-a-penny":
        return (place, []) if t == 1 and r > 2 else None
    if key == "profit":
        return (place, []) if t == 1 and r > 3 else None
    if key == "double-up":
        return (place, []) if t and t >= 3 else None
    if key == "city-mayor":
        got = city_of(w, c) if t else None
        rivals = [x for x in got[1] if x in W.playable] if got else []
        if not rivals:
            return None
        names = [w.clubs[x].name for x in sorted(rivals, key=lambda x: -w.clubs[x].reputation)]
        return (f"{got[0]}: {', '.join(names[:3])}" + (f" and {len(names) - 3} more" if len(names) > 3 else ""), [])
    if key == "zero-to-hero":
        conf = nations.conf_of_country(me.country)
        if conf == "UEFA":
            return (place, []) if t and t > 1 else None
        if me.country == "Brazil":
            s = W.state.get(c)
            if not s or (t and t <= 2):
                return None
            if me.state in STRONG_STATES and _div(s) < 2:
                return None
            return (w.comps[s].name + (f" · {w.comps[W.league[c]].name}" if t else ""), [])
        return (place, []) if conf == "CONMEBOL" and t and t > 1 else None
    if key == "treble":
        ok = t == 1 and me.country in _main_cups() and nations.conf_of_country(me.country) in CONT_NAME
        return (place, []) if ok else None
    if key == "homegrown":
        return (place, []) if t == 1 else None
    if key == "long-shot":
        return (place, []) if t == 1 and r > n - max(2, n // 4) else None
    if key == "cup-dreams":
        return (place, []) if t and t > 1 and me.country in _main_cups() else None
    return None


def _ord(n: int) -> str:
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


_CACHE: dict = {}


def eligible(w, key: str) -> list:
    """The clubs that can take the challenge, strongest first."""
    if key not in BY_ID:
        return []
    if _CACHE.get("world") is not w:                    # (held, not its id: a freed world's id can come back)
        _CACHE.clear()
        _CACHE.update(world=w, index=_World(w))
    if key not in _CACHE:
        W, out = _CACHE["index"], []
        for c in sorted(W.clubs, key=lambda c: -w.clubs[c].reputation):
            got = _pick(W, key, c)
            if got is None:
                continue
            me, lg = w.clubs[c], W.league.get(c) or W.state[c]
            out.append({"id": c, "name": me.name, "country": me.country, "state": me.state, "league": w.comps[lg].name,
                        "tier": W.tier(c), "strength": round(me.reputation, 1), "detail": got[0], "rivals": got[1],
                        "level": R.level(W, key, c) if key in R.IDS else BY_ID[key]["level"],
                        "badge": f"/img/badge?club={c}" if me.badge else None})
        _CACHE[key] = out
    return _CACHE[key]


def check(w, key: str, club: str, rival: str | None = None) -> str | None:
    """Why this club cannot take the challenge, or None."""
    if key not in BY_ID:
        return "There is no such challenge."
    row = next((x for x in eligible(w, key) if x["id"] == club), None)
    if row is None:
        return f"This club is not available for {BY_ID[key]['title']}."
    if row["rivals"] and rival not in {x["id"] for x in row["rivals"]}:
        return "Choose the rival first."
    return None


# ------------------------------------------------------------------------------------------------ the career
def setup(g, key: str, rival: str | None = None, info: dict | None = None):
    """A new challenge career (server /api/new, after the Game is built and check() has passed). info: what
    rebuilds.prepare changed in the world, if anything."""
    c = BY_ID[key]
    row = next((x for x in eligible(g.w, key) if x["id"] == g.user), None)      # as listed when the club was chosen
    st = g.challenge = {"v": 1, "id": key, "uid": uuid.uuid4().hex, "club": g.user, "rival": None, "status": "active",
                        "year0": g.year, "started": g.date.isoformat(), "ended": None, "why": "", "seasons": [], "n": 0,
                        "best": 0, "lost": False, "met": 0, "titles": {}, "won": [], "squad0": [], "net": 0.0,
                        "age": [0.0, 0.0], "due": None, "natseen": 0,
                        "level": row["level"] if row else c["level"]}
    if key == "derby-king":
        st["rival"] = rival
    if key == "city-mayor":
        st["city"], ids = city_of(g.w, g.user)
        inside = {c for comp in g.comps.values() if comp.kind in ("league", "state") for c in comp.clubs}
        st["rivals"] = [x for x in ids if x in inside]
    st["squad0"] = list(g.w.clubs[g.user].player_ids)
    more = R.setup(g, st, info or {}) if key in R.IDS else ""
    if key in CITY_CUPS:
        from . import extras
        if not extras.active(g, "city"):
            extras.setup(g, True, ["city"])
    from . import messages
    extra = f" The rival: {g.w.clubs[st['rival']].name}." if st["rival"] else more
    if st.get("rivals"):
        extra = f" The rivals of {st['city']}: {_names(g, st['rivals'])}."
    messages.note(g, "history", f"{c['blurb']}{extra} " + " ".join(c["rules"]) + " Follow it on the Challenge tab.",
                  subject=f"The challenge: {c['title']}", news=False, sender="The challenge")


def _names(g, ids) -> str:
    n = [g.w.clubs[x].name for x in ids if x in g.w.clubs]
    return n[0] if len(n) == 1 else ", ".join(n[:-1]) + " and " + n[-1] if n else ""


def active(g) -> dict | None:
    st = getattr(g, "challenge", None)
    return st if st and st["status"] == "active" and not getattr(g, "replay", None) else None


def _hook(fn):
    @functools.wraps(fn)
    def run(g, *a, **k):
        try:
            st = active(g)
            if st is not None:
                fn(g, st, *a, **k)
        except Exception:  # noqa: BLE001  (a challenge never stops the game)
            traceback.print_exc()
    return run


def _win(g, st, why: str):
    st.update(status="won", ended=g.date.isoformat(), why=why, club_won=g.user or st["club"])
    c = BY_ID[st["id"]]
    from . import celebrate, messages
    messages.note(g, "history", f"{why} {c['title']} is complete, and {c['trophy']} is yours: it stays on the main menu "
                  "whatever happens next. The career goes on.", subject=f"Challenge complete: {c['title']}",
                  sender="The challenge")
    club = g.w.clubs.get(g.user or st["club"])
    celebrate.queue(g, f"CHALLENGE-{st['id']}", c["title"], c["trophy"],
                    f"/img/badge?club={club.id}" if club is not None and club.badge else None, big=True)
    g.celebrations[-1].update(word="Challenge complete!", challenge=st["id"], level=st.get("level") or c["level"])


def _fail(g, st, why: str):
    st.update(status="failed", ended=g.date.isoformat(), why=why)
    from . import messages
    messages.note(g, "history", f"{why} The challenge is over, but the career goes on.",
                  subject=f"Challenge failed: {BY_ID[st['id']]['title']}", sender="The challenge")


def _broken(g, st, text: str):
    """The run in progress ends; the challenge does not."""
    st["n"] = 0
    from . import messages
    messages.note(g, "history", text, subject=f"{BY_ID[st['id']]['title']}: the count starts again", news=False,
                  sender="The challenge")


def _count(st, n: int):
    st["n"] = n
    st["best"] = max(st["best"], n)


# ------------------------------------------------------------------------------------------------ the hooks
@_hook
def on_match(g, st, comp, f, res, neutral=False):
    club = st["club"]
    if comp is None or getattr(comp, "kind", None) == "extra" or f.home_goals is None or club not in (f.home, f.away) \
            or g.user != club:
        return
    home = f.home == club
    opp = f.away if home else f.home
    gf, ga = (f.home_goals, f.away_goals) if home else (f.away_goals, f.home_goals)
    key, them = st["id"], g.w.clubs[opp].name if opp in g.w.clubs else opp
    if key == "fortress" and home and not neutral:
        if gf < ga:
            if st["n"]:
                _broken(g, st, f"{them} won {ga}–{gf} at your ground. The run ends at {st['n']} home matches.")
        else:
            _count(st, st["n"] + 1)
            if st["n"] >= FORTRESS:
                _win(g, st, f"{FORTRESS} home matches in a row without defeat.")
    elif key == "statement" and gf - ga >= 3:
        from . import rivalry
        if rivalry.rating(g.w, club, opp) >= DERBY:
            _win(g, st, f"{gf}–{ga} against {them}: nobody in this city will forget it.")
    elif key == "derby-king" and opp == st["rival"]:
        st["met"] += 1
        if gf < ga and not st["lost"]:
            st["lost"] = True
            _broken(g, st, f"{them} won the derby {ga}–{gf}. The five seasons start again with the next one.")
    elif key == "city-mayor" and opp in st["rivals"]:
        st["met"] += 1
        if gf < ga and not st["lost"]:
            st["lost"] = True
            _broken(g, st, f"{them} beat you {ga}–{gf}. The five seasons start again with the next one.")
    elif key == "kids" and comp.kind == "league":
        for pid, mins in res.player_minutes.items():
            p = g.w.players.get(pid)
            if p is not None and p.club_id == club:
                st["age"][0] += mins * p.age
                st["age"][1] += mins


def _league_title(g, key: str, comp) -> bool:
    """A first-division national title (each half of the year where the country crowns two)."""
    base, _, stage = key.partition("#")
    info = g.w.comps.get(base)
    return bool(comp.kind == "league" and info and info.tier == 1 and (not stage or base in TWO_A_YEAR))


def _official(key: str, name: str, comp) -> bool:
    if comp.kind == "extra":
        return False
    base, _, stage = key.partition("#")
    if stage:
        return base in TWO_A_YEAR
    from . import mgrrank
    k = mgrrank.title_kind(key, comp.kind, name, getattr(comp, "country", "") or "", comp)
    return bool(k and k[0] in COUNTED)


@_hook
def on_title(g, st, key: str, name: str, comp, winner: str):
    cid, club = st["id"], st["club"]
    if cid == "city-mayor":
        if winner in [club] + st["rivals"] and _official(key, name, comp):
            st["titles"][winner] = st["titles"].get(winner, 0) + 1
    if cid in R.B2B:
        R.on_any_title(g, st, key, name, winner)
    if cid in CITY_CUPS and winner == g.user and getattr(comp, "city", None):
        _city_cup(g, st, key, name, comp)
        return
    if winner == g.user and (cid in STATE_TITLES or cid == "oiapoque-chui"):
        _around_brazil(g, st, key, name, comp)
        return
    if winner != g.user or not _official(key, name, comp):
        return
    if not BY_ID[cid]["free"] and winner != club:
        return
    me, base = g.w.clubs[winner], key.split("#")[0]
    league, conf = _league_title(g, key, comp), MAIN_CONTINENTAL.get(key)
    cup = _main_cups().get(me.country) == key
    st["won"].append({"date": g.date.isoformat(), "year": g.year, "key": key, "name": name, "club": me.name,
                      "country": getattr(comp, "country", "") or me.country, "league": league, "conf": conf, "cup": cup})
    season = [t for t in st["won"] if t["year"] == g.year]
    if cid in R.IDS:
        R.on_title(g, st, name, league, conf)
    elif cid == "first-silver":
        _win(g, st, f"{me.name} have won the {name}.")
    elif cid == "breaking-spell" and conf:
        _win(g, st, f"The spell is broken: {me.name} are champions of {CONT_WORD[conf]} for the first time.")
    elif cid == "zero-to-hero" and conf:
        _win(g, st, f"From the bottom to the top: {me.name} have won the {name}.")
    elif cid == "emperors" and base == "CLUBWC":
        _win(g, st, f"{me.name} are champions of the world.")
    elif cid == "first-star" and league:
        _win(g, st, f"{me.name} are national champions for the first time.")
    elif cid == "long-shot" and league:
        _win(g, st, f"Nobody gave {me.name} a chance, and they have won the {name}.")
    elif cid == "not-a-penny" and league:
        _win(g, st, f"{me.name} have won the {name} without paying a single fee.")
    elif cid == "profit" and league and st["net"] > 0:
        from .transfers import eur
        _win(g, st, f"{me.name} have won the {name}, {eur(st['net'])} up on transfers.")
    elif cid == "homegrown" and (league or conf or cup):
        _win(g, st, f"{me.name} have won the {name} without a single signing.")
    elif cid == "cup-dreams" and cup and (_tier_now(g, winner) or 9) > 1:
        _win(g, st, f"{me.name} have won the {name} from outside the first division.")
    elif cid == "treble":
        if any(t["league"] for t in season) and any(t["cup"] for t in season) and any(t["conf"] for t in season):
            _win(g, st, f"League, cup and continent in one season: {me.name} have won everything.")
    elif cid == "five-continents" and len({t["conf"] for t in st["won"] if t["conf"]}) == 5:
        _win(g, st, "Champion of Europe, South America, North America, Asia and Africa.")
    elif cid == "four-flags" and len({t["country"] for t in st["won"] if t["league"]}) >= 4:
        _win(g, st, "National champion in four countries.")
    elif cid == "dynasty" and league and st["n"] >= 2:
        _count(st, 3)
        _win(g, st, f"Three in a row: {me.name} are a dynasty.")
    elif cid == "state-lord" and comp.kind == "state" and base == key and _div(key) == 1 and st["n"] >= 2:
        _count(st, 3)
        _win(g, st, f"Three state championships in a row: the state belongs to {me.name}.")
    elif cid == "untouchable" and league:
        _untouched(g, st, comp, name)
    elif cid == "kids" and league and st["age"][1] and st["age"][0] / st["age"][1] <= KIDS_AGE:
        _win(g, st, f"{me.name} have won the {name} with an average age of {st['age'][0] / st['age'][1]:.1f}.")


def _city_cups(st) -> list:
    """The cities whose cups have been won, in order, each once."""
    return list(dict.fromkeys(t["city"] for t in st["won"] if t.get("city")))


def _city_cup(g, st, key, name, comp):
    me, of, had = g.w.clubs[g.user].name, CITY_CUPS[st["id"]], len(_city_cups(st))
    st["won"].append({"date": g.date.isoformat(), "year": g.year, "key": key, "name": name, "club": me,
                      "country": comp.country, "league": False, "conf": None, "cup": False, "city": comp.city})
    n = len(_city_cups(st))
    _count(st, n)
    if n >= of:
        _win(g, st, f"{me} have won the {name}: that makes {of} different city cups.")
        return
    from . import messages
    text = f"{me} have won the {name}: {n} down, {of - n} to go." if n > had else \
        f"{me} have won the {name} again. Each city counts once: time to pack."
    messages.note(g, "history", text, subject=f"City cups: {n} of {of}", news=False, sender="The challenge")


def _states(st) -> list:
    """The states whose championship has been won, in order, each once."""
    return list(dict.fromkeys(t["state"] for t in st["won"] if t.get("state")))


def _regions(st) -> list:
    """The regional cups won, in order, each once."""
    return list(dict.fromkeys(t["key"] for t in st["won"] if t.get("region")))


def _around_brazil(g, st, key, name, comp):
    """A title in one of the challenges that go around Brazil: the regional cups, or the state championships."""
    from . import messages, regional
    cid, me = st["id"], g.w.clubs[g.user].name
    row = {"date": g.date.isoformat(), "year": g.year, "key": key, "name": name, "club": me,
           "country": "Brazil", "league": False, "conf": None, "cup": False}
    if cid == "oiapoque-chui":
        if key not in regional.STATES:
            return
        had = _regions(st)
        st["won"].append(dict(row, region=True))
        n, of = len(_regions(st)), len(regional.STATES)
        _count(st, n)
        if n >= of:
            _win(g, st, f"{me} have won the {name}: that makes all four regional cups.")
            return
        left = ", ".join(regional.NAMES[k] for k in regional.STATES if k not in _regions(st))
        text = f"{me} have won the {name}. Still to win: {left}." if n > len(had) else \
            f"{me} have won the {name} again. Each region counts once. Still to win: {left}."
        messages.note(g, "history", text, subject=f"Regional cups: {n} of {of}", news=False, sender="The challenge")
        return
    p = key.split("-")
    if comp.kind != "state" or "#" in key or len(p) != 3 or p[0] != "BRA" or (cid == "states-first-27" and p[2] != "1"):
        return
    had, of = len(_states(st)), STATE_TITLES[cid]
    st["won"].append(dict(row, state=p[1]))
    n = len(_states(st))
    _count(st, n)
    if n >= of:
        _win(g, st, f"{me} have won the {name}: champions in {of} different states.")
        return
    text = f"{me} have won the {name}: {n} down, {of - n} to go." if n > had else \
        f"{me} have won the {name} again. Each state counts once: time to move on."
    messages.note(g, "history", text, subject=f"States: {n} of {of}", news=False, sender="The challenge")


def _untouched(g, st, comp, name):
    mine = [f for f in comp.fixtures if st["club"] in (f.home, f.away)]
    if any(not f.played for f in mine):
        return                                     # half a season (an Apertura): on_season looks again
    if not any((f.home_goals < f.away_goals) == (f.home == st["club"]) and f.home_goals != f.away_goals for f in mine):
        _win(g, st, f"{g.w.clubs[st['club']].name} have won the {name} without losing a match.")


@_hook
def on_transfer(g, st, entry: dict):
    club, kind = st["club"], entry["kind"]
    if g.user != club or club not in (entry["from"], entry["to"]):
        return
    fee, came = max(0.0, entry.get("fee") or 0.0), entry["to"] == club
    if kind in ("released", "retired", "contract ended", "academy", "loan recall"):
        return
    st["net"] += -fee if came else fee
    if not came or entry["pid"] in st["squad0"]:    # (a player who was already here on loan on day one)
        return
    if st["id"] in R.IDS and kind not in NOT_SIGNINGS:
        R.on_signing(g, st, entry)
    elif st["id"] == "homegrown" and kind not in NOT_SIGNINGS:
        _fail(g, st, f"You signed {entry['name']}.")
    elif st["id"] == "not-a-penny" and fee > 0:
        from .transfers import eur
        _fail(g, st, f"You paid {eur(fee)} for {entry['name']}.")


@_hook
def on_leave(g, st, reason: str):
    if not BY_ID[st["id"]]["free"] and g.user == st["club"]:
        name = g.w.clubs[st["club"]].name
        _fail(g, st, f"{name} sacked you." if reason == "sacked" else f"You left {name}.")


def _tier_now(g, club: str):
    tiers = [g.w.comps[k].tier or 9 for k, v in g.members.items() if club in v and k in g.w.comps
             and g.w.comps[k].kind == "league"]
    return min(tiers) if tiers else None


def _place(g, comps, rankings, club):
    """(division, place, competition name) of a club in the leagues that have just closed, or None."""
    got = [(g.w.comps[k].tier or 9, r.index(club) + 1, comps[k].name) for k, r in rankings.items()
           if k in g.w.comps and g.w.comps[k].kind == "league" and club in r]
    return min(got) if got else None


@_hook
def on_season(g, st, comps: dict, rankings: dict, label: str):
    """The club's season has just closed (g.members already hold next season's divisions)."""
    from . import eurosplit
    club, cid = st["club"], st["id"]
    if BY_ID[cid]["free"] or g.user != club:
        return
    me = _place(g, comps, rankings, club)
    if me is None and (eurosplit.uefa_country(g.w.clubs[club].country) or
                       not any(club in r for r in rankings.values())):
        return                                     # another calendar's season closed, not this club's
    was, now = me[0] if me else 9, _tier_now(g, club) or 9
    row = {"label": label, "text": f"{_ord(me[1])} in the {me[2]}" if me else "state championship", "ok": None}
    if now < was:
        row["text"] += ", promoted"
    elif now > was:
        row["text"] += ", relegated"
    st["seasons"].append(row)
    won = [t for t in st["won"] if t["year"] == g.year]
    if cid == "giant" and now == 1:
        row["ok"] = True
        _win(g, st, f"{g.w.clubs[club].name} are back in the first division.")
    elif cid == "safe-hands":
        row["ok"] = now <= was
        if row["ok"]:
            _win(g, st, f"{g.w.clubs[club].name} are staying up.")
        else:
            _fail(g, st, f"{g.w.clubs[club].name} are down.")
    elif cid == "out-of-red" and now > was:
        row["ok"] = False
        _fail(g, st, f"{g.w.clubs[club].name} are down.")
    elif cid == "double-up":
        row["ok"] = now < was
        _count(st, st["n"] + 1 if row["ok"] else 0)
        if st["n"] >= 2:
            _win(g, st, "Two promotions in two seasons.")
    elif cid in ("dynasty", "state-lord"):
        hit = any(t["league"] if cid == "dynasty" else t["key"].startswith("BRA-") and t["key"].count("-") == 2
                  and _div(t["key"]) == 1 for t in won)
        row["ok"] = hit
        _count(st, st["n"] + 1 if hit else 0)
    elif cid == "untouchable":
        t = next((t for t in won if t["league"]), None)
        if t:
            _untouched(g, st, comps[t["key"].split("#")[0]], t["name"])
        row["ok"] = st["status"] == "won"
    elif cid == "derby-king":
        if st["met"]:
            row["ok"] = not st["lost"]
            if row["ok"]:
                _count(st, st["n"] + 1)
        row["text"] += f" · {st['met']} derb{'y' if st['met'] == 1 else 'ies'}" + (", beaten" if st["lost"] else "")
        if st["n"] >= 5:
            _win(g, st, f"Five seasons without losing to {g.w.clubs[st['rival']].name}: the derby is yours.")
    elif cid in R.IDS:
        R.on_season(g, st, comps, rankings, me, was, now, row)
    elif cid == "city-mayor":
        _city_season(g, st, comps, rankings, me, row)
    st["lost"], st["met"], st["age"] = False, 0, [0.0, 0.0]
    limit = BY_ID[cid]["limit"]
    if st["status"] == "active" and limit and len(st["seasons"]) >= limit:
        if cid == "passport":                      # next season's cups are drawn in a day or two
            st["due"] = (g.date + timedelta(10)).isoformat()
        else:
            _fail(g, st, f"The {limit} seasons are over." if limit > 1 else "The season is over.")


def _city_season(g, st, comps, rankings, me, row):
    ahead = [x for x in st["rivals"] if (_place(g, comps, rankings, x) or (99, 99, ""))[:2] < (me or (98, 0, ""))[:2]]
    row["titles"], st["titles"] = st["titles"], {}
    row["ok"] = not st["lost"] and not ahead
    if st["lost"]:
        row["text"] += " · beaten by a rival"
    if ahead:
        row["text"] += f" · behind {_names(g, ahead)}"
        if st["n"]:
            _broken(g, st, f"{_names(g, ahead)} finished above you. The five seasons start again.")
    _count(st, st["n"] + 1 if row["ok"] else 0)
    if st["n"] >= 5:
        mine, top = _city_titles(st)
        if mine > top:
            _win(g, st, f"Five seasons above every rival in {st['city']}, with {mine} titles: the city is yours.")


def _city_titles(st) -> tuple:
    """(my titles, the best rival's) over the run being counted (its last five seasons) and the season in progress."""
    run = [s.get("titles", {}) for s in st["seasons"][-min(5, st["n"]):]] if st["n"] else []
    total: dict = {}
    for t in run + [st["titles"]]:
        for c, n in t.items():
            total[c] = total.get(c, 0) + n
    return total.get(st["club"], 0), max([total.get(x, 0) for x in st["rivals"]] or [0])


@_hook
def daily(g, st):
    cid = st["id"]
    if cid == "out-of-red" and (getattr(g, "start_mode", None) or {}).get("cleared") and g.user == st["club"]:
        _win(g, st, f"{g.w.clubs[st['club']].name} owe nothing to anybody.")
    elif cid == "passport":
        cup = next((g.comps[k] for k in ALL_CONTINENTAL if k in g.comps and st["club"] in g.comps[k].clubs), None) \
            if g.year > st["year0"] else None
        if cup is not None:
            _win(g, st, f"{g.w.clubs[st['club']].name} are in the {cup.name}.")
        elif st["due"] and g.date >= date.fromisoformat(st["due"]):
            _fail(g, st, f"The {BY_ID[cid]['limit']} seasons are over.")
    elif cid == "anthem":
        from . import jobs
        t = next((t for t in jobs.career(g).get("titles", []) if t.get("kind") == "national"
                  and str(t.get("cid", "")).startswith("WORLDCUP")), None)
        if t:
            _win(g, st, f"{t['club']} are world champions, and you are the coach.")


# ------------------------------------------------------------------------------------------------ the page
def _signed(x: float, plus: str = "+") -> str:
    from .transfers import eur
    return ("-" if x < 0 else plus if x > 0 else "") + eur(abs(x))


def _progress(g, st) -> dict:
    """{value, of, text} for the bar and the line under it."""
    cid, n = st["id"], st["n"]
    out = {"value": None, "of": None, "text": ""}
    if cid == "fortress":
        out.update(value=n, of=FORTRESS, text=f"{n} home matches unbeaten")
    elif cid in R.IDS:
        out.update(R.progress(g, st))
    elif cid == "derby-king":
        now = "beaten this season: the count starts with the next one" if st["lost"] else \
            f"{st['met']} derb{'y' if st['met'] == 1 else 'ies'} this season, unbeaten" if st["met"] else \
            "no derby yet this season"
        out.update(value=n, of=5, text=f"{n} of 5 seasons · {now}")
    elif cid == "city-mayor":
        mine, top = _city_titles(st)
        out.update(value=min(n, 5), of=5, text=f"Seasons in a row: {n} · titles {mine}, best rival {top}"
                   + (" · beaten this season: the count starts with the next one" if st["lost"] else ""))
    elif cid in ("dynasty", "state-lord"):
        out.update(value=n, of=3, text=f"{n} of 3 titles in a row")
    elif cid == "double-up":
        out.update(value=n, of=2, text=f"{n} of 2 promotions in a row")
    elif cid == "five-continents":
        got = {t["conf"] for t in st["won"] if t["conf"]}
        left = [CONT_WORD[c] for c in CONT_WORD if c not in got]
        out.update(value=len(got), of=5, text="Still to win: " + ", ".join(left) if left else "All five won")
    elif cid in CITY_CUPS:
        got = _city_cups(st)
        out.update(value=len(got), of=CITY_CUPS[cid],
                   text=f"{len(got)} of {CITY_CUPS[cid]} cities: " + ", ".join(got) if got else "No city cup yet")
    elif cid in STATE_TITLES:
        got = sorted(_states(st))
        out.update(value=len(got), of=STATE_TITLES[cid],
                   text=f"{len(got)} of {STATE_TITLES[cid]} states: " + ", ".join(got) if got else "No state championship yet")
    elif cid == "oiapoque-chui":
        from . import regional
        got = _regions(st)
        left = [regional.NAMES[k] for k in regional.STATES if k not in got]
        out.update(value=len(got), of=len(regional.STATES), text="Still to win: " + ", ".join(left) if left else "All four won")
    elif cid == "four-flags":
        got = sorted({t["country"] for t in st["won"] if t["league"]})
        out.update(value=min(4, len(got)), of=4, text="Won in: " + ", ".join(got) if got else "No national title yet")
    elif cid == "treble":
        s = [t for t in st["won"] if t["year"] == g.year]
        got = [w for w, k in (("league", "league"), ("cup", "cup"), ("continent", "conf")) if any(t[k] for t in s)]
        out.update(value=len(got), of=3, text="This season: " + (", ".join(got) if got else "nothing won yet"))
    elif cid == "profit":
        out["text"] = f"Transfer balance since day one: {_signed(st['net'])}"
    elif cid == "kids":
        a = st["age"]
        out["text"] = f"Average age this league season: {a[0] / a[1]:.1f}" if a[1] else "No league match yet this season"
    elif cid == "out-of-red":
        c, s = g.w.clubs[st["club"]], getattr(g, "start_mode", None) or {}
        from .transfers import eur
        debt = abs(s.get("debt") or 0.0)
        if debt:
            out.update(value=round(max(0.0, min(1.0, 1 + c.money / debt)) * 100), of=100,
                       text=f"Balance {_signed(c.money, '')} · the debt was {eur(debt)}")
    elif cid == "untouchable":
        comp = next((x for k, x in g.comps.items() if x.kind == "league" and st["club"] in x.clubs), None)
        if comp is not None:
            mine = [f for f in comp.fixtures if f.played and st["club"] in (f.home, f.away)]
            lost = sum(f.home_goals != f.away_goals and (f.home_goals < f.away_goals) == (f.home == st["club"])
                       for f in mine)
            out["text"] = f"This season: {len(mine)} league matches, {lost} lost"
    return out


def view(g) -> dict | None:
    """The Challenge tab and the card on Home."""
    st = getattr(g, "challenge", None)
    if not st:
        return None
    c = BY_ID[st["id"]]
    clubs = lambda ids: [{"id": x, "name": g.w.clubs[x].name, "badge": f"/img/badge?club={x}" if g.w.clubs[x].badge
                          else None} for x in ids if x in g.w.clubs]
    out = {k: c[k] for k in ("id", "level", "title", "trophy", "blurb", "rules", "limit", "free")}
    out["level"] = st.get("level") or c["level"]
    out.update(status=st["status"], why=st["why"], started=st["started"], ended=st["ended"], best=st["best"],
               club=clubs([st["club"]]), rivals=clubs([st["rival"]] if st["rival"] else st.get("rivals", [])),
               city=st.get("city"), seasons=[{k: s[k] for k in ("label", "text", "ok")} for s in st["seasons"]],
               won=[{k: t[k] for k in ("date", "name", "club")} for t in st["won"]], progress=_progress(g, st))
    if c["limit"] and st["status"] == "active":
        left = max(0, c["limit"] - len(st["seasons"]))
        out["left"] = f"{left} season{'' if left == 1 else 's'} left, this one included" if left else "Last days"
    return out


# ------------------------------------------------------------------------------------------------ the trophies
def trophies(folder) -> list:
    try:
        got = json.loads((folder / "challenge_trophies.json").read_text())
        return got if isinstance(got, list) else []
    except (OSError, ValueError):
        return []


def record(folder, g):
    """Keep the trophy of a challenge won: once per career, on the main menu for good."""
    st = getattr(g, "challenge", None)
    if not st or st["status"] != "won":
        return
    have = trophies(folder)
    if any(t.get("uid") == st["uid"] for t in have):
        return
    from . import jobs
    club = g.w.clubs.get(st.get("club_won") or st["club"])
    c = BY_ID[st["id"]]
    have.append({"uid": st["uid"], "id": st["id"], "title": c["title"], "trophy": c["trophy"], "level": st.get("level") or c["level"],
                 "club": club.name if club else "", "club_id": club.id if club else "",
                 "badge": f"/img/badge?club={club.id}" if club is not None and club.badge else None,
                 "manager": jobs.career(g).get("name") or "", "date": st["ended"], "why": st["why"]})
    folder.mkdir(exist_ok=True)
    tmp = folder / "challenge_trophies.json.part"
    tmp.write_text(json.dumps(have, ensure_ascii=False, indent=1))
    os.replace(tmp, folder / "challenge_trophies.json")
