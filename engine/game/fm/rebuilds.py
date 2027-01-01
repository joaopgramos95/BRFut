"""The rebuild challenges: a club taken apart and built again within so many seasons. Part of fm/challenges.py, which calls
the functions below for the challenges listed here (IDS).

The formats are the ones that come back again and again in the "rebuild" videos of football YouTube; the list was drawn
up from the titles of JarradHD's 518 rebuilds, 2016 to 2026 (youtube.com/@JarradHD/videos, read 2026-12-24): giants
relegated and bankrupted, the worst team in the country, speed rebuilds, realistic rebuilds of promoted sides, one signing per
nation or per letter, one nationality only, over-30s only, the best player sold every season, fallen giants, a city's
smaller club. (His free-agents, academy-only and unbeaten rebuilds were already here: Not a Penny, Children of the House,
Untouchable.) The challenges are the game's own.

The difficulty of some of them follows the club (BY_CLUB): the level on the menu is for an ordinary club, one step easier
with a giant and one step harder with a small one. It is worked out when the club is chosen and kept in the career
(state "level"); the trophy is of that level's metal.
"""
from __future__ import annotations

import unicodedata

LEVELS = ("easy", "medium", "hard", "superhard")
TOP = 10                    # the giants of a continent: its ten strongest first-division clubs
LEAVERS = 18                # how many of a relegated giant's best players walk away
STARS = 3                   # stars to sell before the title counts, the one of that season included
OVER = 30
_CONT = "Win it: the Champions League, the Copa Libertadores or their equivalent."
_CLUB_B2B = ("The difficulty follows the club: one step easier with one of the ten strongest of its continent, one step harder "
             "outside the first division or in the weaker half of the continent's first-division clubs.")
_CLUB_LOW = ("The difficulty follows the club: one step easier with a second-division club with a fan base of 3 stars or "
             "more, one step harder from the third division down.")
_NOT_TOP2 = "The two strongest clubs of each first division are not available."
_LOW = "Clubs outside their country's first division."
_TWICE = "Two titles in a row of the continent's main cup, with the same club. If another club wins it in between, the count starts again."

