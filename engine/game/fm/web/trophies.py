"""JSON for the International tab (national tournaments, the national ranking, call-ups) and the Trophies tab
(the manager's and the club's trophy cabinets, and every competition's champions since the career began)."""
from __future__ import annotations

from .. import extras, intl, jobs, nations, structure
from ..competition import RoundRobinStage

WORLD_CLUB = ("INTERCONTINENTAL", "CLUBWC")
SUPERCUPS = tuple(intl.CLUB_CUPS)


EXTRA_COUNTRIES = {"X-SULMINAS": "Brazil", "X-RIOSP": "Brazil", "X-STATES": "Brazil", "X-EFLT": "England"}
EXTRA_COUNTRIES.update({"X-CITY-" + city.upper().replace(" ", "-"): country
                        for country, _, city, _ in extras.CITIES})


def _club(g, cid):
    if not cid:
        return None
    if intl.is_nat(cid):
        return intl.team_json(g, cid)
    c = g.w.clubs.get(cid)
    if c is None:
        return {"id": cid, "name": cid}
    return {"id": c.id, "name": c.name, "country": c.country,
            "badge": f"/img/badge?club={c.id}" if c.badge else None, "colors": list(c.colors)}


def comp_name(g, cid: str, h: dict) -> str:
    if cid in h.get("names", {}):
        return h["names"][cid]
    info = g.w.comps.get(cid)
    if info:
        return info.name
    if cid in structure.CONTINENTAL:
        return structure.CONTINENTAL[cid]["name"]
    if cid in intl.CLUB_CUPS:
        return intl.CLUB_CUPS[cid]["name"]
    from .. import cups
    if cid in cups.CUPS:
        return cups.CUPS[cid]["name"]
    return {"BRA-CUP": "Copa do Brasil", "CLUBWC": intl.club_world_cup(g)["name"],
            "INTERCONTINENTAL": intl.intercontinental(g)["name"]}.get(cid, cid)


def _strip_year(name: str) -> str:
    parts = name.rsplit(" ", 1)
    return parts[0] if len(parts) == 2 and parts[1][:4].isdigit() else name


def category(g, cid: str, h: dict) -> str:
    if cid in WORLD_CLUB:
        return "world"
    if cid.split("#")[0] in ("X-INTERTOTO", "X-MERCOSUL", "X-CONMEBOL", "X-SUPERCOPA", "X-CWC"):
        return "continental"
    if cid in structure.CONTINENTAL or cid in SUPERCUPS:
        return "continental"
    return "domestic"


def shape(g, cid: str, h: dict) -> str:
    """Which trophy drawing: globe (world), big cup (continental), cup (domestic cups and super cups),
    plate (leagues), shield (state championships)."""
    if cid in WORLD_CLUB:
        return "globe"
    if cid in structure.CONTINENTAL:
        return "big"
    if cid in SUPERCUPS:
        return "cup"
    kind = h.get("kinds", {}).get(cid) or (g.w.comps[cid].kind if cid in g.w.comps else "cup")
    if "#" in cid and kind == "cup":
        kind = "league"
    return {"league": "plate", "pool": "plate", "state": "shield"}.get(kind, "cup")


def nat_shape(base: str) -> str:
    return {"WORLDCUP": "globe", "FINALISSIMA": "cup", "NATIONSLEAGUE": "cup"}.get(base, "big")


def country_of(g, cid: str) -> str:
    from ..regional import NAMES
    if cid in NAMES:
        return "Brazil"
    if cid in EXTRA_COUNTRIES:
        return EXTRA_COUNTRIES[cid]
    info = g.w.comps.get(cid.split("#")[0])
    if info:
        return info.country
    from .. import cups
    spec = cups.CUPS.get(cid.split("#")[0])
    return spec["country"] if spec else ""


