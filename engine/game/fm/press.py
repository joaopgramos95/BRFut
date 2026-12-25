"""Press conferences before and after the user's matches.

Two or three questions, picked from what is going on (the opponent, the table, a run of results, a derby, an injury, a
star left out, a referee's decision, the best and the worst of the match), each with answers of different tones. What is said is
read by everybody: the squad, the player it is about, the supporters, the board, and the disciplinary court when
it is about the referee. The effects are small, and add up over a season. Who does not go sends the assistant: nothing
is gained or lost.
"""
from __future__ import annotations

import random

from . import confidence as CF, mind, room

FINE_CHANCE = .30


def state(g) -> dict:
    s = getattr(g, "press", None)
    if not isinstance(s, dict):
        s = g.press = {"now": None, "done": [], "tone": {}}
    return s


def _key(f) -> str:
    return f"{f.date.isoformat()}|{f.home}|{f.away}"


# question id -> (text, [(answer, text)]). {n} the club, {o} the opponent, {p} a player, {c} the competition
Q = {
    "favourite": ("Everybody says you will win against {o}. Do you agree?", [
        ("humble", "{o} deserve respect. We will have to work for it."), ("sure", "Yes. We are better, and we will show it."),
        ("push", "I expect a win, and so do the players.")]),
    "underdog": ("Few people give you a chance against {o}. What do you tell the players?", [
        ("believe", "That matches are won on the pitch. I believe in them."), ("calm", "To enjoy it. Nobody expects anything from us."),
        ("fear", "To be careful: a bad day here can hurt.")]),
    "even": ("A close match, on paper. Where will it be decided?", [
        ("believe", "In our heads. We are ready."), ("humble", "In the details. {o} are a good side."), ("fans", "In the stands. We need our supporters today.")]),
    "derby": ("It is the derby. Is it a match like any other?", [
        ("fire", "No. We play for everybody who wears these colours."), ("calm", "Three points, like the others. Cool heads win derbies."),
        ("provoke", "{o} will find out who is bigger.")]),
    "final": ("The biggest match of the season. How is the group?", [
        ("believe", "Ready. They have earned this."), ("calm", "Calm. We prepare it as any other match."), ("push", "Second place is worth nothing.")]),
    "winning": ("You are on a good run. What is the secret?", [
        ("squad", "The players. All the credit is theirs."), ("humble", "We have won nothing yet."), ("me", "The ideas are working. People doubted them.")]),
    "losing": ("The results are not coming. Are you worried?", [
        ("protect", "The responsibility is mine, not the players'."), ("push", "Some of them have to give more."), ("calm", "The work is good. The results will come.")]),
    "job": ("There is talk about your future. Do you feel the board's support?", [
        ("calm", "I talk with the board every day. We are fine."), ("fight", "I have never run away from anything."), ("board_blame", "Ask them. I work with what I am given.")]),
    "benched": ("{p} has hardly played lately. What is going on?", [
        ("star_soon", "{p} is a great player and his chance will come."), ("star_work", "He knows what he has to do to play."), ("star_choice", "I pick the best eleven. It is nothing personal.")]),
    "hot": ("{p} is in great form. How far can he go?", [
        ("star_praise", "As far as he wants. It is a joy to coach him."), ("star_calm", "Let us not put pressure on him."), ("squad", "He shines because the whole side works.")]),
    "young": ("You have been giving {p} minutes. Is he ready?", [
        ("star_praise", "Age does not matter. He is ready."), ("star_calm", "Step by step. He is still learning."), ("star_more", "He still has a lot to prove.")]),
    "bad_pitch": ("The conditions will be difficult today. Does it change your plans?", [
        ("calm", "We adapt. A good side plays anywhere."), ("excuse", "You cannot play football on that."), ("fire", "Then it is a day for those who want it more.")]),
    "big_win": ("A great win. Was it the perfect match?", [
        ("squad", "Nearly. I am proud of them."), ("humble", "Tomorrow we start again from zero."), ("me", "It went exactly as I had planned.")]),
    "win": ("Three points. Are you satisfied?", [
        ("squad", "Very. The players gave everything."), ("push", "With the result. We can play much better."), ("fans", "The supporters carried us today.")]),
    "draw": ("A point won, or two lost?", [
        ("calm", "A fair result. We move on."), ("push", "Two lost. We must finish our chances."), ("squad", "A point won: they never gave up.")]),
    "loss": ("What went wrong today?", [
        ("protect", "I did. I got it wrong, not them."), ("push", "We were not good enough. I will not hide it."), ("luck", "Football. On another day we win this.")]),
    "thrashed": ("A heavy defeat. What do you say to the supporters?", [
        ("sorry", "That I am sorry. They deserve better."), ("push", "That some players will not start next week."), ("protect", "That it is on me, all of it.")]),
    "ref": ("The referee had a big say today. Your view?", [
        ("ref_quiet", "I do not talk about referees."), ("ref_say", "Everybody saw it. He got it wrong."), ("ref_rage", "It was a disgrace. We were robbed.")]),
    "ref_red": ("{p} was sent off. Was it fair?", [
        ("star_defend", "No. I will stand by him."), ("star_blame", "He let the side down."), ("ref_quiet", "I have to see it again.")]),
    "motm": ("{p} was the best on the pitch. A word on him?", [
        ("star_praise", "Magnificent. He is a special player."), ("star_calm", "Good, but he can do even more."), ("squad", "It was a team performance.")]),
    "flop": ("{p} had a difficult day. Will he keep his place?", [
        ("star_defend", "One bad day changes nothing. I trust him."), ("star_work", "Everybody has to earn the shirt."), ("star_calm", "We will talk, he and I, not here.")]),
}
HEAD = {"sure": "“We are better than {o}”", "provoke": "“{o} will find out who is bigger”", "ref_rage": "“We were robbed”", "ref_say": "“The referee got it wrong”",
        "me": "“It went as I had planned”", "protect": "“It is on me”", "sorry": "“The supporters deserve better”", "push": "“They have to give more”",
        "star_praise": "“{p} is special”", "star_blame": "“{p} let us down”", "board_blame": "“Ask the board”", "excuse": "“You cannot play football on that”",
        "believe": "“I believe in them”", "fire": "“We play for these colours”"}


