"""Turn a raw voice take into a finished narration, and tell the video when each line lands.

A timing file (visual/video/data/voice_*.json) lists the good stretches of the take, in seconds of the raw file, each with the pause to
leave after it, and the moments the pictures wait for. Nothing is stretched or generated: the words are cut, levelled and closed up.
The take itself stays out of the repo.
"""
import pathlib, re, subprocess, tempfile, wave

import numpy as np

SR = 48000
LEAD, TAIL = .15, 1.8          # silence before the first word and after the last
PRE, POST = .12, .15           # kept around every cut: no clipped words, and some of the breath stays
# Eric's Dec 26 takes are 15 to 20 dB down above 1 kHz, so the top is lifted. The levelling is light on purpose: heavy levelling and de-essing on the first cut
# took about a third off the gap between Eric's loud and quiet words, and a listener took it for AI (Dec 26).
CHAIN = "highpass=f=70,equalizer=f=350:t=q:w=0.9:g=-2,highshelf=f=1500:g=8,acompressor=threshold=-18dB:ratio=1.6:attack=20:release=250"
ROOM = 10 ** (-62 / 20)        # faint room tone, so the pauses never drop to dead silence
LOUD, PEAK = -15, -1.5


def clock(clips):
    """(raw time -> finished time, finished length). A raw time inside a cut-out gap lands on the next word."""
    starts, t = [], LEAD
    for a, b, gap in clips:
        starts.append(t); t += b - a + gap
    end = t - clips[-1][2] + TAIL

    def at(raw):
        for (a, b, _), s in zip(clips, starts):
            if raw <= b: return s + max(0, raw - a)
        return end
    return at, end


def render(raw, clips, out):
    """The finished narration as a 48 kHz mono WAV at one fixed gain, so loud words stay louder than quiet ones."""
    pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(raw), "-ac", "1", "-ar", str(SR), "-af", "volume=14dB," + CHAIN, "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(pcm, np.float32); at, end = clock(clips); y = np.zeros(int(end * SR) + 1, np.float32)
    for a, b, _ in clips:
        i, j = int(max(0, a - PRE) * SR), min(len(x), int((b + POST) * SR)); seg = x[i:j].copy()
        f = int(.03 * SR); seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
        k = int((at(a) - (a - i / SR)) * SR); seg = seg[:len(y) - k]; y[k:k + len(seg)] += seg
    y += np.convolve(np.random.default_rng(1).normal(0, ROOM * 4, len(y)), np.ones(16) / 16, "same").astype(np.float32)
    with tempfile.TemporaryDirectory() as td:
        w = pathlib.Path(td) / "v.wav"
        with wave.open(str(w), "wb") as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
        log = subprocess.run(["ffmpeg", "-hide_banner", "-i", w, "-af", "ebur128=framelog=quiet", "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
        gain = LOUD - float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])
        limit = f"volume={gain:.1f}dB,alimiter=limit={10 ** (PEAK / 20):.3f}:attack=5:release=80:level=false"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", w, "-af", limit, "-ar", str(SR), str(out)], check=True)
    return end


def times(timing):
    """{scene: [length, moment, ...]} in seconds, moments counted from the start of their scene; pictures change a touch before the word."""
    at, end = clock(timing["clips"]); names = list(timing["scenes"]); out = {}
    begin = [0] + [at(timing["scenes"][n][0]) - .08 for n in names[1:]] + [end]
    for n, b, e in zip(names, begin, begin[1:]):
        out[n] = [round(e - b, 3)] + [round(at(m) - b - .05, 3) for m in timing["scenes"][n][1:]]
    return out
