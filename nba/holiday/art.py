"""Christmas art for the NBA cards: a needled fir (tree.py), wrapped presents and a live 5-on-5 possession, the last two built in 3D (same look as the NHL set).

    The 3D parts need `npm i three` once (THREE_DIR points at node_modules/three, default /tmp/three/node_modules/three). Everything is cached in out/nbaholiday/art.
"""
import hashlib, json, os, pathlib, random, subprocess

from PIL import Image

import tree

ROOT = pathlib.Path(__file__).resolve().parents[2]; OUT = ROOT / "out/nbaholiday/art"
# one matchup per division: (home, away, play, mirrored, court paint). Players run ball handler, big, corner, wing, guard:
# number (team roster page, Dec 2026), skin tone 0-3, height in feet, and a hair color or beard where he is known for one
GAMES = {"Atlantic": ("BOS", "NYK", "layup", False, "#00753F"), "Central": ("CLE", "IND", "three", False, "#6F263D"), "Southeast": ("ATL", "MIA", "layup", True, "#C8102E"),
         "Northwest": ("OKC", "POR", "screen", False, "#0072BC"), "Pacific": ("LAL", "GSW", "three", True, "#552583"), "Southwest": ("SAS", "HOU", "screen", True, "#26282B")}
MEN = dict(BOS=[("0", 2, 6.8), ("88", 2, 7.0), ("30", 0, 6.6, "#4A3222"), ("9", 1, 6.3), ("11", 0, 6.1, "#3A281C")], NYK=[("8", 3, 6.6), ("32", 2, 7.0, None, 1), ("25", 2, 6.5), ("3", 2, 6.4), ("11", 2, 6.2, None, 1)],
           CLE=[("45", 2, 6.3), ("31", 3, 6.8), ("5", 0, 6.4, "#3A281C"), ("4", 3, 6.9), ("1", 2, 6.4, None, 1)], IND=[("23", 2, 6.4), ("40", 0, 7.0, "#3A281C", 1), ("22", 2, 6.7), ("43", 3, 6.7), ("2", 2, 6.4)],
           ATL=[("1", 2, 6.7), ("17", 3, 6.8), ("3", 2, 6.3), ("5", 2, 6.6), ("7", 2, 6.4)], MIA=[("22", 2, 6.5), ("7", 3, 6.9), ("9", 0, 6.4, "#B08A55"), ("13", 3, 6.8), ("2", 3, 6.0)],
           OKC=[("2", 2, 6.5), ("55", 0, 7.0, "#6B4A2E", 1), ("8", 2, 6.5), ("3", 2, 6.2), ("9", 0, 6.4, "#C9A889")], POR=[("5", 2, 6.3), ("23", 0, 7.1, "#3A281C"), ("33", 3, 6.6), ("8", 0, 6.7, "#4A3222", 1), ("0", 2, 6.2)],
           LAL=[("15", 0, 6.4, "#4A3222"), ("14", 0, 7.0, "#4A3222"), ("12", 0, 6.6, "#6B4A2E"), ("4", 2, 6.5), ("5", 2, 6.4)], GSW=[("2", 0, 6.3, "#4A3222"), ("23", 2, 6.5, None, 1), ("15", 1, 6.6), ("1", 2, 6.7), ("30", 1, 6.2, None, 1)],
           SAS=[("4", 2, 6.3), ("1", 2, 7.4), ("24", 2, 6.5), ("30", 2, 6.6), ("5", 2, 6.5)], HOU=[("1", 2, 6.6), ("28", 0, 6.9, "#3A281C", 1), ("10", 2, 6.8), ("7", 2, 6.9), ("5", 2, 6.0, None, 1)])
