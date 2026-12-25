"""Copies of the NHL and NBA logos with the empty border cut off (assets/logos_tight), so the mark fills its space beside a team
name and its colors show at that size (Eric, Dec 22 2026, on St. Louis). Only the viewBox changes; the artwork is untouched.
Run again when a logo file in assets/logos changes: python scripts/tight_logos.py"""
import base64, io, pathlib, re, sys

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import logo_ink   # noqa: E402

BG = (255, 0, 255)


def tight(page, svg):
    root = re.search(r"<svg[^>]*>", svg).group(0); vb = re.search(r'viewBox="([^"]+)"', root)
    x, y, w, h = (map(float, re.split(r"[ ,]+", vb.group(1).strip())) if vb else
                  (0, 0, *(float(re.search(rf'\b{k}="([\d.]+)', root).group(1)) for k in ("width", "height"))))
    k = 1000 / max(w, h); src = base64.b64encode(svg.encode()).decode()
    page.set_content(f'<body style="margin:0;background:#f0f"><img src="data:image/svg+xml;base64,{src}" style="width:{w * k}px;height:{h * k}px;display:block">')
    page.wait_for_function("document.images[0].complete")
    im = Image.open(io.BytesIO(page.screenshot())).convert("RGB").crop((0, 0, int(w * k), int(h * k)))
    l, t, r, b = ImageChops.difference(im, Image.new("RGB", im.size, BG)).getbbox()
    box = f"{x + (l - 2) / k:.2f} {y + (t - 2) / k:.2f} {(r - l + 4) / k:.2f} {(b - t + 4) / k:.2f}"
    return svg.replace(root, re.sub(r'\s(viewBox|width|height)="[^"]*"', "", root).replace("<svg", f'<svg viewBox="{box}"', 1), 1)


if __name__ == "__main__":
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/opt/pw-browsers/chromium" if pathlib.Path("/opt/pw-browsers/chromium").exists() else None)
        page = b.new_page(viewport={"width": 1000, "height": 1000})
        for lg, teams in logo_ink.PAL.items():
            out = ROOT / "assets/logos_tight" / lg; out.mkdir(parents=True, exist_ok=True)
            for t in teams:
                (out / f"{t}.svg").write_text(tight(page, (ROOT / f"assets/logos/{lg}/{t}.svg").read_text()))
