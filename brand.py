"""The Fine Print brand — the Lens mark, reshaped per sport. brand_html(sport=...) for footers."""
INK, PAPER, BLUE, RED = "#1A1612", "#F4EFE6", "#1E7BFF", "#B4361B"
LINE = "-42,16 -26,12 -18,18 -8,4 2,8 8,-6 16,-2 22,-22 42,-26"
_n = [0]
def _line(clip, ink, blue):
    _n[0] += 1; cid = f"fp{_n[0]}"
    return (f'<clipPath id="{cid}">{clip}</clipPath><g clip-path="url(#{cid})">'
            f'<line x1="-60" x2="60" y1="0" y2="0" stroke="{ink}" stroke-width="2" stroke-opacity=".3"/>'
            f'<polyline points="{LINE}" fill="none" stroke="{blue}" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"/></g>')
def shape(sport, ink=INK, paper=PAPER, blue=BLUE, red=RED):
    if sport == "football":
        out = "M -58 0 C -32 -46 32 -46 58 0 C 32 46 -32 46 -58 0 Z"
        inner = "M -48 0 C -26 -36 26 -36 48 0 C 26 36 -26 36 -48 0 Z"
        stripes = "".join(f'<path d="M {x} {-y} Q {x+d} 0 {x} {y}" stroke="{ink}" stroke-width="3.5" fill="none"/>' for x, d, y in ((-38, 4, 22), (38, -4, 22)))
        stripes += (f'<line x1="-16" x2="12" y1="-25" y2="-25" stroke="{ink}" stroke-width="3" stroke-linecap="round"/>' +
                    "".join(f'<line x1="{x}" x2="{x}" y1="-30" y2="-20" stroke="{ink}" stroke-width="2.6" stroke-linecap="round"/>' for x in (-12, -6, 0, 6)))
        return (f'<path d="{out}" fill="{paper}" stroke="{ink}" stroke-width="8"/>' + stripes +
                _line(f'<path d="{inner}"/>', ink, blue).replace('x1="-60" x2="60"', 'x1="-34" x2="34"'))
    if sport == "hockey":
        _n[0] += 1; rid = f"rk{_n[0]}"
        W, H, R = 58, 40, 24
        gl = 49            # goal lines
        def ends(f):
            return "".join(f(sx) for sx in (-1, 1))
        trap = ends(lambda sx: f'<polygon points="{sx*gl},-11 {sx*W},-15 {sx*W},15 {sx*gl},11" fill="none" stroke="{red}" stroke-width="1.4"/>')
        net = ends(lambda sx: f'<path d="M {sx*gl} -6 A 6 6 0 0 {0 if sx>0 else 1} {sx*gl} 6 Z" fill="#9CC3F5" fill-opacity=".5" stroke="{red}" stroke-width="1.2"/>'
                              f'<rect x="{min(sx*gl, sx*(gl+5))}" y="-4.5" width="5" height="9" rx="1.5" fill="{ink}"/>')
        goal = ends(lambda sx: f'<line x1="{sx*gl}" x2="{sx*gl}" y1="-{H}" y2="{H}" stroke="{red}" stroke-width="1.6"/>')
        blue_ = ends(lambda sx: f'<line x1="{sx*17}" x2="{sx*17}" y1="-{H}" y2="{H}" stroke="#7FA6D9" stroke-width="2.6"/>')
        dots = "".join(f'<circle cx="{x}" cy="{y}" r="1.6" fill="{red}"/>' for x in (-35, 35) for y in (-20, 20))
        circ = (f'<circle r="10" fill="none" stroke="#7FA6D9" stroke-width="1.2"/>' +
                "".join(f'<circle cx="{x}" cy="{y}" r="8" fill="none" stroke="{red}" stroke-width="1" stroke-opacity=".7"/>' for x in (-35, 35) for y in (-20, 20)))
        inner = (f'<clipPath id="{rid}"><rect x="-{W}" y="-{H}" width="{2*W}" height="{2*H}" rx="{R}"/></clipPath>'
                 f'<g clip-path="url(#{rid})">{trap}{goal}{blue_}<line x1="0" x2="0" y1="-{H}" y2="{H}" stroke="{red}" stroke-width="2.6"/>'
                 f'<line x1="0" x2="0" y1="-{H}" y2="{H}" stroke="{paper}" stroke-width="1" stroke-dasharray="2 3"/>{circ}{dots}{net}</g>')
        line = f'<polyline points="{LINE}" fill="none" stroke="{blue}" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"/>'
        halo = f'<polyline points="{LINE}" fill="none" stroke="{paper}" stroke-width="10" stroke-linejoin="round" stroke-linecap="round"/>'
        return (f'<rect x="-{W}" y="-{H}" width="{2*W}" height="{2*H}" rx="{R}" fill="{paper}"/>{inner}{halo}{line}'
                f'<rect x="-{W}" y="-{H}" width="{2*W}" height="{2*H}" rx="{R}" fill="none" stroke="{ink}" stroke-width="6"/>')
    if sport == "baseball":
        seams = "".join(f'<path d="M {sx*30} -38 Q {sx*14} 0 {sx*30} 38" stroke="{red}" stroke-width="2.5" fill="none" stroke-dasharray="3 3"/>' for sx in (-1, 1))
        return f'<circle r="44" fill="{paper}" stroke="{ink}" stroke-width="7"/>{seams}' + _line('<circle r="40"/>', ink, blue)
    if sport == "basketball":
        seams = (f'<path d="M -26 -36 Q -6 0 -26 36" stroke="{ink}" stroke-width="2.5" fill="none" stroke-opacity=".55"/>'
                 f'<path d="M 26 -36 Q 6 0 26 36" stroke="{ink}" stroke-width="2.5" fill="none" stroke-opacity=".55"/>'
                 f'<line x1="0" x2="0" y1="-41" y2="41" stroke="{ink}" stroke-width="2.5" stroke-opacity=".55"/>')
        return f'<circle r="44" fill="{paper}" stroke="{ink}" stroke-width="7"/>{seams}' + _line('<circle r="40"/>', ink, blue)
    if sport == "soccer":
        pent = lambda cx, cy, r: " ".join(f"{cx + r*__import__('math').cos(__import__('math').radians(-90+72*i)):.1f},{cy + r*__import__('math').sin(__import__('math').radians(-90+72*i)):.1f}" for i in range(5))
        panels = "".join(f'<polygon points="{pent(x, y, 8)}" fill="{ink}"/>' for x, y in ((0, -33), (-31, 10), (31, 10), (-19, 30), (19, 30)))
        return f'<circle r="44" fill="{paper}" stroke="{ink}" stroke-width="7"/>{panels}' + _line('<circle r="40"/>', ink, blue)
    if sport == "golf":
        import math
        dots = "".join(f'<circle cx="{r*math.cos(a):.1f}" cy="{r*math.sin(a):.1f}" r="2" fill="{ink}" fill-opacity=".22"/>'
                       for r in (14, 26, 36) for a in [i * 2 * math.pi / int(r / 2.2) for i in range(int(r / 2.2))])
        return f'<circle r="44" fill="{paper}" stroke="{ink}" stroke-width="7"/>{dots}' + _line('<circle r="40"/>', ink, blue)
    if sport == "tennis":
        return (f'<circle r="44" fill="{paper}" stroke="{ink}" stroke-width="7"/>'
                f'<path d="M -40 -18 Q -10 -2 -40 18 M 40 -18 Q 10 -2 40 18" stroke="{ink}" stroke-width="3" fill="none" stroke-opacity=".5"/>' + _line('<circle r="40"/>', ink, blue))
    if sport == "bowling":
        holes = "".join(f'<circle cx="{x}" cy="{y}" r="5" fill="{ink}"/>' for x, y in ((-10, -26), (4, -30), (-2, -16)))
        return f'<circle r="44" fill="{paper}" stroke="{ink}" stroke-width="7"/>{holes}' + _line('<circle r="40"/>', ink, blue)
    return f'<circle r="44" fill="{paper}" stroke="{ink}" stroke-width="9"/>' + _line('<circle r="38"/>', ink, blue)

