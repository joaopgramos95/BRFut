"""The coaching staff: an assistant manager and coaches by area, hired and dismissed by the user.

Every post has somebody: until the user hires one, the club's usual man, worth USUAL stars. A better one shows:

  assistant   the dressing room (players come round to the manager a little faster), the styles of play are learned faster,
              and his advice before matches is better
  fitness     legs come back faster, fewer training injuries
  technique, attack, defence, keepers     what they coach grows faster (fm/development.py)
  setpieces   corners and free kicks (the side's dead balls)
  youth       the academy's juniors grow faster

Stars go from 1 to 5; candidates change every month; they cost a fee and a wage, paid by the month. All are made up, like the
scouts.
"""
from __future__ import annotations

import random

USUAL = 2.0
POSTS = {"assistant": "Assistant manager", "fitness": "Fitness coach", "technique": "Technique coach", "attack": "Attack coach",
         "defence": "Defence coach", "keepers": "Goalkeeping coach", "setpieces": "Set-piece coach", "youth": "Youth coach"}
WHAT = {"assistant": "The dressing room, and how fast the squad learns a style of play", "fitness": "Energy comes back faster; fewer training injuries",
        "technique": "Passing, dribbling and ball control", "attack": "Finishing, movement and crossing", "defence": "Marking, tackling and duels in the air",
        "keepers": "The goalkeepers", "setpieces": "Corners and free kicks", "youth": "The academy's juniors"}
AREA = {"technique": ("technique", "passing"), "attack": ("shooting", "pace"), "defence": ("defending", "aerial", "physical"),
        "fitness": ("stamina",), "keepers": ("goalkeeping",)}
GROWTH = .07                 # a star above the usual: growth of what he coaches
TEMPER = ("Calm", "Demanding", "Close to the players", "Meticulous", "Old school", "Full of ideas")


def state(g) -> dict:
    s = getattr(g, "staff", None)
    if not isinstance(s, dict) or s.get("club") != g.user:
        s = g.staff = {"club": g.user, "posts": {}, "cand": [], "month": "", "seq": 0}
    return s


def stars(g, post: str) -> float:
    s = getattr(g, "staff", None)
    if not isinstance(s, dict) or s.get("club") != g.user:
        return USUAL
    x = s["posts"].get(post)
    return x["stars"] if x else USUAL


def edge(g, post: str) -> float:
    """Stars above (or below) the usual man."""
    return stars(g, post) - USUAL


def wage_of(g, post: str, st: float) -> float:
    from .women import scale
    c = g.w.clubs[g.user]
    k = scale(g) * (1.6 if post == "assistant" else 1.0) * (.35 + max(0.0, c.reputation - 45) / 25.0)
    return round(14000 * k * st ** 1.9, -3 if k > .3 else -2)


def candidates(g) -> list:
    from .academy import _nation_of, junior_name
    from .scouting import _countries
    s = state(g)
    month = g.date.strftime("%Y-%m")
    if s["month"] != month or not s["cand"]:
        rng = random.Random(f"staff|{month}|{g.user}")
        c, out = g.w.clubs[g.user], []
        top = max(2.5, min(5.0, 1.6 + c.reputation / 24.0))
        for post in POSTS:
            for _ in range(2):
                st = round(2 * max(1.0, min(top, rng.triangular(1.0, 5.0, 2.4)))) / 2
                nation = _nation_of(g, c) if rng.random() < .7 else rng.choice(_countries(g))
                s["seq"] += 1
                w = wage_of(g, post, st)
                out.append({"id": f"C{s['seq']}", "post": post, "name": junior_name(g, nation, rng), "nat": nation, "age": rng.randint(33, 63),
                            "stars": st, "wage": w, "fee": round(w / 4, -3 if w > 20000 else -2), "temper": rng.choice(TEMPER)})
        s["cand"], s["month"] = out, month
    return s["cand"]


def hire(g, cid: str) -> dict:
    from .transfers import eur
    s = state(g)
    x = next((x for x in candidates(g) if x["id"] == cid), None)
    if not x:
        return {"ok": False, "msg": "That coach has found another club."}
    c = g.w.clubs[g.user]
    if c.money < x["fee"]:
        return {"ok": False, "msg": f"You need {eur(x['fee'])} to sign him."}
    old = s["posts"].get(x["post"])
    c.money -= x["fee"] + (old["wage"] / 4 if old else 0)
    s["cand"].remove(x)
    s["posts"][x["post"]] = dict(x, hired=g.date.isoformat())
    return {"ok": True, "msg": f"{x['name']} joins the staff ({eur(x['fee'])}, then {eur(x['wage'])} a year)."
            + (f" {old['name']} leaves with {eur(old['wage'] / 4)}." if old else "")}


def fire(g, post: str) -> dict:
    from .transfers import eur
    s = state(g)
    x = s["posts"].pop(post, None)
    if not x:
        return {"ok": False, "msg": "Nobody to dismiss there."}
    g.w.clubs[g.user].money -= x["wage"] / 4
    return {"ok": True, "msg": f"{x['name']} leaves the club with {eur(x['wage'] / 4)}."}


def monthly(g):
    if not g.user:
        return
    g.w.clubs[g.user].money -= sum(x["wage"] for x in state(g)["posts"].values()) / 12.0


def weekly(g):
    """A good assistant brings the players closer to the manager; a poor one the other way."""
    g.w.clubs[g.user].training["care"] = round(1 - .10 * edge(g, "fitness"), 3)
    e = edge(g, "assistant")
    if not e or not g.user:
        return
    from . import room
    for p in g.w.squad(g.user):
        v = room.rel(g, p)
        if e > 0 and v < 70 or e < 0 and v > 35:
            room.move(g, p, .12 * e)


def learn(g) -> float:
    """How fast the squad learns a style of play."""
    return 1 + .12 * edge(g, "assistant")


def growth(g) -> dict:
    """attribute -> how much faster it grows with these coaches."""
    out = {}
    for post, attrs in AREA.items():
        e = edge(g, post)
        if e:
            for a in attrs:
                out[a] = 1 + GROWTH * e
    return out


def to_json(g) -> dict:
    s = state(g)
    c = candidates(g)
    return {"posts": [{"id": k, "label": v, "what": WHAT[k], "now": s["posts"].get(k), "usual": USUAL, "cand": [x for x in c if x["post"] == k]}
                      for k, v in POSTS.items()], "wages": sum(x["wage"] for x in s["posts"].values()), "money": round(g.w.clubs[g.user].money)}