# box and ribbon per team, from the club's own colors
BOX = dict(ATL=("#C8102E", "#FDB927"), BKN=("#111111", "#FFFFFF"), BOS=("#007A33", "#FFFFFF"), CHA=("#1D1160", "#00A3AD"), CHI=("#CE1141", "#111111"), CLE=("#6F263D", "#FFB81C"), DAL=("#0064B1", "#BBC4CA"), DEN=("#0E2240", "#FEC524"), DET=("#1D42BA", "#C8102E"), GSW=("#1D428A", "#FFC72C"),
           HOU=("#CE1141", "#FFFFFF"), IND=("#002D62", "#FDBB30"), LAC=("#0C2340", "#C8102E"), LAL=("#552583", "#FDB927"), MEM=("#5D76A9", "#F5B112"), MIA=("#98002E", "#F9A01B"), MIL=("#00471B", "#EEE1C6"), MIN=("#236192", "#78BE20"), NOP=("#0C2340", "#B4975A"), NYK=("#1D58B0", "#F58426"),
           OKC=("#0A7EC8", "#F05133"), ORL=("#0077C0", "#111111"), PHI=("#006BB6", "#ED174C"), PHX=("#1D1160", "#E56020"), POR=("#E03A3E", "#111111"), SAC=("#5A2D81", "#A7AEB4"), SAS=("#111111", "#C4CED4"), TOR=("#CE1141", "#FFFFFF"), UTA=("#4E008E", "#79A3DC"), WAS=("#002B5C", "#E31837"))


def colors(k): return BOX[k]


def bake(jobs):
    """Render the 3D jobs that aren't cached; returns {name: path}."""
    todo, out = [], {}; src = b"".join((ROOT / f"nba/holiday/court/{f}").read_bytes() for f in ("scene.js", "render.js")); OUT.mkdir(parents=True, exist_ok=True)
    for name, j in jobs.items():
        p = OUT / f"{name}_{hashlib.md5(json.dumps(j, sort_keys=True).encode() + src).hexdigest()[:8]}.png"; out[name] = p
        if not p.exists(): todo.append({**j, "out": str(p)})
    if todo:
        f = OUT / f"jobs_{os.getpid()}.json"; f.write_text(json.dumps(todo)); subprocess.run(["node", str(ROOT / "nba/holiday/court/render.js"), str(f)], check=True); f.unlink()   # own file per run, so two runs can't swap jobs
    gone = [n for n, p in out.items() if not p.exists()]; assert not gone, f"3D art missing: {gone}"
    return out


def game(d):
    h, a, play, flip, paint = GAMES[d]; return dict(kind="game", w=2160, h=1160, home=h, away=a, play=play, flip=flip, paint=paint, men=[[list(m) for m in MEN[h]], [list(m) for m in MEN[a]]], cam=dict(fov=21, pos=[22, 40, 86], at=[24, 1.2, 0]))


SPOTS = [(-4.2, .7, .5), (-2.0, -1.1, -.35), (-1.5, 2.3, -.7), (1.5, 2.0, .55), (3.7, .2, -.5)]


def pile(teams, seed, spots=SPOTS, **o):
    """One present per entry in teams, tossed around the foot of a tree: every size, every angle."""
    r = random.Random(seed); b = []
    for (x, z, yaw), k in zip(spots, teams):
        w, h, d = r.choice([(1.7, .75, 1.3), (1.9, .6, 1.2), (1.25, .95, 1.2)] if z > 1.2 else [(1.7, .75, 1.3), (1.2, 1.7, 1.15), (1.45, 1.2, 1.4), (1.9, .6, 1.2), (1.15, 1.05, 1.15), (1.6, 1.45, 1.25)]); s = r.uniform(.88, 1.12)
        b.append([x + r.uniform(-.25, .25), z + r.uniform(-.25, .25), w * s, h * s, d * s, yaw + r.uniform(-.25, .25), *k])
    return dict(kind="presents", boxes=b, **o)


def lights(path, x, y, w, h, n, seed, balls=(), rb=6):
    """Warm string lights, and plain glass balls in the given colors, set inside the tree's own outline."""
    im = Image.open(path).getchannel("A"); r = random.Random(seed); out, pts = [], []
    while len(pts) < n + len(balls):
        u, v = r.random(), r.uniform(.06, .8 if len(pts) < len(balls) else .88); px = im.getpixel((int(u * (im.width - 1)), int(v * (im.height - 1))))
        gap = rb * 3 if len(pts) < len(balls) else 7
        if px > 200 and all(abs(u * w - a) + abs(v * h - b) > gap for a, b in pts): pts.append((u * w, v * h))
    for i, (a, b) in enumerate(pts):
        if i < len(balls): out.append(glass(x + a, y + b, rb * r.uniform(.85, 1.1), balls[i])); continue
        s = r.uniform(.7, 1.2); out.insert(0, f'<circle cx="{x + a:.1f}" cy="{y + b:.1f}" r="{7 * s:.1f}" fill="url(#lamp)"/><circle cx="{x + a:.1f}" cy="{y + b:.1f}" r="{1.35 * s:.1f}" fill="#FFF6D8"/>')
    return "".join(out)


