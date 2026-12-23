"""The transfer butterfly effect: every deal the user made, and what came of it.

A stint is a player's time at one of the user's clubs as the user's player: how he came (signed, for how much, from
the academy) and how he left (sold, for how much, released), then everything after: his later moves and fees, his
rating then, now and at his peak, the titles his clubs won with him, and his seasons as a regular. The record comes
from the full transfer history (fm/history.py: every paid move of the world since the AI market, fm/aimarket.py, and
the free moves of players with a past under the user).

Verdicts (shown on the screen):
  The one that got away   a player he let go later moved for at least five times what he got, and at least €10m
  Scouting coup           signed for €2m or less (or free, or from the academy) and sold for €10m or more
  Good business           sold for at least twice his price and €5m more
  Sold at the right time  sold for €1m or more, and has never been as good since
  Bargain                 signed for €3m or less and became a regular and an 80
Notes (inbox, from the club historian, only for moves made after this module exists):
  The one that got away   when such a move happens
  A former player's big move   another move of €40m or more
  A scouting coup         when the user sells such a player
"""
from __future__ import annotations

import traceback
from datetime import date

from . import history as H

GOT_AWAY_X, GOT_AWAY_MIN = 5.0, 10e6
COUP_IN, COUP_OUT = 2e6, 10e6
BIG_MOVE = 40e6
BARGAIN_IN, BARGAIN_PEAK = 3e6, 80
ARRIVE = ("transfer", "free", "pre-contract", "loan → transfer", "academy", "moved")
LEAVE = ("sale", "transfer", "loan → transfer", "free", "pre-contract", "released", "contract ended", "moved")


def _h(g):
    h = H.state(g)
    h.setdefault("peaks", {})
    h.setdefault("butterfly_posted", {})
    return h


def _eur(x) -> str:
    x = x or 0
    if x >= 1e6:
        return f"€{x / 1e6:.1f}M".replace(".0M", "M")
    if x >= 1e3:
        return f"€{x / 1e3:.0f}K"
    return "nothing" if not x else f"€{x:.0f}"


# ------------------------------------------------------------------------------------------------ stints
def _under(spells, club, day: str, approx: bool = False) -> dict | None:
    for s in spells:
        if s["club"] != club:
            continue
        if s["from"] <= day <= (s["to"] or "9999"):
            return s
        if approx and s["from"] <= day[:4] + "-12-01" and (s["to"] or "9999") >= f"{int(day[:4]) + 1}-01-20":
            return s
    return None


_CACHE = {}


def stints(g, only: str | None = None) -> list:
    """Every stint of a player at one of the user's clubs under the user, oldest first (only: that player's)."""
    h = _h(g)
    key = (id(g), g.date, len(h["transfers"]), g.user)
    if _CACHE.get("key") == key:
        return _CACHE["stints"] if only is None else [s for s in _CACHE["stints"] if s["pid"] == only]
    spells = H._spells(g)
    clubs = {s["club"] for s in spells}
    moves = {}
    for t in h["transfers"]:
        if t.get("pid") and (only is None or t["pid"] == only):
            moves.setdefault(t["pid"], []).append(t)
    out = []
    for pid, ms in moves.items():
        if not any(t.get("from") in clubs or t.get("to") in clubs for t in ms):
            continue
        ms = sorted(ms, key=lambda t: t.get("date") or "")
        open_ = None
        for i, t in enumerate(ms):
            day = t.get("date") or ""
            ap = bool(t.get("approx"))
            if open_ is None and t.get("to") in clubs and t.get("kind") in ARRIVE and _under(spells, t["to"], day, ap):
                open_ = {"pid": pid, "club": t["to"], "arrive": t, "leave": None, "after": []}
                out.append(open_)
                continue
            src = t.get("from")
            if src in clubs and t.get("kind") in LEAVE and _under(spells, src, day, ap):
                if open_ is not None and open_["club"] == src:
                    open_["leave"] = t
                elif open_ is None:              # he was there before the user came, or before the record begins
                    open_ = {"pid": pid, "club": src, "arrive": None, "leave": t, "after": []}
                    out.append(open_)
                else:
                    continue
                open_["after"] = [x for x in ms[i + 1:]]
                open_ = None
            elif open_ is not None and src == open_["club"] and t.get("kind") in LEAVE:
                open_ = None                     # he left after the user had gone
    for s in out:                               # no arrival on record, but he came through this club's academy
        p = g.w.players.get(s["pid"])
        if s["arrive"] is None and p is not None and getattr(p, "youth_club", None) == s["club"]:
            s["arrive"] = {"date": None, "pid": s["pid"], "name": p.name, "from": None, "to": s["club"],
                           "from_name": "the academy", "to_name": H._name(g, s["club"]), "fee": 0.0, "kind": "academy"}
    for s in out:                               # the story after he left ends when he comes back to the user
        cut = next((i for i, x in enumerate(s["after"]) if x.get("to") in clubs), None)
        if cut is not None:
            s["after"] = s["after"][:cut + 1]
    out.sort(key=lambda s: (s["leave"] or s["arrive"] or {}).get("date") or "")
    if only is None:
        _CACHE["key"], _CACHE["stints"] = key, out
    return out


