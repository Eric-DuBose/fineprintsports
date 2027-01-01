"""Jan 1 2027: a preview said Florida led the NHL with 13 comeback wins. It had 12 (a shootout loss was counted as a win), and two teams had 13."""
import pathlib, sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "nhl/game"), str(ROOT)]
import pregame, preview, write_thread as W  # noqa: E402

L = lambda first, allowed, home="13-5-0", road="11-6-5": {"win_scoring_first": dict(disp=first, label="Record scoring first"), "win_allowing_first": dict(disp=allowed, label="Record allowing first"),
                                                         "home": dict(disp=home, label="Home"), "road": dict(disp=road, label="Road")}
NONE = pd.DataFrame(dict(home=[], away=[], last_period=[], home_score=[], away_score=[], state=[]))


def test_the_league_decides_who_won_a_shootout():
    assert pregame.official()[2026020532] == 1.0      # Philadelphia 4, Florida 3 in a shootout


def test_records_that_do_not_add_up_are_found():
    assert preview.little_problems({"FLA": dict(record="24-11-5", little=L("17-2-2", "7-9-3"))}, NONE) == []
    assert "FLA is 24-11-5" in preview.little_problems({"FLA": dict(record="24-11-5", little=L("17-2-2", "8-9-2"))}, NONE)[0]
    so = pd.DataFrame([dict(home="FLA", away="BOS", last_period="SO", home_score=1, away_score=0, state="OFF")])      # 0-0, won in a shootout: nobody scored first
    assert preview.little_problems({"FLA": dict(record="25-11-5", little=L("17-2-2", "7-9-3"))}, so) == []


def test_a_shared_lead_is_not_a_lead():
    F = lambda tied: dict(teams=dict(FLA=dict(little=dict(comeback_wins=dict(disp="13", rank=1, tied=tied)))))
    said = "Panthers at Predators, 2 PM ET. Florida leads the NHL with 13 comeback wins."
    assert W.false_lead(said, F(2)) and not W.false_lead(said, F(0))
    assert not W.false_lead("Florida is tied for the most comeback wins in the NHL with 13.", F(2))
