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


def test_upset_rate_counts_only_real_upsets():
    from visual.video import upset_rate as r
    # A wins five, B loses five, then B beats A: one counted game, one upset. A tie or equal records never count.
    gs = [(f"2026-01-0{i}", "A", 2, "C", 1) for i in range(1, 6)] + [(f"2026-01-0{i}", "D", 2, "B", 1) for i in range(1, 6)]
    gs += [("2026-01-08", "A", 1, "B", 3), ("2026-01-09", "C", 1, "B", 1)]
    lost, n, log, rec = r.tally(sorted(gs))
    assert (lost, n) == (1, 1) and log[0][1:5] == ("A", "B", 1, 3)
    assert rec["A"] == [5, 1, 0] and rec["B"] == [1, 5, 1]


def test_hockey_records_split_overtime_losses():
    from visual.video import upset_rate as r
    assert r.nhl_record("CAR", "2026-10-18") == (7, 1, 1)
    assert r.nhl_record("CGY", "2026-10-18") == (1, 6, 0)


def test_brand_video_matches_the_posted_recap():
    from visual.video import behind_the_score as b
    root = pathlib.Path(__file__).resolve().parents[1]
    g = b.load(root / "graphics/nhl/recaps/2026-12-22/2026020598.json")
    assert b.check(g) == []
    assert (g["w"], g["l"], len(g["goals"]), max(p for _, p in g["goals"])) == (9, 3, 9, 22)
    g["dtw"] = {"Los Angeles": 55.0, "Minnesota": 45.0}
    assert b.check(g) == ["loser wins most replays"]


def test_replay_video_counts_real_replays():
    import json
    from visual.video import replay as v
    root = pathlib.Path(__file__).resolve().parents[1]
    g = v.load(root / "graphics/nhl/recaps/2026-12-22/2026020598.json")
    d = json.loads((root / "visual/video/data/replay_2026020598.json").read_text())
    g["easy"], g["hard"] = v.examples(root / "graphics/nhl/recaps/2026-12-22/2026020598.json", g["L"])
    assert (g["easy"], g["hard"]) == (("Foligno", "Wild", 1, 86), ("Bogosian", "Wild", 69, 1))
    g["grid"] = v.grid(root / "graphics/nhl/recaps/2026-12-22/2026020598.json")
    r = v.replays(d, "26", "30")
    assert v.check(g, d, r) == []
    assert (r[:, 0] >= 9).sum() == 6 and v.pace(12, 7, 9, 24642)[-1] == v.N
    html = v.page(g, d, r, "Tuesday, Dec 22")
    assert '"nights": 14320' in html and ">79%</b><b>21%</b>" in html and "Kings score 2." in html
    assert "Outshot 44 to 24" in html and "Tage Thompson scored five" in html and "8 goals on 14 shots" in html and html.count('class="pk"') == 2
    assert "one of the four least likely nights" in v.check(g, {**d, "rank": 5}, r)


def test_oilers_video_refuses_a_stale_story():
    import json
    from visual.video import chances_rank as v
    d = json.loads((pathlib.Path(__file__).resolve().parents[1] / "visual/video/data/chances_EDM.json").read_text())
    assert v.check(d) == []
    html = v.page(d)
    assert ">2nd<" in html and "Out in the first round." in html and html.count('class="t') >= 32
    for t in d["teams"]:
        if t["team"] == "EDM": t["xrank"] = 9
    assert v.check(d) == ["middle of the pack on chances"]


def test_voice_times_follow_the_take():
    import json
    from visual.video import voice as v
    t = json.loads((pathlib.Path(__file__).resolve().parents[1] / "visual/video/data/voice_2026020598.json").read_text())
    clips = t["clips"]
    assert all(a < b for a, b, _ in clips) and all(x[1] < y[0] for x, y in zip(clips, clips[1:]))
    at, end = v.clock(clips)
    assert at(clips[0][0]) == v.LEAD and abs(at(clips[1][0]) - (v.LEAD + clips[0][1] - clips[0][0] + clips[0][2])) < 1e-6
    out = v.times(t)
    assert abs(sum(x[0] for x in out.values()) - end) < .01
    assert all(-.1 < m < x[0] for x in out.values() for m in x[1:])
