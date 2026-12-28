"""The monthly total counts what X charges for our posts, and flags before the limit."""
import datetime as dt, json, pathlib, sys
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import spend as S

D = dt.date


def test_only_posts_our_runs_sent_to_x_cost_money(tmp_path):
    put = lambda name, **d: (tmp_path / f"{name}.json").write_text(json.dumps(d))
    put("one", x="https://x.com/i/status/1", updated_at="2026-12-02T03:00:00+00:00")   # still Dec 1 in ET
    put("thread", x=["https://x.com/i/status/2", "https://x.com/i/status/3"], updated_at="2026-12-05T18:00:00+00:00")
    put("by-hand", x="by hand (Eric)", updated_at="2026-12-05T18:00:00+00:00")
    put("bluesky", bluesky="https://bsky.app/x", updated_at="2026-12-05T18:00:00+00:00")
    assert sorted(S.x_posts(tmp_path)) == [D(2026, 12, 1), D(2026, 12, 5), D(2026, 12, 5)]


def test_total_and_pace():
    posts = [D(2026, 12, 20)] * 140 + [D(2026, 11, 30)] * 50   # 140 posts in the last 14 days is 10 a day
    now, end, n, x = S.month(D(2026, 12, 21), posts, [(D(2026, 12, 8), 1.0), (D(2026, 11, 8), 9.0)], 100, 5)
    assert n == 140 and x == pytest.approx(3.10) and now == pytest.approx(108.10)
    assert end == pytest.approx(now + 10 * 10 * S.POST)


@pytest.mark.parametrize("now,end,want", [(50, 74, "OK"), (50, 75, "HEADING"), (75, 80, "FLAG"), (99.99, 120, "FLAG"), (100, 100, "STOP")])
def test_status(now, end, want):
    assert S.status(now, end, 75, 100) == want
