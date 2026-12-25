"""The routes of the newer screens: the tactics board, chemistry and captain, the dressing room, the training by the day, staff, money,
vision, partners, members, the new ground and the pitch, press conferences, deadline day, draws, the week's and month's awards,
U20 national teams, the reserve league and similar players. get() and post() return None for a path that is not theirs."""
from __future__ import annotations

from .. import budgets, camp, chemistry, clauses, deadline, members, mind, partners, press, resleague, room, roundup, staff, stadium, tactics as TB, u20nat, vision, weather


# ------------------------------------------------------------------------------------------------ the board
def _tactic(g, nat):
    """(the Tactic shown, how to store a board on it) for the club ("" or "second"), the national team or the U20 side."""
    if nat == "u20":
        from .. import u20
        return u20.tactic(g), lambda b: u20.state(g)["tactic"].__setitem__("board", b)
    if nat in ("nat", True):
        from .. import natjob
        s = natjob.state(g)
        return natjob.tactic(g, natjob.squad_players(g)), lambda b: s.__setitem__("tactic", dict(s.get("tactic") or {}, board=b))
    t = g.tactic(g.user)
    return t, lambda b: setattr(t, "board", b)


def board_json(g, nat="", server=None) -> dict:
    from . import live
    key = {"u20": "u20", "nat": True, "second": "second"}.get(nat, False)
    lj = live.lineup_json(g, key)
    t, _ = _tactic(g, nat)
    board = TB.clean(getattr(t, "board", None))
    P = {}
    for x in lj["slots"]:
        if x:
            p = next((q for q in live._pool(g, key) if q.id == x["id"]), None)
            if p is not None:
                P[x["id"]] = p
    suits = {}
    for i, x in enumerate(lj["slots"]):
        slot = lj["roles"][i]
        if x and x["id"] in P:
            suits[i] = {"on": {r: round(TB.suits(P[x["id"]], r)) for r in TB.roles_for(slot)},
                        "off": {r: round(TB.suits(P[x["id"]], r, True)) for r in TB.roles_for(slot, True)}}
    out = {"board": board, "options": _options(), "formation": lj["formation"], "style": lj["style"], "roles": lj["roles"],
           "slots": [{k: x.get(k) for k in ("id", "name", "num", "pos", "rating")} if x else None for x in lj["slots"]], "suits": suits, "nat": nat,
           "book": [{"name": b["name"], "formation": b["formation"], "style": b["style"]} for b in TB.book(g)], "opp": None, "chem": None}
    if not nat or nat == "second":
        f = g.next_user_fixture()
        if f is not None and f.home in g.w.clubs and f.away in g.w.clubs and g.user in (f.home, f.away) and f.comp in g.comps:
            opp = f.away if f.home == g.user else f.home
            lu = g.lineup(opp, g.user, home=f.home != g.user)
            out["opp"] = {"name": g.w.clubs[opp].name, "formation": lu.tactic.formation,
                          "players": [{"id": p.id, "name": p.name, "pos": r, "rating": round(p.rating)} for p, r in lu.starters if r != "GK"]}
        if not nat:
            out["squad"] = [{"id": p.id, "name": p.name, "lead": mind.get(p, "leadership")} for p in g.w.squad(g.user)]
            out["chem"] = chemistry.to_json(g, [(P[x["id"]], lj["roles"][i]) for i, x in enumerate(lj["slots"]) if x and x["id"] in P])
    return out


def live_board(g) -> dict:
    """The board of the user's side in the match being played."""
    from . import live
    lv = getattr(g, "live", None)
    if not lv:
        return {"none": True}
    x = lv["games"][lv["user"]]
    m = x["m"]
    i = live.game_detail(g, lv["user"])["mine"]
    s, o = m.sides[i], m.sides[1 - i]
    t = s.lineup.tactic
    row = lambda p, r: {"id": p.id, "name": p.name, "num": p.number, "pos": r, "rating": round(p.rating)}
    suits = {k: {"on": {a: round(TB.suits(p, a)) for a in TB.roles_for(r)}, "off": {a: round(TB.suits(p, a, True)) for a in TB.roles_for(r, True)}} for k, (p, r) in enumerate(s.on)}
    return {"board": TB.clean(getattr(t, "board", None)), "options": _options(), "formation": t.formation, "style": t.style, "roles": [r for _, r in s.on],
            "slots": [row(p, r) for p, r in s.on], "suits": suits, "nat": "", "book": [], "chem": None,
            "opp": {"name": _team_name(g, o.club), "formation": o.lineup.tactic.formation, "players": [row(p, r) for p, r in o.on if r != "GK"]}}


