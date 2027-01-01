"""JSON for the line-up screen and the live matchday (used by server.py)."""
from __future__ import annotations

from .. import injuries as _inj

from dataclasses import asdict

from .. import finance
from ..engine import arrange, roles_of
from ..season import BENCH_MAX
from ..model import FORMATIONS, Tactic
from ..positions import LINE, ORDER, alts, detail, fit as pos_fit
from ..styles import STYLES
from .. import stylefit

EV_KEEP = ("goal", "yellow", "red", "injury", "sub", "pens", "penmiss", "somiss", "chance",
           "nogoal", "var", "appeal", "challenge", "blue", "back")


def short(name: str) -> str:
    """Name on the shirt: the last word, or the whole name when it is short."""
    parts = (name or "").split()
    if len(name) <= 13 or len(parts) < 2:
        return name
    last = parts[-1]
    if len(last) <= 3 and len(parts) >= 3:          # 'De la Cruz', 'Da Silva'
        last = " ".join(parts[-2:])
    return last


def player(p, role=None, cond=None, extra=None, style=None) -> dict:
    d = {"id": p.id, "name": p.name, "short": short(p.name), "num": p.number, "pos": detail(p), "alts": alts(p),
         "line": LINE[detail(p)], "role": role,
         "rating": round(p.rating), "energy": round(p.energy * (cond if cond is not None else 1.0)),
         "sharp": round(getattr(p, "sharpness", 70.0)),
         "injured": p.injured_days, "injury": _inj.label(p), "suspended": p.suspended_matches, "src": p.rating_source,
         "age": p.age, "skill": {r: round(p.rating * pos_fit(p, r)) for r in ORDER}}
    if style:
        d["fit"] = stylefit.bonus(p, style)
    if extra:
        d.update(extra)
    return d


def kit(club, g=None) -> dict:
    """The club's kit: in the user's match, the one it wears there (fm/matchkits.py); else its home kit."""
    from ..kits import to_json
    name = "home"
    if g is not None:
        from .. import matchkits
        name = matchkits.wear(g, club.id)
    k = club.kits.get(name) or club.kits.get("home")
    return to_json(k) if k else {"shirt": club.colors[0], "shirt2": club.colors[1], "pattern": "plain",
                                "sleeves": club.colors[0], "shorts": club.colors[1], "socks": club.colors[0],
                                "trim": club.colors[1], "number": "#ffffff"}


def club_brief(g, cid, u20: bool = False) -> dict:
    """u20: the club's U20 side (its name with ' U20')."""
    from .. import intl
    if intl.is_nat(cid):                    # a national team: its flag, and a plain kit in its colours
        n = intl.by_id(g, cid)
        shirt, shorts = n.colors
        light = int(shirt[1:3], 16) * 0.299 + int(shirt[3:5], 16) * 0.587 + int(shirt[5:7], 16) * 0.114 > 160
        return {"id": cid, "name": n.name, "badge": None, "flag": intl.N.flag(n.name), "nation": True,
                "kit": {"shirt": shirt, "shirt2": shorts, "pattern": "plain", "sleeves": shirt, "shorts": shorts,
                        "socks": shirt, "trim": shorts, "number": "#111111" if light else "#ffffff"}}
    c = g.w.clubs[cid]
    return {"id": cid, "name": c.name + (" U20" if u20 else ""), "badge": f"/img/badge?club={cid}" if c.badge else None,
            "kit": kit(c, g)}


def _young(g) -> bool:
    """Is the live matchday the U20 side's?"""
    return bool(getattr(g, "live", None) and g.live.get("u20"))


def _anyone(g, pid):
    """A player of the world, or an academy junior playing a U20 match."""
    p = g.w.players.get(pid)
    if p is None:
        from .. import u20
        p = u20.lookup(g, pid)
    return p


def team_name(g, cid) -> str:
    from .. import intl
    return intl.by_id(g, cid).name if intl.is_nat(cid) else g.w.clubs[cid].name


def comp_of(g, cid):
    """The Competition of a live game: a club competition, a national teams' tournament, or None (a friendly)."""
    if cid == "FRIENDLY":
        return None
    if cid in g.comps:
        return g.comps[cid]
    from .. import u20
    if u20.is_u20(cid):
        return u20.comps(g).get(cid)
    t = getattr(g, "intl", {}).get(cid)
    return t.comp if t else None


