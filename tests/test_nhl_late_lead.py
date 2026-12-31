"""The late one-goal-lead term in the live NHL win chance (Eric, Dec 29 2026): on for games from LATE_FROM, off before, and only for a one-goal lead late."""
import pathlib, sys
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "nhl/game"))
import gamedata as G


def _term(diff, seconds_left):
    x, _ = G._wp_X([diff], [seconds_left / 3600], [0], late=True); y, _ = G._wp_X([diff], [seconds_left / 3600], [0])
    assert x.shape[1] == y.shape[1] + 1 and np.array_equal(x[:, :-1], y)   # nothing else in the model changes
    return round(float(x[0, -1]), 6)


def test_only_a_one_goal_lead_in_the_last_five_minutes():
    assert [_term(d, 60) for d in (1, -1, 0, 2, -3)] == [.8, -.8, 0, 0, 0]
    assert [_term(1, s) for s in (1200, 300, 150)] == [0, 0, .5]


def test_a_model_without_the_term_still_reads():
    m = G.WPModel(); m.coef_ = np.zeros(8); assert G.wp_home(m, .5, 59, 1, 0) == .5          # finished games
    m = G.WPModel(); m.coef_ = np.zeros(9); m.late = True; assert G.wp_home(m, .5, 59, 1, 0) == .5


def test_starts_with_wednesdays_games():
    assert G.LATE_FROM == "2026-12-30" and 'late=pbp["gameDate"] >= LATE_FROM' in pathlib.Path(G.__file__).read_text()