# the same columns as challenges._ROWS
ROWS = [
    ("back-to-back-20", "medium", "Back to Back: Twenty Years", "The Twin Cups of Patience",
     "Win two continental championships in a row within twenty seasons.", [_TWICE, _CLUB_B2B], 20, False),
    ("long-climb", "medium", "The Long Climb", "The Ice Axe",
     "Take a club from the lower divisions to the national title within twenty seasons.", [_LOW, _CLUB_LOW], 20, False),
    ("realistic", "medium", "Realistic Rebuild", "The Balance Sheet",
     "Take one of the weakest sides of a first division into the top half, without living beyond your means.",
     ["Clubs: the weakest quarter of every first division that has relegation.",
      "Finish a season in the top half of the table within five seasons, with at least as much received in transfer fees "
      "since day one as paid.", "Relegation ends the challenge."], 5, False),

    ("back-to-back-10", "hard", "Back to Back: Ten Years", "The Twin Cups",
     "Win two continental championships in a row within ten seasons.", [_TWICE, _CLUB_B2B], 10, False),
    ("low-20", "hard", "Basement to Throne: Twenty Years", "The Basement Key",
     "Win the continent with a lower-division club within twenty seasons.", [_LOW, _CONT, _CLUB_LOW], 20, False),
    ("fallen-giant", "medium", "Fallen Giant", "The Dusted Crown",
     "Make a former national champion, now outside the first division, champion again within ten seasons.",
     ["Former champions of England, Scotland, Spain, Italy, Germany, France, Portugal, the Netherlands, Brazil and "
      "Argentina that start outside the first division.", "Win the national league within ten seasons."], 10, False),
    ("little-brother", "medium", "Little Brother", "The Big Brother's Chair",
     "Finish above your city's biggest club two seasons in a row, within ten seasons.",
     ["Pick a club that is not the strongest of its city.",
      "Above means a higher division, or a better place in the same one. A season below them starts the count again."],
     10, False),
    ("one-per-nation", "medium", "One from Each Nation", "The Stamped Atlas",
     "Win a first division signing no more than one player from each country.",
     ["Loans and free agents count as signings; your own academy does not. The second signing from the same country ends "
      "the challenge.", _NOT_TOP2, "No time limit."], None, False),
    ("a-to-z", "medium", "A to Z", "The Dictionary",
     "Win a first division signing no more than one player for each letter of the alphabet.",
     ["The letter is the first of the last word of the player's name. Loans and free agents count; your own academy does "
      "not. The second signing with the same letter ends the challenge.", _NOT_TOP2, "No time limit."], None, False),
    ("compatriots", "medium", "One Flag", "The Homeland Cup",
     "Win a first division signing only players from the club's own country.",
     ["Loans and free agents count as signings. Whoever is already at the club may stay. The first foreign signing ends the "
      "challenge.", _NOT_TOP2, "No time limit."], None, False),
    ("old-guard", "medium", "The Old Guard", "The Grandfather Clock",
     "Win a first division signing only players aged 30 or more.",
     ["Loans and free agents count as signings; your own academy does not. The first signing under 30 ends the challenge.",
      _NOT_TOP2, "No time limit."], None, False),

    ("back-to-back-5", "superhard", "Back to Back: Five Years", "The Twin Cups of Haste",
     "Win two continental championships in a row within five seasons.", [_TWICE, _CLUB_B2B], 5, False),
    ("low-10", "superhard", "Basement to Throne: Ten Years", "The Golden Lift",
     "Win the continent with a lower-division club within ten seasons.", [_LOW, _CONT, _CLUB_LOW], 10, False),
    ("speed-rebuild", "superhard", "Speed Rebuild", "The Stopwatch",
     "Win the continent within three seasons with a club that is not one of its giants.",
     ["First-division clubs outside the ten strongest of their continent.", _CONT], 3, False),
    ("relegated-giant", "superhard", "Relegated and Bankrupt", "The Phoenix",
     "Bring a giant back from the lowest division, broke and without its stars, to the title of the continent.",
     ["Clubs: former champions of their continent that play in a first division with divisions below it.",
      "The career begins in the lowest national division in the game (at most the fourth, in Brazil the third), on the Rags to "
      "riches level, and with the eighteen best players gone.",
      "Win the continent's main cup within fifteen seasons."], 15, False),
    ("sell-the-star", "hard", "Sell the Star", "The Price Tag",
     "Win a first division while losing your best player every single season.",
     ["The best player in the squad is named when each season begins, and must leave for good before it ends; a loan does "
      "not count. If the star is still at the club when the season closes, the challenge is over.",
      "Win the national league from the third season on, with that season's star already gone on the day of the title.",
      _NOT_TOP2], None, False),
]
IDS = {r[0] for r in ROWS}
B2B = {"back-to-back-20", "back-to-back-10", "back-to-back-5"}
LOW = {"long-climb", "low-20", "low-10"}
BY_CLUB = B2B | LOW
_LEVEL = {r[0]: r[1] for r in ROWS}
_LIMIT = {r[0]: r[6] for r in ROWS}
_LEAGUE = {"long-climb", "fallen-giant", "one-per-nation", "a-to-z", "compatriots", "old-guard"}    # won by the league
_CONTINENT = {"low-20", "low-10", "speed-rebuild", "relegated-giant"}                               # ... by the continent


def _step(level: str, by: int) -> str:
    return LEVELS[max(0, min(len(LEVELS) - 1, LEVELS.index(level) + by))]


def levels(key: str) -> list:
    """The levels a challenge can have, depending on the club."""
    base = _LEVEL[key]
    return [x for x in LEVELS if x in {_step(base, d) for d in ((-1, 0, 1) if key in BY_CLUB else (0,))}]


# ------------------------------------------------------------------------------------------------ the clubs to pick
def _standing(W) -> dict:
    """{club: (its rank among the first-division clubs of its continent, how many they are)}"""
    got = getattr(W, "standing", None)
    if got is None:
        from . import nations
        by: dict = {}
        for c in W.clubs:
            if W.tier(c) == 1:
                by.setdefault(nations.conf_of_country(W.w.clubs[c].country), []).append(c)
        got = W.standing = {}
        for clubs in by.values():
            clubs.sort(key=lambda c: (-W.w.clubs[c].reputation, W.w.clubs[c].name))
            got.update({c: (i + 1, len(clubs)) for i, c in enumerate(clubs)})
    return got


def _with_a_way() -> set:
    """The countries whose clubs can reach their continent's main cup: they have places in it, or in the cup whose
    winner enters it."""
    from . import structure
    ids = {part.split(":")[-1] for cup in ("CHAMPIONS", "EUROPA", "LIBERTADORES", "SUDAMERICANA", "CONCACAF", "AFC", "CAF")
           for slot in structure.CONTINENTAL[cup]["slots"] for part in slot if isinstance(part, str)}
    return {x.split("-")[0] for x in ids}


