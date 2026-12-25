"""Which waiting recap posts next, for all three sports, and when a recap is too old for X.

X only gets current recaps: a game's recap may still go to X until noon ET the next day. After an X outage the older ones stay
Bluesky-only, so nobody's feed fills with old finals (Dec 22 2026). Bluesky keeps its longer catch-up window.
"""
import datetime as dt
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")


def x_too_old(day, now=None):
    now = (now or dt.datetime.now(dt.timezone.utc)).astimezone(ET)
    day = day if isinstance(day, dt.date) else dt.date.fromisoformat(str(day))
    return now >= dt.datetime.combine(day + dt.timedelta(days=1), dt.time(12), tzinfo=ET)


def finished(done, day, now=None):
    """Nothing left to post for this recap."""
    return bool(done.get("bluesky") and (done.get("x") or x_too_old(day, now)))


def pick(due, now=None):
    """The first in line, except in one 10-minute slot out of three, which walks through the rest of the line. So a recap that
    keeps failing can't hold up the others, whichever end of the line it is on."""
    if not due: return None
    due = sorted(due)
    slot = int((now or dt.datetime.now(dt.timezone.utc)).timestamp() // 600)
    return due[(slot // 3) % len(due)] if slot % 3 == 2 else due[0]
