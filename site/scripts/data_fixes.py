"""Corrections to an earlier build's numbers, for a page-only build (site-live.yml, data_from). Each one also has its real fix in the
export code, so a full build never needs this. Stops if the wrong text isn't there.

    python3 site/scripts/data_fixes.py <data folder> <run id the data came from>
"""
import pathlib, sys

FIXES = {   # run id: [(file, wrong, right)]
    "53016810511": [("nfl/games/2026_15_BAL_PIT.json", "3 sacks, 2 takeaways.", "3 sacks, 1 takeaway.")],   # counted the Steelers' own lost punt fumble
}


def apply(folder, run):
    for name, wrong, right in FIXES.get(str(run), []):
        p = pathlib.Path(folder) / name; s = p.read_text()
        if wrong not in s: raise SystemExit(f"{name}: {wrong!r} not found")
        p.write_text(s.replace(wrong, right)); print(f"{name}: {wrong} -> {right}")


if __name__ == "__main__":
    apply(sys.argv[1], sys.argv[2])
