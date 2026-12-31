"""The daily model watch grades posted numbers only, one sport at a time, and never prints a market price (Eric, Dec 24 2026)."""
import pathlib, sys
import numpy as np, pandas as pd, pytest
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import model_watch as MW


def slate(n, p, won, day="2026-12-20"):
    return pd.DataFrame({"date": day, "game": [f"A{i}@B{i}" for i in range(n)], "model": "v9", "p_home": p, "starters": "",
                         "hw": np.r_[np.ones(won), np.zeros(n - won)], "final": "done"})


def test_a_cold_stretch_raises_worse_even_with_a_good_backtest():
    bad = slate(80, .65, 36)
    good = pd.DataFrame({"date": "2026-12-01", "game": [f"C{i}@D{i}" for i in range(300)], "p_home": .9, "hw": 1.0})
    lines, flags = MW.grade("nhl", bad, None, "2026-12-20", good)
    assert [f for f in flags if f.startswith("WORSE: NHL")]
    assert "80 posted games" in "\n".join(lines) and "300 games" in "\n".join(lines)


def test_no_rolling_flag_under_the_minimum():
    _, flags = MW.grade("nfl", slate(MW.MIN_N - 1, .7, 10), None, "2026-12-20")
    assert flags == []


def test_games_after_the_slate_do_not_count():
    later = pd.concat([slate(10, .6, 6), slate(80, .8, 10, "2026-12-22")])
    lines, flags = MW.grade("nba", later, None, "2026-12-20")
    assert "10 posted games" in "\n".join(lines) and not flags


def test_gap_flag_shows_points_never_the_market_number():
    D = slate(1, .70, 1); M = pd.DataFrame({"date": ["2026-12-20"], "game": ["A0@B0"], "p_mkt": [.5237]})
    lines, flags = MW.grade("nba", D, M, "2026-12-20")
    text = "\n".join(lines + flags)
    assert flags[0].startswith("GAP 2026-12-20 NBA A0@B0") and "17.6 points above" in flags[0]
    assert "52.4" not in text and "52.3" not in text


@pytest.mark.parametrize("sport,gap,flagged", [("nfl", .14, False), ("nfl", .16, True), ("nba", .14, False), ("nba", .16, True), ("nhl", .09, True), ("nhl", .07, False)])
def test_gap_threshold_by_sport(sport, gap, flagged):
    M = pd.DataFrame({"date": ["2026-12-20"], "game": ["A0@B0"], "p_mkt": [.70 - gap]})
    _, flags = MW.grade(sport, slate(1, .70, 1), M, "2026-12-20")
    assert bool([f for f in flags if f.startswith("GAP")]) == flagged


def test_favorites_chance():
    won, exp, pr = MW.favorites(np.full(100, .6), np.r_[np.ones(60), np.zeros(40)])
    assert (won, round(exp), round(pr, 2)) == (60, 60, 1.0)
    assert MW.favorites(np.full(100, .6), np.r_[np.ones(40), np.zeros(60)])[2] < .001


def test_posted_numbers_join_to_results():
    D, B = MW.load("nhl")
    assert D.p_home.between(0, 1).all() and not D.duplicated(["date", "game"]).any()
    assert B.date.max() < D.date.min()   # the backtest is never mixed in
    N, _ = MW.load("nba")
    done = N[N.date <= "2026-12-22"]
    assert len(done) and done.hw.notna().all()   # every team abbreviation matches the results file


def test_team_names_cover_every_team():
    assert len(set(MW.team_names("nba").values())) == 30 and len(set(MW.team_names("nfl").values())) == 32
    L = pd.read_csv(ROOT / "nfl/data/pick_ledger_2026.csv")
    assert set(L.home) | set(L.away) <= set(MW.team_names("nfl").values())


def test_one_broken_sport_is_flagged_and_does_not_stop_the_others(monkeypatch, tmp_path, capsys):
    real = MW.load
    monkeypatch.setattr(MW, "load", lambda s: (_ for _ in ()).throw(ValueError("bad file")) if s != "nhl" else real(s))
    monkeypatch.setattr(MW, "OUT", tmp_path); monkeypatch.setattr(sys, "argv", ["x", "--date", "2026-12-20"])
    MW.main()
    text = (tmp_path / "2026-12-20.md").read_text()
    assert "- BROKEN: NBA" in text and "- BROKEN: NFL" in text and "PHI@BOS" in text


def test_the_morning_check_reads_every_flag_word():
    src = (ROOT / "scripts/content_check.py").read_text()
    for w in ("GAP", "CALIB:", "WORSE:", "SHARP:", "BROKEN:"): assert f'"{w}"' in src
