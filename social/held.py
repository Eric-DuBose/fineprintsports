"""Posts stopped because the Copy Editor found something wrong on the graphic itself.

One small file per post in graphics/posted/held/ (the posting workflows already commit graphics/posted), so a rerun neither
pays for a second look nor posts, the queue moves on to the next game, and the post watch tells Eric.
To post it anyway, add "release": true to the file. A rebuilt graphic (different image) gets a fresh look by itself.

redraw-<post>.json is a request, not a hold: a recap card had a figure that disagrees with the box score, so the next run draws that
recap again from fresh data (its saved words are kept: no paid call) and posts it. Once per post, and it lapses after REDRAW_MIN.
    python social/held.py pending nba-401910210      exits 0 while that recap waits to be drawn again
"""
import datetime as dt, hashlib, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIR = ROOT / "graphics/posted/held"
CARDS = True   # the Copy Editor gets the phone cards in the post instead of the website page, in the same single paid call (Eric, Dec 28 2026)


def path(label):
    return DIR / f"{re.sub(r'[^A-Za-z0-9._-]+', '-', label)}.json"


def _digest(png):
    """One image, or the list of images a post carries: a change to any of them is a new graphic."""
    ps = [pathlib.Path(p) for p in (png if isinstance(png, (list, tuple)) else [png]) if p]
    return hashlib.sha256(b"".join(p.read_bytes() for p in ps)).hexdigest() if ps and all(p.is_file() for p in ps) else None


def shown(cap, folder):
    """The images a recap's post carries: its phone cards, or the full page when there are none (as post.recap_cards)."""
    cards = [folder / c["png"] for c in ((cap or {}).get("cards") or [])[:4]]
    return cards if CARDS and cards and all(p.exists() for p in cards) else folder / str((cap or {}).get("png"))


def record(label, png):
    """The hold on this post, if it is for this exact image."""
    try:
        r = json.loads(path(label).read_text())
    except (OSError, json.JSONDecodeError):
        return None
    return r if r.get("sha") == _digest(png) else None


def blocked(label, png):
    """The hold that still stands. One with "again_after" (social/league_check.py) lapses then, so the post is checked afresh."""
    r = record(label, png)
    if not r or r.get("release"): return None
    return None if r.get("again_after") and dt.datetime.now(dt.timezone.utc) >= dt.datetime.fromisoformat(r["again_after"]) else r


def released(label, png):
    r = record(label, png)
    return bool(r and r.get("release"))


def clear(label, league=False):
    """The league check passed: drop its own earlier hold. A Copy Editor hold is left alone."""
    try:
        if json.loads(path(label).read_text()).get("again_after") and league: path(label).unlink()
    except (OSError, json.JSONDecodeError):
        pass


REDRAW_MIN = 45   # a redraw that hasn't happened by then no longer keeps the recap back


def _request(label):
    try:
        return json.loads(path(f"redraw-{label}").read_text())
    except (OSError, json.JSONDecodeError):
        return None


def ask_redraw(label, why):
    """Ask for this recap to be drawn again. False when that was already tried."""
    if _request(label): return False
    DIR.mkdir(parents=True, exist_ok=True)
    path(f"redraw-{label}").write_text(json.dumps({"label": label, "why": why, "asked_at": dt.datetime.now(dt.timezone.utc).isoformat()}, indent=2) + "\n")
    return True


def redraw_pending(label, cap=None):
    """True from the request until the recap has been built again (its caption file says when: "built_at") or the request lapses."""
    r = _request(label)
    if not r: return False
    at = dt.datetime.fromisoformat(r["asked_at"])
    if dt.datetime.now(dt.timezone.utc) - at > dt.timedelta(minutes=REDRAW_MIN): return False
    built = (cap or {}).get("built_at")
    return not built or dt.datetime.fromisoformat(built) < at


def hold(label, png, problems, again=None):
    """again: minutes until the same post may be checked again without a new image."""
    now = dt.datetime.now(dt.timezone.utc)
    DIR.mkdir(parents=True, exist_ok=True)
    first = png[0] if isinstance(png, (list, tuple)) else png
    path(label).write_text(json.dumps({"label": label, "png": pathlib.Path(first).name if first else None, "sha": _digest(png), "problems": problems,
                                       "held_at": now.isoformat(),
                                       **({"again_after": (now + dt.timedelta(minutes=again)).isoformat()} if again else {})}, indent=2) + "\n")
    print(f"::error title=Held for the graphic::{label}: {'; '.join(problems)}", flush=True)


if __name__ == "__main__":
    sys.exit(0 if sys.argv[1] == "pending" and redraw_pending(sys.argv[2]) else 1)
