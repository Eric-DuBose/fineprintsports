"""One-screen playoff picture for any NFL team (Eric approved both layouts, Dec 25 2026).

    python nfl/playoff_paths.py GB                              # one 1080x1350 image
    python nfl/playoff_paths.py GB --result 2026_16_LA_SEA=SEA  # a final the games file doesn't have yet

Which picture you get depends on the team:
  story     the last three weeks: every finish on one IN or OUT line (nfl/playoff_story.py). The counts, timeline and
            grid cards below are what gets drawn if a team's story can't be told exactly in short lines
  counts    its own number of wins and at most one rival's settle it every time: plain rules and a small table
  timeline  few ways in: the results that must happen, in date order, with the odds at each step
  grid      many ways in: every way the team's own games can finish, read across to the two outside results that matter most
  records   more than three weeks left: the odds of each final record and of getting in with it
  clinched / out

"Must", IN and OUT come from playing out the remaining games hundreds of thousands of times with every game a coin flip
(that maps what is possible), seeded with the tiebreakers in nfl/sim.py. Every percent is the house model's, before the
next game. Ties are not included. Nothing here posts.
"""
import argparse, base64, collections, datetime, itertools, pathlib, sys
from multiprocessing import Pool
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT.parent)]
import sim as S  # noqa: E402
import logo_ink  # noqa: E402
import playoff_story  # noqa: E402
sys.path.append(str(ROOT.parent))
from brand import BSKY, XICON  # noqa: E402

NICK = dict(ARI="Cardinals", ATL="Falcons", BAL="Ravens", BUF="Bills", CAR="Panthers", CHI="Bears", CIN="Bengals",
            CLE="Browns", DAL="Cowboys", DEN="Broncos", DET="Lions", GB="Packers", HOU="Texans", IND="Colts",
            JAX="Jaguars", KC="Chiefs", LA="Rams", LAC="Chargers", LV="Raiders", MIA="Dolphins", MIN="Vikings",
            NE="Patriots", NO="Saints", NYG="Giants", NYJ="Jets", PHI="Eagles", PIT="Steelers", SEA="Seahawks",
            SF="49ers", TB="Buccaneers", TEN="Titans", WAS="Commanders")
SURE = 0.99            # a two-game rule must get the team in this often when met ...
NEVER = 0.005          # ... and no more often than this when not met
MIN_SEEN = 500         # finishes a flag must hold on, every time, before it is printed
MAX_FLAGS = 4          # lettered keys that fit under a grid
MAX_STEPS = 6          # more than this does not fit a timeline on one phone screen
Game = collections.namedtuple("Game", "game_id week home_team away_team gameday")   # plain, so worker processes can get it


class Season:
    def __init__(self, games_csv, season=2026, results=()):
        g = pd.read_csv(games_csv, low_memory=False)
        g = g[(g.season == season) & (g.game_type == "REG")].copy()
        for gid, winner in results:
            m = g.game_id == gid
            if not m.any() or winner not in (g[m].home_team.iloc[0], g[m].away_team.iloc[0]):
                raise SystemExit(f"--result {gid}={winner}: no such game or team")
            home = g[m].home_team.iloc[0] == winner
            g.loc[m, ["home_score", "away_score"]] = [24, 17] if home else [17, 24]
        done = g[g.home_score.notna() & g.away_score.notna()]
        left = g[~g.index.isin(done.index)].sort_values(["week", "gameday", "gametime"])
        self.games = [Game(x.game_id, int(x.week), x.home_team, x.away_team, str(x.gameday)) for x in left.itertuples()]
        self.done = done
        self.h = np.array([S.IX[x.home_team] for x in self.games], int)
        self.a = np.array([S.IX[x.away_team] for x in self.games], int)
        base = S.Standings.from_games(done.home_team.map(S.IX), done.away_team.map(S.IX), done.home_score, done.away_score)
        self.W0, self.T0, self.PF0 = base.W, base.T, base.PF

    def made(self, t, homewin, margin, total):
        W = self.W0.copy()
        np.add.at(W, (self.h[homewin], self.a[homewin]), 1)
        np.add.at(W, (self.a[~homewin], self.h[~homewin]), 1)

        def points():
            P = self.PF0.copy()
            hp = (total + np.where(homewin, margin, -margin)) / 2
            np.add.at(P, (self.h, self.a), hp)
            np.add.at(P, (self.a, self.h), total - hp)
            return P
        return t in S.conference_order(S.Standings(W, self.T0, points), S.CONF_ID[t], wildcards=3)[1]


def _chunk(args):
    season, t, fixed, n, seed = args
    rng = np.random.default_rng(seed)
    k = len(season.games)
    X = rng.random((n, k)) < .5
    for i, v in fixed.items():
        X[:, i] = v
    m = np.array([season.made(t, X[r], rng.integers(1, 28, k), rng.integers(30, 60, k)) for r in range(n)], bool)
    return X, m


