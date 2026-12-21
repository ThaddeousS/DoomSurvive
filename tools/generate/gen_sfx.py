"""Sound effects from text in the local ComfyUI (Stable Audio 3 Small-SFX), and game sounds from them.

Licence: Stability AI Community License: free commercial use while annual revenue is under USD 1M; above that the game
needs Stability's Enterprise licence. The outputs are ours. Its text encoder (T5Gemma): Gemma Terms of Use.

Run with ComfyUI's own Python (numpy + PyAV, which read / write FLAC and resample):
  P=D:/ComfyUI/ComfyUI/.venv/Scripts/python.exe
  $P tools/generate/gen_sfx.py "heavy steel door slamming shut in a concrete corridor, echo" --seconds 3 --takes 4 --out references/sfx/slam.flac
  $P tools/generate/gen_sfx.py --finish references/sfx/slam_2.flac sounds/svslam.wav        a take -> a game sound
  $P tools/generate/gen_sfx.py --finish references/sfx/wind_1.flac sounds/svwind.wav --loop 1.5   ... a seamless loop
  $P tools/generate/gen_sfx.py --export tools/workflows/text_to_sfx_api.json                   the graph, for ComfyUI's UI (drag it in)

--finish makes it a game sound: 22050 Hz 16-bit mono WAV, silence trimmed (TRIM_DB under its loudest),
short fades (or, with --loop S, the last S seconds cross-faded over the start), peak PEAK; --highpass HZ takes out what is
below (a fire's roar, rumble); --squash DB brings the quieter parts up by about DB, the peaks rounded off (sparse
crackles, clicks); --length S keeps only the first S seconds of it (a click without its tail); --notch HZ (again for more)
takes a narrow band round HZ out (a beep in an ambience: svlabhum's 2046 Hz and its 4092 Hz harmonic). Then add a SNDINFO line.
Up to 2 minutes a sound; 1-3 s for hits, 3-6 s for actions, 6-15 s for ambience. Don't run it while TRELLIS.2 works.
"""
import argparse
import json
import os
import sys
import time

import av
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
import comfy  # noqa: E402
from sprite_dirs import ROOT  # noqa: E402

RATE = 22050                # every sound in sounds/
PEAK = 0.89                 # about -1 dBFS
TRIM_DB = -45.0             # silence = this far below the take's own loudest (a fixed level cut quiet takes short)
FADE_MS = 8


def read(path):
    """Mono float samples at RATE (PyAV resamples)."""
    c = av.open(path)
    rs = av.AudioResampler(format="flt", layout="mono", rate=RATE)
    out = []
    for f in c.decode(audio=0):
        for g in rs.resample(f):
            out.append(g.to_ndarray().reshape(-1))
    for g in rs.resample(None):
        out.append(g.to_ndarray().reshape(-1))
    c.close()
    return np.concatenate(out).astype(np.float64)


def write_wav(path, x):
    import wave
    pcm = np.clip(np.round(x * 32767), -32768, 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())


NOTCH_W = 120                                               # --notch: Hz taken out round the tone


def highpass(x, hz):
    """Below hz out, a smooth octave-wide ramp up to it (FFT, whole sound)."""
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    g = np.clip(np.log2(np.maximum(f, 1) / (hz / 2)), 0, 1)
    return np.fft.irfft(spec * g * g * (3 - 2 * g), len(x))


def notch(x, hz, width=NOTCH_W):
    """A band width Hz wide round hz out, its edges rounded over as much again (FFT, whole sound): a steady tone in it goes."""
    spec = np.fft.rfft(x)
    d = np.abs(np.fft.rfftfreq(len(x), 1 / RATE) - hz)
    g = np.clip((d - width / 2) / width, 0, 1)
    return np.fft.irfft(spec * g * g * (3 - 2 * g), len(x))


def finish(src, dst, loop=0.0, cut=0.0, squash=0.0, length=0.0, notches=()):
    x = read(src)
    x -= x.mean()
    if cut:
        x = highpass(x, cut)
    for hz in notches:
        x = notch(x, hz)
    hop = RATE // 100                                       # 10 ms blocks
    n = len(x) // hop
    db = 20 * np.log10(np.maximum(np.sqrt((x[:n * hop] ** 2).reshape(n, hop).mean(1)), 1e-7))
    on = np.nonzero(db > db.max() + TRIM_DB)[0]
    x = x[on[0] * hop:(on[-1] + 1) * hop]
    if length:                                              # only the first so many seconds (a click without its tail)
        x = x[:int(length * RATE)].copy()
        k = min(len(x) // 3, int(0.015 * RATE))
        x[-k:] *= np.linspace(1, 0, k)
    if loop:
        f = int(loop * RATE)
        t = np.linspace(0, np.pi / 2, f)
        x = np.concatenate([x[:f] * np.sin(t) + x[-f:] * np.cos(t), x[f:-f]])
    else:
        k = int(FADE_MS / 1000 * RATE)
        x[:k] *= np.linspace(0, 1, k)
        x[-k:] *= np.linspace(1, 0, k)
    x = x / np.abs(x).max()
    if squash:                                              # louder overall: the peaks rounded off (tanh), the rest up
        x = np.tanh(x * 10 ** (squash / 20))
    x = x / np.abs(x).max() * PEAK
    write_wav(dst, x)
    print("wrote %s: %.2f s%s" % (dst, len(x) / RATE, " (loop)" if loop else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("prompt", nargs="?", default="")
    ap.add_argument("--seconds", type=float, default=3.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--takes", type=int, default=1)
    ap.add_argument("--out", default=os.path.join(ROOT, "references", "sfx", "sfx.flac"))
    ap.add_argument("--finish", nargs=2, metavar=("TAKE", "WAV"), help="make a game sound of a take")
    ap.add_argument("--loop", type=float, default=0.0, help="with --finish: cross-fade this many seconds for a seamless loop")
    ap.add_argument("--length", type=float, default=0.0, help="with --finish: keep only the first this many seconds")
    ap.add_argument("--squash", type=float, default=0.0, help="with --finish: dB the quieter parts come up by (peaks soft-limited)")
    ap.add_argument("--highpass", type=float, default=0.0, help="with --finish: take out what is below this (Hz)")
    ap.add_argument("--notch", type=float, action="append", default=[], help="with --finish: take out a narrow band round this (Hz); again for more")
    ap.add_argument("--export", help="write the graph (API format) here instead of running it")
    a = ap.parse_args()
    if a.finish:
        finish(*a.finish, loop=a.loop, cut=a.highpass, squash=a.squash, length=a.length, notches=a.notch)
        return
    if a.export:
        g = comfy.sfx_graph(a.prompt or "Wooden door creaking open slowly, old hinges, small room. Length: 3 seconds",
                            seconds=a.seconds, seed=a.seed, steps=a.steps)
        os.makedirs(os.path.dirname(os.path.abspath(a.export)), exist_ok=True)
        json.dump(g, open(a.export, "w", encoding="utf-8"), indent=1)
        print("wrote", a.export)
        return
    if not a.prompt:
        ap.error("say what sound to make")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    stem, ext = os.path.splitext(a.out)
    for k in range(a.takes):
        out = a.out if a.takes == 1 else "%s_%d%s" % (stem, k + 1, ext or ".flac")
        t = time.time()
        open(out, "wb").write(comfy.sfx(a.prompt, seconds=a.seconds, seed=a.seed + k, steps=a.steps))
        print("wrote %s (%d s)" % (out, time.time() - t), flush=True)


if __name__ == "__main__":
    main()
