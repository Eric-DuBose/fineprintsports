"""NHL season simulation (nhl/game/season_sim.py) and its browser copy (site/public/app/nhl-sim.js).

    OMP_NUM_THREADS=1 python3 -m pytest -q tests/test_nhl_season_sim.py

Synthetic leagues, so nothing here needs the play-by-play files: the top team's Cup chance stays in a sane band for a
league shaped like the past seasons, an even league gives every team about the same chance, the playoff scale moves
Cup odds the right way, series math is symmetric, and the Python and JavaScript simulations agree within 1.5 points.
The playoff results file is checked against the standings in the game files when those are on disk.
"""
import json, pathlib, shutil, subprocess, sys

import numpy as np
import pandas as pd
import pytest
from scipy.special import expit

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nhl/game"))
import season_sim as SS  # noqa: E402

ENDS = dict(ot_a=-1.19149, ot_b=-4.04375, q_c=0.05437, q_d=0.35199, so=0.32818,
            margin=[0.22955, 0.24834, 0.30582, 0.13817, 0.04827, 0.01861, 0.00921, 0.00203])
HOME = 0.112


def league(strength, games_left=30, gp=40, seed=1):
    """A synthetic morning: every team has played gp games at a points pace that follows its strength and has
    games_left games left against random opponents, each with the win chance logistic(home + s_h - s_a)."""
    rng = np.random.default_rng(seed)
    s = np.asarray(strength, float); s = s - s.mean()
    n = len(SS.TEAMS)
    rows, cnt, gid = [], np.zeros(n, int), 1
    day = pd.Timestamp("2027-01-01")
    while cnt.min() < games_left:
        order = rng.permutation(n)
        for a, b in zip(order[::2], order[1::2]):
            if cnt[a] >= games_left or cnt[b] >= games_left: continue
            h, aw = (a, b) if rng.random() < .5 else (b, a)
            rows.append(dict(gid=gid, day=day, H=SS.TEAMS[h], A=SS.TEAMS[aw], p=float(expit(HOME + s[h] - s[aw]))))
            cnt[h] += 1; cnt[aw] += 1; gid += 1
        day += pd.Timedelta(days=1)
    w = np.round(gp * expit(1.2 * s)).astype(float)
    otl = np.full(n, 5.0)
    table = dict(gp=np.full(n, float(gp)), pts=2 * w + otl, rw=np.round(w * .75), row=np.round(w * .9), w=w, gd=np.round(60 * s),
                 otl=otl, l=gp - w - otl, gf=np.full(n, 120.0), ga=np.full(n, 120.0))
    return dict(rest=pd.DataFrame(rows), table=table, h2h=np.zeros((n, n)), strength=s, home=HOME, ends=ENDS)


def typical():
    """Spread like the past seasons' Dec 23 strengths: middle half from about -0.15 to 0.25, the three best near 0.50,
    0.55 and 0.68 (2022-23 to 2025-26 ranged 0.56 to 0.70 for the best team)."""
    from scipy.stats import norm
    s = norm.ppf((np.arange(len(SS.TEAMS)) + 0.5) / len(SS.TEAMS)) * 0.30 + 0.05
    s[-3:] = [0.50, 0.55, 0.68]
    return s


def cup(I, n=6000, **kw):
    o = SS.simulate(I, n, SS.SEED, **kw)
    return (o["rounds"] >= 4).mean(0), o


def test_top_team_cup_in_sane_band():
    """The Presidents' Trophy winner won the Cup in 2 of 20 seasons, 2005-06 to 2024-25 (10%, 95% interval 3-30%); on
    the backtest mornings the model's Cup favorite averaged about 18% and never passed 25%
    (docs/whitepapers/review/nhl-season-sim-backtest.md). A league shaped like those seasons must give its best team
    10-30%, and nobody else more than the best team."""
    I = league(typical())
    c, _ = cup(I)
    top = int(np.argmax(I["strength"]))
    assert 0.10 <= c[top] <= 0.30, c[top]
    assert c.argmax() == top
    assert abs(c.sum() - 1) < 1e-9


def test_even_league_no_favorite():
    I = league(np.zeros(len(SS.TEAMS)))
    c, o = cup(I)
    assert c.max() < 0.07 and c.min() > 0.005, (c.min(), c.max())
    assert abs((o["seed"] > 0).mean(0).sum() - 16) < 1e-9


def test_playoff_scale_moves_cup_odds():
    I = league(typical())
    top = int(np.argmax(I["strength"]))
    c1, o = cup(I, po_scale=1.0); c5, _ = cup(I, po_scale=0.5); c0, _ = cup(I, po_scale=0.0)
    assert c1[top] > c5[top] > c0[top]
    made = (o["seed"][:, top] > 0).mean()
    assert abs(c0[top] - made / 16) < 0.012     # coin-flip series: 1/16 of the times the team makes it


