"""The Super Bowl odds card and "Who can clinch today" (nfl/playoff_post.py): the numbers match Tuesday's page, wrong clinching
claims are caught, and nothing posts on the wrong day."""
import datetime as dt, json, pathlib, sys

import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
for p in (ROOT / "social", ROOT / "nfl", ROOT): sys.path.insert(0, str(p))
import clinch_check as K   # noqa: E402
import copycheck   # noqa: E402
import playoff_post as Q   # noqa: E402

REC = lambda w, l: {"w": w, "l": l, "t": 0}


@pytest.fixture(scope="module")
def week16(tmp_path_factory):
    """The real 2026 schedule with every result through Week 15, whatever has been played since."""
    src = ROOT / "nfl/raw/games.csv"
    if not src.exists(): pytest.skip("nfl/raw/games.csv is not here")
    g = pd.read_csv(src, low_memory=False); g = g[g.season == 2026].copy()
    g.loc[g.week >= 16, ["home_score", "away_score", "result", "total"]] = float("nan")
    f = tmp_path_factory.mktemp("nfl") / "games.csv"; g.to_csv(f, index=False); return f


def test_odds_card_prints_the_posted_numbers():
    now, was = Q.standings_pair("2026-12-24"); page = json.loads((ROOT / "graphics/nfl/weekly/nfl_standings_2026-12-22.json").read_text())
    o = now["title_odds"]; assert (round(o["SF"]), round(o["BUF"]), round(o["JAX"])) == (21, 18, 15)
    assert "49ers 21 percent, Bills 18 percent, Jaguars 15 percent" in page["alt"]
    text, _ = Q.odds_caption(o, was["title_odds"], {"SF": REC(13, 1), "BUF": REC(12, 2)}, 16)
    assert "the 49ers (13-1) the best chance at 21%" in text and "up from 16% last week" in text and Q.ASK in text
    assert not copycheck.problems(text)


def test_an_old_standings_page_holds_the_odds_card():
    with pytest.raises(SystemExit, match="HELD"): Q.standings_pair("2026-12-31", root=_only(["2026-12-15", "2026-12-22"]))


def _only(days):
    class Root:
        def glob(self, _): return [Q.WEEKLY / f"nfl_standings_{d}.json" for d in days]
    return Root()


def test_second_check_passes_true_claims_and_catches_false_ones(week16):
    k = K.Checker(week16)
    for t, goal, sc in (("BUF", "division", ()), ("DEN", "berth", [("DEN", "win or tie")]), ("DET", "berth", [("GB", "loss or tie")]),
                        ("BUF", "seed1", [("BUF", "win"), ("JAX", "loss or tie")])):
        assert k.counterexample(t, goal, sc) is None, (t, goal, sc)
    for t, goal, sc in (("DET", "berth", ()), ("DEN", "division", [("DEN", "win")]), ("BUF", "seed1", [("BUF", "win")]), ("MIN", "berth", [("MIN", "tie")])):
        assert k.counterexample(t, goal, sc), (t, goal, sc)


def test_due_days(week16, monkeypatch, tmp_path):
    monkeypatch.setattr(Q, "ROOT", tmp_path); at = lambda s: dt.datetime.fromisoformat(s)
    assert Q.due("odds", at("2026-12-24T15:10"), week16) == "2026-12-24"
    assert Q.due("odds", at("2026-12-23T15:10"), week16) is None
    assert Q.due("clinch", at("2026-12-24T10:10"), week16) is None        # starts Christmas
    with pytest.raises(SystemExit, match="no final score"): Q.due("clinch", at("2026-12-25T10:10"), week16)   # Thursday's game has no score yet
    g = pd.read_csv(week16); g.loc[g.gameday == "2026-12-24", ["home_score", "away_score"]] = (20, 17); f = tmp_path / "g.csv"; g.to_csv(f, index=False)
    assert Q.due("clinch", at("2026-12-25T10:10"), f) == "2026-12-25"
    with pytest.raises(SystemExit, match="kicked off"): Q.due("clinch", at("2026-12-25T23:00"), f)
    (tmp_path / "graphics/posted").mkdir(parents=True); (tmp_path / "graphics/posted/2026-12-25-nfl-clinch.json").write_text('{"x": "u", "bluesky": "u"}')
    assert Q.due("clinch", at("2026-12-25T10:10"), f) is None
    g[["home_score", "away_score"]] = g[["home_score", "away_score"]].fillna(10); g.to_csv(f, index=False)
    assert Q.due("odds", at("2027-01-14T15:10"), f) is None                # nothing after the regular season


def test_clinch_words(week16):
    from visual.phone import nfl_playoffs as V
    P = {"DEN": {"berth": [[("DEN", "win or tie")]], "division": [[("DEN", "win"), ("KC", "loss or tie")], [("DEN", "tie"), ("KC", "loss")]], "seed1": []},
         "DET": {"berth": [[("GB", "loss or tie")]], "division": [], "seed1": []}, "BUF": {"berth": "already", "division": "already", "seed1": []}}
    D = V.clinch_data("2026-12-25", week16, P); nm = lambda t: V.W.NICK[t]; say = lambda n: V.sentence("DEN", D["items"]["DEN"][n], D, nm, n == 0)
    assert say(0) == "a win or tie vs. the Bills for a playoff spot"
    assert say(1) == "a win and a Chiefs loss or tie Sunday, or a tie and a Chiefs loss, for the AFC West"   # every path, never only the first
    assert D["in"] == ["BUF"] and V.clinch_data("2026-12-24", week16, P) is None
    text, _ = Q.clinch_caption(D, ["DEN", "DET"])
    assert "The Broncos clinch a playoff spot with a win or tie against the Bills. The Lions can clinch today too." in text and not copycheck.problems(text)
