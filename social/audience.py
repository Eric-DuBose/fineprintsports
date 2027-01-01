"""Weekly audience scoreboard: which kinds of posts people see and answer, on X and Bluesky (Eric, Dec 24 2026).

    python social/audience.py [--now ISO] [--no-x]      writes logs/audience/<date>.md and data/audience/*.csv
(posts.csv has one line per post)

Reads the past week's posts, each at least two days old so late likes are in, and groups them by type from the records in
graphics/posted/. A post with no record is one Eric wrote himself. Replies and reposts are left out, except the recaps that reply
under their own preview in the Game of the Night test: those are read by id and get a type of their own. It posts nothing.

Cost. Bluesky's public reads are free. X charges for each post read: $0.001 when the account owns the developer app, $0.005
otherwise, plus $0.010 for the account's own profile (follower count). Eric's cap is $5 a month (Dec 24 2026). Every read is
counted at the higher price in data/audience/x_spend.csv, and x_budget() returns zero before the cap can be passed.

The X sign-in is single use, so it goes through post.x_token(), which proves the new code can be saved before it uses the old
one. X is read once a week at most, only between 4:30 and 9:30 AM ET when nothing is due to post, and never from a pull request.
"""
import argparse, collections, csv, datetime as dt, json, pathlib, re, statistics, sys
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "social"))
ET, UTC = ZoneInfo("America/New_York"), dt.timezone.utc
DATA, LOGS = ROOT / "data/audience", ROOT / "logs/audience"
HANDLE = "fineprintsports.bsky.social"
BSKY = "https://public.api.bsky.app/xrpc"
CAP, POST_READ, USER_READ, MAX_POSTS = 5.00, 0.005, 0.010, 200   # dollars a month, dollars a read, posts a week
DAYS, SETTLE = 7, 2
MIN_POSTS = 5   # a type needs this many posts before it can be called best or worst
KINDS = [  # record name in graphics/posted, post type; the first match wins
    (r"^(promo|scheduled-substack)-", "Substack promo"), (r"_scorecard$", "NFL Scorecard"), (r"^nfl-.*_preview$", "NFL single-game preview"),
    (r"^nfl-", "NFL recap"), (r"^nhl-preview-", "NHL preview"), (r"^nhl-game-", "NHL recap"), (r"^nba-", "NBA recap"),
    (r"-nba-standings$", "NBA standings"), (r"-nba-tonight$", "NBA Tonight"), (r"-nfl-standings$", "NFL standings"),
    (r"-nfl-schedule$", "NFL weekly preview"), (r"-nfl-odds$", "NFL Super Bowl odds"), (r"-nfl-clinch$", "NFL clinch card"),
    (r"^scheduled-playoff-", "NFL playoff picture"), (r"^scheduled-nhl-", "NHL breaking news"), (r"^scheduled-nba-", "NBA breaking news"), (r"-nhl-special$", "NHL special"), (r"-standings$", "NHL standings"), (r"-tonight$", "NHL Tonight")]
OWN = "Written by Eric"
IN_THREAD = " in a thread"   # added to the type of a recap posted as a reply under its preview


def kind(name):
    return next((k for pat, k in KINDS if re.search(pat, name)), "Other")


def records():
    """Post id (the last part of its link) to (post type, our own replies under it), for every post our own runs made. A thread
    is a list of links, each one a reply to the one before, and those replies are ours, not the audience's. A recap posted under its
    preview (Game of the Night test) is ours too, so it counts as our own reply on the preview."""
    out, under = {}, {(r["preview"], r["platform"]) for r in thread_recaps()}
    for f in (ROOT / "graphics/posted").glob("*.json"):
        try: d = json.loads(f.read_text())
        except json.JSONDecodeError: continue
        for p in ("x", "bluesky"):
            v = d.get(p)
            v = [u for u in (v if isinstance(v, list) else [v]) if isinstance(u, str) and u.startswith("http")]
            k = kind(f.stem) + (IN_THREAD if d.get(f"{p}_thread") else "")
            for i, u in enumerate(v):
                ours = int(i < len(v) - 1 or bool(d.get(f"{p}_reply"))) + int(i == 0 and (f.stem, p) in under)   # a recap replies to the first part
                out[u.rstrip("/").rsplit("/", 1)[-1]] = (k, ours)
    return out


def thread_recaps():
    """Recaps that went out as a reply under their preview, one line per platform: {platform, id, preview}. Both sites leave replies out
    of the list of an account's posts, so these have to be asked for by id."""
    out = []
    for f in (ROOT / "graphics/posted").glob("*-game-*.json"):
        try: d = json.loads(f.read_text())
        except json.JSONDecodeError: continue
        for p in ("x", "bluesky"):
            if d.get(f"{p}_thread") and isinstance(d.get(p), str) and d[p].startswith("http"):
                out.append(dict(platform=p, id=d[p].rstrip("/").rsplit("/", 1)[-1], preview=f.stem.replace("-game-", "-preview-")))
    return out


