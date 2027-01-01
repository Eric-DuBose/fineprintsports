"""The home win chance our Tonight card posted for an NHL game: data/models/nhl_pregame_ledger.csv from Dec 11 2026, and
nhl_pregame_pre_ledger.csv for Dec 8 to 10, read off the posted images. Dec 28 has none: that card had home and away wrong.

A finished game's preview is rebuilt with the skaters and goalies who played, so its own number can land on the other
team. Only the posted number may be called our pick or graded against the result."""
import csv, pathlib

MODELS = pathlib.Path(__file__).resolve().parents[3] / "data" / "models"


def posted(models=MODELS):
    """{(date, "AWY@HOM"): (home win chance, when it was logged, UTC)}; the last row wins."""
    out = {}
    with open(models / "nhl_pregame_pre_ledger.csv", newline="") as f:
        for r in csv.DictReader(f):
            p = float(r["winner_pct"]) / 100
            out[r["date"], r["game"]] = (round(p if r["game"].endswith("@" + r["winner"]) else 1 - p, 4), "")
    with open(models / "nhl_pregame_ledger.csv", newline="") as f:
        out.update({(r["date"], r["game"]): (float(r["p_home"]), r["logged_utc"]) for r in csv.DictReader(f) if r["p_home"]})
    return out


def posted_home(book, date, away, home, start_utc):
    """The posted home win chance, or None if none was logged before the puck dropped."""
    p, at = book.get((date, f"{away}@{home}"), (None, ""))
    return p if p is not None and at < start_utc else None
