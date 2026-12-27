"""NHL goalie skill: what the cards' goalie worth rests on (docs/whitepapers/nhl-goalie-skill.md)."""
import pathlib, sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players"), str(ROOT / "nhl/contracts"), str(ROOT / "nhl/worth")]
pytest.importorskip("sklearn")
import goalie_skill as K  # noqa: E402


def test_it_still_forecasts_seasons_it_never_saw():
    v, (lo, hi) = K.grade(K.tests()); assert lo[0] <= 1 <= hi[0] and lo[1] > 0, "slope holds 1 and error removed is above 0 on every half season since January 2022"


def test_a_rating_reads_nothing_after_its_date(monkeypatch):
    a = K.rate("2024-01-01"); d = K.nights(); cut = d[d.day < "2024-01-01"]; monkeypatch.setattr(K, "nights", lambda: cut); b = K.rate("2024-01-01"); assert np.allclose(a.skill, b.skill) and (a.index == b.index).all()


def test_goalies_peak_in_their_late_twenties_and_fade():
    f = [K.aged(K.settings(), a) for a in (22, 28, 34, 38)]; assert f[1] == max(f) and f[2] - f[3] > f[1] - f[2] > 0
    assert K.change(34, .05, 2) < K.change(34, .05, 0) and K.spare()[0] < 0


def test_a_short_record_stays_near_average_and_less_sure():
    r = K.rate("2026-12-27"); vet, new = r.loc[8476883], r[r["var"] == r["var"].max()].iloc[0]; assert new["var"] > 4 * vet["var"] and abs(new.form) < .03