def _paid(t) -> float:
    return float(t.get("fee") or 0) if t and t.get("kind") not in ("released", "contract ended") else 0.0


def _known(t) -> bool:
    return bool(t) and not t.get("approx")


# ------------------------------------------------------------------------------------------------ a player's story
def _titles_after(g, p, club_left, year_left: int) -> list:
    """Titles his clubs won in the seasons after he left (by his club at each season's end)."""
    at = {r["year"]: r.get("club") for r in (p.record or []) if r.get("year")}
    if p.club_id:
        at.setdefault(g.year, p.club_id)
    out = []
    for hy in getattr(g, "history", []) or []:
        y = hy.get("year")
        if not y or y < year_left:
            continue
        club = at.get(y)
        if not club or club == club_left:
            continue
        for comp, winner in (hy.get("champions") or {}).items():
            if winner == club:
                from .web import trophies
                name = trophies._strip_year(trophies.comp_name(g, comp, hy))
                out.append({"year": y, "comp": name, "club": H._name(g, club)})
    return out


def _seasons_after(g, p, club_left, year_left: int) -> list:
    out = []
    for r in p.record or []:
        if (r.get("year") or 0) < year_left or r.get("club") == club_left or not r.get("club"):
            continue
        share = r.get("share") or 0
        out.append({"year": r["year"], "club": H._name(g, r["club"]),
                    "role": "regular" if share >= 0.5 else "squad player" if share >= 0.2 else "rarely played"})
    return out


def _verdicts(s, p, peak, apps) -> list:
    out = []
    got = _paid(s["leave"]) if _known(s["leave"]) else None
    paid = _paid(s["arrive"]) if _known(s["arrive"]) else None
    cheap = paid is not None and (s["arrive"].get("kind") in ("free", "pre-contract", "academy") or paid <= COUP_IN)
    later = max((_paid(x) for x in s["after"]), default=0.0)
    if got is not None and later >= max(GOT_AWAY_MIN, GOT_AWAY_X * got):
        out.append("The one that got away")
    if got is not None and cheap and got >= COUP_OUT:
        out.append("Scouting coup")
    elif got is not None and paid and got >= max(2 * paid, paid + 5e6):
        out.append("Good business")
    r0 = (s["leave"] or {}).get("rating")
    if got and got >= 1e6 and r0 and peak and peak[0] <= r0 + 0.5 and p.rating <= r0 - 2 and not out:
        out.append("Sold at the right time")
    if paid is not None and (cheap or paid <= BARGAIN_IN) and peak and peak[0] >= BARGAIN_PEAK \
            and (apps or [0, 0, 0, 0])[3] >= 1 and "Scouting coup" not in out:
        out.append("Bargain")
    return out


def story(g, s) -> dict:
    """A stint as the screen shows it."""
    from . import legacy
    h = _h(g)
    p = g.w.players.get(s["pid"])
    a, l = s["arrive"], s["leave"]
    name = (a or l or {}).get("name") or (p.name if p else "?")
    peak = h["peaks"].get(s["pid"])
    if p is not None:
        cur = [round(p.rating, 1), g.year, H._name(g, p.club_id) if p.club_id else None]
        if peak is None or cur[0] > peak[0]:
            peak = cur
    apps = legacy._state(g).get("clubs", {}).get(s["club"], {}).get(s["pid"])
    year_left = int((l.get("date") or "0")[:4]) if l else None
    out = {
        "pid": s["pid"], "name": name, "pos": p.position if p else "", "age": p.age if p else None,
        "club": H._name(g, s["club"]), "club_id": s["club"],
        "arrive": None if a is None else {"date": a.get("date"), "from": a.get("from_name"), "fee": _paid(a),
                                          "kind": a.get("kind"), "rating": a.get("rating"), "approx": not _known(a)},
        "leave": None if l is None else {"date": l.get("date"), "to": l.get("to_name"), "fee": _paid(l),
                                         "kind": l.get("kind"), "rating": l.get("rating"), "approx": not _known(l)},
        "for_you": None if not apps else {"apps": apps[0], "goals": apps[1], "regular": apps[3], "titles": apps[6],
                                          "estimated": bool(apps[7])},
        "after": [{"date": x.get("date"), "from": x.get("from_name"), "to": x.get("to_name"), "fee": _paid(x),
                   "kind": x.get("kind"), "approx": not _known(x)} for x in s["after"]],
        "now": None if p is None else {"rating": round(p.rating, 1), "potential": round(p.potential or p.rating),
                                       "club": H._name(g, p.club_id) if p.club_id else None,
                                       "club_id": p.club_id, "retired": bool(p.retired),
                                       "with_you": bool(g.user and p.club_id == g.user)},
        "peak": peak,
    }
    if p is not None and l is not None:
        out["titles_after"] = _titles_after(g, p, s["club"], year_left)
        out["seasons_after"] = _seasons_after(g, p, s["club"], year_left)
    else:
        out["titles_after"], out["seasons_after"] = [], []
    out["net"] = None if (l and not _known(l)) or (a and not _known(a)) else (_paid(l) if l else 0.0) - (_paid(a) if a else 0.0)
    out["later_top"] = max((x["fee"] for x in out["after"]), default=0.0)
    out["verdicts"] = _verdicts(s, p, peak, apps) if p is not None else []
    return out


