"""A title won: the board's (or the federation's) jubilant message, and the celebration on screen.

title_won(g, ...) is called by jobs.bank_titles (club titles) and natjob.tournament_over (national titles). It posts
the message and queues the celebration; /api/state hands the recent ones to the page (celebrations(g)), which plays
each once (confetti, fireworks, "Champions!" with the badge; static/celebrate.js) and remembers it was played.
"""
from __future__ import annotations

from datetime import date

from . import history as H

KEEP_DAYS = 10            # a celebration not yet seen is still played this many days after the title


def _kind(name: str, kind: str) -> str:
    n = name.lower()
    if kind == "national":
        return "world" if "world cup" in n else "national"
    if "intercontinental" in n or "club world cup" in n:
        return "world"
    if any(x in n for x in H.SUPER):
        return "super"
    if kind == "continental":
        return "continental"
    if kind == "state":
        return "state"
    if kind in ("league", "pool"):
        return "league"
    return "cup"


def _nth(n: int) -> str:
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


def _final_today(g, comp_id: str):
    """The user's final of this competition played today, from the history record (None if not a final today)."""
    today = g.date.isoformat()
    for m in H.state(g)["matches"].values():
        if m["date"] == today and m.get("user") is not None and m.get("final") and str(m["comp"]).split("#")[0] == comp_id.split("#")[0]:
            return m
    return None


def _final_line(g, m) -> str:
    """The final in one or two sentences, from the user's side."""
    if m is None:
        return ""
    k = m["user"]
    mine, theirs = (m["hg"], m["ag"]) if k == 0 else (m["ag"], m["hg"])
    opp = m["away_name"] if k == 0 else m["home_name"]
    tags = dict(m.get("tags", []))
    score = f"{mine}–{theirs} against {opp}"
    if m.get("pens"):
        p = m["pens"] if k == 0 else m["pens"][::-1]
        return f"{score}, and then {p[0]}–{p[1]} from the spot. My heart is still racing."
    if "comeback" in tags:
        import re
        n = re.search(r"from (\d+) down", tags["comeback"])
        n = {2: "two", 3: "three", 4: "four", 5: "five"}.get(int(n.group(1)), n.group(1)) if n else "two"
        s = f"{score}, from {n} goals down! Nobody in this boardroom will ever forget it"
        if "late winner" in tags:
            s += f", and {tags['late winner']}"
        return s + "."
    if "late winner" in tags:
        return f"{score}, and {tags['late winner']}! I nearly fell out of my seat."
    if mine - theirs >= 3:
        return f"{score}! A final won in style: there was never any doubt."
    if mine - theirs == 1:
        return f"{score}. We suffered, we held on, and we won."
    return f"{score}."


OPEN = {
    "league": ["CHAMPIONS! CHAMPIONS! I can hardly type this for shaking.",
               "We are the champions! The whole board is on its feet.",
               "The title is ours! I have been in the directors' box for years and I have never felt anything like this."],
    "cup": ["The cup is ours!", "We have done it, the cup is coming home!", "What a day for this club: the cup is ours!"],
    "continental": ["We have conquered the continent!", "Champions of the continent: say it slowly, and say it again!",
                    "I am writing this with tears in my eyes."],
    "world": ["CHAMPIONS OF THE WORLD!", "The best club on the planet: that is us now!", "The world is ours!"],
    "super": ["Another trophy for the cabinet, and how sweet it is!", "The super cup is ours!", "One more for the collection!"],
    "state": ["The state is ours!", "Champions of the state!", "The state title belongs to us!"],
}
BODY = {
    "league": "A whole season of sweat, and {The} belongs to us. Every point, every late night, every argument about the "
              "line-up: worth it. The city will not sleep tonight and nor will I.",
    "cup": "We lift {the}! Every round, every trip, every nervous minute was worth it for this moment.",
    "continental": "{The}! The biggest clubs on the continent stood in our way and we beat them all. "
                   "This club's name will be spoken with respect in every stadium from now on.",
    "world": "{The}! Our name goes around the globe tonight. I never dreamed I would see this from our directors' box.",
    "super": "{The} belongs to us. Some will call it a small trophy. Not in this boardroom: a final won is a final won!",
    "state": "{The} belongs to us. Our rivals will have to hear about this all year long, and they will!",
}
CLOSE = ["The champagne is on ice and the whole board wants to shake your hand. Thank you, boss!",
         "On behalf of the whole board: thank you. Tonight we celebrate, tomorrow we want more!",
         "The supporters are already in the streets. Go and join them: you have earned it. Thank you!",
         "The board is proud, the fans are delirious, and this club is yours tonight. Thank you, coach!"]


