"""Playoff path trees for any NFL team: every branch ends in CLINCH or MISS (Eric, Dec 25 2026).

    python nfl/playoff_paths.py GB                                  # one image per result of the team's next game
    python nfl/playoff_paths.py GB --result 2026_16_LA_SEA=SEA      # a result the games file doesn't have yet

How it works. Plays out the remaining schedule hundreds of thousands of times with every game a coin flip (this maps
what is possible; it is not a forecast), seeds each finish with the tiebreakers in nfl/sim.py, then grows a yes/no tree
on the games that decide the team's fate. A branch is CLINCH only if the team got in every time it was tried, MISS only
if it never did. CLINCH* got in at least 99 times in 100. A branch the tree cannot settle within its size limit says so
and gives the share of finishes that get in: never read that as a clinch. Ties are not drawn. Nothing here posts.
"""
import argparse, base64, collections, html, math, pathlib, sys
from multiprocessing import Pool
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT.parent)]
import sim as S  # noqa: E402
import logo_ink  # noqa: E402

NICK = dict(ARI="Cardinals", ATL="Falcons", BAL="Ravens", BUF="Bills", CAR="Panthers", CHI="Bears", CIN="Bengals",
            CLE="Browns", DAL="Cowboys", DEN="Broncos", DET="Lions", GB="Packers", HOU="Texans", IND="Colts",
            JAX="Jaguars", KC="Chiefs", LA="Rams", LAC="Chargers", LV="Raiders", MIA="Dolphins", MIN="Vikings",
            NE="Patriots", NO="Saints", NYG="Giants", NYJ="Jets", PHI="Eagles", PIT="Steelers", SEA="Seahawks",
            SF="49ers", TB="Buccaneers", TEN="Titans", WAS="Commanders")
CLINCH_AT = 0.99       # below 1.0 and at least this: CLINCH* (a deep tiebreaker can still knock them out)
MIN_ROWS = 300         # a branch is split further only while at least this many finishes are in it
Game = collections.namedtuple("Game", "game_id week home_team away_team")   # plain, so worker processes can get it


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
        self.games = [Game(x.game_id, int(x.week), x.home_team, x.away_team) for x in left.itertuples()]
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


def _entropy(p):
    return 0.0 if p <= 0 or p >= 1 else -(p * math.log2(p) + (1 - p) * math.log2(1 - p))


def features(season, t):
    """Yes/no questions a branch can ask: who wins a game, and whether a team wins at least k of its games left."""
    out = []
    for i, x in enumerate(season.games):
        conf = S.CONF_ID[S.IX[x.home_team]] == S.CONF_ID[t]
        fan = x.home_team if conf or S.CONF_ID[S.IX[x.away_team]] != S.CONF_ID[t] else x.away_team
        other = x.away_team if fan == x.home_team else x.home_team
        out.append(("game", f"{NICK[fan]} and {NICK[other]} play (Week {x.week})", [i], [fan == x.home_team], 1,
                    f"{NICK[fan]} beat the {NICK[other]}", f"{NICK[other]} beat the {NICK[fan]}"))
    for team, i in S.IX.items():
        if S.CONF_ID[i] != S.CONF_ID[t] or i == t:
            continue
        idx = [j for j, x in enumerate(season.games) if team in (x.home_team, x.away_team)]
        wins_if = [season.games[j].home_team == team for j in idx]
        for k in range(1, len(idx) + 1):
            if len(idx) < 2:
                break
            n, name = len(idx), NICK[team]
            against = ", ".join(NICK[x.away_team if x.home_team == team else x.home_team] for x in (season.games[j] for j in idx))
            yes = f"{name} win all {n}" if k == n else f"{name} win {k} or more of {n}"
            no = f"{name} lose all {n}" if k == 1 else f"{name} win {k - 1} or fewer of {n}"
            out.append(("count", f"{name} have {n} left: {against}", idx, wins_if, k, yes, no))
    return out


def answers(f, X):
    idx, wins_if, k = f[2:5]
    return (X[:, idx] == np.array(wins_if)).sum(1) >= k


