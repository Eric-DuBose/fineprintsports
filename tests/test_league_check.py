"""Every post is compared with the league's own feed right before it goes out (Eric, Dec 28 2026). No network here."""
import datetime as dt, json, pathlib, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "social")]
import held, league_check as L  # noqa: E402

NAME = {"TB": ("Tampa Bay Lightning", "Tampa Bay", "Lightning"), "CAR": ("Carolina Hurricanes", "Carolina", "Hurricanes"),
        "FLA": ("Florida Panthers", "Florida", "Panthers"), "NSH": ("Nashville Predators", "Nashville", "Predators")}


def ev(a, h, sa=0, sh=0, done=False, ga=None, at="2026-12-29T00:00Z"):
    def c(ab, ha, s, g):
        d, l, n = NAME[ab]
        return dict(homeAway=ha, score=str(s), records=[dict(name="overall", type="total", summary={"TB": "22-12-5", "CAR": "27-8-4", "FLA": "22-11-5", "NSH": "20-10-8"}[ab])],
                    team=dict(abbreviation=ab, displayName=d, location=l, name=n),
                    probables=[dict(name="probableStartingGoalie", athlete=dict(displayName=g), status=dict(type="confirmed"))] if g else [])
    return dict(id="1", date=at, competitions=[dict(status=dict(type=dict(completed=done, state="post" if done else "pre")), competitors=[c(h, "home", sh, None), c(a, "away", sa, ga)])])


BOARD = L.parse_board("nhl", dict(events=[ev("TB", "CAR", ga="Andrei Vasilevskiy"), ev("NSH", "FLA")]))


def page(a, h, t="7:00", ra="22-12-5", rh="27-8-4", goalie="Andrei Vasilevskiy"):
    return dict(time=t, away=dict(abbr=a, subs=ra), home=dict(abbr=h, subs=rh), box=dict(rows=[[goalie, "", ""], ["Pyotr Kochetkov", "", ""]]))


GOOD = [page("TBL", "CAR"), page("NSH", "FLA", ra="20-10-8", rh="22-11-5", goalie="Not announced")]


def test_a_right_page_passes():
    assert L.tonight(GOOD, BOARD) == []


def test_todays_two_errors_are_caught():
    flipped = [page("CAR", "TBL", ra="27-8-4", rh="22-12-5"), page("FLA", "NSH", ra="22-11-5", rh="20-10-8")]
    assert len([x for x in L.tonight(flipped, BOARD) if "backwards" in x]) == 2
    assert "we have Dennis Hildeby in goal for TBL, the published starter is Andrei Vasilevskiy (confirmed)" in L.tonight([page("TBL", "CAR", goalie="Dennis Hildeby"), GOOD[1]], BOARD)[0]
    assert "Florida at Nashville" in L.said(["Our Game of the Night is Florida at Nashville at 7:00 ET."], BOARD)[0]
    assert "Panthers at Predators" in L.said(["Panthers at Predators, 7:00 PM ET"], BOARD)[0]
    assert L.said(["Nashville at Florida, 7:00 ET. Tampa Bay at Carolina too. Carolina. At Tampa Bay last month."], BOARD) == []


def test_time_record_and_missing_game():
    out = L.tonight([page("TBL", "CAR", t="7:30", ra="21-12-5")], BOARD)
    assert any("we say 7:30, the league says 7:00" in x for x in out) and any("we have TBL at 21-12-5, the league has 22-12-5" in x for x in out)
    assert any("NSH at FLA is on the league schedule but not on our page" in x for x in out)


def test_final_scores():
    g = L.parse_board("nhl", dict(events=[ev("TB", "CAR", 2, 4, done=True)]))
    assert L.final("TBL", "CAR", {"TBL": "2", "CAR": "4"}, g) == []
    assert "CAR scored 4, we say 5" in L.final("TBL", "CAR", {"TBL": 2, "CAR": 5}, g)
    assert "backwards" in L.final("CAR", "TBL", {"TBL": 2, "CAR": 4}, g)[0]
    assert "not final" in L.final("TBL", "CAR", {"TBL": 0, "CAR": 0}, BOARD)[0]


def test_standings_and_records():
    real = {f"T{i}": (10, 5, 2) for i in range(32)}
    assert L.standings({"T0": "10-5-2"}, real) == [] and "T0 is 11-5-2 on ours, 10-5-2" in L.standings({"T0": "11-5-2"}, real)[0]
    assert L.record("10-4") == L.record("10-4-0") and L.record("6-7-1 ") == (6, 7, 1)
    with pytest.raises(L.Unreachable): L.standings({"T0": "10-5-2"}, {})


def test_streak_words():
    s = {"SJS": (6, ["san jose sharks", "san jose", "sharks"]), "WPG": (0, ["winnipeg jets", "winnipeg", "jets"])}
    assert "won 5 straight; the league has 6" in L.runs(["Sharks at Jets, 7:00 PM ET in Winnipeg. San Jose has won 5 straight and sits 2 points behind the Jets."], s)[0]
    assert L.runs(["San Jose has won six straight.", "Buffalo has won 7 straight."], s) == []


@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(held, "DIR", tmp_path / "held"); f = tmp_path / "a.png"; f.write_bytes(b"x"); return f


def test_gate_holds_then_checks_again_and_clears(out, monkeypatch):
    monkeypatch.setattr(L, "problems", lambda *a: ["FLA at NSH is backwards"])
    with pytest.raises(SystemExit, match="HELD"): L.gate("tonight", "2026-12-28", "p", out, {}, [])
    assert held.blocked("p", out)                                    # the queue moves on to the next game
    r = json.loads(held.path("p").read_text()); r["again_after"] = "2026-12-01T00:00:00+00:00"; held.path("p").write_text(json.dumps(r))
    assert not held.blocked("p", out)                                # and later it gets another look
    monkeypatch.setattr(L, "problems", lambda *a: [])
    L.gate("tonight", "2026-12-28", "p", out, {}, []); assert not held.path("p").exists()


def test_gate_never_posts_unchecked(out, monkeypatch):
    def down(*a): raise L.Unreachable("ESPN did not answer")
    monkeypatch.setattr(L, "problems", down)
    with pytest.raises(SystemExit, match="Nothing posted"): L.gate("tonight", "2026-12-28", "p", out, {}, [])
    assert not held.path("p").exists()


def test_every_way_to_post_goes_through_the_check():
    src = (ROOT / "social/post.py").read_text()
    one = src[src.index("def post_one("):src.index("def post_nfl(")]
    assert one.index("league_check.gate(") < one.index("copy_edit(")
    thread = src[src.index("def post_nhl_preview("):]
    assert thread.index("league_check.gate(") < thread.index("copy_edit(")