def comp_title(g, cid) -> str:
    if cid == "FRIENDLY":
        return "Friendly"
    from .. import u20
    if u20.is_u20(cid):
        return u20.comp_name(g, cid)
    t = getattr(g, "intl", {}).get(cid)
    return t.name if t else g.comps[cid].name


def venue(g, cid, f) -> tuple:
    """(ground, crowd) of a live game; national teams play at the tournament's venues (no figures for them)."""
    t = getattr(g, "intl", {}).get(cid)
    if t is not None:
        return (t.host_label or "", None)
    from .. import u20
    if u20.is_u20(cid):                     # the academy's ground: no gate figures
        comp = u20.comps(g).get(cid)
        st = comp.stage_for(f) if comp else None
        if cid == u20.PREFIX + u20.COPINHA and getattr(st, "is_neutral", None) and st.is_neutral(f):
            return ("Estádio do Pacaembu, São Paulo", None)       # the Copinha final, on 25 January
        return (f"{g.w.clubs[f.home].name} academy ground", None)
    comp = comp_of(g, cid)
    st = comp.stage_for(f) if comp is not None else None
    if st is not None and getattr(st, "is_neutral", None) and st.is_neutral(f):
        from .. import stadium               # a final at a neutral ground: a third country's (fm/stadium.py)
        v = stadium.neutral_ground(g, comp, f)
        if v is not None:
            c = g.w.clubs[v]
            place = ", ".join(x for x in (c.city, c.country) if x)
            return (f"{c.stadium}" + (f", {place}" if place else ""), stadium.neutral_crowd(g, comp, f))
    from .. import stadium
    home = stadium.venue(g, f.home)          # a club building at home plays at the ground it rents
    return (home.stadium or home.city or "", finance.attendance(g, comp, f))


def _ref(m):
    from .. import referees
    return referees.to_json(getattr(m, "referee", None))


def player_fit(p, style) -> list:
    return [p.id, stylefit.bonus(p, style)]


# ------------------------------------------------------------------------------------------------ line-up
def set_piece_skills(p) -> dict:
    from .. import matchmodel as MM
    return {k: round(f(p)) for k, f in MM.TAKER_SKILL.items()}


def _nat(g):
    from .. import natjob
    return natjob


def _u20():
    from .. import u20
    return u20


def _pool(g, nat):
    """The players a Lineup screen picks from: the club's squad, the national team's, or the U20 side's."""
    if nat == "u20":
        return _u20().squad_players(g)
    from .. import secondteam
    if nat == "second":                   # the squad and the academy's juniors
        return secondteam.squad(g)
    return _nat(g).squad_players(g) if nat else secondteam.match_squad(g)