def grow(F, X, m, max_leaves):
    """Best-first: keep splitting the most mixed, most common branch until all are settled or the tree is full."""
    A = np.stack([answers(f, X) for f in F], 1)
    root = dict(rows=np.arange(len(m)), depth=0)
    leaves = [root]
    cache = {}

    def best(node):
        r = node["rows"]
        p = m[r].mean()
        if p >= CLINCH_AT or p == 0 or len(r) < MIN_ROWS:
            return None
        a, y = A[r], m[r]
        n1 = a.sum(0)
        n0 = len(r) - n1
        p1 = (a & y[:, None]).sum(0) / np.maximum(n1, 1)
        p0 = (y.sum() - (a & y[:, None]).sum(0)) / np.maximum(n0, 1)
        ent = lambda q: -(np.clip(q, 1e-12, 1) * np.log2(np.clip(q, 1e-12, 1)) +
                          np.clip(1 - q, 1e-12, 1) * np.log2(np.clip(1 - q, 1e-12, 1)))
        gain = _entropy(p) - (n1 * ent(p1) + n0 * ent(p0)) / len(r)
        gain[(n1 == 0) | (n0 == 0)] = -1
        j = int(gain.argmax())
        return (j, float(gain[j]) * len(r)) if gain[j] > 1e-6 else None

    while len(leaves) < max_leaves:
        cands = []
        for node in leaves:
            key = id(node)
            if key not in cache:
                cache[key] = best(node)
            if cache[key]:
                cands.append((cache[key][1], -node["depth"], key, node))
        if not cands:
            break
        _, _, key, node = max(cands, key=lambda c: c[:2])
        j = cache[key][0]
        r = node["rows"]
        node["j"], node["q"] = j, F[j][1]
        node["yes"] = dict(rows=r[A[r, j]], depth=node["depth"] + 1)
        node["no"] = dict(rows=r[~A[r, j]], depth=node["depth"] + 1)
        leaves.remove(node)
        leaves += [node["yes"], node["no"]]
    def keep(node):
        node["first"] = m[node["rows"]]
        if "q" in node:
            keep(node["yes"])
            keep(node["no"])
    keep(root)
    return root


def verdict(p):
    return "CLINCH" if p == 1 else "CLINCH*" if p >= CLINCH_AT else "MISS" if p == 0 else None


def recheck(node, F, X, m, rows):
    """Run a second, unseen batch of finishes down the grown tree; each branch is judged on both batches together."""
    node["seen"] = np.r_[m[rows], node.get("first")]
    if "q" in node:
        yes = answers(F[node["j"]], X[rows])
        recheck(node["yes"], F, X, m, rows[yes])
        recheck(node["no"], F, X, m, rows[~yes])


def prune(node, F):
    """Tree -> (question, yes, no) or a verdict string / mixed share; twin branches collapse."""
    if "q" not in node:
        p = float(node["seen"].mean()) if len(node["seen"]) else 0.0
        v = verdict(p)
        return v if v else p
    y, n = prune(node["yes"], F), prune(node["no"], F)
    if isinstance(y, str) and y == n:
        return y
    return (F[node["j"]], y, n)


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


def value(tree, X):
    """Chance of getting in from this point, finish by finish: 1 for CLINCH, 0 for MISS, the share where unsettled."""
    if not isinstance(tree, tuple):
        v = tree if not isinstance(tree, str) else 0.0 if tree == "MISS" else 1.0
        return np.full(len(X), v, np.float32)
    f, y, n = tree
    return np.where(answers(f, X), value(y, X), value(n, X))


def pct(x):
    return "<1%" if 0 < x < .01 else ">99%" if .99 < x < 1 else f"{x:.0%}"


