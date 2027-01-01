"""The late-game part of FP-WP (nfl/wp_model.py): kneel-out rule, 12:00 to 10:00 blend, posted games keep their model."""
import pathlib, sys
import numpy as np, pandas as pd, pytest

pytest.importorskip("sklearn")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "nfl"))
import wp_model as W  # noqa: E402


class Fixed:
    def __init__(self, p): self.p = p
    def predict_proba(self, X): return np.tile([1 - self.p, self.p], (len(X), 1))


MODEL = {"wp": Fixed(.40), "late": Fixed(.60)}


def snap(**k):
    x = dict.fromkeys(W.FEATS, 0.0); x.update({"h2": 1, "down": 1, "ytg": 10, "yl": 60, "gsr": 100, "sd": 0}); x.update(k)
    return x


def run(*snaps, old=None):
    X = pd.DataFrame(snaps); ns = np.tile([.3, .1, 0, .5, 0, .03, .07], (len(X), 1))
    return W.predict(MODEL, X, ns, old)


def test_blend_has_no_step():
    got = run(*[snap(gsr=g) for g in (900, 720, 660, 600, 300)])
    assert got == pytest.approx([.40, .40, .50, .60, .60])


def test_first_half_and_overtime_use_the_full_game_model():
    assert run(snap(h2=0, gsr=1900), snap(ot=1, gsr=300)) == pytest.approx([.40, .40])


def test_kneel_out():
    lead = dict(sd=7, dto=0)
    assert run(snap(gsr=107, **lead))[0] == W.KNEEL_WP
    assert run(snap(gsr=107, yl=98, **lead))[0] == pytest.approx(.60)        # own 2, no room to kneel: Commanders, Dec 26
    assert run(snap(gsr=62, down=2, yl=93, **lead))[0] == W.KNEEL_WP         # own 7, two kneels: room enough
    assert run(snap(gsr=107, sd=7, dto=1))[0] == pytest.approx(.60)          # a timeout stops one runoff
    assert run(snap(gsr=125, **lead))[0] == pytest.approx(.60)               # the two-minute warning is still to come
    assert run(snap(gsr=107, sd=0, dto=0), snap(gsr=107, sd=-7, dto=0)) == pytest.approx([.60, .60])
    assert run(snap(gsr=30, down=4, **lead), snap(gsr=30, ko=1, **lead)) == pytest.approx([.60, .60])


def test_next_score_inputs():
    X = pd.DataFrame([snap(sd=-7), snap(sd=-3), snap(sd=0)]); ns = np.tile([.7, .2, 0, .1, 0, 0, 0], (3, 1))
    f = W.late_feats(X, ns)
    assert list(f.columns) == W.LATE_FEATS
    assert f.ptie.tolist() == pytest.approx([.7, .2, .1])        # down 7: a touchdown only ties it
    assert f.pahead.tolist() == pytest.approx([.35, .8, .95])


def test_posted_games_keep_their_model():
    p = pd.DataFrame({"game_id": ["2026_16_WAS_MIN", "2026_17_A_B", "2025_16_A_B", "2026_17_C_D"],
                      "game_date": ["2026-12-26", "2026-12-31", "2025-12-21", None]})
    old = W.posted_before(p, W.LATE_SINCE)
    assert old.tolist()[:3] == [True, False, False]
    assert run(snap(gsr=300), snap(gsr=300), old=np.array([True, False])) == pytest.approx([.40, .60])


def test_refresh_reads_the_game_date():
    import models_cols
    assert "game_date" in models_cols.COLS and "game_date" in W.COLS


# ---------- field goal tries (v3.1) ----------
class Ladder:
    """Win chance that depends only on the lead, so the arithmetic is easy to check."""
    def predict_proba(self, X): p = np.clip(.5 + X.sd.values / 20, 0, 1); return np.c_[1 - p, p]


class NextScore:
    def predict_proba(self, X): return np.tile([.3, .1, 0, .5, 0, .03, .07], (len(X), 1))


