"""A graphic the Copy Editor calls wrong holds the post once, frees the queue, and can be released."""
import datetime as dt, json, pathlib, sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "social"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import copyedit, held, post, watch   # noqa: E402

TEXT = "Bengals 31, Colts 20\nCincinnati pulled away late.\n#RuleTheJungle"


def fake(errors, calls):
    def ask(*a, **k):
        calls.append(a)
        return {"verdict": "PASS", "story": "", "problems": [], "graphic_errors": errors}
    return ask


@pytest.fixture
def png(tmp_path, monkeypatch):
    monkeypatch.setattr(held, "DIR", tmp_path / "held")
    monkeypatch.setattr(held, "ROOT", tmp_path)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    p = tmp_path / "g.png"
    from PIL import Image
    Image.new("RGB", (40, 40), "white").save(p)
    return p


def test_graphic_error_holds_and_is_not_paid_for_twice(png, monkeypatch):
    calls = []
    monkeypatch.setattr(copyedit, "ask", fake(["'never trailed' but CIN trailed 7-0"], calls))
    for _ in range(2):
        with pytest.raises(SystemExit) as e:
            post.copy_edit(TEXT, "nfl-x", {}, png, "nfl-recap")
        assert "never trailed" in str(e.value)
    assert len(calls) == 1 and held.blocked("nfl-x", png)


def test_release_lets_it_post(png, monkeypatch):
    held.hold("nfl-x", png, ["something"])
    r = json.loads(held.path("nfl-x").read_text())
    held.path("nfl-x").write_text(json.dumps({**r, "release": True}))
    assert held.released("nfl-x", png) and not held.blocked("nfl-x", png)


def test_new_image_gets_a_fresh_look(png):
    held.hold("nfl-x", png, ["something"])
    png.write_bytes(png.read_bytes() + b"0")
    assert not held.blocked("nfl-x", png)


def test_watch_reports_the_hold(png, monkeypatch, tmp_path):
    monkeypatch.setattr(watch, "ROOT", tmp_path)
    monkeypatch.setattr(held, "DIR", tmp_path / "graphics/posted/held")
    held.hold("nfl-x", png, ["wrong streak"])
    out = watch.graphic_holds(dt.datetime.now(dt.timezone.utc))
    assert len(out) == 1 and "wrong streak" in out[0]


# ---------- Eric, Dec 28 2026: check the phone cards that go out; a flaw on the website page alone never holds the post
def cards(tmp_path, n=2):
    from PIL import Image
    out = [tmp_path / f"card{i}.png" for i in range(n)]
    for i, p in enumerate(out): Image.new("RGB", (1080, 1350), (i, 0, 0)).save(p)
    return out


def test_the_cards_cost_no_more_than_the_one_image_sent_before(tmp_path):
    from PIL import Image
    for n in (2, 3, 4, 5):
        im = Image.open(copyedit.sheet(cards(tmp_path, n))); assert im.width <= 1080 and im.height <= 1350, n
    four = copyedit.sheet(cards(tmp_path, 4)); im = Image.open(four)
    assert [im.getpixel(p)[0] for p in ((5, 5), (545, 5), (5, 680), (545, 680))] == [0, 1, 2, 3]   # every card is on it, in order


def test_one_paid_call_with_one_image(tmp_path, monkeypatch):
    sent = []
    class Fake:
        def __init__(s): s.beta = s.messages = s
        def create(s, **k):
            sent.append(k); return type("R", (), {"stop_reason": "end_turn", "content": [type("B", (), {"type": "text", "text": '{"verdict": "PASS"}'})]})
    monkeypatch.setitem(sys.modules, "anthropic", type("A", (), {"Anthropic": Fake}))
    copyedit.ask("nba-recap", ["h"], ["s"], ["#f"], {}, "", cards(tmp_path, 4))
    assert len(sent) == 1 and [c["type"] for c in sent[0]["messages"][0]["content"]] == ["image", "text"]


def test_a_website_flaw_is_listed_and_holds_nothing(tmp_path, monkeypatch):
    from visual import fit
    monkeypatch.setattr(watch, "ROOT", tmp_path); d = tmp_path / "graphics/nba/standings"; d.mkdir(parents=True)
    fit.flaw(d / "nba_standings_2026-12-28.png", "runs off the bottom"); now = dt.datetime.now(dt.timezone.utc)
    assert "WEBSITE: nba_standings_2026-12-28" in watch.page_flaws(now)[0] and watch.page_flaws(now + dt.timedelta(hours=49)) == []


def test_a_wrong_card_holds_until_any_card_changes(png, tmp_path, monkeypatch):
    calls, cs = [], cards(tmp_path)
    monkeypatch.setattr(copyedit, "ask", fake(["home and away are swapped"], calls))
    for _ in range(2):
        with pytest.raises(SystemExit): post.copy_edit(TEXT, "nba-x", {}, cs, "nba-recap")
    assert len(calls) == 1 and held.blocked("nba-x", cs)
    cs[1].write_bytes(cs[1].read_bytes() + b"0"); assert not held.blocked("nba-x", cs)


def test_a_recap_hold_is_found_by_the_queue(tmp_path, monkeypatch):
    cs = cards(tmp_path); cap = {"png": "page.png", "cards": [{"png": c.name} for c in cs]}
    monkeypatch.setattr(held, "CARDS", False); assert held.shown(cap, tmp_path) == tmp_path / "page.png"
    monkeypatch.setattr(held, "CARDS", True)
    assert held.shown(cap, tmp_path) == cs and held.shown({"png": "page.png"}, tmp_path) == tmp_path / "page.png"


def test_post_one_sends_what_goes_out(png, tmp_path, monkeypatch):
    cs, seen = cards(tmp_path), {}
    def stop(text, label, cap, img, kind, *a, **k): seen.update(img=img); raise SystemExit("stop")
    monkeypatch.setattr(post, "copy_edit", stop); monkeypatch.setattr(post, "phone_cards", lambda k, d: [(c, "alt") for c in cs])
    both = list(cs)
    for on, c, want in ((True, both, both), (False, both, png), (True, [], png)):
        monkeypatch.setattr(held, "CARDS", on); cs[:] = c
        with pytest.raises(SystemExit): post.post_one(png, TEXT, "alt", tmp_path / "m.json", False, kind="nba-tonight", date="2026-12-28")
        assert seen["img"] == want


def test_a_league_hold_on_a_recap_frees_the_queue(png, tmp_path, monkeypatch):
    """The league check, the Copy Editor and nba/live.py's queue must tie a hold to the same images, or a held game blocks the next one."""
    import league_check, signoff
    cs = cards(tmp_path); cap = {"png": png.name, "cards": [{"png": c.name, "alt": "a"} for c in cs]}
    monkeypatch.setattr(league_check, "gate", lambda k, d, label, img, *a: league_check.stop(label, img, ["home and away are flipped"]))
    with pytest.raises(SystemExit): post.post_one(png, TEXT, "alt", tmp_path / "nba-1.json", False, cap=cap, kind="nba-recap")
    assert held.blocked("nba-1", held.shown(cap, tmp_path))
