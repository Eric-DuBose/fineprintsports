#!/usr/bin/env python3
"""This month's total cost against Eric's limit, with the automatic X posts counted in (Eric, Dec 27 2026).

    python3 -I scripts/spend.py --plans 1 --extra 0 --flag 3 --stop 4      # dollars; the real figures live in project memory, not here

plans: the subscriptions Eric pays each month. extra: one-off costs so far this month. X's own charges are added from the records:
every post our runs sent to X (graphics/posted/) and every audience read (data/audience/x_spend.csv).
Prints the total so far, where the month is heading at the pace of the last 14 days, and one status line:
  OK          under the flag, and heading to finish under it
  HEADING     under the flag today, but the month is on pace to reach it
  FLAG        at or over the flag: tell Eric the same day, so he can say no
  STOP        at or over the limit: nothing more is spent until he decides
Exit code 1 for anything but OK. No paid calls.
"""
import argparse, calendar, csv, datetime as dt, json, pathlib
from zoneinfo import ZoneInfo

ROOT, ET = pathlib.Path(__file__).resolve().parents[1], ZoneInfo("America/New_York")
POST = 0.015   # X's price for one post without a link, docs.x.com pricing, checked Dec 14 2026; our X posts never carry a link
PACE = 14      # days


def x_posts(folder):
    """ET day of each post our runs sent to X. One Eric posted by hand has no link in its record and costs nothing here."""
    out = []
    for f in folder.glob("*.json"):
        d = json.loads(f.read_text()); v = d.get("x")
        n = sum(1 for u in (v if isinstance(v, list) else [v]) if str(u).startswith("http"))
        if n and d.get("updated_at"): out += [dt.datetime.fromisoformat(d["updated_at"]).astimezone(ET).date()] * n
    return out


def reads(path):
    if not path.exists(): return []
    with path.open() as f: return [(dt.date.fromisoformat(r["date"]), float(r["counted_usd"])) for r in csv.DictReader(f)]


def month(today, posts, read, plans, extra):
    """(total so far, total at month end at the recent pace, posts this month, X cost this month)."""
    here = lambda d: (d.year, d.month) == (today.year, today.month)
    n = sum(map(here, posts)); x = n * POST + sum(c for d, c in read if here(d))
    pace = sum(1 for d in posts if 0 < (today - d).days <= PACE) / PACE * POST
    left = calendar.monthrange(today.year, today.month)[1] - today.day
    return plans + extra + x, plans + extra + x + pace * left, n, x


def status(now, end, flag, stop):
    return "STOP" if now >= stop else "FLAG" if now >= flag else "HEADING" if end >= flag else "OK"


def main():
    a = argparse.ArgumentParser()
    for k in ("plans", "extra", "flag", "stop"): a.add_argument(f"--{k}", type=float, required=True)
    a = a.parse_args()
    today = dt.datetime.now(ET).date()
    now, end, n, x = month(today, x_posts(ROOT / "graphics/posted"), reads(ROOT / "data/audience/x_spend.csv"), a.plans, a.extra)
    s = status(now, end, a.flag, a.stop)
    print(f"{s}: ${now:.2f} so far in {today:%B}, about ${end:.2f} by month end. Flag ${a.flag:.0f}, limit ${a.stop:.0f}.")
    print(f"Plans ${a.plans:.2f}, one-offs ${a.extra:.2f}, X charges ${x:.2f} ({n} posts).")
    raise SystemExit(s != "OK")


if __name__ == "__main__":
    main()
