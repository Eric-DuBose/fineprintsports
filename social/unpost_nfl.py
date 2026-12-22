"""Take down one posted NFL game preview (X and Bluesky) and clear its record so it can be posted again.

    python social/unpost_nfl.py 2026_15_CLE_NYG_preview      (run by .github/workflows/nfl-preview-redo.yml)

Reads graphics/posted/nfl-<id>.json (X and Bluesky post links), deletes those posts, then removes the record.
Eric asked for this on Dec 20 2026 after a preview went out with a rewritten caption and another missed a key injury.
"""
import os, pathlib, sys, json
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "social"))
import post   # noqa: E402


def main():
    gid = sys.argv[1]
    mark = ROOT / f"graphics/posted/nfl-{gid}.json"
    if not mark.exists():
        sys.exit(f"no posted record for {gid}")
    d = json.loads(mark.read_text())
    bad = []
    if d.get("x"):
        tid = d["x"].rsplit("/", 1)[-1]
        at, err = post.x_token()
        if err:
            sys.exit(f"X sign-in failed: {err}")
        r = requests.delete(f"{post.X_API}/tweets/{tid}", headers={"Authorization": f"Bearer {at}"}, timeout=30)
        print(f"[X] delete {tid}: {r.status_code} {r.text[:120]}")
        if r.status_code not in (200, 404): bad.append(f"X {tid}")
    if d.get("bluesky"):
        rkey = d["bluesky"].rstrip("/").rsplit("/", 1)[-1]
        s = requests.post(f"{post.BSKY}/com.atproto.server.createSession", timeout=30,
                          json={"identifier": os.environ["BSKY_HANDLE"], "password": os.environ["BSKY_APP_PASSWORD"]})
        s.raise_for_status(); s = s.json()
        r = requests.post(f"{post.BSKY}/com.atproto.repo.deleteRecord", timeout=30,
                          headers={"Authorization": f"Bearer {s['accessJwt']}"},
                          json={"repo": s["did"], "collection": "app.bsky.feed.post", "rkey": rkey})
        print(f"[Bluesky] delete {rkey}: {r.status_code} {r.text[:120]}")
        if not r.ok: bad.append(f"Bluesky {rkey}")
    if bad:
        sys.exit(f"could not delete: {bad}. Record kept.")
    mark.unlink()
    print(f"took down {gid}; it will post again")


if __name__ == "__main__":
    main()
