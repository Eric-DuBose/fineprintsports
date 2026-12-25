"""Draws the X profile header (approved by Eric, Dec 22 2026): python assets/brand/make_x_header.py
Cream like the graphics; the left 400 px stay empty because the profile picture covers them. Upload it on X by hand."""
import pathlib, sys
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from brand import mark, wordmark_font, INK, PAPER

SPORTS = (("hockey", "NHL"), ("football", "NFL"), ("basketball", "NBA"))
sports = "".join(f'<div class="sp">{mark(52, s)}<span>{lg}</span></div>' for s, lg in SPORTS)
html = f'''<!doctype html><meta charset="utf-8">{wordmark_font()}<style>
*{{box-sizing:border-box;margin:0}}
body{{width:1500px;height:500px;background:{PAPER};color:{INK};font-family:Lora,FinePrintLora,serif;overflow:hidden}}
.page{{height:500px;border-top:14px solid;border-bottom:14px solid;padding:0 80px 0 400px;display:flex;flex-direction:column;justify-content:center;gap:34px}}
.lock{{display:flex;align-items:center;gap:33px}}
.name{{font-weight:700;font-size:104px;letter-spacing:-.01em;line-height:1;white-space:nowrap}}
.tag{{font-style:italic;font-size:44px;margin-top:12px;white-space:nowrap}}
.row{{display:flex;gap:44px;border-top:3px solid;padding-top:24px}}
.sp{{display:flex;align-items:center;gap:13px}}
span{{font-family:Inter;font-weight:700;font-size:26px}}
.handle{{margin-left:auto;align-self:center}}
</style><div class="page"><div class="lock">{mark(150, "lens")}<div><div class="name">The Fine Print</div><div class="tag">The story behind the score</div></div></div>
<div class="row">{sports}<span class="handle">@FinePrintSports</span></div></div>'''
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1500, "height": 500}, device_scale_factor=2)
    pg.set_content(html); pg.evaluate("document.fonts.ready"); pg.screenshot(path=str(HERE / "x-header.png")); b.close()
