"""The website's one-line verdict for an NFL game that finished level never names a winner (Dec 31 2026: "Commanders won every unit and still lost", 27-27)."""
import pathlib, types

SRC = (pathlib.Path(__file__).resolve().parents[1] / "site/prototype/export_nfl_games.py").read_text()
FN = SRC[SRC.index("def posted_numbers"):SRC.index("\nindex = []")]


def verdict(tie, off, de, st, posted=None):
    lk = dict(home=.4, xpts={}, n_poss=26, **(posted or {}))
    ns = dict(play_replay=types.SimpleNamespace(posted=lambda gid: lk)); exec(FN, ns)
    M = dict(WIN="A", LOSE="B", HOME="B", NICK=dict(A="Aces", B="Bees"), TEAMS2=["A", "B"], offe=off, defe=de, ste=st, sg=None, g=None, STORY={}, TIE=tie)
    ns["posted_numbers"]("x", M); return M["auto_head"]


def test_tie_names_no_winner():
    A, B = dict(A=1, B=0), dict(A=0, B=1)
    assert verdict(True, B, A, B) == "Bees won all three units, but it finished tied."     # defense: lower is better
    assert verdict(True, B, B, B) == "Bees won two of three units, but it finished tied."
    assert verdict(True, A, B, A) == "Aces won all three units, but it finished tied."


def test_a_decided_game_keeps_its_line():
    A, B = dict(A=1, B=0), dict(A=0, B=1)
    assert verdict(False, B, A, B) == "Bees won every unit and still lost."
