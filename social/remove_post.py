"""Take one post down for good: delete it on X and Bluesky and keep its record, marked, so nothing posts it again.

    python social/remove_post.py 2026-12-28-tonight      (a name in graphics/posted; run by .github/workflows/nhl-preview-redo.yml, action "remove")

By hand only, on Eric's word (first use Dec 28 2026: the Tonight page had home and away backwards). To take a preview down and
post it again, use unpost.py.
"""
import datetime as dt, json, os, pathlib, sys
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "social"))
import post   # noqa: E402


def links(d, name):
    """This platform's posts in a record, replies first."""
    return [d[k] for k in (f"{name}_reply", name) if isinstance(d.get(k), str) and d[k].startswith("http")]


def main():
    mark = ROOT / f"graphics/posted/{sys.argv[1]}.json"
    d = json.loads(mark.read_text())
    gone, bad = d.setdefault("removed", {}), []
    xs = [u for u in links(d, "x") if u not in gone]
    bs = [u for u in links(d, "bluesky") if u not in gone]
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    if bs:
        s = requests.post(f"{post.BSKY}/com.atproto.server.createSession", timeout=30,
                          json={"identifier": os.environ["BSKY_HANDLE"], "password": os.environ["BSKY_APP_PASSWORD"]})
        s.raise_for_status(); s = s.json()
        for u in bs:
            r = requests.post(f"{post.BSKY}/com.atproto.repo.deleteRecord", timeout=30, headers={"Authorization": f"Bearer {s['accessJwt']}"},
                              json={"repo": s["did"], "collection": "app.bsky.feed.post", "rkey": u.rstrip("/").rsplit("/", 1)[-1]})
            print(f"[Bluesky] delete {u}: {r.status_code} {r.text[:120]}")
            if r.ok: gone[u] = now
            else: bad.append(u)
    if xs:
        at, err = post.x_token()
        if err: print(f"X sign-in failed: {err}"); bad += xs; xs = []
        for u in xs:
            r = requests.delete(f"{post.X_API}/tweets/{u.rsplit('/', 1)[-1]}", headers={"Authorization": f"Bearer {at}"}, timeout=30)
            print(f"[X] delete {u}: {r.status_code} {r.text[:120]}")
            if r.status_code in (200, 404): gone[u] = now
            else: bad.append(u)
    mark.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")
    if bad: sys.exit(f"could not delete: {bad}")
    print(f"removed {len(gone)} posts of {mark.stem}")


if __name__ == "__main__":
    main()