def lineup_json(g, nat: bool = False) -> dict:
    """The Lineup screen: the user's club, or (nat) the national team he coaches, with the squad it has called up
    (or would call up now)."""
    away = set()                     # club players away with their national team on the match's day
    day = None
    from .. import secondteam as _second
    second = nat == "second"          # the Second team tab (fm/secondteam.py): the club's other line-up
    nat = False if second else nat
    if second:
        from ..season import next_club_day
        day = next_club_day(g)
        lu = _second.lineup(g, day)
        ul = _second.state(g).get("lineup")
        squad = _second.squad(g)
    elif nat == "u20":                        # the U20 side (fm/u20.py)
        from .. import u20 as U
        squad = U.squad_players(g)
        lu = U.lineup(g, squad)
        ul = U.state(g).get("lineup")
    elif nat:
        NJ = _nat(g)
        st = NJ.state(g)
        if not st.get("team"):
            return {"nat": True, "none": True}
        squad = NJ.squad_players(g)
        lu = NJ.lineup(g, squad)
        ul = st.get("lineup")
    else:
        from ..season import next_club_day
        day = next_club_day(g)
        lu = g.lineup(g.user, day=day)
        ul = getattr(g, "user_lineup", None)
        squad = _second.match_squad(g)
    t = lu.tactic
    roles = roles_of(t)
    ul0 = ul or {}
    if ul0.get("slot_roles") and len(ul0["slot_roles"]) == 11:
        roles = list(ul0["slot_roles"])
    starters = list(lu.starters)
    # keep the user's slot order when there is one; the assistant's line-up is arranged by role
    slots = []
    if ul:
        by = {p.id: (p, r) for p, r in starters}
        rest = [x for x in starters]
        for pid, role in zip((ul.get("slots") or []) + [None] * 11, roles):
            if pid in by:
                slots.append(by[pid])
                rest.remove(by[pid])
            else:
                slots.append(None)
        for k, x in enumerate(slots):         # replacements for injured or suspended choices
            if x is None and rest:
                slots[k] = rest.pop(0)
    elif [r for _, r in starters] == roles:      # the assistant's eleven, already in the formation's slots
        slots = list(starters)
    else:
        slots = arrange([p for p, _ in starters], t, keeper=next((p for p, r in starters if r == "GK"), None))
    slots = (slots + [None] * 11)[:11]
    on = {x[0].id for x in slots if x}
    bench = [p for p in lu.bench if p.id not in on]
    bench_open = second and not ul and not _second.state(g).get("auto")
    if bench_open:                    # a second team not chosen yet: its bench waits empty for the user's choice
        bench = []
    used = on | {p.id for p in bench}
    reserves = sorted((p for p in squad if p.id not in used), key=lambda p: (ORDER.index(detail(p)), -p.rating))
    from .. import scouting
    # set-piece skills, and what the squad list shows and sorts by (potential, value, the transfer list)
    sp = lambda p: {"sp": set_piece_skills(p), "potential": scouting.potential_view(g, p),
                    "value": round(p.value_eur) if p.value_eur is not None else None,
                    "junior": nat != "u20" and str(p.id).startswith("Y") and p.id not in g.w.players,
                    "listed": p.listed or "", "list_price": p.list_price,
                    "loan_in": bool(p.loan and p.loan.get("from") != g.user),
                    "club": ("first team" if p.id in g.w.players else "academy") if nat == "u20" else
                            g.w.clubs[p.club_id].name if nat and p.club_id in g.w.clubs else None}
    if nat == "u20":
        from .. import u20 as U
        nxt = U.next_fixture(g, any_mode=True)
        extra = {"nat": False, "u20": True, "team": club_brief(g, g.user, True), "takers": dict(U.state(g)["takers"]),
                 "kit": kit(g.w.clubs[g.user], g), "custom": bool(ul), "fixed": False, "coach": U.coach(g),
                 "next": {"date": nxt.date.isoformat(), "comp": U.comp_name(g, nxt.comp)} if nxt else None}
        given = U.given_today(g)             # a first-team match the U20 side plays today
        if given:
            extra["next"] = {"date": given.date.isoformat(), "comp": g.comps[given.comp].name}
    elif nat:
        team = NJ.state(g)["team"]
        nxt = g.next_national_fixture()
        extra = {"nat": True, "team": club_brief(g, team), "takers": dict(st.get("takers") or {}),
                 "kit": club_brief(g, team)["kit"], "custom": bool(ul), "fixed": False,
                 "called": NJ.called_now(g),
                 "next": {"date": nxt.date.isoformat(), "comp": g.intl[nxt.comp].name} if nxt else None}
    else:
        from .. import intl as _intl
        away = {p.id for p in squad if _intl.on_duty(g, p.id, day or g.date)}
        from .. import freestyle as _fs
        nx = g.next_user_fixture()
        extra = {"takers": dict(getattr(g, "set_pieces", None) or {}), "kit": kit(g.w.clubs[g.user], g),
                 "freestyle": _fs.shootouts(_fs.rules_for(g, g.comps.get(nx.comp), nx) if nx else _fs.career_rules(g)),
                 "custom": bool(ul), **(fixed_json(g) if not second else {"fixed": False}), **_second.status(g),
                 "second": second, "bench_open": bench_open}
    return {"formation": t.formation, "style": t.style, "marking": getattr(t, "marking", 50), "roles": roles, "formations": list(FORMATIONS),
            "styles": [{"id": k, "en": v["en"], "pt": v["pt"]} for k, v in STYLES.items()],
            "slots": [player(x[0], roles[i], style=t.style, extra=sp(x[0])) if x else None for i, x in enumerate(slots)],
            "bench": [player(p, style=t.style, extra=sp(p)) for p in bench],
            "reserves": [player(p, style=t.style, extra=dict(sp(p) or {}, duty=True) if p.id in away else sp(p)) for p in reserves],
            "pos": ul0.get("pos"), "bench_max": BENCH_MAX, **extra}