def x_time(i):
    """When an X post went out, from its id, so nothing is paid to find out."""
    return dt.datetime.fromtimestamp(((int(i) >> 22) + 1288834974657) / 1000, UTC)


def x_threads(start, end):
    return sorted(r["id"] for r in thread_recaps() if r["platform"] == "x" and start <= x_time(r["id"]) < end)


def names():
    """Post id to the record it came from in graphics/posted, which names the game or the day."""
    out = {}
    for f in (ROOT / "graphics/posted").glob("*.json"):
        try: d = json.loads(f.read_text())
        except json.JSONDecodeError: continue
        for v in (d.get("x"), d.get("bluesky")):
            out.update({u.rstrip("/").rsplit("/", 1)[-1]: f.stem for u in (v if isinstance(v, list) else [v]) if isinstance(u, str) and u.startswith("http")})
    return out


def row(i, types, views, likes, replies, reposts):
    k, ours = types.get(i, (OWN, 0))
    return dict(id=i, kind=k, views=views, likes=likes, replies=max(replies - ours, 0), reposts=reposts)


def window(now):
    """Whole ET days: the 7 days that ended two days ago."""
    end = dt.datetime.combine(now.astimezone(ET).date() - dt.timedelta(days=SETTLE - 1), dt.time(), ET)
    return end - dt.timedelta(days=DAYS), end


def get(url, headers=None, **params):
    import requests
    r = requests.get(url, headers=headers, params=params, timeout=30)
    if not r.ok: raise RuntimeError(f"{url.split('/')[2]} answered {r.status_code}: {r.text[:200]}")
    return r.json()


def bluesky(start, end, types):
    rows, cur = [], None
    for _ in range(20):
        d = get(f"{BSKY}/app.bsky.feed.getAuthorFeed", actor=HANDLE, filter="posts_no_replies", limit=100, **({"cursor": cur} if cur else {}))
        old = False
        for it in d.get("feed", []):
            p = it["post"]
            if it.get("reason") or p["author"]["handle"] != HANDLE: continue   # a repost or a pinned copy
            t = dt.datetime.fromisoformat(p["record"]["createdAt"].replace("Z", "+00:00"))
            if t < start: old = True
            elif t < end:
                i = p["uri"].rsplit("/", 1)[-1]
                rows.append(row(i, types, None, p.get("likeCount", 0), p.get("replyCount", 0), p.get("repostCount", 0) + p.get("quoteCount", 0)))
        cur = d.get("cursor")
        if old or not cur: break
    me = get(f"{BSKY}/app.bsky.actor.getProfile", actor=HANDLE)
    ids = [r["id"] for r in thread_recaps() if r["platform"] == "bluesky"]
    for k in range(0, len(ids), 25):   # 25 is the most Bluesky gives at once; reads are free
        for p in get(f"{BSKY}/app.bsky.feed.getPosts", uris=[f"at://{me['did']}/app.bsky.feed.post/{i}" for i in ids[k:k + 25]])["posts"]:
            if start <= dt.datetime.fromisoformat(p["record"]["createdAt"].replace("Z", "+00:00")) < end:
                rows.append(row(p["uri"].rsplit("/", 1)[-1], types, None, p.get("likeCount", 0), p.get("replyCount", 0), p.get("repostCount", 0) + p.get("quoteCount", 0)))
    return rows, me["followersCount"]


def spend(path=None):
    path = path or DATA / "x_spend.csv"
    return list(csv.DictReader(path.open())) if path.exists() else []


def x_budget(now, rows):
    """How many posts X may be asked for today, and why it is zero when it is."""
    today = now.astimezone(ET)
    if not dt.time(4, 30) <= today.time() <= dt.time(9, 30): return 0, "X is read only between 4:30 and 9:30 AM ET, when nothing is due to post"
    if any((today.date() - dt.date.fromisoformat(r["date"])).days < 6 for r in rows): return 0, "X was already read in the past week"
    left = CAP - sum(float(r["counted_usd"]) for r in rows if r["date"][:7] == f"{today:%Y-%m}") - USER_READ
    n = min(MAX_POSTS, int(left / POST_READ + 1e-9))
    return (n, "") if n >= 10 else (0, f"the ${CAP:.0f} monthly cap is reached")   # X's smallest page is 5 posts


def x_row(p, types):
    m = p["public_metrics"]
    return row(p["id"], types, m.get("impression_count"), m["like_count"], m["reply_count"], m["retweet_count"] + m.get("quote_count", 0))


