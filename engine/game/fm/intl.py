"""International football: national teams and their tournaments, the club super cups and world club cups, and
the international breaks of the club calendar.

National teams. Every nation with at least MIN_PLAYERS players in the world (fm/nations.py maps the nationality
strings of the data onto nations) has a national team. Its strength is an Elo rating, started from the mean
rating of its 23 best players and pulled a fifth of the way back to that each new season (squads change).

Tournaments (dates and formats are simplified versions of the real ones):
  FIFA World Cup 2030, 2034, ...  48 teams, 12 groups of 4, best 8 thirds, round of 32
  UEFA Euro 2028, 2032, ...       24 teams, 6 groups, best 4 thirds, round of 16
  Copa América 2028, 2032, ...    10 CONMEBOL + 6 CONCACAF guests, 4 groups, quarter-finals
  Africa Cup of Nations, odd years from 2027; AFC Asian Cup (January) 2027, 2031, ...; CONCACAF Gold Cup, odd
  years from 2027; UEFA Nations League (League A: groups Sep-Nov of even years, two-legged quarter-finals in
  March, finals in June of odd years; the 2026-27 edition starts at its quarter-finals); Finalissima (Euro
  winner v Copa América winner, March of the year after).
  Qualification is not played: the confederation's places go to its best nations by Elo (hosts first). A
  tournament with fewer eligible nations than places is played with fewer teams.

Club competitions added here: UEFA Super Cup and Recopa Sudamericana (previous season's winners, early
February), FIFA Club World Cup (2029, 2033, ...: 32 clubs in June-July: the last four seasons' continental
champions, then the best clubs of each confederation by exposure) and the FIFA Intercontinental Cup (December:
the five continental champions of the season).

Calendar. Every year European club competitions stop from CLUB_BREAK[0] to CLUB_BREAK[1] (the summer of the
national tournaments); elsewhere clubs stop mid-year only for the Club World Cup, in its years. Inside a national tournament's or Nations League window, the club
competitions of that confederation stop too. Players called up by their country miss their clubs' matches from
four days before their team's first match of the window until it is out or the window ends.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

from . import nations as N
from . import women as W
from .competition import Competition, KnockoutStage, RoundRobinStage, chunk_groups
from .engine import Match, pick_lineup, shootout

MIN_PLAYERS = 15
CAMP_DAYS = 4                       # players join the national team this many days before its first match
CLUB_BREAK = ((6, 1), (7, 20))
QUOTA = {"GK": 3, "DF": 9, "MF": 8, "FW": 6}           # 26-man squads
NAT = "NAT:"

NATIONAL = [
    {"id": "WORLDCUP", "name": "FIFA World Cup", "first": 2030, "every": 4, "window": ((6, 11), (7, 19)),
     "slots": {"UEFA": 16, "CAF": 10, "AFC": 9, "CONMEBOL": 7, "CONCACAF": 5, "OFC": 1}, "k": 60,
     "hosts": {2030: ["Spain", "Portugal", "Morocco", "Argentina", "Uruguay", "Paraguay"], 2034: ["Saudi Arabia"]},
     "host_label": {2030: "Spain, Portugal & Morocco", 2034: "Saudi Arabia"}},
    {"id": "EURO", "name": "UEFA Euro", "first": 2028, "every": 4, "window": ((6, 9), (7, 9)),
     "slots": {"UEFA": 24}, "k": 50, "hosts": {2032: ["Italy", "Türkiye"]},
     "host_label": {2028: "England, Scotland, Wales & Ireland", 2032: "Italy & Türkiye"}},
    {"id": "COPA", "name": "Copa América", "first": 2028, "every": 4, "window": ((6, 15), (7, 14)),
     "slots": {"CONMEBOL": 10, "CONCACAF": 6}, "k": 50},
    {"id": "AFCON", "name": "Africa Cup of Nations", "first": 2027, "every": 2, "window": ((6, 19), (7, 18)),
     "slots": {"CAF": 24}, "k": 45, "hosts": {2027: ["Kenya", "Tanzania", "Uganda"]},
     "host_label": {2027: "Kenya, Tanzania & Uganda"}},
    {"id": "ASIANCUP", "name": "AFC Asian Cup", "first": 2027, "every": 4, "window": ((1, 7), (2, 5)),
     "slots": {"AFC": 24}, "k": 45, "hosts": {2027: ["Saudi Arabia"]}, "host_label": {2027: "Saudi Arabia"}},
    {"id": "GOLDCUP", "name": "CONCACAF Gold Cup", "first": 2027, "every": 2, "window": ((6, 14), (7, 12)),
     "slots": {"CONCACAF": 16}, "k": 40, "non_fifa": True},
]
NATIONS_LEAGUE = {"name": "UEFA Nations League", "teams": 16, "k": 35,
                  "group_days": [(9, 5), (9, 8), (10, 10), (10, 13), (11, 14), (11, 17)],
                  "qf_days": [(3, 25), (3, 28)], "final_days": [(6, 4), (6, 8)]}
FINALISSIMA_DAY = (3, 27)

CLUB_CUPS = {
    "SUPERCUP-UEFA": {"name": "UEFA Super Cup", "region": "UEFA", "from": ("CHAMPIONS", "EUROPA"), "legs": 1,
                      "window": ((1, 26), (2, 2))},
    "RECOPA": {"name": "Recopa Sudamericana", "region": "CONMEBOL", "from": ("LIBERTADORES", "SUDAMERICANA"),
               "legs": 2, "window": ((2, 1), (2, 26))},
}
CLUB_WORLD_CUP = {"id": "CLUBWC", "name": "FIFA Club World Cup", "first": 2029, "every": 4,
                  "window": ((6, 15), (7, 13)),
                  "slots": {"UEFA": 13, "CONMEBOL": 6, "AFC": 4, "CAF": 4, "CONCACAF": 4, "OFC": 1}}
INTERCONTINENTAL = {"id": "INTERCONTINENTAL", "name": "FIFA Intercontinental Cup",
                    "from": ["CHAMPIONS", "LIBERTADORES", "CONCACAF", "AFC", "CAF"], "days": [(12, 10), (12, 14), (12, 18)]}
CONTINENTAL_CHAMPIONS = {"UEFA": "CHAMPIONS", "CONMEBOL": "LIBERTADORES", "CONCACAF": "CONCACAF", "AFC": "AFC",
                         "CAF": "CAF"}


@dataclass
class Nation:
    name: str
    code: str
    conf: str
    colors: tuple
    elo: float = 1500.0
    titles: list = field(default_factory=list)        # [{"year", "comp"}]

    @property
    def id(self) -> str:
        return NAT + self.code


@dataclass
class Tournament:
    id: str                       # e.g. "WORLDCUP-2030"
    base: str                     # e.g. "WORLDCUP"
    name: str                     # e.g. "FIFA World Cup 2030"
    year: int
    comp: Competition
    confs: tuple                  # confederations whose club football stops during its windows ("ALL" = all)
    windows: list                 # [(first day, last day)] when the national teams meet
    k: float = 40.0
    host_label: Optional[str] = None
    hosts: list = field(default_factory=list)
    squads: dict = field(default_factory=dict)        # nation name -> [player ids], per window (latest)
    called: set = field(default_factory=set)          # windows already called up
    done: bool = False


# ------------------------------------------------------------------------------------------------ nations
def is_nat(team_id: str) -> bool:
    return isinstance(team_id, str) and team_id.startswith(NAT)


def ensure(g):
    """Create the international state of a game (new games, and saves from before it existed)."""
    if getattr(g, "nations", None) is None:
        g.nations = {}
        pools = pool(g)
        for name, players in pools.items():
            if name in N.NATIONS:
                code, conf, _iso, shirt, shorts, _al = N.NATIONS[name]
                g.nations[name] = Nation(name, code, conf, (shirt, shorts), elo=base_elo(players))
            else:                       # a legendary national side ("Brazil 1970", fm/legends.py)
                from . import legends
                meta = legends.nation_meta(name)
                if meta:
                    g.nations[name] = Nation(name, meta[0], meta[1], meta[2], elo=base_elo(players))
    for attr, default in (("intl", {}), ("intl_history", []), ("duty", {}), ("caps", {})):
        if getattr(g, attr, None) is None:
            setattr(g, attr, default)


def pool(g) -> dict:
    """nation name -> its players in the world, best first."""
    out: dict = {}
    for p in g.w.players.values():
        if getattr(p, "frozen", False):          # fm/legends.py: he plays for his legendary side, or for nobody
            if getattr(p, "legend_nat", "") and not p.retired:
                out.setdefault(p.legend_nat, []).append(p)
            continue
        n = N.canonical(p.nationality)
        if n:
            out.setdefault(n, []).append(p)
    for v in out.values():
        v.sort(key=lambda p: -p.rating)
    return out


def base_elo(players) -> float:
    top = [p.rating for p in players[:23]]
    if not top:
        return 1000.0
    avg = sum(top) / 23            # fewer than 23 players counts the missing ones as zero: small nations stay weak
    return round(1500 + 35 * (avg - 75), 1)


def by_id(g, team_id: str) -> Optional[Nation]:
    code = team_id[len(NAT):]
    return next((n for n in g.nations.values() if n.code == code), None)


def eligible(g, name: str, pools: dict, non_fifa: bool = False) -> bool:
    if name in N.SUSPENDED or (name in N.NOT_FIFA and not non_fifa):
        return False
    return len(pools.get(name, [])) >= min_players(g)


def ranked(g, conf: Optional[str] = None) -> list[Nation]:
    ns = [n for n in g.nations.values() if conf is None or n.conf == conf]
    return sorted(ns, key=lambda n: -n.elo)


# ------------------------------------------------------------------------------------------------ calendar
def _d(year: int, md: tuple) -> date:
    return date(year, md[0], md[1])


def _days(a: date, b: date) -> list[date]:
    return [a + timedelta(k) for k in range((b - a).days + 1)]


def national(g) -> list:
    """The national tournaments of this game: the men's, or in a women's career the women's (fm/women.py)."""
    return W.NATIONAL if W.women(g) else NATIONAL