def _hockey_alt(style, ink=INK, paper=PAPER, blue=BLUE, red=RED):
    if style == "knurl":
        ridges = "".join(f'<line x1="0" y1="-45" x2="0" y2="-50" stroke="{paper}" stroke-width="2.2" transform="rotate({i*10})"/>' for i in range(36))
        return f'<circle r="50" fill="{ink}"/>{ridges}<circle r="40" fill="{paper}"/>' + _line('<circle r="36"/>', ink, blue)
    if style == "rink":
        return (f'<rect x="-58" y="-40" width="116" height="80" rx="30" fill="{paper}" stroke="{ink}" stroke-width="7"/>'
                f'<line x1="0" x2="0" y1="-37" y2="37" stroke="{red}" stroke-width="3"/>'
                f'<line x1="-20" x2="-20" y1="-37" y2="37" stroke="{blue}" stroke-width="2" stroke-opacity=".35"/>'
                f'<line x1="20" x2="20" y1="-37" y2="37" stroke="{blue}" stroke-width="2" stroke-opacity=".35"/>'
                + _line('<rect x="-52" y="-34" width="104" height="68" rx="25"/>', ink, blue))
    if style == "stick":
        return (f'<path d="M 18 34 L 52 34 Q 60 34 60 26 L 60 22" stroke="{ink}" stroke-width="9" fill="none" stroke-linecap="round" transform="rotate(-20)"/>'
                f'<circle r="40" fill="{paper}" stroke="{ink}" stroke-width="8"/>' + _line('<circle r="35"/>', ink, blue))
    return shape("hockey", ink, paper, blue, red)
