"""Transfers between AI clubs, in the two windows of each country (fm/market.py: WINDOWS).

Every window day a few AI clubs go shopping. A club looks at its weakest line (goalkeepers, defence, midfield, attack:
the starters' level against the club's own strength, and lines short of players), then either looks for a starter
who improves it or, now and then, for a young talent with room to grow. The player comes from a club that will sell
and that he is happy to leave:
  * players move up: to a stronger club, or to a richer league (Brazil and Argentina to Europe, Portugal to England),
    or away from a bench where they do not play;
  * a club sells a key player (one of its best three) only to a clearly bigger club, and never drops below 20 players;
  * a club buys mostly at home (three times as likely), and pays what the seller asks (fm/transfers.asking_price),
    give or take, out of a window budget taken from its balance: a share of what it holds above a third of a year of
    wages.
The user's players are never taken here (their bids come through the inbox), nor players the user is talking to, on
loan, who signed a pre-contract or who moved in the last eleven months. Reserve sides sell but do not buy.
A club that grows past 31 players releases its oldest surplus player. Both clubs' strength is recomputed at once.
"""
from __future__ import annotations

import bisect
from datetime import date

from . import transfers as T, women
from .market import window_end, window_open, windows

LINES = ("GK", "DF", "MF", "FW")
STARTERS = {"GK": 1, "DF": 4, "MF": 4, "FW": 2}        # who counts as a starter, by line
MIN_LINE = {"GK": 2, "DF": 7, "MF": 7, "FW": 4}        # fewer than this and the line needs bodies
SQUAD_BUY_MAX = 32
SQUAD_SELL_MIN = 20
SQUAD_TRIM = 31
REST_DAYS = 330                                        # a player who moved stays put this long
SUMMER_SHARE = 0.6                                     # the summer window carries 60% of the year's signings
SPEND_SHARE = 0.6
LAST_DAY = 3.0                                         # the day a window closes is this much busier
ABROAD_SKIP = 0.75                                     # a foreign candidate is passed over this often
VETERAN_LEAGUES = ("Saudi Arabia", "Qatar", "United Arab Emirates", "USA")   # who buys players past 31


def state(g) -> dict:
    s = getattr(g, "aim", None)
    if s is None:
        s = g.aim = {"window": None, "budget": {}, "moved": {}, "count": 0}
    return s


def rate(rep: float) -> float:
    """Paid signings a club of this strength makes in a year, on average."""
    return max(0.25, min(3.0, 0.25 + (rep - 45.0) * 0.07))


def _window_key(d: date):
    return (d.year, "summer" if d.month >= 5 else "winter")


def _window_days(d: date, country: str) -> int:
    (a, b) = windows(country)[1 if d.month >= 5 else 0]
    return (date(d.year, *b) - date(d.year, *a)).days + 1


def _buyers(g) -> list:
    from . import reserves
    return [c for c in g.w.clubs.values() if c.id != g.user and not T.is_nat(c.id)
            and not getattr(c, "legend", "")             # fictional and legendary sides do not buy (fm/legends.py)
            and not reserves.is_reserve(g.w, c.id) and c.player_ids]


def _budget(g, c) -> float:
    return max(0.0, (c.money - T.wage_bill(g, c.id) / 3.0) * SPEND_SHARE)


def _reputation(g, cid):
    c = g.w.clubs[cid]
    top = sorted((g.w.players[p].rating for p in c.player_ids), reverse=True)[:16]
    c.reputation = sum(top) / len(top) if top else 35.0


# ---------------------------------------------------------------------------------------------- the pool
def _pool(g, s) -> dict:
    """{line: (ratings ascending, players)} of everybody an AI club may buy today, and the young ones by potential."""
    today = g.date.isoformat()
    cache = getattr(g, "_aim_pool", None)
    if cache and cache[0] == today:
        return cache[1]
    blocked = set(getattr(g, "deals", {})) | set(getattr(g, "precontracts", {}))
    moved = s["moved"]
    by = {ln: [] for ln in LINES}
    young = []
    for p in g.w.players.values():
        cid = p.club_id
        if (not cid or cid == g.user or p.retired or p.loan or T.is_nat(cid) or p.id in blocked
                or (p.age or 30) > 33 or p.position not in by or getattr(p, "frozen", False)):
            continue
        m = moved.get(p.id)
        if m and (g.date - date.fromisoformat(m)).days < REST_DAYS:
            continue
        by[p.position].append(p)
        if (p.age or 30) <= 21:
            young.append(p)
    out = {}
    for ln, ps in by.items():
        ps.sort(key=lambda p: p.rating)
        out[ln] = ([p.rating for p in ps], ps)
    young.sort(key=lambda p: p.potential or p.rating)
    out["young"] = ([p.potential or p.rating for p in young], young)
    g._aim_pool = (today, out, set())
    return out