KICK_MODEL = {"wp": Ladder(), "ko_ep": 1.1}


def kick(pos=14, opp=10, gsr=194, qtr=4, yl=19, hsr=None, **k):
    half = "Half1" if qtr < 3 else "Half2" if qtr < 5 else "Overtime"
    return {**dict(game_id="2026_17_A_B", home_team="B", away_team="A", posteam="B", defteam="A", posteam_score=pos, defteam_score=opp,
                   score_differential=pos - opp, qtr=qtr, game_half=half, game_seconds_remaining=gsr, half_seconds_remaining=gsr if hsr is None else hsr,
                   posteam_timeouts_remaining=3, defteam_timeouts_remaining=3, down=4.0, ydstogo=5.0, goal_to_go=0, yardline_100=float(yl),
                   spread_line=0.0, home_opening_kickoff=0, kickoff_attempt=0, play_type="field_goal"), **k}


def value(rows, make=.8, **k):
    return W.kick_value(KICK_MODEL, NextScore(), lambda d: np.full(len(d), make), pd.DataFrame(rows), **k)


def test_a_try_sits_between_a_make_and_a_miss():
    assert value([kick()])[0] == pytest.approx(.8 * .85 + .2 * .70)          # up 4: up 7 after a make, still up 4 after a miss
    for m in (0, .5, 1): assert .70 - 1e-9 <= value([kick()], make=m)[0] <= .85 + 1e-9


def test_a_try_on_the_last_play():
    got = value([kick(10, 11, 3), kick(10, 13, 3), kick(10, 10, 3), kick(10, 17, 3)])
    assert got == pytest.approx([.8, .8 * .5, .8 + .2 * .5, 0])              # win it, tie it (even in overtime), break the tie, too far back


def test_a_try_that_ends_the_first_half():
    assert value([kick(0, 0, 1802, qtr=2, hsr=2)])[0] == pytest.approx(.8 * .65 + .2 * .5)


def test_overtime_kick_that_ends_the_game():
    row = kick(10, 10, 300, qtr=5)
    assert value([row], sudden=np.array([True]))[0] == pytest.approx(.8 + .2 * .5)
    assert value([row], sudden=np.array([False]))[0] == pytest.approx(.8 * .65 + .2 * .5)
    p = pd.DataFrame([{**kick(10, 10, 500, qtr=5), "posteam": a, "defteam": b} for a, b in ("BA", "BA", "AB", "BA")])
    assert W.next_score_wins(p).tolist() == [False, False, True, True]


def test_long_kicks_only_get_harder():
    from sklearn.linear_model import LogisticRegression
    d = np.repeat([25, 35, 45, 50, 55, 60, 65], 40); made = np.concatenate([np.arange(40) < n for n in (39, 37, 32, 28, 26, 24, 24)])
    house = LogisticRegression(max_iter=1000).fit(np.c_[d, d ** 2], made)
    f = W.make_curve(house, 60, long=(6.0, -.1))
    got = f(np.array([40., 54., 55., 63., 68., 75.]))
    assert got[:2] == pytest.approx(W.make_curve(house, 60)(np.array([40., 54.])))   # short kicks: the house curve
    assert got[4] == pytest.approx(1 / (1 + np.exp(.8))) and (np.diff(got[2:]) < 0).all()


def test_missing_scores_keep_the_lead():
    assert value([kick(posteam_score=np.nan, defteam_score=np.nan)]) == pytest.approx(value([kick()]))


def test_only_field_goal_tries_are_priced():
    p = pd.DataFrame([kick(), kick(play_type="run"), kick(play_type="punt"), kick(down=np.nan)])
    assert W.is_try(p).tolist() == [True, False, False, False]


