"""Shared by the NHL and NBA recap cards: draw them beside the full page, then copy them next to the caption that posts them."""
import json, pathlib, shutil

from visual.cards import render
from visual.platforms import CARD_TALL


def save(cards, manifest):
    """cards: [(key, page, alt)] in posting order. Writes the PNGs beside `manifest` and lists them in it. render() is strict, so
    text that is cut off, too small or past the edge stops here with no manifest."""
    manifest = pathlib.Path(manifest); manifest.parent.mkdir(parents=True, exist_ok=True); manifest.unlink(missing_ok=True)
    pngs = render([p for _, p, _ in cards], manifest.with_suffix(""), size=CARD_TALL)
    manifest.write_text(json.dumps([{"png": p.name, "alt": a[:1000]} for p, (_, _, a) in zip(pngs, cards)], ensure_ascii=False, indent=1) + "\n")
    print("phone cards:", *(p.name for p in pngs))


def attempt(cards, names, manifest):
    """cards(names) drawn and saved. A card that fails never holds the recap: the full page posts alone, and the run says why."""
    pathlib.Path(manifest).unlink(missing_ok=True)
    try: save(cards(names), manifest)
    except (Exception, SystemExit) as e:
        print(f"::warning title=Phone cards not built::{pathlib.Path(manifest).stem}: {type(e).__name__}: {str(e)[:400]}".replace("\n", " "))


def publish(manifest, folder, gid):
    """Copy a game's cards to <folder>/cards/ and return the list its caption file carries ([] when none were built)."""
    manifest, folder = pathlib.Path(manifest), pathlib.Path(folder)
    for old in (folder / "cards").glob(f"{gid}_*.png"): old.unlink()
    if not manifest.exists(): return []
    (folder / "cards").mkdir(parents=True, exist_ok=True); out = []
    for i, c in enumerate(json.loads(manifest.read_text()), 1):
        shutil.copy(manifest.parent / c["png"], folder / "cards" / f"{gid}_{i}.png")
        out.append({"png": f"cards/{gid}_{i}.png", "alt": c["alt"]})
    return out