def club_world_cup(g) -> dict:
    return W.CLUB_WORLD_CUP if W.women(g) else CLUB_WORLD_CUP


def intercontinental(g) -> dict:
    return W.INTERCONTINENTAL if W.women(g) else INTERCONTINENTAL


def min_players(g) -> int:
    return W.MIN_PLAYERS if W.women(g) else MIN_PLAYERS


def cwc_year(y: int, g=None) -> bool:
    s = club_world_cup(g)
    return y >= s["first"] and (y - s["first"]) % s["every"] == 0


def club_exclude(g, comp_id: str, kind: str, conf: Optional[str]) -> set:
    """Days on which a club competition cannot be scheduled this season."""
    if comp_id == "CLUBWC" or comp_id == "INTERCONTINENTAL":
        return set()
    # the mid-year break is Europe's summer: elsewhere (Brazil, the Americas, Asia, Africa) clubs play on through
    # June and July, stopping only for their own confederation's tournaments (below) and, in its years, for the
    # Club World Cup
    if conf == "UEFA":
        out = set(_days(_d(g.year, CLUB_BREAK[0]), _d(g.year, CLUB_BREAK[1])))
    elif cwc_year(g.year, g):
        w = club_world_cup(g)["window"]
        out = set(_days(_d(g.year, w[0]) - timedelta(CAMP_DAYS), _d(g.year, w[1])))
    else:
        out = set()
    out.add(date(g.year, 12, 31))           # the year turns over that day (Game.end_season)
    for t in g.intl.values():
        if "ALL" in t.confs or (conf and conf in t.confs):
            for a, b in t.windows:
                if a.year == g.year or b.year == g.year:
                    out.update(_days(a - timedelta(CAMP_DAYS), b))
    return out


