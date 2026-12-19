import csv, pathlib, re, sys
REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "nfl"))
import alt_looks

ROWS = list(csv.DictReader(open(REPO / "nfl/data/alt_looks_2026.csv", newline="")))

def test_rows_are_well_formed():
    seen = set()
    for r in ROWS:
        season, week, away, home = r["game_id"].split("_")
        assert season == "2026" and week.isdigit()
        assert r["team"] in (away, home), r
        assert (r["game_id"], r["team"]) not in seen, r
        seen.add((r["game_id"], r["team"]))
        assert r["status"] in ("confirmed", "expected", "listed"), r
        assert r["logo_differs"] in ("yes", "no", "unverified"), r
        assert not r["accent"] or re.fullmatch(r"#[0-9A-F]{6}", r["accent"]), r
        if r["alt_logo"]: assert (REPO / "assets/logos/nfl_alt" / r["alt_logo"]).exists(), r

def test_lookup_and_fallback():
    assert alt_looks.look("2026_15_CHI_BUF", "BUF")["look"] == "Red helmet"
    assert alt_looks.look("2026_15_CHI_BUF", "CHI") is None
    assert alt_looks.accent("BUF", "2026_15_CHI_BUF", "#00338D") == "#C60C30"
    assert alt_looks.accent("CHI", "2026_15_CHI_BUF", "#C83803") == "#C83803"
    assert alt_looks.logo_path("BUF", "2026_15_CHI_BUF").parent.name == "nfl_full"
    assert alt_looks.logo_path("PHI", "2026_16_HOU_PHI").parent.name == "nfl_full"   # no alternate file yet
