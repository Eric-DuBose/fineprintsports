"""Phone legibility audit for any finished PNG.

    python3 -m visual.audit graphics/standings/nhl_321_2026-12-10.png [more.png ...] [--sheet out/visual/] [--json]

For each image: OCR every word (tesseract), estimate its font size, convert to phone points in each feed
(visual/platforms.py), and score how much of the text a reader can see without zooming. With --sheet it also
writes a review sheet: a zoom map (red = must zoom, amber = squint) beside the image as X, Instagram and
Bluesky actually draw it on a phone, crops included.

Needs the `tesseract` binary (apt-get install tesseract-ocr). Works on old renders too, since it reads pixels.
"""
import argparse, csv, io, json, pathlib, statistics, subprocess, sys

from PIL import Image, ImageDraw, ImageFont

from visual.platforms import PLATFORMS, FEEDS, READ_OK, READ_MIN, feed_box, scale_to_phone

ASC = set("ABCDEFGHIJKLMNOPQRSTUVWXYZbdfhklt0123456789%$#&?!/()[]{}|@")
DESC = set("gjpqy()[]{}|,;@")
FONT_DIR = pathlib.Path("/usr/share/fonts/opentype/inter")


def _font(size, bold=False):
    for name in (("Inter-Bold.otf" if bold else "Inter-Regular.otf"), "Inter-Medium.otf"):
        f = FONT_DIR / name
        if f.exists():
            return ImageFont.truetype(str(f), size)
    return ImageFont.load_default()


def words(png):
    """OCR word boxes [{text,x,y,w,h,font_px}] in image pixels. font_px is the estimated CSS-equivalent font size."""
    out = subprocess.run(["tesseract", str(png), "stdout", "--psm", "11", "tsv"],
                         capture_output=True, text=True, check=True).stdout
    rows = []
    for r in csv.DictReader(io.StringIO(out), delimiter="\t", quoting=csv.QUOTE_NONE):
        t = (r.get("text") or "").strip()
        try:
            conf = float(r["conf"])
        except (TypeError, ValueError):
            continue
        if conf < 55 or sum(c.isalnum() for c in t) < 2:
            continue
        h = int(r["height"])
        a, d = any(c in ASC for c in t), any(c in DESC for c in t)
        ratio = 0.95 if (a and d) else 0.74 if a else 0.70 if d else 0.53   # box height / font size, Inter & Lora
        rows.append({"text": t, "x": int(r["left"]), "y": int(r["top"]), "w": int(r["width"]), "h": h,
                     "font_px": h / ratio})
    return rows


def audit(png):
    im = Image.open(png)
    W, H = im.size
    ws = words(png)
    res = {"file": str(png), "size": [W, H], "aspect": round(W / H, 3), "words": len(ws),
           "bytes": pathlib.Path(png).stat().st_size, "platforms": {}}
    chars = sum(len(w["text"]) for w in ws) or 1
    for k in PLATFORMS:
        s = scale_to_phone(W, k)
        _, shown_h, crop = feed_box(W, H, k)
        pts = [(w["font_px"] * s, len(w["text"])) for w in ws]
        zoom = sum(n for p, n in pts if p < READ_MIN) / chars
        small = sum(n for p, n in pts if READ_MIN <= p < READ_OK) / chars
        res["platforms"][k] = {
            "label": PLATFORMS[k]["label"], "shown_pt": [round(PLATFORMS[k]["width"]), round(shown_h)],
            "crop": round(crop, 3),
            "median_pt": round(statistics.median([p for p, _ in pts]), 1) if pts else None,
            "largest_pt": round(max([p for p, _ in pts] or [0]), 1),
            "must_zoom": round(zoom, 3), "squint": round(small, 3), "readable": round(1 - zoom - small, 3),
        }
    x = res["platforms"]["x"]
    # One number to track per graphic: share of text readable unzoomed in the narrowest common feed (X).
    res["phone_score"] = round(100 * (x["readable"] + 0.5 * x["squint"]) * (1 - x["crop"]))
    res["_words"] = ws
    return res


def _phone(im, key, scale=2):
    """The image as the feed draws it, at `scale` px per point, with the feed's crop applied."""
    W, H = im.size
    w, h, crop = feed_box(W, H, key)
    pw, ph = round(w * scale), round(h * scale)
    p = PLATFORMS[key]
    if p.get("force_ar") and W / H > p["force_ar"]:
        cw = H * p["force_ar"]; x0 = (W - cw) / 2
        return im.crop((round(x0), 0, round(x0 + cw), H)).resize((pw, ph), Image.LANCZOS), crop
    keep = H * (1 - crop); y0 = (H - keep) / 2
    return im.crop((0, round(y0), W, round(y0 + keep))).resize((pw, ph), Image.LANCZOS), crop


