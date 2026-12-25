"""Christmas art that doesn't look like clip art (Eric, Dec 24 2026): a needled fir (tree.py), wrapped presents and a live 5-on-5 shift, the last two built in 3D.

The 3D parts need `npm i three` once (THREE_DIR points at node_modules/three, default /tmp/three/node_modules/three). Everything is cached in out/holiday/trees.
"""
import hashlib, json, os, pathlib, random, subprocess

from PIL import Image

import logo_ink, tree

ROOT = pathlib.Path(__file__).resolve().parents[2]; OUT = ROOT / "out/holiday/trees"
# one matchup per division, picked by hand from teams whose stripes the 3D kits carry (home first)
GAMES = {"Atlantic": ("TBL", "DET"), "Metropolitan": ("NYR", "PIT"), "Central": ("CHI", "STL"), "Pacific": ("EDM", "CGY")}
NUMS = dict(TBL=(86, 59, 21, 77, 90), DET=(23, 93, 53, 88, 37), NYR=(13, 93, 8, 23, 44), PIT=(28, 58, 65, 87, 17), CHI=(91, 19, 8, 44, 55), STL=(18, 25, 10, 89, 47), EDM=(97, 29, 18, 2, 14), CGY=(10, 11, 48, 4, 52))
# box and ribbon per team, from the club's own colors
SECOND = dict(ANA="#010101", BOS="#FFB81C", BUF="#FFB81C", CAR="#010101", CBJ="#C8102E", CGY="#F1BE48", CHI="#010101", COL="#236192", DAL="#C7C9CB", DET="#FFFFFF", EDM="#FC4C02", FLA="#B9975B", LAK="#A2AAAD", MIN="#A6192E", MTL="#001E62",
              NJD="#010101", NSH="#041E42", NYI="#FC4C02", NYR="#C8102E", OTT="#010101", PHI="#010101", PIT="#FFB81C", SEA="#6BD5DF", SJS="#010101", STL="#FFB81C", TBL="#FFFFFF", TOR="#FFFFFF", UTA="#6CACE4", VAN="#00843D", VGK="#B9975B", WPG="#A2AAAD", WSH="#C8102E")
FIRST = dict(NSH="#FFB81C", SEA="#0B3145")


def colors(k): return FIRST.get(k) or logo_ink.PAL["nhl"][k][0], SECOND[k]


def bake(jobs):
    """Render the 3D jobs that aren't cached; returns {name: path}."""
    todo, out = [], {}; src = b"".join((ROOT / f"nhl/holiday/game3d/{f}").read_bytes() for f in ("scene.js", "render.js")); OUT.mkdir(parents=True, exist_ok=True)
    for name, j in jobs.items():
        p = OUT / f"{name}_{hashlib.md5(json.dumps(j, sort_keys=True).encode() + src).hexdigest()[:8]}.png"; out[name] = p
        if not p.exists(): todo.append({**j, "out": str(p)})
    if todo:
        f = OUT / f"jobs_{os.getpid()}.json"; f.write_text(json.dumps(todo)); subprocess.run(["node", str(ROOT / "nhl/holiday/game3d/render.js"), str(f)], check=True); f.unlink()   # own file per run, so two runs can't swap jobs
    gone = [n for n, p in out.items() if not p.exists()]; assert not gone, f"3D art missing: {gone}"
    return out


def game(d):
    h, a = GAMES[d]; return dict(kind="game", w=2160, h=1160, home=h, away=a, puck=[65.4, 16.9], flip=d in ("Atlantic", "Central"), nums=[[str(n) for n in NUMS[h]], [str(n) for n in NUMS[a]]], rail=colors(h)[0], cam=dict(fov=20, pos=[56, 50, 118], at=[67, 0, 0]))


SPOTS = [(-4.6, .9, .5), (-2.75, -1.3, -.35), (-2.2, 1.9, -.7), (-.35, -.9, .9), (.3, 2.7, .25), (2.0, .4, -.3), (3.1, 2.5, .6), (4.7, -.4, -.6)]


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