def _reach(W, c) -> bool:
    from . import nations
    from .challenges import CONT_NAME
    if nations.conf_of_country(W.w.clubs[c].country) not in CONT_NAME:
        return False
    return str(W.league.get(c) or W.state.get(c)).split("-")[0] in _with_a_way()


def _ladder(w, league: str) -> list:
    """The divisions from this one down to where a relegated giant starts: the fourth at most, the third in Brazil
    (whose fourth is filled from the state championships)."""
    from . import structure
    down = {u: l for u, l, _ in structure.PROMOTION if u in w.comps and l in w.comps and l != "BRA-D"}
    out = [league]
    while out[-1] in down and len(out) < 4:
        out.append(down[out[-1]])
    return out


def big_brother(w, W, c):
    """(city, its strongest club) when that is another club than c, in the same country's leagues."""
    from .challenges import city_of
    got = city_of(w, c) if W.tier(c) else None
    others = [x for x in got[1] if x in W.playable and W.tier(x)] if got else []
    if not others:
        return None
    big = max(others, key=lambda x: w.clubs[x].reputation)
    return (got[0], big) if w.clubs[big].reputation > w.clubs[c].reputation else None


def pick(W, key: str, c: str, place: str):
    """As challenges._pick: None when the club is not available, else (a line about it, [])."""
    from . import challenge_data as D, structure
    from .challenges import GIANT_FANS, _stars
    w, me, t = W.w, W.w.clubs[c], W.tier(c)
    r, n = W.rank.get(c), W.size.get(c)
    if key in B2B:
        # the divisions to climb, a season in the first one to qualify and the two titles must fit in the time
        return (place or "State championship only", []) if _reach(W, c) and (t or 5) + 2 <= _LIMIT[key] else None
    if key in LOW:
        if t == 1 or not _reach(W, c) and key != "long-climb":
            return None
        if t is None and me.country != "Brazil":
            return None
        fans = W.fans(c)
        return (_stars(fans) if fans >= GIANT_FANS else place or "State championship only", [])
    if key == "realistic":
        down = {u for u, _, _ in structure.promotion_rules(set(w.comps))}
        return (place, []) if t == 1 and W.league[c] in down and r > n - max(3, n // 4) else None
    if key == "fallen-giant":
        ok = t and t > 1 and me.name in D.LEAGUE_WINNERS.get(me.country, ())
        return (place, []) if ok else None
    if key == "little-brother":
        got = big_brother(w, W, c)
        return (f"{got[0]}: {w.clubs[got[1]].name}", []) if got else None
    if key in ("one-per-nation", "a-to-z", "compatriots", "old-guard", "sell-the-star"):
        return (place, []) if t == 1 and r > 2 else None
    if key == "speed-rebuild":
        return (place, []) if t == 1 and _reach(W, c) and _standing(W)[c][0] > TOP else None
    if key == "relegated-giant":
        ok = t == 1 and me.name in D.CONTINENTAL_WINNERS.get(me.country, ()) and _reach(W, c)
        low = _ladder(w, W.league[c]) if ok else []
        return (f"Starts in: {w.comps[low[-1]].name}", []) if len(low) > 1 else None
    return None


def level(W, key: str, c: str) -> str:
    """The difficulty of the challenge with this club."""
    from .challenges import GIANT_FANS
    base, t = _LEVEL[key], W.tier(c)
    if key in B2B:
        if t != 1:
            return _step(base, 1)
        i, n = _standing(W)[c]
        return _step(base, -1 if i <= TOP else 1 if i > n / 2 else 0)
    if key in LOW:
        return _step(base, 1 if t != 2 else -1 if W.fans(c) >= GIANT_FANS else 0)
    return base


# ------------------------------------------------------------------------------------------------ before the career
def prepare(w, key: str, club: str) -> dict:
    """Changes the fresh world before the career is built on it (server /api/new). Only "Relegated and Bankrupt" does: the
    giant swaps divisions with the strongest club of the lowest one, and its best players leave, each to a first-division
    club of his level; for each, a player of the new division's level and of the same line comes the other way."""
    if key != "relegated-giant":
        return {}
    from . import ratings, reserves
    from .world import strength
    info = w.comps
    top = next(k for k, v in w.members.items() if info[k].kind == "league" and info[k].tier == 1 and club in v)
    low = _ladder(w, top)[-1]
    spare = set(reserves.parents(w))
    firsts = {c for k, v in w.members.items() if info[k].kind == "league" and info[k].tier == 1 for c in v
              if c in w.clubs and c not in spare and c != club}
    lowest = [c for c in w.members[low] if c in w.clubs and c not in spare]
    up = max(lowest, key=lambda c: (w.clubs[c].reputation, c))
    for k, a, b in ((top, club, up), (low, up, club)):
        w.members[k] = [b if c == a else c for c in w.members[k]]
    donors = [c for c in lowest if c != up]
    squad = sorted((w.players[p] for p in w.clubs[club].player_ids if not w.players[p].loan), key=lambda p: (-p.rating, p.id))
    gone, touched = [], {club}

    def move(p, to):
        w.clubs[p.club_id].player_ids.remove(p.id)
        w.clubs[to].player_ids.append(p.id)
        touched.update((p.club_id, to))
        p.club_id, p.number = to, None

    for p in squad[:LEAVERS]:
        homes = [c for c in firsts if c not in touched and len(w.clubs[c].player_ids) < 32]
        if not homes:
            break
        move(p, min(homes, key=lambda c: (abs(w.clubs[c].reputation + 1 - p.rating), c)))
        gone.append(p.name)
        # his place: an average player, of the same line if there is one, from the biggest squad of the new division
        for c in sorted(donors, key=lambda c: (-len(w.clubs[c].player_ids), c)):
            if len(w.clubs[c].player_ids) <= 18:
                break
            men = sorted((q for q in w.squad(c) if not q.loan), key=lambda q: (-q.rating, q.id))
            same = [q for q in men if q.position == p.position]
            if len(same) > 2:                      # (never their only goalkeepers)
                move(same[len(same) // 2], club)
                break
    for c in touched:
        w.clubs[c].reputation = strength(w, c)
        w.clubs[c].money = round(ratings.wage_from_rating(w.clubs[c].reputation) * 30, -3)
    return {"league": info[low].name, "gone": gone}


# ------------------------------------------------------------------------------------------------ the career
def setup(g, st, info: dict) -> str:
    """What the challenge needs to remember; returns what the first message adds."""
    from . import challenges as C
    key, w = st["id"], g.w
    if key == "little-brother":
        from .challenges import _World
        got = big_brother(w, C._CACHE["index"] if C._CACHE.get("world") is w else _World(w), g.user)
        st["city"], st["rival"] = got
    elif key in ("one-per-nation", "a-to-z"):
        st["signed"] = {}
    elif key == "sell-the-star":
        return f" This season's star: {_name_star(g, st)}."
    elif key == "relegated-giant" and info:
        first, more = info["gone"][:3], len(info["gone"]) - 3
        return f" You start in: {info['league']}. Gone: {', '.join(first)}" + (f" and {more} more." if more > 0 else ".")
    return ""


def _name_star(g, st) -> str:
    squad = [p for p in g.w.squad(st["club"]) if not p.loan]
    p = max(squad, key=lambda p: (p.rating, p.id))
    st["star"] = {"pid": p.id, "name": p.name}
    return p.name


def _star_gone(g, st) -> bool:
    """The star has left for good (a loan does not count)."""
    p = g.w.players.get(st["star"]["pid"])
    return p is None or p.retired or p.club_id != st["club"] and (p.loan or {}).get("from") != st["club"]


def _letter(name: str) -> str:
    word = (name.split() or [""])[-1]
    x = unicodedata.normalize("NFD", word)[:1].upper()
    return {"Ø": "O", "Ł": "L", "Đ": "D", "Þ": "T", "Æ": "A", "Œ": "O", "İ": "I"}.get(x, x)


def on_any_title(g, st, key: str, name: str, winner: str):
    """A title decided, whoever won it: two continental ones in a row."""
    from . import challenges as C, nations
    club = st["club"]
    if st["id"] not in B2B or C.MAIN_CONTINENTAL.get(key) != nations.conf_of_country(g.w.clubs[club].country):
        return
    if winner != club:
        if st["n"]:
            C._broken(g, st, f"{g.w.clubs[winner].name} have won the {name}. You need two in a row: the count starts again.")
        return
    C._count(st, st["n"] + 1)
    if st["n"] >= 2:
        C._win(g, st, f"{g.w.clubs[club].name} have won the {name} twice in a row.")


def on_title(g, st, name: str, league: bool, conf):
    """An official title of the challenge's club."""
    from . import challenges as C
    cid, me = st["id"], g.w.clubs[st["club"]].name
    if cid in _CONTINENT and conf:
        C._win(g, st, f"{me} are champions of {C.CONT_WORD[conf]}: the rebuild is complete.")
    elif cid in _LEAGUE and league:
        C._win(g, st, f"{me} have won the {name}: the rebuild is complete.")
    elif cid == "sell-the-star" and league and st["n"] >= STARS - 1 and _star_gone(g, st):
        C._count(st, st["n"] + 1)
        C._win(g, st, f"{me} have won the {name} without {st['star']['name']}, as every season without its star.")


def on_signing(g, st, entry: dict):
    """A player signed from outside, on loan or for good."""
    from . import challenges as C, nations
    cid, name, p = st["id"], entry["name"], g.w.players.get(entry["pid"])
    nation = nations.canonical(p.nationality) if p is not None else None
    if cid in ("one-per-nation", "a-to-z"):
        tag = nation if cid == "one-per-nation" else _letter(name)
        if not tag or cid == "a-to-z" and not "A" <= tag <= "Z":
            return
        if st["signed"].setdefault(tag, entry["pid"]) != entry["pid"]:
            C._fail(g, st, f"You signed {name}, a second player from {tag}." if cid == "one-per-nation" else
                    f"You signed {name}, a second player under the letter {tag}.")
    elif cid == "compatriots" and nation:
        home = g.w.clubs[st["club"]].country
        if nation != (nations.canonical(home) or home):
            C._fail(g, st, f"You signed {name}, from {nation}.")
    elif cid == "old-guard" and (entry.get("age") or OVER) < OVER:
        C._fail(g, st, f"You signed {name}, aged {entry['age']}.")


def on_season(g, st, comps, rankings, me, was: int, now: int, row: dict):
    """The club's season has closed: me is (division, place, competition) or None."""
    from . import challenges as C, messages
    cid, club = st["id"], g.w.clubs[st["club"]].name
    if cid == "realistic":
        size = next((len(r) for k, r in rankings.items() if me and st["club"] in r and g.w.comps[k].kind == "league"
                     and (g.w.comps[k].tier or 9) == me[0]), 0)
        half = bool(me and me[0] == 1 and me[1] <= size / 2)
        row["ok"] = half and st["net"] >= 0 and now <= was
        if now > was:
            C._fail(g, st, f"{club} are down.")
        elif row["ok"]:
            C._win(g, st, f"{club} are in the top half, and the books balance.")
    elif cid == "little-brother":
        them = C._place(g, comps, rankings, st["rival"])
        row["ok"] = bool(me) and me[:2] < (them or (99, 99))[:2]
        C._count(st, st["n"] + 1 if row["ok"] else 0)
        if st["n"] >= 2:
            C._win(g, st, f"Two seasons in a row above {g.w.clubs[st['rival']].name}: {st['city']} has a new big brother.")
    elif cid == "sell-the-star":
        row["ok"] = _star_gone(g, st)
        if not row["ok"]:
            C._fail(g, st, f"The season is over and {st['star']['name']} is still at the club.")
            return
        C._count(st, st["n"] + 1)
        star = _name_star(g, st)
        messages.note(g, "history", f"{star} is the best player in the squad, and must leave for good before the season ends.",
                      subject=f"This season's star: {star}", news=False, sender="The challenge")


def progress(g, st) -> dict:
    from . import challenges as C
    cid, n = st["id"], st["n"]
    if cid in B2B:
        return {"value": n, "of": 2, "text": f"{n} of 2 titles in a row"}
    if cid == "little-brother":
        return {"value": n, "of": 2, "text": f"{n} of 2 seasons in a row above {g.w.clubs[st['rival']].name}"}
    if cid == "one-per-nation":
        return {"text": f"Countries already used: {', '.join(sorted(st['signed']))}" if st["signed"] else "No signing yet"}
    if cid == "a-to-z":
        left = " ".join(x for x in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if x not in st["signed"])
        return {"text": f"Letters still free: {left}" if left else "Every letter has been used"}
    if cid == "sell-the-star":
        gone = "gone" if _star_gone(g, st) else "still at the club"
        return {"value": min(n, STARS), "of": STARS, "text": f"Stars gone: {n} · this season's star: {st['star']['name']}, {gone}"}
    if cid == "realistic":
        return {"text": f"Transfer balance since day one: {C._signed(st['net'])}"}
    return {}