def sheet(png, res, out):
    """Review sheet: zoom map + X / Instagram / Bluesky phone renders at true size (2 px per point)."""
    im = Image.open(png).convert("RGB")
    W, H = im.size
    zm_w = 780; z = zm_w / W
    zm = im.resize((zm_w, round(H * z)), Image.LANCZOS)
    ov = Image.new("RGBA", zm.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    s = scale_to_phone(W, "x")
    for w in res["_words"]:
        p = w["font_px"] * s
        if p >= READ_OK:
            continue
        col = (214, 40, 40, 110) if p < READ_MIN else (240, 170, 0, 90)
        d.rectangle([w["x"] * z, w["y"] * z, (w["x"] + w["w"]) * z, (w["y"] + w["h"]) * z], fill=col)
    zm = Image.alpha_composite(zm.convert("RGBA"), ov).convert("RGB")
    phones = [(k, *_phone(im, k)) for k in ("x", "ig", "bsky")]
    pad, top = 40, 150
    width = pad + zm_w + sum(p.width + pad for _, p, _ in phones) + pad
    height = top + max([zm.height] + [p.height for _, p, _ in phones]) + 210
    S = Image.new("RGB", (width, height), "#FFFFFF"); d = ImageDraw.Draw(S)
    name = pathlib.Path(png).name
    d.text((pad, 34), name, fill="#1A1612", font=_font(34, True))
    x = res["platforms"]["x"]
    d.text((pad, 84), f"Phone score {res['phone_score']}/100 on X   ·   text you must zoom to read: {x['must_zoom']:.0%}"
                      f"   ·   squint: {x['squint']:.0%}   ·   median text {x['median_pt']} pt (want 11+)",
           fill="#1A1612", font=_font(24))
    S.paste(zm, (pad, top))
    d.text((pad, top + zm.height + 14), "Zoom map, judged at X feed size. Red: must zoom (under 8 pt).",
           fill="#B4361B", font=_font(22, True))
    d.text((pad, top + zm.height + 44), "Amber: squint (8 to 11 pt). Clear: reads at arm's length.",
           fill="#8A6A00", font=_font(22, True))
    cx = pad + zm_w + pad
    for k, p, crop in phones:
        S.paste(p, (cx, top)); d.rectangle([cx - 1, top - 1, cx + p.width, top + p.height], outline="#1A1612", width=2)
        r = res["platforms"][k]
        d.text((cx, top - 44), f"{PLATFORMS[k]['label']}, actual size", fill="#1A1612", font=_font(24, True))
        lines = [f"{r['shown_pt'][0]} x {r['shown_pt'][1]} pt on screen",
                 f"must zoom {r['must_zoom']:.0%} · squint {r['squint']:.0%}",
                 ("cropped: " + f"{r['crop']:.0%} hidden") if r["crop"] > 0.005 else "shown whole"]
        for i, t in enumerate(lines):
            d.text((cx, top + p.height + 14 + 30 * i), t, fill="#B4361B" if "cropped" in t else "#1A1612", font=_font(22))
        cx += p.width + pad
    d.text((pad, height - 50), "Phone renders are 2 px per point, which is what a retina phone shows. Hold the screen at arm's length to judge.",
           fill="#555", font=_font(20))
    out = pathlib.Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    S.save(out, optimize=True)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("png", nargs="+")
    ap.add_argument("--sheet", help="folder for review sheets")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    allres = []
    for f in a.png:
        r = audit(f)
        if a.sheet:
            r["sheet"] = str(sheet(f, r, pathlib.Path(a.sheet) / (pathlib.Path(f).stem.replace(" ", "_") + "_phone.png")))
        r.pop("_words")
        allres.append(r)
        if not a.json:
            x = r["platforms"]["x"]
            print(f"{r['phone_score']:>3}/100  zoom {x['must_zoom']:>4.0%}  squint {x['squint']:>4.0%}  "
                  f"median {x['median_pt']:>4} pt  crop {x['crop']:.0%}  {f}")
    if a.json:
        json.dump(allres, sys.stdout, indent=1)
    return allres


if __name__ == "__main__":
    main()


def compare(before, afters, out, platform="x", title=""):
    """Before/after at true feed size: the current graphic next to each variant image, as `platform` draws them,
    with each one's phone score. This is the sheet Eric reviews."""
    im_list = [("Now", before)] + [(f"Phone card {i}", a) for i, a in enumerate(afters, 1)]
    tiles = []
    for label, f in im_list:
        r = audit(f)
        p, _ = _phone(Image.open(f).convert("RGB"), platform)
        tiles.append((label, p, r))
    pad, top = 40, 160
    width = pad + sum(p.width + pad for _, p, _ in tiles)
    height = top + max(p.height for _, p, _ in tiles) + 150
    S = Image.new("RGB", (width, height), "#FFFFFF"); d = ImageDraw.Draw(S)
    d.text((pad, 30), title or pathlib.Path(before).stem, fill="#1A1612", font=_font(36, True))
    d.text((pad, 84), f"Each image at the size the {PLATFORMS[platform]['label']} draws it on a phone (2 px per point). "
                      "Phone score = share of text a reader can see without zooming.", fill="#1A1612", font=_font(22))
    x = pad
    for i, (label, p, r) in enumerate(tiles):
        S.paste(p, (x, top)); d.rectangle([x - 1, top - 1, x + p.width, top + p.height], outline="#1A1612", width=2)
        pr = r["platforms"][platform]
        col = "#B4361B" if r["phone_score"] < 50 else "#1D7A3A"
        d.text((x, top + p.height + 14), f"{label}: phone score {r['phone_score']}", fill=col, font=_font(26, True))
        d.text((x, top + p.height + 50), f"median text {pr['median_pt']} pt · must zoom {pr['must_zoom']:.0%}",
               fill="#1A1612", font=_font(21))
        if i == 0:
            d.line([x + p.width + pad / 2, top, x + p.width + pad / 2, top + p.height], fill="#1A1612", width=3)
        x += p.width + pad
    out = pathlib.Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    S.save(out, optimize=True)
    return out