def _sample(g, entry, lo, hi, k=60) -> list:
    keys, ps = entry
    i, j = bisect.bisect_left(keys, lo), bisect.bisect_right(keys, hi)
    if j <= i:
        return []
    if j - i <= k:
        return ps[i:j]
    return [ps[x] for x in g.rng.sample(range(i, j), k)]


# ---------------------------------------------------------------------------------------------- needs
def _lines(g, c) -> dict:
    by = {ln: [] for ln in LINES}
    for pid in c.player_ids:
        p = g.w.players[pid]
        if p.position in by and not p.loan:
            by[p.position].append(p.rating)
    for v in by.values():
        v.sort(reverse=True)
    return by


def _need(g, c):
    """(line, the level a signing must beat) for the club's weakest line, or None when it is happy."""
    by = _lines(g, c)
    best, pick = 0.0, None
    for ln in LINES:
        rs = by[ln]
        k = STARTERS[ln]
        weakest = rs[k - 1] if len(rs) >= k else 0.0
        score = (c.reputation - weakest) + 6.0 * max(0, MIN_LINE[ln] - len(rs))
        score += g.rng.uniform(0, 3)
        if score > best:
            best, pick = score, (ln, weakest)
    if pick is None or best < 1.0:
        return None
    return pick


# ---------------------------------------------------------------------------------------------- one signing
def _league_level(g, cid) -> float:
    """How well the league pays (the wage of a 70-rated player there): where players want to go."""
    from . import economy
    return economy.level(g, cid)[1]


def _willing(g, p, buyer, seller, buyer_level) -> bool:
    """Does the selling club let him go to this buyer, and does he want to go?"""
    if len(seller.player_ids) <= SQUAD_SELL_MIN:
        return False
    if T.refusal(g, p, buyer.id):
        return False
    from . import rivalry
    if rivalry.rating(g.w, buyer.id, seller.id) >= 6 and g.rng.random() < 0.85:
        return False                                 # nobody sells to a rival, or hardly ever
    squad = sorted((g.w.players[x].rating for x in seller.player_ids), reverse=True)
    key = len(squad) >= 3 and p.rating >= squad[2]
    up = buyer.reputation - seller.reputation
    richer = buyer_level >= 1.5 * _league_level(g, seller.id)
    if key and up < 5 and not richer:
        return False
    if up >= -2 or richer:
        return True
    if (p.age or 26) <= 21 and (p.potential or 0) >= seller.reputation - 2:
        return False                                 # a club keeps its best young players from smaller clubs
    # a bench player looking for games, to a club where he would start, now and then
    return p.rating < seller.reputation - 3 and p.rating >= buyer.reputation - 2 and g.rng.random() < 0.35


def _score(g, p, buyer, need_level, budget, fee) -> float:
    s = (p.rating - need_level)
    if (p.age or 26) >= 31:
        s -= 1.5 * ((p.age or 26) - 30)
    seller = g.w.clubs[p.club_id]
    s += 3.0 if seller.country == buyer.country else 0.0
    s -= 3.0 * fee / max(budget, 1.0)
    return s + g.rng.uniform(0, 3)


def _fee(g, p, buyer) -> float:
    """His value, a premium for a key player, less when his contract is running out; never above the asking price
    the user would be quoted."""
    seller = g.w.clubs[p.club_id]
    squad = sorted((g.w.players[x].rating for x in seller.player_ids), reverse=True)
    key = len(squad) >= 5 and p.rating >= squad[4]
    left = p.contract_until - g.year
    f = T.value(p) * (1.25 if key else 1.0) * (0.55 if left <= 0 else 0.85 if left == 1 else 1.0)
    f = min(f * g.rng.uniform(0.9, 1.12), T.asking_price(g, p.id, buyer.id))
    return round(f, -4) if f >= 1e6 else round(f, -3)