def clinched(comp):
    """The winner of a competition this season: decided (final played, league finished), or a league leader
    whom nobody can catch any more (more points than any rival can still reach)."""
    w = comp.champion()
    if w:
        return w, False
    if not comp.stages:
        return None, False
    k = len(comp.stages) - 1
    last = comp.stages[-1]
    if not isinstance(last, RoundRobinStage) or len(last.groups) != 1 or not last.fixtures:
        return None, False
    rows = last.tables()[0]
    if len(rows) < 2 or not any(f.played for f in last.fixtures):
        return None, False
    left: dict = {}
    for f in last.fixtures:
        if not f.played:
            left[f.home] = left.get(f.home, 0) + 1
            left[f.away] = left.get(f.away, 0) + 1
    lead = rows[0]
    if all(lead.pts > r.pts + 3 * left.get(r.club, 0) for r in rows[1:]):
        return lead.club, True
    return None, False


def current_season(g) -> dict:
    """This season's titles already won, in the shape of a history entry."""
    champs, early = {}, set()
    names, kinds = {}, {}
    for cid, comp in g.comps.items():
        if hasattr(comp, "titles"):          # leagues with more than one title a year: those decided so far
            for k, n, w in comp.titles():
                if w:
                    champs[k], names[k], kinds[k] = w, n, comp.kind
            continue
        w, still = clinched(comp)
        if w:
            champs[cid], names[cid], kinds[cid] = w, comp.name, comp.kind
            if still:
                early.add(cid)
    return {"year": g.year, "champions": champs, "names": names, "kinds": kinds, "runners_up": {}, "early": early}


def trophies_json(g) -> dict:
    m = jobs.career(g)
    manager = []
    for t in m.get("titles", []):
        cid = t.get("cid")
        manager.append({"year": t["year"], "id": cid, "comp": t["comp"], "club": t.get("club"),
                        "shape": shape(g, cid, {"kinds": {cid: t.get("kind")}}) if cid else "cup"})
    cur = current_season(g)
    hist = list(g.history) + ([cur] if cur["champions"] and all(h["year"] != g.year for h in g.history) else [])
    banked = {(t["year"], t.get("cid")) for t in m.get("titles", [])}
    if g.user and hist and hist[-1] is cur:          # this season: a title already clinched in a league still running
        for cid, w in cur["champions"].items():      # (decided titles are in the cabinet already: jobs.bank_titles)
            if w == g.user and (g.year, cid) not in banked:
                manager.append({"year": g.year, "id": cid, "comp": cur["names"][cid], "club": g.w.clubs[g.user].name,
                                "shape": shape(g, cid, cur), "note": "won · season still running" if cid in cur["early"] else ""})
    club = []
    if g.user:
        for h in hist:
            for cid, w in h["champions"].items():
                if w == g.user:
                    club.append({"year": h["year"], "id": cid, "comp": comp_name(g, cid, h), "shape": shape(g, cid, h),
                                 "note": "won · season still running" if cid in h.get("early", ()) else ""})
    # every competition's champions, newest first
    comps: dict = {}
    for h in hist:
        for cid, w in h["champions"].items():
            cat = category(g, cid, h)
            # Intertoto records each joint winner under its own title ID.
            key = "X-INTERTOTO" if cid.startswith("X-INTERTOTO#") else cid
            e = comps.setdefault(key, {"id": key, "name": _strip_year(comp_name(g, cid, h)), "category": cat,
                                       "country": country_of(g, cid) if cat == "domestic" else "",
                                       "shape": shape(g, cid, h), "winners": []})
            e["winners"].append({"year": h["year"], "winner": _club(g, w),
                                 "runner_up": None if key == "X-INTERTOTO" else _club(g, h.get("runners_up", {}).get(cid))})
    national: dict = {}
    for h in g.intl_history:
        e = national.setdefault(h["base"], {"id": h["base"], "name": _strip_year(h["name"]),
                                            "category": "national", "shape": nat_shape(h["base"]), "winners": []})
        e["winners"].append({"year": h["year"], "edition": h["name"], "host": h.get("host"),
                             "winner": _team(g, h["winner"]), "runner_up": _team(g, h.get("runner_up"))})
    for e in list(comps.values()) + list(national.values()):
        e["winners"].sort(key=lambda x: -x["year"])
    order = [b["id"] for b in intl.national(g)] + ["NATIONSLEAGUE", "FINALISSIMA"]
    nat_list = sorted(national.values(), key=lambda e: order.index(e["id"]) if e["id"] in order else 99)
    cont_order = list(WORLD_CLUB) + list(structure.CONTINENTAL) + list(SUPERCUPS)
    club_intl = sorted((e for e in comps.values() if e["category"] != "domestic"),
                       key=lambda e: cont_order.index(e["id"]) if e["id"] in cont_order else 99)
    domestic = sorted((e for e in comps.values() if e["category"] == "domestic"),
                      key=lambda e: (e["country"], e["shape"] != "plate", e["name"]))
    return {"manager": sorted(manager, key=lambda t: -t["year"]), "club": sorted(club, key=lambda t: -t["year"]),
            "club_name": g.w.clubs[g.user].name if g.user else None, "national": nat_list,
            "club_intl": club_intl, "domestic": domestic, "seasons": len(hist)}


