"""The site's NHL recap export stands in for gamedata.fit_wp; on Dec 30 2026 it missed a new setting and all 90 recap pages failed."""
import inspect, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nhl/game"))
import gamedata  # noqa: E402

SRC = (ROOT / "site/prototype/export_nhl_games.py").read_text()


def _stand_in(calls):
    ns = dict(FIRST=10, _W={}, _ofw=lambda ev, pre, late=False: calls.append(late) or f"model late={late}")
    exec(re.search(r"^def fit_wp\(.*?\n(?=gamedata\.fit_wp)", SRC, re.S | re.M).group(0), ns)
    return ns["fit_wp"]


def test_stand_in_takes_every_setting_and_keeps_one_fit_each():
    import pandas as pd
    calls, ev = [], pd.DataFrame(dict(game_id=[1, 20]))
    f = _stand_in(calls)
    assert [f(ev, None, late=v) for v in (False, True, False, True)] == ["model late=False", "model late=True"] * 2 and calls == [False, True]
    for name in list(inspect.signature(gamedata.fit_wp).parameters)[2:]:
        inspect.signature(f).bind(ev, None, **{name: True})


def test_a_broken_export_stops_the_build():
    assert "len(index) * 2 < len(G)" in SRC and "sys.exit" in SRC
    b = (ROOT / "site/scripts/build_live.py").read_text()
    assert b.index("export_nhl_games.py\", start") < b.index("nothing was published")
