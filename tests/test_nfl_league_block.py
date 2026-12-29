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
                    ("nfl/recap.py", '"league": {"rows"'), ("nfl/run.py", 'c["league"]')):
        assert word in (ROOT / f).read_text(), f"{f} no longer writes the league block"
