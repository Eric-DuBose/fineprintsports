"""The NFL recap after Dec 22 2026: one model for who played better, locked numbers, honest defensive credit, one text scale."""
import json, pathlib, sys
import numpy as np, pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "nfl")]
import credit, play_replay as R, qc   # noqa: E402


def game(rows, hs=20, as_=17):
    base = dict(game_id="2026_16_AAA_BBB", away_team="AAA", home_team="BBB", home_score=hs, away_score=as_, game_half="Half1", posteam="BBB", play_type="run", epa_h=0.5,
                ep_h=1.0, kickoff_attempt=0, touchdown=0, td_team=None, extra_point_result=None, two_point_attempt=0, extra_point_attempt=0, fumble=0, sack=0, qb_kneel=0,
                field_goal_result=None, fg_xmake=np.nan, fumble_lost=0, safety=0, interception=0)
    return pd.DataFrame([{**base, **r} for r in rows])


def test_league_averages_are_locked():
    """Refitting these moves every number we have printed. Change them only with a new version, a changelog entry and Eric's OK."""
    assert {k: R.K[k] for k in R.K if k not in ("fit_on", "version")} == {"fumble_lost": .437, "fumble_cost": 4.4, "sack_fumble_lost": .514,
                                                                              "sack_fumble_cost": 3.842, "fg_swing": 4.381, "kickoff": 1.335}
    assert (R.N, R.SEED) == (20000, 7)


def test_same_game_same_number_and_shares_add_up():
    g = game([{"epa_h": v, "posteam": t} for t, v in [("BBB", 1.2), ("AAA", -.4), ("BBB", -.7), ("AAA", .9), ("BBB", .3), ("AAA", .1)]])
    a, b = R.replay(g), R.replay(g)
    assert a["p"] == b["p"] and np.array_equal(a["h"], b["h"])
    u = a["u"]
    assert a["m"] == pytest.approx(u["BBB", "ball"] - u["AAA", "ball"] + u["BBB", "st"] - u["AAA", "st"])   # The Verdict's three numbers are the edge
    assert (a["h"] - a["a"]).mean() == pytest.approx(a["m"], abs=.1)


def test_luck_is_evened_out():
    g = game([{"fumble": 1, "epa_h": -6.0, "fumble_lost": 1}, {"fumble": 1, "epa_h": 1.5}, {"fumble": 1, "sack": 1, "epa_h": -9.0, "fumble_lost": 1},
              {"play_type": "field_goal", "field_goal_result": "missed", "fg_xmake": .8, "epa_h": -4.0}, {"play_type": "extra_point", "extra_point_result": "failed", "extra_point_attempt": 1, "epa_h": -1.0},
              {"qb_kneel": 1, "epa_h": -.5}])
    assert R.values(g).v.tolist() == pytest.approx([-6 + .563 * 4.4, 1.5 - .437 * 4.4, -9 + .486 * 3.842, -4 + .8 * 4.381 - .8 * 1.335])   # the yards stay, the bounce goes; tries and kneels are gone


def test_a_score_pays_for_the_kickoff_after_it():
    """A touchdown is worth 7 and then the other team gets the ball, the same as after a punt (Model Reviewer, Dec 22 2026)."""
    td = {"posteam": "BBB", "touchdown": 1, "td_team": "BBB", "epa_h": 6.0}
    ko = {"posteam": "AAA", "play_type": "kickoff", "kickoff_attempt": 1, "ep_h": np.nan, "epa_h": np.nan}
    v = R.values(game([td, ko, {"posteam": "AAA", "ep_h": 1.0, "epa_h": .2}]))
    assert v.v.tolist() == pytest.approx([6 - 1.335, 1.0 - 1.335, .2])
    v = R.values(game([{**td, "td_team": "AAA", "epa_h": -8.0}, {**ko, "posteam": "BBB"}, {"posteam": "BBB", "ep_h": 1.0, "epa_h": .2}]))   # a pick six: the defense kicks off
    assert v.v.tolist() == pytest.approx([-8 + 1.335, 1.0 - 1.335, .2])


def test_field_goals_and_the_kickoff():
    fg = {"play_type": "field_goal", "posteam": "BBB", "fg_xmake": .9, "epa_h": 1.0, "field_goal_result": "made"}
    ko = {"posteam": "AAA", "play_type": "kickoff", "kickoff_attempt": 1, "ep_h": np.nan, "epa_h": np.nan}; snap = {"posteam": "AAA", "ep_h": 1.0, "epa_h": 0.0}
    a = R.values(game([fg, ko, snap])).iloc[0]; assert a.v == pytest.approx(1 - .1 * 4.381 - .9 * 1.335) and a.luck == pytest.approx(-.1 * (4.381 - 1.335))
    b = R.values(game([fg])).iloc[0]; assert b.v == pytest.approx(1 - .1 * 4.381) and b.luck == pytest.approx(-.1 * 4.381)   # the half ends: nobody kicks off
    c = R.values(game([{**fg, "field_goal_result": "blocked", "epa_h": -9.0, "touchdown": 1, "td_team": "AAA"}, {**ko, "posteam": "BBB"}, {**snap, "posteam": "BBB"}])).iloc[0]
    assert c.v == pytest.approx(-9 + .9 * 4.381 - .9 * 1.335 + 1.335)


def test_posted_games_keep_their_number():
    """Bears at Bills went out as Bears 74%. Recaps already posted stay as they are (Eric, Dec 22 2026)."""
    P = json.loads(R.POSTED.read_text())
    assert len(P) == 224 and max(int(k.split("_")[1]) for k in P) == 15
    assert round(P["2026_15_CHI_BUF"]["home"], 2) == .26
    for f in (ROOT / "graphics/nfl").glob("2026-*/2026_*.json"):
        d = json.loads(f.read_text()); dw = (d.get("facts") or {}).get("DW") if isinstance(d.get("facts"), dict) else None
        if dw is not None and f.stem in P: assert min(abs(P[f.stem]["home"] - x) for x in (dw, 1 - dw)) < .0002, f.stem


def test_only_tacklers_of_the_defense_get_the_credit():
    """A lineman who tackles after an interception or fumble return is not a defender (Chiefs row, Week 15)."""
    blank = {f"{t}_{x}": None for t in credit.TACKLERS for x in ("player_id", "team")}
    r = pd.Series({**blank, "pass_defense_1_player_id": None, "defteam": "KC", "solo_tackle_1_player_id": "OL", "solo_tackle_1_team": "NE", "assist_tackle_1_player_id": "LB", "assist_tackle_1_team": "KC"})
    assert "OL" not in list(credit.defenders(r))
    assert "LB" in list(credit.defenders(r))


def page(**k):
    return qc.page({"pass": True, "fails": [], "warns": []}, **{**dict(clip=[], sizes=[14, 17, 22, 34, 44], overlap=-7), **k})


def test_page_checks_hold_a_bad_render():
    assert page()["pass"]
    assert not page(clip=["tr:long name"])["pass"]
    assert not page(sizes=[11.5, 14])["pass"]
    assert not page(overlap=4)["pass"]


def test_story_writer_cannot_write_a_verdict():
    s = (ROOT / "nfl/write_story.py").read_text()
    assert '"verdict": {"type"' not in s and '"phase": {"type"' not in s
    assert 'STORY.get("verdict"' not in (ROOT / "nfl/recap.py").read_text()
