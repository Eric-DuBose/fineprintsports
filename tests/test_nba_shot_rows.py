"""The shot rows on an NBA recap add up to the box score's shots (Dec 28 2026: a recap was held at 86 against 84)."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "nba"))
import models as M


def test_missed_heaves_leave_the_rows():
    s = M.shots(); s = s[(s.game_id.astype(str) == "401910204") & (s.team == "MIN")]
    t, ok = M.box_shots("401910204"); mine = t[t.team == "MIN"]
    assert (len(s), len(mine)) == (89, 87) and ok["MIN"]
    assert mine.made.sum() == s.made.sum()   # only misses leave


def test_most_games_add_up_and_the_rest_say_so():
    ids = M.GAMES.game_id.astype(str); off = [g for g in ids if not all(M.box_shots(g)[1].values())]
    assert "401910176" in off                # ESPN's own two sources still differ here: makes only
    assert len(off) < .08 * len(ids), len(off)
