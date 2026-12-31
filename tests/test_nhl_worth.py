"""NHL player worth: the committed files, the arithmetic from goals to dollars, and that the number refreshes the way it was learned."""
import json, pathlib, sys

import numpy as np
import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "nhl/worth"), str(ROOT / "nhl/players"), str(ROOT / "nhl/contracts")]
pytest.importorskip("sklearn")
import worth as W  # noqa: E402

P, M = W.tables()
KUCHEROV, MAKAR, VASILEVSKIY = 8476453, 8480069, 8476883


def test_goals_add_up_to_wins_and_wins_to_dollars():
    assert np.allclose(P[W.PARTS].sum(axis=1), P.goals, atol=.01)
    assert np.allclose((P.goals + P.base) * M["win"]["per_goal"], P.war, atol=.01)
    w = W.worth(KUCHEROV); cap = w["cap"]
    assert w["dollars"] == pytest.approx(min(W.R.FLOOR + M["price"]["share"] * cap * P.war[KUCHEROV], .2 * cap), abs=.01)
    assert w["low"] < w["dollars"] <= w["high"] and w["share"] == pytest.approx(w["dollars"] / cap, abs=.001)


def test_nobody_is_ever_worth_more_than_a_fifth_of_the_cap():
    for y in (2026, 2027, 2029):
        for pid in P.index[P.G != "G"][:40]:
            w = W.worth(pid, y); top = .2 * w["cap"]; assert max(w["dollars"], w["low"], w["high"]) <= top + .005
            assert all(float(w[k].strip("$M")) <= round(top, 1) for k in ("printed", "printed_low", "printed_high"))
    assert W.worth(P.index[0])["at_max"] and W.worth(P.index[0])["printed"] == "$20.8M"


def test_worth_prints_to_a_tenth():
    """Eric, Dec 26: "About" and whole millions were too vague for a detail site."""
    assert [W.dollars(v, 20.8) for v in (.85, .9, 3.1, 8.13, 20.74, 20.76, 20.8)] == ["$0.85M", "$0.9M", "$3.1M", "$8.1M", "$20.7M", "$20.8M", "$20.8M"]


def test_nobody_is_worth_less_than_the_minimum_and_ranks_are_ranks():
    S = P.index[P.G != "G"]
    for pid in list(S[:3]) + list(S[-3:]):
        w = W.worth(pid); assert w["dollars"] >= W.R.FLOOR and w["low"] >= W.R.FLOOR and 1 <= w["rank"] <= w["ranked"]
    assert W.worth(P.index[0])["rank_all"] == 1


def test_goalie_dollars_stop_after_next_season():
    w = W.worth(VASILEVSKIY); assert w["low"] <= w["dollars"] <= w["high"] and w["give"] > 1 and w["printed"] == f"${w['dollars']:.1f}M"     # Eric, Dec 27: "8.1 is different than 8, or 9"
    assert W.worth(VASILEVSKIY, W.SEASON + 1)["dollars"] < w["dollars"], "a year older at 32"
    late = W.worth(VASILEVSKIY, W.SEASON + 2); assert late["dollars"] is None and late["printed"] is None and late["share"] is None


def test_the_leagues_wins_cost_the_leagues_cap_money():
    cap = W.worth(KUCHEROV)["cap"]; assert M["price"]["share"] * cap * P.war.clip(lower=0).sum() == pytest.approx(32 * (cap - W.ROSTER * W.R.FLOOR), rel=.001)


def test_the_range_reaches_the_other_zero_line():
    for pid in P.index[P.G != "G"][:40]:
        w = W.worth(pid); other = float(W.money(P.war_other[pid], w["cap"], M["price"]["share_other"])); assert w["low"] - .01 <= min(other, .2 * w["cap"]) <= w["high"] + .01


def test_a_team_plays_twelve_forwards_six_defensemen_and_one_goalie():
    games = P.groupby("G").games.sum() / 32 / 82
    assert games["F"] == pytest.approx(12, abs=.6) and games["D"] == pytest.approx(6, abs=.4) and games["G"] == pytest.approx(1, abs=.12)
    # goals are counted against an average player, so the whole league should come out near zero a game
    assert abs(P.goals.sum() / 32 / 82) < .15


def test_a_later_season_is_older_and_on_that_seasons_cap():
    now, later = W.worth(KUCHEROV), W.worth(KUCHEROV, 2027)
    assert later["war"] < now["war"] and later["cap"] == 113.5 and later["war_sd"] > now["war_sd"]
    assert W.aged(2., 22, 1, M["aging"]) > 2 > W.aged(2., 34, 1, M["aging"]) > W.aged(2., 38, 1, M["aging"]) and W.aged(-.5, 34, 3, M["aging"]) == -.5
    with pytest.raises(SystemExit): W.worth(KUCHEROV, 2025)


