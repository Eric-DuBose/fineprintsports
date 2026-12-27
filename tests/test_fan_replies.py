"""The reply list shows Eric what fans said and we have not answered. It can only read."""
import datetime as dt, pathlib, sys
import yaml
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import fan_replies as F

NOW = dt.datetime(2026, 12, 28, 12, 0, tzinfo=dt.timezone.utc)


def post(who, i, hours_ago=1, **more):
    t = (NOW - dt.timedelta(hours=hours_ago)).isoformat().replace("+00:00", "Z")
    return dict(uri=f"at://did/app.bsky.feed.post/{i}", author={"handle": who}, indexedAt=t, record={"text": f"text {i}"}, **more)


def node(p, *replies):
    return dict(post=p, replies=list(replies))


def test_only_recent_unanswered_fan_replies_are_listed(monkeypatch):
    mine = post(F.HANDLE, "a", 5, replyCount=6, quoteCount=2)
    thread = node(mine,
                  node(post("fan1", "new")),
                  node(post("fan2", "old", 90)),
                  node(post("fan3", "done", 3), node(post(F.HANDLE, "ourreply", 2), node(post("fan3", "back", 1)))),
                  node(post(F.HANDLE, "ourthread")),
                  {"notFound": True})
    answers = {"app.bsky.feed.getAuthorFeed": {"feed": [{"post": mine}, {"post": post("other", "z"), "reason": {}}]},
               "app.bsky.feed.getPostThread": {"thread": thread},
               "app.bsky.feed.getQuotes": {"posts": [post("fan4", "quote", 2), post(F.HANDLE, "ownquote", 2)]}}
    monkeypatch.setattr(F, "get", lambda method, **k: answers[method])
    n, rows = F.collect(NOW, 48, 14)
    assert n == 1
    assert {(r["who"], r["how"], r["link"].rsplit("/", 1)[-1]) for r in rows} == {("fan1", "reply", "new"), ("fan3", "reply", "back"), ("fan4", "quote", "quote")}


def test_it_cannot_post_and_holds_no_secret():
    flow = (ROOT / ".github/workflows/fan-replies.yml").read_text()
    assert "secrets." not in flow and yaml.safe_load(flow)["permissions"] == {"contents": "read"}
    code = (ROOT / "scripts/fan_replies.py").read_text()
    assert "requests.post" not in code and "createRecord" not in code
