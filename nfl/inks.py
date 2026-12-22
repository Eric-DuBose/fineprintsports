"""NFL team colors for two-team graphics (recaps, single-game previews, the weekly preview). The clash rule is in team_colors.py."""
import pathlib, sys
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import team_colors as C   # noqa: E402

TC = pd.read_csv(ROOT / "ref/teamcolors.csv").drop_duplicates("team").set_index("team")


def brand(t):
    """The team's brand colors in order, repeats dropped."""
    return list(dict.fromkeys(c for c in TC.loc[t, ["color", "color2", "color3", "color4"]] if isinstance(c, str)))


def usual(t):
    """The first brand color that isn't black, white or gray. Near-black ones (Bears navy) are lifted until they read as a color."""
    hued = [c for c in brand(t) if not C.neutral(c)]
    if not hued:
        return C.INK   # Raiders
    c = hued[0]
    if C.contrast(c, "#000000") < 1.24:
        c = C._shade(c, .26)
    return C.readable(c)


def game_inks(away, home, usual=usual):
    """(away, home) colors for one game."""
    return C.pick(*(C.options(usual(t), brand(t)) for t in (away, home)))