def _fixture_ctx(g, f) -> dict:
    opp = f.away if f.home == g.user else f.home
    return {"o": g.w.clubs[opp].name if opp in g.w.clubs else "", "n": g.w.clubs[g.user].name, "opp": opp}


def _run(g, n=5) -> list:
    """The user's last results, latest first: 1, 0.5, 0."""
    ms = sorted((f for c in g.comps.values() for f in c.fixtures if f.played and g.user in (f.home, f.away)), key=lambda f: f.date, reverse=True)[:n]
    out = []
    for f in ms:
        a, b = (f.home_goals, f.away_goals) if f.home == g.user else (f.away_goals, f.home_goals)
        out.append(1.0 if a > b else .5 if a == b else 0.0)
    return out


def before(g, f):
    """The questions before a match, or None when it has been held (or it is not a match with one)."""
    s = state(g)
    if f is None or f.comp in (None, "FRIENDLY") or g.user not in (f.home, f.away) or f.comp not in g.comps:
        return None
    k = "pre|" + _key(f)
    if k in s["done"]:
        return None
    if s["now"] and s["now"]["key"] == k:
        return s["now"]
    from . import bigday, rivalry, weather
    ctx = _fixture_ctx(g, f)
    comp = g.comps[f.comp]
    r = random.Random(k)
    gap = g.w.clubs[g.user].reputation - g.w.clubs[ctx["opp"]].reputation + (1.5 if f.home == g.user else -1.5)
    qs, pool = [], []
    big = bigday.bigness(g, comp, f)
    if rivalry.rating(g.w, f.home, f.away) >= 6:
        qs.append(("derby", None))
    elif big >= 1:
        qs.append(("final", None))
    else:
        qs.append(("favourite" if gap >= 5 else "underdog" if gap <= -5 else "even", None))
    run = _run(g)
    if len(run) >= 4 and sum(run[:4]) >= 3.5:
        pool.append(("winning", None))
    if len(run) >= 4 and sum(run[:4]) <= 1:
        pool.append(("losing", None))
    if CF.state(g)["board"] < 34:
        pool.append(("job", None))
    squad = g.w.squad(g.user)
    out = [p for p in squad if p.available and (room.share(g, p) is not None) and room.share(g, p) < room.expected(g, p, squad) - .35 and room.role(g, p, squad) in ("star", "important", "regular")]
    if out:
        pool.append(("benched", max(out, key=lambda p: p.rating)))
    hot = [p for p in squad if p.season_stats.get("apps", 0) >= 6 and room.form(p) and room.form(p) >= 7.0]
    if hot:
        pool.append(("hot", max(hot, key=room.form)))
    kids = [p for p in squad if (p.age or 30) <= 20 and p.season_stats.get("minutes", 0) >= 400]
    if kids:
        pool.append(("young", r.choice(kids)))
    w = weather.of_match(g, comp, f)
    if w and (w["kind"] in ("storm", "snow", "heat") or w["pitch"] < 40 and not w["turf"]):
        pool.append(("bad_pitch", None))
    r.shuffle(pool)
    s["now"] = _make(g, k, "pre", ctx, qs + pool[:2 if len(pool) > 1 else 1])
    return s["now"]


