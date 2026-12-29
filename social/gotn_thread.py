"""Game of the Night thread test (Eric said yes Dec 24 2026; plan: https://claude.ai/artifact/NMpLRUZUvwCXftucbGVMQd).

On a test day the Game of the Night preview and its recap are one thread: the recap replies under the preview, on X and on Bluesky.
On the other days the game posts the old way, two standalone posts, so the two ways can be compared side by side.
Nothing here posts anything. social/post.py asks three questions:

    is_thread_day(sport, day)      is this a thread day for that sport?
    parent(sport, game_id)         the preview post to reply under, per platform, or {} (then the recap posts alone)
    question(sport, day)           the approved question line for the preview, or "" (the preview goes out without one)

Dates and switches live in the constants below, so changing the plan is a one-line edit.
"""
import datetime as dt, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[1]

# First thread day per sport. NHL leads (the daily lineup is set by Eric, Dec 24); NBA joins in week 2. Thread days alternate
# with old-way days from each sport's first day, so thread days are START, START+2, START+4 ...
START = {"nhl": dt.date(2026, 12, 30), "nba": dt.date(2027, 1, 6)}
END = dt.date(2027, 1, 26)    # last day of the four weeks (Tuesday)
# Eric approves each day's question for the first two weeks (set the date to None to need no approval).
# A day without an approved question still threads; the preview just goes out without the question line.
APPROVAL_UNTIL = dt.date(2027, 1, 12)


def _day(day):
    return day if isinstance(day, dt.date) else dt.date.fromisoformat(str(day))


def is_thread_day(sport, day):
    start, day = START.get(sport), _day(day)
    return bool(start and start <= day <= END and (day - start).days % 2 == 0)


BAD_LINE = re.compile(r"https?:|www\.|\.\w{2,}/|@|[\u2013\u2014]", re.I)   # no link (X charges $0.20 for one), no @-tag, no dashes


def question(sport, day, root=ROOT, bad=None, game=None):
    """graphics/gotn/<date>.json: {"game": "AWY@HOM", "question": "Who wins in regulation?", "approved": "Eric, 2026-12-29"}. Returns "" unless this is a
    thread day and the question is approved (or approval is no longer needed). Anything unusable (missing, unreadable, a link, an
    @-tag, matching `bad`, such as the preview rule against naming a pick) also returns "": the preview then posts without one.
    With `game`, the file must name that same game, so a question never lands on a different preview than the one Eric approved."""
    day = _day(day)
    f = root / f"graphics/gotn/{day}.json"
    if not (is_thread_day(sport, day) and f.exists()):
        return ""
    try:
        d = json.load(open(f))
        d = d[sport] if isinstance(d.get(sport), dict) else d
        q, approved = str(d.get("question") or "").strip(), d.get("approved")
        if game is not None and d.get("game") != game:
            return ""
    except (ValueError, AttributeError, OSError):
        return ""
    if APPROVAL_UNTIL and day <= APPROVAL_UNTIL and not approved:
        return ""
    if not (q.endswith("?") and len(q) <= 80) or BAD_LINE.search(q) or (bad and bad.search(q)):
        return ""
    return q


def with_question(text, q):
    """Put the question on the line before the hashtags (the last line, when it is only hashtags)."""
    if not q:
        return text
    lines = text.rstrip().split("\n")
    if lines and re.fullmatch(r"(#\w+\s*)+", lines[-1]):
        return "\n".join(lines[:-1]) + ("\n" if len(lines) > 1 else "") + q + "\n" + lines[-1]
    return text.rstrip() + " " + q


def room(text, q):
    """Does the post still fit X (280) and Bluesky (300) with the question added?"""
    t = with_question(text, q)
    return len(t) + t.count("\u2b07") <= 280


def parent(sport, game_id, root=ROOT):
    """The preview post the recap replies under: {"x": tweet id, "bluesky": {"root": ref, "parent": ref}}. A platform is left out
    when its preview never went out, so that platform's recap posts on its own (never lost)."""
    f = root / f"graphics/posted/{sport}-preview-{game_id}.json"
    if not f.exists():
        return {}
    d, out = json.load(open(f)), {}
    if d.get("x"):
        out["x"] = str(d["x"][0]).rsplit("/", 1)[-1]
    if d.get("bsky_refs"):
        out["bluesky"] = {"root": d["bsky_refs"][0], "parent": d["bsky_refs"][0]}
    return out