def comp_conf(g, comp_id: str, comp) -> Optional[str]:
    from . import structure
    if comp_id in structure.CONTINENTAL:
        return structure.CONTINENTAL[comp_id]["region"]
    if comp_id in CLUB_CUPS:
        return CLUB_CUPS[comp_id]["region"]
    info = g.w.comps.get(comp_id)
    country = info.country if info else getattr(comp, "country", "")
    return N.conf_of_country(country)


# ------------------------------------------------------------------------------------------------ set-up
def season_start(g):
    """New season: refresh national strength, create the tournaments that start this year."""
    ensure(g)
    pools = pool(g)
    for n in g.nations.values():
        n.elo = round(0.8 * n.elo + 0.2 * base_elo(pools.get(n.name, [])), 1)
    y = g.year
    for spec in national(g):
        if y >= spec["first"] and (y - spec["first"]) % spec["every"] == 0 and f"{spec['id']}-{y}" not in g.intl:
            _national(g, spec, y, pools)
    _nations_league(g, y, pools)
    _finalissima(g, y)


def _seed_groups(teams: list[str], hosts: list[str], rng) -> list[list[str]]:
    """Pots by strength (hosts in pot 1), one team of each pot per group, pots shuffled."""
    n = len(teams)
    g = max(1, round(n / 4))
    order = [t for t in hosts if t in teams] + [t for t in teams if t not in hosts]
    groups: list[list[str]] = [[] for _ in range(g)]
    for k in range(0, n, g):
        pot = order[k:k + g]
        if k == 0:
            head = [t for t in pot if t in hosts]
            rest = [t for t in pot if t not in hosts]
            rng.shuffle(rest)
            pot = head + rest
        else:
            rng.shuffle(pot)
        for i, t in enumerate(pot):
            groups[i].append(t)
    return [grp for grp in groups if grp]