def _shape(ul: dict, formation) -> dict:
    return {"slots": list(ul.get("slots") or []), "bench": list(ul.get("bench") or []),
            "pos": ul.get("pos"), "slot_roles": ul.get("slot_roles"), "formation": formation}


def fixed_json(g) -> dict:
    fx = getattr(g, "fixed_lineup", None)
    if not fx:
        return {"fixed": False}
    ul = getattr(g, "user_lineup", None) or {}
    same = _shape(ul, g.tactic(g.user).formation) == _shape(fx, fx.get("formation"))
    return {"fixed": True, "fixed_same": same, "fixed_since": fx.get("since")}


def set_fixed(g, body: dict) -> dict:
    """on: the current line-up (as the Lineup tab shows it) becomes the permanent one; off: no permanent line-up;
    restore: back to it now."""
    from ..season import restore_fixed_lineup
    act = body.get("action")
    if act == "off":
        g.fixed_lineup = None
        return {"ok": True}
    if act == "restore":
        return {"ok": restore_fixed_lineup(g)}
    if act == "on":
        ul = getattr(g, "user_lineup", None)
        if not ul:                              # the assistant's choice: freeze what the tab shows
            lj = lineup_json(g)
            ul = {"slots": [x["id"] if x else None for x in lj["slots"]], "bench": [x["id"] for x in lj["bench"]]}
            g.user_lineup = ul
        g.fixed_lineup = dict(_shape(ul, g.tactic(g.user).formation), since=g.date.isoformat())
        return {"ok": True}
    return {"ok": False, "msg": "Unknown action."}


def valid_formation(f) -> bool:
    try:
        parts = [int(x) for x in str(f).split("-")]
    except ValueError:
        return False
    return 2 <= len(parts) <= 5 and sum(parts) == 10 and all(n >= 1 for n in parts)


def set_lineup(g, body: dict, nat: bool = False):
    """slots and bench; with free positioning also pos (11 [x, y] on the drawn pitch), slot_roles (11 roles) and
    the formation those positions make (positions.formation_name, worked out on the page)."""
    squad = {p.id: p for p in _pool(g, nat)}
    slots = [i if i in squad else None for i in (body.get("slots") or [])][:11]
    bench = [i for i in (body.get("bench") or []) if i in squad and i not in slots][:BENCH_MAX]
    ul = {"slots": slots + [None] * (11 - len(slots)), "bench": bench}
    pos, roles = body.get("pos"), body.get("slot_roles")
    if isinstance(pos, list) and len(pos) == 11 and isinstance(roles, list) and len(roles) == 11 \
            and all(r in ORDER for r in roles) and roles.count("GK") == 1:
        ul["pos"] = [[max(0.0, min(100.0, float(a))), max(0.0, min(100.0, float(b)))] for a, b in pos]
        ul["slot_roles"] = roles
        if valid_formation(body.get("formation")):
            if nat == "second":
                from .. import secondteam
                secondteam.state(g)["formation"] = body["formation"]
            elif nat == "u20":
                _u20().set_formation(g, body["formation"])
            elif nat:
                _nat(g).set_formation(g, body["formation"])
            else:
                g.tactic(g.user).formation = body["formation"]
    if nat == "second":
        from .. import secondteam
        secondteam.state(g).update(lineup=ul, auto=False)
        secondteam.refresh_active(g)
    elif nat == "u20":
        _u20().state(g)["lineup"] = ul
    elif nat:
        _nat(g).state(g)["lineup"] = ul
    else:
        g.user_lineup = ul


def set_takers(g, body: dict, nat: bool = False):
    squad = {p.id for p in _pool(g, nat)}
    sp = dict((_u20().state(g).get("takers") if nat == "u20" else _nat(g).state(g).get("takers") if nat
               else getattr(g, "set_pieces", None)) or {})
    for k in ("pen", "fk", "corner", "so"):
        if k in body:
            if body[k] in squad:
                sp[k] = body[k]
            else:
                sp.pop(k, None)
    if nat == "u20":
        _u20().state(g)["takers"] = sp
    elif nat:
        _nat(g).state(g)["takers"] = sp
    else:
        g.set_pieces = sp


