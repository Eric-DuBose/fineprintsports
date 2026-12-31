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


TWO = {"WSH": (4, ["washington capitals", "washington", "capitals"]), "NYI": (0, ["new york islanders", "islanders"]), "STL": (3, ["st louis blues", "st louis", "blues"]), "BOS": (0, ["boston bruins", "boston", "bruins"])}


@pytest.mark.parametrize("line", [
    "{a} beat the {b} 4-2 and has won 4 straight.",      # Dec 31 2026: held, though it was true
    "{a} rallied past the {b} and has won 4 straight.",
    "After beating the {b}, {a} has won 4 straight.",
    "{a} hosts the {b} tonight and has won four in a row.",
    "{a} beat the {b} and Boston and has won 4 straight.",
    "The {b} visit {a}, who have also won 4 straight.",
    "The {b} lost to {a}, which has won 4 straight."])
def test_streak_goes_to_the_right_team_when_two_are_named(line):
    assert L.runs([line.format(a="Washington", b="Islanders")], TWO) == []
    assert "NYI won 4 straight; the league has 0" in L.runs([line.format(a="Islanders", b="Washington").replace("the Washington", "Washington")], TWO)[0]


def test_streak_reads_st_louis_and_an_unclear_they():
    assert "STL won 4 straight; the league has 3" in L.runs(["St. Louis has won 4 straight."], TWO)[0]
    assert L.runs(["The Islanders host Washington, and they have won 4 straight."], TWO) == []
    assert L.runs(["The Islanders host Washington, and they have won 5 straight."], TWO)


@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(held, "DIR", tmp_path / "held"); monkeypatch.setattr(L, "page_words", lambda *a: [])
    f = tmp_path / "a.png"; f.write_bytes(b"x"); return f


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


def test_holes_the_desks_found():
    assert "the league says 7:00 PM" in L.tonight([page("TBL", "CAR", t="7:00 AM"), GOOD[1]], BOARD)[0]            # AM against PM
    assert L.tonight([page("TBL", "CAR", t="7:00 PM"), GOOD[1]], BOARD) == []
    early = L.parse_board("nhl", dict(events=[ev("TB", "CAR", ga="Andrei Vasilevskiy", at="2026-12-28T13:00Z"), ev("NSH", "FLA")]))
    assert "the league says 8:00 AM" in L.tonight([page("TBL", "CAR", t="8:00"), GOOD[1]], early)[0]             # a morning game our page would print as PM
    out = L.tonight([page("TBL", "CAR", goalie="Not announced"), GOOD[1]], BOARD)                                    # the league has a starter, we name none
    assert "we name no goalie for TBL, the published starter is Andrei Vasilevskiy" in out[0]
    assert "at" in L.said(["Florida (22-11-5) at Nashville (20-10-8), 7:00 ET"], BOARD)[0]                           # records between the names
    assert "hosts" in L.said(["Nashville hosts Florida tonight."], BOARD)[0] and L.said(["Florida hosts Nashville tonight."], BOARD) == []


def test_cards_that_are_not_one_game_do_not_break_the_check(monkeypatch):
    monkeypatch.setattr(L, "board", lambda s, d: [])
    assert L.problems("nfl-recap", "2026-12-29", "nfl-2026_16_scorecard", {"text": "x"}, ["The model went 10-6."]) == []
    assert L.problems("preview-words", "2026-12-28", "x", {"game": "TBL@CAR"}, []) == ["TBL at CAR is not on the league schedule that day"]