def tournament_comp(cid: str, name: str, teams: list[str], hosts: list[str], rng) -> Optional[Competition]:
    """Groups of four, top two plus the best thirds up to a power of two, single-leg knockout."""
    n = len(teams)
    if n < 4:
        return None
    if n <= 5:
        return Competition(cid, name, "", teams, [RoundRobinStage("League", [teams], 1)], "national")
    groups = _seed_groups(teams, hosts, rng)
    gcount = len(groups)
    k = 2 * gcount
    p = 1
    while p < k:
        p *= 2
    extra = min(gcount, p - k)
    stages = [RoundRobinStage("Group stage", groups, 1, 2, extra),
              KnockoutStage("Knockout", k + extra, legs=1, final_legs=1)]
    return Competition(cid, name, "", teams, stages, "national")


def _dates(year: int, n: int, window: tuple) -> list[date]:
    from . import structure
    return structure.pick_dates(year, n, (window[0], window[1], set(range(7)), set()))


def _national(g, spec: dict, y: int, pools: dict):
    hosts = [h for h in spec.get("hosts", {}).get(y, []) if h in g.nations and eligible(g, h, pools)]
    teams: list[str] = []
    for conf, k in spec["slots"].items():
        mine = [n.name for n in ranked(g, conf) if eligible(g, n.name, pools, spec.get("non_fifa", False))]
        chosen = [h for h in hosts if g.nations[h].conf == conf][:k]
        chosen += [m for m in mine if m not in chosen][:k - len(chosen)]
        teams += chosen
    # places a confederation could not fill go to the best nations left out (World Cup only: other
    # tournaments are confederation events)
    size = sum(spec["slots"].values())
    if len(spec["slots"]) > 2:
        rest = [n.name for n in ranked(g) if n.name not in teams and eligible(g, n.name, pools)]
        teams += rest[:size - len(teams)]
    teams.sort(key=lambda t: -g.nations[t].elo)
    cid = f"{spec['id']}-{y}"
    name = f"{spec['name']} {y}"
    comp = tournament_comp(cid, name, [g.nations[t].id for t in teams], [g.nations[h].id for h in hosts], g.rng)
    if comp is None:
        return
    comp.assign_dates(_dates(y, sum(comp.slots()), spec["window"]))
    a, b = comp.fixtures[0].date, max(d for ds in comp.dates for d in ds)
    confs = ("ALL",) if spec["id"] == "WORLDCUP" else tuple(spec["slots"])
    g.intl[cid] = Tournament(cid, spec["id"], name, y, comp, confs, [(a, b)], spec["k"],
                             spec.get("host_label", {}).get(y), hosts)
    g.news.append(f"{g.date}: {name}" + (f" in {g.intl[cid].host_label}" if g.intl[cid].host_label else "")
                  + f": {len(teams)} teams, {a:%d %b} to {b:%d %b}.")


