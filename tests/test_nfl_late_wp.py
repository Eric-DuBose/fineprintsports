"""The late-game part of FP-WP (nfl/wp_model.py): kneel-out rule, 12:00 to 10:00 blend, posted games keep their model."""
import pathlib, sys
import numpy as np, pandas as pd, pytest

pytest.importorskip("sklearn")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "nfl"))
import wp_model as W  # noqa: E402


class Fixed:
    def __init__(self, p): self.p = p
    def predict_proba(self, X): return np.tile([1 - self.p, self.p], (len(X), 1))


MODEL = {"wp": Fixed(.40), "late": Fixed(.60)}


def snap(**k):
    x = dict.fromkeys(W.FEATS, 0.0); x.update({"h2": 1, "down": 1, "ytg": 10, "yl": 60, "gsr": 100, "sd": 0}); x.update(k)
    return x


def run(*snaps, old=None):
    X = pd.DataFrame(snaps); ns = np.tile([.3, .1, 0, .5, 0, .03, .07], (len(X), 1))
    return W.predict(MODEL, X, ns, old)


def test_blend_has_no_step():
    got = run(*[snap(gsr=g) for g in (900, 720, 660, 600, 300)])
    assert got == pytest.approx([.40, .40, .50, .60, .60])


def test_first_half_and_overtime_use_the_full_game_model():
    assert run(snap(h2=0, gsr=1900), snap(ot=1, gsr=300)) == pytest.approx([.40, .40])


def test_kneel_out():
    lead = dict(sd=7, dto=0)
    assert run(snap(gsr=107, **lead))[0] == W.KNEEL_WP
    assert run(snap(gsr=107, yl=98, **lead))[0] == pytest.approx(.60)        # own 2, no room to kneel: Commanders, Dec 26
    assert run(snap(gsr=62, down=2, yl=93, **lead))[0] == W.KNEEL_WP         # own 7, two kneels: room enough
    assert run(snap(gsr=107, sd=7, dto=1))[0] == pytest.approx(.60)          # a timeout stops one runoff
    assert run(snap(gsr=125, **lead))[0] == pytest.approx(.60)               # the two-minute warning is still to come
    assert run(snap(gsr=107, sd=0, dto=0), snap(gsr=107, sd=-7, dto=0)) == pytest.approx([.60, .60])
    assert run(snap(gsr=30, down=4, **lead), snap(gsr=30, ko=1, **lead)) == pytest.approx([.60, .60])


def test_next_score_inputs():
    X = pd.DataFrame([snap(sd=-7), snap(sd=-3), snap(sd=0)]); ns = np.tile([.7, .2, 0, .1, 0, 0, 0], (3, 1))
    f = W.late_feats(X, ns)
    assert list(f.columns) == W.LATE_FEATS
    assert f.ptie.tolist() == pytest.approx([.7, .2, .1])        # down 7: a touchdown only ties it
    assert f.pahead.tolist() == pytest.approx([.35, .8, .95])


def test_posted_games_keep_their_model():
    p = pd.DataFrame({"game_id": ["2026_16_WAS_MIN", "2026_17_A_B", "2025_16_A_B", "2026_17_C_D"],
                      "game_date": ["2026-12-26", "2026-12-31", "2025-12-21", None]})
    old = W.posted_before_late(p)
    assert old.tolist()[:3] == [True, False, False]
    assert run(snap(gsr=300), snap(gsr=300), old=np.array([True, False])) == pytest.approx([.40, .60])


def test_refresh_reads_the_game_date():
    import models_cols
    assert "game_date" in models_cols.COLS and "game_date" in W.COLS
