"""The streak chances (inj_games.Q_STREAK, availability.Q_STREAK): how often a rostered player who has missed his
team's last k games misses the next one.

  python nba/review/inj_streaks.py      (after inj_games.py has written /tmp/nba-inj/streaks_<s>.pkl)

Rows: every rostered player (a box-score row this season, latest team, 8+ typical minutes) with a streak of 1 or more
before a game, from the walk-forward tables. Fitted on the development seasons 2017-18 to 2021-22; the test seasons are
printed beside them as a stability check.
"""
import pathlib, pickle, sys
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import inj_data as D  # noqa: E402

BINS = [(1, 1), (2, 2), (3, 3), (4, 5), (6, 10), (11, 20), (21, 10 ** 6)]
DEV, TEST = [2018, 2019, 2020, 2021, 2022], [2023, 2024, 2025, 2026, 2027]


def table(seasons, min_mpg=8.0):
    S = pd.concat([pickle.loads((D.CACHE / f"streaks_{s}.pkl").read_bytes()) for s in seasons])
    S = S[S.mpg >= min_mpg]
    return [(f"{lo}" if lo == hi else f"{lo}+" if hi > 1e5 else f"{lo}-{hi}", int(len(x)), round(float(x.missed.mean()), 3))
            for lo, hi in BINS for x in [S[(S.streak >= lo) & (S.streak <= hi)]]]


if __name__ == "__main__":
    dev, test = table(DEV), table(TEST)
    print(f"{'k':>6} {'dev n':>7} {'dev q':>6} {'test n':>7} {'test q':>6}")
    for (k, n, q), (_, n2, q2) in zip(dev, test):
        print(f"{k:>6} {n:>7} {q:>6} {n2:>7} {q2:>6}")
