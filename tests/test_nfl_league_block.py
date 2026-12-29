"""Every NFL post carries the league facts it prints, for social/league_check.py to compare with the league's feed (Dec 28 2026)."""
import pathlib, sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "nfl")]
import league_block as LB  # noqa: E402


def season():
    """Four teams of one division, three games played and one to come."""
    rows = [("2026_01_NYG_DAL", 1, "2026-09-13", "13:00", "NYG", 20, "DAL", 17), ("2026_02_PHI_NYG", 2, "2026-09-20", "16:25", "PHI", 10, "NYG", 10),
            ("2026_03_NYG_WAS", 3, "2026-09-27", "20:20", "NYG", 24, "WAS", 3), ("2026_04_DAL_NYG", 4, "2026-10-05", "20:15", "DAL", None, "NYG", None)]
    g = pd.DataFrame([dict(game_id=i, season=2026, game_type="REG", week=w, gameday=d, gametime=t, away_team=a, away_score=x, home_team=h, home_score=y)
                      for i, w, d, t, a, x, h, y in rows])
    g["done"] = g.home_score.notna()
    return g


def test_block_reports_what_the_schedule_file_says():
    g = season()
    b = LB.block(g, ["NYG", "DAL"], streaks=True, games=g[~g.done], done=g[g.week == 3], qbs={"NYG": "A Passer", "DAL": None})
    assert b["rows"] == {"NYG": "2-0-1", "DAL": "0-1"} and b["streaks"] == {"NYG": "W1", "DAL": "L1"}
    assert b["slate"] == [["DAL", "NYG", "2026-10-05", "8:15"]]          # away, home, ET date, ET kickoff
    assert b["finals"] == [["NYG", 24, "WAS", 3, "2026-09-27"]]          # away, its points, home, its points
    assert b["qbs"] == {"NYG": "A Passer"}


def test_only_the_keys_asked_for():
    assert set(LB.block(season(), ["NYG"])) == {"rows"} and LB.clock("13:00") == "1:00" and LB.clock("09:30") == "9:30 AM" and LB.clock("12:00") == "12:00"


def test_every_nfl_writer_adds_the_block():
    for f, word in (("nfl/playoff_post.py", '"league": league'), ("nfl/game_cards.py", '"league": league(D)'), ("nfl/scorecard_post.py", '"league": {"finals"'),
                    ("nfl/recap.py", '"league": {"rows"'), ("nfl/run.py", 'c["league"]'),
                    ("nfl/weekly.py", '"league": LB.block(g, seeds=True, streaks=True)'), ("nfl/weekly.py", 'LB.block(g, seeds=True, games=')):
        assert word in (ROOT / f).read_text(), f"{f} no longer writes the league block"


def test_a_game_without_a_kickoff_time_still_lists_its_date():
    g = season(); g.loc[3, "gametime"] = None
    assert LB.slate(g[~g.done]) == [["DAL", "NYG", "2026-10-05"]]


def test_a_wrong_streak_seed_or_kickoff_is_caught():
    """The block the weekly pages write is one social/league_check.py can fail: a wrong fact must stop the post."""
    import datetime as dt
    sys.path.insert(0, str(ROOT / "social"))
    import league_check as K
    real = [dict(away="DAL", home="NYG", live=False, done=False, tbd=False, start=dt.datetime(2026, 10, 5, 20, 15), record={}, goalie={}, score={})]
    ok = {"slate": LB.slate(season()[~season().done])}
    save = K.board, K.get, K.parse_table, K.parse_extra
    try:
        K.board = lambda *a, **k: real; K.get = lambda *a, **k: {"table": 1}
        K.parse_table = lambda *a: {}; K.parse_extra = lambda *a: {"NYG": {"seed": 3, "streak": "W1"}}
        assert K.block("nfl", ok, real) == []
        assert K.block("nfl", {"slate": [["DAL", "NYG", "2026-10-05", "4:25"]]}, real)
        assert K.block("nfl", {"slate": [["NYG", "DAL", "2026-10-05", "8:15"]]}, real)
        assert K.block("nfl", {"seeds": {"NYG": 4}}, real) and K.block("nfl", {"streaks": {"NYG": "W2"}}, real)
        assert K.block("nfl", {"seeds": {"NYG": 3}, "streaks": {"NYG": "W1"}}, real) == []
    finally:
        K.board, K.get, K.parse_table, K.parse_extra = save
