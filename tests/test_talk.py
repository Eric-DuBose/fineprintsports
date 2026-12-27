"""The talk alert: which NHL games it picks, what it says about them, and that it only ever claims what it checked."""
import datetime as dt, json, pathlib, sys

import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "nhl/game"), str(ROOT), str(ROOT / "social")]
import talk   # noqa: E402


def game(gid, date, home, away, hg, ag, dtw, **k):
    return {**dict(gid=gid, date=date, home=home, away=away, hg=hg, ag=ag, end="REG", hs=30, as_=25, hx=3.0, ax=2.0, dtw=dtw, raw=dtw, trail=0, left=None, late_by=None, late_tied=False), **k}


def season(last):
    """300 even games between Tampa Bay and Florida, then the games under test."""
    d0 = dt.date(2023, 1, 1)
    rows = [game(2022020001 + i, str(d0 + dt.timedelta(days=i)), "FLA", "TBL", 3 + i % 2 * 2, 4, .45 + i % 5 * .025) for i in range(300)]
    return talk.runs(talk.enrich(pd.DataFrame(rows + last)))


ROUT = game(2026020601, "2026-12-26", "FLA", "TBL", 4, 1, .982, hs=42, as_=16)


def told(T, gid):
    F = talk.flags(T); (g, kind), = talk.pick([gid], F); r = next(x for x in T.itertuples() if x.gid == gid)
    S = talk.story(r, kind, T)
    return kind, S, *talk.caption(S, r)


def test_worst_game_in_years_leads_even_in_a_rivalry():
    kind, S, cap, bad = told(season([ROUT]), 2026020601)
    assert kind == "history" and not bad
    assert cap.startswith("The Lightning's worst regular season loss since at least 2021, by our model.") and "42-16" in cap


def test_a_record_needs_three_seasons_and_both_numbers():
    short = season([ROUT]); short = talk.runs(short[short.gid > 2022020100].drop(columns=["worst", "best", "worst_at", "best_at"]))
    assert 2026020601 not in talk.flags(short)["history"]
    assert 2026020601 not in talk.flags(season([{**ROUT, "raw": .50}]))["history"]


@pytest.mark.parametrize("kind,extra", [("steal", dict(home="WPG", away="PHI", hg=4, ag=3, dtw=.07, raw=.07, hs=19, as_=40)),
                                        ("buzzer", dict(home="BUF", away="CGY", hg=4, ag=3, dtw=.6, raw=.6, end="OT", left=4, late_by="CGY", late_tied=True)),
                                        ("comeback", dict(home="SJS", away="SEA", hg=5, ag=4, dtw=.6, raw=.6, end="OT", trail=3)),
                                        ("rivalry", dict(home="NYR", away="NJD", hg=3, ag=2, dtw=.5, raw=.5, end="SO"))])
def test_each_kind_has_a_clean_caption_that_ends_on_a_question(kind, extra):
    k, S, cap, bad = told(season([{**ROUT, **extra}]), 2026020601)
    assert k == kind and not bad and cap.split("\n\n")[-2].endswith("?") and "@" not in cap and "deserve" not in cap.lower()


def test_an_ordinary_game_is_left_alone():
    assert talk.pick([2026020601], talk.flags(season([game(2026020601, "2026-12-26", "DAL", "UTA", 4, 2, .6)]))) == []


def test_two_a_night_at_most():
    many = [game(2026020601 + i, "2026-12-26", "NYR", "NJD", 3, 2, .6) for i in range(5)]
    assert len(talk.pick([g["gid"] for g in many], talk.flags(season(many)))) == 2


def test_only_the_last_two_days_of_recaps_and_never_twice(tmp_path, monkeypatch):
    for d, g in (("2026-12-24", 1), ("2026-12-25", 2), ("2026-12-26", 3)):
        p = tmp_path / "graphics/nhl/recaps" / d; p.mkdir(parents=True); (p / f"{g}.json").write_text("{}")
    monkeypatch.setattr(talk, "ROOT", tmp_path); monkeypatch.setattr(talk, "OUT", tmp_path / "a"); (tmp_path / "a").mkdir()
    now = dt.datetime(2026, 12, 26, 23, tzinfo=talk.ET)
    assert talk.new(now) == ["2", "3"]
    (tmp_path / "a/checked.json").write_text(json.dumps(["2"]))
    assert talk.new(now) == ["3"]


def test_shared_ink_and_names_cover_every_team():
    from captions import TEAM_TAGS
    assert len(talk.CITY) == 32 and all(talk.CITY[t] in TEAM_TAGS and talk.nick(t) for t in talk.CITY)


def test_the_date_is_a_loss_the_card_shows():
    """Dec 27 2026: the Penguins card said "since Dec 13, 2023", a game they won, and the table of losses did not have it."""
    lost, won = game(2023020001, "2023-11-10", "FLA", "TBL", 4, 1, .99), game(2023020002, "2023-12-13", "FLA", "TBL", 2, 3, .99)
    even = [game(2024020001 + i, str(dt.date(2024, 1, 1) + dt.timedelta(days=i)), "FLA", "TBL", 5, 4, .5) for i in range(300)]
    T = season([lost, won, *even, ROUT]); r = next(x for x in T.itertuples() if x.gid == 2026020601)
    S = talk.story(r, "history", T)
    assert "Nov 10, 2023" in S["title"] and "2023-11-10" in set(T[T.lose == "TBL"].date)
