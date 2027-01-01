"""Local web interface: python3 -m fm.web [--load saves/X.fm.gz] [--port 8765], then open http://localhost:8765

Standard library only. One game per server process; everything runs on this machine.
"""
from __future__ import annotations

from .. import celebrate as _celebrate, injuries as _inj
from .. import women

import argparse
import io
import json
import os
import mimetypes
mimetypes.add_type("image/webp", ".webp")
import threading
import traceback
from dataclasses import asdict
from datetime import date

from pathlib import Path
from urllib.parse import quote, parse_qs, urlparse

from .. import academy, commercial, creator, scouting, u20, editor, faces, intl, market, messages, renewals, search, transfers, world
from datetime import timedelta
from .. import morale as _morale
from ..competition import KnockoutStage, RoundRobinStage
from . import trophies
from .. import replay
from ..finance import wage_bill
from ..kits import PATTERNS
from .. import kits as kits_mod
from .. import merch
from .. import genlogo


def brand_url(m, name):
    """The url of a sponsor's or kit maker's logo: its real logo, or for a made-up sponsor its drawn emblem.
    n: how many logos the company has, when there is a choice (kit.js adds v, the one chosen for the kit)."""
    n = len(m.logo_versions(name)) if name else 0
    if not n and not (name and genlogo.is_generic(m, name)):
        return None
    return f"/img/brand?name={quote(name)}" + (f"&n={n}" if n > 1 else "")
from ..model import FORMATIONS, Kit
from ..season import Game
from ..styles import STYLES
from ..matchmodel import marking_level
from .. import music, playersearch, referees
from ..training import FOCUS, FOCUS_LABELS, INTENSITY, TARGETS as TRAINING_TARGETS, targets_json
from . import career, live

STATIC = Path(__file__).with_name("static")
ROOT = Path(__file__).resolve().parents[3]
SAVES = Path(__file__).resolve().parents[2] / "saves"


def round_name(s, r: int) -> str:
    """Final, Semi-finals, ... from the number of clubs left; a preliminary round is the Play-off."""
    labels = getattr(s, "round_labels", None)
    if labels and r < len(labels):
        return labels[r]
    if s.prelim and r == 0:
        return "Play-off"
    left = 2 ** (s.n_rounds - r)
    return {2: "Final", 4: "Semi-finals", 8: "Quarter-finals"}.get(left, f"Round of {left}")



CONFEDERATIONS = {"UEFA", "CONMEBOL", "CONCACAF", "AFC", "CAF", "OFC", "FIFA"}


def region_of(comp) -> str:
    """The Tables tab's grouping: a club competition's country, or International for the confederations' and
    FIFA's."""
    c = getattr(comp, "country", "") or ""
    return "International" if c in CONFEDERATIONS or not c else c

from ..model import ban_scope


def table_rules(g) -> list:
    """The rules of an Experimental career that change the points in the tables."""
    from .. import freestyle, matchrules
    r = freestyle.career_rules(g)
    return matchrules.summary({**matchrules.NORMAL, "draws": r["draws"], "bonus": r["bonus"]}) if r else []