def test_series_math():
    assert SS.series_win(np.array(.5), np.array(.5)) == pytest.approx(.5)
    # constant chance q: P(win 4 before losing 4) = sum_k C(3+k, k) q^4 (1-q)^k
    from math import comb
    for q in (.55, .62, .7):
        exact = sum(comb(3 + k, k) * q ** 4 * (1 - q) ** k for k in range(4))
        assert SS.series_win(np.array(q), np.array(q)) == pytest.approx(exact)
    for ds in (0.2, 0.6, 0.9):
        # no home ice: the two sides' chances add to one
        assert SS.series_prob(ds, 0.0) + SS.series_prob(-ds, 0.0) == pytest.approx(1.0, abs=1e-9)
        assert SS.series_prob(ds, 0.1, po_scale=0.5) < SS.series_prob(ds, 0.1)
    assert SS.series_prob(0.0, 0.1) > 0.5


def test_placeholders_only_after_a_teams_last_game():
    G = pd.DataFrame(dict(gid=[1, 2, 3], season=[20262027] * 3, day=pd.to_datetime(["2027-04-10", "2027-04-11", "2027-04-12"]),
                          t=pd.to_datetime(["2027-04-10T23:00Z", "2027-04-11T23:00Z", "2027-04-12T23:00Z"]),
                          h=[1, 3, 5], a=[2, 4, 6], venue="", state=["OFF", "OFF", "FUT"], hg=[3, 2, np.nan], ag=[1, 4, np.nan],
                          hw=[1.0, 0.0, np.nan], decision=["REG", "REG", ""]))
    out = SS.placeholders(G, 20262027, pd.Timestamp("2027-04-12"))
    ph = out[out.gid >= SS.PH_GID]
    assert sorted(set(ph.h) | set(ph.a)) == [1, 2, 3, 4]        # teams 5 and 6 still have a game
    assert (ph.day > G.day.max()).all() and ph.hw.isna().all()
    assert len(SS.placeholders(G, 20262027, pd.Timestamp("2027-04-01"))) == len(G)


def test_playoff_file_matches_standings():
    if not list((ROOT / "nhl/game/data").glob("games_*.csv")) or not SS.PLAYOFF_CSV.exists():
        pytest.skip("game files or playoff file not on disk")
    import pregame_v3 as V
    B = dict(G=V.load_games())
    for season in SS.playoff_seasons():
        won = SS.playoff_truth(B, season)          # raises if a pairing disagrees with the standings
        assert (won == 4).sum() == 1 and (won >= 0).sum() == 16 and (won >= 1).sum() == 8


def export_like(I, tau=SS.TAU):
    """The fields of playoffs.json the browser simulation reads (site/scripts/export/nhl_deep.py)."""
    return dict(teams=SS.TEAMS, divisions=SS.DIV, conferences=SS.CONF, tau=tau, po_scale=SS.PO_SCALE,
                sim=dict(home=I["home"], strength={t: float(I["strength"][SS.TI[t]]) for t in SS.TEAMS}, ends=I["ends"],
                         table={k: [int(x) for x in v] for k, v in I["table"].items()}, h2h=[[int(x) for x in r] for r in I["h2h"]],
                         games=[[int(g.gid), g.day.date().isoformat(), g.H, g.A, float(g.p)] for g in I["rest"].itertuples()]))


def run_js(P, n):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    js = (ROOT / "site/public/app/nhl-sim.js").as_uri()
    code = (f"import {{ prepare, run }} from {json.dumps(js)};"
            "let s = ''; process.stdin.on('data', (d) => (s += d)); process.stdin.on('end', () => {"
            f"const P = JSON.parse(s); const X = prepare(P); console.log(JSON.stringify(run(X, new Map(), {{ n: {n} }}))); }});")
    out = subprocess.run([node, "--input-type=module", "-e", code], input=json.dumps(P), capture_output=True, text=True, timeout=600)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.parametrize("shape", ["typical", "one_runaway"])
def test_python_and_browser_agree(shape):
    s = typical()
    if shape == "one_runaway":
        s[-1] = s[-2] + 0.35                       # like Carolina on Dec 23, 2026
    I = league(s)
    n = 20000
    py = SS.summary(I, SS.simulate(I, n, SS.SEED))
    js = run_js(export_like(I), n)
    for t in SS.TEAMS:
        for k in ("playoffs", "r2", "r3", "final", "cup"):
            assert abs(py[t][k] - js[t][k]) <= 0.015, (shape, t, k, py[t][k], js[t][k])


def test_browser_matches_published_odds():
    """When a site export is on disk, the browser's run (different random numbers) matches the published odds."""
    f = ROOT / "site/public/data/nhl/playoffs.json"
    if not f.exists():
        pytest.skip("no site export on disk")
    P = json.loads(f.read_text())
    if not P["sim"]["games"]:
        pytest.skip("season over")
    js = run_js(P, 10000)
    for t in P["teams"]:
        for k in ("playoffs", "cup"):
            assert abs(P["odds"][t][k] - js[t][k]) <= 0.015, (t, k, P["odds"][t][k], js[t][k])