def test_a_stall_before_a_try_is_not_a_listed_swing():
    row = lambda t, kind, wpa, day="2026-12-31", **k: dict(game_id="2026_17_A_B", game_date=day, posteam=t, play_type=kind, down=3.0, sack=0.0, home_wp_h=.5, wpa_h=wpa, qtr=4,
                                                                  game_seconds_remaining=1000., posteam_score=0., defteam_score=0., score_differential=0., **k)
    p = pd.DataFrame([row("A", "pass", -.12), row("A", "field_goal", -.05), row("B", "pass", -.10), row("A", "run", .02),
                      row("A", "field_goal", .03), row("B", "pass", -.09), row("B", "field_goal", .03)])
    assert W.stalled_before_try(p, keep_posted=True).tolist() == [True, False, False, False, False, True, False]
    src = (pathlib.Path(W.__file__).parent / "recap.py").read_text()
    assert src.count("~g.stalled") == 2 and src.count("~gw.stalled") == 1   # headline swing, caption facts, key swing list
    assert not W.stalled_before_try(p.assign(sack=1.0), keep_posted=True).any()                  # a sack is a real loss
    assert not W.stalled_before_try(p.assign(game_date="2026-12-27"), keep_posted=True).any()    # posted lists stay as they are


def test_a_late_sack_of_a_narrow_leader_before_a_try_is_not_listed():
    def listed(lead, left=242, qtr=4, scores=True):
        r = dict(game_id="2026_17_A_B", game_date="2026-12-31", posteam="A", down=3.0, home_wp_h=.5, wpa_h=-.11, qtr=qtr, game_seconds_remaining=left,
                 posteam_score=lead if scores else np.nan, defteam_score=0. if scores else np.nan, score_differential=lead)
        p = pd.DataFrame([{**r, "play_type": "pass", "sack": 1.0}, {**r, "play_type": "field_goal", "sack": 0.0}])
        return not W.stalled_before_try(p, keep_posted=True).iloc[0]
    assert [listed(x) for x in (1., 4., 5.)] == [False] * 3 and not listed(4., scores=False)
    assert all(listed(x) for x in (6., 0., -3., np.nan)) and listed(4., left=721) and listed(4., left=1000, qtr=3)


def test_no_listed_play_is_called_the_biggest_when_the_chart_moves_more_elsewhere():
    root = pathlib.Path(W.__file__).parent
    pytest.importorskip("anthropic")
    import importlib.util   # by path: the NBA and NHL desks have a write_story.py too
    spec = importlib.util.spec_from_file_location("nfl_write_story", root / "write_story.py"); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    problems = mod.problems
    said = {"post": "A Jared Goff fumble set up the kick that moved the Lions' win chance most."}
    assert problems(said, hidden=True) and not problems(said)
    assert not problems({"turning_caption": "<b>A key swing:</b> Goff lost a fumble, 93% to 85%."}, hidden=True)
    src = (root / "recap.py").read_text()
    assert '"SWING ON ONE SNAP" if HIDDEN' in src and 'if HIDDEN: tp_cap' in src
    assert 'if d.get("hidden") else "THE BIGGEST PLAY"' in (root.parent / "visual/phone/nfl_recap_cards.py").read_text()


def test_st_brown_keeps_his_whole_surname():
    src = (pathlib.Path(W.__file__).parent / "recap.py").read_text()
    ns = {"re": __import__("re")}
    exec("\n".join(l for l in src.splitlines() if l.startswith(("def last(", "nm_ = "))), ns)
    assert [ns["last"](x) for x in ("Amon-Ra St. Brown", "Kyle Van Noy", "Jared Goff", "Brian Thomas Jr.")] == ["St. Brown", "Van Noy", "Goff", "Thomas"]
    assert [ns["nm_"](x) for x in ("A.St. Brown", "16-J.Goff", "J.K.Dobbins")] == ["St. Brown", "Goff", "Dobbins"]


def test_later_value_mixes_the_next_snap_and_the_result():
    game = np.array(["a", "a", "a", "b"]); home = np.array([True, False, True, True])
    v, y = np.array([.6, .3, .8, .5]), np.array([1., 0., 1., 0.])   # home values .6 .7 .8, home wins game a
    t = W.later_value(game, home, v, y, lam=.5)
    assert t.tolist() == pytest.approx([.5 * .7 + .5 * .9, 1 - .9, 1., 0.])