class App:
    def __init__(self, game: Game | None):
        self.game = game
        self.world = game.w if game else None
        self.lock = threading.Lock()
        self.progress = {}
        self.pause_calendar = threading.Event()
        self.last_match = None
        self.base = None                 # a fresh world (with the club editor's changes) for new games and the editor
        self.base_lock = threading.Lock()

    def ban_comp(self):
        """The competition whose suspensions the screens show: that of the user's next club match (fm/model.py)."""
        g = self.game
        try:
            from .. import secondteam
            f = secondteam.next_fixture(g) if g and g.user else None
        except Exception:
            return None
        if f is None:
            return None
        return "" if f.comp in (None, "FRIENDLY") else f.comp

    def base_world(self):
        with self.base_lock:
            if self.base is None:
                self.base = world.load()
            return self.base

    def base_women(self):
        """A fresh women's world (fm/women.py), for the New game screen."""
        with self.base_lock:
            if getattr(self, "base_w", None) is None:
                self.base_w = women.load()
            return self.base_w

    def _reload_base(self):
        def run():
            with self.base_lock:
                self.base = world.load()
        threading.Thread(target=run, daemon=True).start()

    # --------------------------------------------------------------- saves
    @staticmethod
    def save_meta(g, path: Path, rotation=None):
        c = g.w.clubs.get(g.user) if g.user else None
        from .. import jobs as _jobs
        meta = {"club": c.name if c else None, "club_id": c.id if c else None, "date": g.date.isoformat(),
                "year": g.year, "badge": f"/img/badge?club={c.id}" if c and c.badge else None,
                "manager": _jobs.career(g).get("name")}
        if rotation:
            meta["rotation"] = rotation
        with path.with_suffix("").with_suffix(".meta.json").open("w", encoding="utf-8") as stream:
            json.dump(meta, stream)
        return meta

    def saves(self) -> list:
        out = []
        SAVES.mkdir(exist_ok=True)
        for f in sorted(SAVES.glob("*.fm.gz"), key=lambda f: -f.stat().st_mtime):
            mf = Path(str(f).replace(".fm.gz", ".meta.json"))
            meta = json.load(open(mf)) if mf.exists() and mf.stat().st_mtime >= f.stat().st_mtime - 5 else None
            out.append({"name": f.name[:-6], "saved": date.fromtimestamp(f.stat().st_mtime).isoformat(),
                        "time": f.stat().st_mtime, "mb": round(f.stat().st_size / 1e6, 1), **(meta or {})})
        return out

    def backfill_meta(self):
        """Labels (club, date) for saves made before they were written next to each save."""
        for s in self.saves():
            if s.get("date"):
                continue
            try:
                import gzip, pickle
                g = pickle.load(gzip.open(SAVES / f"{s['name']}.fm.gz"))
                self.save_meta(g, SAVES / f"{s['name']}.fm.gz")
            except Exception:  # noqa: BLE001
                traceback.print_exc()

    def checkpoint(self):
        """Rotate only a backup that we created. A manual save can use any name."""
        slots = self.saves()
        name = next((s["name"] for s in slots if s.get("rotation") == "year-end"), None)
        if not name:
            used = {s["name"].casefold() for s in slots}
            name = "Season backup"
            i = 2
            while name.casefold() in used:
                name = f"Season backup {i}"
                i += 1
        path = SAVES / f"{name}.fm.gz"
        self.g().save(str(path))
        self.save_meta(self.g(), path, rotation="year-end")
        return path

    def change_year(self):
        g = self.g()
        if not season_break(g) or getattr(g, "live", None) or getattr(g, "replay", None):
            return {"ok": False, "msg": "Finish the remaining matches first."}
        self.progress = {"phase": "Saving a recovery copy on this device", "number": 2}
        path = self.checkpoint()
        try:
            for number, caption in enumerate(year_steps(g), 3):
                self.progress = {"phase": caption, "number": number}
        except Exception as exc:
            self.progress = {"phase": "Restoring the December save", "number": 0}
            self.game = Game.load(str(path))
            self.world = self.game.w
            self.last_match = None
            raise ValueError(f"Your December career was restored. {exc}") from exc
        return {"ok": True, "year": g.year}

    def advance(self, body):
        for item in calendar_steps(self.g(), body):
            if isinstance(item, dict):
                return item
            if self.pause_calendar.is_set():
                return {"ok": True, "reason": "paused", "paused": True}
            self.progress = {"day": item}

    # --------------------------------------------------------------- helpers
    def g(self) -> Game:
        if not self.game:
            raise ValueError("no game")
        return self.game

    def real_sponsors(self, cid: str) -> dict:
        """The kit maker and shirt sponsors a new game gives the club (its real deals, commercial.real_deals), with
        logo urls when we have them: what the Club editor draws on its kits."""
        m = self.game.market if self.game else getattr(self, "_market", None)
        if m is None:
            m = self._market = commercial.Market()
        out = {}
        for slot, d in (m.club_deals.get(cid) or {}).items():
            name = commercial.clean_partner(d) if isinstance(d, str) else None
            if slot in ("kit", "master", "back", "sleeve", "shorts") and name:
                out[slot] = {"name": name, "logo": brand_url(m, name)}
        low = commercial.lower_back(m, m.club_deals.get(cid) or {})
        if low:
            out["lowback"] = {"name": low, "logo": brand_url(m, low)}
        return out

    def club_json(self, cid: str, full: bool = False) -> dict:
        g = self.g()
        if intl.is_nat(cid):                       # a national team
            return intl.team_json(g, cid)
        c = g.w.clubs[cid]
        kit = commercial.active(c, "kit")
        d = {"id": c.id, "name": c.name, "country": c.country, "state": c.state, "city": c.city, "women": women.is_club(c),
             "exposure": round(c.exposure, 1), "strength": round(world.strength(g.w, cid), 1),
             "badge": f"/img/badge?club={cid}" if c.badge else None, "colors": c.colors,
             "supplier": kit.partner if kit else None,
             "supplier_logo": f"/img/brand?name={quote(kit.partner)}" if kit and g.market.logo(kit.partner) else None,
             "supplier_mono": bool(kit and commercial.mono_logo(kit.partner))}
        if full:
            master = commercial.active(c, "master")
            # shirt sponsors that the kit drawing shows (front, sleeve, shorts), with logo urls when we have them
            shown = {}
            for slot in ("master", "sleeve", "shorts", "back", *commercial.EXTRA_SLOTS):
                k = commercial.active(c, slot)
                if k:
                    shown[slot] = {"name": k.partner,
                                   "logo": brand_url(g.market, k.partner)}
            d.update({"shirt_sponsors": shown,
                      "money": round(c.money), "wages": round(wage_bill(g, cid)), "stadium": c.stadium,
                      "morale": round(c.morale), "morale_txt": _morale.describe(c.morale),
                      "kits": {k: kits_mod.to_json(v) for k, v in c.kits.items()},
                      "master": master.partner if master else None,
                      "exposure_history": c.exposure_history, "level": g.levels.get(cid),
                      "division_factor": g.division_factor(cid),
                      "competitions": [{"id": k, "name": v.name} for k, v in g.comps.items() if cid in v.clubs]})
        return d

    def club_page(self, cid: str) -> dict:
        from .. import nations, positions
        g = self.g()
        c = g.w.clubs[cid]
        d = self.club_json(cid, True)
        if cid != g.user:
            d.pop("money", None)
            d.pop("wages", None)
        d["capacity"] = c.capacity
        d["mine"] = cid == g.user
        from .. import honours as _hon             # its trophies, before and during the career (fm/honours.py)
        d["honours"] = _hon.club(g, cid)
        from .. import fans as _fans
        d["fans"] = _fans.club_json(g, c)          # fan base: size and loyalty out of 5 (fm/fans.py)
        from .. import rivalry as _riv
        d["rivals"] = [{"id": o, "name": g.w.clubs[o].name, "badge": f"/img/badge?club={o}" if g.w.clubs[o].badge else None,
                        "rating": r, "derby": n, "feel": _riv.describe(r)} for o, r, n in _riv.rivals_of(g.w, cid)[:8]]
        from .. import history as _hist, legacy as _leg       # its legends (once the history is read: fm/legacy.py)
        d["legends"] = _leg.legends(g, cid, 6) if _hist.state(g).get("legacy_backfilled") else []
        from .. import jobs as _jobs
        jm = _jobs.market(g)
        d["interest"] = cid in jm["interest"]
        d["vacant"] = cid in jm["vacancies"]
        from .. import managers as _mg                # its manager (fm/managers.py)
        _mg.ensure(g)
        mp = _mg.at(g, cid)
        d["manager"] = {"id": mp["id"], "name": mp["name"], "nat": mp.get("nat"), "age": _mg.age(g, mp),
                        "since": mp["since"]} if mp else None
        if mp:
            from .. import coaching as _co
            try:
                _pl = _co.describe(g, mp, cid)
                d["manager"]["style"] = (_pl.get("now") or {}).get("style") or _pl["style"]
            except Exception:
                pass
        comps = []
        for k, comp in g.comps.items():
            if cid not in comp.clubs:
                continue
            e = {"id": k, "name": comp.name, "kind": comp.kind}
            st = comp.stages[0] if comp.stages else None
            if isinstance(st, RoundRobinStage):
                for gi, rows in enumerate(st.tables()):
                    for i, r in enumerate(rows):
                        if r.club == cid:
                            e.update(place=i + 1, of=len(rows), pts=r.pts, played=r.p,
                                     group=(st.group_names[gi] if getattr(st, "group_names", None) else None)
                                     if len(st.groups) > 1 else None)
            champ = comp.champion()
            if champ:
                e["champion"] = champ == cid
            comps.append(e)
        d["comps"] = sorted(comps, key=lambda e: (e["kind"] not in ("league", "state"), e["name"]))
        played, upcoming = [], []
        for k, comp in g.comps.items():
            for f in comp.fixtures:
                if cid in (f.home, f.away):
                    (played if f.played else upcoming).append((f, comp.name))
        played.sort(key=lambda x: x[0].date)
        upcoming.sort(key=lambda x: x[0].date)
        def fx(f, name):
            home = f.home == cid
            gf, ga = (f.home_goals, f.away_goals) if home else (f.away_goals, f.home_goals)
            res = None
            if f.played:
                res = "W" if gf > ga else "L" if gf < ga else ("W" if f.pens and (f.pens[0] > f.pens[1]) == home
                                                              else "L" if f.pens else "D")
            return {"date": f.date.isoformat(), "comp": name, "home": home, "opp": self.club_json(f.away if home else f.home),
                    "gf": gf, "ga": ga, "res": res}
        d["recent"] = [fx(f, n) for f, n in played[-8:]][::-1]
        d["next"] = [fx(f, n) for f, n in upcoming[:3]]
        squad = sorted(g.w.squad(cid), key=positions.sort_key)
        d["squad"] = [{"id": p.id, "name": p.name, "num": p.number, "pos": positions.detail(p), "alts": positions.alts(p),
                       "line": positions.LINE[positions.detail(p)], "age": p.age, "nat": p.nationality,
                       "flag": nations.flag(nations.canonical(p.nationality)) if nations.canonical(p.nationality) else "",
                       "rating": round(p.rating), "potential": scouting.potential_view(g, p), "value": p.value_eur,
                       "apps": p.season_stats["apps"], "goals": p.season_stats["goals"],
                       "assists": p.season_stats["assists"], "injured": p.injured_days, "injury": _inj.label(p),
                       "ask": market.asking_price(g, p.id) if cid != g.user and not p.loan else None,
                       "wage": p.wage, "until": p.contract_until,
                       "loan": ({"from": g.w.clubs[p.loan["from"]].name, "until": p.loan["until"]} if p.loan else None)}
                      for p in squad]
        ages = [p.age for p in squad if p.age]
        d["summary"] = {"players": len(squad), "avg_age": round(sum(ages) / len(ages), 1) if ages else None,
                        "value": round(sum(p.value_eur or 0 for p in squad)),
                        "foreign": sum(1 for p in squad if nations.canonical(p.nationality) and
                                       nations.canonical(p.nationality) != nations.canonical(c.country))}
        return d

    def player_json(self, p) -> dict:
        from .. import attributes as _attributes
        st = p.season_stats
        from .. import positions as _pos, stylefit as _sf
        from ..styles import STYLES as _ST
        g = self.g()
        cur = g.tactic(g.user).style if g.user in g.w.clubs and p.club_id == g.user else None
        pro = p.id in g.w.players                       # not an academy junior (fm/u20.py)
        return {"id": p.id, "name": p.name, "num": p.number, "pos": _pos.detail(p), "line": _pos.LINE[_pos.detail(p)],
                "alts": _pos.alts(p), "styles": [{"id": k, "en": v["en"], "fit": _sf.bonus(p, k)} for k, v in _ST.items()
                                                 if k != "equilibrado"],
                "style_now": cur, "traits": _sf.strengths(p, 4), "age": p.age, "nat": p.nationality,
                "rating": round(p.rating, 1), "potential": scouting.potential_view(g, p), "src": p.rating_source,
                "scout": scouting.scout_status(g, p) if g.user else None,
                "attrs_src": p.attrs_source, "attrs": {k: round(v) for k, v in p.attrs.items()},
                "energy": round(p.energy), "sharp": round(getattr(p, "sharpness", 70.0)), "injured": p.injured_days, "injury": _inj.label(p), "suspended": p.suspended_matches,
                "bans": self.bans_json(p),
                "renown": round(p.renown, 1), "value": p.value_eur, "decline_age": p.decline_age,
                "morale": round(p.morale), "morale_txt": _morale.describe(p.morale),
                "woman": women.is_woman(g, p),
                "apps": st["apps"], "goals": st["goals"], "assists": st["assists"],
                "avg": round(st["rating_sum"] / st["apps"], 2) if st["apps"] else None,
                "ea": _attributes.sync_full(p) or {},           # full EA-style set (fm/attributes.py)
                "face": f"/img/face?player={quote(p.id, safe='')}", "has_photo": faces.has_photo(p),
                "club": self.club_json(p.club_id) if p.club_id in g.w.clubs else None, "retired": p.retired,
                "mine": p.club_id == g.user, "contract": transfers.contract_json(g, p) if pro else None,
                "pos_overall": {x: editor.overall_as(p, x) for x in _pos.ORDER} if p.club_id == g.user else None,   # juniors too
                "career": academy.retirement_json(g, p) if p.club_id == g.user and pro else None,
                "academy_graduate": bool(getattr(p, "youth_club", "")), "junior": not pro,
                "u20": u20.state(g)["stats"].get(p.id),
                "deal_options": transfers.options_for(g, p.id) if g.user and pro else {"kinds": [], "why": None}}

    def bans_json(self, p) -> list:
        """[competition name, matches] for each competition in which the player is suspended."""
        g = self.g()
        out = []
        for cid, n in sorted(p._bans().items()):
            if n:
                name = "any competition" if cid == "*" else getattr(g.comps.get(cid), "name", None) or cid
                out.append([name, n])
        return out

    def prematch_json(self, f) -> dict:
        """The user's next match before kick-off: the fixture, both clubs' form and the opponent's likely side."""
        from .. import positions as _pos
        g = self.g()
        if f.comp in getattr(g, "intl", {}):
            return self.nat_prematch_json(f)
        if u20.is_u20(f.comp):
            return self.u20_prematch_json(f)
        home = f.home == g.user
        opp = f.away if home else f.home
        lu = g.lineup(opp, g.user, home=not home)
        pg_me, pg_opp = self.club_page(g.user), self.club_page(opp)
        from .. import rivalry as _riv
        from . import history as _wh
        from .. import freestyle as _fs
        from .. import secondteam as _st
        return {"fixture": self.fixture_json(f), "home": home, "date": g.date.isoformat(), "derby": self.derby_json(f),
                "youth": _st.u20_plays(g, f),              # the user's U20 side plays it (fm/extras.py)
                "referee": referees.json_for(g, g.comps.get(f.comp), f), "day": self.day_json(f),
                "history": _wh.prematch(g, f), "freestyle": _fs.json(g, g.comps.get(f.comp), f),
                "opp": self.club_json(opp, True), "me": self.club_json(g.user, True),
                "opp_comps": pg_opp.get("comps", []), "me_comps": pg_me.get("comps", []),
                "opp_recent": pg_opp.get("recent", [])[:5], "me_recent": pg_me.get("recent", [])[:5],
                "opp_tactic": {"formation": lu.tactic.formation, "style": lu.tactic.style,
                               "style_name": STYLES.get(lu.tactic.style, {}).get("en", lu.tactic.style)},
                "opp_xi": [dict(self.mini_player(p), slot=role) for p, role in lu.starters],
                "opp_missing": [dict(self.mini_player(p), why="injured" if p.injured_days else "suspended")
                                for p in g.w.squad(opp) if not p.available and p.rating >= sorted(
                                    (q.rating for q in g.w.squad(opp)), reverse=True)[min(15, len(g.w.squad(opp)) - 1)]]}

    def day_json(self, f) -> dict:
        """The weather, the pitch and the video referee of the user's next match (fm/weather.py, fm/bigday.py)."""
        from .. import bigday, weather
        g = self.g()
        comp = g.comps.get(f.comp)
        w = weather.of_match(g, comp, f)
        return {"weather": w, "advice": weather.advice(w), "var": bigday.has_var(g, comp, f)}

    def match_kits_json(self, f):
        """The kits both sides wear in the user's match (fm/matchkits.py), and the user's own kits to pick from."""
        from .. import matchkits
        g = self.g()
        if f is None or f.home not in g.w.clubs or f.away not in g.w.clubs or g.user not in (f.home, f.away):
            return None
        out = {"choice": matchkits.choice(g, f), "mine": {}, "wear": {}}
        for side, cid in (("home", f.home), ("away", f.away)):
            name = matchkits.wear(g, cid, f)
            k = g.w.clubs[cid].kits.get(name) or g.w.clubs[cid].kits.get("home")
            out["wear"][side] = {"name": name, "kit": kits_mod.to_json(k) if k else None}
        out["mine"] = {n: kits_mod.to_json(k) for n, k in g.w.clubs[g.user].kits.items() if n in matchkits.KITS}
        return out

    def derby_json(self, f):
        """The two clubs' rivalry (fm/rivalry.py), if they have one."""
        from .. import rivalry as _riv
        g = self.g()
        if f.home not in g.w.clubs or f.away not in g.w.clubs:
            return None
        d = _riv.derby(g.w, f.home, f.away)
        return dict(d, feel=_riv.describe(d["rating"])) if d else None

    def u20_prematch_json(self, f) -> dict:
        """The U20 side's next match: the opponent's likely U20 eleven, both sides' last U20 results."""
        g = self.g()
        home = f.home == g.user
        opp = f.away if home else f.home
        lu = u20.side_lineup(g, opp)

        def recent(team):
            out = []
            for comp in u20.comps(g).values():
                for x in comp.fixtures:
                    if x.played and team in (x.home, x.away):
                        h = x.home == team
                        gf, ga = (x.home_goals, x.away_goals) if h else (x.away_goals, x.home_goals)
                        res = "W" if gf > ga else "L" if gf < ga else (
                            ("W" if (x.pens[0] > x.pens[1]) == h else "L") if x.pens else "D")
                        out.append({"date": x.date.isoformat(), "comp": comp.name, "home": h, "gf": gf, "ga": ga,
                                    "res": res, "opp": self.club_json(x.away if h else x.home)})
            return sorted(out, key=lambda r: r["date"], reverse=True)[:5]

        def places(team):
            out = []
            for comp in u20.comps(g).values():
                w = u20.where(comp, team)
                if w:
                    out.append({"name": comp.name, "where": w})
            return out
        me, them = self.club_json(g.user, True), self.club_json(opp, True)
        me["name"] += " U20"
        them["name"] += " U20"
        return {"fixture": self.fixture_json(f), "home": home, "date": g.date.isoformat(), "u20": True,
                "referee": referees.json_for(g, u20.comps(g).get(f.comp), f),
                "opp": them, "me": me, "opp_comps": [], "me_comps": [], "me_where": places(g.user),
                "opp_where": places(opp), "opp_recent": recent(opp), "me_recent": recent(g.user),
                "coach": u20.coach(g),
                "opp_tactic": {"formation": lu.tactic.formation, "style": lu.tactic.style,
                               "style_name": STYLES.get(lu.tactic.style, {}).get("en", lu.tactic.style)},
                "opp_xi": [dict(self.mini_player(p), slot=role) for p, role in lu.starters], "opp_missing": []}

    def nat_prematch_json(self, f) -> dict:
        """The national team's next match: both nations' tournament so far, the opponent's likely eleven and the
        user's squad under his formation and style (fm/natjob.py)."""
        from .. import natjob
        from ..season import auto_tactic
        from ..engine import pick_lineup
        from ..model import FORMATIONS
        g = self.g()
        t = g.intl[f.comp]
        mine = natjob.state(g)["team"]
        home = f.home == mine
        opp = f.away if home else f.home

        def recent(team):
            out = []
            for tt in g.intl.values():
                for x in tt.comp.fixtures:
                    if x.played and team in (x.home, x.away) and x.date.year >= g.year - 1:
                        h = x.home == team
                        gf, ga = (x.home_goals, x.away_goals) if h else (x.away_goals, x.home_goals)
                        res = "W" if gf > ga else "L" if gf < ga else (
                            ("W" if (x.pens[0] > x.pens[1]) == h else "L") if x.pens else "D")
                        out.append({"date": x.date.isoformat(), "comp": tt.name, "home": h, "gf": gf, "ga": ga, "res": res,
                                    "opp": intl.team_json(g, x.away if h else x.home)})
            return sorted(out, key=lambda r: r["date"], reverse=True)[:5]

        def places(team):
            st = t.comp.stage_for(f)
            out = []
            for s in t.comp.stages:
                if isinstance(s, RoundRobinStage):
                    for gi, rows in enumerate(s.tables()):
                        for i, r in enumerate(rows):
                            if r.club == team:
                                names = getattr(s, "group_names", None)
                                gname = names[gi] if names else (f"Group {chr(65 + gi)}" if len(s.groups) > 1 else s.name)
                                out.append({"name": f"{t.name} · {gname}", "place": i + 1, "of": len(rows), "pts": r.pts,
                                            "played": r.p})
            return out

        players = intl._players(g, t, opp)
        tac = auto_tactic(players)
        lu = pick_lineup(players, tac, familiarity=0.75, available=lambda p: p.injured_days == 0)
        try:
            from .live import tie_info
            stage_txt = tie_info(g, t.comp, f).get("stage")
        except Exception:
            stage_txt = None
        fx = self.fixture_json(f)
        if stage_txt:
            fx["round"] = stage_txt
        return {"fixture": fx, "home": home, "date": g.date.isoformat(), "national": True,
                "referee": referees.json_for(g, t.comp, f),
                "opp": intl.team_json(g, opp), "me": intl.team_json(g, mine),
                "opp_comps": places(opp), "me_comps": places(mine),
                "opp_recent": recent(opp), "me_recent": recent(mine),
                "opp_tactic": {"formation": tac.formation, "style": tac.style,
                               "style_name": STYLES.get(tac.style, {}).get("en", tac.style)},
                "opp_xi": [dict(self.mini_player(p), slot=role) for p, role in lu.starters],
                "opp_missing": [],
                "lineup": natjob.lineup_json(g, t), "formations": list(FORMATIONS),
                "styles": [{"id": k, "en": v["en"]} for k, v in STYLES.items()],
                "club_today": bool(g.user) and any(x.date == g.date and x.played for x in g.user_fixtures())}

    def market_search(self, q, among=None) -> dict:
        """One page of the player search (fm/playersearch.py), each player with his club. among: only these players."""
        r = playersearch.find(self.g(), lambda k: (q.get(k) or [""])[0].strip(), among)
        clubs = {}
        for x in r["rows"]:
            cid = x.pop("club_id")
            if cid and cid not in clubs:
                clubs[cid] = self.club_json(cid)
            x["club"] = clubs.get(cid)
        return r

    def mini_player(self, p) -> dict:
        from .. import positions as _pos
        return {"id": p.id, "name": p.name, "pos": _pos.detail(p), "age": p.age, "rating": round(p.rating),
                "potential": scouting.potential_view(self.g(), p), "nat": p.nationality}

    def budget_json(self) -> dict:
        from .. import budgets
        g = self.g()
        return {"transfer": round(budgets.transfer_left(g)), "wages": round(budgets.wage_left(g))}

    def transfers_json(self) -> dict:
        from .. import positions as _pos
        g = self.g()
        me = g.user
        from .. import budgets, clauses
        cj = lambda c: self.club_json(c) if c in g.w.clubs else None
        inbox = []
        for o in sorted(g.inbox, key=lambda o: o["date"], reverse=True):
            x = {k: v for k, v in o.items() if k not in ("max", "max_share")}
            x["player"] = self.mini_player(g.w.players[o["pid"]])
            x["club"] = cj(o["club"])
            x["extras_text"] = clauses.text_of(g, o["extras"]) if o.get("extras") else ""
            inbox.append(x)
        squad = []
        for p in sorted(g.w.squad(me), key=_pos.sort_key):
            row = self.mini_player(p)
            row.update(transfers.contract_json(g, p))
            row["apps"] = p.season_stats["apps"]
            row["talks"] = g.deals.get(p.id, {}).get("stage")
            squad.append(row)
        out = []
        for p in transfers.lent_out(g):
            row = self.mini_player(p)
            row.update(transfers.contract_json(g, p))
            row["at"] = cj(p.club_id)
            row["apps"] = p.season_stats["apps"]
            row["recall"] = transfers.recall_terms(g, p)
            out.append(row)
        deals = [{"pid": pid, "name": g.w.players[pid].name, "kind": d["kind"], "stage": d["stage"],
                  "club": cj(d.get("club")), "expires": d["expires"]} for pid, d in g.deals.items()
                 if d["stage"] in ("club", "player")]
        pre = [{"pid": pid, **self.mini_player(g.w.players[pid]), "wage": t["wage"], "until": t["until"],
                "from": cj(t["from"])} for pid, t in g.precontracts.items()]
        log = [e for e in reversed(g.transfer_log) if me in (e["from"], e["to"])][:60]
        big = [e for e in reversed(g.transfer_log) if me not in (e["from"], e["to"]) and (e["fee"] or 0) >= 10e6][:20]
        return {"window": market.window_open(g.date, g.w.clubs[me].country), "window_text": market.window_text(g.w.clubs[me].country), "money": round(g.w.clubs[me].money),
                "budget": {"transfer": round(budgets.transfer_left(g)), "wages": round(budgets.wage_left(g))},
                "wages": round(transfers.wage_bill(g, me)), "inbox": inbox, "squad": squad, "lent": out,
                "deals": deals, "pre": pre, "log": log, "big": big, "squad_min": market.SQUAD_MIN,
                "squad_max": market.SQUAD_MAX, "date": g.date.isoformat(), "year": g.year}

    def comp_of(self, cid: str, year=None):
        """A competition of this season, an international tournament, or one of an archived season."""
        g = self.g()
        if u20.is_u20(cid):
            return u20.comp_any(g, cid, year)
        if year and int(year) != g.year and cid in g.archive.get(int(year), {}).get("comps", {}):
            return g.archive[int(year)]["comps"][cid]
        return g.comps[cid] if cid in g.comps else g.intl[cid].comp

    def u20_list(self, year) -> list:
        """The U20 competitions of a season for the Tables tab: the user's first, then by name."""
        g = self.g()
        s = u20.state(g)
        cs = s["comps"] if not year or int(year) == g.year else s["archive"].get(int(year), {}).get("comps", {})
        me = g.user if not year or int(year) == g.year else s["archive"].get(int(year), {}).get("user")
        return [{"id": k, "name": c.name, "mine": me in c.clubs, "u20": True, "region": region_of(c)}
                for k, c in sorted(cs.items(), key=lambda kv: (me not in kv[1].clubs, kv[1].name)) if c.stages]

    def scorer_tables(self, comp, n: int = 15) -> dict:
        """Top scorers and assist givers of a competition, from its matches' goal events."""
        g = self.g()
        goals, assists = {}, {}
        for f in comp.fixtures:
            for e in f.events or ():
                if len(e) >= 4 and e[2] == "goal":
                    goals[(e[1], e[3])] = goals.get((e[1], e[3]), 0) + 1
                    if len(e) >= 5 and e[4]:
                        assists[(e[1], e[4])] = assists.get((e[1], e[4]), 0) + 1
        by_name: dict = {}
        def pid_of(team, name):
            if team in g.w.clubs:
                for p in g.w.squad(team):
                    if p.name == name:
                        return p.id
                for j in getattr(g.w.clubs[team], "academy", None) or ():     # U20 scorers from the academy
                    if j["name"] == name:
                        return j["id"]
            if not by_name:
                for p in g.w.players.values():
                    by_name.setdefault(p.name, []).append(p.id)
            ids = by_name.get(name, [])
            return ids[0] if len(ids) == 1 else None
        def top(d):
            rows = sorted(d.items(), key=lambda kv: (-kv[1], kv[0][1]))[:n]
            return [{"name": name, "pid": pid_of(team, name), "club": self.club_json(team) if team else None, "n": k}
                    for (team, name), k in rows]
        return {"scorers": top(goals), "assists": top(assists)}

    def fixture_json(self, f, name=None) -> dict:
        g = self.g()
        if name is None:
            name = "Friendly" if f.comp == "FRIENDLY" else (g.comps[f.comp].name if f.comp in g.comps
                                                            else g.intl[f.comp].name if f.comp in g.intl
                                                            else u20.comp_name(g, f.comp) if u20.is_u20(f.comp) else f.comp)
        young = u20.is_u20(f.comp)                  # a U20 match: the clubs' U20 sides
        home, away = self.club_json(f.home), self.club_json(f.away)
        if young:
            home, away = dict(home, name=home["name"] + " U20"), dict(away, name=away["name"] + " U20")
        return {"date": f.date.isoformat(), "comp": f.comp, "comp_name": name, "u20": young,
                "home": home, "away": away, "played": f.played,
                "hg": f.home_goals, "ag": f.away_goals, "pens": f.pens, "events": f.events,
                "stats": getattr(f, "stats", None)}

    def next_fixture_json(self, f):
        """Describe the scheduled round without changing the fixture or the calendar."""
        data = self.fixture_json(f)
        comp = live.comp_of(self.g(), f.comp)
        if not comp or not 0 <= f.stage < len(comp.stages):
            return data
        stage = comp.stages[f.stage]
        if isinstance(stage, RoundRobinStage):
            data["matchday"] = f.round + 1
            if len(comp.stages) > 1 or len(stage.groups) > 1:
                data["phase"] = stage.name
        elif isinstance(stage, KnockoutStage):
            data["phase"] = round_name(stage, f.round)
            legs = stage.round_legs(f.round)
            if getattr(f, "series", False):
                data["series_game"] = 1 + sum(m.date < f.date for m in stage.fixtures
                                               if m.round == f.round and m.tie == f.tie)
            elif legs == 2:
                data["leg"] = 2 if f.decisive else 1
            elif legs == 1:
                data["single_leg"] = True
        return data

    def nat_tactic_json(self, f):
        """For a national team's match: the user's formation and style for it (None: the assistant chooses)."""
        g = self.g()
        if not f or f.comp not in getattr(g, "intl", {}):
            return None
        from .. import natjob
        t = natjob.state(g).get("tactic") or {}
        return {"team": natjob.mine(g).name, "formation": t.get("formation"), "style": t.get("style")}

    def league_places(self, f):
        """Both clubs' places in the table, when the fixture is a league (or state championship) round-robin game."""
        g = self.g()
        comp = g.comps.get(f.comp)
        if not comp or comp.kind not in ("league", "state") or f.stage >= len(comp.stages):
            return None
        st = comp.stages[f.stage]
        if not isinstance(st, RoundRobinStage):
            return None
        for rows in st.tables():
            where = {r.club: i + 1 for i, r in enumerate(rows)}
            if f.home in where and f.away in where:
                return {"home": where[f.home], "away": where[f.away], "of": len(rows)}
        return None

    # --------------------------------------------------------------- GET
    def get(self, path: str, q: dict):
        if path == "/api/challenges":       # the main menu's Challenges: the list, the trophies won
            from .. import challenges
            if self.game:
                challenges.record(SAVES, self.game)
            return {"levels": challenges.LEVELS, "challenges": challenges.CATALOGUE,
                    "trophies": challenges.trophies(SAVES)}
        if path == "/api/challenges/clubs":  # the clubs that can take one
            from .. import challenges
            return challenges.eligible(self.base_world(), (q.get("id") or [""])[0])
        if path == "/api/saves":
            from .. import jobs as _jobs, challenges as _challenges
            cur = self.game
            if cur:
                _challenges.record(SAVES, cur)
            return {"saves": self.saves(), "trophies": _challenges.trophies(SAVES),
                    "current": {"club": cur.w.clubs[cur.user].name if cur and cur.user else None,
                                "badge": f"/img/badge?club={cur.user}" if cur and cur.user and cur.w.clubs[cur.user].badge else None,
                                "date": cur.date.isoformat(),
                                "manager": _jobs.career(cur).get("name")} if cur else None}
        if path == "/api/map":             # the world map of the club picker (fm/web/clubmap.py); worlds as in /api/browse
            from . import clubmap
            ingame = self.game is not None and not q.get("fresh")
            w = self.game.w if ingame else self.base_women() if q.get("women") else self.base_world()
            members = self.game.members if ingame else w.members
            if q.get("swaps") and not ingame:      # New game: with the clubs the user has moved (fm/leagueswap.py)
                from .. import leagueswap
                members = leagueswap.after(w, json.loads(q["swaps"][0]))[0]
            if q.get("comp"):
                return clubmap.clubs(w, members, q["comp"][0], (q.get("state") or [""])[0])
            return clubmap.leagues(w, members)
        if path == "/api/browse":          # countries and their competitions; with comp: its clubs
            # in a career: this season's leagues (after promotions); for a new game or the editor (fresh=1): the data
            ingame = self.game is not None and not q.get("fresh")
            w = self.game.w if ingame else self.base_women() if q.get("women") else self.base_world()
            members = self.game.members if ingame else w.members
            if q.get("swaps") and not ingame:      # New game: with the clubs the user has moved (fm/leagueswap.py)
                from .. import leagueswap
                members = leagueswap.after(w, json.loads(q["swaps"][0]))[0]
            if q.get("find"):                      # a club by its name, with its league
                from .. import leagueswap
                return leagueswap.find(w, members, search.clubs(w, q["find"][0])[:12])
            if q.get("comp"):
                cid = q["comp"][0]
                clubs = sorted((w.clubs[c] for c in members.get(cid, []) if c in w.clubs), key=lambda c: -c.reputation)
                return [{"id": c.id, "name": c.name, "badge": f"/img/badge?club={c.id}" if c.badge else None,
                         "city": c.city, "state": c.state, "players": len(c.player_ids),
                         "strength": round(world.strength(w, c.id), 1)} for c in clubs]
            out = {}
            for c in sorted(w.comps.values(), key=lambda c: (c.country, c.kind != "league", c.tier or 9, c.name)):
                if c.kind == "pool" or not members.get(c.id):
                    continue
                out.setdefault(c.country, []).append({"id": c.id, "name": c.name, "tier": c.tier, "kind": c.kind,
                                                      "clubs": len(members[c.id])})
            return [{"country": k, "comps": v} for k, v in sorted(out.items())]
        if path == "/api/editor/club":
            d = editor.club_json(self.base_world(), q["id"][0])
            d["sponsors"] = self.real_sponsors(q["id"][0])
            return d
        if path == "/api/editor/options":
            return creator.options(self.base_world())
        if path == "/api/editor/created":
            return creator.created(self.base_world())
        if path == "/api/editor/player":
            return creator.player_form(q["id"][0])
        if path == "/api/editor/typical":
            return creator.typical(q["pos"][0], float(q["rating"][0]), float((q.get("age") or ["25"])[0]))
        if path == "/api/editor/search":
            return [{"id": c.id, "name": c.name, "country": c.country, "badge": f"/img/badge?club={c.id}" if c.badge else None}
                    for c in search.clubs(self.base_world(), (q.get("q") or [""])[0])[:20]]
        if path == "/api/referees":                # the Referees page: a country's list (fm/referees.py)
            g = self.g()
            club = g.w.clubs.get(g.user) if g.user else None
            return referees.page((q.get("country") or [""])[0], club.country if club else "")
        if path == "/api/rivalry":                 # the Rivalries tab: two clubs face to face (fm/rivalview.py)
            from .. import rivalview
            a, b = (q.get("a") or [""])[0], (q.get("b") or [""])[0]
            g = self.g()
            if a not in g.w.clubs:
                raise ValueError("Pick a club.")
            return rivalview.rivalry_json(self, a, b if b in g.w.clubs else None)
        if path == "/api/legends":                  # New game: the fictional clubs and legendary sides (fm/legends.py)
            from .. import legends
            return legends.available(self.base_world())
        if path == "/api/women/names":              # the women among the men, for the texts about them (i18n.js)
            return women.names(self.g())
        if path == "/api/rules":           # the rules Experimental mode lets the user change (fm/matchrules.py)
            from .. import matchrules
            return {"groups": matchrules.json()}
        if path == "/api/women":                    # New game: the women's clubs that can join the men's leagues (fm/women.py)
            return women.available(self.base_world())
        if path == "/api/clubs":
            text = (q.get("q") or [""])[0]
            if q.get("women"):                      # New game, a women's career: among its own clubs
                w = self.base_women()
            else:
                w = self.game.w if self.game else (self.world or self.base_world())
                self.world = w
            hits = search.clubs(w, text)
            return [{"id": c.id, "name": c.name, "country": c.country, "state": c.state, "city": c.city,
                     "players": len(c.player_ids), "strength": round(world.strength(w, c.id), 1)} for c in hits]
        if path == "/api/state":
            if not self.game:
                return {"game": False}
            g = self.g()
            from .. import challenges as _challenges
            _challenges.record(SAVES, g)            # a challenge won: its trophy stays on the main menu
            if not g.user:
                nxt = g.next_national_fixture()     # a national coach without a club plays his matches
                return {"game": True, "women": women.wording(g), "unemployed": True, "date": g.date.isoformat(), "year": g.year,
                        "challenge": _challenges.view(g),
                        "news": g.news[-25:][::-1], "manager": career.manager_json(g),
                        "live": bool(getattr(g, "live", None)),
                        "next": self.next_fixture_json(nxt) if nxt else None, "nat_tactic": self.nat_tactic_json(nxt),
                        "messages": messages.unread(g), "actions": messages.open_actions(g),
                        "celebrate": _celebrate.celebrations(g)}
            nxt = g.next_user_fixture()
            return {"game": True, "women": women.wording(g), "conf": career.conf_json(g), "manager": career.manager_json(g), "date": g.date.isoformat(), "year": g.year, "club": self.club_json(g.user, True),
                    "next": dict(self.next_fixture_json(nxt), places=self.league_places(nxt), derby=self.derby_json(nxt)) if nxt else None,
                    "nat_tactic": self.nat_tactic_json(nxt), "news": g.news[-25:][::-1],
                    "tactic": {"formation": g.tactic(g.user).formation, "style": g.tactic(g.user).style},
                    "training": g.w.clubs[g.user].training, "window": market.window_open(g.date, g.w.clubs[g.user].country),
                    "season_break": season_break(g), "replay": replay_json(g), "still_in": bool(g.user) and still_in(g), "inbox": len(getattr(g, "inbox", [])),
                    "messages": messages.unread(g), "actions": messages.open_actions(g), "budget": self.budget_json(),
                    "live": bool(getattr(g, "live", None)), "celebrate": _celebrate.celebrations(g),
                    "fans": __import__("fm.fans", fromlist=["club_json"]).club_json(g, g.w.clubs[g.user]),
                    "freestyle": bool(getattr(g, "freestyle", False)), "challenge": _challenges.view(g)}
        g = self.g()
        from . import extra                 # the newer screens (fm/web/extra.py)
        got = extra.get(self, g, path, q)
        if got is not None:
            return got
        if path == "/api/squad":
            from ..season import next_club_day
            xi = {p.id for p, _ in g.lineup(g.user, day=next_club_day(g)).starters}
            out = [dict(self.player_json(p), starter=p.id in xi) for p in g.w.squad(g.user)]
            from ..positions import ORDER
            return sorted(out, key=lambda p: (ORDER.index(p["pos"]), -p["rating"]))
        if path == "/api/fans":            # every club's fan base, by country (fm/fans.py)
            from .. import fans as _fans
            country = (q.get("country") or [None])[0]
            rows = _fans.table_json(g, country, (q.get("sort") or ["fans"])[0])
            for r in rows:
                cl = g.w.clubs[r["id"]]
                r["badge"] = f"/img/badge?club={r['id']}" if cl.badge else None
            return {"rows": rows, "countries": sorted({c.country for c in g.w.clubs.values()}),
                    "country": country, "sort": (q.get("sort") or ["fans"])[0], "me": g.user,
                    "my_country": g.w.clubs[g.user].country if g.user in g.w.clubs else None}
        if path == "/api/fans/regions":    # where a club's supporters are (fm/fans.py)
            from .. import fans as _fans
            cl = g.w.clubs[(q.get("club") or [g.user])[0]]
            return dict(_fans.regions_json(g, cl), id=cl.id, name=cl.name,
                        badge=f"/img/badge?club={cl.id}" if cl.badge else None, mine=cl.id == g.user)
        if path == "/api/clubpage":        # any club: info, competitions, results, squad
            return self.club_page(q["id"][0])
        if path == "/api/player":          # any player's card (other clubs, the matchday's other matches)
            p = g.w.players.get(q["id"][0]) or u20.lookup(g, q["id"][0])     # or an academy junior (U20)
            if p is None:
                return {"error": "unknown player"}
            c = g.w.clubs.get(p.club_id)
            return dict(self.player_json(p), club={"name": c.name, "badge": f"/img/badge?club={c.id}" if c.badge else None,
                                                   "kit": kits_mod.to_json(c.kits["home"]) if "home" in c.kits else None} if c else None)
        if path == "/api/numbers":         # who wears which number in the user's squad
            from .. import numbers
            return numbers.json(g)
        if path == "/api/player/career":   # the Career page of a player's card (fm/careers.py)
            from .. import careers
            p = g.w.players.get(q["id"][0]) or u20.lookup(g, q["id"][0])
            if p is None:
                return {"error": "unknown player"}
            d = careers.json(g, p)
            d["names"] = {i: self.club_json(i) for i in d.pop("ids") + d.pop("nations")}
            from .. import awards
            d["awards"] = awards.of(p)
            return d
        if path == "/api/training":        # the plan, the emphasis options of each focus, the style familiarity
            c = g.w.clubs[g.user]
            tr = c.training
            return {"focus": tr.get("focus", "balanced"), "intensity": tr.get("intensity", "normal"),
                    "targets": {k: v for k, v in (tr.get("targets") or {}).items()}, "options": targets_json(STYLES),
                    "style": g.tactic(g.user).style,
                    "familiarity": [{"id": k, "en": v["en"], "fam": round(c.familiarity.get(k, 0.5), 2)}
                                    for k, v in STYLES.items()]}
        if path == "/api/options":
            c = g.w.clubs.get(g.user)
            return {"formations": FORMATIONS,
                    "styles": [{"id": k, "pt": v["pt"], "en": v["en"], "desc": v["desc"],
                                "familiarity": round(c.familiarity.get(k, 0.5), 2) if c else 0.5} for k, v in STYLES.items()],
                    "focus": [{"id": k, "label": FOCUS_LABELS[k]} for k in FOCUS],
                    "intensity": list(INTENSITY), "patterns": PATTERNS}
        if path == "/api/extras":          # the optional tournaments (fm/extras.py)
            from .. import extras
            from .. import regional
            return dict(extras.status(g), berths=regional.preferences(g),
                        preference=getattr(g, "regional_choice", {}).get((g.year, g.user), "D"))
        if path == "/api/entries":         # the optional cups of the user's club: who plays them, or stay out (fm/entries.py)
            from .. import entries
            return entries.status(g)
        if path == "/api/seasons":         # seasons whose tables and results can be looked at
            return [g.year] + sorted(getattr(g, "archive", {}), reverse=True)
        if path == "/api/comps" and q.get("year") and int(q["year"][0]) != g.year:
            y = int(q["year"][0])
            arc = g.archive[y]
            me = arc["user"]
            mine = [k for k, v in arc["comps"].items() if me in v.clubs]
            others = sorted((k for k in arc["comps"] if k not in mine and arc["comps"][k].stages),
                            key=lambda k: arc["comps"][k].name)
            return [{"id": k, "name": arc["comps"][k].name, "mine": k in mine, "region": region_of(arc["comps"][k])}
                    for k in mine + others] + \
                [{"id": t.id, "name": t.name, "mine": False, "intl": True, "region": "National teams"}
                 for t in g.intl.values() if t.year == y] + \
                self.u20_list(y)
        if path == "/api/comps":
            mine = [k for k, v in g.comps.items() if g.user in v.clubs]
            others = sorted((k for k in g.comps if k not in mine and g.comps[k].stages), key=lambda k: g.comps[k].name)
            intl_ids = [t.id for t in sorted(g.intl.values(), key=lambda t: (t.done, t.comp.fixtures[0].date
                                                                               if t.comp.fixtures else date.max))
                        if not t.done or t.year >= g.year - 1]
            return [{"id": k, "name": g.comps[k].name, "mine": k in mine, "region": region_of(g.comps[k])}
                    for k in mine + others] + \
                [{"id": k, "name": g.intl[k].name, "mine": False, "intl": True, "region": "National teams"}
                 for k in intl_ids] + self.u20_list(None)
        if path == "/api/table":
            from .. import awards
            cid = q["comp"][0]
            year = (q.get("year") or [None])[0]
            comp = self.comp_of(cid, year)
            stages = []
            for s in comp.stages:
                if isinstance(s, RoundRobinStage):
                    si = comp.stages.index(s)
                    nxt = comp.stages[si + 1] if si + 1 < len(comp.stages) else None
                    zones, zone_labels = [], None
                    if hasattr(comp, "reducido_per_zone"):
                        zones = [1, 1 + comp.reducido_per_zone]
                        zone_labels = ["final for the 1st promotion", "Reducido for the 2nd promotion"]
                    elif getattr(s, "zone_spec", None):
                        zones, zone_labels = list(s.zone_spec[0]), list(s.zone_spec[1])
                    elif getattr(s, "wildcard", None):
                        zones = [s.wildcard, s.advance]
                        zone_labels = ["play-offs, Round One", "play-offs, Wild Card"]
                    elif isinstance(nxt, KnockoutStage) and s.advance:
                        if nxt.prelim and len(s.groups) == 1:
                            zones = [nxt.n - 2 * nxt.prelim, s.advance]       # straight to the last 16, play-off
                        else:
                            zones = [s.advance]
                    idx = {id(f): i for i, f in enumerate(comp.fixtures)}
                    rounds = {}
                    for f in s.fixtures:
                        rounds.setdefault(f.round, []).append(f)
                    matchdays = [{"round": r + 1, "date": min(f.date for f in fs).isoformat(),
                                  "games": [{"i": idx[id(f)], "home": self.club_json(f.home), "away": self.club_json(f.away),
                                             "hg": f.home_goals, "ag": f.away_goals, "played": f.played,
                                             "date": f.date.isoformat()} for f in sorted(fs, key=lambda f: f.date)]}
                                 for r, fs in sorted(rounds.items())]
                    # Supercopa reserves four groups with placeholder club IDs until the preliminary round ends.
                    pending_draw = cid == "X-SUPERCOPA" and si == 1 and not s.fixtures
                    tabs = [] if pending_draw else s.tables()
                    names = getattr(s, "group_names", None)
                    if hasattr(s, "full_table"):        # conferences: the overall table too
                        tabs, names = tabs + [s.full_table()], list(names or []) + [getattr(
                            s, "overall_label", "Supporters' Shield (overall)" if hasattr(comp, "shield") else "All clubs")]
                    stages.append({"type": "table", "name": s.name, "group_names": names,
                                   "plain_last": hasattr(s, "full_table"),
                                   "zones": zones, "zone_labels": zone_labels, "matchdays": matchdays,
                                   "groups": [
                        [{"club": self.club_json(r.club), "p": r.p, "w": r.w, "d": r.d, "l": r.l, "gf": r.gf,
                          "ga": r.ga, "pts": r.pts} for r in t] for t in tabs]})
                elif isinstance(s, KnockoutStage):
                    si = comp.stages.index(s)
                    days = list(getattr(s, "_dates", None) or comp.dates[si])
                    def round_days(r):
                        k = sum(s.round_legs(j) for j in range(r))
                        return [d.isoformat() for d in days[k:k + s.round_legs(r)]]
                    rounds = []
                    for ri, ties in enumerate(s.rounds):
                        out = []
                        for ti, (a, b) in enumerate(ties):
                            legs = sorted((f for f in s.fixtures if f.round == ri and f.tie == ti), key=lambda f: f.date)
                            out.append({"a": self.club_json(a), "b": self.club_json(b), "winner": s.tie_winner(ri, ti),
                                        "legs": [self.fixture_json(f, comp.name) for f in legs]})
                        rounds.append(out)
                    stages.append({"type": "ko", "name": s.name, "prelim": bool(s.prelim),
                                   "round_names": [round_name(s, r) for r in range(s.n_rounds)],
                                   "round_days": [round_days(r) for r in range(s.n_rounds)],
                                   "ties_per_round": getattr(s, "ties_per_round", None) or
                                                     [(s.prelim if (s.prelim and r == 0) else
                                                       2 ** (s.n_rounds - r - 1)) for r in range(s.n_rounds)],
                                   "series": [s.round_legs(r) == 3 for r in range(s.n_rounds)],
                                   "rounds": rounds, "champion": self.club_json(s.winner) if s.winner else None})
            arc = getattr(g, "archive", {}).get(int(year)) if year and int(year) != g.year else None
            from .. import entries
            who = entries.absent(g, cid) if not year or int(year) == g.year else {}
            return {"id": cid, "name": comp.name, "stages": stages, "year": int(year) if year else g.year,
                    "rules": table_rules(g),
                    "entries": {k: [self.club_json(c) for c in v] for k, v in who.items() if v},
                    "partial_until": arc.get("partial_until") if arc and cid not in arc.get("complete", [cid]) else None,
                    "awards": awards.table(g, cid, int(year) if year else g.year, self.club_json) if comp.finished() else [],
                    **self.scorer_tables(comp)}
        if path == "/api/fixture":         # one match of any competition, for its report
            cid = q["comp"][0]
            comp = self.comp_of(cid, (q.get("year") or [None])[0])
            return self.fixture_json(comp.fixtures[int(q["i"][0])], comp.name)
        if path == "/api/intl":
            return trophies.intl_json(g)
        if path == "/api/calendar":
            from .calendar import calendar_json
            return calendar_json(self, g, int((q.get("days") or ["15"])[0]), int(q["month"][0]) if q.get("month") else None)
        if path == "/api/mycareer":
            from .mycareer import career_json
            from .. import awards, jobs as _jobs
            return dict(career_json(g), awards=awards.of(_jobs.career(g)))
        if path == "/api/awards":                  # Office › Prizes (fm/awards.py)
            from .. import awards
            return awards.page(g, (q.get("year") or [None])[0], (q.get("region") or [None])[0], region_of, self.club_json)
        if path == "/api/awards/past":             # everyone who won a prize
            from .. import awards
            return awards.past(g, *((q.get(k) or [""])[0] for k in ("comp", "n", "by")), self.club_json)
        if path == "/api/trophies":
            return trophies.trophies_json(g)
        if path == "/api/history":         # Office › History (fm/history.py)
            from . import history as _wh
            return _wh.page(g)
        if path == "/api/history/fame":    # the hall of fame and the protégés (fm/legacy.py)
            from . import history as _wh
            return _wh.fame(g)
        if path in ("/api/managers/ranking", "/api/managers/rivalries"):   # fm/mgrrank.py
            from .. import mgrrank as _rk
            c = (q.get("country") or [""])[0] or None
            return _rk.ranking_json(g, c) if path.endswith("ranking") else _rk.rivalries_json(g, c)
        if path in ("/api/manager", "/api/managers/rivals", "/api/managers/search"):   # fm/managers.py
            from .. import managers as _mg
            _mg.ensure(g)
            if path == "/api/manager":
                d = _mg.profile(g, (q.get("id") or [""])[0])
                if not d:
                    return {"error": "No such manager."}
                d["badges"] = {x["club"]: self.club_json(x["club"]) for x in d["career"]
                               if x["club"] in g.w.clubs or x.get("national")}
                from .. import awards, jobs as _jobs
                d["awards"] = awards.of(_jobs.career(g) if d.get("me") else _mg.state(g)["people"][d["id"]])
                return d
            if path == "/api/managers/rivals":
                return _mg.rivals_json(g)
            return {"results": _mg.search(g, (q.get("q") or [""])[0])}
        if path == "/api/mystory":                 # the autobiography (fm/story.py)
            from .. import story as _story, narrator as _narr
            d = _story.build(g)
            return _narr.narrate(d, start=(q.get("voice") or ["memoir"])[0] != "archive")
        if path == "/api/history/teams":           # great teams (fm/generations.py)
            from .. import generations as _gen
            return _gen.teams(g)
        if path == "/api/history/team":
            from .. import generations as _gen
            return _gen.page(g, (q.get("id") or [""])[0]) or {"error": "No such team."}
        if path == "/api/history/transfers":
            from .. import butterfly as _bf
            return _bf.page(g)
        if path == "/api/history/proteges":
            from .. import legacy as _leg
            return {"proteges": _leg.proteges_json(g)}
        if path == "/api/history/legends":
            from . import history as _wh
            return _wh.legends_json(g, (q.get("club") or [None])[0])
        if path == "/api/history/match":   # one match of the history, for its report
            from . import history as _wh
            return _wh.match_report(g, (q.get("id") or [""])[0])
        if path == "/api/fixtures":
            if q.get("year") and int(q["year"][0]) != g.year:
                arc = g.archive[int(q["year"][0])]
                me = arc["user"]
                fx = sorted(((f, c.name) for c in arc["comps"].values() for f in c.fixtures if me in (f.home, f.away)),
                            key=lambda x: x[0].date)
                return [self.fixture_json(f, n) for f, n in fx]
            return [self.fixture_json(f) for f in g.user_fixtures()]
        if path == "/api/commercial":
            c = g.w.clubs[g.user]
            def kit_info(k):           # kit makers have a tier and a reputation (commercial.kit_season)
                if k.kind != "kit":
                    return {}
                rep = g.market.kit_reputation(k.partner)
                return {"kit_rep": round(rep), "kit_tier": commercial.kit_tier(rep)}
            doing = renewals.live(g, c.id)            # the club's recent success: who would stay (fm/renewals.py)
            def stays(k):
                last = k.status == "active" and k.end() == g.year and renewals.can_renew(k)
                return {"renewal": round(renewals.chance(doing), 2)} if last else {}
            return {"success": round(doing, 2),
                    "contracts": [dict(asdict(k), **kit_info(k), **stays(k), label=k.label(), also=getattr(k, "also", ""),
                                       logo_url=brand_url(g.market, k.partner),
                                       exit_cost=round(k.club_exit_fee * k.remaining_value(g.year, g.date.month)))
                                  for k in c.contracts],
                    "offers": {s: [dict(asdict(o), **kit_info(o), sector=commercial.sector_of(o.partner),
                                        local=commercial.local_tag(o.partner, c),
                                        also=getattr(o, "also", ""), same_side=o.partner in commercial.taken_by(c),
                                        logo_url=brand_url(g.market, o.partner))
                                   for o in offs] for s, offs in g.offers.items()},
                    "labels": commercial.SLOT_LABELS, "exposure": round(c.exposure, 1),
                    "extra_slots": list(commercial.EXTRA_SLOTS), "merch": merch.json(g, c),
                    "asks": getattr(g, "offer_asks", 0),
                    "sectors": commercial.sector_menu(g.market, c), "offers_sector": getattr(g, "offers_sector", None),
                    "sector_asks": (g.sector_asks["n"] if getattr(g, "sector_asks", None)
                                    and g.sector_asks.get("year") == g.year and g.sector_asks.get("club") == g.user
                                    else {})}
        if path == "/api/transfers":
            return self.transfers_json()
        if path == "/api/players/options":           # what the player search's filters offer
            return playersearch.options(g)
        if path == "/api/players":                   # the player search: Transfers and the Clubs tab
            return self.market_search(q)
        if path == "/api/natjob/players":            # every player of the nation the user coaches (Call-ups)
            from .. import natjob
            return self.market_search(q, natjob.everyone(g))
        if path == "/api/lastmatch":
            return self.last_match
        if path == "/api/lineup":
            return live.lineup_json(g)
        if path == "/api/lineup2":             # the Second team tab (fm/secondteam.py)
            return live.lineup_json(g, nat="second")
        if path == "/api/lineup2/matches":     # every match the second team has played
            from .. import secondteam
            return {"matches": [dict(self.fixture_json(x["f"], x["name"]), year=x["year"], guess=bool(x.get("guess")))
                                for x in secondteam.matches(g)]}
        if path == "/api/natlineup":           # the national team's Lineup screen
            return live.lineup_json(g, nat=True)
        if path == "/api/u20":                 # the U20 side: settings, squad, competitions, matches (fm/u20.py)
            return u20.u20_json(g, self)
        if path == "/api/u20/honours":
            return u20.honours_json(g, self)
        if path == "/api/u20lineup":           # the U20 side's Lineup screen
            return live.lineup_json(g, nat="u20")
        if path == "/api/stadium":
            from .. import stadium
            return stadium.tab_json(g)
        if path == "/api/stadium/venues":
            from .. import stadium
            return stadium.rental_options(g, g.user)
        if path == "/api/stadium/quote":
            from .. import stadium
            return stadium.expansion_quote(g, g.user, max(500, min(150000, int(q["seats"][0]))))
        if path == "/api/jobs":
            return career.jobs_json(g)
        if path == "/api/messages":        # the inbox (fm/messages.py)
            return messages.inbox_json(g)
        if path == "/api/live/game":
            return live.game_detail(g, int(q["i"][0]))
        if path == "/api/live/2d":              # the 2D pitch: the minutes it has not shown yet (fm/record2d.py)
            from .. import record2d
            return record2d.json(g, q.get("key", [""])[0], int(q.get("since", ["0"])[0] or 0))
        if path == "/api/live":
            return live.live_json(g)
        if path == "/api/academy":         # the user's juniors, and his players who may retire
            return academy.academy_json(g)
        if path == "/api/scouting":        # scouts, candidates, missions, youth and transfer reports
            return scouting.scouting_json(g, self)
        raise KeyError(path)

    # --------------------------------------------------------------- POST
    def post(self, path: str, body: dict):
        if path == "/api/new/swaps":           # New game: do these league swaps hold? (fm/leagueswap.py)
            from .. import leagueswap
            return leagueswap.page(self.base_women() if body.get("women") else self.base_world(), body.get("swaps"))
        if path == "/api/new":
            female = bool(body.get("women"))   # a women's career (fm/women.py)
            w = self.base_women() if female else self.base_world()   # fresh: never one a career has already played in
            with self.base_lock:
                if female:
                    self.base_w = None
                else:
                    self.base = None
            if female:
                body = dict(body, legends=[], womenClubs=[], extras=False, challenge=None)
            from .. import leagueswap           # clubs that trade leagues, chosen by the user (fm/leagueswap.py)
            moved = set() if body.get("challenge") else leagueswap.apply(w, body.get("swaps"))
            women.inject(w, body.get("womenClubs"), user=body["club"], stay=moved)   # women's clubs in the men's leagues
            from .. import legends              # the fictional clubs and legendary sides chosen (fm/legends.py)
            keys = list(body.get("legends") or [])
            if str(body["club"]).startswith(legends.CLUB):
                keys.append(body["club"][len(legends.CLUB):])
            legends.inject(w, keys, user=body["club"], stay=moved)
            if body["club"] not in w.clubs:
                return {"error": "no such club"}
            challenge = body.get("challenge")   # a challenge career (fm/challenges.py): {"id", "rival"}
            if challenge:
                from .. import challenges
                no = challenges.check(w, challenge.get("id"), body["club"], challenge.get("rival"))
                if no:
                    return {"error": no}
                body = dict(body, mode=challenges.MODES.get(challenge["id"], "realism"))
                changed = challenges.R.prepare(w, challenge["id"], body["club"])      # (a giant relegated: fm/rebuilds.py)
            from .. import leaguemodes          # play-offs in every league, the Série E (fm/leaguemodes.py)
            leaguemodes.prepare(w, bool(body.get("playoffs")), bool(body.get("serie_e")) and not female,
                                stay={body["club"]} if challenge else moved)
            self.game = Game(w, body["club"], seed=int(body.get("seed", 0)))
            legends.pad(self.game)
            women.pad(self.game)
            from .. import renewal              # the smallest clubs, known by few players or none (fm/renewal.py)
            renewal.open_short(self.game)
            from .. import startmode            # the manager's name and the level of play (fm/startmode.py)
            startmode.setup(self.game, body.get("mode", "realism"), body.get("name", ""))
            from .. import extras               # the optional tournaments, when the box was ticked (fm/extras.py)
            extras.setup(self.game, bool(body.get("extras")))
            self.game.freestyle = bool(body.get("freestyle"))   # Freestyle mode for the whole career (fm/freestyle.py)
            if isinstance(body.get("experimental"), dict):      # Experimental mode: rules of the user's choice (fm/matchrules.py)
                from .. import matchrules
                self.game.freestyle, self.game.experimental = False, matchrules.full(body["experimental"])
            self.game.fair_play = bool(body.get("fair_play"))   # financial fair play (fm/budgets.py)
            if challenge:
                challenges.setup(self.game, challenge["id"], challenge.get("rival"), changed)
            self.world = w
            self.last_match = None
            self._reload_base()
            from .. import life
            life.begin(self.game)               # the owners' vision, the budgets, the members
            return {"ok": True}
        if path == "/api/load":
            f = SAVES / f"{Path(body['name']).name}.fm.gz"
            if not f.exists():
                return {"error": "no such save"}
            self.game = Game.load(str(f))
            self.world = self.game.w
            self.last_match = None
            return {"ok": True}
        if path == "/api/editor/save":
            return editor.save_club(self.base_world(), body)
        if path == "/api/editor/move":
            return editor.move_player(self.base_world(), body["player"], body["to"])
        if path in ("/api/editor/preview", "/api/editor/player", "/api/editor/create"):
            try:                                   # what the user still has to fill in comes back as a message
                if path == "/api/editor/preview":
                    return creator.preview(body)
                if path == "/api/editor/player":
                    return creator.save_player(self.base_world(), body)
                return {"id": creator.create_club(self.base_world(), body)}
            except ValueError as e:
                return {"error": str(e)}
        if path == "/api/editor/player/delete":
            return creator.delete_player(self.base_world(), body["id"])
        if path == "/api/editor/badge":
            try:
                creator.set_badge(self.base_world(), body["id"], body.get("badge") or "")
            except ValueError as e:
                return {"error": str(e)}
            return editor.club_json(self.base_world(), body["id"])
        if path == "/api/editor/club/delete":
            creator.delete_club(body["id"])
            with self.base_lock:
                self.base = world.load()
            return {"ok": True}
        if path == "/api/editor/reset":
            editor.reset_club(body["id"])
            with self.base_lock:
                self.base = world.load()
            return editor.club_json(self.base, body["id"])
        g = self.g()
        if getattr(g, "replay", None) and (path in REPLAY_BLOCKED or path.startswith(("/api/nego/", "/api/jobs/",
                                                                                      "/api/commercial/"))):
            return {"ok": False, "error": "Finish the replay first.", "msg": "Finish the replay first: "
                    "transfers, jobs, deals and the calendar wait until the final is played."}
        from . import extra                 # the newer screens (fm/web/extra.py)
        got = extra.post(self, g, path, body)
        if got is not None:
            return got
        if path == "/api/tactic":
            t = g.tactic(g.user)
            if body.get("formation") in FORMATIONS:
                t.formation = body["formation"]
                live.rearrange_for_formation(g)
            if body.get("style") in STYLES:
                t.style = body["style"]
                g.w.clubs[g.user].familiarity.setdefault(t.style, 0.5)
            if body.get("marking") is not None:
                t.marking = marking_level(body["marking"])
            return {"ok": True}
        if path.startswith(("/api/jobs/", "/api/natjob/")) or path == "/api/wait":
            return career.post(g, path, body)
        if path == "/api/messages/read":
            messages.read(g, body.get("ids"), bool(body.get("all")))
            return {"ok": True, "unread": messages.unread(g)}
        if path == "/api/advance":         # to the next match day, or to a date (fm/web/server.run_days)
            if getattr(g, "live", None):
                return {"ok": False, "msg": "A match is in progress."}
            if getattr(g, "replay", None):
                return {"ok": False, "replay": True, "msg": "Finish the replay first."}
            return self.advance(body)
        if path == "/api/lineup":
            live.set_lineup(g, body)
            return {"ok": True}
        if path.startswith("/api/lineup2"):       # the Second team tab (fm/secondteam.py)
            from .. import secondteam
            st = secondteam.state(g)
            if path == "/api/lineup2":
                live.set_lineup(g, body, nat="second")
            elif path == "/api/lineup2/auto":
                st.update(lineup=None, auto=True)
                secondteam.refresh_active(g)
            elif path == "/api/lineup2/tactic":
                if body.get("formation") in FORMATIONS:
                    st["formation"] = body["formation"]
                    live.rearrange_for_formation(g, nat="second")
                    secondteam.refresh_active(g)
                if body.get("style") in STYLES:          # one style for both teams
                    g.tactic(g.user).style = body["style"]
                    g.w.clubs[g.user].familiarity.setdefault(body["style"], 0.5)
                if body.get("marking") is not None:      # and one marking intensity
                    g.tactic(g.user).marking = marking_level(body["marking"])
            elif path == "/api/lineup2/plan":            # when it plays: the next match, and/or competitions
                if "next" in body:
                    st["next"] = bool(body["next"])
                mine = {c["id"] for c in secondteam.competitions(g)}
                if isinstance(body.get("comps"), list):
                    new = {k for k in body["comps"] if k in mine and k not in st["comps"]}
                    st["comps"] = [k for k in body["comps"] if k in mine]
                    from .. import extras                    # a competition goes to one of the two sides only
                    if new and any(extras.user_u20(g, k) for k in new):
                        extras.set_u20(g, [k for k in extras.state(g)["u20"] if k not in new], mine)
                if isinstance(body.get("u20comps"), list):   # the competitions the U20 side plays (fm/extras.py)
                    from .. import extras
                    u = extras.set_u20(g, body["u20comps"], mine)
                    st["comps"] = [k for k in st["comps"] if k not in u]
                secondteam.sync(g)
                return {"ok": True, **secondteam.status(g)}
            else:
                return {"ok": False, "msg": "Unknown."}
            return {"ok": True}
        if path == "/api/natlineup":
            live.set_lineup(g, body, nat=True)
            return {"ok": True}
        if path == "/api/u20lineup":
            live.set_lineup(g, body, nat="u20")
            return {"ok": True}
        if path == "/api/u20lineup/takers":
            live.set_takers(g, body, nat="u20")
            return {"ok": True}
        if path == "/api/u20lineup/auto":
            u20.state(g)["lineup"] = None
            return {"ok": True}
        if path == "/api/u20lineup/tactic":
            t = u20.state(g)["tactic"]
            if body.get("marking") is not None:
                t["marking"] = marking_level(body["marking"])
            if body.get("formation") in FORMATIONS:
                t["formation"] = body["formation"]
            if body.get("style") in STYLES:
                t["style"] = body["style"]
            if body.get("formation") in FORMATIONS:
                live.rearrange_for_formation(g, nat="u20")
            return {"ok": True}
        if path == "/api/u20/settings":
            s = u20.state(g)
            if "manage" in body:
                s["manage"] = bool(body["manage"])
            if body.get("use_pros") in u20.POLICIES:
                s["use_pros"] = body["use_pros"]
            return {"ok": True}
        if path == "/api/u20/delegate":        # the U20 coach plays the user's next U20 match
            if getattr(g, "live", None):
                return {"ok": False, "msg": "A match is in progress."}
            f = g.next_user_fixture()
            if f is None or not u20.is_u20(f.comp):
                return {"ok": False, "msg": "Your next match is not a U20 one."}
            while g.date <= f.date and not f.played:
                g.advance_day()
            self.last_match = self.fixture_json(f)
            return {"ok": True, "match": self.last_match}
        if path == "/api/natlineup/takers":
            live.set_takers(g, body, nat=True)
            return {"ok": True}
        if path == "/api/natlineup/auto":
            from .. import natjob
            natjob.state(g)["lineup"] = None
            return {"ok": True}
        if path == "/api/natlineup/tactic":
            from .. import natjob
            t = dict(natjob.state(g).get("tactic") or {})
            if body.get("marking") is not None:
                t["marking"] = marking_level(body["marking"])
            if body.get("formation") in FORMATIONS:
                t["formation"] = body["formation"]
            if body.get("style") in STYLES:
                t["style"] = body["style"]
            natjob.state(g)["tactic"] = t
            if body.get("formation") in FORMATIONS:
                live.rearrange_for_formation(g, nat=True)
            return {"ok": True}
        if path == "/api/lineup/fixed":
            return live.set_fixed(g, body)
        if path == "/api/lineup/auto":
            g.fixed_lineup = None           # the assistant picks every match: no permanent line-up any more
            g.user_lineup = None
            g.user_starters = []
            return {"ok": True}
        if path == "/api/stadium/price":
            from .. import stadium
            msg = stadium.set_price(g, body.get("price"))
            return {"ok": not msg, "msg": msg}
        if path == "/api/stadium/expand":
            from .. import stadium
            msg = stadium.start_expansion(g, g.user, int(body.get("seats") or 0), body.get("venue") or "")
            return {"ok": not msg, "msg": msg or "The works have begun."}
        if path == "/api/setpieces":
            live.set_takers(g, body)
            return {"ok": True}
        if path == "/api/prematch":
            if getattr(g, "live", None):
                return {"live": True}
            since = messages.mark(g)
            employed = bool(g.user)
            target = g.next_user_fixture()
            if target is None:
                if not employed:
                    return {"season_break": True, "date": g.date.isoformat()}
                r = season_step(g, since)
                target = g.next_user_fixture()
                if target is None or r.get("stopped"):
                    return r
            while g.date < target.date:           # play the days before the match, stop before kick-off
                if not employed and g.season_over():
                    g.end_season()
                g.advance_day()
                if employed and not g.user:
                    return {"sacked": True}
                msg = messages.first_new_action(g, since)
                if msg:                           # something needs the manager: stop here
                    return {"stopped": messages.message_json(g, msg), "date": g.date.isoformat()}
            return dict(self.prematch_json(target), kits=self.match_kits_json(target))
        if path == "/api/prematch/freestyle":     # (B) the user's optional-tournament match, Freestyle or not
            from .. import freestyle as _fs
            f = g.next_user_fixture()
            if f is None:
                return {"error": "no match"}
            if isinstance(body.get("rules"), dict):             # Experimental mode: the rules themselves
                _fs.set_rules(g, body["rules"])
            if "on" in body:
                _fs.choose(g, g.comps.get(f.comp), f, body.get("on"))
            return _fs.json(g, g.comps.get(f.comp), f)
        if path == "/api/prematch/kit":          # the user's kit for his next match: home / away / third / auto
            from .. import matchkits
            matchkits.pick(g, body.get("kit", "auto"))
            return self.match_kits_json(matchkits.user_fixture(g))
        if path == "/api/live/start":
            if g.next_user_fixture() is None:
                r = season_step(g)
                if g.next_user_fixture() is None:
                    return r
            g.live_start()
            from .. import record2d                 # the user's match keeps its film, for the 2D pitch
            record2d.of(g)
            return live.live_json(g)
        if path == "/api/live/tick":
            if not g.live:
                return {"live": False}
            g.live_tick(int(body.get("minutes", 1)))
            out = live.live_json(g, full=bool(body.get("full", True)), lite=True)
            if body.get("watch") is not None:          # another match the user has open
                out["watch"] = live.game_detail(g, int(body["watch"]))
            return out
        if path.startswith("/api/live/") and path not in ("/api/live/finish", "/api/live/quick"):
            msg = live.live_action(g, path, body)
            return dict(live.live_json(g, lite=True), msg=msg)
        if path == "/api/live/quick" and g.next_user_fixture() is None:
            r = season_step(g)
            if g.next_user_fixture() is None:
                return r
        if path in ("/api/live/finish", "/api/live/quick"):      # quick: the match played out unseen
            f = g.live_finish() if path == "/api/live/finish" else g.live_quick()
            if f is None:
                return {"error": "no match"}
            self.last_match = self.fixture_json(f)
            msg = replay.close(g)
            return {"match": self.last_match, "msg": msg} if msg else {"match": self.last_match}
        if path == "/api/starters":
            g.user_starters = list(body.get("ids", []))
            return {"ok": True}
        if path == "/api/training":
            tr = g.w.clubs[g.user].training
            if body.get("focus") in FOCUS:
                tr["focus"] = body["focus"]
            if body.get("intensity") in INTENSITY:
                tr["intensity"] = body["intensity"]
            if "target" in body:
                f = tr.get("focus", "balanced")
                ok = (body["target"] in STYLES or body["target"] == "") if f == "tactical" else \
                    body["target"] in TRAINING_TARGETS.get(f, {})
                if ok:
                    tr.setdefault("targets", {})[f] = body["target"] or None
            return {"ok": True}
        if path == "/api/next":
            nxt = g.next_user_fixture()
            if nxt is None:
                r = season_step(g)
                if g.next_user_fixture() is None:
                    return r
            f = g.advance_to_next_user_match()
            self.last_match = self.fixture_json(f)
            msg = replay.close(g)
            return {"match": self.last_match, "msg": msg} if msg else {"match": self.last_match}
        if path == "/api/extras":           # the optional tournaments: on/off for the career, next season's choice
            from .. import extras
            from .. import regional
            if body.get("preference") in ("D", "cup") and regional.preferences(g):
                g.regional_choice = {(g.year, g.user): body["preference"]}
            extras.choose(g, body.get("on"), body.get("next"))
            return {"ok": True, **extras.status(g)}
        if path == "/api/entries":          # one optional cup: first, second, u20, or out (fm/entries.py)
            from .. import entries
            return {**entries.choose(g, str(body.get("id")), body.get("role")), **entries.status(g)}
        if path == "/api/season":           # roll over: only from the season break
            return self.change_year()
        if path == "/api/commercial/accept":
            c = g.w.clubs[g.user]
            slot = body["slot"]
            offer = g.offers[slot][int(body["index"])]
            if commercial.active(c, slot):
                return {"ok": False, "msg": "That slot is taken."}
            if not commercial.may_sign(c, offer):
                return {"ok": False, "msg": f"{offer.partner} is already on the shirt."}
            commercial.sign(c, offer, g.uid())
            renewals.answered(g, slot)
            del g.offers[slot]
            commercial.drop_clashing(g.offers, c)       # other offers from the same company are withdrawn
            g.news.append(f"{g.date}: signed with {offer.partner} ({offer.label()}), "
                          f"€{offer.annual:,.0f}/year for {offer.years} season(s).")
            return {"ok": True}
        if path == "/api/commercial/break":
            c = g.w.clubs[g.user]
            k = next(x for x in c.contracts if x.id == body["id"] and x.status == "active")
            fee = commercial.break_by_club(c, k, g.year, g.date.month)
            g.news.append(f"{g.date}: contract with {k.partner} broken; exit fee €{fee:,.0f}.")
            g.refresh_offers()
            return {"ok": True, "fee": fee}
        if path == "/api/commercial/price":       # the user's shirt price (fm/merch.py)
            return merch.set_price(g, body.get("price"))
        if path == "/api/commercial/refresh":
            g.refresh_offers(ask=True)
            return {"ok": True}
        if path == "/api/commercial/search":
            sec = body.get("sector")
            if sec != commercial.LOCAL and sec not in {x["sector"] for x in commercial.international().values()}:
                return {"ok": False, "msg": "Unknown category."}
            g.search_offers(sec)
            return {"ok": True}
        if path == "/api/kits":
            c = g.w.clubs[g.user]
            if body.get("reset"):            # back to the real kit from the data
                fresh = kits_mod.fresh(c)
                if body["name"] in fresh:
                    c.kits[body["name"]] = fresh[body["name"]]
                return {"ok": True, "kit": kits_mod.to_json(c.kits[body["name"]])}
            fields = {k: v for k, v in body["kit"].items() if k in Kit.__dataclass_fields__}
            if fields.get("pattern") not in PATTERNS:
                fields["pattern"] = "plain"
            fields["custom"] = True
            if body["name"] in c.kits and fields.get("socks") != c.kits[body["name"]].socks:
                fields["socks2"] = ""             # a new sock colour is the whole sock's: no hoops
            c.kits[body["name"]] = Kit(**fields)
            return {"ok": True}
        if path == "/api/friendly":
            return {"msg": g.schedule_friendly(body["opponent"], date.fromisoformat(body["date"]),
                                               bool(body.get("home", True)))}
        if path == "/api/nego/open":
            return transfers.deal_json(g, transfers.open_talks(g, body["pid"], body["kind"]))
        if path in ("/api/nego/fee", "/api/nego/loan", "/api/nego/terms"):
            d0 = g.deals.get(body["pid"])
            start = len(d0["rounds"]) if d0 else 0
            if path == "/api/nego/fee":
                d = transfers.pay_clause(g, body["pid"]) if body.get("clause") else \
                    transfers.offer_fee(g, body["pid"], float(body["fee"]), body.get("extras"))
            elif path == "/api/nego/loan":
                d = transfers.offer_loan(g, body["pid"], body["until"], float(body["share"]),
                                         float(body.get("fee") or 0), body.get("option") or None,
                                         bool(body.get("obligation")))
            else:
                d = transfers.offer_terms(g, body["pid"], float(body["wage"]), int(body["until"]), body.get("extras"))
            messages.talks_reply(g, d, start)       # the answer is filed in the inbox too
            return transfers.deal_json(g, d)
        if path == "/api/nego/cancel":
            transfers.cancel(g, body["pid"])
            return {"msg": "Talks closed."}
        if path == "/api/recall":          # bring back a player you lent out, for a fee to the borrower
            return {"msg": transfers.recall(g, body["pid"])}
        if path == "/api/list":
            msg = transfers.set_listing(g, body["pid"], body.get("mode", ""), float(body.get("price") or 0))
            messages.sync_offers(g)          # clubs that ask for a loan player at once
            return {"msg": msg}
        if path == "/api/release":
            return {"msg": transfers.release(g, body["pid"])}
        if path == "/api/day":             # the calendar moves one day
            from .calendar import advance_one_day
            since = messages.mark(g)
            r = advance_one_day(g)
            msg = messages.first_new_action(g, since)
            if msg:
                r["stopped"] = messages.message_json(g, msg)
            return r
        if path == "/api/number":          # a shirt number for one of his players (fm/numbers.py)
            from .. import numbers
            return numbers.choose(g, body.get("pid"), body.get("number"))
        if path == "/api/position":        # the manager moves one of his players to another position
            return editor.career_position(g, body["pid"], body["pos"])
        if path == "/api/academy/promote":
            return academy.promote(g, g.user, body["id"])
        if path == "/api/academy/release":
            return academy.release(g, g.user, body["id"])
        if path == "/api/retire":          # retire one of the user's players; a junior joins the academy
            return academy.retire(g, body["pid"], body.get("name", ""))
        if path.startswith("/api/scout/"):
            act = path.rsplit("/", 1)[1]
            if act == "hire":
                return scouting.hire(g, body["id"])
            if act == "fire":
                return scouting.fire(g, body["id"])
            if act == "youth":
                return scouting.send_youth(g, body["scout"], body["country"], int(body.get("months", 3)),
                                           body.get("line", "any"), body.get("trait", "any"))
            if act == "senior":
                return scouting.send_senior(g, body["scout"], body)
            if act == "recall":
                return scouting.recall(g, body["scout"])
            if act == "watch":
                return scouting.watch(g, body["pid"])
            if act == "sign":
                return scouting.sign_youth(g, body["id"])
            if act == "dismiss":
                return scouting.dismiss(g, body["id"])
        if path == "/api/inbox":
            o = next((x for x in g.inbox if x["id"] == body["id"]), None)
            o = dict(o) if o else None
            msg = transfers.answer(g, body["id"], body["action"], body.get("amount"), body.get("extras"), bool(body.get("loan_only")))
            if o and body["action"] == "counter" and not msg.startswith(("Sold", "You cannot", "He is", "The window")) \
                    and " goes on loan" not in msg:
                messages.counter_reply(g, o, msg)    # they come back with a final offer, or walk away
            return {"msg": msg}
        if path == "/api/buy":
            return {"msg": market.buy(g, body["id"], float(body["offer"]))}
        if path == "/api/sell":
            return {"msg": market.sell(g, body["id"])}
        if path == "/api/save":
            SAVES.mkdir(exist_ok=True)
            p = SAVES / f"{body.get('name') or 'career'}.fm.gz"
            save_without_live(g, str(p))
            self.save_meta(g, p)
            note = " The match in progress is not in it: loaded, it starts again from kick-off." if getattr(g, "live", None) else ""
            return {"msg": f"Saved as “{p.name[:-6]}”.{note}"}
        raise KeyError(path)

    # --------------------------------------------------------------- images
    def image(self, path: str, q: dict):
        if path == "/img/badge":
            w = self.game.w if self.game else self.base_world()
            c = w.clubs.get(q["club"][0]) or (self.base.clubs.get(q["club"][0]) if self.base else None)
            if c is None:
                f = women.crests().get(q["club"][0])            # New game: a women's club of another world
                return Path(world.cut_out(f)) if f else None
            return Path(world.cut_out(c.badge)) if c and c.badge else None
        if path == "/img/league":                       # a league's logo (fm/leaguelogos.py)
            from .. import leaguelogos
            return leaguelogos.path((q.get("comp") or [""])[0])
        if path == "/img/own":                          # the Club editor: a picture the user gave (fm/creator.py)
            return creator.own_picture((q.get("club") or [""])[0], (q.get("player") or [""])[0])
        if path == "/img/face":   # player photo, or the silhouette (fm/faces.py)
            p = (self.world or self.g().w).players.get(q["player"][0])
            return faces.image_for(p) if p else faces.silhouette_file()
        if path == "/img/brand":
            m = commercial.Market() if not self.game else self.game.market
            fs = m.logo_versions(q["name"][0])
            v = (q.get("v") or ["0"])[0]
            f = fs[int(v) if v.isdigit() and int(v) < len(fs) else 0] if fs else None
            if not f and genlogo.is_generic(m, q["name"][0]):     # a made-up sponsor: its drawn emblem (fm/genlogo.py)
                return genlogo.file_for(q["name"][0])
            return Path(f) if f else None
        return None


