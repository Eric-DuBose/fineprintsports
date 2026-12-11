import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "nba"))
import cup, models as M


def test_final_detected():
    assert cup.is_cup_final({"id": "401909456"})
    ev = {"id": "1", "competitions": [{"notes": [{"headline": "Emirates NBA Cup - Championship Final"}]}]}
    assert cup.is_cup_final(ev)
    semi = {"id": "2", "competitions": [{"notes": [{"headline": "NBA Cup - Semifinal"}]}]}
    assert not cup.is_cup_final(semi)
    assert not cup.is_cup_final({"id": "3", "competitions": [{}]})


def test_neutral_only_for_the_final():
    assert cup.neutral("2026-12-11", "BOS", "SAS") and cup.neutral("2026-12-11", "SA", "BOS")
    assert not cup.neutral("2026-12-15", "SA", "BOS")


def test_neutral_drops_home_edge():
    r = (__import__("pandas").Series({"A": 3.0, "B": 3.0}), 2.5, 100.0)
    assert M.pregame_wp("A", "B", r)[1] == 2.5
    assert M.pregame_wp("A", "B", r, neutral=True)[1] == 0.0