def rearrange_for_formation(g, nat: bool = False):
    """After a formation change, keep the same eleven and give each player the slot that suits him."""
    from .. import secondteam
    ul = secondteam.state(g).get("lineup") if nat == "second" else _u20().state(g).get("lineup") if nat == "u20" \
        else _nat(g).state(g).get("lineup") if nat else getattr(g, "user_lineup", None)
    if not ul:
        return
    pool = _pool(g, nat)
    squad = {p.id: p for p in pool}
    players = [squad[i] for i in ul["slots"] if i in squad]
    gk = next((p for p in players if detail(p) == "GK"), None) or next((p for p in players if p.position == "GK"), None)
    tac = secondteam.tactic(g) if nat == "second" else _u20().tactic(g, pool) if nat == "u20" \
        else _nat(g).tactic(g, pool) if nat else g.tactic(g.user)
    arranged = arrange(players, tac, keeper=gk)
    ul["slots"] = [p.id for p, _ in arranged] + [None] * (11 - len(arranged))
    ul.pop("pos", None)                 # a preset formation: its own shape again
    ul.pop("slot_roles", None)


# ------------------------------------------------------------------------------------------------ live
def _last_event(m, f):
    for e in reversed(m.events):
        if e[2] in ("goal", "red", "yellow", "blue"):
            return list(e)
    return None


def side_json(g, m, i) -> dict:
    s = m.sides[i]
    t = s.lineup.tactic
    gone = {pid for pid in s.minutes_out}
    # the formation's slot order (line by line, left to right), so the pitch is drawn as the formation says
    from ..positions import slots_of
    slot_order = {}
    for k, r in enumerate(slots_of(t.formation)):
        slot_order.setdefault(r, k)
    order = {"GK": 0, "DF": 1, "MF": 2, "FW": 3}
    on = [player(p, r, s.condition.get(p.id, 1.0), {"yellow": s.yellows.get(p.id, 0), "blue": s.blues.get(p.id, 0), "hurt": p.id in m.injuries})
          for p, r in sorted(s.on, key=lambda x: (slot_order.get(x[1], 20 + 10 * order[LINE[x[1]]])))]
    if getattr(s, "rolling", False):        # Freestyle: everyone off the pitch, who came off may come back on
        on_ids, free = {p.id for p, _ in s.on}, {p.id for p in s.pool()}
        seen, rest = set(), []
        for p in [q for q, _ in s.lineup.starters] + list(s.lineup.bench):
            if p.id not in on_ids and p.id not in seen:
                seen.add(p.id)
                rest.append(p)
        bench = [player(p, None, s.condition.get(p.id) if p.id in s.condition else None,
                        {"used": p.id not in free, "back": p.id in s.minutes_in,
                         "blue": s.blues.get(p.id, 0), "bin": max(1, s.bin[p.id]["until"] - m.tick) if p.id in s.bin else 0}) for p in rest]
    else:
        bench = [player(p, None, None, {"used": p.id in s.used_bench or p.id in gone}) for p in s.lineup.bench]
    off = [player(_anyone(g, pid), None, None, {"red": pid in m.reds, "hurt": pid in m.injuries})
           for pid in s.minutes_out if pid not in {p.id for p, _ in s.on}
           and (not getattr(s, "rolling", False) or pid in s.gone) and (pid not in s.bin or s.bin[pid].get("red"))]
    return {"club": club_brief(g, s.club, _young(g)), "formation": t.formation, "style": t.style, "marking": getattr(t, "marking", 50),
            "on": on, "bench": bench,
            "off": off, "subs_left": s.subs_left, "goals": s.goals, "pos": getattr(s, "pos", None),
            "rolling": bool(getattr(s, "rolling", False)), "fouls_half": _half_fouls(m, i), "foul_limit": m.foul_limit,
            "blue": m.blue_cards,
            "bin": [{"name": b["p"].name, "short": short(b["p"].name), "left": max(1, b["until"] - m.tick), "red": bool(b.get("red"))}
                    for b in s.bin.values()],
            "board": getattr(t, "board", None) or {}, "challenge": challenge_left(m, i)}


def challenge_left(m, i):
    """Freestyle: has the side still its challenge for this half?"""
    if not m.challenges:
        return None
    return i not in (getattr(m, "used_calls", {}).get(min(m.half, 3)) or [])


def _half_fouls(m, i):
    """Freestyle: the side's fouls in this half (the tenth gives the other side a free kick from the D)."""
    if not m.foul_limit:
        return None
    return (getattr(m, "half_fouls", {}).get(m.half) or [0, 0])[i]