def after(g, f, m, res):
    """Once a match is over: the questions wait for the user (or lapse with the next match)."""
    s = state(g)
    if f.comp in (None, "FRIENDLY") or f.comp not in g.comps or getattr(g, "replay", None):
        return
    k = "post|" + _key(f)
    ctx = _fixture_ctx(g, f)
    i = 0 if f.home == g.user else 1
    a, b = m.sides[i].goals, m.sides[1 - i].goals
    qs = [("big_win" if a - b >= 3 else "win" if a > b else "draw" if a == b else "thrashed" if b - a >= 3 else "loss", None)]
    pool = []
    club = m.sides[i].club
    against = sum(1 for e in m.events if e[2] == "nogoal" and e[1] == club) + sum(1 for e in m.events if e[2] == "var" and e[4] in ("pen_on",) and e[1] != club) + \
        sum(1 for e in m.events if e[2] == "var" and e[4] == "pen_off" and e[1] == club) + sum(1 for e in m.events if e[2] == "appeal" and e[1] == club)
    if against and a <= b:
        pool.append(("ref", None))
    mine = {p.id: p for p in g.w.squad(g.user)}
    red = next((mine[x] for x in res.reds if x in mine), None)
    if red:
        pool.insert(0, ("ref_red", red))
    rated = [(res.ratings.get(x, 0), p) for x, p in mine.items() if res.player_minutes.get(x, 0) >= 45]
    if rated:
        best, worst = max(rated, key=lambda x: x[0]), min(rated, key=lambda x: x[0])
        if best[0] >= 7.7:
            pool.append(("motm", best[1]))
        if worst[0] <= 5.6 and a < b:
            pool.append(("flop", worst[1]))
    s["now"] = _make(g, k, "post", ctx, qs + pool[:2])


def _make(g, key: str, when: str, ctx: dict, qs: list) -> dict:
    out = []
    for q, p in qs:
        text, answers = Q[q]
        c = dict(ctx, p=p.name if p else "")
        out.append({"q": q, "pid": p.id if p else None, "text": text.format(**{k: v for k, v in c.items() if k != "opp"}),
                    "answers": [[k, t.format(**{x: v for x, v in c.items() if x != "opp"})] for k, t in answers], "said": None})
    return {"key": key, "when": when, "date": g.date.isoformat(), "opp": ctx["opp"], "o": ctx["o"], "qs": out, "i": 0, "effects": []}


def say(g, choice: str) -> dict:
    """The answer to the question on the table."""
    s = state(g)
    n = s["now"]
    if not n or n["i"] >= len(n["qs"]):
        return {"ok": False, "msg": "The conference is over."}
    q = n["qs"][n["i"]]
    if choice not in {a[0] for a in q["answers"]}:
        return {"ok": False, "msg": "Pick an answer."}
    q["said"] = choice
    n["i"] += 1
    s["tone"][choice] = s["tone"].get(choice, 0) + 1
    felt = _effects(g, n, q, choice)
    n["effects"] += felt
    if n["i"] >= len(n["qs"]):
        _close(g, n)
    return {"ok": True, "msg": "", "felt": felt}


def skip(g) -> dict:
    s = state(g)
    if s["now"]:
        s["done"] = (s["done"] + [s["now"]["key"]])[-40:]
        s["now"] = None
    return {"ok": True, "msg": "Your assistant faces the press."}


def _close(g, n):
    s = state(g)
    s["done"] = (s["done"] + [n["key"]])[-40:]
    loud = next((q for q in n["qs"] if q["said"] in HEAD), None)
    if loud:
        from . import jobs
        name = jobs.career(g).get("name") or g.w.clubs[g.user].name
        p = g.w.players.get(loud["pid"]) if loud["pid"] else None
        g.news.append(f"{g.date}: {name}: {HEAD[loud['said']].format(o=n['o'], p=p.name if p else '')}.")