def page(g) -> dict:
    """The transfer history screen: every deal under the user, sold and signed, with the summary."""
    backfill(g)
    rows = [story(g, s) for s in stints(g)]
    sold = [r for r in rows if r["leave"]]
    signed = [r for r in rows if r["arrive"] and r["arrive"]["kind"] != "academy"]
    spent = sum(r["arrive"]["fee"] for r in signed if not r["arrive"]["approx"])
    got = sum(r["leave"]["fee"] for r in sold if not r["leave"]["approx"])

    def sold_key(r):
        return (len(r["verdicts"]) > 0, r["later_top"], r["leave"]["fee"], r["peak"][0] if r["peak"] else 0)

    def signed_key(r):
        fy = r["for_you"] or {}
        return (len(r["verdicts"]) > 0, fy.get("apps", 0) + 3 * fy.get("goals", 0), r["arrive"]["fee"])

    sold.sort(key=sold_key, reverse=True)
    signed.sort(key=signed_key, reverse=True)
    since = min((r[k]["date"] for r in rows for k in ("arrive", "leave") if r[k] and r[k].get("date")), default=None)
    real = [t.get("date") for t in _h(g)["transfers"] if not t.get("approx") and t.get("date")]
    return {"sold": sold, "signed": signed, "since": since, "since_fees": min(real) if real else None,
            "summary": {"spent": spent, "received": got, "net": got - spent, "signed": len(signed), "sold": len(sold),
                        "got_away": sum("The one that got away" in r["verdicts"] for r in sold),
                        "coups": sum("Scouting coup" in r["verdicts"] for r in rows)}}


def player(g, pid: str) -> list:
    """The stints of one player (for his card)."""
    return [story(g, s) for s in stints(g) if s["pid"] == pid]


# ------------------------------------------------------------------------------------------------ backfill
def backfill(g):
    """Once per save: the moves before the full record began, from the players' season records (their club at
    each season's end, the last seven seasons). The fee is unknown ("approx"); a move counts as the user's only when
    he was in charge of that club at the end of one season and the start of the next."""
    h = _h(g)
    if h.get("butterfly_backfilled"):
        return
    h["butterfly_backfilled"] = g.date.isoformat()
    spells = H._spells(g)
    clubs = {s["club"] for s in spells}

    def held(club, y):          # in charge from the end of season y to the start of y + 1
        return any(s["club"] == club and s["from"] <= f"{y}-12-01" and (s["to"] or "9999") >= f"{y + 1}-01-20"
                   for s in spells)

    have = {}
    for t in h["transfers"]:
        have.setdefault(t.get("pid"), []).append(t)
    names = lambda c: H._name(g, c) if c else "free agency"
    add = []
    for p in g.w.players.values():
        rec = [r for r in (p.record or []) if r.get("year")]
        if len(rec) < 2 or not any(r.get("club") in clubs for r in rec):
            continue
        rec.sort(key=lambda r: r["year"])
        for a, b in zip(rec, rec[1:]):
            src, dst = a.get("club"), b.get("club")
            if src == dst or b["year"] != a["year"] + 1:
                continue
            y = a["year"]
            if any((t.get("from"), t.get("to")) == (src, dst) and str(y) <= (t.get("date") or "")[:4] <= str(y + 1)
                   for t in have.get(p.id, [])):
                continue                     # the real record has it
            if (src in clubs or dst in clubs) and not (held(src, y) if src in clubs else held(dst, y)):
                continue                     # one of his clubs, but not while the user was there
            add.append({"date": f"{y}-12-31", "pid": p.id, "name": p.name, "from": src, "to": dst,
                        "from_name": names(src), "to_name": names(dst), "fee": None, "kind": "moved", "approx": True})
    h["transfers"].extend(add)
    h["transfers"].sort(key=lambda t: t.get("date") or "")
    _CACHE.clear()
    return len(add)