def replay_json(g):
    rp = getattr(g, "replay", None)
    if not rp:
        return None
    st = rp["comp"].stages[0]
    return {"name": rp["comp"].name, "home": g.w.clubs[rp["home"]].name, "round": len(st.rounds),
            "rounds": st.n_rounds}


REPLAY_BLOCKED = {"/api/stadium/expand", "/api/season", "/api/wait", "/api/day", "/api/list", "/api/release", "/api/buy", "/api/sell",
                  "/api/friendly", "/api/training", "/api/inbox"}


def season_break(g) -> bool:
    """The user's season is over and the calendar stands on 30 December, before the roll-over."""
    return g.next_user_fixture() is None and g.date >= date(g.year, 12, 30)


def still_in(g) -> bool:
    """Is the user's club still alive in a competition whose next round is not drawn yet (a group finished
    early while the other groups play on, a knockout tie waiting for the rest of the round)?"""
    from ..competition import KnockoutStage
    for comp in g.comps.values():
        if g.user not in comp.clubs or comp.finished():
            continue
        if hasattr(comp, "alive"):
            if comp.alive(g.user):
                return True
            continue
        out = False
        for i, st in enumerate(comp.stages):
            if isinstance(st, KnockoutStage) and any(g.user in r for r in st.eliminated):
                out = True
            nxt = comp.stages[i + 1] if i + 1 < len(comp.stages) else None
            if st.complete() and isinstance(nxt, KnockoutStage) and nxt.clubs and g.user not in nxt.clubs:
                out = True
        if not out:
            return True
    return False


