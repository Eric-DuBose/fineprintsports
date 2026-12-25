"""A fir that looks like a real one (Eric, Dec 24 2026: "not like a charlie brown cartoon"): hundreds of drooping boughs, each with its own needles and a little snow.

    fir(w, h, seed) -> path of a transparent PNG, w x h card pixels, drawn at 2x. Cached by its arguments.
"""
import math, pathlib, random

from PIL import Image, ImageDraw

OUT = pathlib.Path(__file__).resolve().parents[2] / "out/nbaholiday/art"
VER = 3


def mix(a, b, f): return tuple(int(x + (y - x) * f) for x, y in zip(a, b))


def fir(w, h, seed=1, snow=.55):
    p = OUT / f"fir{VER}_{w}x{h}_{seed}_{int(snow * 100)}.png"
    if p.exists(): return p
    OUT.mkdir(parents=True, exist_ok=True)
    R = random.Random(seed); S = 4; W, H = w * S, h * S; im = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(im); cx = W / 2
    top, base = H * .015, H * .865; unit = max(w, h * .5) / 270   # needle size follows the tree
    d.polygon([(cx - W * .022, base - H * .12), (cx + W * .022, base - H * .12), (cx + W * .045, H), (cx - W * .045, H)], fill=(74, 50, 34, 255))
    dark, mid, light = (10, 38, 30), (30, 78, 52), (88, 132, 88)
    half = lambda t: W * .425 * (t ** .86) + W * .012   # crown width at depth t (0 top, 1 bottom)
    boughs = []
    n = int(150 + h * .7)
    for i in range(n):
        t = ((i + R.random()) / n) ** .8
        side = R.choice((-1, 1)); z = R.random()   # z: 0 at the back, 1 in front
        reach = half(t) * (R.uniform(.55, 1.04) if z < .75 else R.uniform(.15, .8)) * (1 + .1 * math.sin(t * 34 + seed))
        boughs.append((z, t, side, reach))
    boughs += [(R.uniform(.7, 1.05), R.uniform(.05, 1), R.choice((-1, 1)), half(R.uniform(.1, .5)) * R.uniform(.35, .75)) for _ in range(n // 3)]
    for z, t, side, reach in sorted(boughs):
        y0 = top + (base - top) * t - R.uniform(0, H * .02); x0 = cx - side * R.uniform(0, W * .05) * t
        droop = reach * R.uniform(.22, .42); steps = max(5, int(reach / (3.2 * S * unit)))
        pts = [(x0 + side * reach * u, y0 + droop * (u ** 1.5) - droop * .38 * max(0, u - .7) ** 2 * 6) for u in (k / steps for k in range(steps + 1))]
        shade = mix(dark, mid, min(1, z * 1.25)); d.line(pts, fill=mix(dark, (50, 34, 24), .45) + (255,), width=max(1, int(1.5 * S * unit)))
        for k, (x, y) in enumerate(pts):
            u = k / steps; nl = (10.5 - 5.5 * u) * S * unit
            for _ in range(7):
                a = R.uniform(.25, 1.35) * R.choice((-1, 1)); ax = math.cos(a) * side; ay = math.sin(a) * .8 + .28
                L = nl * R.uniform(.55, 1.15); px, py = x + R.uniform(-3, 3) * S * unit, y + R.uniform(-2, 2) * S * unit
                col = mix(shade, light, min(1, max(0, R.uniform(-.6, .9) * z + .22 * u + (.15 if ay < 0 else -.05))))
                d.line([(px, py), (px + ax * L, py + ay * L)], fill=col + (255,), width=max(1, int(.95 * S * unit)))
        if z > .45 and R.random() < snow:   # snow lies on the outer part of the bough, thickest in the middle, broken by needles
            a0, a1 = sorted((R.uniform(.25, .75), R.uniform(.7, 1)))
            for _ in range(int(reach * (a1 - a0) / (S * unit) * 1.5)):
                u = R.uniform(a0, a1); k = min(steps - 1, int(u * steps)); f = u * steps - k; x = pts[k][0] + (pts[k + 1][0] - pts[k][0]) * f; y = pts[k][1] + (pts[k + 1][1] - pts[k][1]) * f
                thick = math.sin(math.pi * min(1, max(0, (u - a0) / (a1 - a0 + .01)))) * 2.4 * S * unit; r = R.uniform(.45, 1.15) * S * unit
                x += R.uniform(-1, 1) * S * unit; y -= R.uniform(0, .8 + thick / (S * unit)) * S * unit
                d.ellipse([x - r * 1.3, y - r, x + r * 1.3, y + r * .7], fill=mix((176, 198, 222), (252, 253, 255), R.random() ** .6) + (255,))
    for _ in range(int(40 * unit)):   # the leader at the very top
        u = R.random(); y = top + u * H * .06; a = R.uniform(.5, 1.3) * R.choice((-1, 1)); L = (4 + 8 * u) * S * unit
        d.line([(cx, y), (cx + math.sin(a) * L, y + abs(math.cos(a)) * L)], fill=mix(mid, light, R.random()) + (255,), width=int(S * unit))
    im.resize((w * 2, h * 2), Image.LANCZOS).save(p)
    return p