def test_league_block(monkeypatch):
    nfl = lambda a, h, sa, sh: dict(away=a, home=h, done=True, live=False, score={a: sa, h: sh}, start=dt.datetime(2026, 12, 27, 13, 0, tzinfo=L.ET), tbd=False, record={}, goalie={}, names={}, neutral=False)
    real = [nfl("JAX", "DAL", 30, 24)]
    table = dict(children=[dict(standings=dict(entries=[dict(team=dict(abbreviation=f"T{i}"), stats=[dict(name="wins", value=8), dict(name="losses", value=5), dict(name="ties", value=1),
                 dict(name="playoffSeed", value=3), dict(name="streak", displayValue="W2")]) for i in range(32)]))])
    monkeypatch.setattr(L, "get", lambda url: table)
    monkeypatch.setattr(L, "board", lambda s, d: real)
    good = dict(rows={"T1": "8-5-1"}, seeds={"T1": 3}, streaks={"T1": "W2"}, slate=[["JAX", "DAL", "2026-12-27", "1:00 PM"]], finals=[["JAX", 30, "DAL", 24, "2026-12-27"]])
    assert L.block("nfl", good, real) == []
    bad = L.block("nfl", dict(rows={"T1": "9-5"}, seeds={"T1": 2}, streaks={"T1": "L1"}, slate=[["DAL", "JAX", "2026-12-27"], ["JAX", "DAL", "2026-12-27", "4:25 PM"]], finals=[["JAX", 31, "DAL", 24]]), real)
    assert len(bad) == 6 and any("seed 2 on ours, 3" in b for b in bad) and any("backwards" in b for b in bad) and any("JAX scored 30, we say 31" in b for b in bad)


def test_a_broken_check_holds_and_a_release_covers_only_what_it_was_given_for(out, monkeypatch):
    png = out
    monkeypatch.setattr(L, "problems", lambda *a, **k: 1 / 0)
    with pytest.raises(SystemExit) as e: L.gate("tonight", "2026-12-28", "t", png, {}, [])
    assert "the check itself broke" in str(e.value) and held.blocked("t", png)
    monkeypatch.setattr(L, "problems", lambda *a, **k: ["CAR at TBL is backwards: the league has TBL at CAR"])
    monkeypatch.setattr(L, "streak_words", lambda *a, **k: [])
    r = json.loads(held.path("t").read_text()); r["release"] = True; held.path("t").write_text(json.dumps(r))
    with pytest.raises(SystemExit): L.gate("tonight", "2026-12-28", "t", png, {}, [])                                # released for something else: held again
    r = json.loads(held.path("t").read_text()); r["release"] = True; held.path("t").write_text(json.dumps(r))
    L.gate("tonight", "2026-12-28", "t", png, {}, [])                                                                # released for exactly this: goes


def test_recap_block_may_trail_by_the_game_just_played_and_page_notes_are_read(monkeypatch, tmp_path):
    table = dict(children=[dict(standings=dict(entries=[dict(team=dict(abbreviation=f"T{i}"), stats=[dict(name="wins", value=8), dict(name="losses", value=5),
                 dict(name="streak", displayValue="L1")]) for i in range(32)]))])
    monkeypatch.setattr(L, "get", lambda url: table)
    assert L.block("nfl", dict(rows={"T1": "9-5"}, streaks={"T1": "W1"}), [], after=True) == []        # our recap counts tonight's win, the table doesn't yet
    assert len(L.block("nfl", dict(rows={"T1": "9-5"}, streaks={"T1": "W1"}), [])) == 2                # a preview gets no such slack
    assert len(L.block("nfl", dict(rows={"T1": "10-5"}), [], after=True)) == 1                         # two games off is wrong either way
    monkeypatch.setattr(L, "ROOT", tmp_path); (tmp_path / "data/tonight").mkdir(parents=True)
    (tmp_path / "data/tonight/nhl_2026-12-28.json").write_text(json.dumps(dict(games=[dict(away=dict(abbr="BUF", note="<b>Buffalo</b> has won 7 straight. Detroit lost 3-1"), time="7:00")])))
    assert L.page_words("tonight", "2026-12-28") == ["<b>Buffalo</b> has won 7 straight. Detroit lost 3-1"] and L.page_words("standings", "2026-12-28") == []
    assert "BUF won 7 straight; the league has 6" in L.runs(L.page_words("tonight", "2026-12-28"), {"BUF": (6, ["buffalo", "sabres"]), "DET": (0, ["detroit"])})[0]