def _nations_league(g, y: int, pools: dict):
    if W.women(g):
        return                              # (the women's is not played in the game)
    spec = NATIONS_LEAGUE
    uefa = [n.name for n in ranked(g, "UEFA") if eligible(g, n.name, pools)]
    if y % 2 == 0 and f"NATIONSLEAGUE-{y}" not in g.intl and len(uefa) >= spec["teams"]:
        teams = [g.nations[t].id for t in uefa[:spec["teams"]]]
        groups = _seed_groups(teams, [], g.rng)
        ko = KnockoutStage("Finals", 8, legs=2, final_legs=1)
        ko.legs_by_round = [2, 1, 1]
        comp = Competition(f"NATIONSLEAGUE-{y}", f"{spec['name']} {y}–{str(y + 1)[2:]}", "", teams,
                           [RoundRobinStage("League A", groups, 2, 2), ko], "national")
        days = [_d(y, md) for md in spec["group_days"]] + [_d(y + 1, md) for md in spec["qf_days"]] + \
            [_d(y + 1, md) for md in spec["final_days"]]
        comp.assign_dates(days)
        windows = [(days[i], days[i + 1]) for i in (0, 2, 4, 6)] + [(days[8], days[9])]
        g.intl[comp.id] = Tournament(comp.id, "NATIONSLEAGUE", comp.name, y, comp, ("UEFA",), windows, spec["k"])
    if y % 2 == 1 and f"NATIONSLEAGUE-{y - 1}" not in g.intl and len(uefa) >= 8:
        # an edition whose league phase was before the game began: start at its quarter-finals
        teams = [g.nations[t].id for t in uefa[:8]]
        ko = KnockoutStage("Finals", 8, legs=2, final_legs=1)
        ko.legs_by_round = [2, 1, 1]
        comp = Competition(f"NATIONSLEAGUE-{y - 1}", f"{spec['name']} {y - 1}–{str(y)[2:]}", "", teams, [ko],
                           "national")
        days = [_d(y, md) for md in spec["qf_days"]] + [_d(y, md) for md in spec["final_days"]]
        comp.assign_dates(days)
        g.intl[comp.id] = Tournament(comp.id, "NATIONSLEAGUE", comp.name, y - 1, comp, ("UEFA",),
                                     [(days[0], days[1]), (days[2], days[3])], spec["k"])


def _finalissima(g, y: int):
    cid = f"FINALISSIMA-{y}"
    if cid in g.intl:
        return
    win = {h["base"]: h["winner"] for h in g.intl_history if h["year"] == y - 1}
    if "EURO" not in win or "COPA" not in win:
        return
    a, b = g.nations[win["EURO"]].id, g.nations[win["COPA"]].id
    if a == b:
        return
    comp = Competition(cid, f"Finalissima {y}", "", [a, b], [KnockoutStage("Final", 2, legs=1, final_legs=1)],
                       "national")
    day = _d(y, FINALISSIMA_DAY)
    comp.assign_dates([day])
    g.intl[cid] = Tournament(cid, "FINALISSIMA", comp.name, y, comp, ("UEFA", "CONMEBOL"), [(day, day)], 50)


# ------------------------------------------------------------------------------------------------ club cups
def club_cups(g) -> dict:
    """This season's club super cups and Club World Cup (built with the other club competitions)."""
    from .world import seeded
    out = {}
    last = g.history[-1]["champions"] if g.history else {}
    from . import eurosplit
    for cid, spec in ({} if W.women(g) else CLUB_CUPS).items():
        if cid == eurosplit.SUPER_CUP and eurosplit.active(g):
            continue                        # drawn with Europe's season in July (fm/eurosplit.py)
        a, b = (last.get(x) for x in spec["from"])
        if a and b and a != b and a in g.w.clubs and b in g.w.clubs:
            legs = spec["legs"]
            comp = Competition(cid, spec["name"], spec["region"], [a, b],
                               [KnockoutStage("Final", 2, legs=legs, final_legs=legs)], "cup")
            out[cid] = comp
    y = g.year
    s = club_world_cup(g)
    if y >= s["first"] and (y - s["first"]) % s["every"] == 0:
        clubs = seeded(g.w, club_world_cup_entrants(g))
        if len(clubs) >= 8:
            groups = chunk_groups(clubs, 4, pots=True)
            out["CLUBWC"] = Competition("CLUBWC", f"{s['name']} {y}", "FIFA", clubs,
                                        [RoundRobinStage("Group stage", groups, 1, 2),
                                         KnockoutStage("Knockout", 2 * len(groups), legs=1, final_legs=1)],
                                        "continental")
    return out


def club_window(cid: str, g=None):
    if cid in CLUB_CUPS:
        w = CLUB_CUPS[cid]["window"]
        return (w[0], w[1], {1, 3}, set())
    if cid == "CLUBWC":
        w = club_world_cup(g)["window"]
        return (w[0], w[1], set(range(7)), set())
    return None


