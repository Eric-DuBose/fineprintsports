"""Phone-first cards: 1080x1350 (4:5) PNGs authored at 540x675 CSS px, rendered at 2x.

Every card goes through a DOM check before the screenshot: any text under CARD["min_font"] px, anything
spilling past the card edge, or overlapping text fails the render. That keeps phone-first cards phone-first.

    from visual.cards import shell, render
    html_ = shell("hockey", body_html, eyebrow="NHL · TONIGHT")
    render([html_], "out/visual/nhl_tonight_2026-12-10/phone", fmt="png")

One typeface per card (Inter); the logo wordmark is part of the logo.
"""
import pathlib, re, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from brand import mark, wordmark_font, INK, PAPER, BLUE, RED, XICON, BSKY   # noqa: E402
from visual.platforms import CARD   # noqa: E402

BASE_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:%(w)dpx;height:%(h)dpx;background:%(paper)s;color:%(ink)s;-webkit-font-smoothing:antialiased}
body{font-family:Inter,sans-serif;font-feature-settings:"tnum" 1,"ss01" 1}
.card{width:%(w)dpx;height:%(h)dpx;padding:22px 26px 16px;display:flex;flex-direction:column;overflow:hidden}
.mh{display:flex;align-items:center;justify-content:space-between;border-bottom:2px solid %(ink)s;padding-bottom:8px}
.mh .wm{display:flex;align-items:center;gap:8px;font:700 20px Lora,FinePrintLora,serif;letter-spacing:-.01em}
.mh .eb{font:800 16px Inter;letter-spacing:.08em;color:%(red)s;text-transform:uppercase}
.ft{margin-top:auto;display:flex;align-items:flex-end;gap:12px;border-top:1px solid %(ink)s40;padding-top:9px;font:500 16px/1.3 Inter;color:#4A4239}
.ft .src{flex:1;min-width:0;margin:0;padding:0}
.fp-h{display:flex;align-items:center;gap:6px;margin-left:auto;font-weight:700;color:%(ink)s;white-space:nowrap}
.src.own{margin-top:auto;font:500 16px Inter;color:#4A4239;padding-bottom:6px}
.ft.own{justify-content:center;gap:0;border-top:2px solid %(ink)s;padding-top:8px;font:600 16px Inter;color:%(ink)s;white-space:nowrap}
h1{font:800 38px/1.05 Inter;letter-spacing:-.02em;margin:14px 0 6px}
h2{font:800 26px/1.1 Inter;letter-spacing:-.01em}
.deck{font:500 20px/1.3 Inter;margin-bottom:10px}
.k{font:800 16px Inter;letter-spacing:.08em;text-transform:uppercase;color:%(red)s}
.mute{color:#4A4239}
"""

CHECK_JS = """<script>setTimeout(()=>{const bad=[];const MIN=%(min)d;const W=%(w)d,H=%(h)d;
const tw=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
while(n=tw.nextNode()){const t=n.textContent.trim();if(!t)continue;const el=n.parentElement;
 if(el.closest('svg.logo'))continue;const fs=parseFloat(getComputedStyle(el).fontSize);
 if(fs<MIN-0.01)bad.push('small '+fs+'px "'+t.slice(0,24)+'"');
 const r=document.createRange();r.selectNodeContents(n);const b=r.getBoundingClientRect();
 if(b.width&&(b.right>W+0.5||b.bottom>H+0.5||b.left<-0.5))bad.push('outside "'+t.slice(0,24)+'"');}
document.querySelectorAll('.card *').forEach(e=>{if(e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).overflow!='visible')bad.push('clipped '+e.className)});
document.querySelectorAll('img').forEach(e=>{if(e.complete&&!e.naturalWidth)bad.push('missing image '+e.src.split('/').pop().slice(0,40))});
document.body.setAttribute('data-card-problems',bad.join('; '))},250)</script>"""


def shell(sport, body, eyebrow="", footer_left=None, source="", size=CARD, css=""):
    """One card page. `body` is the card's content; masthead and footer are added here. The footer is one line (Eric, Dec 25 2026):
    the card's note on the left, the handle on the right. A page that brings its own footer_left keeps that instead."""
    foot = (f'<div class="src own">{source}</div><div class="ft own">{footer_left}</div>' if footer_left else
            f'<div class="ft"><div class="src">{source}</div><span class="fp-h">{XICON}{BSKY}&nbsp;FinePrintSports</span></div>')
    base = BASE_CSS % dict(w=size["w"], h=size["h"], ink=INK, paper=PAPER, red=RED)
    logo = mark(26, sport).replace("<svg ", '<svg class="logo" ', 1)
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{base}{css}</style>{wordmark_font()}</head><body><div class="card">'
            f'<div class="mh"><div class="wm">{logo}The Fine Print</div><div class="eb">{eyebrow}</div></div>'
            f'{body}{foot}</div>'
            + CHECK_JS % dict(min=size["min_font"], w=size["w"], h=size["h"]) + "</body></html>")


def render(pages, out_stem, size=CARD, strict=True):
    """Render each page to <out_stem>_<i>.png (1-based). Returns the PNG paths. Raises on a failed check if strict."""
    out_stem = pathlib.Path(out_stem).resolve(); out_stem.parent.mkdir(parents=True, exist_ok=True)
    outs, problems = [], []
    for i, page in enumerate(pages, 1):
        h = out_stem.parent / f"{out_stem.name}_{i}.html"; h.write_text(page)
        png = h.with_suffix(".png")
        args = ["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                f"--window-size={size['w']},{size['h']}"]
        dom = subprocess.run(args + ["--virtual-time-budget=1500", "--dump-dom", h.as_uri()],
                             capture_output=True, text=True, check=True).stdout
        m = re.search(r'data-card-problems="([^"]*)"', dom)
        if m and m.group(1):
            problems.append(f"{png.name}: {m.group(1)}")
        subprocess.run(args + [f"--force-device-scale-factor={size['scale']}", f"--screenshot={png}", h.as_uri()],
                       check=True, capture_output=True)
        h.unlink()
        outs.append(png)
    if problems and strict:
        raise SystemExit("Phone card check failed:\n  " + "\n  ".join(problems))
    for p in problems:
        print("WARN", p, file=sys.stderr)
    return outs
