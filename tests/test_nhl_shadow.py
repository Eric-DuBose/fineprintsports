"""NHL shadow test (nhl/shadow): stints, ratings and grading on a toy game. It never touches a posted number."""
import pathlib, sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nhl/shadow"))
import grade, player_ratings as R   # noqa: E402


def test_stints_and_ratings():
    home, away = [1, 2, 3, 4, 5], [6, 7, 8, 9, 10]
    shifts = pd.DataFrame([(99, p, 1, 0, 60) for p in home + away], columns=["game_id", "player_id", "period", "start", "end"])
    team = {(99, p): (100 if p in home else 200) for p in home + away}
    st, toi = R.stints(shifts, {99: 100}, team, {(99, 1): [(30, 100, 0.5)]}, {})
    assert [(s[1], s[4], s[5]) for s in st] == [(60, 0.5, 0)] and toi[(99, 1)] == 60
    ix = {p: i for i, p in enumerate(home + away)}
    X, y, w, _ = R.design(st, ix, {99: np.datetime64("2026-12-01")})
    A, b = R.normal(X, y, w)
    net = R.solve(A, b, len(ix))
    assert net[ix[1]] > net[ix[6]]          # the side that created the chances rates higher
    assert R.team_strength({1: 600, 2: 600}, net, ix) > R.team_strength({6: 600, 7: 600}, net, ix)


def test_grade():
    log = pd.DataFrame({"date": ["d1", "d2"], "game_id": [1, 2], "p_v3": [0.5, 0.5], "p_player": [0.6, 0.4],
                        "p_combo": [0.5, 0.5]})
    games = pd.DataFrame({"game_id": [1, 2], "state": ["OFF", "OFF"], "home_score": [3, 1], "away_score": [1, 3]})
    rows = {r[0]: r for r in grade.grade(log, games, n_boot=50)}
    assert rows["p_v3"][3] == 0 and rows["p_player"][3] < 0
