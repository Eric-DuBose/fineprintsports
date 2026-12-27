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