def live_json(g, full: bool = True, lite: bool = False) -> dict:
    """full: include the user's match in detail. lite: the list of games only as [home goals, away goals, last
    event] (the club names, crests and stadiums were sent at kick-off)."""
    lv = g.live
    if not lv:
        return {"live": False}
    um = lv["games"][lv["user"]]["m"]
    clock = {"phase": lv.get("phase", "1H"), "progress": progress(um), "label": um.label if um.tick else 0,
             "pen": pen_info(g, lv["games"][lv["user"]]), "call": call_info(g, lv["games"][lv["user"]])}
    if lite:
        out = {"live": True, "minute": lv["minute"], "user": lv["user"], **clock,
               "scores": [[x["m"].sides[0].goals, x["m"].sides[1].goals, _last_event(x["m"], x["f"])]
                          for x in lv["games"]]}
        if full:
            out["match"] = game_detail(g, lv["user"])
        return out
    groups, gi = [], {}
    for k, x in enumerate(lv["games"]):
        f, m = x["f"], x["m"]
        cid = x["comp"]
        if cid not in gi:
            name = comp_title(g, cid)
            gi[cid] = len(groups)
            groups.append({"comp": cid, "name": name, "games": []})
        comp = comp_of(g, cid)
        ground, crowd = venue(g, cid, f)
        ti = tie_info(g, comp, f)
        if ti.get("stage") and ("stage" not in groups[gi[cid]] or k == lv["user"]):
            groups[gi[cid]]["stage"] = ti["stage"]       # the user's own match names the round
        groups[gi[cid]]["games"].append({
            "i": k, "home": club_brief(g, f.home, _young(g)), "away": club_brief(g, f.away, _young(g)),
            "first": ti.get("first"),
            "first_txt": ti.get("first_txt"),
            "hg": m.sides[0].goals, "ag": m.sides[1].goals, "last": _last_event(m, f),
            "stadium": ground, "crowd": crowd, "referee": _ref(m),
            "user": k == lv["user"]})
    out = {"live": True, "minute": lv["minute"], **clock, "groups": groups, "user": lv["user"], "date": g.date.isoformat(),
           "assistant_subs": getattr(g, "assistant_subs", False)}
    if full:
        out["match"] = game_detail(g, lv["user"])
    return out


def tie_info(g, comp, f) -> dict:
    """Where a match stands in its competition: 'Semi-finals, leg 2', and in a second leg the first leg's score
    (goals of this match's home club first, so it sits over the scoreboard; `first_txt` as it was played)."""
    from ..competition import KnockoutStage, RoundRobinStage
    if comp is None or not getattr(comp, "stages", None) or f.stage >= len(comp.stages):
        return {}
    st = comp.stages[f.stage]
    if isinstance(st, KnockoutStage):
        from .server import round_name
        try:
            label = round_name(st, f.round)
        except Exception:
            label = st.name
        ms = sorted((m for m in st.fixtures if m.round == f.round and m.tie == f.tie), key=lambda m: (m.date, id(m)))
        k = next((j for j, m in enumerate(ms) if m is f), 0)
        legs = st.round_legs(f.round) if f.round < getattr(st, "n_rounds", 99) else len(ms)
        out = {"stage": label}
        if getattr(f, "series", False):
            out["stage"] = f"{label}, game {k + 1}"
        elif legs == 2 and len(ms) == 2:
            out["stage"] = f"{label}, leg {k + 1}"
            first = ms[0]
            if k == 1 and first.played:
                a = f.home
                out["first"] = [first.home_goals if first.home == a else first.away_goals,
                                first.away_goals if first.home == a else first.home_goals]
                out["first_txt"] = (f"{team_name(g, first.home)} {first.home_goals} × {first.away_goals} "
                                    f"{team_name(g, first.away)}" + (f" (pens {first.pens[0]}–{first.pens[1]})"
                                                               if first.pens else ""))
        return out
    if isinstance(st, RoundRobinStage) and len(comp.stages) > 1:
        out = {"stage": f"{st.name}, matchday {f.round + 1}"}
        groups = getattr(st, "groups", None) or []
        names = getattr(st, "group_names", None)
        for gi, grp in enumerate(groups):
            if f.home in grp and len(groups) > 1:
                out["group"] = names[gi] if names and gi < len(names) else f"Group {chr(65 + gi)}"
                break
        return out
    return {}