def club_world_cup_entrants(g) -> list[str]:
    s = club_world_cup(g)
    champs: dict[str, list[str]] = {}
    for h in g.history[-4:]:
        for conf, cup in (W.CONTINENTAL_CHAMPIONS if W.women(g) else CONTINENTAL_CHAMPIONS).items():
            c = h["champions"].get(cup)
            if c and c in g.w.clubs and c not in champs.get(conf, []):
                champs.setdefault(conf, []).append(c)
    out = []
    for conf, k in s["slots"].items():
        mine = list(champs.get(conf, []))[:k]
        per_country: dict[str, int] = {}
        for c in mine:
            per_country[g.w.clubs[c].country] = per_country.get(g.w.clubs[c].country, 0) + 1
        cands = sorted((c for c in g.w.clubs.values() if N.conf_of_country(c.country) == conf),
                       key=lambda c: -c.exposure)
        for c in cands:
            if len(mine) >= k:
                break
            if c.id in mine or per_country.get(c.country, 0) >= 2:
                continue
            mine.append(c.id)
            per_country[c.country] = per_country.get(c.country, 0) + 1
        out += mine
    return out


def maybe_intercontinental(g):
    """Once the season's five continental champions are known, draw the Intercontinental Cup (December)."""
    s = intercontinental(g)
    if s["id"] in g.comps:
        return
    if g.date >= _d(g.year, s["days"][0]):
        return
    from . import eurosplit
    champs = []
    for cid in s["from"]:
        known, club = eurosplit.season_champion(g, cid)   # Europe's: the season that closed in July
        if not known:
            return
        champs.append(club)
    champs = [c for c in champs if c]
    if len(champs) < 2:
        return
    comp = Competition(s["id"], f"{s['name']} {g.year}", "FIFA", champs,
                       [KnockoutStage("Knockout", len(champs), legs=1, final_legs=1)], "continental")
    days = [_d(g.year, md) for md in s["days"]]
    comp.assign_dates(days[-sum(comp.slots()):])
    g.comps[s["id"]] = comp
    g.news.append(f"{g.date}: {comp.name}: " + ", ".join(g.w.clubs[c].name for c in champs) + ".")


# ------------------------------------------------------------------------------------------------ call-ups
def pick_squad(players: list, size: int = 26) -> list:
    """Best players by position quota (injured for more than ten days stay home), the rest by rating."""
    fit = [p for p in players if p.injured_days <= 10]
    out, used = [], set()
    for pos, k in QUOTA.items():
        for p in [q for q in fit if q.position == pos][:k]:
            out.append(p)
            used.add(p.id)
    for p in fit:
        if len(out) >= size:
            break
        if p.id not in used:
            out.append(p)
            used.add(p.id)
    return out[:size]


def alive(t: Tournament, team_id: str) -> bool:
    comp = t.comp
    if team_id not in comp.clubs or comp.finished():
        return False
    for i, s in enumerate(comp.stages):
        if isinstance(s, RoundRobinStage):
            if s.complete() and i + 1 < len(comp.stages) and team_id not in s.qualified():
                return False
        elif s.clubs:
            if any(team_id in losers for losers in s.eliminated):
                return False
    return True


def _window_now(t: Tournament, day: date) -> Optional[int]:
    for i, (a, b) in enumerate(t.windows):
        if a - timedelta(CAMP_DAYS) <= day <= b:
            return i
    return None


def call_ups(g):
    """Each team of a tournament whose window starts now picks its squad; its players leave their clubs."""
    pools = None
    user_news = []
    for t in g.intl.values():
        if t.done:
            continue
        i = _window_now(t, g.date)
        if i is None or i in t.called:
            continue
        t.called.add(i)
        pools = pools or pool(g)
        a, b = t.windows[i]
        for team in t.comp.clubs:
            if not alive(t, team):
                continue
            nat = by_id(g, team)
            from . import natjob
            if team == natjob.state(g)["team"]:         # the user's national team: his picks
                squad = natjob.pick(g, pools.get(nat.name, []))
            else:
                squad = pick_squad(pools.get(nat.name, []))
            t.squads[nat.name] = [p.id for p in squad]
            for p in squad:
                g.duty[p.id] = {"t": t.id, "team": team, "from": a - timedelta(CAMP_DAYS), "to": b}
                if g.user and p.club_id == g.user:
                    user_news.append(f"{p.name} ({nat.name})")
        if user_news:
            from . import messages
            messages.note(g, "international", f"called up for the {t.name}: " + ", ".join(user_news) + ".",
                          subject=f"Call-ups: {t.name}")
            user_news = []


