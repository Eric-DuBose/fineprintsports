"""Head-to-head NHL card (nhl/versus/versus.py): the counts, the headline and the line colors, with no network."""
import itertools, pathlib, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "nhl/versus"), str(ROOT)]
import versus as v   # noqa: E402


def shot(sec, team, xg, type="shot-on-goal", own=5, opp=5, en=False, period=1):
    return dict(period=period, sec=sec, team=team, type=type, xg=xg, goal=int(type == "goal"), empty_net=en, own_sk=own, opp_sk=opp)


def event(sec, team, type, situation="1551", reason=""):
    return dict(period=1, sec=sec, team=team, type=type, situation=situation, reason=reason)


def game(away=1, home=2, through="Through 10:00 of the 1st: x", shots=None):
    T = lambda name, score: dict(name=name, score=score, sog=0, xg5=0, gf5=0, toi5=500)
    F = dict(game_id=2026020001, away="CAR", home="PIT", period=1, sec=600, through=through, teams=dict(CAR=T("Hurricanes", away), PIT=T("Penguins", home)))
    S = shots if shots is not None else [shot(10, "CAR", .2, "goal"), shot(20, "PIT", .1, "goal"), shot(30, "PIT", .3, "goal", own=5, opp=4), shot(40, "CAR", .05, "missed-shot"), shot(50, "PIT", .9, "goal", en=True)]
    E = [event(5, "CAR", "blocked-shot"), event(6, "CAR", "blocked-shot", reason="teammate-blocked"), event(7, "CAR", "giveaway"), event(8, "PIT", "takeaway", "1541"), event(9, None, "stoppage")]
    return F, dict(shots=S, events=E)


def test_counts_and_the_5v5_split():
    F, E = game(); N = v.numbers(F, E, 600)
    car, pit = N["all"]["CAR"], N["all"]["PIT"]
    assert (car["goals"], car["sog"], pit["goals"], pit["sog"]) == (1, 1, 3, 3)
    assert car["xg"] == pytest.approx(.25) and pit["xg"] == pytest.approx(.4)      # the empty-netter counts as a goal, never as xG
    assert N["5v5"]["PIT"]["xg"] == pytest.approx(.1) and N["5v5"]["PIT"]["goals"] == 1
    assert (car["blocks"], pit["blocks"]) == (0, 1)      # listed under the shooter; a teammate's leg isn't a block
    assert (car["turnovers"], N["5v5"]["CAR"]["turnovers"]) == (2, 1)
    assert car["hq"] == 50


def test_shootout_shots_are_not_play():
    F, E = game(shots=[shot(10, "CAR", .2, "goal"), shot(5, "PIT", .3, "goal", period=5)])
    assert v.numbers(F, E, 600)["all"]["PIT"]["goals"] == 0


def test_headline_names_the_right_leader():
    F, E = game(); assert v.words(F, v.numbers(F, E, 600)) == ("Penguins lead, 2-1", "The Penguins lead on xG, 0.40 to 0.25.")
    F, E = game(3, 2); assert v.words(F, v.numbers(F, E, 600)) == ("Hurricanes lead, 3-2", "But the Penguins lead on xG, 0.40 to 0.25.")
    F, E = game(3, 2, "Final (OT): x"); assert v.words(F, v.numbers(F, E, 600)) == ("Hurricanes win, 3-2", "But the Penguins led on xG, 0.40 to 0.25.")
    F, E = game(0, 0, shots=[]); assert v.words(F, v.numbers(F, E, 600))[0] == "No goals yet"
    F, E = game(2, 2); assert v.words(F, v.numbers(F, E, 600))[0] == "Tied at 2"


def test_home_team_is_on_the_right():
    F, E = game(); page, _ = v.card(F, E, "h", "d")
    assert page.index(">CAR</th>") < page.index(">PIT</th>")


def test_every_matchup_gets_two_lines_from_the_teams_own_logos():
    own = lambda t: {c.upper() for c in (*v.logo_ink.NHL[t], v.logo_ink.PALE["nhl"].get(t, ""), v.LINE.get(t, ""))}
    for a, b in itertools.combinations(v.logo_ink.NHL, 2):
        x, y = v.line_colors(a, b)
        assert not v.TC.clash(x, y), (a, b)
        if {a, b} != {"TBL", "TOR"}: assert x.upper() in own(a) and y.upper() in own(b), (a, b)      # both logos are only navy and white


def test_a_missing_shift_report_does_not_break_the_5v5_rate():
    F, E = game()
    E["events"] = [event(300, "CAR", "hit"), event(420, "CAR", "hit", "1451"), event(600, None, "stoppage")]
    assert v.five_time(F, E["events"]) == 500      # the shift report's own number, when there is one
    F["teams"]["PIT"]["toi5"] = 0
    assert v.five_time(F, E["events"]) == 480
    assert v.numbers(F, E, 600)["5v5"]["PIT"]["sog60"] == pytest.approx(7.5)
