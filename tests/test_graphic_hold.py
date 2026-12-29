"""A graphic the Copy Editor calls wrong holds the post once, frees the queue, and can be released."""
import datetime as dt, json, pathlib, sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "social"))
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


def test_the_editor_is_sent_every_card_then_the_page(png, tmp_path):
    content, n = copyedit.images(cards(tmp_path), png)
    assert n == 2 and [c["text"] for c in content if c["type"] == "text"] == ["IMAGE 1 OF 2 IN THE POST:", "IMAGE 2 OF 2 IN THE POST:", "WEBSITE PAGE (not in the post):"]
    assert [c["type"] for c in content] == ["text", "image"] * 3
    assert copyedit.images(png)[1] == 1 and copyedit.images(None) == ([], 0)


def page_flaw(*a, **k):
    assert k.get("page")
    return {"verdict": "PASS", "story": "", "problems": [], "graphic_errors": [], "page_flaws": ["the bottom row is cut off"]}


def test_a_website_flaw_goes_on_record_and_the_post_goes_out(png, tmp_path, monkeypatch):
    monkeypatch.setattr(copyedit, "ask", page_flaw); monkeypatch.setattr(post, "ROOT", tmp_path)
    text, _, rep = post.copy_edit(TEXT, "nfl-x", {}, cards(tmp_path), "nfl-recap", page=png)
    assert text == TEXT and not held.path("nfl-x").exists() and rep["page_flaws"] == ["the bottom row is cut off"]
    monkeypatch.setattr(watch, "ROOT", tmp_path); now = dt.datetime.now(dt.timezone.utc)
    (tmp_path / "graphics/posted").mkdir(parents=True)
    (tmp_path / "graphics/posted/nfl-x.json").write_text(json.dumps({"x": "u", "bluesky": "u", "updated_at": now.isoformat(), "copy_editor": rep}))
    assert "WEBSITE: the post nfl-x is out" in watch.page_flaws(now)[0]
    png.write_bytes(png.read_bytes() + b"0"); assert watch.page_flaws(now) == []   # the page was redrawn


def test_a_wrong_card_holds_until_any_card_changes(png, tmp_path, monkeypatch):
    calls, cs = [], cards(tmp_path)
    monkeypatch.setattr(copyedit, "ask", fake(["home and away are swapped"], calls))
    for _ in range(2):
        with pytest.raises(SystemExit): post.copy_edit(TEXT, "nba-x", {}, cs, "nba-recap")
    assert len(calls) == 1 and held.blocked("nba-x", cs)
    cs[1].write_bytes(cs[1].read_bytes() + b"0"); assert not held.blocked("nba-x", cs)


def test_a_recap_hold_is_found_by_the_queue(tmp_path):
    cs = cards(tmp_path); cap = {"png": "page.png", "cards": [{"png": c.name} for c in cs]}
    assert held.shown(cap, tmp_path) == cs and held.shown({"png": "page.png"}, tmp_path) == tmp_path / "page.png"


def test_post_one_sends_what_goes_out(png, tmp_path, monkeypatch):
    cs, seen = cards(tmp_path), {}
    def stop(text, label, cap, img, kind, *a, **k): seen.update(img=img, **k); raise SystemExit("stop")
    monkeypatch.setattr(post, "copy_edit", stop); monkeypatch.setattr(post, "phone_cards", lambda k, d: [(c, "alt") for c in cs])
    for c, kind, want in ((cs, "nba-tonight", (cs, png)), ([], "nba-tonight", (png, None))):
        cs[:] = c
        with pytest.raises(SystemExit): post.post_one(png, TEXT, "alt", tmp_path / "m.json", False, kind=kind, date="2026-12-28")
        assert (seen["img"], seen["page"]) == want
