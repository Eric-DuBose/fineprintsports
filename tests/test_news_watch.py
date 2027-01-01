"""social/news_watch.py: what counts as news, what is worth an update, and how the update reads. No network."""
import datetime as dt, pathlib, sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "social"))
import news_watch as W  # noqa: E402

G, CITY = ("MTL", "TBL"), {"MTL": "Montreal", "TBL": "Tampa Bay"}
row = lambda n, s, t="TBL": dict(team=t, name=n, status=s)


def test_news_only_when_a_status_changes():
    old, new = [row("Anthony Cirelli", "Day-To-Day"), row("A Forward", "Out")], [row("Anthony Cirelli", "Day-To-Day"), row("Nikita Kucherov", "Suspension"), row("Other Team", "Out", "BOS")]
    assert W.news(old, new, G) == [("TBL", "A Forward", "out", "available"), ("TBL", "Nikita Kucherov", "available", "out")]


@pytest.mark.parametrize("was,now,ch,stars,why", [
    (.597, .585, [("TBL", "Nikita Kucherov", "available", "out")], {("TBL", "nikita kucherov")}, True),      # a star counts however little it moves
    (.597, .585, [("TBL", "A Forward", "available", "out")], set(), False),
    (.597, .585, [("TBL", "Nikita Kucherov", "available", "questionable")], {("TBL", "nikita kucherov")}, False),
    (.597, .560, [("TBL", "A Forward", "available", "out")], set(), True),
    (.505, .495, [("TBL", "A Forward", "available", "out")], set(), True)])
def test_decide(was, now, ch, stars, why): assert bool(W.decide("nhl", G, was, now, ch, (), stars)) is why


def test_text():
    t = W.text(G, .597, .585, [("TBL", "Nikita Kucherov", "available", "out"), ("MTL", "A Depth Player", "available", "questionable")], [], CITY, "today")
    assert t == "Update: Nikita Kucherov is out for Tampa Bay today. Our number on Tampa Bay goes from 60% to 58%."
    assert "now leans to Montreal, 54%. It was Tampa Bay, 56%." in W.text(G, .56, .46, [], [("TBL", "A Goalie", "B Goalie")], CITY)


def test_never_0_or_100(): assert (W.whole(.9999), W.whole(.0001)) == (99, 1)


class Fake:
    sport, stars = "nhl", {("TBL", "nikita kucherov")}
    def __init__(self, p): self.p = p
    def numbers(self, games, rep): return {g: self.p for g in games}


def watch(p):
    w = W.Watch(Fake(p)); w.pub, w.words, w.city, w.rep = {G: .597}, "", CITY, {G: dict(injuries=[], goalies={"TBL": dict(name="A Goalie", confirmed=False)})}
    return w


def test_once_and_never_late():
    now = dt.datetime(2026, 12, 31, 12, tzinfo=W.LC.ET); start = {G: now + dt.timedelta(hours=2)}
    rep = dict(injuries=[row("Nikita Kucherov", "Suspension")], goalies={"TBL": dict(name="B Goalie", confirmed=False)})
    w = watch(.585); first = w.look(rep, now, start)
    assert [r["would"] for r in first] == ["reply"] and not first[0]["starters"]          # an unconfirmed goalie waits
    assert w.pub[G] == .585 and w.look(rep, now, start) == []                               # said once
    assert watch(.585).look(rep, start[G] - dt.timedelta(minutes=3), start) == []           # too close to the start


def test_flip_is_its_own_post_only_when_it_moves():
    now = dt.datetime(2026, 12, 31, 12, tzinfo=W.LC.ET); start = {G: now + dt.timedelta(hours=2)}; rep = dict(injuries=[row("Nikita Kucherov", "Out")], goalies={})
    assert watch(.45).look(rep, now, start)[0]["would"] == "own post"
    w = watch(.49); w.pub[G] = .505
    assert w.look(rep, now, start)[0]["would"] == "reply"


def test_a_later_preview_becomes_the_published_number():
    now = dt.datetime(2026, 12, 31, 12, tzinfo=W.LC.ET); start = {G: now + dt.timedelta(hours=2)}; rep = dict(injuries=[row("Nikita Kucherov", "Out")], goalies={})
    w = watch(.585); w.s.newer = lambda: {G: (.58, rep)}
    assert w.look(rep, now, start) == [] and w.pub[G] == .58


def test_a_starter_confirmed_right_after_the_preview_is_news():
    """Jan 1 2027: the FLA at NSH preview named Markstrom at 11:54 AM and Schmid was confirmed minutes later, before the next look."""
    now = dt.datetime(2026, 12, 31, 12, tzinfo=W.LC.ET); start = {G: now + dt.timedelta(hours=2)}
    used = dict(injuries=[], goalies={"TBL": dict(name="A Goalie", confirmed=False)}); rep = dict(injuries=[], goalies={"TBL": dict(name="B Goalie", confirmed=True)})
    w = watch(.585); w.s.newer = lambda: {G: (.58, used)}
    assert "TBL starter changes" in w.look(rep, now, start)[0]["why"][0]
