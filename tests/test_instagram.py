"""Instagram: nothing posts without Eric's approval of exactly that caption and those images, and nothing posts twice."""
import json, os, sys
import pytest
from PIL import Image
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "social"))
import instagram as ig

TEXT = "The Kings needed a shootout to beat Columbus last night.\n\n#GoKingsGo"


@pytest.fixture
def draft(tmp_path, monkeypatch):
    (tmp_path / "graphics/instagram").mkdir(parents=True); (tmp_path / "graphics/posted").mkdir()
    monkeypatch.setattr(ig, "ROOT", tmp_path); monkeypatch.setattr(ig.time, "sleep", lambda s: None)
    monkeypatch.setenv("GITHUB_SHA", "abc"); monkeypatch.delenv("IG_ACCESS_TOKEN", raising=False)
    def make(text=TEXT, n=2, size=(1080, 1350), approve=True):
        for i in range(n): Image.new("RGB", size, (i, 0, 0)).save(tmp_path / f"graphics/instagram/{i}.jpg")
        d = {"text": text, "images": [[f"{i}.jpg", f"Card {i}"] for i in range(n)]}
        f = tmp_path / "graphics/instagram/t.json"; f.write_text(json.dumps(d))
        if approve:
            d["approved"] = {"by": "Eric", "when": "2026-12-26", "fingerprint": ig.fingerprint(*ig.load("t"))}
            f.write_text(json.dumps(d))
        return tmp_path
    return make


@pytest.fixture
def meta(monkeypatch):
    log = []; state = {"live": [], "publish_fails": False}
    def call(method, path, **data):
        log.append((method, path, data))
        if path.endswith("/media") and method == "GET": return {"data": state["live"]}
        if path.endswith("/media_publish"):
            if state["publish_fails"]: raise ig.IGError("timeout")
            return {"id": "99"}
        if method == "POST": return {"id": str(len(log))}
        return {"username": ig.USERNAME, "status_code": "FINISHED", "permalink": "https://www.instagram.com/p/x/"}
    monkeypatch.setattr(ig, "call", call)
    return log, state


def published(log): return [x for x in log if x[1].endswith("/media_publish")]


def test_posts_an_approved_carousel_once(draft, meta):
    root = draft(); log, _ = meta
    ig.main(["post", "t", "--mode", "live"]); ig.main(["post", "t", "--mode", "live"])
    assert len(published(log)) == 1 and (root / "graphics/posted/instagram-t.json").exists()
    made = [d for m, p, d in log if m == "POST" and p.endswith("/media")]
    assert made[0]["image_url"].endswith("/abc/graphics/instagram/0.jpg") and made[0]["alt_text"] == "Card 0"
    assert made[-1]["media_type"] == "CAROUSEL" and made[-1]["caption"] == TEXT


def test_dry_run_never_calls_instagram(draft, meta):
    draft(); ig.main(["post", "t"]); assert not meta[0]


@pytest.mark.parametrize("change", ["none", "text", "image"])
def test_held_without_a_matching_approval(draft, meta, change):
    root = draft(approve=change != "none"); f = root / "graphics/instagram/t.json"
    if change == "text": f.write_text(f.read_text().replace("Columbus", "Dallas"))
    if change == "image": Image.new("RGB", (1080, 1350), "blue").save(root / "graphics/instagram/0.jpg")
    with pytest.raises(SystemExit, match="HELD"): ig.main(["post", "t", "--mode", "live"])
    assert not meta[0]


@pytest.mark.parametrize("kw, why", [
    ({"text": "Nice win for @someone last night."}, "@-tags"), ({"text": "A good night.\n\n#a #b #c #d #e #f"}, "hashtags"),
    ({"size": (1080, 1440)}, "bad size"), ({"n": 11}, "11 images"), ({"text": "They won because the"}, "dangling")])
def test_bad_drafts(draft, kw, why):
    draft(**kw); assert why in "; ".join(ig.problems(*ig.load("t")))


def test_long_caption_is_fine_here(draft):
    draft(text="The Kings won again. "
          "Nobody in Los Angeles expected a shootout to settle this one after a two goal lead. "
          "Columbus tied it with nine seconds left, and the building went quiet until the final attempt went in off the post for the home side "
          "in front of a crowd that had stayed on its feet all night long.\n\n#GoKingsGo")
    d, im = ig.load("t"); assert len(d["text"]) > 280 and not ig.problems(d, im)


def test_an_unclear_publish_is_not_repeated(draft, meta):
    draft(); log, state = meta; state["publish_fails"] = True
    with pytest.raises(SystemExit): ig.main(["post", "t", "--mode", "live"])
    assert len(published(log)) == 1


def test_a_lost_record_does_not_post_again(draft, meta):
    draft(); log, state = meta; state["live"] = [{"caption": TEXT, "permalink": "https://www.instagram.com/p/old/"}]
    ig.main(["post", "t", "--mode", "live"]); assert not published(log)


def test_the_token_stays_out_of_urls_and_errors(monkeypatch):
    seen = {}
    class R:
        ok = False; status_code = 400; text = ""
        def json(self): return {"error": {"message": "bad", "code": 190}}
    monkeypatch.setenv("IG_ACCESS_TOKEN", "SECRET")
    monkeypatch.setattr(ig.requests, "request", lambda m, u, **k: seen.update(url=u, **k) or R())
    with pytest.raises(ig.IGError) as e: ig.call("GET", "me", fields="id")
    assert "SECRET" not in str(e.value) + seen["url"] + str(seen["params"]) and seen["headers"]["Authorization"].endswith("SECRET")


def test_music_lookup_only_reads(meta, capsys, monkeypatch):
    log, _ = meta; real = ig.call
    monkeypatch.setattr(ig, "call", lambda m, p, **d: (log.append((m, p, d)), {"audio": [{"title": "Song", "display_artist": "Band", "duration_in_ms": 61000, "audio_id": "7"}]})[1] if p == "ig_audio" else real(m, p, **d))
    ig.main(["music", "Song, Other"])
    assert "Song by Band (61 s, id 7)" in capsys.readouterr().out
    assert [d.get("search_query") for _, p, d in log if p == "ig_audio"] == ["Song", "Other"]
    assert {m for m, _, _ in log} == {"GET"}