def _team_name(g, cid) -> str:
    from . import live
    return live.team_name(g, cid)


def _options() -> dict:
    from ..positions import FORMATION_SLOTS
    return {**TB.options(), "slots": FORMATION_SLOTS}


def _board_post(g, path, body):
    nat = body.get("nat") or ""
    t, put = _tactic(g, nat)
    if path == "/api/board":
        from . import live
        key = {"u20": "u20", "nat": True, "second": "second"}.get(nat, False)
        put(TB.clean(body.get("board"), {p.id for p in live._pool(g, key)}) or None)
        return {"ok": True}
    if path == "/api/board/save":
        ul = getattr(g, "user_lineup", None) if not nat else None
        msg = TB.save_as(g, body.get("name", ""), t, ul)
        return {"ok": not msg, "msg": msg or "Tactic saved."}
    if path == "/api/board/delete":
        TB.delete(g, body.get("name", ""))
        return {"ok": True, "msg": "Tactic deleted."}
    if path == "/api/board/load":
        row = TB.find(g, body.get("name", ""))
        if not row:
            return {"ok": False, "msg": "That tactic is no longer in the book."}
        from . import live
        if nat == "u20":
            from .. import u20
            u20.state(g)["tactic"].update(formation=row["formation"], style=row["style"], marking=row["marking"], board=row["board"] or None)
        elif nat == "nat":
            from .. import natjob
            natjob.state(g)["tactic"] = {"formation": row["formation"], "style": row["style"], "marking": row["marking"], "board": row["board"] or None}
        else:
            t.formation, t.style, t.marking, t.board = row["formation"], row["style"], row["marking"], row["board"] or None
            g.w.clubs[g.user].familiarity.setdefault(t.style, 0.5)
        live.rearrange_for_formation(g, **({"nat": {"nat": True}.get(nat, nat)} if nat else {}))
        ul = getattr(g, "user_lineup", None)
        if not nat and ul and row.get("pos") and row.get("slot_roles"):
            ul["pos"], ul["slot_roles"] = row["pos"], row["slot_roles"]
        return {"ok": True, "msg": f"{row['name']}: loaded."}
    return None


# ------------------------------------------------------------------------------------------------ similar players
def similar(g, pid: str, server) -> dict:
    """The players most like him: the same place on the pitch, attributes of the same shape and level."""
    from .. import positions, transfers
    p = g.w.players.get(pid)
    if p is None:
        return {"error": "unknown player"}
    pos = positions.detail(p)
    keys = [k for k in p.attrs if p.position == "GK" or k != "goalkeeping"]
    sub = (p.ea or {}).get("sub") or {}
    deep = [k for k in sub if (p.position == "GK") == k.startswith("goalkeeping") or p.position == "GK" and k.startswith("movement")]
    rows = []
    for q in g.w.players.values():
        if q.id == pid or q.retired or q.position != p.position or abs(q.rating - p.rating) > 6 or getattr(q, "frozen", False):
            continue
        qp = positions.detail(q)
        near = 0 if qp == pos else 2.0 if pos in positions.alts(q) or qp in positions.alts(p) else 5.0
        qs = (q.ea or {}).get("sub") or {}
        if deep and qs:
            d = sum(abs(sub[k] - qs.get(k, 50)) for k in deep) / len(deep)
        else:
            d = sum(abs(p.attrs[k] - q.attrs.get(k, 40)) for k in keys) / len(keys) * 1.2
        d += near + .5 * abs(q.rating - p.rating) + (1.2 if ((p.ea or {}).get("foot") or "") != ((q.ea or {}).get("foot") or "") else 0)
        rows.append((d, q))
    rows.sort(key=lambda x: (x[0], x[1].id))
    out = []
    for d, q in rows[:40]:
        c = g.w.clubs.get(q.club_id)
        out.append({"id": q.id, "name": q.name, "pos": positions.detail(q), "age": q.age, "nat": q.nationality, "rating": round(q.rating), "value": round(transfers.value(q)),
                    "wage": q.wage, "like": max(1, round(100 - 3.4 * d)), "club": server.club_json(c.id) if c else None, "mine": q.club_id == g.user, "until": q.contract_until})
    return {"player": {"id": p.id, "name": p.name, "pos": pos, "age": p.age, "rating": round(p.rating)}, "rows": out}