def on_duty(g, pid: str, day: date) -> bool:
    d = getattr(g, "duty", {}).get(pid)
    if d:
        return d["from"] <= day <= d["to"]
    from . import u20nat                     # a youngster at a U20 tournament
    return day == g.date and u20nat.away(g, pid)


def _release(g, t: Tournament, team: Optional[str] = None):
    for pid, d in list(g.duty.items()):
        if d["t"] == t.id and (team is None or d["team"] == team):
            del g.duty[pid]


# ------------------------------------------------------------------------------------------------ matches
def daily(g):
    ensure(g)
    for pid in [pid for pid, d in g.duty.items() if d["to"] < g.date]:     # back from a finished window
        del g.duty[pid]
    call_ups(g)
    for t in list(g.intl.values()):
        if t.done:
            continue
        todo = t.comp.on(g.date)
        for f in todo:
            play(g, t, f)
        if todo:
            after_day(g, t)
    maybe_intercontinental(g)


def _players(g, t: Tournament, team: str) -> list:
    nat = by_id(g, team)
    ids = t.squads.get(nat.name)
    if not ids:
        ids = [p.id for p in pick_squad(pool(g).get(nat.name, []))]
        t.squads[nat.name] = ids
    return [g.w.players[i] for i in ids if i in g.w.players]


def user_team(g) -> Optional[str]:
    from . import natjob
    return natjob.state(g)["team"]


def start(g, t: Tournament, f, live: bool = False):
    """Both nations' line-ups and a Match ready to be stepped. The user's nation plays his formation and style
    (fm/natjob.py); in a live match his side makes its own substitutions unless the assistant does them."""
    from .season import auto_tactic, BENCH_MAX
    from . import natjob
    mine = user_team(g)
    sides = []
    for team in (f.home, f.away):
        players = _players(g, t, team)
        if team == mine:                    # the user's line-up (Lineup screen, national mode) or the assistant's
            sides.append(natjob.lineup(g, players))
        else:
            sides.append(pick_lineup(players, auto_tactic(players), familiarity=0.75,
                                     available=lambda p: p.injured_days == 0))
    host_ids = {g.nations[h].id for h in t.hosts if h in g.nations}
    neutral = f.home not in host_ids
    auto = getattr(g, "assistant_subs", False)
    subs = (not (live and f.home == mine and not auto), not (live and f.away == mine and not auto))
    from . import freestyle
    m = Match(f.home, f.away, sides[0], sides[1], g.rng, neutral=neutral, auto_subs=subs,
              freestyle=freestyle.rules_for(g, t.comp, f))
    m.var = m.rules["calls"] == "var"
    from . import referees
    m.set_referee(referees.appoint(g, t.comp, f))
    stage = t.comp.stage_for(f)
    if isinstance(stage, KnockoutStage) and f.decisive and stage.extra_time(f.round):
        m.et_base = stage.et_base(f)
    m.hold_ht = live
    m.hold_et = live and mine in (f.home, f.away)
    ul = natjob.state(g).get("lineup") or {}
    if mine in (f.home, f.away) and ul.get("pos"):     # where the user drew his players on the Lineup screen
        side = m.sides[0 if f.home == mine else 1]
        at = dict(zip(ul.get("slots") or [], ul["pos"]))
        side.pos = {p.id: at[p.id] for p, _ in side.on if p.id in at} or None
    return m


