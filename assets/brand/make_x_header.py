"""Draws the profile header (X and Bluesky, both 3:1) and the Substack banner, each in cream and dark.
python assets/brand/make_x_header.py
Cream approved by Eric, Dec 22 2026; dark is the same layout with ink and paper swapped and no bars (Eric, Dec 28 2026).
The dark headers also sit further in from both sides, because the phone apps crop the edges (Eric saw it cut off, Dec 28 2026).
In the header the left 400 px stay empty because the profile picture covers them. Uploaded by hand."""
import pathlib, sys
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from brand import mark, wordmark_font, INK, PAPER, RED

SPORTS = (("hockey", "NHL"), ("football", "NFL"), ("basketball", "NBA"))
DARK_RED = "#E8674A"  # the brand red is too dim for the rink lines on a dark ground
FILES = (("x-header", "header", False), ("x-header-dark", "header", True),
         ("bluesky-header-dark", "header", True, "@fineprintsports.bsky.social"),
         ("substack-banner", "banner", False), ("substack-banner-dark", "banner", True))
CSS = '''*{box-sizing:border-box;margin:0}
body{font-family:Lora,FinePrintLora,serif;overflow:hidden}
.lock{display:flex;align-items:center}
.name{font-weight:700;letter-spacing:-.01em;line-height:1;white-space:nowrap}
.tag{font-style:italic;white-space:nowrap}
.header{height:500px;border-top:14px solid;border-bottom:14px solid;padding:0 80px 0 400px;display:flex;flex-direction:column;justify-content:center;gap:34px}
.header .lock{gap:33px}.header .name{font-size:104px}.header .tag{font-size:44px;margin-top:12px}
.safe{padding:0 210px 0 480px;gap:30px}  /* phone apps crop both sides: everything stays between 480 and 1290 */
.safe .lock{gap:22px}.safe .name{font-size:91px}.safe .tag{font-size:39px;margin-top:11px}
.safe .row{gap:24px;padding-top:22px}.safe .sp{gap:8px}.safe .handle{font-size:24px}
.banner{height:220px;border-top:8px solid;border-bottom:8px solid;display:flex;align-items:center;justify-content:center}
.banner .lock{gap:24px}.banner .name{font-size:84px}.banner .tag{font-size:35px;margin-top:10px}
.row{display:flex;gap:44px;border-top:3px solid;padding-top:24px}
.sp{display:flex;align-items:center;gap:13px}
span{font-family:Inter;font-weight:700;font-size:26px}
.handle{margin-left:auto;align-self:center}'''


def page(kind, dark, handle="@FinePrintSports"):
    ink, paper, red = (PAPER, INK, DARK_RED) if dark else (INK, PAPER, RED)
    m = lambda px, sport: mark(px, sport, ink=ink, paper=paper).replace(RED, red)
    safe = dark and kind == "header"
    lock = (f'<div class="lock">{m(128 if safe else 150 if kind == "header" else 110, "lens")}<div><div class="name">The Fine Print</div>'
            '<div class="tag">The story behind the score</div></div></div>')
    if kind == "header":
        sports = "".join(f'<div class="sp">{m(48 if safe else 52, s)}<span>{lg}</span></div>' for s, lg in SPORTS)
        lock += f'<div class="row">{sports}<span class="handle">{handle}</span></div>'
    bars = f".{kind}{{border-color:{paper}}}" if dark else ""  # dark has no bars top and bottom (Eric, Dec 28 2026)
    return (f'<!doctype html><meta charset="utf-8">{wordmark_font()}<style>{CSS}body{{background:{paper};color:{ink}}}{bars}</style>'
            f'<div class="{kind}{' safe' if safe else ''}">{lock}</div>')


if __name__ == "__main__":
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, kind, dark, *handle in FILES:
            w, h = (1500, 500) if kind == "header" else (1100, 220)
            pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=2)
            pg.set_content(page(kind, dark, *handle)); pg.evaluate("document.fonts.ready")
            pg.screenshot(path=str(HERE / f"{name}.png")); pg.close()
        b.close()