def person(g, pid: str) -> dict:
    """The other side of a player's card: his head, his character, his place in the squad."""
    from .. import positions
    p = g.w.players.get(pid)
    if p is None:
        return {"error": "unknown player"}
    mine = p.club_id == g.user and bool(g.user)
    out = {"id": pid, "mine": mine, "mind": mind.to_json(p, full=mine), "learned": list(getattr(p, "learned", None) or ())}
    if mine:
        a = chemistry.armband(g)
        out.update(room=room.player_json(g, p), roles=[[k, v[0], v[2]] for k, v in room.ROLES.items()], captain=a["captain"] == pid, vice=a["vice"] == pid,
                   talks=[list(x) for x in room.TALKS], own=camp.own(g, pid), partners=[[c, g.w.clubs[c].name] for c in partners.offers(g, p)] if not p.loan else [])
    elif g.user and pid in room.relations(g):
        out["known"] = room.word(room.rel(g, p))
    o = next((x for x in clauses.owed(g) if x["kind"] == "buyback" and x["pid"] == pid and x["to"] == g.user), None)
    out["buyback"] = o["amount"] if o else None
    out["pos"] = positions.detail(p)
    return out


def pitch_json(g) -> dict:
    c = g.w.clubs[g.user]
    q = weather.quality(g, c)
    turf = weather.artificial(c)
    care = getattr(g, "pitch_care", "normal")
    f = g.next_user_fixture()
    nxt = weather.of_match(g, g.comps.get(f.comp), f) if f is not None and f.home in g.w.clubs else None
    return {"quality": round(q), "word": "Artificial turf" if turf else weather.word(q), "turf": turf, "care": care,
            "options": [[k, v[0], weather.care_cost(c, k)] for k, v in weather.CARE.items()], "next": nxt, "advice": weather.advice(nxt)}


# ------------------------------------------------------------------------------------------------ routes
def get(server, g, path: str, q: dict):
    one = lambda k, d="": (q.get(k) or [d])[0]
    cl = server.club_json
    if path == "/api/roundup":
        return roundup.to_json(g, one("comp") or None, cl)
    if path == "/api/draw":
        return roundup.draw_json(g, one("key"), cl)
    if path == "/api/similar":
        return similar(g, one("id"), server)
    if path == "/api/person":
        return person(g, one("id"))
    if path == "/api/u20nat":
        return u20nat.to_json(g, cl)
    if path == "/api/swappable":
        from .. import transfers
        return [{"id": p.id, "name": p.name, "pos": p.position, "age": p.age, "rating": round(p.rating), "value": round(transfers.value(p))}
                for p in sorted(g.w.squad(one("club")), key=lambda p: -transfers.value(p)) if not p.loan] if one("club") in g.w.clubs else []
    if path == "/api/live/board":
        return live_board(g)
    if path == "/api/board":
        return board_json(g, one("nat")) if g.user or one("nat") == "nat" else {"none": True}
    if path not in ("/api/room", "/api/camp", "/api/staff", "/api/money", "/api/money/quote", "/api/vision", "/api/partners", "/api/members", "/api/ground", "/api/ground/quote",
                    "/api/pitch", "/api/reserves", "/api/deadline", "/api/press", "/api/press/before"):
        return None
    if not g.user:
        return {"none": True}
    if path == "/api/ground/quote":
        r = stadium.ground_quote(g, g.user, float(one("seats", "0") or 0), one("site", "old"), one("boxes", "none"))
        loan = float(one("loan", "0") or 0)
        return {**r, "loans": budgets.quotes(g, loan, "stadium") if loan else []}
    if path == "/api/money/quote":
        return {"rows": budgets.quotes(g, float(one("amount", "0") or 0))}
    if path == "/api/press/before":
        f = g.next_user_fixture()
        if f is not None and f.date == g.date:
            press.before(g, f)
        return press.to_json(g)
    return {"/api/room": room.to_json, "/api/camp": camp.to_json, "/api/staff": staff.to_json, "/api/money": budgets.to_json, "/api/vision": vision.to_json,
            "/api/partners": partners.to_json, "/api/members": members.to_json, "/api/ground": stadium.ground_json, "/api/pitch": pitch_json,
            "/api/deadline": lambda g: deadline.to_json(g) if deadline.today(g) else {"none": True},
            "/api/press": press.to_json, "/api/reserves": lambda g: resleague.to_json(g, cl)}[path](g)


