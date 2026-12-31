"""The approved rating cards as images for a whole roster, drawn from the files cards.py writes. On call only; nothing here posts, and the images stay private like the cards.

    python3 nhl/players/card_images.py CARDS OUT --teams TBL,MIN [--only ID,ID] [--jobs 4]

Two images a player: the full card (rating_card.py) and the condensed one for a phone. Everything printed comes from the card file. When a rated skater's file has no tracking numbers, the box that
holds them gives way to one that doesn't need them, and the last three skills on the phone card to three from his own end, the same for everyone. A player without enough ice time to rate gets his season, no percentiles and no worth.
"""
import argparse, json, pathlib, re, sys, unicodedata
from concurrent.futures import ProcessPoolExecutor
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players")]
import rating_card as RC   # noqa: E402

SPOT = "Skating and shot speed"
F_ICE = ("With him on the ice", "per 60 at 5-on-5", [("xgf60", "Expected goals for"), ("xga60", "Expected goals against"), ("hqa60", "Top chances allowed"), ("sa60", "Shots allowed"), ("ga60", "Goals allowed")])
D_UP = ("Up the ice", "per 60 minutes", [("qual", "Expected score %"), ("a260", "Second assists"), ("otk60", "Offensive-zone takeaways"), ("ogive60", "Offensive-zone giveaways"), ("fhit60", "Forecheck hits")])
F_BODY = ("Body and discipline", "per 60 minutes", [("pd60", "Penalties drawn"), ("pt60", "Penalties taken"), ("blk60", "Blocked shots"), ("hit60", "Hits"), ("hitt60", "Hits taken")])
NINE = [RC.NINE[0], RC.NINE[1], ("Own end", [("dtk60", "Takeaways"), ("dgive60", "Giveaways"), ("xga60", "xG against")])]
num = lambda s: float(s.replace("\u2212", "-")); slug = lambda n: re.sub(r"[^a-z]+", "-", unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower()).strip("-")


def blocks(c):
    """His six blocks, with the tracking one swapped when the numbers aren't there."""
    out = []; have = {b[0] for b in c["blocks"]}
    for h, u, rows in c["blocks"]:
        if h == SPOT and "speed" not in c["st"]: h, u, rows = D_UP if c["G"] == "D" else F_ICE if F_BODY[0] in have else F_BODY
        RC.CG.UNIT[h] = u; out.append((h, [tuple(r) for r in rows]))
    return out


def one(job):
    path, ink, out = job; c = json.loads(pathlib.Path(path).read_text()); G = c["G"] == "G"; st = c["st"]; name = c["name"]; first, _, rest = name.partition(" "); y = lambda s: f"{s - 1:02d}-{s:02d}"; day = __import__("datetime").date.fromisoformat(c["through"])
    D = dict(slug=slug(name), team=c["team"], color=ink, title=f"{first}\n{rest}", deck=f"{c['job']}, {c['age']}. {c['pay'] or 'Pay not on file'}", center=f"Games through {day:%B} {day.day}, {day.year}")
    val = lambda k: st[k][0].replace("100.0%", "100%") if k in st else "n/a"
    if not c["rated"]: RC.season_only(D, c, val, blocks(c), out); return name
    K = {k: (None, v[1], v[2], c["of"][k]) if v[1] is not None else None for k, v in st.items()}; K = {**{k: None for _, rows in blocks(c) for k, _ in rows}, **K}; n = c["n"]; R = {"war": (c["war"][-1][1], c["all"][1], n, c["all"][0])}
    X = dict(wins=[(y(s), v) for s, v in c["war"] if v is not None], cost=[(y(m[0]), m[2], m[3]) for m in c["money"] if m[2] is not None])
    if G: X["saved"] = [(y(s), v) for s, v in c["saved"]]
    else:
        P = c["parts"]; X |= dict(total=num(c["total"]), percentiles=[(y(s), v) for s, v in c["years"]], touch=num(P["touch"]["goals"]) if "touch" in P else None)
        for k, v in P.items():
            if k != "touch": R[k] = (num(v["goals"]), v.get("rank"), n, (17, 50, 83)[v["third"]] if "third" in v else v["pct"])
    RC.draw(D, R, K, X, val, blocks(c), n, c["group"], out, small_too=True, nine=None if G or "speed" in st else NINE); return name


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cards"); ap.add_argument("out"); ap.add_argument("--teams", required=True); ap.add_argument("--only"); ap.add_argument("--jobs", type=int, default=4); A = ap.parse_args(); C = pathlib.Path(A.cards)
    I = json.loads((C / "index.json").read_text()); only = {int(i) for i in A.only.split(",")} if A.only else None; jobs = [(str(C / f"p/{x[0]}.json"), I["teams"][x[2]]["ink"], f"{A.out}/{x[2]}") for x in I["players"] if x[2] in A.teams.split(",") and (only is None or x[0] in only)]
    with ProcessPoolExecutor(A.jobs) as ex:
        for n in ex.map(one, jobs): print("drew", n, flush=True)
