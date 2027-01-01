"""The home win chance our Tonight card posted for an NHL game, from data/models/nhl_pregame_ledger.csv.

A finished game's preview is rebuilt with the skaters and goalies who played, so its own number can land on the other
team. Only the posted number may be called our pick or graded against the result."""
import csv, pathlib

LEDGER = pathlib.Path(__file__).resolve().parents[3] / "data" / "models" / "nhl_pregame_ledger.csv"


def posted(ledger=LEDGER):
    """{(date, "AWY@HOM"): (home win chance, when it was logged, UTC)}; the last row wins."""
    with open(ledger, newline="") as f:
        return {(r["date"], r["game"]): (float(r["p_home"]), r["logged_utc"]) for r in csv.DictReader(f) if r["p_home"]}


def posted_home(book, date, away, home, start_utc):
    """The posted home win chance, or None if none was logged before the puck dropped."""
    p, at = book.get((date, f"{away}@{home}"), (None, ""))
    return p if p is not None and at < start_utc else None