# ------------------------------------------------------------------------------------------------ peaks
def update_peaks(g):
    """Monthly: the best rating of every player with a stint under the user."""
    h = _h(g)
    pk = h["peaks"]
    for pid in {s["pid"] for s in stints(g)}:
        p = g.w.players.get(pid)
        if p is None or p.retired:
            continue
        r = round(p.rating, 1)
        if pid not in pk or r > pk[pid][0]:
            pk[pid] = [r, g.year, H._name(g, p.club_id) if p.club_id else None]


def daily(g):
    if not _h(g).get("butterfly_backfilled"):
        try:
            backfill(g)
        except Exception:
            traceback.print_exc()
    if g.date.day == 2:
        try:
            update_peaks(g)
        except Exception:
            traceback.print_exc()


# ------------------------------------------------------------------------------------------------ notes
def on_transfer(g, t: dict) -> bool:
    """A move of a player with a past under the user: a note when it makes a story. True when one was posted."""
    try:
        return _on_transfer(g, t)
    except Exception:
        traceback.print_exc()
        return False


def _note(g, key, subject, text) -> bool:
    h = _h(g)
    if key in h["butterfly_posted"]:
        return False
    from . import messages
    messages.note(g, "history", text, subject=subject, news=False, sender="Club historian")
    h["butterfly_posted"][key] = g.date.isoformat()
    return True


def _on_transfer(g, t) -> bool:
    pid, fee = t.get("pid"), _paid(t)
    if not pid:
        return False
    mine = stints(g, pid)
    if not mine:
        return False
    p = g.w.players.get(pid)
    if g.user in (t.get("from"), t.get("to")):
        s = next((x for x in reversed(mine) if x["leave"] == t), None)
        if s is None or not s["arrive"] or fee < COUP_OUT:
            return False
        a = s["arrive"]
        paid = _paid(a)
        if a.get("kind") not in ("free", "pre-contract", "academy") and paid > COUP_IN:
            return False
        how = (f"came through the academy at {H._name(g, s['club'])}" + (f" in {_month(a['date'])}" if a.get("date") else "")
               if a.get("kind") == "academy" else
               f"arrived on a free from {a.get('from_name')}" if not paid else
               f"cost {_eur(paid)} from {a.get('from_name')}")
        if a.get("kind") != "academy":
            how += f" in {_month(a.get('date'))}"
        return _note(g, f"coup|{pid}|{t.get('date')}", f"A scouting coup: {t.get('name')}",
                     f"{t.get('name')} {how}. Today he leaves for {t.get('to_name')} "
                     f"for {_eur(fee)}. That is the kind of deal the board remembers.")
    s = next((x for x in reversed(mine) if x["leave"] and t in x["after"]), None)
    if s is None or fee <= 0:
        return False
    l = s["leave"]
    got = _paid(l)
    club = H._name(g, s["club"])
    when = _month(l.get("date"))
    how_left = (f"sold to {l.get('to_name')} for {'just ' if fee >= max(GOT_AWAY_MIN, GOT_AWAY_X * got) else ''}{_eur(got)}" if got else
                f"let go on a free" + (f" to {l.get('to_name')}" if l.get("to_name") and l.get("to") else ""))
    pos = {"GK": "goalkeeper", "DF": "defender", "MF": "midfielder", "FW": "forward"}.get(p.position if p else "", "player")
    if fee >= max(GOT_AWAY_MIN, GOT_AWAY_X * got):
        then = f" He was rated {l['rating']:.0f} then; he is {p.rating:.0f} now." if l.get("rating") and p else ""
        return _note(g, f"away|{pid}|{t.get('date')}", "The one that got away",
                     f"Former {club} {pos} {t.get('name')} has completed a {_eur(fee)} move to {t.get('to_name')} "
                     f"from {t.get('from_name')}. He was {how_left} in {when}, while you were in charge.{then}")
    if fee >= BIG_MOVE:
        return _note(g, f"move|{pid}|{t.get('date')}", f"{t.get('name')} joins {t.get('to_name')}",
                     f"{t.get('name')}, who played for you at {club}, joins {t.get('to_name')} from "
                     f"{t.get('from_name')} for {_eur(fee)}. He left you in {when}, {how_left}.")
    return False


def _month(day) -> str:
    try:
        return date.fromisoformat(day).strftime("%B %Y")
    except (TypeError, ValueError):
        return "the past"