def paths(season, t, pool, n=240_000, max_leaves=24, seed=1):
    """[(headline, tree)] per own remaining record, grouped under the next game's result when the team has one."""
    own = [i for i, x in enumerate(season.games) if S.TEAMS[t] in (x.home_team, x.away_team)]
    F = features(season, t)
    win_is = {i: season.games[i].home_team == S.TEAMS[t] for i in own}

    def opp(i):
        x = season.games[i]
        return NICK[x.away_team if x.home_team == S.TEAMS[t] else x.home_team]

    def one(fixed_results, step):
        """Trees for every result of the team's own games still open after fixed_results."""
        rest = [i for i in own if i not in fixed_results]
        branches = []
        for code in range(2 ** len(rest) - 1, -1, -1):
            won = {i: bool(code >> (len(rest) - 1 - k) & 1) for k, i in enumerate(rest)}
            fixed = {i: (w == win_is[i]) for i, w in {**fixed_results, **won}.items()}
            X, m = sample(pool, season, t, fixed, max(n // 2 ** len(rest), 24_000), seed * 37 + step * 16 + code)
            label = " and ".join(f"{'beat' if w else 'lose to'} the {opp(i)}" for i, w in won.items())
            label = f"{NICK[S.TEAMS[t]]} {label}" if label else "No games left"
            tree = grow(F, X, m, max_leaves)
            X2, m2 = sample(pool, season, t, fixed, len(m), seed * 37 + step * 16 + code + 5000)
            recheck(tree, F, X2, m2, np.arange(len(m2)))
            branches.append((label, prune(tree, F), {i: fixed[i] for i in rest}))
        return branches

    if len(own) < 2:
        return [(None, one({}, 0))]
    nxt = own[0]
    return [(f"If the {NICK[S.TEAMS[t]]} {'win' if w else 'lose'} against the {opp(nxt)}", one({nxt: w}, int(w) + 1))
            for w in (True, False)]


# ---- drawing ---------------------------------------------------------------------------------------------------------

def _b64(p):
    return base64.b64encode((ROOT.parent / p).read_bytes()).decode()


def _ink(text):
    out = html.escape(text, quote=False)
    for team, name in NICK.items():
        out = out.replace(name, f'<b style="color:{logo_ink.NFL[team][0]}">{name}</b>')
    return out


def _end(v):
    if isinstance(v, str):
        return f'<span class="end {"miss" if v == "MISS" else "in"}">{v}</span>'
    return f'<span class="end open">In {v:.0%}<small>tiebreakers</small></span>'


def _node(label, tree, X, share):
    """X: the model's finishes that reach the line above; share: which of them take this answer."""
    here = X[share]
    odds = f"{pct(share.mean())} chance"
    if not isinstance(tree, tuple):
        return (f'<li><div class="row"><div class="box">{_ink(label)}<div class="odds">{odds}</div></div>'
                f'{_end(tree)}</div></li>')
    f, y, n = tree
    if len(here):
        odds += f" <i>· then they get in {pct(float(value(tree, here).mean()))} of the time</i>"
    a = answers(f, here)
    return (f'<li><div class="row"><div class="box">{_ink(label)}<div class="odds">{odds}</div></div></div>'
            f'<div class="q">{_ink(f[1])}</div><ul>{_node(f[5], y, here, a)}{_node(f[6], n, here, ~a)}</ul></li>')


CSS = """
*{box-sizing:border-box;margin:0;padding:0;font-family:Lora}
body{width:1080px;background:#FBF8F1;color:#1a1a1a;padding:52px 46px 40px}
header{display:flex;align-items:center;gap:26px;border-bottom:3px solid #1a1a1a;padding-bottom:24px;margin-bottom:12px}
h1{font-size:48px;line-height:1.15}.dek{font-size:29px;color:#4a4a4a;margin-top:6px}
.q{font-size:29px;color:#4a4a4a;margin:12px 0 0}
ul{list-style:none}li{position:relative;padding:12px 0 0 38px}
li:before{content:"";position:absolute;left:8px;top:0;bottom:0;border-left:4px solid #9a958a}
li:last-child:before{bottom:auto;height:44px}
li:after{content:"";position:absolute;left:8px;top:42px;width:24px;border-top:4px solid #9a958a}
.row{display:flex;align-items:center;gap:16px}
.box{flex:1;background:#fff;border:2px solid #d9d3c4;border-radius:14px;padding:11px 18px;font-size:30px;line-height:1.25;min-height:62px}
.end{font-size:31px;font-weight:700;border-radius:14px;width:184px;text-align:center;padding:13px 0;flex:none}
.odds{font-size:25px;margin-top:4px}.odds i{font-style:normal;color:#57534a}
.end small{display:block;font-size:19px;font-weight:400}
.in{background:#1F6B3A;color:#fff}.miss{background:#fff;color:#A12622;border:4px solid #A12622;padding:9px 0}
.open{background:#EEE8DA}
footer{margin-top:30px;border-top:2px solid #d9d3c4;padding-top:16px;font-size:23px;color:#57534a}
"""


def _leaves(tree):
    return _leaves(tree[1]) + _leaves(tree[2]) if isinstance(tree, tuple) else 1


def draw(team, groups, outdir, season, M):
    from playwright.sync_api import sync_playwright
    font = f"@font-face{{font-family:Lora;font-weight:400 700;src:url(data:font/woff2;base64,{_b64('assets/fonts/lora-latin-wght-normal.woff2')})}}"
    logo = f'<img src="data:image/png;base64,{_b64(f"assets/logos/nfl_full/{team}.png")}" style="height:104px;max-width:160px;object-fit:contain">'
    outdir.mkdir(parents=True, exist_ok=True)
    files = []
    with sync_playwright() as p:
        chrome = pathlib.Path("/opt/pw-browsers/chromium")
        b = p.chromium.launch(**({"executable_path": str(chrome)} if chrome.exists() else {}))
        pg = b.new_page(viewport={"width": 1080, "height": 800}, device_scale_factor=2)
        pages = []
        for title, branches in groups:   # a tall tree is unreadable on a phone: one image per own-record line
            chunk, size = [], 0
            for x in branches:   # neighbors share an image until it holds more than 14 endings
                n = _leaves(x[1])
                if chunk and size + n > 14:
                    pages.append((title, chunk, branches))
                    chunk, size = [], 0
                chunk.append(x)
                size += n
            pages.append((title, chunk, branches))
        for k, (title, branches, group) in enumerate(pages, 1):
            title = title or f"{NICK[team]} playoff paths"
            why = f"Why other games count: they change who the {NICK[team]} are competing with for a playoff spot, or who wins a tiebreaker."
            own = [i for i, x in enumerate(season.games) if team in (x.home_team, x.away_team)]
            start = np.ones(len(M), bool)
            if title and title.startswith("If the"):
                start = M[:, own[0]] == ((season.games[own[0]].home_team == team) == (" win " in title))
            G = M[start]
            body, overall = "", np.zeros(len(G), np.float32)
            for label, tree, fixed in group:
                mine = np.ones(len(G), bool)
                for i, v in fixed.items():
                    mine &= G[:, i] == v
                if any(label == x[0] for x in branches):
                    body += _node(label, tree, G, mine)
                overall[mine] = value(tree, G[mine])
            chance = pct(float(overall.mean()))
            notes = ["Odds are our model's, before the next game. Each chance assumes the lines above it happened.", "Ties are not drawn."]
            if "CLINCH*" in body:
                notes.insert(0, "*A deep tiebreaker can still knock them out, under 1 in 100.")
            pg.set_content(f'<!doctype html><meta charset="utf-8"><style>{font}{CSS}</style><body><header>{logo}<div><h1>{_ink(title)}</h1>'
                           f'<div class="dek">Playoff chance: {chance}. Every way their games can go.</div></div></header>'
                           f'<div class="q">{_ink(why)}</div><ul>{body}</ul>'
                           f'<footer>{"<br>".join(notes)}<br>The Fine Print · fineprintsports.com</footer></body>')
            pg.evaluate("document.fonts.ready")
            f = outdir / f"{team.lower()}-{k}.png"
            pg.screenshot(path=str(f), full_page=True)
            files.append(f)
        b.close()
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("team", help="abbreviation, e.g. GB")
    ap.add_argument("--games", default=str(ROOT / "raw/games.csv"))
    ap.add_argument("--result", action="append", default=[], metavar="GAME_ID=WINNER")
    ap.add_argument("--out", default=str(ROOT.parent / "out/playoff_paths"))
    ap.add_argument("--samples", type=int, default=240_000)
    ap.add_argument("--leaves", type=int, default=24, help="largest tree per own-record branch")
    a = ap.parse_args(argv)
    team = a.team.upper()
    if team not in S.IX:
        ap.error(f"unknown team {a.team}")
    season = Season(a.games, results=[r.split("=") for r in a.result])
    with Pool() as pool:
        groups = paths(season, S.IX[team], pool, n=a.samples, max_leaves=a.leaves)
    M = model_draws(a.games, season)   # ratings come from the games file, so --result games don't move them
    for f in draw(team, groups, pathlib.Path(a.out), season, M):
        print(f)


if __name__ == "__main__":
    main()