def glass(x, y, r, c):
    return (f'<rect x="{x - r * .2:.1f}" y="{y - r * 1.25:.1f}" width="{r * .4:.1f}" height="{r * .4:.1f}" fill="#D9B45A"/><circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{c}"/><circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="url(#shine)"/>')


DEFS = ('<defs><radialGradient id="lamp"><stop offset="0" stop-color="#FFE7A0" stop-opacity=".95"/><stop offset=".35" stop-color="#FFC860" stop-opacity=".45"/><stop offset="1" stop-color="#FFB040" stop-opacity="0"/></radialGradient>'
        '<radialGradient id="shine" cx=".34" cy=".28" r=".85"><stop offset="0" stop-color="#fff" stop-opacity=".85"/><stop offset=".18" stop-color="#fff" stop-opacity=".25"/><stop offset=".55" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".45"/></radialGradient>'
        '<radialGradient id="pearl" cx=".36" cy=".3" r=".8"><stop offset=".45" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#0A1A30" stop-opacity=".38"/></radialGradient>'
        '<radialGradient id="halo"><stop offset="0" stop-color="#FFDf90" stop-opacity=".55"/><stop offset="1" stop-color="#FFD070" stop-opacity="0"/></radialGradient>'
        '<linearGradient id="night" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0C1B36"/><stop offset=".65" stop-color="#1E4370"/><stop offset="1" stop-color="#4A7199"/></linearGradient>'
        '<linearGradient id="snowb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#E9F1F8"/><stop offset="1" stop-color="#F9FBFD"/></linearGradient></defs>')


def img(p, x, y, w, h, o=1): return f'<image href="{pathlib.Path(p).as_uri()}" x="{x}" y="{y}" width="{w}" height="{h}" opacity="{o}" preserveAspectRatio="none"/>'


def star(x, y, s):
    """A cut-metal star: ten facets, half of them in shade."""
    import math
    P = [(x + s * (1 if i % 2 == 0 else .42) * math.sin(i * math.pi / 5), y - s * (1 if i % 2 == 0 else .42) * math.cos(i * math.pi / 5)) for i in range(10)]
    return f'<circle cx="{x}" cy="{y}" r="{s * 2.4}" fill="url(#halo)"/>' + "".join(f'<path d="M{x},{y} L{a[0]:.1f},{a[1]:.1f} L{b[0]:.1f},{b[1]:.1f}Z" fill="{"#FFE08A" if i % 2 else "#D79A2B"}"/>' for i, (a, b) in enumerate(zip(P, P[1:] + P[:1])))


def flakes(n, w, h, seed, clear=None):
    """Snow in the air; clear=(x0, y0, x1, y1) keeps it off the words."""
    r = random.Random(seed); P = [(r.uniform(0, w), r.uniform(0, h)) for _ in range(n)]; c = clear or (0, 0, 0, 0)
    return "".join(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r.choice((.7, .9, 1.2, 1.6))}" fill="#fff" opacity="{r.uniform(.25, .8):.2f}"/>' for x, y in P if not (c[0] < x < c[2] and c[1] < y < c[3]) and not (clear and x < 420 and y < 86))


def woods(x0, x1, y, seed, hs=(46, 92)):
    """Distant firs along a snow line."""
    r = random.Random(seed); out, x = [], x0
    while x < x1: h = r.randint(*hs); h -= h % 6; w = int(h * .56); out.append((h, img(tree.fir(w, h, r.randint(1, 3), .4), x, y - h * .96, w, h, .72))); x += w * r.uniform(.45, 1.0)
    return "".join(s for _, s in out)
