"""The asset library stays honest: one fixed number and one real owner each, and new cards and models can't be left out."""
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import assets   # noqa: E402

ROWS = assets.load()
# drawing helpers under visual/phone that are not a graphic of their own
HELPERS = {"__init__", "recap_cards", "nhl_preview_charts", "nhl_preview_v2", "nhl_standings", "nhl_tonight"}


def test_numbers_are_unique_in_order_and_never_skipped():
    assert len({x["id"] for x in ROWS}) == len(ROWS)
    for kind in assets.TYPES:
        numbers = [x["no"] for x in ROWS if x["type"] == kind]
        assert numbers == [f"{kind}-{n:03d}" for n in range(1, len(numbers) + 1)]
    assert all(x["type"] in assets.TYPES for x in ROWS)


def test_every_owner_is_a_real_role():
    assert {x["owner"] for x in ROWS} <= assets.owners()


def test_readme_matches_the_register():
    assert assets.README.read_text() == assets.readme(ROWS), "run: python scripts/assets.py readme"


def test_every_phone_card_script_and_whitepaper_is_listed():
    listed = " ".join(x.get("script", "") for x in ROWS)
    made = [f"visual/phone/{p.name}" for p in (ROOT / "visual/phone").glob("*.py") if p.stem not in HELPERS]
    made += [f"docs/whitepapers/{p.name}" for p in (ROOT / "docs/whitepapers").glob("*.md") if p.stem != "README"]
    missing = [m for m in made if m not in listed]
    assert not missing, f"add to the asset library (scripts/assets.py add): {missing}"
