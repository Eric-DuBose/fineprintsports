"""Original background music for our videos, made from scratch here so there is nothing to license.

track(path, beats, hits, bpm) writes a stereo 48 kHz WAV: a low pulse and plucked keys that build, a short riser into each beat number in
`hits`, and drums that come in at the first hit. It is mixed quiet enough to sit under a voice.
"""
import pathlib
import wave

import numpy as np

SR = 48000
CHORDS = [(45, 52, 57, 60, 64), (41, 48, 53, 57, 60), (48, 52, 55, 60, 64), (43, 50, 55, 59, 62)]   # Am F C G, one a bar


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def track(path, beats, hits, bpm=100, seed=4):
    rng = np.random.default_rng(seed)
    b = 60 / bpm
    n = int(beats * b * SR)
    drums, tones = np.zeros((n, 2)), np.zeros((n, 2))

    def put(bus, at, x, gain, pan=0.0):
        i = int(at * SR)
        x = x[:max(0, n - i)]
        bus[i:i + len(x), 0] += x * gain * (1 - max(0, pan))
        bus[i:i + len(x), 1] += x * gain * (1 + min(0, pan))

    t = lambda s: np.arange(int(s * SR)) / SR
    k = t(.32); kick = np.sin(2 * np.pi * (46 * k + 7.5 * (1 - np.exp(-k * 28)))) * np.exp(-k * 11)
    c = t(.22); noise = rng.standard_normal(len(c)); clap = np.diff(noise, prepend=0) * np.exp(-c * 24)
    h = t(.05); hat = np.diff(np.diff(rng.standard_normal(len(h)), prepend=0), prepend=0) * np.exp(-h * 95)

    def pluck(m, s=.9):
        x = t(s); f = hz(m)
        return sum(np.sin(2 * np.pi * f * j * x) * np.exp(-x * (4 + 2.6 * j)) / j for j in range(1, 6)) * np.minimum(1, x * 400)

    def bass(m, s):
        x = t(s); f = hz(m)
        return np.tanh(1.6 * np.sin(2 * np.pi * f * x) + .35 * np.sin(4 * np.pi * f * x)) * np.minimum(1, x * 90) * np.minimum(1, (s - x) * 40)

    first = hits[0]
    last = hits[-1]
    for i in range(beats):
        ch = CHORDS[(i // 4) % 4]; at = i * b
        if i % 4 == 0:   # pad
            x = t(4 * b + .4); env = np.minimum(1, x / .5) * np.minimum(1, np.maximum(0, (4 * b + .4 - x) / .4))
            for m in ch[1:]:
                for d, p in ((-.12, -.5), (.12, .5)):
                    put(tones, at, np.sin(2 * np.pi * hz(m + d) * x + rng.random() * 6) * env, .028, p)
        if i < beats - 2:
            for j, m in enumerate((ch[2], ch[4]) if i % 2 == 0 else (ch[3], ch[4] + (12 if i % 8 == 7 else 0))):
                for e, g in ((0, .115), (.75 * b, .045), (1.5 * b, .02)):   # echo
                    put(tones, at + j * b / 2 + e, pluck(m + 12), g * (.7 if i < first else 1), -.4 if j else .4)
        if first <= i < beats - 2:
            if i % 2 == 0: put(drums, at, kick, .5)
            if i % 4 == 3: put(drums, at + b / 2, kick, .36)
            if i % 2 == 1: put(drums, at, clap, .085)
            for j in range(2 if i < last else 4): put(drums, at + j * b / (2 if i < last else 4), hat, .028 if j % 2 else .018, .3)
            put(tones, at, bass(ch[0] - 12 if ch[0] > 43 else ch[0], b * .85), .11)
        elif i < first and i % 2 == 0:
            put(drums, at, kick, .30)
    for x in hits:   # riser in, low boom on the hit
        s = min(2 * b, x * b); r = t(s); up = np.cumsum(rng.standard_normal(len(r))); up -= np.convolve(up, np.ones(200) / 200, "same")
        put(tones, x * b - s, up / np.abs(up).max() * (r / s) ** 3, .11)
        z = t(1.4); put(drums, x * b, np.sin(2 * np.pi * (38 * z + 4 * (1 - np.exp(-z * 9)))) * np.exp(-z * 3), .42)
    duck = np.ones(n)
    for i in range(first, beats - 2, 2):
        a = int(i * b * SR); m = min(n - a, int(.28 * SR)); duck[a:a + m] = np.minimum(duck[a:a + m], .45 + .55 * np.linspace(0, 1, m))
    mix = drums + tones * duck[:, None]
    f = int(1.6 * SR); mix[-f:] *= np.linspace(1, 0, f)[:, None] ** 1.5
    mix = np.tanh(mix * 1.5); mix *= .5 / np.abs(mix).max()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype("<i2").tobytes())
    return pathlib.Path(path)
