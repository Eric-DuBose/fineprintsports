"""The improvement loop: render variants of a graphic, score them for phones, keep a log, record Eric's call.

    python3 -m visual.loop run nhl_tonight --date 2026-12-10        # render phone cards + exports + review sheets
    python3 -m visual.loop run nhl_standings --date 2026-12-10
    python3 -m visual.loop run nba_recap --facts graphics/nba/2026-12-08/401937080.json
    python3 -m visual.loop verdict <run id> keep "Eric: love the slate card, drop card 3"
    python3 -m visual.loop report                                    # rewrites docs/visual/LOOP.md

Every run appends one line to docs/visual/loop.jsonl: what was rendered, each image's phone score, and (later)
Eric's verdict. The Visual Editor reads that log before proposing the next change, so ideas Eric turned down
are not proposed again and the scores show whether a change actually helped.

Outputs land in out/visual/<kind>_<date>/:
  phone_N.png        the phone-first cards (1080x1350, or 1080x1440 for 3:4 kinds)
  ig/phone_N.jpg     Instagram copies (its API takes JPEG only; every slide shares the first slide's ratio)
  reel/phone_N.png   1080x1920 frames with the card inside the Reels/TikTok safe area (top 220 px and
                     bottom 420 px are covered by app buttons)
  compare_x.png      before/after at true X feed size, with phone scores
  *_phone.png        the full audit sheet (zoom map + X, Instagram, Bluesky at actual size) for the current graphic
"""
import argparse, datetime as dt, glob, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from visual import audit as A   # noqa: E402

LOG = ROOT / "docs/visual/loop.jsonl"
REPORT = ROOT / "docs/visual/LOOP.md"
REEL = (1080, 1920, 220, 420)   # w, h, top UI band, bottom UI band
PAPER = (244, 239, 230)


def _nhl_tonight(a, out):
    from visual.phone import nhl_tonight
    cfg = ROOT / f"configs/tonight_{a.date}.py"
    args = [str(cfg), "--out", str(out)] + (["--published", a.published] if a.published else [])
    return nhl_tonight.main(args), ROOT / f"graphics/tonight/tonight_{a.date}.png"


def _nhl_standings(a, out):
    from visual.phone import nhl_standings
    through = (dt.date.fromisoformat(a.date) - dt.timedelta(days=1)).isoformat()
    csv = ROOT / f"data/standings_{through}.csv"
    return nhl_standings.main([str(csv), "--through", through, "--out", str(out)]), ROOT / f"graphics/standings/nhl_321_{a.date}.png"


def _nba_recap(a, out):
    from visual.phone import nba_recap
    facts = pathlib.Path(a.facts)
    d = json.load(open(facts))
    return nba_recap.main([str(facts), "--out", str(out)]), facts.parent / d["png"]


KINDS = {"nhl_tonight": _nhl_tonight, "nhl_standings": _nhl_standings, "nba_recap": _nba_recap}


def exports(pngs, out):
    """Instagram JPEGs and 9:16 Reels/TikTok frames for each card."""
    from PIL import Image
    (out / "ig").mkdir(exist_ok=True); (out / "reel").mkdir(exist_ok=True)
    w, h, top, bot = REEL
    for p in pngs:
        im = Image.open(p).convert("RGB")
        im.save(out / "ig" / (p.stem + ".jpg"), quality=92, optimize=True)
        box_h = h - top - bot
        s = min(w / im.width, box_h / im.height)
        r = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        f = Image.new("RGB", (w, h), PAPER)
        f.paste(r, ((w - r.width) // 2, top + (box_h - r.height) // 2))
        f.save(out / "reel" / p.name, optimize=True)


def run(a):
    date = a.date or dt.date.today().isoformat()
    tag = date if a.kind != "nba_recap" else pathlib.Path(a.facts).stem
    out = ROOT / "out/visual" / f"{a.kind}_{tag}"
    pngs, before = KINDS[a.kind](a, out)
    pngs = [pathlib.Path(p) for p in pngs]
    exports(pngs, out)
    rb = A.audit(before); A.sheet(before, rb, out / (before.stem.replace(" ", "_") + "_phone.png"))
    A.compare(before, pngs, out / "compare_x.png", title=f"{a.kind} {tag}: now vs phone-first")
    rec = {"id": f"{a.kind}-{tag}-{dt.datetime.now():%H%M%S}", "when": dt.datetime.now().isoformat(timespec="seconds"),
           "kind": a.kind, "tag": tag, "before": {"file": str(before.relative_to(ROOT)) if before.is_relative_to(ROOT) else str(before),
                                                   "phone_score": rb["phone_score"]},
           "variant": a.variant, "note": a.note or "",
           "cards": [{"file": str(p.relative_to(ROOT)), "phone_score": A.audit(p)["phone_score"]} for p in pngs],
           "verdict": None}
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a") as f:
        f.write(json.dumps(rec) + "\n")
    print(json.dumps(rec, indent=1))
    report()


def verdict(a):
    rows = [json.loads(l) for l in open(LOG)]
    hit = [r for r in rows if r["id"] == a.id]
    if not hit:
        raise SystemExit(f"no run {a.id}")
    for r in hit:
        r["verdict"] = {"call": a.call, "note": a.note or "", "when": dt.date.today().isoformat()}
    LOG.write_text("".join(json.dumps(r) + "\n" for r in rows))
    report()


def report(_=None):
    rows = [json.loads(l) for l in open(LOG)] if LOG.exists() else []
    lines = ["# Visual improvement loop", "",
             "Written by `python3 -m visual.loop report` from `loop.jsonl`. Phone score: share of the text a reader",
             "can see in the X feed on a phone without zooming (0 to 100). See docs/visual/VISUAL-EDITOR.md.", "",
             "| Run | Kind | Variant | Now | Phone cards | Eric's call |", "|---|---|---|---|---|---|"]
    for r in rows:
        v = r.get("verdict") or {}
        call = f'{v.get("call", "")} {v.get("note", "")}'.strip() or "waiting"
        cards = ", ".join(str(c["phone_score"]) for c in r["cards"])
        lines.append(f'| {r["id"]} | {r["kind"]} | {r.get("variant") or ""} | {r["before"]["phone_score"]} | {cards} | {call} |')
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run"); r.add_argument("kind", choices=list(KINDS)); r.add_argument("--date")
    r.add_argument("--facts"); r.add_argument("--published"); r.add_argument("--variant", default="phone-v1"); r.add_argument("--note")
    v = sp.add_parser("verdict"); v.add_argument("id"); v.add_argument("call", choices=["keep", "change", "drop"]); v.add_argument("note", nargs="?")
    sp.add_parser("report")
    a = ap.parse_args(argv)
    {"run": run, "verdict": verdict, "report": report}[a.cmd](a)


if __name__ == "__main__":
    main()
