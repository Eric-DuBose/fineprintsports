"""Posts stopped because the Copy Editor found something wrong on the graphic itself.

One small file per post in graphics/posted/held/ (the posting workflows already commit graphics/posted), so a rerun neither
pays for a second look nor posts, the queue moves on to the next game, and the post watch tells Eric.
To post it anyway, add "release": true to the file. A rebuilt graphic (different image) gets a fresh look by itself.
"""
import datetime as dt, hashlib, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIR = ROOT / "graphics/posted/held"


def path(label):
    return DIR / f"{re.sub(r'[^A-Za-z0-9._-]+', '-', label)}.json"


def _digest(png):
    p = pathlib.Path(png) if png else None
    return hashlib.sha256(p.read_bytes()).hexdigest() if p and p.is_file() else None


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


def hold(label, png, problems, again=None):
    """again: minutes until the same post may be checked again without a new image."""
    now = dt.datetime.now(dt.timezone.utc)
    DIR.mkdir(parents=True, exist_ok=True)
    path(label).write_text(json.dumps({"label": label, "png": pathlib.Path(png).name, "sha": _digest(png), "problems": problems,
                                       "held_at": now.isoformat(),
                                       **({"again_after": (now + dt.timedelta(minutes=again)).isoformat()} if again else {})}, indent=2) + "\n")
    print(f"::error title=Held for the graphic::{label}: {'; '.join(problems)}", flush=True)
