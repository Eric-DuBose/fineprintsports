"""Both platforms' limits are checked before either one posts, and a promo that never started is reported (Dec 30 2026)."""
import datetime as dt, json, pathlib, sys
import pytest
import yaml

pytest.importorskip("requests")
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "social"))
import post, watch   # noqa: E402

URL = "https://fineprintsports.substack.com/p/lions-at-bears-winner-takes-the-nfc"
WK17 = ("The Lions and Bears are both 12-3. Sunday's winner takes the NFC North, and the loser starts the playoffs on the road.\n\n"
        "My pick is in the new Fine Print, with all 32 teams ranked and why I'm taking a team that just lost 34-0.\n\n" + URL + "\n\n#OnePride #DaBears #NFL")


def test_the_week_17_promo_now_fits_bluesky_and_still_links_to_the_article():
    assert post.x_size(WK17) <= 280 and post.bsky_size(WK17) > 300   # what Bluesky refused
    text, links = post.bsky_fit(WK17)
    assert post.bsky_size(text) <= 300 and post.too_long(WK17) is None
    assert text.endswith("#OnePride #DaBears #NFL") and "just lost 34-0." in text
    f = [f for f in post.bsky_facets(text, links) if f["features"][0]["$type"].endswith("#link")]
    assert [x["features"][0]["uri"] for x in f] == [URL]
    i = f[0]["index"]; assert text.encode()[i["byteStart"]:i["byteEnd"]].decode() in links


def test_a_caption_that_fits_is_left_alone():
    t = f"Short one.\n\n{URL}\n\n#NFL"
    assert post.bsky_fit(t) == (t, {})
    assert post.bsky_facets(t)[0]["features"][0]["uri"] == URL


def test_hashtags_give_way_before_words():
    t = "x" * 285 + ".\n\n#NFL #OnePride #DaBears"
    text, _ = post.bsky_fit(t)
    assert post.bsky_size(text) <= 300 and text.endswith("#NFL")


def test_too_long_for_either_platform_is_caught():
    assert "X allows 280" in post.too_long("x" * 281)
    assert "Bluesky" in post.too_long("fine", "x" * 301)
    assert post.too_long("x" * 280, "x" * 300) is None


@pytest.mark.parametrize("bsky", ["y" * 301 + ".", None])
def test_neither_platform_posts_when_one_would_refuse(tmp_path, monkeypatch, bsky):
    import signoff, league_check, fact_lock
    sent = []
    monkeypatch.setattr(post, "ROOT", tmp_path)
    monkeypatch.setattr(post, "x_post", lambda *a, **k: sent.append("x") or "https://x.com/i/status/1")
    monkeypatch.setattr(post, "bsky_post", lambda *a, **k: sent.append("bluesky") or "https://bsky.app/1")
    monkeypatch.setattr(post, "copy_edit", lambda text, label, cap, png, kind, text_bsky=None, *a, **k: (text, text_bsky, {}))
    monkeypatch.setattr(post, "reviewed", lambda *a, **k: None)
    monkeypatch.setattr(league_check, "gate", lambda *a, **k: None)
    monkeypatch.setattr(fact_lock, "last_look", lambda kind, stem, day, cap, texts, cards: (texts, cards, None))
    monkeypatch.setattr(signoff, "start", lambda *a, **k: None); monkeypatch.setattr(signoff, "sign", lambda *a, **k: {})
    go = lambda: post.post_one(tmp_path / "p.png", "Fine on X.", "alt", tmp_path / "graphics/posted/promo-t.json", False, text_bsky=bsky, cap={}, kind="promo")
    if bsky:
        with pytest.raises(SystemExit, match="Bluesky"): go()
        assert sent == []
    else:
        go(); assert sent == ["x", "bluesky"]


# ---------- a promo whose merge message said "skip ci"
def promo(root, name, day):
    (root / "graphics/promo").mkdir(parents=True, exist_ok=True); (root / "graphics/posted").mkdir(parents=True, exist_ok=True)
    (root / f"graphics/promo/{name}.json").write_text(json.dumps({"date": day}))


def test_a_promo_that_never_started_is_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(watch, "ROOT", tmp_path); now = dt.datetime(2026, 12, 31, 1, 0, tzinfo=dt.timezone.utc)   # 8 PM ET, Dec 30
    promo(tmp_path, "late", "2026-12-30"); promo(tmp_path, "old", "2026-12-24")
    ago = lambda m: lambda f: now - dt.timedelta(minutes=m)
    out = watch.promos(now, ago(25))
    assert len(out) == 1 and "promo late" in out[0] and "X and Bluesky" in out[0]
    assert watch.promos(now, ago(5)) == []   # its run may still be in the queue
    (tmp_path / "graphics/posted/promo-late.json").write_text(json.dumps({"x": "u", "bluesky": "u"}))
    assert watch.promos(now, ago(25)) == []


def test_no_job_leaves_a_skip_note_on_a_pull_request_branch():
    """GitHub copies commit titles into a squash message, and "[skip ci]" there stops the post the merge should start."""
    for f in (ROOT / ".github/workflows").glob("*.yml"):
        t = f.read_text(); on = yaml.safe_load(t).get(True) or {}
        push = (on.get("push") or {}) if isinstance(on, dict) else {}
        if "claude/**" in (push.get("branches") or []) and 'HEAD:${GITHUB_REF_NAME}' in t:
            assert "[skip ci]" not in t, f.name