def _effects(g, n, q, k: str) -> list:
    """What an answer does; a list of short lines for the page."""
    c = CF.state(g)
    squad = [p for p in g.w.squad(g.user)]
    p = g.w.players.get(q["pid"]) if q["pid"] else None
    out = []
    worn = 1.0 / (1 + .12 * max(0, state(g)["tone"].get(k, 0) - 4))           # the same line every week wears out

    def team(d, by=None):
        for x in squad:
            e = d * worn * (1.0 if by is None else .5 + mind.get(x, by) / 100.0)
            x.morale = max(5.0, min(95.0, x.morale + e))
        out.append(["squad", 1 if d > 0 else -1])

    def move(who, d):
        CF._move(c, who, d * worn)
        out.append([who, 1 if d > 0 else -1])

    def him(d, why="press"):
        if p is not None and p.club_id == g.user:
            room.move(g, p, d, why if d > 0 else "press_bad")
            p.morale = max(5.0, min(95.0, p.morale + .8 * d))
            out.append(["player", 1 if d > 0 else -1, p.name])
    low = sum(x.morale for x in squad) / max(1, len(squad)) < 48
    if k == "believe":
        team(1.0, "determination")
    elif k == "humble":
        move("board", .5)
    elif k == "sure":
        move("fans", .9)
        team(.4 if n["when"] == "pre" else 0.3, "ambition")
        n["promise"] = True
    elif k == "push":
        hard = sum(1 if mind.get(x, "professionalism") >= 50 else -1 for x in squad)
        team(.7 if hard > 0 and not low else -.9)
    elif k == "calm":
        team(.5, "temperament")
    elif k == "fear":
        team(-.7)
        move("fans", -.5)
    elif k == "fans":
        move("fans", 1.1)
    elif k == "fire":
        team(.8, "determination")
        move("fans", .8)
    elif k == "provoke":
        move("fans", 1.3)
        move("board", -.5)
        n["promise"] = True
    elif k == "squad":
        team(.9)
    elif k == "me":
        team(-.6)
        move("board", .6)
    elif k == "protect":
        team(1.1)
        move("fans", -.4)
    elif k == "fight":
        move("fans", .7)
    elif k == "board_blame":
        move("board", -2.2)
        move("fans", .8)
    elif k == "excuse":
        move("fans", -.6)
    elif k == "luck":
        move("fans", -.6)
        team(.3)
    elif k == "sorry":
        move("fans", 1.4)
    elif k == "ref_quiet":
        move("board", .4)
    elif k in ("ref_say", "ref_rage"):
        move("fans", .9 if k == "ref_say" else 1.5)
        team(.5)
        if g.rng.random() < FINE_CHANCE * (1.0 if k == "ref_say" else 2.4):
            club = g.w.clubs[g.user]
            from .transfers import wage_bill
            x = round(max(500.0, wage_bill(g, g.user) * (.0004 if k == "ref_say" else .001)), -2)
            club.money -= x
            from . import messages
            messages.post(g, "competitions", "A fine for your words", f"The disciplinary court fines you {room.eur(x)} for what you said about the referee.")
            out.append(["fine", -1])
    elif k in ("star_praise", "star_soon"):
        him(3.5 if k == "star_praise" else 3.0)
        if k == "star_soon" and p is not None:
            pass
    elif k == "star_calm":
        him(.8)
    elif k == "star_more":
        him(1.0 if p is not None and mind.get(p, "determination") >= 60 else -2.0)
    elif k == "star_work":
        him(.6 if p is not None and mind.get(p, "professionalism") >= 62 else -3.0)
    elif k == "star_choice":
        him(-1.5)
    elif k == "star_defend":
        him(4.0)
    elif k == "star_blame":
        him(-6.0)
        team(-.4)
    return out


def result(g, won: bool, lost: bool):
    """What was promised before the match, measured by it."""
    s = state(g)
    n = s["now"]
    if n and n["when"] == "pre" and n.get("promise") and (won or lost):
        CF._move(CF.state(g), "fans", 1.0 if won else -1.8)


def to_json(g) -> dict:
    n = state(g)["now"]
    if not n:
        return {"now": None}
    over = n["i"] >= len(n["qs"])
    return {"now": {"when": n["when"], "opp": n["o"], "date": n["date"], "i": n["i"], "n": len(n["qs"]), "over": over,
                    "q": None if over else {k: n["qs"][n["i"]][k] for k in ("text", "answers", "pid")},
                    "effects": n["effects"], "said": [[q["text"], next((a[1] for a in q["answers"] if a[0] == q["said"]), "")] for q in n["qs"] if q["said"]]}}
