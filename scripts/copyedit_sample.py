"""Run the caption writers and the Copy Editor gate over the newest committed captions; write before/after.

Usage: python scripts/copyedit_sample.py [--limit 10]     (paid calls; never more than MAX captions; needs ANTHROPIC_API_KEY; posts nothing)
Writes docs/copy/COPY-EDITOR-SAMPLES.md and .json. Runs in Actions (.github/workflows/copyedit-samples.yml).

Before = the caption as committed (most of these went out this week).
After  = for NBA standings/tonight and NFL standings, the rewritten caption writer (social/story_rules.py) and then
         the Copy Editor; for everything else (NHL desk captions, recaps), the Copy Editor on the committed caption.
"""
import datetime as dt, glob, json, os, pathlib, re, sys, traceback

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "social"), str(ROOT / "nba"), str(ROOT)]
import copyedit  # noqa: E402
from hook import hook, TOP_MODEL  # noqa: E402

OUT = ROOT / "docs/copy"
MAX = 25   # most captions one run may send, whatever --limit says


def items():
    for f in sorted(glob.glob(str(ROOT / "graphics/**/*.json"), recursive=True)):
        rel = os.path.relpath(f, ROOT)
        if any(x in rel for x in ("/posted/", "/release/", "/repost/")):
            continue
        d = json.load(open(f))
        caps = [("", d)] if "text" in d else [(k, v) for k, v in d.items() if isinstance(v, dict) and "text" in v]
        for k, c in caps:
            yield rel, k, c


def classify(rel, k, c):
    """(sport, post type, png path, extra facts from the story file)"""
    p = pathlib.Path(rel)
    if rel.startswith("graphics/captions/"):
        d = p.stem
        png = ROOT / (f"graphics/standings/nhl_321_{d}.png" if k == "standings" else f"graphics/tonight/tonight_{d}.png")
        import captions
        return "NHL", k, png, captions.facts(d)
    if rel.startswith("graphics/nba/captions/"):
        return "NBA", k.replace("nba-", ""), ROOT / "graphics/nba" / c.get("png", ""), {}
    if rel.startswith("graphics/nfl/weekly/"):
        return "NFL", p.stem.split("_")[1], p.parent / c.get("png", ""), {}
    sport = rel.split("/")[1].upper()
    gid = p.stem
    story = {"NBA": ROOT / f"nba/stories/{gid}.json", "NFL": ROOT / f"nfl/stories/{gid}.json",
             "NHL": ROOT / f"nhl/game/stories/{gid}.json"}[sport]
    st = json.loads(story.read_text()) if story.exists() else {}
    extra = {k2: st[k2] for k2 in ("deck", "verdict", "kicker", "fine_print", "calls", "vt") if st.get(k2)}
    png = ROOT / p.parent / c.get("png", f"{gid}.png")
    return sport, "recap", png, extra


def rewrite(sport, kind, rel, c):
    """The new caption writer's version, where we can rebuild it from committed data. None = keep the committed text."""
    if sport == "NBA" and kind in ("standings", "tonight"):
        import caption as nba_caption
        d = dt.date.fromisoformat(pathlib.Path(rel).stem)
        return (nba_caption.standings if kind == "standings" else nba_caption.tonight)(d)
    if sport == "NFL" and kind == "standings":
        f = c.get("facts", {})
        (fav, sb), a1, n1 = f["top_super_bowl_odds"][0], f["afc_1"], f["nfc_1"]
        plain = f"The {a1[0]} ({a1[1]}) and {n1[0]} ({n1[1]}) hold the top seeds."
        if fav in (a1[0], n1[0]):
            plain += f" Our model gives the {fav} the best Super Bowl chance, {sb:.0f}%."
        else:
            plain = plain[:-1] + f", but our model likes the {fav} most to win the Super Bowl."
        facts = {"week": f["week"], "afc_1": a1, "nfc_1": n1, "super_bowl_favorite": [fav, f"{sb:.0f}%"]}
        head = f"NFL standings through Week {f['week']}"
        tags = c["text"].strip().splitlines()[-1]
        return {"text": "\n\n".join([head, hook(plain, facts, "NFL standings", 200, model=TOP_MODEL), tags]),
                "facts": facts, "headline": head, "plain": plain, "alt": c.get("alt", "")}
    return None


def main():
    rows = []
    n = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 10
    day = lambda it: (re.findall(r"20\d\d-\d\d-\d\d", it[0]) or [""])[-1]
    for rel, k, c in sorted(items(), key=day, reverse=True)[:max(0, min(n, MAX))]:
        sport, kind, png, extra = classify(rel, k, c)
        print(f"== {sport} {kind} {rel} {k}", flush=True)
        rep = None
        row = {"sport": sport, "type": kind, "file": rel + (f" [{k}]" if k else ""), "before": c["text"]}
        try:
            new = rewrite(sport, kind, rel, c)
            cap = new or c
            row["writer"] = cap["text"] if new else None
            facts = {**(c.get("facts") or {}), **(cap.get("facts") or {}), **extra}
            out, rep = copyedit.edit(cap["text"], f"{sport} {kind}", facts, cap.get("alt", c.get("alt", "")),
                                     png if png.exists() else None, cap.get("headline"), cap.get("plain"))
            row.update(after=out, verdict=rep["verdict"], problems=rep["problems"])
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            row.update(after=None, verdict="ERROR", problems=[f"{type(e).__name__}: {e}"])
        print(copyedit.show(rep) if rep else row, flush=True)
        rows.append(row)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "COPY-EDITOR-SAMPLES.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
    order = {"standings": 0, "tonight": 1, "schedule": 2, "recap": 3}
    md = ["# Copy Editor samples", "",
          f"The newest committed captions, run through the new caption writers and the Copy Editor gate "
          f"({copyedit.MODEL}). Generated {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC by scripts/copyedit_sample.py.", "",
          "| Verdict | Count |", "|---|---|"]
    for v in sorted({r["verdict"] for r in rows}):
        md.append(f"| {v} | {sum(r['verdict'] == v for r in rows)} |")
    for r in sorted(rows, key=lambda r: (r["sport"], order.get(r["type"], 9), r["file"])):
        md += ["", f"## {r['sport']} {r['type']}: `{r['file']}`", f"**Verdict: {r['verdict']}**" +
               (" (" + "; ".join(r["problems"]) + ")" if r["problems"] else ""), "", "Before (as committed):", "```", r["before"], "```"]
        if r.get("writer"):
            md += ["New caption writer:", "```", r["writer"], "```"]
        md += ["After the Copy Editor (what would post):", "```", r["after"] if r["after"] else "(held: nothing posts)", "```"]
    (OUT / "COPY-EDITOR-SAMPLES.md").write_text("\n".join(md) + "\n")
    print(f"wrote {OUT / 'COPY-EDITOR-SAMPLES.md'}")


if __name__ == "__main__":
    main()