def x_read_ids(ids, types, headers, note):
    """Posts by id, at the same price each as the list of posts."""
    from post import X_API
    rows = []
    for k in range(0, len(ids), 100):
        part = ids[k:k + 100]; note(len(part), 0)
        rows += [x_row(p, types) for p in get(f"{X_API}/tweets", headers, ids=",".join(part), **{"tweet.fields": "public_metrics"}).get("data", [])]
    return rows


def x_read(start, end, types, n, headers, note):
    """note(posts, users) is called before each request with the most it can bill, so a crash never hides a cost."""
    from post import X_API
    note(0, 1)
    me = get(f"{X_API}/users/me", headers, **{"user.fields": "public_metrics"})["data"]
    rows, tok = [], None
    z = lambda t: t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    while n >= 5:
        k = min(100, n); note(k, 0); n -= k
        d = get(f"{X_API}/users/{me['id']}/tweets", headers, max_results=k, start_time=z(start), end_time=z(end), exclude="replies,retweets",
                **{"tweet.fields": "public_metrics"}, **({"pagination_token": tok} if tok else {}))
        rows += [x_row(p, types) for p in d.get("data", [])]
        tok = d.get("meta", {}).get("next_token")
        if not tok: return rows, me["public_metrics"]["followers_count"], False
    return rows, me["public_metrics"]["followers_count"], True   # more posts than we may read: the newest are in


def summary(rows):
    """One line per post type, the strongest first: views per post on X, likes, replies and reposts per post on Bluesky."""
    by = collections.defaultdict(list)
    for r in rows: by[r["kind"]].append(r)
    out = []
    for k, rs in by.items():
        v = [r["views"] for r in rs if r["views"] is not None]; act = [r["likes"] + r["replies"] + r["reposts"] for r in rs]
        out.append(dict(kind=k, posts=len(rs), views=statistics.median(v) if v else None, acts=sum(act) / len(rs),
                        replies=sum(r["replies"] for r in rs), rate=1000 * sum(act) / sum(v) if v and sum(v) else None))
    return sorted(out, key=lambda r: (-(r["views"] or 0), -r["acts"], r["kind"]))


def section(name, rows, followers, before, note=""):
    L = [f"## {name}", ""]
    if followers is not None:
        L += [f"Followers: {followers:,}" + (f" ({followers - before[1]:+,} since {before[0]})" if before else " (first reading)"), ""]
    if note: L += [note, ""]
    if not rows: return L + ["No posts read.", ""]
    S = summary(rows); x = any(r["views"] is not None for r in S)
    L += ["| Post type | Posts | " + ("Typical views | " if x else "") + "Likes, replies and reposts per post | Replies in all" + (" | Per 1,000 views" if x else "") + " |",
          "|---|" + "---|" * (5 if x else 3)]
    for r in S:
        L.append(f"| {r['kind']} | {r['posts']} | " + (f"{r['views']:,.0f} | " if x else "") + f"{r['acts']:.1f} | {r['replies']}" + (f" | {r['rate'] or 0:.1f}" if x else "") + " |")
    big = [r for r in S if r["posts"] >= MIN_POSTS and r["kind"] not in (OWN, "Other")]
    if len(big) >= 2:
        val = (lambda r: r["views"]) if x else (lambda r: r["acts"])
        big.sort(key=val); word = "views on a typical post" if x else "likes, replies and reposts per post"
        L += ["", f"Best: {big[-1]['kind']} ({val(big[-1]):,.{0 if x else 1}f} {word}). Weakest: {big[0]['kind']} ({val(big[0]):,.{0 if x else 1}f}). Types with {MIN_POSTS} or more posts."]
    return L + [""]


def videos(end, path=None):
    """The newest reading of each TikTok and Instagram video from the past two weeks. Readings are typed into videos.csv by hand."""
    path = path or DATA / "videos.csv"; new = {}
    for r in csv.DictReader(path.open()) if path.exists() else []:
        at, key = dt.datetime.fromisoformat(r["read_at"]), (r["platform"], r["video"])
        if end - dt.timedelta(days=14) <= at <= end and (key not in new or at > new[key][0]): new[key] = (at, r)
    if not new: return []
    L = ["## TikTok and Instagram videos", "", "| Video | App | Posted | Read | Views | Likes | Comments | Saves |", "|---|---|---|---|---|---|---|---|"]
    for at, r in sorted(new.values(), key=lambda x: (x[1]["video"], x[1]["platform"])):
        L.append(f"| {r['video']} | {r['platform']} | {r['posted']} | {at.astimezone(ET):%b %-d, %-I:%M %p} | " + " | ".join(r[k] or "not read" for k in ("views", "likes", "comments", "saves")) + " |")
    return L + [""]


