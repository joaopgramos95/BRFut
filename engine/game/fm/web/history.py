"""JSON for the history screens (Office › History, the match report, the pre-match history card); fm/history.py."""
from __future__ import annotations

from .. import history as H


def _club(g, cid, name=None) -> dict:
    c = g.w.clubs.get(cid)
    if c is not None:
        return {"id": cid, "name": c.name, "badge": f"/img/badge?club={cid}" if c.badge else None}
    if cid and str(cid).startswith("NAT:"):
        from .. import nations as N
        n = str(cid)[4:]
        return {"id": cid, "name": n, "flag": N.flag(n)}
    return {"id": cid, "name": name or str(cid)}


def match_brief(g, m) -> dict:
    w = H._winner(m)
    return {"id": m["id"], "date": m["date"], "comp": m["comp_name"], "round": m.get("round") or "",
            "home": _club(g, m["home"], m["home_name"]), "away": _club(g, m["away"], m["away_name"]),
            "hg": m["hg"], "ag": m["ag"], "pens": m.get("pens"), "score": m["score"],
            "tags": [t[1] for t in m.get("tags", [])], "user": m.get("user"),
            "res": None if m.get("user") is None else ("W" if w == m["user"] else "D" if w is None else "L"),
            "derby": m.get("derby"), "report": bool(m.get("live"))}


def match_report(g, mid: str) -> dict:
    m = H.state(g)["matches"].get(mid)
    if m is None:
        return {"error": "That match is not in the history."}
    d = match_brief(g, m)
    d["events"] = [[H.minute_txt(e) if False else str(e[0]), 0 if e[1] == m["home"] else 1, e[2], e[3], e[4] if len(e) > 4 else ""]
                   for e in sorted(m["events"], key=H.minute) if e[2] in ("goal", "red")]
    d["stats"] = {k: m["stats"].get(k) for k in ("possession", "xg", "shots", "on_target", "corners", "fouls")
                  if m.get("stats") and m["stats"].get(k) is not None}
    d["players"] = [[{"id": pid, "name": name, "min": mins, "rating": r} for pid, name, mins, r in side]
                    for side in m.get("players", [[], []])]
    d["live"] = bool(m.get("live"))
    return d


def spells_json(g) -> list:
    out = []
    for s in H._spells(g):
        out.append({"club": _club(g, s["club"], s["name"]), "from": s["from"], "to": s.get("to"),
                    "current": bool(s.get("current")), "record": s.get("record") or [0, 0, 0],
                    "titles": [t["comp"] if str(t["year"]) in t["comp"] else f"{t['comp']} {t['year']}" for t in s["titles"]],
                    "standing": None if s.get("current") else H.standing(g, s),
                    "left": None if s.get("current") else H._how_left(g, s)})
    return out


def page(g) -> dict:
    h = H.state(g)
    if not h["backfilled"]:
        H.backfill(g)
    mine = H.historic_matches(g, limit=40)
    world = [m for m in H.historic_matches(g, mine_only=False, limit=200) if m["user"] is None]
    world.sort(key=lambda m: m["date"], reverse=True)
    return {"mine": [match_brief(g, m) for m in mine], "world": [match_brief(g, m) for m in world[:30]],
            "spells": spells_json(g),
            "count": sum(1 for m in h["matches"].values() if m["user"] is not None)}


_FAME = {}


def fame(g) -> dict:
    """The hall of fame: the career in numbers, the greatest players under the user, his best signings, titles.
    Worked out once a day (it reads every player's record)."""
    key = (id(g), g.date, g.user, len(H.state(g)["matches"]))
    if key not in _FAME:
        _FAME.clear()
        _FAME[key] = _fame(g)
    return _FAME[key]


def _fame(g) -> dict:
    from .. import jobs, legacy as L
    rec = L.records(g)
    great = L.greatest_players(g, rec)
    rec.pop("_scorers", None)
    titles = jobs.career(g).get("titles", [])
    by = {}
    for t in titles:
        by.setdefault(t.get("kind") or "other", []).append(t)
    return {"records": rec, "greatest": great, "signings": L.signings(g), "titles": len(titles),
            "by_kind": {k: len(v) for k, v in by.items()}}


def legends_json(g, club: str | None) -> dict:
    from .. import legacy as L
    spells = H._spells(g)
    options = []
    for s in reversed(spells):
        if s["club"] not in [o["id"] for o in options]:
            options.append({"id": s["club"], "name": s["name"]})
    club = club or (g.user or (options[0]["id"] if options else None))
    if club and club not in [o["id"] for o in options] and club in g.w.clubs:
        options.insert(0, {"id": club, "name": g.w.clubs[club].name})
    return {"club": _club(g, club) if club else None, "options": options,
            "legends": L.legends(g, club, 15) if club else [], "since": min((y for y in getattr(g, "archive", {})), default=g.year)}


def _faces(g, f) -> list:
    """Players in the two squads with a past: legends of the other club, the user's protégés."""
    from .. import legacy as L
    out = []
    opp = f.away if f.home == g.user else f.home
    for pid in g.w.clubs[opp].player_ids:
        p = g.w.players.get(pid)
        if p is None:
            continue
        t, e = L.legend_of(g, g.user, pid)
        if t:
            out.append(f"{p.name}, {('a ' if t != 'Icon' else 'an ') + t.lower()} of {g.w.clubs[g.user].name} ({e[0]} appearances, {e[1]} goals), returns with {g.w.clubs[opp].name}.")
        line = L.protege_line(g, pid)
        if line:
            out.append(f"{p.name} faces you: {line}.")
    for pid in g.w.clubs[g.user].player_ids:
        t, e = L.legend_of(g, opp, pid)
        p = g.w.players.get(pid)
        if t and p is not None:
            out.append(f"Your {p.name} is {('a ' if t != 'Icon' else 'an ') + t.lower()} of {g.w.clubs[opp].name} ({e[0]} appearances, {e[1]} goals).")
    return out[:4]


def prematch(g, f) -> dict | None:
    """The history between the user and the opponent of his next match: a former club, the head-to-head, the most
    memorable meeting. None when there is nothing worth saying."""
    if not g.user or f.home not in g.w.clubs or f.away not in g.w.clubs:
        return None
    from .. import grudges
    grudges.ensure(g)
    opp = f.away if f.home == g.user else f.home
    hh = H.head_to_head(g, opp)
    s = H.former_club(g, opp)
    faces = _faces(g, f)
    from .. import grudges
    grudge = grudges.pair(g, g.user, opp)        # a rivalry born in the save (fm/grudges.py)
    from .. import managers
    managers.ensure(g)
    mgr = managers.prematch_line(g, opp)         # the manager across the touchline (fm/managers.py)
    if not hh["played"] and s is None and not faces and not grudge and not mgr:
        return None
    d = {"opp": _club(g, opp), "h2h": {k: hh[k] for k in ("played", "won", "drawn", "lost")},
         "last": match_brief(g, hh["last"]) if hh["last"] else None,
         "best": match_brief(g, hh["best"]) if hh["best"] and hh["best"]["score"] >= H.HISTORIC else None,
         "faces": faces, "grudge": grudge, "manager": mgr}
    if s is not None:
        d["former"] = {"line": H.spell_line(g, s), "standing": H.standing(g, s), "left": H._how_left(g, s),
                       "from": s["from"], "to": s["to"]}
    return d
