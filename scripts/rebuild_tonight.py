"""Right before the NHL Tonight page posts: draw it again from the morning's own config, with the starters published now.

The page is built about 8:45 AM and posts at 4:30 PM. A starting goalie announced or changed in between would leave the page
wrong, and the league check (social/league_check.py) would hold it. This redraws the same page, same words, same layout, with
the goalies ESPN lists at this moment and the win chances that go with them. When the injury report can't be read (wait_for_report.py
has already tried for up to an hour), the page prints the time of the list it used. If anything here fails, the morning page is left
as it was and the league check decides whether it can post.

    python scripts/rebuild_tonight.py 2026-12-29
"""
import json, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def changes(old, new):
    """What differs between two saved game lists: goalie names and modeled win chances."""
    out, was = [], {(g["away"]["abbr"], g["home"]["abbr"]): g for g in (old or {}).get("games", [])}
    for g in new.get("games", []):
        k = (g["away"]["abbr"], g["home"]["abbr"]); o = was.get(k)
        if o is None: out.append(f"{k[0]} at {k[1]}: not on the morning page"); continue
        a, b = [[r[0] for r in (x.get("box") or {}).get("rows") or []] for x in (o, g)]
        if a != b: out.append(f"{k[0]} at {k[1]}: goalies {' and '.join(a) or 'none'} -> {' and '.join(b) or 'none'}")
    return out


def main(day):
    cfg, saved = ROOT / f"configs/tonight_{day}.py", ROOT / f"data/tonight/nhl_{day}.json"
    live = ROOT / f"graphics/tonight/tonight_{day}.png"
    if not cfg.exists() or not live.exists():
        print(f"no Tonight page for {day}: nothing to rebuild"); return
    import daylog
    sys.path[:0] = [str(ROOT / "nhl/game"), str(ROOT / "scripts")]
    import news, rebuild_nba_tonight as N
    f = news.SAVED / f"news_{day}.json"; kept = json.loads(f.read_text()) if f.exists() else {}
    rep = news.fetch_report(day)                # cached, so the model below reads exactly this one
    asof = None if news.readable(rep) else "Injuries, goalies as of " + N.clock(kept.get("injuries_utc") or kept.get("fetched_utc"))
    if asof: print(f"::warning title=NHL injury list or starters not refreshed::{asof}, printed on the page")
    old = json.loads(saved.read_text()) if saved.exists() else None
    try: m = daylog.load_cfg(cfg)               # runs the model with the starters published now
    except SystemExit:                          # no starters to read at all: the morning page stays, and its phone cards say how old it is
        if asof and saved.exists(): N.stamp(saved, asof)
        raise
    if m.MODEL_V != "v3":
        sys.exit(f"{cfg.name}: the current win-chance model did not run ({m.MODEL_V}): the morning page is left alone")
    if str(m.pd_ts(m.DATE_LONG).date()) != day:
        sys.exit(f"{cfg.name} is for {m.DATE_LONG}, not {day}: left alone")
    out = ROOT / f"out/tonight_{day}.png"; out.parent.mkdir(exist_ok=True)
    if asof: m.MODEL_NOTE += f" {asof}."
    m.render(out)
    if asof: N.stamp(saved, asof)
    diff = changes(old, json.loads(saved.read_text()))
    shutil.copy(out, live)
    print(f"Tonight page for {day} redrawn: " + ("; ".join(diff) if diff else "same goalies as this morning"))


if __name__ == "__main__":
    main(sys.argv[1])
