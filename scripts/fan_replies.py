"""Reads what fans said back to us on Bluesky, for the reply list in Eric's Morning note (Eric, Dec 27 2026).

    python scripts/fan_replies.py [--hours 48] [--days 14]

Looks at our posts from the last --days days and prints every reply and quote post from the last --hours hours that we have not
answered, one JSON line each between the FAN REPLIES markers. The Storyteller picks the ones worth an answer and drafts them.
Eric approves each one and sends it himself from the app.

Reading Bluesky is free and needs no sign-in. This has no password and no way to post. It saves nothing to the repo.
"""
import argparse, datetime as dt, json

API = "https://public.api.bsky.app/xrpc"
HANDLE = "fineprintsports.bsky.social"
UTC = dt.timezone.utc


def get(method, **params):
    import requests
    r = requests.get(f"{API}/{method}", params=params, timeout=30)
    if not r.ok: raise RuntimeError(f"Bluesky answered {r.status_code} to {method}: {r.text[:200]}")
    return r.json()


def when(post):
    return dt.datetime.fromisoformat(post["indexedAt"].replace("Z", "+00:00"))


def link(post):
    return f"https://bsky.app/profile/{post['author']['handle']}/post/{post['uri'].rsplit('/', 1)[-1]}"


def ours(post):
    return post["author"]["handle"] == HANDLE


def line(post, about, how):
    return dict(how=how, who=post["author"]["handle"], name=post["author"].get("displayName", ""), when=post["indexedAt"], likes=post.get("likeCount", 0),
                text=post["record"].get("text", ""), link=link(post), our_post=about["record"].get("text", "")[:200], our_link=link(about))


def unanswered(node, about, since):
    """Walks one thread. A reply counts as answered when one of ours sits directly under it. Deleted and blocked posts have no
    "post" and are skipped."""
    out = []
    for r in node.get("replies") or []:
        p = r.get("post")
        if not p: continue
        answered = any(ours(c["post"]) for c in r.get("replies") or [] if c.get("post"))
        if not ours(p) and not answered and when(p) >= since: out.append(line(p, about, "reply"))
        out += unanswered(r, about, since)
    return out


def our_posts(start):
    """Our own posts since start, our replies included, because a fan can answer those too."""
    rows, cur = [], None
    for _ in range(20):
        d = get("app.bsky.feed.getAuthorFeed", actor=HANDLE, filter="posts_with_replies", limit=100, **({"cursor": cur} if cur else {}))
        feed = [i["post"] for i in d.get("feed", []) if not i.get("reason") and ours(i["post"])]
        rows += [p for p in feed if when(p) >= start]
        cur = d.get("cursor")
        if not cur or (feed and when(feed[-1]) < start): break
    return rows


def collect(now, hours, days):
    since, found = now - dt.timedelta(hours=hours), {}
    posts = our_posts(now - dt.timedelta(days=days))
    for p in posts:
        if p.get("replyCount"):
            for r in unanswered(get("app.bsky.feed.getPostThread", uri=p["uri"], depth=10, parentHeight=0)["thread"], p, since): found.setdefault(r["link"], r)
        if p.get("quoteCount"):
            for q in get("app.bsky.feed.getQuotes", uri=p["uri"], limit=100).get("posts", []):
                if not ours(q) and when(q) >= since: found.setdefault(link(q), line(q, p, "quote"))
    return len(posts), sorted(found.values(), key=lambda r: r["when"], reverse=True)


def main():
    a = argparse.ArgumentParser(); a.add_argument("--hours", type=int, default=48); a.add_argument("--days", type=int, default=14)
    a = a.parse_args()
    n, rows = collect(dt.datetime.now(UTC), a.hours, a.days)
    print(f"Read {n} of our Bluesky posts from the last {a.days} days. {len(rows)} unanswered in the last {a.hours} hours.")
    print("FAN REPLIES START")
    for r in rows: print(json.dumps(r).replace("##[", "## ["))   # GitHub reads "##[" in a log line as a command
    print("FAN REPLIES END")


if __name__ == "__main__":
    main()
