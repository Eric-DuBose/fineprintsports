"""Single-game NFL preview cards (nfl/game_cards.py): the words follow the numbers, the right games are picked, and each goes out on time."""
import copy, datetime as dt, json, pathlib, sys

import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
for p in (ROOT / "social", ROOT / "nfl", ROOT): sys.path.insert(0, str(p))
import copycheck   # noqa: E402
import game_cards as C   # noqa: E402
from visual.phone import nfl_game_cards as V   # noqa: E402

LOG = lambda ms, opp="KC": [{"week": i, "opp": opp, "home": i % 2 == 0, "m": m} for i, m in enumerate(ms, 1)]
BALL = [("EPA per play", 2, 12), ("Passing", 2, 11), ("Running", 6, 27), ("Third downs", 2, 15), ("Red zone", 9, 5)]
D0 = {"game_id": "2026_16_BUF_DEN", "week": 16, "away": "BUF", "home": "DEN", "why": "Game of the Week", "when": "today", "kick": "Fri, Dec 25 · 4:30 PM ET", "clock": "4:30 PM ET",
      "stadium": "Empower Field at Mile High", "rec": {"BUF": "12-2", "DEN": "11-3"}, "pick": {"team": "BUF", "pts": [27, 24], "p": .586}, "eric": {"team": "BUF", "pts": [31, 21]},
      "market": {"line": -3.0, "total": 52.5}, "log": {"BUF": LOG([5, 10, 8, -3, 3, 3, 26, 17, 19, 17, 3, -2, 3, 6]), "DEN": LOG([-21, 7, 4, -10, 6, 3, 14, 4, 5, 14, -22, 31, 2, 1])},
      "chance": {"BUF": {"playoffs": [1, 1, 1], "division": [.99, 1, .97], "seed1": [.76, .99, .42], "sb": [.18, .20, .15]}, "DEN": {"playoffs": [.99, 1, .98], "division": [.8, .9, .7], "seed1": [.23, .56, 0], "sb": [.06, .09, .04]}},
      "ball": {"BUF": BALL, "DEN": [("EPA per play", 16, 20), ("Passing", 18, 15), ("Running", 15, 23), ("Third downs", 25, 7), ("Red zone", 4, 19)]}, "st": {"BUF": 2, "DEN": 9},
      "injuries": {"BUF": [("Ed Oliver", "D-line", "out")], "DEN": []}, "new_qb": {}}


def D(**k): return {**copy.deepcopy(D0), **k}


def test_words_follow_the_numbers():
    d = D(); assert V.pick_line(d)[0] == "Everybody has the Bills."
    assert V.pick_line(D(eric={"team": "DEN", "pts": [24, 20]}))[0] == "I'm going against my model here."
    assert V.pick_line(D(market={"line": 2.5, "total": 50}))[0] == "My model and I both have the Bills."
    assert V.pick_line(D(eric=None))[1] == "The betting market has the Bills by 3." and V.pick_line(D(eric={"team": "DEN", "pts": [24, 20]}, market={"line": 2.5, "total": 50}))[0] == "My model is on its own here."
    t, lead, rest = V.stake_line(d); assert t == "BUF" and "No. 1 seed" in lead and "99% of the time with a win today and 42% with a loss" in rest and "Broncos go to 56%" in rest
    assert V.road_line("BUF", d["log"]["BUF"])[0] == "Bills have lost twice," and V.road_line("BUF", LOG([3, -8, 1, 1, 1, 1]))[1].startswith("an 8-point loss to")
    assert V.won_line(d)[0][1:] == ("The Bills' running game ranks 6th.", "The Broncos rank 27th against the run.")


def test_nothing_on_the_line_says_so():
    flat = {t: {"playoffs": [0, 0, 0], "division": [0, 0, 0], "seed1": [0, 0, 0], "sb": [0, 0, 0]} for t in ("BUF", "DEN")}
    d = D(chance=flat); assert V.stake_line(d)[0] is None and V.line(d).count("0% to make the playoffs, win or lose") == 2 and "running game" in C.caption(d)[0]


def test_captions_pass_the_checks():
    for d in (D(), D(eric=None), D(new_qb={"DEN": ("Jarrett Stidham", "Bo Nix", 3.3)})):
        t, _, head = C.caption(d); assert not copycheck.problems(t) and len(t) <= 280 and "27-24" in t and head == "Bills at Broncos, 4:30 PM ET"


