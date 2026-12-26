"""The Who's Really In? video: the story is checked against the standings before anything renders."""
import datetime as dt, pathlib

from visual.video import whos_in as w

CSV = pathlib.Path(__file__).resolve().parents[1] / "data/standings_2026-12-24.csv"


def test_rangers_story_is_true():
    _, u, d = w.load(CSV, "NYR", "NYI")
    assert w.check(u, d) == []
    assert (u["w"], d["w"], u["otl"], d["otl"], u["rw"], d["rw"]) == (19, 18, 3, 7, 18, 12)
    assert (u["p321"], d["p321"]) == (59, 55)


def test_false_story_is_refused():
    _, u, d = w.load(CSV, "NYI", "NYR")
    assert "up team is out" in w.check(u, d)


def test_page_carries_the_numbers():
    divs, u, d = w.load(CSV, "NYR", "NYI")
    html = w.page(divs, u, d, dt.date(2026, 12, 24))
    for s in ("19 wins", "18 wins", 'data-n="18"', 'data-n="12"', "Through Dec 24. Rangers 38 games, Islanders 37."):
        assert s in html
    assert html.count("<i>+1</i>") == 10
