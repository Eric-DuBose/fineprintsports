"""Writes the locked make rates behind every expected-points number (nba/ref/replay_rates_<season>.json).

    python nba/replay_rates.py 2026-27

Rates used to be refitted every time a game was added, so a finished game's Deserved to win percentage drifted all
season (Eric, Dec 22 2026: numbers must not move). One file now covers the whole season: the league's make rate by shot
type and distance, each shooter's free throw rate, and the points a second chance is worth. Run this once per season, or
with Eric's OK and an entry in docs/models/CHANGELOG.md, because a new file changes every past game's number.
"""
import json, sys
import models as M


def main(season):
    if M.SEASON != season: sys.exit(f"models.py is on {M.SEASON}, not {season}")
    if M.RATES_FILE.exists(): sys.exit(f"{M.RATES_FILE} exists; it is locked for the season. Delete it on purpose to refit.")
    cells, band = M.fit_xfg(); ft, lg = M.ft_pct_season()
    M._RATES = {"season": season, "games": len(M.GAMES), "through": str(M.GAMES.date_et.max()),
                "band": {k: float(v) for k, v in band.items()}, "cells": [[d, f, float(v)] for (d, f), v in cells.items()],
                "ft": {str(k): float(v) for k, v in ft.items()}, "ft_league": float(lg)}
    M._RATES["second_chance"] = M.fit_second_chance()
    M.RATES_FILE.write_text(json.dumps(M._RATES, indent=0) + "\n")
    print(M.RATES_FILE, M._RATES["games"], "games")


if __name__ == "__main__":
    main(sys.argv[1])
