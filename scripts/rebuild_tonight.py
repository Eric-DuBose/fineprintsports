"""Right before the NHL Tonight page posts: draw it again from the morning's own config, with the starters published now.

The page is built about 8:45 AM and posts at 4:30 PM. A starting goalie announced or changed in between would leave the page
wrong, and the league check (social/league_check.py) would hold it. This redraws the same page, same words, same layout, with
the goalies ESPN lists at this moment and the win chances that go with them. If anything here fails, the morning page is left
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
    old = json.loads(saved.read_text()) if saved.exists() else None
    m = daylog.load_cfg(cfg)                    # runs the model with the starters published now
    if m.MODEL_V != "v3":
        sys.exit(f"{cfg.name}: the current win-chance model did not run ({m.MODEL_V}): the morning page is left alone")
    if str(m.pd_ts(m.DATE_LONG).date()) != day:
        sys.exit(f"{cfg.name} is for {m.DATE_LONG}, not {day}: left alone")
    out = ROOT / f"out/tonight_{day}.png"; out.parent.mkdir(exist_ok=True)
    m.render(out)
    diff = changes(old, json.loads(saved.read_text()))
    shutil.copy(out, live)
    print(f"Tonight page for {day} redrawn: " + ("; ".join(diff) if diff else "same goalies as this morning"))


if __name__ == "__main__":
    main(sys.argv[1])
