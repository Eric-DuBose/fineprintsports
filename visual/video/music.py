"""Original arena music for our videos, made from scratch here so there is nothing to license.

track(path, beats, sections, style, pops, bpm) writes a stereo 48 kHz WAV. `sections` are the beats where scenes change: each gets a crowd
swell and a big hit. `pops` are beats that get a puck-off-the-boards knock (goals landing on screen). `quiet` is a (from, to) stretch of
beats where the band drops to a heartbeat and a rising snare roll, for a question. It opens on a goal horn.
Styles: "stomp" (stomp-stomp-clap, organ and brass) and "drumline" (marching snares, deep kick, brass).
"""
import pathlib
import wave

import numpy as np

SR = 48000
ROOTS = {"stomp": (40, 40, 43, 38), "drumline": (38, 38, 34, 36)}                       # one a bar
RIFF = {"stomp": [(0, 0), (.75, 0), (1.5, 3), (2.5, 5), (3, 3)], "drumline": [(0, 0), (.5, 0), (1.25, 7), (2, 3), (2.75, 0)]}   # beat, semitones


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def secs(s):
    return np.arange(int(s * SR)) / SR


def band(x, lo, hi):
    """Keep lo to hi Hz, with soft edges."""
    f = np.fft.rfftfreq(len(x), 1 / SR); X = np.fft.rfft(x)
    return np.fft.irfft(X / np.sqrt(1 + (lo / np.maximum(f, 1)) ** 6) / np.sqrt(1 + (f / hi) ** 6), len(x))


def room(x, rng, s, wet):
    """A big hall around a mono signal: stereo out."""
    r = secs(s); n = len(x) + len(r); size = 1 << (n - 1).bit_length(); X = np.fft.rfft(x, size); out = []
    for _ in range(2):
        ir = band(rng.standard_normal(len(r)), 150, 5200) * np.exp(-r * 6.9 / s); ir /= np.sqrt((ir ** 2).sum())
        out.append(x + wet * np.fft.irfft(X * np.fft.rfft(ir, size), size)[:len(x)])
    return np.stack(out, 1)


def horns(notes, s, bright, attack=.02, detune=.09):
    """Stacked detuned saws whose upper harmonics fade: brass when short, a goal horn when long and low."""
    x = secs(s); y = np.zeros(len(x))
    for m in notes:
        for d in (-detune, 0, detune):
            f = hz(m + d)
            for h in range(1, int(min(26, 7000 / f)) + 1):
                y += np.sin(2 * np.pi * f * h * x + h * d * 9) / h * np.exp(-h / bright * (1 + 2.2 * x / s))
    return y / len(notes) * np.minimum(1, x / attack) * np.minimum(1, (s - x) / .06)


def organ(m, s):
    x = secs(s); f = hz(m) * (1 + .003 * np.sin(2 * np.pi * 6.2 * x) / 6)
    return sum(g * np.sin(2 * np.pi * f * h * x) for h, g in ((1, 1), (2, .7), (3, .45), (4, .4), (6, .2), (8, .15))) * np.minimum(1, x * 150) * np.minimum(1, (s - x) * 40)


