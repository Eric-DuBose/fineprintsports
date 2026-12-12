"""Take down a posted NHL preview thread (X and Bluesky) and clear its records so the scheduler posts it again.

    python social/unpost.py GAME_ID DATE          (needs the X and Bluesky secrets; run by .github/workflows/nhl-preview-redo.yml)

Reads graphics/posted/nhl-preview-<GAME_ID>.json, deletes every X and Bluesky post listed there (newest first, so no
reply is left hanging), then removes that marker and graphics/nhl/previews/<DATE>/<GAME_ID>.json. Eric asked for this
on Dec 12 2026, after the Copy Editor put a pick into three Lightning captions.
"""
import json, os, pathlib, sys
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "social"))
import post   # noqa: E402  (x_token, X_API, BSKY)


def main():
    gid, day = sys.argv[1], sys.argv[2]
    mark = ROOT / f"graphics/posted/nhl-preview-{gid}.json"
    if not mark.exists():
        sys.exit(f"no posted record for {gid}")
    d = json.loads(mark.read_text())
    bad = []
    xs = [u.rsplit("/", 1)[-1] for u in d.get("x", [])]
    if xs:
        at, err = post.x_token()
        if err:
            sys.exit(f"X sign-in failed: {err}")
        for tid in reversed(xs):
            r = requests.delete(f"{post.X_API}/tweets/{tid}", headers={"Authorization": f"Bearer {at}"}, timeout=30)
            print(f"[X] delete {tid}: {r.status_code} {r.text[:120]}")
            if r.status_code not in (200, 404): bad.append(f"X {tid}")
    uris = [r["uri"] for r in d.get("bsky_refs", [])]
    if uris:
        s = requests.post(f"{post.BSKY}/com.atproto.server.createSession", timeout=30,
                          json={"identifier": os.environ["BSKY_HANDLE"], "password": os.environ["BSKY_APP_PASSWORD"]})
        s.raise_for_status(); s = s.json()
        for uri in reversed(uris):
            repo, coll, rkey = uri.removeprefix("at://").split("/")
            r = requests.post(f"{post.BSKY}/com.atproto.repo.deleteRecord", timeout=30,
                              headers={"Authorization": f"Bearer {s['accessJwt']}"},
                              json={"repo": repo, "collection": coll, "rkey": rkey})
            print(f"[Bluesky] delete {uri}: {r.status_code} {r.text[:120]}")
            if not r.ok: bad.append(f"Bluesky {uri}")
    if bad:
        sys.exit(f"could not delete: {bad}. Records kept.")
    mark.unlink()
    built = ROOT / f"graphics/nhl/previews/{day}/{gid}.json"
    if built.exists(): built.unlink()
    print(f"took down {len(xs)} X and {len(uris)} Bluesky posts; {gid} will post again on the next run")


if __name__ == "__main__":
    main()
