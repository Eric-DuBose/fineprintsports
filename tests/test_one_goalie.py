"""One source for the starting goalie: the card shows the goalie the win chance assumes, or no goalie at all (Dec 28 2026: the
Lightning preview had Hildeby on the card and Vasilevskiy in the win chance). And a Tonight page that matches the schedule."""
import datetime as dt, json, pathlib, sys

import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "nhl/game"), str(ROOT / "social")]
import claims, held, post, watch, write_thread as WT   # noqa: E402

VASY, HILDEBY, KOCH = dict(pid=1, name="Andrei Vasilevskiy"), dict(pid=2, name="Dennis Hildeby"), dict(pid=3, name="Pyotr Kochetkov")
ALT = "The goalies. Expected starters, not confirmed. {}, Tampa Bay: save percentage 0.900. {}, Carolina: save percentage 0.912."


def facts(card=VASY, model=VASY):
    return dict(away="TBL", home="CAR", goalies=dict(TBL=card, CAR=KOCH), model_starters=dict(TBL=model, CAR=KOCH),
                roster_goalies=dict(TBL=["Andrei Vasilevskiy", "Dennis Hildeby"], CAR=["Brandon Bussi", "Pyotr Kochetkov"]))


def alt(card=VASY): return ALT.format(card["name"], KOCH["name"])


def test_the_dec_28_card_fails_and_the_right_one_passes():
    assert claims.preview_goalies(facts(), alt()) == []
    bad = claims.preview_goalies(facts(card=HILDEBY), alt(HILDEBY))
    assert bad == ["the goalie card has Dennis Hildeby for TBL, the win chance assumes Andrei Vasilevskiy"]
    assert claims.preview_goalies(facts(), alt(HILDEBY))            # right facts, wrong card
    F = facts(); F["model_starters"] = {}                           # the v2 model assumes no goalie
    assert len(claims.preview_goalies(F, alt())) == 2 and claims.preview_goalies(F, None) == []


def test_copy_may_not_name_another_goalie():
    assert claims.other_goalies(["Kochetkov is at .912, Vasilevskiy at .900"], facts()) == []
    assert "Hildeby" in claims.other_goalies(["Kochetkov is at .912, Hildeby at .882"], facts())[0]
    F = facts(card=None)                                            # no goalie to show: his name can't be in the words either
    assert claims.other_goalies(["Vasilevskiy is hot"], F) and claims.other_goalies(["Kochetkov is hot"], F) == []


def test_the_writer_is_told_to_fix_it(monkeypatch):
    monkeypatch.setattr(WT, "known_numbers", lambda F: {str(i) for i in range(1000)})
    c = json.loads((ROOT / "nhl/game/previews/2026-12-12_PIT_at_TBL.thread.copy.json").read_text())
    d = {**{k: c.get(k) or c[f"v2_{k}"] for k in WT.TEXT}, "little_keys": c["little_keys"], "post": c["post"], "goalies_title": "Hildeby is at 88"}
    assert any("Hildeby" in p for p in WT.problems(d, facts()))


@pytest.fixture
def built(tmp_path, monkeypatch):
    """A built preview folder with a goalie card; returns (thread, folder, set the facts)."""
    monkeypatch.setattr(post, "ROOT", tmp_path); monkeypatch.setattr(watch, "ROOT", tmp_path)
    monkeypatch.setattr(held, "ROOT", tmp_path); monkeypatch.setattr(held, "DIR", tmp_path / "graphics/posted/held")
    for n in ("pick", "goalies"): (tmp_path / f"{n}.png").write_bytes(n.encode())
    def make(F, card):
        (tmp_path / "facts.json").write_text(json.dumps(F)); (tmp_path / "copy.json").write_text("{}")
        return dict(game="TBL@CAR", posts=[dict(png="pick.png", alt="", text="Lightning at Hurricanes", text_bsky="Lightning at Hurricanes",
                                                more=[["goalies.png", card]] if card else [])])
    return make, tmp_path


def test_a_mismatch_is_held_shown_and_can_be_released(built):
    make, root = built
    th = make(facts(card=HILDEBY), alt(HILDEBY))
    with pytest.raises(SystemExit, match="the win chance assumes Andrei Vasilevskiy"):
        post.check_goalies(2026020623, th, root)
    assert "Vasilevskiy" in watch.graphic_holds(dt.datetime.now(dt.timezone.utc))[0]
    f = held.path("nhl-preview-2026020623"); f.write_text(json.dumps({**json.loads(f.read_text()), "release": True}))
    post.check_goalies(2026020623, th, root)


