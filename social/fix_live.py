"""Correct the caption of one post in a live NHL preview thread, on X and Bluesky, without leaving the thread broken.

    FIX_TEXT="new caption" python social/fix_live.py GAME_ID POST_NUMBER [--dry]
    python social/fix_live.py --scan DATE          read back every post from DATE on (both platforms) and flag leftover editor text

Run by .github/workflows/nhl-preview-redo.yml, with the thread's cards downloaded to out/preview/.
X:       edits the post in place (new version, replies stay attached). If X refuses the edit, every image is uploaded
         first, then the whole X thread is taken down (newest first) and posted again in order.
Bluesky: has no edits. The whole thread is posted again with its own images, then the old one is deleted.
graphics/posted/nhl-preview-<GAME_ID>.json is rewritten after every step, so nothing can post twice.
"""
import datetime as dt, json, os, pathlib, sys
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "social"))
import post                                   # noqa: E402
from copycheck import problems                # noqa: E402


def x_headers():
    at, err = post.x_token()
    if err:
        raise RuntimeError(f"X sign-in failed: {err}")
    return {"Authorization": f"Bearer {at}"}


def bsky():
    s = requests.post(f"{post.BSKY}/com.atproto.server.createSession", timeout=30,
                      json={"identifier": os.environ["BSKY_HANDLE"], "password": os.environ["BSKY_APP_PASSWORD"]})
    s.raise_for_status(); s = s.json()
    return s, {"Authorization": f"Bearer {s['accessJwt']}"}


def fix_x(d, n, text, thread, save, dry):
    h = x_headers()
    ids = [u.rsplit("/", 1)[-1] for u in d["x"]]
    lookup = [i for i in ids if i]
    r = requests.get(f"{post.X_API}/tweets", headers=h, timeout=30,
                     params={"ids": ",".join(lookup), "tweet.fields": "edit_controls,public_metrics,text"})
    print("[X] live now:", r.status_code, r.text[:3000])
    r.raise_for_status()
    live = {t["id"]: t["text"] for t in r.json().get("data", [])}
    if dry: return
    if len(live) == len(ids) and live[ids[n - 1]].startswith(text):
        print("[X] already correct"); return
    if ids[n - 1] in live and edit_x(h, d, n, text, thread, ids, save): return
    repost_x(h, d, n, text, thread, ids, live, save)


def edit_x(h, d, n, text, thread, ids, save):
    """True when X edited the post in place; False when it refused."""
    p = thread["posts"][n - 1]
    pics = [(p["png"], p["alt"])] + ([(p["png2"], p.get("alt2") or p["alt"])] if p.get("png2") else []) + list(p.get("more", []))
    r = requests.post(f"{post.X_API}/tweets", headers=h, timeout=30, json={
        "text": text, "edit_options": {"previous_post_id": ids[n - 1]},
        "media": {"media_ids": [upload(h, *im) for im in pics]}})
    print("[X] edit:", r.status_code, r.text[:500])
    if r.ok and r.json().get("data", {}).get("id"):
        d["x"][n - 1] = f"https://x.com/i/status/{r.json()['data']['id']}"; save(); return True
    if r.ok or r.status_code >= 500:   # an empty answer or a server error: the edit may have gone through: never repost on a guess
        raise RuntimeError("X did not say whether the edit went through; look before trying again")
    return False


def repost_x(h, d, n, text, thread, ids, live, save):
    """The post can't be edited, or is gone and left its replies hanging: upload every image, take down what is left
    of the thread (newest first) and post it again in order. Stops if someone already reposted it by hand."""
    me = requests.get(f"{post.X_API}/users/me", headers=h, timeout=30); me.raise_for_status()
    r = requests.get(f"{post.X_API}/users/{me.json()['data']['id']}/tweets", headers=h, timeout=30, params={"max_results": 20}); r.raise_for_status()
    first, tags = text.split("\n")[0], text.split("\n")[-1]
    again = [t["id"] for t in r.json().get("data", []) if t["id"] not in ids and tags in t["text"] and (first in t["text"] or int(t["id"]) > int(max(live or ids)))]
    if again: raise RuntimeError(f"this game already has another live post: {again}")
    texts = [text if i == n else c["after"] for i, c in enumerate(d["copy_editor"], 1)]
    media = []
    for q in thread["posts"]:
        media.append([upload(h, *im) for im in [(q["png"], q["alt"])] + ([(q["png2"], q.get("alt2") or q["alt"])] if q.get("png2") else []) + list(q.get("more", []))])
    assert len(texts) == len(media) == len(ids)
    for tid in reversed(ids):
        if tid not in live:
            d["x"].pop(); d["x_done"] = False; save(); continue
        r = requests.delete(f"{post.X_API}/tweets/{tid}", headers=h, timeout=30)
        print(f"[X] delete {tid}: {r.status_code} {r.text[:120]}")
        if r.status_code not in (200, 404):
            raise RuntimeError(f"could not delete X post {tid}")
        d["x"].pop(); d["x_done"] = False; save()
    for t, m in zip(texts, media):
        body = {"text": t, "media": {"media_ids": m}}
        if d["x"]: body["reply"] = {"in_reply_to_tweet_id": d["x"][-1].rsplit("/", 1)[-1]}
        r = requests.post(f"{post.X_API}/tweets", headers=h, timeout=30, json=body)
        print("[X] repost:", r.status_code, r.text[:300]); r.raise_for_status()
        d["x"].append(f"https://x.com/i/status/{r.json()['data']['id']}"); save()
    d["x_done"] = True; save()


def upload(h, png, alt):
    mid = post.x_upload(h, ROOT / png)
    requests.post(f"{post.X_API}/media/metadata", headers=h, timeout=30, json={"id": mid, "metadata": {"alt_text": {"text": alt[:1000]}}})
    return mid


