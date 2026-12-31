"""The claim check's football wording, on real games: what happened passes, and the same sentence with one thing changed does not (Eric, Dec 29 2026)."""
import pathlib, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "social"), str(ROOT / "scripts")]
import card_check as K, claim_check as C, claim_past_games as P  # noqa: E402

GAMES = {g: (t, f) for s, g, _, _, t, f in P.games() if s == "nfl"}
ok = lambda g, s: all(r.status == "ok" for r in C.check(s, *GAMES[g]))

TRUE = [("2026_16_BUF_DEN", "DJ Moore lost a fumble in the third quarter, then caught the winning touchdown."),
        ("2026_14_NYG_SEA", "Sam Darnold threw 5 touchdowns on 18 passes."),
        ("2026_16_JAX_DAL", "Dallas threw for 287 yards to Jacksonville's 141 and lost."),
        ("2026_14_CHI_MIA", "Chicago stopped Miami on fourth down three times and never fell below an 89% win chance."),
        ("2026_15_SEA_PHI", "Philadelphia led 17-9 in the third quarter, then Seattle scored the last 16 points."),
        ("2026_15_DEN_LV", "Nix hit Franklin for a 14-yard touchdown with 45 seconds left to tie it at 30, and Moss picked off Mendoza to seal it."),
        ("2026_14_IND_PHI", "Richardson threw a 41-yard TD to Quez Watkins."),
        ("2026_14_MIN_NE", "Jacob Thomas intercepted DeVito with 47 seconds left and New England trailing by one."),
        ("2026_16_LAC_MIA", "Justin Eboigbe intercepted a pass meant for him with 1:56 left, and the Chargers' win chance jumped from 31% to 82%."),
        ("2026_13_JAX_CHI", "Chicago scored the next 27 and took the ball away four times.")]
FALSE = [("2026_16_BUF_DEN", "DJ Moore lost a fumble in the first quarter, then caught the winning touchdown."),
         ("2026_16_BUF_DEN", "Khalil Shakir lost a fumble in the third quarter, then caught the winning touchdown."),
         ("2026_16_JAX_DAL", "Jacksonville threw for 287 yards to Dallas's 141 and won."),
         ("2026_14_CHI_MIA", "Miami stopped Chicago on fourth down three times."),
         ("2026_15_SEA_PHI", "Seattle led 17-9 in the third quarter, then Philadelphia scored the last 16 points."),
         ("2026_15_DEN_LV", "Franklin hit Nix for a 14-yard touchdown with 45 seconds left to tie it at 30."),
         ("2026_15_DEN_LV", "Nix hit Franklin for a 24-yard touchdown with 45 seconds left."),
         ("2026_14_IND_PHI", "Quez Watkins threw a 41-yard TD to Richardson."),
         ("2026_16_LAC_MIA", "Justin Eboigbe intercepted a pass meant for him with 1:56 left, and the Chargers' win chance jumped from 31% to 79%."),
         ("2026_16_LAC_MIA", "Justin Eboigbe intercepted a pass meant for him with 9:56 left."),
         ("2026_13_JAX_CHI", "Chicago scored the next 27 and took the ball away three times.")]


@pytest.mark.parametrize("g,s", TRUE)
def test_what_happened_is_confirmed(g, s): assert ok(g, s), [r for r in C.check(s, *GAMES[g]) if r.status != "ok"]


@pytest.mark.parametrize("g,s", FALSE)
def test_the_same_with_one_thing_wrong_is_not(g, s): assert not ok(g, s)


def test_no_false_alarm_on_any_card_posted_this_season():
    """A false alarm would send a good recap back to be drawn again."""
    bad = [(g, w, y) for s, g, _, alts, t, f in P.games() if s == "nfl" for a in alts for st, w, y in K.check(a, t, f)[0] if st == "wrong"]
    assert not bad