def club_message(g, key: str, name: str, comp_kind: str, club: str) -> tuple[str, str]:
    k = _kind(name, comp_kind)
    cname = g.w.clubs[club].name if club in g.w.clubs else club
    seed = f"{g.year}|{key}|{club}"
    full = name if str(g.year) in name else f"{name} {g.year}"
    the = H.the(full)
    body = BODY[k].format(the=the, The=the[:1].upper() + the[1:])
    text = H.pick(OPEN[k], seed) + " " + body
    line = _final_line(g, _final_today(g, key))
    if line:
        text += " " + line
    from . import jobs
    same = [t for t in jobs.career(g).get("titles", []) if t.get("cid") == key and t.get("club_id") == club]
    if len(same) >= 2:
        text += f" That is your {_nth(len(same))} {name.split(' ' + str(g.year))[0]} with {cname}."
    text += " " + H.pick(CLOSE, seed + "c")
    subject = {"league": "CHAMPIONS!", "continental": "KINGS OF THE CONTINENT!", "world": "CHAMPIONS OF THE WORLD!"}.get(k, "Trophy!") + f" {name}"
    return subject, text


def national_message(g, t, nation_name: str) -> tuple[str, str]:
    k = _kind(t.name, "national")
    seed = f"{t.id}|{nation_name}"
    opens = ["The whole country is celebrating!", "A nation on its feet!", "History! The country is in the streets!"]
    text = (H.pick(opens, seed) + f" {nation_name} are {'champions of the world' if k == 'world' else 'champions'}: the "
            f"{t.name} is ours. Millions watched, millions believed, and you delivered.")
    line = _final_line(g, _final_today(g, t.comp.id))
    if line:
        text += " " + line
    text += " On behalf of the federation and of every supporter: thank you, coach!"
    return (f"{'CHAMPIONS OF THE WORLD!' if k == 'world' else 'CHAMPIONS!'} {t.name}"), text


def queue(g, key: str, name: str, team: str, badge: str | None, flag: str | None = None, big: bool = False):
    q = getattr(g, "celebrations", None)
    if q is None:
        q = g.celebrations = []
    q.append({"id": f"{g.date.isoformat()}|{key}|{team}", "date": g.date.isoformat(), "comp": name,
              "team": team, "badge": badge, "flag": flag, "big": big})
    del q[:-10]


def celebrations(g) -> list:
    """The titles of the last few days, for the page to celebrate (each once: the page remembers what it played)."""
    out = []
    for c in getattr(g, "celebrations", []) or []:
        try:
            if (g.date - date.fromisoformat(c["date"])).days <= KEEP_DAYS:
                out.append(c)
        except ValueError:
            pass
    return out


def title_won(g, key: str, name: str, comp_kind: str, club: str):
    from . import messages
    subject, text = club_message(g, key, name, comp_kind, club)
    messages.note(g, "competitions", text, subject=subject, news=False, sender="The club president")
    g.news.append(f"{g.date}: {name} won!")
    c = g.w.clubs.get(club)
    queue(g, key, name, c.name if c else club, f"/img/badge?club={club}" if c is not None and c.badge else None,
          big=_kind(name, comp_kind) in ("league", "continental", "world"))
