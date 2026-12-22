"""One color check for every graphic that shows two teams (Eric, Dec 21 2026, after Maple Leafs at Lightning came out blue on blue).

options() lists what a team can wear, in order of preference: its usual color, its other brand colors, black, then a
brighter shade of its own color as a last resort. pick() returns the pair closest to both teams' usual colors that a reader can still tell apart.
tests/test_team_colors.py runs every possible matchup in the NHL, NBA and NFL and fails if any pair is too close. Distance is CIEDE2000, which tracks the eye better than plain Lab in dark blues: navy against
navy is under 15, red against burgundy about 18, and navy against black about 17. All of those fail."""
import colorsys
from math import atan2, cos, degrees, exp, hypot, radians, sin, sqrt

INK, PAPER = "#1A1612", "#F4EFE6"
MIN_DIFF = 25        # two different hues: below this they read as one color at table size
MIN_DIFF_SAME = 28   # two shades of one hue need more room
MIN_DIFF_BLACK = 24.9   # a dark color beside black: logo navy (Toronto) beside Tampa Bay's black is the closest pair Eric accepts


def _rgb(c):
    c = c.lstrip("#")
    return [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def neutral(c):
    """White, black and gray say nothing about a team."""
    v = _rgb(c)
    return max(v) - min(v) < .08


def _lab(c):
    r, g, b = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in _rgb(c)]
    f = lambda t: t ** (1 / 3) if t > .008856 else 7.787 * t + 16 / 116
    x = f((.4124 * r + .3576 * g + .1805 * b) / .95047)
    y = f(.2126 * r + .7152 * g + .0722 * b)
    z = f((.0193 * r + .1192 * g + .9505 * b) / 1.08883)
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def diff(c1, c2):
    """CIEDE2000 color difference: 0 is identical."""
    (l1, a1, b1), (l2, a2, b2) = _lab(c1), _lab(c2)
    c = (hypot(a1, b1) + hypot(a2, b2)) / 2
    g = .5 * (1 - sqrt(c ** 7 / (c ** 7 + 25 ** 7)))
    a1, a2 = a1 * (1 + g), a2 * (1 + g)
    k1, k2 = hypot(a1, b1), hypot(a2, b2)
    h1, h2 = degrees(atan2(b1, a1)) % 360, degrees(atan2(b2, a2)) % 360
    d = (h2 - h1 + 180) % 360 - 180 if k1 * k2 else 0
    dl, dc, dh = l2 - l1, k2 - k1, 2 * sqrt(k1 * k2) * sin(radians(d / 2))
    lm, cm = (l1 + l2) / 2, (k1 + k2) / 2
    if not k1 * k2: hm = h1 + h2
    elif abs(h1 - h2) <= 180: hm = (h1 + h2) / 2
    else: hm = (h1 + h2 + (360 if h1 + h2 < 360 else -360)) / 2
    t = (1 - .17 * cos(radians(hm - 30)) + .24 * cos(radians(2 * hm)) + .32 * cos(radians(3 * hm + 6))
         - .2 * cos(radians(4 * hm - 63)))
    sl = 1 + .015 * (lm - 50) ** 2 / sqrt(20 + (lm - 50) ** 2)
    sc, sh = 1 + .045 * cm, 1 + .015 * cm * t
    rt = -2 * sqrt(cm ** 7 / (cm ** 7 + 25 ** 7)) * sin(radians(60 * exp(-((hm - 275) / 25) ** 2)))
    return sqrt((dl / sl) ** 2 + (dc / sc) ** 2 + (dh / sh) ** 2 + rt * dc / sc * dh / sh)


def _hue(c):
    _, a, b = _lab(c)
    return degrees(atan2(b, a)) % 360


def clash(c1, c2):
    """True when two teams in these colors would be hard to tell apart."""
    gap = abs((_hue(c1) - _hue(c2) + 180) % 360 - 180)
    if neutral(c1) or neutral(c2):
        return diff(c1, c2) < MIN_DIFF_BLACK
    return diff(c1, c2) < (MIN_DIFF_SAME if gap < 30 else MIN_DIFF)


def contrast(c, bg=PAPER):
    lum = lambda x: sum(w * (v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4) for w, v in zip((.2126, .7152, .0722), _rgb(x)))
    hi, lo = sorted((lum(c), lum(bg)), reverse=True)
    return (hi + .05) / (lo + .05)


def _shade(c, light, most=1):   # most: cap on saturation, so a brighter shade never turns neon
    h, _, s = colorsys.rgb_to_hls(*_rgb(c))
    return "#" + "".join(f"{round(v * 255):02X}" for v in colorsys.hls_to_rgb(h, light, min(s, most)))


def readable(c, bg=PAPER, target=4.5):
    """The same color, darkened only as far as text on paper needs."""
    light = colorsys.rgb_to_hls(*_rgb(c))[1]
    out = c
    while contrast(out, bg) < target and light > .05:
        light -= .02
        out = _shade(c, light)
    return out


def options(usual, brand, bg=PAPER, extra=()):
    """[(color, cost)] for one team. usual: the color it normally prints in; brand: its brand colors in order.
    extra: colors that stand in for the usual one when nothing else works (the Spurs' silver, beside the all-black Nets)."""
    out = [(usual, 0)]

    def add(c, cost):
        if all(diff(c, o) > 8 for o, _ in out):
            out.append((c, cost))
    for c in brand:
        if not neutral(c):
            c2 = readable(c, bg)
            add(c2, 1 if diff(c, c2) < 15 else 2.6)   # golds turn brown on paper: a real option, but a late one
    if not neutral(usual):
        light = colorsys.rgb_to_hls(*_rgb(usual))[1]
        while light < .6 and contrast(_shade(usual, light + .02, .65), bg) >= 4.8:
            light += .02
        add(_shade(usual, light, .65), 6)   # last resort: a brighter shade no longer matches the logo
    add(INK, 1.5 if any(neutral(c) and contrast(c, bg) > 7 for c in brand) else 2.2)   # black costs less for teams that wear it
    for c in extra:
        add(readable(c, bg), 2.6)
    return out


def pick(away, home):
    """(away, home) colors, each argument being that team's options(). The cheapest pair that doesn't clash wins, the
    clearer one on a tie. If every pair clashes, the clearest wins."""
    pairs = [(ca + ch + (.8 if diff(a, h) < 28 else 0), -diff(a, h), a, h) for a, ca in away for h, ch in home]   # a close call costs extra
    clear = [p for p in pairs if not clash(p[2], p[3])]
    best = min(clear) if clear else min(pairs, key=lambda p: p[1])
    return best[2], best[3]