def sample(pool, season, t, fixed, n, seed):
    parts = pool.map(_chunk, [(season, t, fixed, n // 8, seed * 100 + j) for j in range(8)])
    return np.vstack([x for x, _ in parts]), np.concatenate([m for _, m in parts])


def model_draws(games_csv, season, n=1_000_000, seed=5):
    """The house model's odds for every game left (ratings, home edge, rest, QB rule, season-long rating doubt), pregame."""
    allg = pd.read_csv(games_csv, low_memory=False)
    g = allg[(allg.season == 2026) & (allg.game_type == "REG")]
    done = g[g.home_score.notna() & g.away_score.notna()]
    left = g[~g.index.isin(done.index)].sort_values(["week", "gameday", "gametime"]).reset_index(drop=True)
    exp = dict(zip(left.game_id, S.expected_margins(allg, 2026, done, left, None)["m"]))
    rng = np.random.default_rng(seed)
    shock = rng.normal(0, S.RATING_SD, (n, 32))
    X = np.zeros((n, len(season.games)), bool)
    for k, x in enumerate(season.games):
        X[:, k] = rng.normal(exp[x.game_id] + shock[:, season.h[k]] - shock[:, season.a[k]], S.SD_MARGIN) > 0
    return X


def _made_chunk(args):
    season, t, X, seed = args
    rng = np.random.default_rng(seed)
    k = len(season.games)
    return np.array([season.made(t, row, rng.integers(1, 28, k), rng.integers(30, 60, k)) for row in X], bool)


def evaluate(pool, season, t, X, seed):
    """In or out for each given finish."""
    return np.concatenate(pool.map(_made_chunk, [(season, t, part, seed * 100 + j) for j, part in enumerate(np.array_split(X, 8))]))


def pct(x):
    return "0%" if x == 0 else "<1%" if x < .01 else ">99%" if .99 < x < 1 else f"{x:.0%}"


def _team_wins(season, X, team):
    """Games left that `team` wins, finish by finish."""
    n = np.zeros(len(X), np.int16)
    for i, x in enumerate(season.games):
        if team in (x.home_team, x.away_team):
            n += X[:, i] == (x.home_team == team)
    return n


def _won(season, X, i, team):
    return X[:, i] == (season.games[i].home_team == team)


def _share(a, mask, otherwise=0.0):
    return float(a[mask].mean()) if mask.any() else otherwise


def timeline(season, team, X, m, M, mm):
    """The one-way-in picture, or None when the team's ways in don't reduce to "these results, plus at most one pair"."""
    share = X[m].mean(0)
    must = {i: (x.home_team if share[i] == 1 else x.away_team) for i, x in enumerate(season.games) if share[i] in (0, 1)}
    if not must:
        return None
    base = np.ones(len(X), bool)
    for i, w in must.items():
        base &= _won(season, X, i, w)
    pair, allowed, sure = None, None, _share(m, base)
    if sure < SURE:
        best = None
        rest = [i for i in range(len(season.games)) if i not in must]
        for i, j in itertools.combinations(rest, 2):
            gi, gj = season.games[i], season.games[j]
            ok, good, inside = {}, 0, np.zeros(len(X), bool)
            for a in (gi.away_team, gi.home_team):
                ok[a] = []
                for b in (gj.away_team, gj.home_team):
                    cell = base & _won(season, X, i, a) & _won(season, X, j, b)
                    p = _share(m, cell, .5)
                    if p >= SURE:
                        ok[a].append(b)
                        inside |= cell
                        good += 1
                    elif p > NEVER:
                        break
                else:
                    continue
                break
            else:
                if 2 <= good <= 3 and all(ok.values()):
                    p = _share(m, inside)
                    if best is None or p > best[0]:
                        best = (p, i, j, ok)
        if best is None:
            return None
        sure, pair, allowed = best[0], (best[1], best[2]), best[3]
    n_steps = len(must) + (2 if pair else 0)
    if n_steps > MAX_STEPS:
        return None

    # odds: the model's, each step given the steps above it
    order = sorted(list(must) + list(pair or ()))
    groups = {a: np.ones(len(M), bool) for a in (allowed or {None: None})}
    steps = []
    for i in order:
        x = season.games[i]
        total = sum(int(g.sum()) for g in groups.values())
        if pair and i == pair[0]:
            odds = {}
            for a in list(groups):
                hit = _won(season, M, i, a)
                odds[a] = _share(hit, np.logical_or.reduce(list(groups.values())))
                groups[a] &= hit
            steps.append(dict(kind="either", game=i, odds=odds))
        elif pair and i == pair[1]:
            odds = {}
            for a in list(groups):
                hit = np.logical_or.reduce([_won(season, M, i, b) for b in allowed[a]])
                odds[a] = _share(hit, groups[a])
                groups[a] &= hit
            steps.append(dict(kind="then", game=i, first=pair[0], allowed=allowed, odds=odds))
        else:
            winner = must[i]
            hit = _won(season, M, i, winner)
            odds = sum(int((g & hit).sum()) for g in groups.values()) / max(total, 1)
            miss = sum(int((g & ~hit).sum()) for g in groups.values()) / len(M)   # the season ends right here
            for a in groups:
                groups[a] &= hit
            steps.append(dict(kind="must", game=i, winner=winner, loser=x.away_team if winner == x.home_team else x.home_team, odds=odds, miss=miss))
    alive = {}
    if pair:
        alive = {a: _share(mm, _won(season, M, pair[0], a)) for a in allowed}
    return dict(kind="timeline", steps=steps, sure=sure, alive=alive)


def _conditions(season, X, team):
    """(team, k) -> "that team wins at least k of its games left", for the other teams in the conference."""
    out = {}
    for other, i in S.IX.items():
        if other == team or S.CONF_ID[i] != S.CONF_ID[S.IX[team]]:
            continue
        n = sum(other in (x.home_team, x.away_team) for x in season.games)
        wins = _team_wins(season, X, other)
        for k in range(1, n + 1):
            out[(other, k)] = wins >= k
    return out


def _settlers(wins, u, m):
    """What settles an unsettled cell: up to two one-team results that always get them in, and up to two that never do.

    wins: {team: games-left wins, finish by finish}; u: the cell's coin-flip finishes. Returns [(IN|OUT, team, side, k)]."""
    total = int(u.sum())
    found = {"IN": [], "OUT": []}
    for other, w in wins.items():
        have = w[u]
        got = np.bincount(have, weights=m[u], minlength=int(w.max()) + 1)
        seen = np.bincount(have, minlength=len(got))
        for side in ("most", "least"):
            # widest first: "win at most k" for the largest k, "win at least k" for the smallest
            ks = range(len(seen) - 2, -1, -1) if side == "most" else range(1, len(seen))
            for verdict in found:
                for k in ks:
                    part = slice(0, k + 1) if side == "most" else slice(k, None)
                    n, ins = int(seen[part].sum()), float(got[part].sum())
                    if n >= max(MIN_SEEN, total // 10) and ins == (n if verdict == "IN" else 0):
                        found[verdict].append((n / total, other, side, k))
                        break
    out = []
    for verdict, hits in found.items():
        hits.sort(key=lambda h: -h[0])
        out += [(verdict, other, side, k) for _, other, side, k in hits[:2]]
    return tuple(out)


def grid(season, team, X, m, M, mm):
    """Rows: every way the team's own games can go. Columns: the two outside results that tell the most, merged if alike."""
    own = [i for i, x in enumerate(season.games) if team in (x.home_team, x.away_team)]
    F = _conditions(season, X, team)
    row_of = lambda Y: sum((_won(season, Y, i, team).astype(np.int16) << (len(own) - 1 - k)) for k, i in enumerate(own)) \
        if own else np.zeros(len(Y), np.int16)
    R = row_of(X)

    def doubt(a, b):   # entropy left in "do they get in" once the row and both conditions are known
        key = R.astype(np.int32) * 4 + F[a] * 2 + F[b]
        n = np.bincount(key, minlength=4 << len(own))
        p = np.bincount(key, weights=m, minlength=len(n)) / np.maximum(n, 1)
        q = np.clip(p, 1e-12, 1 - 1e-12)
        return float(-(n * (q * np.log2(q) + (1 - q) * np.log2(1 - q))).sum() / len(X))

    a, b = min((p for p in itertools.combinations(F, 2) if p[0][0] != p[1][0]), key=lambda p: doubt(*p))
    G = _conditions(season, M, team)
    RM = row_of(M)
    combos = [(True, True), (True, False), (False, True), (False, False)]
    rows = list(range((1 << len(own)) - 1, -1, -1))

    def cell(r, cs):
        u = (R == r) & np.logical_or.reduce([(F[a] == va) & (F[b] == vb) for va, vb in cs])
        v = (RM == r) & np.logical_or.reduce([(G[a] == va) & (G[b] == vb) for va, vb in cs])
        if not u.any():
            return ("none", None, int(v.sum()))
        share = float(m[u].mean())
        if share in (0, 1):
            return ("IN" if share else "OUT", share, int(v.sum()))
        return ("chance", _share(mm, v, share), int(v.sum()))

    def alike(x, y):
        return all(cx[0] == cy[0] and (cx[0] != "chance" or abs(cx[1] - cy[1]) <= .03)
                   for cx, cy in ((cell(r, x), cell(r, y)) for r in rows))

    columns = []
    for c in combos:
        for col in columns:
            if alike(col, [c]):
                col.append(c)
                break
        else:
            columns.append([c])
    table = []
    for r in rows:
        results = [bool(r >> (len(own) - 1 - k) & 1) for k in range(len(own))]
        boxes = [cell(r, col) for col in columns]
        table.append(dict(results=results, odds=float((RM == r).mean()), cells=[c[:2] for c in boxes],
                          joint=[c[2] / len(M) for c in boxes]))   # the whole box: own results and the outside ones
    table.sort(key=lambda row: -row["odds"])   # most likely finish on top (Eric, Dec 25 2026)
    wins = {o: _team_wins(season, X, o) for o, i in S.IX.items() if o != team and S.CONF_ID[i] == S.CONF_ID[S.IX[team]]}
    wins = {o: w for o, w in wins.items() if w.max() > 0}
    flags, weight = {}, collections.Counter()   # rule -> the cells it settles; most likely cells get the letters
    for row in table:
        r = int("".join("1" if w else "0" for w in row["results"]) or "0", 2)
        for c, ((verdict, _), col) in enumerate(zip(row["cells"], columns)):
            if verdict != "chance":
                continue
            u = (R == r) & np.logical_or.reduce([(F[a] == va) & (F[b] == vb) for va, vb in col])
            rules = _settlers(wins, u, m)
            if rules:
                rules = tuple(sorted(rules, key=lambda x: (x[0] != "IN", x[1], x[2], x[3])))
                flags.setdefault(rules, []).append((r, c))
                weight[rules] += row["odds"]
    keys = sorted(sorted(flags, key=lambda k: -weight[k])[:MAX_FLAGS], key=lambda k: min((-weight[k], x) for x in flags[k]))
    for row in table:
        r = int("".join("1" if w else "0" for w in row["results"]) or "0", 2)
        row["flags"] = [[n for n, rule in enumerate(keys) if (r, c) in flags[rule]] for c in range(len(columns))]
    likely = [float(np.logical_or.reduce([(G[a] == va) & (G[b] == vb) for va, vb in col]).mean()) for col in columns]
    return dict(kind="grid", own=own, conditions=(a, b), columns=columns, likely=likely, rows=table,
                flags=[dict(rule=rule, games={x[1]: sum(x[1] in (g.home_team, g.away_team) for g in season.games) for x in rule})
                       for rule in keys])


def counts(season, team, X, m, M):
    """The simple card (Eric, Dec 26 2026): only when the team's number of wins, with at most one rival's number of wins,
    settles in or out on every finish played. None when it doesn't, so the detailed card is drawn instead."""
    own = _team_wins(season, X, team)
    n = int(own.max())
    if not n:
        return None
    others = [o for o, i in S.IX.items() if o != team and S.CONF_ID[i] == S.CONF_ID[S.IX[team]]]
    for rival in [None] + others:
        theirs = _team_wins(season, X, rival) if rival else np.zeros(len(X), np.int16)
        k = int(theirs.max())
        if rival and not k:
            continue
        key = own.astype(np.int32) * (k + 1) + theirs
        seen = np.bincount(key, minlength=(n + 1) * (k + 1))
        got = np.bincount(key, weights=m, minlength=(n + 1) * (k + 1))
        if not ((seen == 0) | (seen >= MIN_SEEN)).all() or not ((got == 0) | (got == seen)).all():
            continue
        model_own = _team_wins(season, M, team)
        model_theirs = _team_wins(season, M, rival) if rival else np.zeros(len(M), np.int16)
        cells = {(i, j): ("IN" if got[i * (k + 1) + j] else "OUT", float(((model_own == i) & (model_theirs == j)).mean()))
                 for i in range(n + 1) for j in range(k + 1) if seen[i * (k + 1) + j]}
        if all(_rule(cells, i, k, rival) for i in range(n + 1)):
            return dict(kind="counts", rival=rival, left=n, rival_left=k, cells=cells,
                        own_odds=[float((model_own == i).mean()) for i in range(n + 1)],
                        rival_odds=[float((model_theirs == j).mean()) for j in range(k + 1)])
    return None


def _rule(cells, i, k, rival):
    """What `i` wins gets the team, in words; None if it can't be said in one line."""
    have = [j for j in range(k + 1) if (i, j) in cells]
    ins = [j for j in have if cells[i, j][0] == "IN"]
    if not ins:
        return "out"
    if ins == have:
        return "in, no matter what"
    who = f"the {_t(rival)}"
    if ins == have[:len(ins)]:   # they need the rival to lose
        hi = ins[-1]
        if hi == 0:
            return f"in only if {who} lose" + (" out" if k > 1 else "")
        if hi == k - 1:
            return f"in unless {who} win all {k}"
        return f"in only if {who} win {'1 or none' if hi == 1 else f'no more than {hi}'}"
    if ins == have[-len(ins):]:   # they need the rival to win
        lo = ins[0]
        if lo == k:
            return f"in only if {who} win" + (f" all {k}" if k > 1 else "")
        if lo == 1:
            return f"in unless {who} lose out"
        return f"in only if {who} win at least {lo}"
    return None


def records(season, team, M, mm):
    w = _team_wins(season, M, team)
    left = sum(team in (x.home_team, x.away_team) for x in season.games)
    won, lost, tied = _tally(season, team)
    rows = [dict(record=_record(won + k, lost + left - k, tied), odds=float((w == k).mean()), chance=_share(mm, w == k))
            for k in range(left, -1, -1) if (w == k).mean() >= .005]
    return dict(kind="records", rows=rows)


def _tally(season, team):
    """Wins, losses and ties so far."""
    d = season.done
    diff = np.r_[(d.home_score - d.away_score)[d.home_team == team], (d.away_score - d.home_score)[d.away_team == team]]
    return int((diff > 0).sum()), int((diff < 0).sum()), int((diff == 0).sum())


def _record(w, l, t):
    return f"{w}-{l}-{t}" if t else f"{w}-{l}"


def analyze(season, team, X, m, M, mm, fresh=None):
    """What to draw. X, m: coin-flip finishes and in/out; M, mm: the model's."""
    chance = float(mm.mean())
    if m.all() or not m.any():
        d = dict(kind="clinched" if m.all() else "out")
        chance = 1.0 if m.all() else 0.0
    else:
        few = len({x.week for x in season.games}) <= 3
        d = None
        if few:
            me = sys.modules[__name__]
            d = playoff_story.build(me, season, team, X, m, M, mm, fresh) or counts(season, team, X, m, M)
        d = d or timeline(season, team, X, m, M, mm)
        if d is None:
            d = grid(season, team, X, m, M, mm) if few else records(season, team, M, mm)
    return dict(d, team=team, chance=chance)


# ---- drawing ---------------------------------------------------------------------------------------------------------

def _b64(p):
    return base64.b64encode((ROOT.parent / p).read_bytes()).decode()


def _t(team):
    return f'<b style="color:{logo_ink.NFL[team][0]}">{NICK[team]}</b>'


_LOGOS = {}


def _logo(team, h):
    src = _LOGOS.setdefault(team, _b64(f"assets/logos/nfl_full/{team}.png"))
    return f'<span class="lg" style="width:{h}px;height:{h}px;background-image:url(data:image/png;base64,{src})"></span>'


def _day(x, today, short=False):
    if x.week >= 18:
        return "Week 18"
    try:
        d = datetime.date.fromisoformat(x.gameday)
    except ValueError:
        return f"Week {x.week}"
    date = f"{d:%b} {d.day}"
    return date if short else f"{'Tonight' if d == today else f'{d:%a}'}<br>{date}"


def _where(x, team):
    return f"at home vs the {_t(x.away_team)}" if x.home_team == team else f"at the {_t(x.home_team)}"


def _now(season, team):
    """"8-7 after losing 21-19 to the Bears"."""
    d = season.done[(season.done.home_team == team) | (season.done.away_team == team)].sort_values(["week", "gameday"])
    mine = np.where(d.home_team == team, d.home_score, d.away_score)
    theirs = np.where(d.home_team == team, d.away_score, d.home_score)
    record = _record(*_tally(season, team))
    if not len(d):
        return record
    last = d.iloc[-1]
    opp = last.away_team if last.home_team == team else last.home_team
    a, b = int(mine[-1]), int(theirs[-1])
    verb = f"beating the {_t(opp)} {a}-{b}" if a > b else f"losing {b}-{a} to the {_t(opp)}" if a < b else f"tying the {_t(opp)} {a}-{b}"
    return f"{record} after {verb}"


def _extremes(boxes):
    """{key: (class, odds)} for the likeliest and least likely of the outcomes drawn (Eric, Dec 25 2026)."""
    if len(boxes) < 2:
        return {}
    most, least = max(boxes, key=boxes.get), min(boxes, key=boxes.get)
    return {most: ("most", boxes[most]), least: ("least", boxes[least])}


def _mark(found, key):
    """The ring's class and its label for one outcome, or two empty strings."""
    if key not in found:
        return "", ""
    kind, p = found[key]
    said = pct(p) if p >= .01 else "under 0.1%" if p < .001 else f"{p:.1%}"
    return f" {kind}", f"<s>{kind.title()} likely {said}</s>"


def _timeline_html(d, season, today):
    team, games = d["team"], season.games
    out = [f'<div class=why>Other games count too: they change who the {_t(team)} are competing with, or who wins a tiebreaker.</div><div class=tl>']
    either = any(s["kind"] == "either" for s in d["steps"])
    # the ways this can end: out at one of the must games, or in
    ends = {n: s["miss"] for n, s in enumerate(d["steps"]) if s["kind"] == "must"}
    found = _extremes(dict(ends, end=d["chance"]))
    headed = False
    for n, s in enumerate(d["steps"]):
        x = games[s["game"]]
        day = f"<div class=d>{_day(x, today)}</div>"
        if s["kind"] != "either" and not headed:
            out.append(f'<div class=sec>{"Then all" if either and n else "All"} of these must happen</div>')
            headed = True
        if s["kind"] == "must":
            w, l = s["winner"], s["loser"]
            ring, label = _mark(found, n)
            out.append(f'<div class=r>{day}<div class=c>{_logo(w, 72)}<div class=x><b class=n>{_t(w)} must win</b><span>{_where(x, w)}</span></div>'
                       f'<b class=o>{pct(s["odds"])}</b></div><div class=ar></div><div class="ms{ring}">{label}<span>{_t(l)} win</span><i>MISS</i></div></div>')
        elif s["kind"] == "either":
            boxes = "".join(f'<div class="c a">{_logo(a, 64)}<div class=x><b class=n>{_t(a)} win</b></div><b class=o>{pct(p)}</b></div>'
                            for a, p in s["odds"].items())
            alive = " or ".join(dict.fromkeys(pct(p) for p in d["alive"].values()))
            out.append(f'<div class=r>{day}<div class=two>{boxes}</div></div><div class=nt>{_t(x.away_team)} at {_t(x.home_team)}. '
                       f'Either way, the {_t(team)} are still alive at {alive}.</div>')
        else:
            first = games[s["first"]]
            when = "tonight" if first.gameday == today.isoformat() else f"on {_day(first, today, True)}"
            boxes = ""
            for a, winners in s["allowed"].items():
                inner = (f'{_logo(winners[0], 50)}<b class=n>{_t(winners[0])} must win</b><b class=o>{pct(s["odds"][a])}</b>'
                         if len(winners) == 1 else '<b class=n>Either winner works</b>')
                boxes += f'<div class="c a2"><span>If the {_t(a)} won {when}</span><div>{inner}</div></div>'
                
            out.append(f'<div class=r>{day}<div class=two>{boxes}</div></div><div class=nt>{_t(x.away_team)} at {_t(x.home_team)}. '
                       f'Any other result: <b class=no>MISS</b></div>')
    ring, label = _mark(found, "end")
    out.append(f'<div class="end{ring}">{label}All of it happens: {NICK[team]} are IN</div></div>')
    note = "Each percent assumes the steps before it happened, so they multiply."
    if d["sure"] < 1:
        miss = 1 - d["sure"]
        note += f"<br>A deep tiebreaker can still knock them out, about 1 in {max(2, round(1 / miss)):,}."
    return f"the one way left into the playoffs", "".join(out), note


def _need(cond, yes):
    team, k = cond
    if yes:
        return f"{_t(team)} win at least {k}"
    return f"{_t(team)} win none" if k == 1 else f"{_t(team)} win fewer than {k}"


LETTERS = "ABCDEFGH"


def _phrase(side, k, n):
    """"lose all 3" / "win no more than 1" / "win at least 2" / "win any game", of n games left."""
    every = "both" if n == 2 else f"all {n}"
    if side == "most":
        if k == 0:
            return f"lose {every}" if n > 1 else "lose"
        return f"don't win {every}" if k == n - 1 else f"win no more than {k} of {n}"
    if k == n:
        return f"win {every}" if n > 1 else "win"
    return "win any game" if k == 1 else f"win at least {k} of {n}"


def _teams(f):
    """The other teams a flag needs help from, in the order its key line names them."""
    order = sorted(f["rule"], key=lambda x: x[0] != "IN")
    return list(dict.fromkeys(x[1] for x in order))


def _letters(flags):
    """A letter only for a flag that names more than one team (Eric, Dec 25 2026): one logo says it all otherwise."""
    many = [n for n, f in enumerate(flags) if len(_teams(f)) > 1]
    return {n: LETTERS[i] for i, n in enumerate(many)}


def _tag(n, flags):
    f = flags[n]
    kinds = {x[0] for x in f["rule"]}
    kind = kinds.pop() if len(kinds) == 1 else "BOTH"
    letter = _letters(flags).get(n)
    logos = "".join(_logo(o, 28 if letter else 32) for o in _teams(f)[:2])
    return f'<i class="tag {kind}">{logos}{f"<u>{letter}</u>" if letter else ""}</i>'


def _flag_line(n, flags):
    f = flags[n]
    said = []
    for verdict in ("IN", "OUT"):
        parts = ", or ".join(f"the {_t(o)} {_phrase(side, k, f['games'][o])}" for v, o, side, k in f["rule"] if v == verdict)
        if parts:
            said.append(f'<b class="w {verdict}">{verdict}</b> if {parts}')
    return f'<div class=fl>{_tag(n, flags)}<span>{". ".join(said)}</span></div>'


def _column_label(conds, combos):
    a, b = conds
    have = set(combos)
    if len(have) == 4:
        return "Whatever happens elsewhere"
    if have == {(True, True)} and a[1] == b[1]:
        return f"{_t(a[0])} and {_t(b[0])} each win at least {a[1]}"
    if len(have) == 3:
        (va, vb), = {(True, True), (True, False), (False, True), (False, False)} - have
        return f"{_need(a, not va)} or {_need(b, not vb)} (or both)"
    for k, c in enumerate((a, b)):
        vals = {x[k] for x in have}
        if len(have) == 2 and len(vals) == 1:
            return _need(c, vals.pop())
    return ", or ".join(f"{_need(a, va)} and {_need(b, vb)}" for va, vb in combos)


def _grid_html(d, season, today):
    team, own = d["team"], [season.games[i] for i in d["own"]]
    a, b = d["conditions"]
    used = [c for i, c in enumerate((a, b))   # does flipping this team's answer ever move a mix to another column?
            if any(tuple(not v if j == i else v for j, v in enumerate(x)) not in col for col in d["columns"] for x in col)] or [a, b]
    n, k = len(d["columns"]), len(own)
    wide = [any(len(_teams(d["flags"][i])) > 1 for r in d["rows"] for i in r["flags"][c]) for c in range(n)]
    small = sum(wide) > 1   # flags in more than one column: even columns, everything a size down
    tight = small or n == 4   # four headings need narrower result columns
    cols = (f"repeat({k},90px) 76px " + " ".join(f"minmax(0,{1.45 if w and not small else 1}fr)" for w in wide) if tight else
            f"repeat({k},100px) 90px " + " ".join(f"minmax(0,{1.45 if w else 1}fr)" for w in wide))
    head = "".join(f'<div class="h own">{_logo(o, 54)}<span>{"vs" if x.home_team == team else "at"} {_t(o)}</span><em>{_day(x, today, True)}</em></div>'
                   for x, o in ((x, x.away_team if x.home_team == team else x.home_team) for x in own))
    head += "<div class=h><span>How likely</span></div>"
    for col, p in zip(d["columns"], d["likely"]):
        logos = f"<div>{' '.join(_logo(c[0], 46) for c in used)}</div>" if len(col) < 4 else ""
        head += f'<div class=h>{logos}<span>{_column_label((a, b), col)}</span><em>{pct(p)} likely</em></div>'
    body = ""
    flags = d.get("flags", [])
    height = min(70, max(44, (590 - 44 * len(flags)) // len(d["rows"]) - 10))
    found = _extremes({(r, c): row["joint"][c] for r, row in enumerate(d["rows"])
                       for c, (v, _) in enumerate(row["cells"]) if v != "none"})
    for r, row in enumerate(d["rows"]):
        body += "".join(f'<div class="g {"W" if w else "L"}">{"W" if w else "L"}</div>' for w in row["results"])
        body += f'<div class=ro>{pct(row["odds"])}</div>'
        for c, ((v, p), marks) in enumerate(zip(row["cells"], row.get("flags") or [[]] * len(row["cells"]))):
            ring, label = _mark(found, (r, c))
            tags = "".join(_tag(i, flags) for i in marks)
            body += f'<div class="v {v}{ring}">{label}{pct(p) if v == "chance" else "-" if v == "none" else v}{tags}</div>'
    out = (f'<style>.g,.v,.ro{{height:{height}px}}</style><div class="gr{' small' if small else ''}{' four' if n == 4 else ''}" style="grid-template-columns:{cols}">'
           f'<div class=sp style="grid-column:1/{k + 1}">{_t(team)} results</div><div></div>'
           f'<div class=sp style="grid-column:{k + 2}/-1">{" and ".join(_t(c[0]) for c in used)}, games left</div>{head}{body}</div>'
           
           + (f'<div class=k>A percent is not settled yet. A logo shows which team can settle it.</div>'
              f'<div>{"".join(_flag_line(i, flags) for i in range(len(flags)))}</div>' if flags else
              f'<div class=k>A percent is the {_t(team)}\' chance when it is not settled: other games and tiebreakers still decide.</div>'
              if any(v == "chance" for r in d["rows"] for v, _ in r["cells"]) else ""))
    if any(v == "none" for r in d["rows"] for v, _ in r["cells"]):
        note = "A dash means that mix cannot happen."
    else:
        note = ""
    return "what each finish means for the playoffs", out, note


def _counts_html(d, season, today):
    team, rival, n, k = d["team"], d["rival"], d["left"], d["rival_left"]

    def schedule(t):
        return " &nbsp;·&nbsp; ".join(
            f'{"vs" if x.home_team == t else "at"} {_t(x.away_team if x.home_team == t else x.home_team)} <em>{_day(x, today, True)}</em>'
            for x in season.games if t in (x.home_team, x.away_team))

    games = f'<b>{n} game{"s" if n > 1 else ""} left:</b> {schedule(team)}' + (f'<br><b>{_t(rival)}:</b> {schedule(rival)}' if rival else "")
    merged = []   # neighbouring win counts that read the same share a line, best finish first
    for i in range(n, -1, -1):
        said = _rule(d["cells"], i, k, rival)
        if merged and merged[-1][1] == said:
            merged[-1][0].append(i)
        else:
            merged.append(([i], said))
    found = _extremes({c: p for c, (_, p) in d["cells"].items()})
    rules = ""
    for wins, said in merged:
        wins = sorted(wins)
        if n == 1:
            head = "Win" if wins == [1] else "Lose" if wins == [0] else "Win or lose"
        elif len(wins) == 1:
            head = f"Win {wins[0]}"
        else:
            head = f"Win {wins[0]} to {wins[-1]}" if len(wins) > 2 else f"Win {wins[0]} or {wins[1]}"
        ring, label = "", ""
        if not rival:   # no table to carry the rings, so the rules do
            mine = [key for key in found if key[0] in wins]
            if mine:
                ring, label = _mark(found, mine[0])
        rules += f'<div class="rule{ring}">{label}<b>{head}</b><span>{said}</span></div>'
    table = ""
    if rival:
        table = (f'<div class=side></div><div class=top style="grid-column:2/-1">{_logo(rival, 56)}<span>If the {_t(rival)} win</span></div>'
                 f'<div class=side>{_logo(team, 56)}<span>{_t(team)} win</span></div>')
        table += "".join(f'<div class=ch>{j}<em>{pct(d["rival_odds"][j])} likely</em></div>' for j in range(k, -1, -1))
        for i in range(n, -1, -1):
            table += f'<div class=rh><b>{i}</b><em>{pct(d["own_odds"][i])} likely</em></div>'
            for j in range(k, -1, -1):
                v = d["cells"].get((i, j), ("none", 0))[0]
                ring, label = _mark(found, (i, j))
                table += f'<div class="v {v}{ring}">{label}{"-" if v == "none" else v}</div>'
        table = f'<div class=gd style="grid-template-columns:230px repeat({k + 1},minmax(0,1fr))">{table}</div>'
    note = "A dash means that mix cannot happen." if rival and len(d["cells"]) < (n + 1) * (k + 1) else ""
    return "how they get in", f'<div class=sc>{games}</div><div class=rules>{rules}</div>{table}', note


def _records_html(d, season, today):
    team = d["team"]
    body = "".join(f'<div class=rc><b>{r["record"]}</b><span>{pct(r["odds"])}</span><b>{pct(min(r["chance"], .999) if r["chance"] else 0)}</b></div>' for r in d["rows"])
    height = min(84, max(40, 800 // max(len(d["rows"]), 1) - 8))
    out = (f'<style>.rc{{height:{height}px}}</style><div><div class="rc top"><span>Final record</span><span>How likely</span>'
           f'<span>Playoff chance</span></div>{body}</div><div class=k>The same record can end either way: other games and '
           f'tiebreakers decide.</div>')
    return "playoff odds by final record", out, "Records under 1 in 200 are left off."


CSS = """
*{box-sizing:border-box;margin:0;padding:0}body{width:1080px;background:#FBF8F1;font:400 30px/1.25 Lora;color:#1a1a1a}
#p{width:1080px;min-height:1350px;padding:40px 44px 32px;display:flex;flex-direction:column;justify-content:space-between;gap:12px}
b{font-weight:700}.lg{display:inline-block;background-size:contain;background-position:center;background-repeat:no-repeat;flex:none}
.hd{display:flex;align-items:center;gap:26px;border-bottom:3px solid #1a1a1a;padding-bottom:20px}.hd h1{font-size:50px;line-height:1.12}.hd p{font-size:30px;margin-top:8px;color:#444}
.big{margin-left:auto;text-align:center;flex:none;font-size:26px;line-height:1.1;color:#444}.big b{display:block;font-size:84px;line-height:1;color:#1a1a1a}
.ft{display:flex;align-items:flex-end;gap:24px;border-top:2px solid #d9d3c4;padding-top:14px;font-size:23px;color:#555;line-height:1.35}.ft b{margin-left:auto;white-space:nowrap;color:#1a1a1a}.ft svg{width:22px;height:21px;margin-right:4px}
.why{font-size:29px;color:#333}.tl{display:flex;flex-direction:column;gap:14px}
.r{display:flex;align-items:center}.d{width:124px;flex:none;font-weight:700;font-size:28px;line-height:1.15}
.c{flex:1;background:#fff;border:2px solid #d9d3c4;border-radius:14px;display:flex;align-items:center;gap:16px;padding:12px 18px;min-height:104px}
.x{flex:1}.x span{display:block;font-size:26px;color:#444}.n{font-size:33px;line-height:1.15;display:block}.o{font-size:44px}
.ar{width:28px;height:4px;background:#A32020;flex:none}
.ms{width:206px;flex:none;border:3px solid #A32020;border-radius:14px;text-align:center;padding:9px 4px;font-size:24px;line-height:1.2}.ms span{display:block}.ms i{font-style:normal;font-weight:700;font-size:32px;color:#A32020}
.two{flex:1;display:flex;gap:14px}.a{padding:12px 14px;gap:12px}.a .n{font-size:30px}.a .o{font-size:40px}
.a2{display:block;padding:12px 14px}.a2 span:first-child{font-size:26px;color:#444}.a2 div{display:flex;align-items:center;gap:9px;margin-top:2px}.a2 .n{font-size:28px;flex:1;white-space:nowrap}.a2 .o{font-size:38px}
.sec{background:#1a1a1a;color:#fff;font-weight:700;font-size:31px;text-align:center;border-radius:10px;padding:8px}
.nt{font-size:27px;color:#333;margin-left:124px}.no{color:#A32020}
.end{background:#1F6B3A;color:#fff;border-radius:14px;text-align:center;font-size:33px;font-weight:700;padding:12px}
.gr{display:grid;gap:10px}
.h{text-align:center;font-size:25px;line-height:1.15;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:5px}.h em{font-style:normal;font-size:24px;color:#555}
.g,.v,.ro{display:flex;align-items:center;justify-content:center;border-radius:10px;font-weight:700}
.g{font-size:38px;background:#fff;border:2px solid #d9d3c4}.g.L{color:#8a8478;background:#F1ECDF}
.ro{font-size:32px;font-weight:400}.v{font-size:38px}.IN{background:#1F6B3A;color:#fff}.OUT{border:3px solid #A32020;color:#A32020;background:#fff}
.chance{background:#F6DD9B;border:3px dashed #8A6410;font-size:36px;gap:6px}
.tag{display:inline-flex;align-items:center;justify-content:center;gap:3px;height:38px;min-width:38px;padding:0 4px;border:3px solid;border-radius:19px;background:#fff;font-style:normal;flex:none}
.tag u{text-decoration:none;font-weight:700;font-size:21px;line-height:1;padding:0 3px;color:#1a1a1a}
.tag.IN{background:#fff;border-color:#1F6B3A}.tag.OUT{background:#fff;border:3px solid #A32020}.tag.BOTH{border-color:#1a1a1a}
.gr{column-gap:8px}
.h.own{font-size:21px}.four .h{font-size:21px}.four .h.own{font-size:18px}.four .h em{font-size:21px}
.small .chance{font-size:31px;gap:3px;border-width:2px}.small .h{font-size:23px}.small .h.own{font-size:18px}.small .h em{font-size:21px}
.small .tag{gap:1px;padding:0 1px;height:34px;min-width:34px;border-width:2px}.small .tag .lg{width:23px!important;height:23px!important}.small .tag u{font-size:18px;padding:0 2px}
.fl{display:flex;align-items:center;gap:12px;font-size:27px;margin-top:5px}.w{font-weight:700}.w.IN{background:none;color:#1F6B3A}.w.OUT{background:none;border:0;color:#A32020}
.sp{text-align:center;font-weight:700;font-size:29px;border-bottom:2px solid #1a1a1a}.k{font-size:28px;color:#333}
.rc{display:grid;grid-template-columns:1fr 1fr 1fr;align-items:center;text-align:center;background:#fff;border:2px solid #d9d3c4;border-radius:12px;margin-top:8px;font-size:38px}
.rc.top{background:none;border:0;border-bottom:2px solid #1a1a1a;border-radius:0;font-size:28px;font-weight:700;height:auto;padding-bottom:8px}
.most,.least{position:relative;outline:6px solid #1a1a1a;outline-offset:1px;padding-top:13px}.end.most,.end.least{padding-top:16px}.ms.most,.ms.least{padding-top:14px;padding-bottom:4px}.v.most,.v.least{font-size:30px}.four .chance{font-size:32px;gap:3px}.least{outline-color:#5B3A9E}
s{position:absolute;top:-11px;left:50%;transform:translateX(-50%);white-space:nowrap;text-decoration:none;font-size:17px;font-weight:700;line-height:1;padding:4px 9px;border-radius:11px;background:#1a1a1a;color:#fff;z-index:2}
.least s{background:#5B3A9E}
.done{font-size:64px;font-weight:700;text-align:center}
.sc{font-size:26px;text-align:center;line-height:1.5}.sc em{font-style:normal;color:#666}
.rules{display:flex;flex-direction:column;gap:10px}.rule{display:flex;align-items:center;gap:22px;background:#fff;border:2px solid #d9d3c4;border-radius:14px;padding:11px 24px;font-size:34px}.rule>b{font-size:38px;width:230px;flex:none}
.gd{display:grid;gap:12px}.top{display:flex;justify-content:center;align-items:center;gap:14px;font-size:32px;border-bottom:2px solid #1a1a1a;padding-bottom:6px}
.side{display:flex;flex-direction:column;align-items:center;justify-content:flex-end;font-size:28px;gap:4px}.ch,.rh{display:flex;flex-direction:column;align-items:center;justify-content:center;font-weight:700;font-size:44px;line-height:1.1}.ch em,.rh em{font-style:normal;font-weight:400;font-size:22px;color:#555}
.gd .v{height:88px;font-size:42px}.counts h1{font-size:46px}
"""


def page(d, season, today=None, scale=1):
    """The whole picture as HTML."""
    team = d["team"]
    today = today or datetime.datetime.now(ZoneInfo("America/New_York")).date()
    if d["kind"] in ("clinched", "out"):
        title = "in the playoffs" if d["kind"] == "clinched" else "out of the playoffs"
        body = f'<div class=done>The {_t(team)} are {title}.</div>'
        note = ""
    elif d["kind"] == "story":
        title, body, note = playoff_story.html(sys.modules[__name__], d, season)
    else:
        title, body, note = dict(timeline=_timeline_html, grid=_grid_html, records=_records_html,
                                 counts=_counts_html)[d["kind"]](d, season, today)
    font = f"@font-face{{font-family:Lora;font-weight:400 700;src:url(data:font/woff2;base64,{_b64('assets/fonts/lora-latin-wght-normal.woff2')})}}"
    # one line under one rule: the note on the left, the handle on the right (Eric, Dec 25 2026)
    odds = "Our model's odds. Ties not included." + (" A ring shows that exact box's odds." if d["kind"] in ("grid", "counts") else "")
    foot = f'<span>{" ".join(x for x in (note.replace("<br>", " "), odds) if x)}</span><b>{XICON}{BSKY}&nbsp;FinePrintSports</b>'
    story = d["kind"] == "story"
    css = CSS + (playoff_story.CSS + f":root{{--s:{scale}}}" if story else "")
    name = ' style="font-size:42px"' if story else ""
    return (f'<!doctype html><meta charset=utf-8><style>{font}{css}</style><div id=p class={d["kind"]}><div class=hd>{_logo(team, 110 if story else 120)}<div>'
            f'<h1{name}>{_t(team)}: {title}</h1><p>{_now(season, team)}</p></div><div class=big><b>{pct(d["chance"])}</b>playoff<br>chance</div></div>'
            f'{body}<div class=ft>{foot}</div></div>')


def draw(d, season, outdir):
    from playwright.sync_api import sync_playwright
    outdir.mkdir(parents=True, exist_ok=True)
    f = outdir / f"{d['team'].lower()}-{d['kind']}.png"
    with sync_playwright() as p:
        chrome = pathlib.Path("/opt/pw-browsers/chromium")
        b = p.chromium.launch(**({"executable_path": str(chrome)} if chrome.exists() else {}))
        pg = b.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=2)
        for scale in (1, .92, .85, .78, .72, .66) if d["kind"] == "story" else (1,):   # a long story sets smaller
            pg.set_content(page(d, season, scale=scale))
            pg.evaluate("document.fonts.ready")
            height = pg.evaluate("document.documentElement.scrollHeight")
            if height <= 1350:
                break
        if height > 1350:   # long keys under wide headings: the column logos go first, the names stay
            pg.add_style_tag(content=".h>div{display:none}")
            height = pg.evaluate("document.documentElement.scrollHeight")
        if height > 1350:
            print(f"warning: the picture is {height}px tall, over one phone screen", file=sys.stderr)
        pg.screenshot(path=str(f), full_page=True)
        b.close()
    return f


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("team", help="abbreviation, e.g. GB")
    ap.add_argument("--games", default=str(ROOT / "raw/games.csv"))
    ap.add_argument("--result", action="append", default=[], metavar="GAME_ID=WINNER")
    ap.add_argument("--out", default=str(ROOT.parent / "out/playoff_paths"))
    ap.add_argument("--samples", type=int, default=480_000, help="coin-flip finishes behind must / IN / OUT")
    ap.add_argument("--model-samples", type=int, default=400_000, help="model finishes behind every percent")
    a = ap.parse_args(argv)
    team = a.team.upper()
    if team not in S.IX:
        ap.error(f"unknown team {a.team}")
    season = Season(a.games, results=[r.split("=") for r in a.result])
    t = S.IX[team]
    M = model_draws(a.games, season, n=a.model_samples)   # ratings come from the games file
    with Pool() as pool:
        X, m = sample(pool, season, t, {}, a.samples, 1)
        mm = evaluate(pool, season, t, M, 2)
        fresh = sample(pool, season, t, {}, a.samples, 99)   # finishes the story's lines were not found on
    d = analyze(season, team, X, m, M, mm, fresh)
    print(d["kind"], f"playoff chance {pct(d['chance'])}")
    print(draw(d, season, pathlib.Path(a.out)))


if __name__ == "__main__":
    main()