FREE = ("/api/board", "/api/captain", "/api/room/", "/api/camp/", "/api/press/", "/api/u20nat", "/api/reserves", "/api/members", "/api/pitch")


def post(server, g, path: str, body: dict):
    if path.startswith("/api/board"):
        return _board_post(g, path, body)
    if path not in POSTS:
        return None
    if not g.user:
        return {"ok": False, "msg": "You have no club."}
    if (getattr(g, "live", None) or getattr(g, "replay", None)) and not path.startswith(FREE):
        return {"ok": False, "msg": "Not during a match."}
    try:
        r = POSTS[path](g, body)
    except (KeyError, TypeError, ValueError):
        return {"ok": False, "msg": "Something is missing."}
    if isinstance(r, str):
        return {"ok": not r, "msg": r or "The works have begun."}
    return r


def _care(g, b):
    if b.get("care") not in weather.CARE:
        return {"ok": False, "msg": "Pick an answer."}
    g.pitch_care = b["care"]
    return {"ok": True, "msg": "The groundsmen have their orders."}


def _bank(g, b):
    return budgets.borrow(g, float(b["amount"]), int(b["years"]))


POSTS = {
    "/api/captain": lambda g, b: chemistry.name(g, b["pid"], b.get("what", "captain")),
    "/api/room/answer": lambda g, b: room.answer(g, int(b["id"]), b["choice"]),
    "/api/room/role": lambda g, b: room.set_role(g, b["pid"], b["role"]),
    "/api/room/talk": lambda g, b: room.talk(g, b["pid"], b["what"]),
    "/api/room/meeting": lambda g, b: room.meeting(g, b["tone"]),
    "/api/camp/week": camp.set_week,
    "/api/camp/own": lambda g, b: camp.set_own(g, b["pid"], b),
    "/api/camp/mentors": lambda g, b: camp.set_mentors(g, b["groups"]),
    "/api/staff/hire": lambda g, b: staff.hire(g, b["id"]),
    "/api/staff/fire": lambda g, b: staff.fire(g, b["post"]),
    "/api/money/shift": lambda g, b: budgets.shift(g, float(b["amount"])),
    "/api/money/ask": lambda g, b: budgets.ask_more(g),
    "/api/money/borrow": _bank,
    "/api/money/repay": lambda g, b: budgets.repay(g, int(b["id"])),
    "/api/money/buyback": lambda g, b: {"ok": True, "msg": clauses.buyback_use(g, b["pid"])},
    "/api/vision/drop": lambda g, b: vision.drop(g, int(b["id"])),
    "/api/partners/propose": lambda g, b: partners.propose(g, b["club"]),
    "/api/partners/end": lambda g, b: partners.end(g, b["club"]),
    "/api/partners/lend": lambda g, b: partners.lend(g, b["pid"], b["club"]),
    "/api/members": members.set_prices,
    "/api/ground/start": lambda g, b: stadium.start_ground(g, b["seats"], b["site"], b["boxes"], b.get("name", ""), b.get("loan", 0), b.get("years", 15)),
    "/api/pitch": _care,
    "/api/contract/cut": lambda g, b: clauses.ask_cut(g, b["pid"], b["pct"]),
    "/api/contract/extend": lambda g, b: {"ok": True, "msg": clauses.extend(g, b["pid"])},
    "/api/press/say": lambda g, b: press.say(g, b["choice"]),
    "/api/press/skip": lambda g, b: press.skip(g),
    "/api/u20nat": lambda g, b: u20nat.set_release(g, b["release"]),
    "/api/reserves": resleague.set_,
    "/api/deadline/hour": lambda g, b: deadline.hour(g),
    "/api/deadline/finish": lambda g, b: (deadline.finish(g), {"ok": True, "msg": "The transfer window has closed."})[1],
}