def pen_info(g, x):
    """A penalty or a Freestyle shootout for the user's side, waiting for its taker: the players on the pitch, best
    takers first."""
    m = x["m"]
    pp = getattr(m, "pending_pen", None)
    if not pp:
        return None
    from .. import matchmodel as MM
    s = m.sides[pp["side"]]
    kind = pp.get("kind", "pen")
    skill = MM.TAKER_SKILL[kind]
    usual = (getattr(s.lineup, "takers", None) or {}).get(kind)
    on = sorted(((p, r) for p, r in s.on), key=lambda pr: (pr[1] == "GK", -skill(pr[0])))
    keeper = next((p.name for p, r in m.sides[1 - pp["side"]].on if r == "GK"), "")
    return {"kind": kind, "why": pp.get("why", ""), "limit": m.foul_limit, "label": pp["label"], "keeper": keeper, "usual": usual,
            "on": [{"id": p.id, "name": p.name, "short": short(p.name), "num": p.number, "role": r,
                    "skill": round(skill(p))} for p, r in on]}


def call_info(g, x):
    """Freestyle: a referee's decision the user may challenge, and what he sees on the screen."""
    m = x["m"]
    c = getattr(m, "pending_call", None)
    if not c or getattr(m, "pending_pen", None):
        return None
    from ..engine import call_hint
    return {"kind": c["kind"], "limit": m.foul_limit, "name": c["name"], "label": c["label"], "hint": call_hint(c["seen"]), "half": min(m.half, 3)}


def progress(m) -> float:
    """Share of the match played, added time included (for the clock bar)."""
    if m.pace != 1.0:                        # the clock stops: no added time
        return 1.0 if m.finished else round(min(1.0, m.tick / m.period_end[4 if len(m.added) > 2 else 2]), 3)
    total = m.period_end[2] + (m.added[0] if m.added[0] is not None else 5) + (m.added[1] if m.added[1] is not None else 7)
    if len(m.added) > 2:                     # extra time
        total += m.period_end[4] - m.period_end[2] + sum(a or 1 for a in m.added[2:])
    return 1.0 if m.finished else round(min(1.0, m.tick / total), 3)


def shootout_info(g, x) -> dict:
    """The user's match level after a decisive tie: the user picks the kickers."""
    m, f = x["m"], x["f"]
    if not m.finished or x["comp"] == "FRIENDLY":
        return {"needed": False}
    comp = comp_of(g, x["comp"])
    stage = comp.stage_for(f) if comp else None
    from ..competition import KnockoutStage
    from ..matchrules import decides
    league = bool(getattr(stage, "shootouts", False)) or decides(m.rules, stage)
    if league:                                      # a group stage or a league where a draw goes to a shoot-out
        ms = []
    elif not (isinstance(stage, KnockoutStage) and f.decisive):
        return {"needed": False}
    else:
        # the aggregate as if this match were over (the fixture is not recorded yet)
        ms = [] if getattr(f, "series", False) else \
            [q for q in stage.fixtures if q.round == f.round and q.tie == f.tie and q is not f and q.played]
    a = f.home
    ga = m.sides[0].goals + sum(q.home_goals if q.home == a else q.away_goals for q in ms)
    gb = m.sides[1].goals + sum(q.away_goals if q.home == a else q.home_goals for q in ms)
    if ga != gb:
        return {"needed": False}
    from .. import matchmodel as MM
    i = g.user_side(f) or 0
    run = m.rules["decider"] == "run"
    skill = MM.shootout_skill if run else MM.pen_skill
    on = sorted((p for p, r in m.sides[i].on), key=lambda p: -skill(p))
    return {"needed": True, "league": league, "run": run, "done": m.pens_result is not None,
            "result": list(m.pens_result) if m.pens_result else None,
            "kicks": [list(k) for k in m.kicks] if m.pens_result else [],
            "mine": i, "on": [{"id": p.id, "name": p.name, "short": short(p.name), "num": p.number,
                               "pen": round(skill(p)), "pos": detail(p)} for p in on]}