def append(path, row):
    path.parent.mkdir(parents=True, exist_ok=True); new = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row), lineterminator="\n")
        if new: w.writeheader()
        w.writerow(row)


def last_followers(platform, day):
    f = DATA / "followers.csv"
    rows = [r for r in csv.DictReader(f.open()) if r["platform"] == platform and r["date"] < day] if f.exists() else []
    return (rows[-1]["date"], int(rows[-1]["followers"])) if rows else None


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--now"); ap.add_argument("--no-x", action="store_true"); a = ap.parse_args(argv)
    now = dt.datetime.fromisoformat(a.now) if a.now else dt.datetime.now(UTC)
    day, (start, end), types, bad = str(now.astimezone(ET).date()), window(now), records(), []
    L = [f"# Audience scoreboard, {start:%b %-d} to {end - dt.timedelta(days=1):%b %-d, %Y}", ""]

    def one(name, key, read, note=""):
        before = last_followers(key, day)
        rows, fol = read()
        append(DATA / "followers.csv", dict(date=day, platform=key, followers=fol))
        rec = names()
        for r in rows:   # every post on its own line, for the card order look back on Jan 21 2027; these reads are already paid for
            append(DATA / "posts.csv", dict(week_ending=str(end.date() - dt.timedelta(days=1)), platform=key, id=r["id"], record=rec.get(r["id"], ""), kind=r["kind"],
                                            views="" if r["views"] is None else r["views"], likes=r["likes"], replies=r["replies"], reposts=r["reposts"]))
        for r in summary(rows):
            append(DATA / "weekly.csv", dict(week_ending=str(end.date() - dt.timedelta(days=1)), platform=key, kind=r["kind"], posts=r["posts"], median_views="" if r["views"] is None else r["views"],
                                             actions_per_post=round(r["acts"], 2), replies=r["replies"]))
        L.extend(section(name, rows, fol, before, note))

    def x_side():
        n, why = x_budget(now, spend())
        if a.no_x or not n:
            L.extend(["## X", "", f"Not read this time: {'left out of this run' if a.no_x else why}.", ""]); return
        import post
        at, err = post.x_token()
        if err: raise RuntimeError(f"X sign-in failed: {err}")
        used = collections.Counter()
        def note(posts, users): used["p"] += posts; used["u"] += users
        cut, missed, head = [], [], {"Authorization": f"Bearer {at}"}
        ids = x_threads(start, end)[:n - 5]   # held back from n first, so the cap covers both reads
        def read():
            rows, fol, more = x_read(start, end, types, n - len(ids), head, note)
            if more: cut.append(1)
            try: got = x_read_ids(ids, types, head, note) if ids else []
            except Exception as e:  # noqa: BLE001  the posts already paid for are kept
                got = []; print(f"::error::thread recaps not read: {str(e)[:300]}")
            if len(got) < len(ids): missed.append(len(ids) - len(got))
            return rows + got, fol
        try:
            one("X", "x", read)
        finally:
            append(DATA / "x_spend.csv", dict(date=day, posts=used["p"], users=used["u"], counted_usd=f"{used['p'] * POST_READ + used['u'] * USER_READ:.3f}"))
        if missed: L.extend([f"Recaps posted in a thread that could not be read: {missed[0]} of {len(ids)}.", ""])
        if cut: L.extend([f"Only the newest {n - len(ids)} posts were read, to stay under the ${CAP:.0f} cap.", ""])
        m = sum(float(r["counted_usd"]) for r in spend() if r["date"][:7] == day[:7])
        L.extend([f"X reads this month, counted at the highest price: ${m:.2f} of ${CAP:.0f}.", ""])

    for name, go in (("Bluesky", lambda: one("Bluesky", "bluesky", lambda: bluesky(start, end, types), "Bluesky does not share view counts.")), ("X", x_side)):
        try: go()
        except Exception as e:  # noqa: BLE001  one platform's trouble never hides the other
            bad.append(name); L.extend([f"## {name}", "", f"Not read: {type(e).__name__}: {str(e)[:300]}", ""]); print(f"::error::{name} not read: {str(e)[:300]}")
    try: L += videos(now)
    except Exception as e:  # noqa: BLE001  a mistyped reading never costs the rest of the scoreboard
        L += ["## TikTok and Instagram videos", "", f"Not read: {type(e).__name__}: {str(e)[:300]}", ""]; print(f"::warning::videos.csv not read: {str(e)[:300]}")
    L += ["Post types run at different hours and in different sports, so a gap between two of them is a lead to test, not proof. "
          "Substack is not included: Eric sends that count."]
    LOGS.mkdir(parents=True, exist_ok=True); (LOGS / f"{day}.md").write_text("\n".join(L) + "\n"); print("\n".join(L))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