def fix_bsky(d, n, text, save, dry):
    s, h = bsky()
    call = lambda m, **k: requests.request("GET" if "params" in k else "POST", f"{post.BSKY}/{m}", headers=h, timeout=30, **k)  # noqa: E731
    old = d["bsky_refs"]; recs = []
    for ref in old:
        repo, coll, rkey = ref["uri"].removeprefix("at://").split("/")
        r = call("com.atproto.repo.getRecord", params={"repo": repo, "collection": coll, "rkey": rkey}); r.raise_for_status()
        recs.append(r.json()["value"])
    r = call("app.bsky.feed.getPosts", params={"uris": [o["uri"] for o in old]})
    if r.ok:
        for v in r.json()["posts"]: print("[Bluesky] live now:", v["uri"], {k: v.get(k) for k in ("likeCount", "replyCount", "repostCount", "quoteCount")})
    if dry: return
    if recs[n - 1]["text"] == text:
        print("[Bluesky] already correct"); return
    new = []
    try:
        for i, rec in enumerate(recs, 1):
            t = text if i == n else rec["text"]
            rec = {**rec, "text": t, "facets": post.bsky_facets(t), "createdAt": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")}
            rec.pop("reply", None)
            if new: rec["reply"] = {"root": new[0], "parent": new[-1]}
            r = call("com.atproto.repo.createRecord", json={"repo": s["did"], "collection": "app.bsky.feed.post", "record": rec})
            r.raise_for_status(); new.append({"uri": r.json()["uri"], "cid": r.json()["cid"]})
            print(f"[Bluesky] reposted {i}/{len(recs)}: {new[-1]['uri']}")
        gone, new_ok = old, True
    except Exception:
        gone, new_ok = new, False   # half a new thread is worse than the old one: remove the half
        raise
    finally:
        for ref in reversed(gone):
            repo, coll, rkey = ref["uri"].removeprefix("at://").split("/")
            r = call("com.atproto.repo.deleteRecord", json={"repo": repo, "collection": coll, "rkey": rkey})
            print(f"[Bluesky] delete {rkey}: {r.status_code} {r.text[:120]}")
        if new_ok:
            d["bsky_refs"] = new
            d["bluesky"] = [f"https://bsky.app/profile/{s['handle']}/post/{o['uri'].rsplit('/', 1)[-1]}" for o in new]; save()


def scan(day):
    """Read back what is really live, not what our records say."""
    s, h = bsky(); bad = 0
    r = requests.get(f"{post.BSKY}/app.bsky.feed.getAuthorFeed", headers=h, timeout=30, params={"actor": s["did"], "limit": 100}); r.raise_for_status()
    live = [("Bluesky", f["post"]["uri"], f["post"]["record"]["text"], f["post"]["record"]["createdAt"]) for f in r.json()["feed"]]
    h = x_headers()   # the account's own timeline, so a post made or removed by hand shows up too
    me = requests.get(f"{post.X_API}/users/me", headers=h, timeout=30); me.raise_for_status()
    r = requests.get(f"{post.X_API}/users/{me.json()['data']['id']}/tweets", headers=h, timeout=30, params={
        "max_results": 100, "start_time": f"{day}T05:00:00Z", "tweet.fields": "created_at,conversation_id,referenced_tweets,edit_history_tweet_ids,note_tweet"})
    r.raise_for_status()
    for t in r.json().get("data", []):
        up = [q["id"] for q in t.get("referenced_tweets", []) if q["type"] == "replied_to"]
        live.append(("X", f"{t['id']} thread {t['conversation_id']} under {up or '-'}", t["text"], t["created_at"]))
    for name, i, t, at in sorted(live, key=lambda v: v[3]):
        if at < day: continue
        why = [p for p in problems(t) if name == "Bluesky" or not any(k in p for k in ("over length", "finished sentence"))]
        bad += bool(why); print(f"{'!!' if why else 'ok'} {name} {at[:16]} {i} {t!r} {why or ''}")
    print(f"scan: {bad} flagged")


def main():
    if sys.argv[1] == "--scan": return scan(sys.argv[2])
    gid, n, text, dry = sys.argv[1], int(sys.argv[2]), os.environ["FIX_TEXT"].replace("\\n", "\n").strip(), "--dry" in sys.argv
    if problems(text) or post.no_mentions(text) != text or post.PICK_TALK.search(text): sys.exit(f"new caption fails the checks: {problems(text) or 'mention or pick'}")
    mark = ROOT / f"graphics/posted/nhl-preview-{gid}.json"
    d = json.loads(mark.read_text())
    if not (d.get("x_done") and d.get("bluesky_done")): sys.exit("thread is not fully posted; fix nothing")
    thread = next(t for t in (json.loads(f.read_text()) for f in (ROOT / "out/preview").glob("*/thread.json")) if str(t["game_id"]) == gid)
    if not 1 <= n <= len(thread["posts"]): sys.exit("no such post")
    save = lambda: mark.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")  # noqa: E731
    bad = []
    for name, fn in (("X", lambda: fix_x(d, n, text, thread, save, dry)), ("Bluesky", lambda: fix_bsky(d, n, text, save, dry))):
        try: fn()
        except Exception as e:  # noqa: BLE001  one platform failing must not stop the other
            print(f"[{name}] FAILED: {e!r} {getattr(getattr(e, 'response', None), 'text', '')[:300]}"); bad.append(name)
    if not dry:
        d["copy_editor"][n - 1].update(after=text, corrected_at=dt.datetime.now(dt.timezone.utc).isoformat()); save()
    if bad: sys.exit(f"failed: {bad}")


if __name__ == "__main__":
    main()