def record(g, t: Tournament, f, m):
    """Play out a started match and record it: score, penalties, caps, fatigue, injuries, Elo, the user's inbox."""
    m.hold_ht = False
    m.hold_et = False
    m.run()
    res = m.result()
    lh, la = m.sides[0].lineup, m.sides[1].lineup
    f.home_goals, f.away_goals = res.home_goals, res.away_goals
    f.events = res.events
    f.stats = {"possession": round(res.possession, 3), "xg": res.xg, "styles": (lh.tactic.style, la.tactic.style),
               "shots": list(m.shots), "on_target": list(m.on_target), "fouls": list(m.fouls),
               "corners": list(m.corners), "added": list(m.added)}
    stage = t.comp.stage_for(f)
    from . import matchrules
    if (isinstance(stage, KnockoutStage) and f.decisive and stage.needs_pens(f)) or \
            (matchrules.decides(m.rules, stage) and f.home_goals == f.away_goals):
        f.pens = m.pens_result or m.shootout()
        f.stats["kicks"] = m.kicks
        f.events.append((120, "", "pens", f"{f.pens[0]}-{f.pens[1]}", ""))
    matchrules.points(m.rules, stage, f)
    for pid, mins in res.player_minutes.items():
        p = g.w.players[pid]
        from . import energy
        energy.spend(p, mins * res.pace)
        from . import sharpness
        sharpness.gain(p, mins)
        c = g.caps.setdefault(pid, {"caps": 0, "goals": 0})
        c["caps"] += 1
    for pid in res.scorers:
        g.caps.setdefault(pid, {"caps": 0, "goals": 0})["goals"] += 1
        p = g.w.players[pid]
        if g.user and p.club_id == g.user:
            g.news.append(f"{g.date}: {p.name} scores for {N.canonical(p.nationality)} ({t.name}).")
    for pid, days in res.injuries.items():
        p = g.w.players[pid]
        p.hurt(days, g.year)
        if g.user and p.club_id == g.user:
            g.news.append(f"{g.date}: {p.name} is injured on international duty ({days} days).")
    host_ids = {g.nations[h].id for h in t.hosts if h in g.nations}
    _elo(g, t, f, f.home in host_ids)
    from . import natjob
    natjob.result(g, t, f)
    from . import history
    sides = tuple({p.id for p, _ in s.lineup.starters} | {p.id for p in s.lineup.bench} for s in m.sides)
    history.on_match(g, t.comp, f, res, sides=sides)    # the living history (fm/history.py)
    from . import awards
    awards.on_match(g, t.comp, f, res, k=t.k)           # the individual prizes (fm/awards.py)


def after_day(g, t: Tournament):
    """A tournament's matches of the day are in: the next stage, the teams going home, the end."""
    t.comp.after_matches()
    for team in t.comp.clubs:
        if not alive(t, team):
            _release(g, t, team)
    if t.comp.finished():
        finish(g, t)


def play(g, t: Tournament, f):
    record(g, t, f, start(g, t, f))


def _elo(g, t: Tournament, f, home_adv: bool):
    a, b = by_id(g, f.home), by_id(g, f.away)
    diff = a.elo - b.elo + (100 if home_adv else 0)
    expect = 1 / (1 + 10 ** (-diff / 400))
    gd = f.home_goals - f.away_goals
    score = 1.0 if gd > 0 else 0.0 if gd < 0 else 0.5
    mult = 1.0 if abs(gd) <= 1 else 1.5 if abs(gd) == 2 else (11 + abs(gd)) / 8
    delta = t.k * mult * (score - expect)
    a.elo = round(a.elo + delta, 1)
    b.elo = round(b.elo - delta, 1)


def finish(g, t: Tournament):
    t.done = True
    champ = t.comp.champion()
    rank = t.comp.ranking()
    runner = rank[1] if len(rank) > 1 else None
    w, r = by_id(g, champ), by_id(g, runner) if runner else None
    g.intl_history.append({"year": t.year, "id": t.id, "base": t.base, "name": t.name, "winner": w.name,
                           "runner_up": r.name if r else None, "host": t.host_label,
                           "finished": g.date.isoformat()})
    w.titles.append({"year": t.year, "comp": t.name})
    from . import careers
    careers.on_international_title(g, t, w)
    from . import awards
    awards.on_title(g, t.id, t.comp, champ, t.k)
    awards.finish(g, t.comp, t.base, t.year)       # the Golden Ball, the Golden Boot... (fm/awards.py)
    _release(g, t)
    from . import natjob
    natjob.tournament_over(g, t)
    g.news.append(f"{g.date}: {w.name} win the {t.name}" + (f", beating {r.name} in the final." if r else "."))


# ------------------------------------------------------------------------------------------------ views
def team_json(g, team_id: str) -> dict:
    n = by_id(g, team_id)
    if n is None:
        return {"id": team_id, "name": team_id, "country": "", "badge": None, "colors": ["#ccc", "#333"]}
    return {"id": n.id, "name": n.name, "country": n.conf, "badge": None, "flag": N.flag(n.name),
            "colors": list(n.colors), "nation": True, "elo": round(n.elo)}


def migrate(g):
    """A save from before international football: add national teams and this year's tournaments; when no club
    match of the season has been played yet, draw the club season again so it avoids the international breaks
    and includes the new club cups."""
    if getattr(g, "nations", None) is not None:
        return
    ensure(g)
    played = any(f.played for c in g.comps.values() for f in c.fixtures)
    if played:
        return
    season_start(g)
    g.build_comps()
