"""The Editor in Chief's sign-off: nothing is sent until every reviewer has passed this exact post.

Eric, Dec 28 2026: "I want a reviewer + final signoff from you on every post, and we need this to remain automated."
Plain code, no paid call. The reviewers are the checks every post already meets on its way out:
  league check   the facts against the league's own feed, read at that moment (social/league_check.py)
  graphic check  what the image claims against the post's facts (social/claims.py), where the post has one
  copy editor    the one read each post already gets (social/copyedit.py), or Eric's own approval of the words
  claim check    recaps: every sentence and card figure worked out again from the game after the last edit (social/fact_lock.py);
                 standings and Tonight: every sentence from the day's own tables (social/day_check.py)
  copy check     length, cut-off sentences, jargon, no @-tags (social/copycheck.py)
The sign-off then reads the final words once more against the league (the Copy Editor may have rewritten them), refuses
when a required review is missing, and is saved with the post's record. social/post.py cannot send without it:
x_post and bsky_post call require().

    python social/signoff.py 2026-12-29      every post recorded that day and who signed it; lists any that went out unsigned
"""
import datetime as dt, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MUST = ("league check", "copy editor", "copy check")
REVIEWS, SIGNED = {}, {}
CURRENT = None
SINCE = "2026-12-29"   # the first day every post carries a sign-off


def start(label):
    """A new post is on the desk: earlier reviews of anything else do not count for it."""
    global CURRENT
    CURRENT = label; REVIEWS[label] = {}; SIGNED.pop(label, None)


def review(label, who, verdict, note=""):
    REVIEWS.setdefault(label, {})[who] = {"verdict": verdict, **({"note": note[:300]} if note else {})}


def refuse(label, why):
    print(f"::error title=No sign-off::{label}: {why}", flush=True)
    sys.exit(f"[editor-in-chief] {label}: NOT SIGNED, nothing posted: {why}")


def sign(label, kind, day, png, cap, texts):
    """The final read. Returns the sign-off to save with the post; exits (nothing posted) when it can't be given."""
    import league_check
    got = REVIEWS.get(label, {})
    from fact_lock import covers
    from day_check import KIND
    missing = [m for m in MUST + (("claim check",) if covers(kind, label) or kind in KIND else ()) if m not in got]      # recaps, standings, Tonight: every sentence worked out from the data
    if missing: refuse(label, f"no {' or '.join(missing)} on record for this post")
    tags = [t for t in texts if t and re.search(r"(?<![A-Za-z0-9._/])@[A-Za-z0-9_]{2,}", t)]
    if tags: refuse(label, "the final words @-tag someone")
    try:
        bad = league_check.words(kind, day or str(dt.datetime.now(league_check.ET).date()), cap, texts)
    except league_check.Unreachable as e:
        sys.exit(f"[editor-in-chief] {label}: {e}. Nothing posted; the next run tries again.")
    if bad: league_check.stop(label, png, bad, "the final words disagree with the league, nothing posted")
    SIGNED[label] = {"editor_in_chief": "signed", "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "reviews": got}
    print(f"[editor-in-chief] {label}: signed. " + "; ".join(f"{k}: {v['verdict']}" for k, v in got.items()))
    return SIGNED[label]


def resume(label, earlier):
    """Only a reply under a post that is already out and was signed then (a catch-up run)."""
    global CURRENT
    CURRENT = label; SIGNED[label] = earlier or {"editor_in_chief": "main post went out before sign-offs began"}


def require(live):
    """Called by the two functions that send. A live post with no sign-off stops here."""
    if live and CURRENT not in SIGNED:
        refuse(CURRENT or "a post", "it reached the send step without the Editor in Chief's sign-off")


def report(day):
    """Every post recorded on that ET day, signed or not."""
    import zoneinfo
    et = zoneinfo.ZoneInfo("America/New_York"); rows = []
    for f in sorted((ROOT / "graphics/posted").glob("*.json")):
        try: d = json.loads(f.read_text())
        except json.JSONDecodeError: continue
        at = d.get("updated_at") or (d.get("signoff") or {}).get("at")
        if not at or str(dt.datetime.fromisoformat(at).astimezone(et).date()) != day: continue
        if not (d.get("x") or d.get("bluesky")): continue
        s = d.get("signoff") or {}
        rows.append((f.stem, bool(s.get("editor_in_chief") == "signed"), "; ".join(f"{k}: {v.get('verdict')}" for k, v in (s.get("reviews") or {}).items())))
    for name, ok, how in rows: print(f"{'signed  ' if ok else 'UNSIGNED'} {name}  {how}")
    bad = [r for r in rows if not r[1]]
    print(f"{day}: {len(rows)} posts, {len(rows) - len(bad)} signed, {len(bad)} unsigned")
    return bad


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else str(dt.datetime.now(dt.timezone.utc).date())
    sys.exit(1 if report(d) and d >= SINCE else 0)
