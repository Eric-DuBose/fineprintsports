import sys, pathlib
import pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "nfl"))
import eric_picks as E


def _P(entered):
    return pd.DataFrame([{"season": 2026, "week": 1, "game_id": "g1", "away": "AAA", "home": "BBB", "away_score": 20, "home_score": 27,
                          "gameday": "2026-09-10", "kick_et": "20:15", "entered_utc": entered}])


G = pd.DataFrame([{"game_id": "g1", "home_score": 24, "away_score": 21}])
L = pd.DataFrame([{"game_id": "g1", "pick": "AAA"}])


def test_grade_and_scoreboard():
    X = E.grade(_P("2026-09-09T12:00:00Z"), G, L)
    assert X.eric_su.iloc[0] == 1 and X.model_su.iloc[0] == 0 and X.eric_miss.iloc[0] == 4
    assert E.scoreboard(X) == {"games": 1, "math": "0-1", "eric": "1-0", "eric_miss": 4.0}


def test_pick_after_kickoff_not_counted():
    assert E.grade(_P("2026-09-11T01:00:00Z"), G, L).empty   # 8:15 PM ET kickoff is 00:15 UTC on the 11th