def shop(g, c, s=None) -> dict | None:
    """One club tries to make one signing today; the deal, or None."""
    s = s or state(g)
    if len(c.player_ids) >= SQUAD_BUY_MAX:
        return None
    budget = s["budget"].get(c.id)
    if budget is None:
        budget = s["budget"][c.id] = _budget(g, c)
    if budget < 25_000 * women.scale(g):
        return None
    pool = _pool(g, s)
    taken = g._aim_pool[2]
    need = _need(g, c)
    talent = g.rng.random() < (0.25 if c.reputation >= 78 else 0.12 if c.reputation >= 68 else 0.06)
    if talent:
        line = None
        cands = [p for p in _sample(g, pool["young"], c.reputation - 1, 99)
                 if c.reputation - 14 <= p.rating <= c.reputation + 3]
        need_level = c.reputation - 8
    elif need:
        line, weakest = need
        lo = max(weakest + 1.5, c.reputation - (3 if c.reputation < 78 else 6))
        cands = _sample(g, pool[line], lo, c.reputation + 6)
        need_level = weakest
    else:
        return None
    buyer_level = _league_level(g, c.id)
    best, pick = None, None
    for p in cands:
        if p.id in taken or p.club_id in (c.id, g.user, None) or p.club_id not in g.w.clubs:
            continue
        age = p.age or 26
        if age > (33 if c.country in VETERAN_LEAGUES else 31):
            continue
        seller = g.w.clubs[p.club_id]
        if seller.country != c.country:
            if g.rng.random() < (ABROAD_SKIP if c.reputation >= 62 else 0.95):
                continue                           # most business is done at home, small clubs' almost all
            if buyer_level < 0.8 * _league_level(g, seller.id) and not (age >= 29 and c.country in VETERAN_LEAGUES):
                continue                           # nobody moves abroad to a poorer league in his prime
        fee = _fee(g, p, c)
        if fee > budget:
            continue
        if not _willing(g, p, c, seller, buyer_level):
            continue
        sc = _score(g, p, c, need_level, budget, fee)
        if best is None or sc > best:
            best, pick = sc, (p, fee)
    if not pick:
        return None
    p, fee = pick
    return sign(g, c, p, fee, s, talent=talent)


def sign(g, c, p, fee, s=None, talent=False) -> dict:
    s = s or state(g)
    src = p.club_id
    T.transfer(g, p.id, c.id, fee, T.market_wage(g, p, c.id), T.until_for(g, T.wanted_years(p)), kind="transfer")
    s["moved"][p.id] = g.date.isoformat()
    s["budget"][c.id] = s["budget"].get(c.id, 0.0) - fee
    s["budget"][src] = s["budget"].get(src, _budget(g, g.w.clubs[src])) + 0.5 * fee   # half of a sale is reinvested
    s["count"] += 1
    _trim(g, c)
    _reputation(g, c.id)
    _reputation(g, src)
    cache = getattr(g, "_aim_pool", None)
    if cache:
        cache[2].add(p.id)
    return {"pid": p.id, "from": src, "to": c.id, "fee": fee, "talent": talent}


def _trim(g, c):
    """A squad past SQUAD_TRIM lets its oldest surplus player go."""
    while len(c.player_ids) > SQUAD_TRIM:
        squad = sorted((g.w.players[x] for x in c.player_ids), key=lambda q: -q.rating)
        surplus = [q for q in squad[18:] if not q.loan and (q.age or 0) >= 24] or [q for q in squad[18:] if not q.loan]
        if not surplus:
            return
        q = max(surplus, key=lambda q: ((q.age or 0), -q.rating))
        T._left(g, c.id, q.id)
        q.club_id, q.listed = None, ""
        T._log(g, q, c.id, None, 0.0, "released")


# ---------------------------------------------------------------------------------------------- the calendar
def daily(g):
    countries = {c.country for c in g.w.clubs.values()}
    share = {k: (SUMMER_SHARE if g.date.month >= 5 else 1 - SUMMER_SHARE) / _window_days(g.date, k)
             * (LAST_DAY if window_end(g.date, k) == g.date else 1.0) for k in countries if window_open(g.date, k)}
    if not share:
        return
    s = state(g)
    key = _window_key(g.date)
    if s["window"] != list(key):
        s["window"], s["budget"] = list(key), {}
        cut = g.date.toordinal() - REST_DAYS
        s["moved"] = {k: v for k, v in s["moved"].items() if date.fromisoformat(v).toordinal() >= cut}
    clubs = [c for c in _buyers(g) if c.country in share]
    g.rng.shuffle(clubs)
    for c in clubs:
        if g.rng.random() < rate(c.reputation) * share[c.country] * 1.4:       # 1.4: not every attempt finds a player
            shop(g, c, s)