def test_a_rebuild_with_the_right_goalie_posts_without_a_release(built):
    make, root = built
    with pytest.raises(SystemExit): post.check_goalies(1, make(facts(card=HILDEBY), alt(HILDEBY)), root)
    post.check_goalies(1, make(facts(), alt()), root)
    post.check_goalies(1, make(facts(card=None), None), root)       # goalie reported out: three cards, still posts


def test_preview_has_no_second_goalie_rule():
    """A full build needs the season's xG fit, so this guards the source: the win chance runs first and no other rule picks a goalie."""
    src = (ROOT / "nhl/game/preview.py").read_text()
    assert "starts.tail(5).value_counts()" not in src   # the second guess that caused Dec 28
    assert src.index("pregame_v3.slate(") < src.index("goalies = {}")


def test_slate_names_the_goalies_behind_the_number_it_returns(monkeypatch):
    pytest.importorskip("sklearn")
    import pregame_v3 as V
    ids = {**V.REV, "UTA": 68}; tb, car = ids["TBL"], ids["CAR"]
    G = pd.DataFrame([dict(gid=9, day=pd.Timestamp("2026-12-28"), h=car, a=tb)])
    LU = pd.DataFrame(dict(game_id=[1], team_id=[tb], player_id=[1], pos=["G"], starter=[1], name=["A. V"]))
    monkeypatch.setitem(V._B, "B", dict(G=G, LU=LU)); monkeypatch.setattr(V, "NEWS", True)
    import news
    monkeypatch.setattr(news, "news_for", lambda *a, **k: ({"TBL": dict(out=[], back=[], goalies_out=[1], starter=None)}, "ok"))
    def features(B, starters=None, news=None, unknown=(), gone=None):
        row = {**{f: 0.0 for f in V.SHIP}, "gk_id_h": 3, "gk_id_a": (starters or {}).get((9, tb), float("nan"))}
        return pd.DataFrame([row], index=[9])
    monkeypatch.setattr(V, "features_v3", features)
    monkeypatch.setattr(V, "fit", lambda *a, **k: (type("M", (), dict(coef_nat=0, intercept_nat=0)), 1))
    monkeypatch.setattr(V, "win_prob", lambda m, F, g: 0.6)
    away = lambda **k: V.slate("2026-12-28", [("TBL", "CAR")], **k)[1]["games"]["TBL@CAR"]
    none = away(); assert none["starters"]["away"] != none["starters"]["away"] and none["known"] == []   # not published: nobody is guessed
    given = away(starters={"TBL": 7}); assert given["starters"]["away"] == 7 and given["known"] == ["TBL"]
    monkeypatch.setattr(news, "news_for", lambda *a, **k: ({"TBL": dict(out=[], back=[], goalies_out=[], starter=5, starter_confirmed=False)}, "ok"))
    pub = away(); assert pub["starters"]["away"] == 5 and pub["known"] == []   # published but not confirmed
    monkeypatch.setattr(V, "USE_NEWS", True); assert away()["starters"]["away"] == 5   # posted number uses the news: so does the card
    with pytest.raises(ValueError, match="backwards"): V.slate("2026-12-28", [("CAR", "TBL")])


REAL = [("TBL", "CAR", "7:00"), ("LAK", "VAN", "9:30")]


def test_tonight_page_must_match_the_schedule():
    assert claims.slate(REAL, REAL) == []
    assert "backwards; the schedule has TBL at CAR" in claims.slate([("CAR", "TBL", "7:00"), REAL[1]], REAL)[0]
    assert "the schedule says 9:30" in claims.slate([REAL[0], ("LAK", "VAN", "10:00")], REAL)[0]
    assert claims.slate(REAL[:1], REAL) == ["LAK at VAN is on the schedule but not on the page"]
    assert "not on the schedule" in claims.slate(REAL + [("NYR", "BOS", "7:00")], REAL)[0]


def test_tonight_checks_the_slate_before_it_draws():
    src = (ROOT / "tonight.py").read_text()
    assert src.index("\ncheck_slate()\n") < src.index("pregame_v3.slate(")