def test_quarterback_note():
    assert "Jarrett Stidham is listed at quarterback for the Broncos, not Bo Nix. The Model Pick takes off 3.3 points." in V.line(D(new_qb={"DEN": ("Jarrett Stidham", "Bo Nix", 3.3)}))
    assert "down to a backup" in V.line(D(new_qb={"DEN": (None, "Bo Nix", 3.3)}))


@pytest.fixture
def week(monkeypatch, tmp_path):
    rows = [("HOU_PHI", "2026-12-24", "20:15"), ("GB_CHI", "2026-12-25", "13:00"), ("BUF_DEN", "2026-12-25", "16:30"), ("LA_SEA", "2026-12-25", "20:15"), ("CIN_IND", "2026-12-26", "16:30"), ("WAS_MIN", "2026-12-26", "20:00"), ("SF_KC", "2026-12-27", "16:25"), ("JAX_DAL", "2026-12-27", "20:20"), ("TB_ATL", "2026-12-27", "13:00"), ("NYG_DET", "2026-12-28", "20:15")]
    g = pd.DataFrame([dict(game_id=f"2026_16_{a}", season=2026, game_type="REG", week=16, gameday=d, gametime=t, away_team=a.split("_")[0], home_team=a.split("_")[1], home_score=None, away_score=None) for a, d, t in rows])
    f = tmp_path / "games.csv"; g.to_csv(f, index=False); (tmp_path / "graphics/posted").mkdir(parents=True)
    monkeypatch.setattr(C, "ROOT", tmp_path); monkeypatch.setattr(C, "LIVE_FROM", "2026-12-25")
    monkeypatch.setattr(C, "posted_week", lambda w: {"cards": {"gotw": {"game_id": "2026_16_BUF_DEN"}}}); return f


def test_the_right_games_at_the_right_time(week, tmp_path, monkeypatch):
    import weekly as W
    assert [i[8:] for i, _ in C.featured(W.load(week), 16)] == ["HOU_PHI", "GB_CHI", "BUF_DEN", "LA_SEA", "CIN_IND", "WAS_MIN", "JAX_DAL", "NYG_DET"]   # + Christmas and Saturday
    at = lambda s: C.due(dt.datetime.fromisoformat(s).replace(tzinfo=C.ET), week)
    assert at("2026-12-25T10:45") is None and at("2026-12-25T10:55") == "2026_16_GB_CHI" == at("2026-12-25T12:25") and at("2026-12-25T12:35") is None
    assert at("2026-12-25T14:15") is None and at("2026-12-25T14:25") == "2026_16_BUF_DEN" == at("2026-12-25T15:55") and at("2026-12-25T16:05") is None
    assert at("2026-12-25T18:10") == "2026_16_LA_SEA" and at("2026-12-26T14:30") == "2026_16_CIN_IND" and at("2026-12-26T18:00") == "2026_16_WAS_MIN"
    assert at("2026-12-24T18:10") is None                                          # before it went live
    assert at("2026-12-27T11:30") is None and at("2026-12-27T18:15") == "2026_16_JAX_DAL"
    (tmp_path / "graphics/posted/nfl-2026_16_BUF_DEN_preview.json").write_text(json.dumps({"x": "u", "bluesky": "u"})); assert at("2026-12-25T14:30") is None
    monkeypatch.setattr(C, "LIVE_FROM", None); assert at("2026-12-27T18:15") is None


def test_posting_time():
    at = lambda t: C.post_at(type("R", (), dict(gameday="2026-12-27", gametime=t))).strftime("%H:%M")
    assert [at(t) for t in ("09:30", "13:00", "16:25", "20:20")] == ["08:10", "11:40", "15:05", "19:00"]
    assert C.LEAD < C.NEWS < 90 and C.LAST < C.LEAD   # made after the inactives, out before kickoff


def test_a_moved_win_chance_is_said_and_the_pick_stays():
    d = D(pick={"team": "BUF", "pts": [27, 24], "p": .47, "was": .586}); t, _, _ = C.caption(d)
    assert "picked the Bills on Wednesday, 27-24. Their chance to win is now 47%, down from 59%." in t and len(t) <= 280 and not copycheck.problems(t)
    assert "Now 47% to win, was 59%" in V.picks(d) and "now 47%" in V.alts(d)[0]
    same = D(pick={"team": "BUF", "pts": [27, 24], "p": .60, "was": .586}); assert "Our model has the Bills by 3" in C.caption(same)[0] and "60% of 10,000 sims" in V.picks(same)