def mark(size=40, sport="lens", **kw):
    body = _hockey_alt(sport.split(":")[1], **kw) if sport.startswith("hockey:") else shape(sport, **kw)
    return f'<svg width="{size*1.25:.0f}" height="{size}" viewBox="-62 -52 124 104" style="flex:none">{body}</svg>'
def wordmark_font():
    """The wordmark's typeface, carried in the page: "Lora" when the machine has it, this copy (FinePrintLora) when
    it does not. Without it the wordmark fell back to a Times-style font on the Week 15 NFL previews."""
    import base64, pathlib
    d = pathlib.Path(__file__).resolve().parent / "assets/fonts"
    face = lambda style: (f'@font-face{{font-family:"FinePrintLora";font-weight:400 700;font-style:{style};src:url(data:font/woff2;base64,'
                          f'{base64.b64encode((d / f"lora-latin-wght-{style}.woff2").read_bytes()).decode()}) format("woff2")}}')
    return f'<style>{face("normal")}{face("italic")}</style>'
def brand_html(size=36, sport="lens", ink=INK, paper=PAPER, tagline=True, word=21):
    tl = (f'<div style="font:italic 400 {word*0.55:.1f}px Lora,FinePrintLora,serif;color:{ink};line-height:1.15;white-space:nowrap">The story behind the score</div>' if tagline else "")
    return (f'<div style="display:flex;align-items:center;gap:8px;flex:none">{mark(size, sport, ink=ink, paper=paper)}'
            f'<div>{wordmark_font()}<div style="font:700 {word}px Lora,FinePrintLora,serif;color:{ink};line-height:1.05;white-space:nowrap">The Fine Print</div>{tl}</div></div>')
