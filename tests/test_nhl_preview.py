"""NHL game previews: which games post where and when, and the checks on the copy (Eric, Dec 22 2026)."""
import datetime as dt, json, pathlib, sys

import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "nhl/game"), str(ROOT / "social")]
import preview_thread as T, write_thread as WT   # noqa: E402

DAY, UTC = dt.date(2027, 1, 9), dt.timezone.utc
EVENING = dt.datetime(2027, 1, 10, 0, 0, tzinfo=UTC)   # 7 PM ET


@pytest.fixture
def slate(monkeypatch, tmp_path):
    """Twelve games at 7 PM and one at 10 PM; ids ending 01 to 05 are the featured ones. Records go to a scratch folder."""
    ids = [2026020700 + i for i in range(1, 14)]
    start = [pd.Timestamp(EVENING)] * 12 + [pd.Timestamp(EVENING) + pd.Timedelta(hours=3)]
    G = pd.DataFrame(dict(game_id=ids, away="AAA", home="BBB", state="FUT", start=start))
    monkeypatch.setattr(T, "games", lambda day: G)
    monkeypatch.setattr(T, "full_games", lambda day, *a: set(ids[:5]))
    monkeypatch.setattr(T, "ROOT", tmp_path)
    return ids


def built(root, gid, when, status="auto"):
    f = root / f"graphics/nhl/previews/{DAY}/{gid}.json"; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(dict(status=status, built_utc=when.isoformat())))


def posted(root, gid, when, **done):
    f = root / f"graphics/posted/nhl-preview-{gid}.json"; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(dict(updated_at=when.isoformat(), **done)))


def test_featured_on_both_the_rest_on_bluesky():
    own = {2026020701}
    assert T.platforms(2026020701, own) == ["x", "bluesky"]
    assert T.platforms(2026020702, own) == ["bluesky"]


@pytest.mark.parametrize("every", [15, 30])
def test_a_full_slate_all_posts_before_puck_drop(slate, tmp_path, every):
    now, seen = EVENING - dt.timedelta(minutes=T.OPEN_MIN), []
    while now < EVENING + dt.timedelta(hours=3):
        n = T.due(now)
        if n:
            ids, day = n.split(" "); assert day == str(DAY)
            ids = [int(i) for i in ids.split(",")]; assert len(ids) <= T.MAX_RUN
            for i in ids:
                built(tmp_path, i, now); posted(tmp_path, i, now, x_done=True, bluesky_done=True)
            seen += ids
        now += dt.timedelta(minutes=every)
    assert sorted(seen) == sorted(slate) and len(set(seen)) == len(seen)
    assert set(seen[:5]) == set(slate[:5])   # featured games first


def test_a_failed_game_waits_and_does_not_hold_up_the_rest(slate, tmp_path):
    now = EVENING - dt.timedelta(minutes=170)
    built(tmp_path, slate[0], now, status="failed")
    assert str(slate[0]) not in T.due(now + dt.timedelta(minutes=5))
    assert str(slate[0]) in T.due(now + dt.timedelta(minutes=26))


def test_one_platform_failed_is_due_again_right_away(slate, tmp_path):
    now = EVENING - dt.timedelta(minutes=170)
    built(tmp_path, slate[0], now); posted(tmp_path, slate[0], now + dt.timedelta(minutes=3), bluesky_done=True)
    assert not T.taken(slate[0], DAY, now + dt.timedelta(minutes=5))
    assert T.taken(slate[0], DAY, now + dt.timedelta(minutes=5), ["bluesky"])   # a Bluesky-only game is finished


def test_x_down_does_not_starve_the_bluesky_games(slate, tmp_path):
    """Dec 22 2026: X sign-in was down. The five featured games keep retrying X, and every other game still posts."""
    now, seen = EVENING - dt.timedelta(minutes=T.OPEN_MIN), set()
    while now < EVENING - dt.timedelta(minutes=T.CLOSE_MIN):
        for i in map(int, (T.due(now) or " ").split(" ")[0].split(",") if T.due(now) else []):
            seen.add(i); built(tmp_path, i, now); posted(tmp_path, i, now + dt.timedelta(minutes=2), bluesky_done=True)
        now += dt.timedelta(minutes=15)
    assert set(slate[:12]) <= seen


def draft():
    c = json.loads((ROOT / "nhl/game/previews/2026-12-12_PIT_at_TBL.thread.copy.json").read_text())
    return {**{k: c.get(k) or c[f"v2_{k}"] for k in WT.TEXT}, "little_keys": c["little_keys"], "post": c["post"]}


def test_copy_checks(monkeypatch):
    monkeypatch.setattr(WT, "known_numbers", lambda F: {str(i) for i in range(100)} | {"4.9"})
    assert WT.problems(draft(), {}) == []
    for text, why in (("Tampa Bay is the favorite tonight.", "names a pick"), ("Our model likes this one.", "process talk"),
                      ("Vasilevskiy has 555 saves.", "not in the facts"), ("Go #GoBolts tonight.", "no hashtags"),
                      ("Follow @someone tonight.", "no @"), ("", "is empty")):
        d = draft(); d["post"] = dict(text=text, text_bsky=text)
        assert any(why in p for p in WT.problems(d, {})), why
