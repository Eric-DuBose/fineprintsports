import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "social"))
import claims as C


def test_never_trailed():
    assert C.never_trailed("<b>Bengals never trailed</b>", [0, -3, 7])
    assert not C.never_trailed("Bengals never trailed", [0, 3, 7])
    assert not C.never_trailed("The Jets never trailed by more than 3.", [-3, 7])
    assert not C.never_trailed("Bengals trailed early", [-3])


def test_goal_margins():
    assert C.goal_margins(["MTL", "TOR", "TOR"], "TOR") == [-1, 0, 1]


def test_record_counts_game():
    assert not C.record_counts_game("Blue Jackets", "17-17-1, 35 pts", 34)
    assert C.record_counts_game("Blue Jackets", "16-17-1, 33 pts", 34)
    assert not C.record_counts_game("x", "", 34) and not C.record_counts_game("x", "1-1-1", None)


def test_fumbles():
    assert C.fumbles([("NO", "TB")]) and not C.fumbles([("TB", "TB"), ("TB", float("nan"))])
