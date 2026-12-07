import sys, asyncio, math, random
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
from brand import mark, INK, PAPER, BLUE, XICON, BSKY
from playwright.async_api import async_playwright
DARK = "#16130F"
random.seed(4)
# faint win-probability trace across the full width
pts = []; y = 250
for i in range(0, 1501, 6):
    y += random.gauss(0, 7) + (250 - y) * .04
    if 1180 < i < 1230: y -= 9
    pts.append(f"{i},{y:.1f}")
trace = " ".join(pts)
sports = "".join(f'<div class="sp">{mark(58, s, ink="#CFC6B6", paper=DARK)}<span>{lg}</span></div>' for s, lg in [("hockey","NHL"), ("football","NFL"), ("basketball","NBA"), ("baseball","MLB")])
html = f'''<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Lora:ital,wght@0,700;1,500&family=Inter:wght@600;800&display=swap" rel="stylesheet">
<style>*{{margin:0;padding:0;box-sizing:border-box}} body{{width:1500px;height:500px;background:{DARK};position:relative;overflow:hidden;font-family:Inter}}
svg.bg{{position:absolute;inset:0}}
.wrap{{position:absolute;left:400px;right:80px;top:70px}}
.t1{{font-family:Lora,serif;font-weight:700;font-size:132px;color:{PAPER};letter-spacing:-.01em;line-height:1}}
.t2{{font-family:Lora,serif;font-style:italic;font-weight:500;font-size:50px;color:#CFC6B6;margin-top:14px}}
.rule{{position:absolute;left:400px;right:80px;top:322px;border-top:2px solid #3a342c}}
.row{{position:absolute;left:400px;top:346px;display:flex;align-items:center;gap:34px}} .sp{{display:flex;align-items:center;gap:12px}} .sp span{{font-weight:800;font-size:22px;letter-spacing:.14em;color:#CFC6B6}}
.lab{{font-weight:800;font-size:17px;letter-spacing:.22em;color:#8f8676;margin-right:8px}}
.h{{position:absolute;right:80px;top:346px;font-weight:600;font-size:22px;color:#CFC6B6;text-align:right;line-height:1.55}}
</style></head><body>
<svg class="bg" viewBox="0 0 1500 500"><polyline points="{trace}" fill="none" stroke="{BLUE}" stroke-opacity=".22" stroke-width="3"/>
<line x1="0" x2="1500" y1="250" y2="250" stroke="#2b2620" stroke-dasharray="6 8"/></svg>
<div class="wrap"><div class="t1">The Fine Print</div><div class="t2">The story behind the score</div></div>
<div class="rule"></div>
<div class="row">{sports}</div>
<div class="h"><div>{XICON.replace('width="15" height="15"','width="20" height="20"')}&nbsp; @FinePrintSports</div><div>{BSKY.replace('width="16" height="15"','width="22" height="20"')}&nbsp; @fineprintsports.bsky.social</div></div>
</body></html>'''
open("/home/claude/brand/x/header.html", "w").write(html)
async def go():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={"width": 1500, "height": 500}, device_scale_factor=2)
        await pg.goto("file:///home/claude/brand/x/header.html"); await pg.wait_for_timeout(1200)
        await pg.screenshot(path="/home/claude/brand/x/FinePrint X header.png"); await b.close()
asyncio.run(go())