def test_the_second_late_fit_is_for_a_team_in_the_lead():
    two = {**MODEL, "late2": [Fixed(.70), Fixed(.80)]}; X = pd.DataFrame([snap(gsr=300, sd=3), snap(gsr=300, sd=0), snap(gsr=300, sd=-3), snap(gsr=900, sd=3)])
    assert W.predict(two, X, np.tile([.3, .1, 0, .5, 0, .03, .07], (4, 1))) == pytest.approx([.75, .60, .60, .40])
    assert W.STEP_SINCE == "2026-12-29"      # Giants at Lions, Dec 28, keeps the version it was reposted with


# ---------- run down and kick (v3.3) ----------
def covered(s):
    X, _, _ = W._feats(s, NextScore(), 1.1)
    return W.can_run_down(s, X), X


def drive(**k):
    return kick(**{**dict(pos=30, opp=30, gsr=60, yl=28, down=1.0, ydstogo=10.0, play_type="run", defteam_timeouts_remaining=0), **k})


def test_run_down_covers_only_a_tied_or_barely_trailing_team_late():
    s = pd.DataFrame([drive(), drive(pos=28), drive(pos=27), drive(pos=31), drive(gsr=121), drive(down=4.0), drive(play_type="field_goal"),
                      drive(qtr=5, gsr=60), drive(qtr=2, gsr=1860, hsr=60)])
    assert covered(s)[0].tolist() == [True, True, False, False, False, True, False, False, False]


def test_run_down_value_is_the_kick_at_the_gun():
    for row, want in ((drive(), .8 + .2 * .5), (drive(pos=28), .8)):           # a make wins; a miss is overtime when tied, a loss when behind
        s = pd.DataFrame([row]); X = covered(s)[1]
        assert W.run_down_value(KICK_MODEL, NextScore(), lambda d: np.full(len(d), .8), s, X)[0] == pytest.approx(want, abs=.02)


def test_run_down_loses_a_yard_a_kneel_and_leaves_time_when_the_defense_has_timeouts(monkeypatch):
    seen = []
    monkeypatch.setattr(W, "kick_value", lambda W_, E, fg, s, sudden=None: seen.append(s) or np.zeros(len(s)))
    s = pd.DataFrame([drive(), drive(defteam_timeouts_remaining=3)]); W.run_down_value(KICK_MODEL, None, None, s, covered(s)[1])
    assert seen[0].yardline_100.tolist() == [31, 31]
    assert seen[0].game_seconds_remaining.tolist() == [3, 51]                  # three kneels, 3 seconds each, when every one is stopped
    assert seen[0].defteam_timeouts_remaining.tolist() == [0, 0]


def test_ravens_at_bengals_keeps_its_posted_version():
    assert W.RUN_SINCE == "2027-01-01"                                         # Dec 31 was posted on v3.2


def test_fourth_down_before_the_try_is_the_kick_from_there():
    """A penalty between the last kneel and the kick must not drop the offense to the trees' number for one row."""
    s = pd.DataFrame([drive(gsr=3, yl=31, down=4.0, play_type="no_play"), drive()]); got = W.run_down_value(KICK_MODEL, NextScore(), lambda d: np.full(len(d), .8), s, covered(s)[1])
    assert got[0] == pytest.approx(got[1])


def test_nobody_makes_a_kick_past_70_yards():
    s = pd.DataFrame([drive(gsr=3, yl=60, down=3.0), drive(gsr=3, yl=30, down=3.0)]); got = W.run_down_value(KICK_MODEL, NextScore(), lambda d: np.full(len(d), .3), s, covered(s)[1])
    assert got[0] == pytest.approx(.5, abs=.02) and got[1] == pytest.approx(.65, abs=.02)      # overtime either way; only the short one can win now
