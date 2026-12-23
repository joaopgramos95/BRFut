"""JSON for confidence, the manager's career and the job market (used by server.py)."""
from __future__ import annotations

from datetime import timedelta

from .. import confidence, cupgoals, jobs, natjob
from .live import club_brief


def _club(g, cid):
    c = g.w.clubs[cid]
    lg = jobs.league_of(g, cid)
    d = club_brief(g, cid)
    from .. import world
    d.update({"country": c.country, "state": c.state, "strength": round(world.strength(g.w, cid), 1),
              "league": lg.name if lg else None, "need": round(jobs.need(g, cid), 1)})
    return d


def conf_json(g) -> dict | None:
    if not g.user:
        return None
    c = confidence.state(g)
    obs = []
    for ob in c["objectives"]:
        if cupgoals.is_goal(ob):
            obs.append({**{k: ob.get(k) for k in ("comp", "name", "label", "expected", "n")}, **cupgoals.view(g, ob)})
            continue
        pos = confidence.position(g, ob["comp"], g.user)
        comp = g.comps.get(ob["comp"])
        started = comp is not None and confidence.progress(comp) > 0
        obs.append({**{k: ob.get(k) for k in ("comp", "name", "label", "target", "expected", "n", "exposure")},
                    "pos": pos if started else None, "final": ob.get("final"),
                    "ok": (pos <= ob["target"]) if (started and pos) else None})
    return {"board": round(c["board"]), "fans": round(c["fans"]),
            "board_label": confidence.describe(c["board"]), "fans_label": confidence.describe(c["fans"]),
            "objectives": obs, "history": c["history"][-40:], "warn": c["board"] < confidence.WARN_LEVEL,
            "sack_level": confidence.SACK_LEVEL}


def manager_json(g) -> dict:
    m = jobs.career(g)
    j = jobs.market(g)
    return {"prestige": m["prestige"], "record": m["record"], "titles": m["titles"], "career": m["career"],
            "since": m["club_since"].isoformat() if g.user else None,
            "unemployed_since": m.get("unemployed_since").isoformat() if not g.user and m.get("unemployed_since") else None,
            "offers": len(j["offers"]) + len(natjob.state(g)["offers"]), "national": (natjob.mine(g).name if natjob.mine(g) else None)}


def jobs_json(g) -> dict:
    j, m = jobs.market(g), jobs.career(g)
    applied = {a["club"]: a for a in j["applications"]}
    offered = {o["club"] for o in j["offers"]}
    vac = []
    for cid, v in j["vacancies"].items():
        if cid not in g.w.clubs:
            continue
        d = _club(g, cid)
        d.update({"since": v["since"].isoformat(), "reason": v["reason"], "applied": cid in applied, "rejected": bool(v.get("rejected")),
                  "offered": cid in offered, "left": jobs.recently_left(g, cid), "within_reach": m["prestige"] >= jobs.need(g, cid) - 4})
        vac.append(d)
    vac.sort(key=lambda d: -d["strength"])
    offers = []
    for o in j["offers"]:
        d = _club(g, o["club"])
        d.update({"expires": o["expires"].isoformat(), "days_left": (o["expires"] - g.date).days})
        offers.append(d)
    apps = [dict(_club(g, a["club"]), sent=a["sent"].isoformat()) for a in j["applications"]]
    interest = [dict(_club(g, cid), since=d, vacant=cid in j["vacancies"], offered=cid in offered,
                     left=jobs.recently_left(g, cid))
                for cid, d in j["interest"].items() if cid in g.w.clubs]
    return {"manager": manager_json(g), "offers": offers, "vacancies": vac, "applications": apps, "interest": interest,
            "employed": bool(g.user), "club": club_brief(g, g.user) if g.user else None, "national": natjob.json(g)}


def post(g, path: str, body: dict) -> dict:
    if path == "/api/jobs/apply":
        return {"msg": jobs.apply(g, body["club"])}
    if path == "/api/jobs/accept":
        return {"msg": jobs.accept(g, body["club"])}
    if path == "/api/jobs/decline":
        return {"msg": jobs.decline(g, body["club"])}
    if path == "/api/jobs/resign":
        return {"msg": jobs.resign(g)}
    if path == "/api/natjob/accept":
        return {"msg": natjob.accept(g, body["team"])}
    if path == "/api/natjob/decline":
        return {"msg": natjob.decline(g, body["team"])}
    if path == "/api/natjob/resign":
        return {"msg": natjob.resign(g)}
    if path == "/api/natjob/squad":
        return {"msg": natjob.set_squad(g, list(body.get("ids") or []))}
    if path == "/api/natjob/tactic":
        msg = natjob.set_tactic(g, body.get("formation"), body.get("style"))
        nxt = g.next_national_fixture()
        t = g.intl.get(nxt.comp) if nxt else None
        return {"msg": msg, "lineup": natjob.lineup_json(g, t) if t and t.squads.get(natjob.mine(g).name) else None}
    if path == "/api/jobs/interest":
        return {"msg": jobs.interest(g, body["club"], bool(body.get("on", True)))}
    if path == "/api/wait":
        """Unemployed: let days pass (the world goes on) until an offer arrives or the days run out."""
        days = max(1, min(60, int(body.get("days", 7))))
        from .. import messages
        since = messages.mark(g)
        for _ in range(days):
            nat = g.next_national_fixture()     # the national team he coaches plays today: stop for it
            if nat is not None and nat.date <= g.date and not nat.played:
                return {"msg": "", "match_day": True}
            if g.season_over():
                g.end_season()
            g.advance_day()
            msg = messages.first_new_action(g, since)
            if msg or g.user:
                return {"msg": "", "stopped": messages.message_json(g, msg) if msg else None}
        return {"msg": ""}
    raise KeyError(path)