def test_game_day_list_is_who_is_out(tmp_path, monkeypatch):
    import qb_starters as Q
    _feed(tmp_path, "Questionable"); pd.DataFrame([dict(gsis_id="g1", pfr_id="R", team="BUF", week=2, full_name="Gregory Rousseau"), dict(gsis_id="g2", pfr_id="O", team="BUF", week=2, full_name="Ed Oliver")]).to_csv(tmp_path / "roster_weekly_2026.csv", index=False)
    final = {"BUF": [("Greg Rousseau", "D-line", "questionable")], "DEN": []}
    monkeypatch.setattr(Q, "report", lambda: [("Buffalo Bills", "Ed Oliver", "DT", "Out"), ("Denver Broncos", "Gregory Rousseau", "DE", "Out"), ("Buffalo Bills", "Nobody Special", "WR", "Out")])
    assert C.out_now(("BUF", "DEN"), final, 3, tmp_path) == {"BUF": [("Ed Oliver", "D-line", "out")], "DEN": []}
    def boom(): raise OSError
    monkeypatch.setattr(Q, "report", boom); assert C.out_now(("BUF", "DEN"), {**final, "DEN": [("Bo Nix", "quarterback", "out")]}, 3, tmp_path) == {"BUF": [], "DEN": [("Bo Nix", "quarterback", "out")]}


def test_watch_reports_a_missing_preview(week, tmp_path, monkeypatch):
    import watch
    monkeypatch.setattr(watch, "ROOT", tmp_path); G = pd.read_csv(week); now = lambda h, m: dt.datetime(2026, 12, 25, h, m, tzinfo=watch.ET)
    look = lambda t: watch.nfl_game_cards(t, t.date(), G)
    (tmp_path / "graphics/posted/nfl-2026_16_GB_CHI_preview.json").write_text(json.dumps({"x": "u", "bluesky": "u"}))
    assert look(now(15, 13)) == [] and "BUF at DEN (Game of the Week) is not on X and Bluesky (due by 15:10 ET)" in look(now(15, 25))[0]


def test_late_season_columns_fit(tmp_path):
    from visual.cards import render
    from visual.platforms import CARD_TALL
    d = D(week=18, log={"BUF": LOG([-24, -21, -10, -33] * 4 + [-10], "TB"), "DEN": LOG([21, 28, 10, 33] * 4 + [10], "WAS")}); render([p for p, _ in V.cards(d)], tmp_path / "wk18", size=CARD_TALL)


def _feed(folder, status):
    import pandas as pd
    pd.DataFrame([dict(week=w, game_type="REG", player=n, pfr_player_id=i, offense_pct=0, defense_pct=.7) for w in (1, 2) for n, i in
                  (("Gregory Rousseau", "R"), ("Ed Oliver", "O"))]).to_csv(folder / "snap_counts_2026.csv", index=False)
    pd.DataFrame([dict(gsis_id="g1", pfr_id="R"), dict(gsis_id="g2", pfr_id="O")]).to_csv(folder / "roster_weekly_2026.csv", index=False)
    pd.DataFrame([dict(week=3, team="BUF", full_name="Greg Rousseau", gsis_id="g1", position="DE", report_status=status, practice_status="Limited Participation in Practice"),
                  dict(week=3, team="BUF", full_name="Ed Oliver", gsis_id="g2", position="DT", report_status=None, practice_status="Did Not Participate In Practice")
                  ]).to_csv(folder / "injuries_2026.csv", index=False)


def test_injuries_need_the_final_report_and_match_on_ids(tmp_path):
    _feed(tmp_path, None)
    assert C.injuries(("BUF", "DEN"), 3, tmp_path) is None        # practice notes alone: a rest day is not an injury
    _feed(tmp_path, "Questionable")
    x = C.injuries(("BUF", "DEN"), 3, tmp_path)
    assert [p[0] for p in x["BUF"]] == ["Greg Rousseau"] and x["BUF"][0][2] == "questionable" and x["DEN"] == []


def test_no_injury_box_without_a_final_report():
    page, alt = V.cards(D(injuries=None))[1]
    assert "Injury report" not in page and "njur" not in alt


def test_holidays():
    assert [C.holiday(d) for d in ("2026-11-26", "2026-11-27", "2026-12-24", "2026-12-25", "2027-01-01")] == ["Thanksgiving", "Thanksgiving", "Christmas Eve", "Christmas", "New Year's Day"]
    assert not any(C.holiday(d) for d in ("2026-11-19", "2026-11-20", "2026-12-27", "2027-01-02"))
