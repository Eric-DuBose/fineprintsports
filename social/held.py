"""Posts stopped because the Copy Editor found something wrong on the graphic itself.

One small file per post in graphics/posted/held/ (the posting workflows already commit graphics/posted), so a rerun neither
pays for a second look nor posts, the queue moves on to the next game, and the post watch tells Eric.
To post it anyway, add "release": true to the file. A rebuilt graphic (different image) gets a fresh look by itself.
"""
import datetime as dt, hashlib, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIR = ROOT / "graphics/posted/held"
CARDS = False   # True: the Copy Editor gets the phone cards in the post instead of the website page. Off until Eric says yes (asked Dec 28 2026)


def path(label):
    return DIR / f"{re.sub(r'[^A-Za-z0-9._-]+', '-', label)}.json"


def _digest(png):
    """One image, or the list of images a post carries: a change to any of them is a new graphic."""
    ps = [pathlib.Path(p) for p in (png if isinstance(png, (list, tuple)) else [png]) if p]
    return hashlib.sha256(b"".join(p.read_bytes() for p in ps)).hexdigest() if ps and all(p.is_file() for p in ps) else None


def shown(cap, folder):
    """The images a recap's post carries: its phone cards, or the full page when there are none (as post.recap_cards)."""
    cards = [folder / c["png"] for c in (cap or {}).get("cards") or []]
    return cards if CARDS and cards and all(p.exists() for p in cards) else folder / str((cap or {}).get("png"))


def record(label, png):
    """The hold on this post, if it is for this exact image."""
    try:
        r = json.loads(path(label).read_text())
    except (OSError, json.JSONDecodeError):
        return None
    return r if r.get("sha") == _digest(png) else None


def blocked(label, png):
    r = record(label, png)
    return r if r and not r.get("release") else None


def released(label, png):
    r = record(label, png)
    return bool(r and r.get("release"))


def hold(label, png, problems):
    DIR.mkdir(parents=True, exist_ok=True)
    path(label).write_text(json.dumps({"label": label, "png": pathlib.Path(png[0] if isinstance(png, (list, tuple)) else png).name, "sha": _digest(png), "problems": problems,
                                       "held_at": dt.datetime.now(dt.timezone.utc).isoformat()}, indent=2) + "\n")
    print(f"::error title=Held for the graphic::{label}: {'; '.join(problems)}", flush=True)
