"""Minutes led are a whole-game total, never "after" a moment in the game (Suns recap held Dec 28 2026)."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "nba"))
import write_story as W

BAD = ["Suns trailed 5 with 11:36 left in the second, then led for 42 of 48 minutes.",
       "Suns trailed by 5 in the second quarter. After that, they led for 42 of the 48 minutes.",
       "The Raptors led for 37 of 48 minutes after that."]
GOOD = ["Payton Pritchard scored 28 points, and Boston led for 42 of 48 minutes.",
        "The Suns led for 42 of the 48 minutes, but the Warriors got within 1 late."]


def test_whole_game_minutes_after_a_moment_are_caught():
    for t in BAD: assert W.problems({"deck": t}) and W.problems({"post": t}), t
    for t in GOOD: assert not W.problems({"deck": t}), t


def test_the_final_caption_is_checked_too():   # the Copy Editor can write it as well (Nuggets recap, Dec 28 2026)
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "social"))
    import copycheck as C
    line = "Our model had Minnesota down to a 33% chance early. The Timberwolves went on to lead for 44 of 48 minutes."
    for t in BAD + [line]: assert any("minutes led" in p for p in C.problems(f"Headline here\n\n{t}")), t
    for t in GOOD: assert not C.problems(f"Headline here\n\n{t}"), t