def _team(g, name):
    if not name or name not in g.nations:
        return None
    return intl.team_json(g, g.nations[name].id)


def intl_json(g) -> dict:
    intl.ensure(g)
    tours = []
    for t in g.intl.values():
        days = [d for ds in t.comp.dates for d in ds]
        start, end = (min(days), max(days)) if days else (None, None)
        status = "finished" if t.done else ("live" if start and start <= g.date <= end else "upcoming")
        mine = []
        if g.user:
            for nat, ids in t.squads.items():
                mine += [f"{g.w.players[i].name} ({nat})" for i in ids
                         if i in g.w.players and g.w.players[i].club_id == g.user]
        champ = t.comp.champion() if t.done else None
        tours.append({"id": t.id, "name": t.name, "base": t.base, "year": t.year, "host": t.host_label,
                      "teams": len(t.comp.clubs), "start": start.isoformat() if start else None,
                      "end": end.isoformat() if end else None, "status": status,
                      "winner": intl.team_json(g, champ) if champ else None, "my_players": mine,
                      "shape": nat_shape(t.base)})
    tours.sort(key=lambda t: (t["status"] == "finished", t["start"] or ""))
    pools = intl.pool(g)
    ranking = [{"rank": i + 1, **intl.team_json(g, n.id), "conf": n.conf, "players": len(pools.get(n.name, [])),
                "titles": len(n.titles)}
               for i, n in enumerate(n for n in intl.ranked(g) if len(pools.get(n.name, [])) >= intl.min_players(g))]
    duty = []
    if g.user:
        for pid, d in g.duty.items():
            p = g.w.players.get(pid)
            if p and p.club_id == g.user and d["to"] >= g.date:
                t = g.intl.get(d["t"])
                duty.append({"player": p.name, "nation": intl.by_id(g, d["team"]).name,
                             "flag": nations.flag(intl.by_id(g, d["team"]).name),
                             "tournament": t.name if t else d["t"], "from": d["from"].isoformat(),
                             "to": d["to"].isoformat()})
    caps = []
    if g.user:
        for pid in g.w.clubs[g.user].player_ids:
            c = g.caps.get(pid)
            if c:
                caps.append({"player": g.w.players[pid].name, **c})
        caps.sort(key=lambda c: -c["caps"])
    return {"tournaments": tours, "ranking": ranking[:80], "duty": duty, "caps": caps,
            "break": [f"{intl.CLUB_BREAK[0][1]:02d}/{intl.CLUB_BREAK[0][0]:02d}",
                      f"{intl.CLUB_BREAK[1][1]:02d}/{intl.CLUB_BREAK[1][0]:02d}"]}