def game_detail(g, k: int) -> dict:
    """One live match in full: both line-ups and benches, events and statistics."""
    lv = g.live
    x = lv["games"][k]
    m, f = x["m"], x["f"]
    n = max(1, m.tick)
    mine = g.user_side(f)
    name = comp_title(g, x["comp"])
    comp = comp_of(g, x["comp"])
    ground, crowd = venue(g, x["comp"], f)
    return {"i": k, "comp": name, "comp_id": x["comp"], "mine": mine, "minute": lv["minute"], **tie_info(g, comp, f),
            "stadium": ground, "crowd": crowd, "referee": _ref(m),
            "events": [list(e) for e in m.events if e[2] in EV_KEEP],
            "stats": {"possession": round(100 * m.poss_sum / n) if m.tick else 50,
                      "shots": list(m.shots), "on_target": list(m.on_target),
                      "xg": [round(v, 1) for v in m.xg_total], "fouls": list(m.fouls), "corners": list(m.corners)},
            "var": bool(getattr(m, "var", False)), "weather": getattr(m, "weather", None),
            "label": m.label, "phase": m.phase, "added": list(m.added),
            "shootout": shootout_info(g, x) if mine is not None else {"needed": False},
            "sides": [side_json(g, m, 0), side_json(g, m, 1)]}


def live_action(g, path: str, body: dict) -> str:
    lv = g.live
    x = lv["games"][lv["user"]]
    m, f = x["m"], x["f"]
    i = g.user_side(f) or 0
    pos = getattr(m.sides[i], "pos", None)
    if path == "/api/live/sub":
        r = m.sub(i, body["out"], body["in"])
        if pos and body["out"] in pos and not r:       # the new man takes the place drawn for the one he replaces
            pos[body["in"]] = pos.pop(body["out"])
        return r
    if path == "/api/live/swap":
        m.swap(i, body["a"], body["b"])
        if pos and body["a"] in pos and body["b"] in pos:
            pos[body["a"]], pos[body["b"]] = pos[body["b"]], pos[body["a"]]
        return ""
    if path == "/api/live/tactic" and pos and body.get("marking") is None:
        m.sides[i].pos = None                           # a preset formation: its own shape again
    if path == "/api/live/tactic":
        cur = m.sides[i].lineup.tactic
        if body.get("marking") is not None and not body.get("formation") and not body.get("style"):
            m.set_marking(i, body["marking"])
            return ""
        t = Tactic(body.get("formation") if body.get("formation") in FORMATIONS else cur.formation,
                   body.get("style") if body.get("style") in STYLES else cur.style, getattr(cur, "marking", 50),
                   getattr(cur, "board", None))
        team = m.sides[i].club
        fam = g.w.clubs[team].familiarity.get(t.style, 0.5) if team in g.w.clubs else 0.75
        m.set_tactic(i, t, fam)
        return ""
    if path == "/api/live/shootout":
        info = shootout_info(g, x)
        if not info.get("needed") or info.get("done"):
            return ""
        orders = [None, None]
        orders[i] = [pid for pid in body.get("order", []) if isinstance(pid, str)]
        m.pens_result = m.shootout(tuple(orders))
        return ""
    if path == "/api/live/penalty":
        if getattr(m, "pending_pen", None) and m.pending_pen["side"] == i:
            m.take_penalty(body.get("player"))
        return ""
    if path == "/api/live/challenge":
        c = getattr(m, "pending_call", None)
        if c and c["side"] == i:
            m.answer_call(bool(body.get("challenge")))
        return ""
    if path == "/api/live/board":                       # the tactics board during the match (fm/tactics.py)
        from .. import tactics as TB
        from dataclasses import replace
        t = m.sides[i].lineup.tactic
        m.sides[i].lineup.tactic = replace(t, board=TB.clean(body.get("board"), {p.id for p, _ in m.sides[i].lineup.starters} | {p.id for p in m.sides[i].lineup.bench}) or None)
        m._style_params()
        m.dirty = True
        return ""
    if path == "/api/live/roles":
        m.set_roles(i, {k: v for k, v in (body.get("roles") or {}).items() if v in ORDER},
                    body.get("formation") if valid_formation(body.get("formation")) else None)
        if isinstance(body.get("pos"), dict):
            m.sides[i].pos = {k: v for k, v in body["pos"].items() if isinstance(v, list) and len(v) == 2}
        return ""
    if path == "/api/live/assistant":
        g.assistant_subs = bool(body.get("on"))
        m.auto_subs[i] = g.assistant_subs
        return ""
    raise KeyError(path)
