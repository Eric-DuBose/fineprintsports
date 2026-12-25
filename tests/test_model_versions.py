"""Every posted model version is named in the registry and the changelog (Eric, Dec 24 2026: trace any post to its model)."""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "nhl" / "game"))


def test_release_is_in_registry_and_changelog():
    reg = json.load(open(ROOT / "data/models/model_versions.json"))["versions"]
    src = (ROOT / "nhl/game/pregame_v3.py").read_text()
    rel = [l for l in src.splitlines() if l.startswith("RELEASE =")][0].split('"')[1]
    latest = [v for v in reg if v["sport"] == "nhl" and v["model"] == "pregame"][-1]["version"]
    assert rel == latest, "bump RELEASE and data/models/model_versions.json together"
    assert f"-> {rel}" in (ROOT / "docs/models/CHANGELOG.md").read_text()


def test_registry_is_in_time_order():
    reg = json.load(open(ROOT / "data/models/model_versions.json"))["versions"]
    for sport in {v["sport"] for v in reg}:
        t = [v["effective_utc"] for v in reg if v["sport"] == sport and v["model"] == "pregame"]
        assert t == sorted(t)