def test_find():
    assert W.find("vasilevskiy") == VASILEVSKIY and W.find("Cale Makar") == MAKAR and W.find(str(MAKAR)) == MAKAR
    with pytest.raises(SystemExit): W.find("nobody by this name")


def test_ridge_finds_who_drives_play():
    """Six forwards and two defense pairs a side, one of whom adds a goal an hour: the regression has to hand it to him and not to his linemates."""
    import ratings as B
    rng = np.random.default_rng(1); ids = np.arange(100, 120); star = 100; n = 6000; P_ = np.zeros((n, 12), int); C = np.full((n, 2), 5); X = np.zeros((n, 4)); dur = np.full(n, 40)
    for i in range(n):
        h, a = rng.choice(ids[:10], 5, replace=False), rng.choice(ids[10:], 5, replace=False); P_[i, :5], P_[i, 6:11] = np.sort(h), np.sort(a)
        X[i, 0], X[i, 1] = (2.5 + (star in h)) * 40 / 3600, 2.5 * 40 / 3600
    g = np.full(n, 1); eq = B.equations([g, dur, P_, C, X, np.zeros(n, int), np.zeros(n, int)], B.CUR, ids, pd.Series([pd.Timestamp("2026-10-05")], [1]))["ev"]["2026-10"]
    A = eq[0].toarray() + np.diag(np.r_[np.full(40, 5e3), np.ones(B.NC)]); beta = np.linalg.solve(A, eq[1])[:20]; beta = beta - np.delete(beta[:10], 0).mean()
    assert beta[0] == pytest.approx(1, abs=.15) and np.abs(beta[1:10]).max() < .1
    assert np.allclose(eq[0].toarray()[:20, :20], eq[0].toarray()[20:40, 20:40]), "the stored past leans on this: at 5v5 the defense block repeats the offense block"


def test_committed_tests_say_what_the_paper_says():
    t = json.loads((ROOT / "nhl/worth/backtest.json").read_text()); gain, lo, hi = t["PRIMARY worth over pay"]["log_loss"]
    assert lo < 0 < hi and gain > 0, "level with pay on game results: if this changes, the paper has to change"
    assert t["teams"]["correlation with goal difference"]["worth minus pay"][1] > 0 and t["players"]["all skaters, expected goals"]["worth minus pay"][1] > 0
    paper = (ROOT / "docs/whitepapers/nhl-player-worth.md").read_text(); assert f"{gain:+.4f} [{lo:+.4f}, {hi:+.4f}]" in paper and "—" not in paper and "–" not in paper


def test_files_stay_small_and_raw_shifts_stay_out():
    d = list((ROOT / "nhl/worth/data").iterdir()); assert sum(f.stat().st_size for f in d) < 5.5e6 and not any("shifts" in f.name for f in d)


def test_quick_shots_read_the_zone_from_the_shooters_side():
    """parts.quick: 15 seconds or less after the puck was last recorded outside the attacking end. A block is written from the blocker's side, unless a teammate blocked it."""
    import pandas as pd, parts
    cases = [(("faceoff", 1, "N", ""), 10, True), (("faceoff", 1, "N", ""), 16, False), (("takeaway", 1, "D", ""), 5, True), (("takeaway", 2, "O", ""), 5, True), (("hit", 1, "O", ""), 5, False), (("giveaway", 2, "D", ""), 5, False),
             (("blocked-shot", 1, "D", "blocked"), 5, False), (("blocked-shot", 2, "D", "blocked"), 5, True), (("blocked-shot", 1, "O", "teammate-blocked"), 5, False)]
    ev = pd.DataFrame([r for g, ((t, team, z, why), gap, _) in enumerate(cases) for r in (dict(game_id=g, idx=1, period=1, sec=100, type=t, team_id=team, zone=z, reason=why), dict(game_id=g, idx=2, period=1, sec=100 + gap, type="shot-on-goal", team_id=1, zone="O", reason=""))])
    assert parts.quick(ev[ev.idx == 2], ev).tolist() == [want for *_, want in cases]


def test_the_committed_past_cannot_rate_an_earlier_day():
    """Dec 31 2026: the rating card's past seasons had read later ones, because the stored sums run through last season."""
    import pytest, ratings as B
    was = B.C.base if hasattr(B.C, "base") else None, getattr(B.C, "N", None)
    B.past.cache_clear(); B.C.N, B.C.base = {"ev": {}}, {"ev": (.5, 0, 0)}
    try:
        with pytest.raises(AssertionError, match="load the shifts"): B.past("ev", "2022-09-01", .5)
    finally: B.C.base, B.C.N = was; B.past.cache_clear()


def test_the_card_parts_add_up_to_the_total():
    import pandas as pd, parts, ratings as B
    B.load(); on = str((B.C.D.day.max() + pd.Timedelta(days=1)).date()); W = parts.now(on); assert len(W) > 500 and (W[parts.PARTS].sum(axis=1) - W["all"]).abs().max() < 1e-9