XICON = '<svg width="15" height="15" viewBox="0 0 24 24" style="vertical-align:-2px"><path fill="currentColor" d="M18.9 2H22l-7.6 8.7L23 22h-6.8l-5.3-6.9L4.8 22H1.7l8.1-9.3L1 2h7l4.8 6.3L18.9 2zm-1.2 18h1.9L7.4 4H5.4l12.3 16z"/></svg>'
BSKY = '<svg width="16" height="15" viewBox="0 0 64 57" style="vertical-align:-2px"><path fill="currentColor" d="M13.9 3.8C21.2 9.3 29.1 20.5 32 26.5c2.9-6 10.8-17.2 18.1-22.7C55.4-.2 64-3.2 64 6.6c0 2-1.1 16.4-1.8 18.8-2.4 8.2-10.8 10.3-18.3 9 13.1 2.2 16.4 9.6 9.2 17-13.7 14-19.7-3.5-21.2-8-.3-.8-.4-1.2-.4-.9 0-.3-.1.1-.4.9-1.5 4.5-7.5 22-21.2 8-7.2-7.4-3.9-14.8 9.2-17-7.5 1.3-15.9-.8-18.3-9C1.1 23 0 8.6 0 6.6 0-3.2 8.6-.2 13.9 3.8z"/></svg>'
def handles_html(ink=INK, size=15):
    return (f'<div style="font:700 {size}px Inter,sans-serif;color:{ink};text-align:right;line-height:1.55;white-space:nowrap">'
            f'<div>{XICON}&nbsp; @FinePrintSports</div><div>{BSKY}&nbsp; @fineprintsports.bsky.social</div></div>')
def masthead_html(sport="lens", ink=INK, paper=PAPER, size=50, word=30, right=None, center=None):
    mid = (f'<div style="flex:1;text-align:center;font:700 17px Inter,sans-serif;letter-spacing:.04em;color:{ink}">{center}</div>') if center else ""
    return (f'<div style="display:flex;justify-content:space-between;align-items:center;padding-bottom:8px;margin-bottom:10px;border-bottom:2px solid {ink}">'
            f'{brand_html(size, sport, ink=ink, paper=paper, tagline=True, word=word)}{mid}{handles_html(ink)}</div>')


# ---- team logos (Eric OK'd Dec 12 2026; trademark risk accepted). FP_LOGOS=0 renders without them.
import os as _os, pathlib as _pl
_LOGO_ROOT = _pl.Path(__file__).resolve().parent / "assets/logos"
def team_logo_em(sport, abbr, em=0.95, gap=0.2):
    if sport == "nhl": em = em * 1.2   # NHL art sits small inside its canvas
    """Logo sized in em so it matches the text beside it (headlines). "" when off or missing."""
    if _os.environ.get("FP_LOGOS", "1") == "0": return ""
    for ext in ("svg", "png"):
        f = _LOGO_ROOT / sport / f"{abbr}.{ext}"
        if f.exists():
            return (f'<img src="{f.as_uri()}" alt="" style="height:{em}em;width:{em * (1.5 if sport == "nhl" else 1)}em;object-fit:contain;'
                    f'vertical-align:-0.12em;margin-right:{gap}em">')
    return ""


def team_logo(sport, abbr, h=26, cls="lg", tight=False):
    """<img> for a team logo, or "" when logos are off or the file is missing. sport: nfl, nhl, nba.
    tight=True (nhl, nba): the copy with the empty border cut off (assets/logos_tight), so the mark fills the same box."""
    if _os.environ.get("FP_LOGOS", "1") == "0": return ""
    for ext in ("svg", "png"):
        f = (_LOGO_ROOT.parent / "logos_tight" if tight else _LOGO_ROOT) / sport / f"{abbr}.{ext}"
        if f.exists():
            return f'<img class="{cls}" src="{f.as_uri()}" alt="" style="height:{h}px;width:{int(h * (1.5 if sport == "nhl" else 1))}px;object-fit:contain;vertical-align:middle;flex:none">'
    return ""