def year_steps(g):
    year = g.year
    yield "Completing the last fixtures"
    g.finish_season()
    yield from g.end_season_steps()
    if g.year != year + 1 or g.date != date(year + 1, 1, 1):
        raise ValueError("The new season did not start correctly.")
    yield "Opening January"


def calendar_steps(g, body):
    """Yield the day before simulating it, followed by one final result."""
    if body.get("to") == "date":
        try:
            stop = date.fromisoformat(body.get("date") or "")
        except ValueError:
            yield {"ok": False, "msg": "Pick a date."}
            return
        if stop <= g.date:
            yield {"ok": False, "msg": "Pick a day after today."}
            return
        result = yield from _days(g, stop_date=stop, sim=bool(body.get("sim")))
    else:
        result = yield from _days(g, to_match=True)
    yield result


def run_days(g, stop_date=None, to_match=False, sim=False):
    steps = _days(g, stop_date, to_match, sim)
    while True:
        try:
            next(steps)
        except StopIteration as done:
            return done.value


def _days(g, stop_date=None, to_match=False, sim=False):
    """Advance the calendar a day at a time: to the user's next match day (to_match), or to the morning of
    stop_date. It stops early on a match day of the user's (unless sim: then his matches are played by the
    assistant, as in the quick match), at the season break, when he is sacked, and on the day a new message asks
    for a decision (a bid, a job offer...: fm/messages.py). The unemployed see the seasons roll over."""
    since = messages.mark(g)
    employed = bool(g.user)
    start = g.date

    def out(reason, msg=None):
        nxt = g.next_user_fixture()            # (without a club: the national team's)
        return {"ok": True, "reason": reason, "date": g.date.isoformat(), "days": (g.date - start).days,
                "stopped": messages.message_json(g, msg) if msg else None, "sacked": reason == "sacked",
                "match_today": bool(nxt and nxt.date == g.date and not nxt.played),
                "season_break": reason == "season_break"}

    for _ in range(800):
        nxt = g.next_user_fixture()
        if nxt and nxt.date <= g.date and not nxt.played and (to_match or not sim):
            return out("match_day")
        if stop_date and g.date >= stop_date:
            return out("date")
        if g.user and season_break(g):
            return out("season_break")
        if not g.user and g.season_over():
            g.end_season()
        yield g.date.isoformat()
        g.advance_day()
        if employed and not g.user:
            return out("sacked")
        msg = messages.first_new_action(g, since)
        if msg:
            return out("message", msg)
    return out("limit")


def season_step(g, since=None) -> dict:
    """No match of the user's on the calendar. If the club is still in a competition, play the days until its
    next match is drawn. Otherwise play to 30 December and stop there (time to renew contracts, decide on
    loans and so on); the next step rolls the season over."""
    if getattr(g, "replay", None):          # never move the calendar during a replay: end it instead
        replay.finish_rest(g)
        return {"replay_over": replay.close(g) or "Replay over."}
    stop = date(g.year, 12, 30)
    if g.date < stop:
        while g.date < stop and g.next_user_fixture() is None:
            g.advance_day()
            if not g.user:
                return {"sacked": True}
            msg = messages.first_new_action(g, since) if since is not None else None
            if msg:
                return {"stopped": messages.message_json(g, msg), "date": g.date.isoformat()}
        if g.next_user_fixture() is not None:
            return {"more": True}
        return {"season_break": True}
    g.finish_season()
    g.end_season()
    return {"season_over": True}


def save_without_live(g, path: str):
    """Save the game; a live match is left out (nothing of it is recorded until it ends, so on loading that day's
    matches are simply played again from kick-off)."""
    live = getattr(g, "live", None)
    g.live = None
    try:
        g.save(path)
    finally:
        g.live = live