def track(path, beats, sections, style="stomp", pops=(), quiet=(0, 0), bpm=120, seed=4):
    rng = np.random.default_rng(seed); b = 60 / bpm; n = int(beats * b * SR)
    hall, dry = np.zeros(n), np.zeros(n)

    def put(bus, at, x, g):
        i = int(at * SR); x = x[:max(0, n - i)]; bus[i:i + len(x)] += x * g

    noise = lambda s: rng.standard_normal(int(s * SR))
    k = secs(.4); thump = np.sin(2 * np.pi * (50 * k + 5.5 * (1 - np.exp(-k * 32)))) * np.exp(-k * 9)
    feet = sum(np.roll(band(noise(.25), 60, 420) * np.exp(-secs(.25) * 26), int(o * SR)) for o in (0, .007, .013, .021)) * .5
    stomp = thump * .9; stomp[:len(feet)] += feet
    hands = np.zeros(int(.3 * SR))
    for o in (0, .006, .011, .019, .027):
        c = band(noise(.2), 850, 5200) * np.exp(-secs(.2) * 38); i = int(o * SR); hands[i:i + len(c)] += c
    s = secs(.16); snare = band(noise(.16), 1200, 9000) * np.exp(-s * 34) + .5 * np.sin(2 * np.pi * 205 * s) * np.exp(-s * 42)
    p = secs(.14); knock = np.sin(2 * np.pi * 310 * p) * np.exp(-p * 55) + .7 * band(noise(.14), 1500, 6000) * np.exp(-p * 90)

    end = beats - 2   # the last two beats ring out
    first, brk = sections[0], sections[-2]   # drums in at the first scene change; full band from the brand scene
    for i in range(end):
        at, q, bar = i * b, i % 4, i // 4
        if quiet[0] <= i < quiet[1]:
            put(dry, at, thump, .55); put(dry, at + .3 * b, thump, .3)
            for j in range(4): put(hall, at + j * b / 4, snare, .02 + .16 * ((i - quiet[0] + j / 4) / (quiet[1] - quiet[0])) ** 2)
            continue
        loud = 1.15 if i >= brk else 1.0 if i >= first else .6
        if style == "stomp":
            if q in (0, 2): put(hall, at, stomp, .62 * loud); put(hall, at + b / 2, stomp, .5 * loud)
            else: put(hall, at, hands, .34 * loud)
        else:
            if q in (0, 2): put(dry, at, thump, .55 * loud)
            if q == 2: put(dry, at + .75 * b, thump, .4 * loud)
            pat = (1, .3, .3, .8, .3, .3, 1, .3, .4, .3, .8, .3, 1, .5, .7, .5)
            if i >= first - 4:
                for j in range(4): put(hall, at + j * b / 4, snare, .42 * loud * pat[q * 4 + j] * rng.uniform(.88, 1.08))
            if q in (1, 3) and i >= first: put(hall, at, hands, .24 * loud)
        root = ROOTS[style][bar % 4]
        if i >= first:
            x = secs(b * .9); f = hz(root - 12 + 12 * (root < 38))
            put(dry, at, np.tanh(2.2 * np.sin(2 * np.pi * f * x)) * np.minimum(1, x * 80) * np.minimum(1, (x[-1] - x) * 30), .075)
        if q == 0 and i >= first:
            for at2, up in RIFF[style]:
                if at2 + i >= end or quiet[0] <= i + at2 < quiet[1]: continue
                length = .42 if style == "stomp" else .3
                if (bar % 2 == 0 and i >= sections[1]) or i >= brk: put(hall, at + at2 * b, horns((root + 12 + up, root + 19 + up, root + 24 + up), length, 9), (.22 if style == 'stomp' else .34) * loud)
                elif style == "stomp":
                    for m in (24, 31, 36): put(hall, at + at2 * b, organ(root + m + up, length), .045 * loud)
    for x in [*sections, *quiet[1:] * bool(quiet[1])]:   # snare roll up, then the hit
        m = 12
        for j in range(m): put(hall, (x - 1.5 + 1.5 * j / m) * b, snare, .05 + .16 * (j / m) ** 2)
        put(hall, x * b, stomp, .8); put(hall, x * b, band(noise(1.6), 2500, 11000) * np.exp(-secs(1.6) * 3.2), .16)
    for x in pops: put(hall, x * b, knock, .5)
    put(hall, 0, horns((46, 50, 53), 1.7, 9, .05, .14), .30)                         # goal horn
    put(hall, end * b, stomp, .95); put(hall, end * b, horns((ROOTS[style][0] + 12, ROOTS[style][0] + 19, ROOTS[style][0] + 24), .8, 6), .30)
    t = np.arange(n) / SR   # the crowd: a roar at the start, swells on every scene change
    env = .25 + .9 * np.exp(-t * .9) + sum(.8 * np.exp(-np.maximum(0, t - x * b) * 1.3) * (t > x * b - 1.0) * np.clip((t - x * b + 1.0), 0, 1) for x in sections)
    crowd = band(noise(n / SR + .01)[:n], 380, 2300) * (1 + .25 * np.sin(2 * np.pi * .7 * t) * np.sin(2 * np.pi * .23 * t))
    mix = room(hall, rng, 1.3, .30) + dry[:, None] + room(crowd * env, rng, 1.0, .5) * .035
    mix = np.stack([band(mix[:, c], 32, 15000) for c in (0, 1)], 1)
    f = int(1.2 * SR); mix[-f:] *= np.linspace(1, 0, f)[:, None] ** 1.4
    mix = np.tanh(mix * 1.0 / np.percentile(np.abs(mix), 99.7)); mix *= .62 / np.abs(mix).max()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype("<i2").tobytes())
    return pathlib.Path(path)
