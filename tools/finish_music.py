"""Makes a generated track (tools/generate/gen_music.py) into game music: even, moderate loudness, no sudden swells, a seamless loop.

  <ComfyUI venv python> tools/finish_music.py references/music/map01b_1.flac music/svmus01.flac [--target -24] [--fade 8]

Runs with ComfyUI's own Python (D:/ComfyUI/ComfyUI/.venv/Scripts/python.exe: numpy + PyAV, which reads and writes FLAC).
  1. cuts the silent tail (quieter than TAIL_DB) and the near-silent start
  2. levels it: a slow gain (LEVEL_S seconds) pulls every stretch toward --target dB RMS, at most MAX_BOOST up / any amount down,
     so swells come in over seconds instead of jumping
  3. no sudden entries: the level may rise at most RISE dB a second (after a quiet gap a note swells in)
  4. a soft limiter keeps peaks under PEAK (tanh knee)
  5. loops: the last --fade seconds are cross-faded over the start, so the end runs into the beginning without a gap
"""
import argparse
import sys

import av
import numpy as np

TAIL_DB = -45.0
LEVEL_S = 6.0
MAX_BOOST = 12.0
PEAK = 0.5
RISE = 6.0


def read(path):
    c = av.open(path)
    s = c.streams.audio[0]
    frames = [f.to_ndarray() for f in c.decode(s)]
    ch = s.codec_context.channels
    x = np.concatenate([f.reshape(-1) if f.shape[0] == 1 else f.T.reshape(-1) for f in frames]).astype(np.float64)
    if np.abs(x).max() > 2:
        x /= 32768.0
    return x.reshape(-1, ch), s.rate


def write(path, x, rate):
    c = av.open(path, "w")
    s = c.add_stream("flac", rate=rate, layout="stereo" if x.shape[1] == 2 else "mono")
    pcm = np.clip(np.round(x * 32767), -32768, 32767).astype(np.int16)
    for i in range(0, len(pcm), 4096):
        f = av.AudioFrame.from_ndarray(np.ascontiguousarray(pcm[i:i + 4096].reshape(1, -1)), format="s16",
                                       layout="stereo" if x.shape[1] == 2 else "mono")
        f.rate = rate
        for p in s.encode(f):
            c.mux(p)
    for p in s.encode(None):
        c.mux(p)
    c.close()


def smooth(v, n):
    k = np.ones(max(1, n)) / max(1, n)
    return np.convolve(np.pad(v, (n, n), mode="edge"), k, "same")[n:-n]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--target", type=float, default=-24.0, help="RMS level in dB (full scale = 0)")
    ap.add_argument("--fade", type=float, default=8.0, help="loop cross-fade in seconds")
    a = ap.parse_args()
    x, rate = read(a.src)
    hop = rate // 10                                          # 0.1 s blocks
    n = len(x) // hop
    rms = np.sqrt((x[:n * hop] ** 2).mean(1).reshape(n, hop).mean(1))
    db = 20 * np.log10(np.maximum(rms, 1e-6))
    loud = np.nonzero(smooth(db, 10) > TAIL_DB)[0]
    x = x[loud[0] * hop:(loud[-1] + 1) * hop]
    # level
    n = len(x) // hop
    rms = np.sqrt((x[:n * hop] ** 2).mean(1).reshape(n, hop).mean(1))
    env = 20 * np.log10(np.maximum(np.sqrt(smooth(rms ** 2, int(LEVEL_S * 10))), 1e-6))
    gain_db = np.minimum(a.target - env, MAX_BOOST)
    gain_db = smooth(gain_db, int(LEVEL_S * 10))
    g = np.interp(np.arange(len(x)) / hop, np.arange(n) + 0.5, 10 ** (gain_db / 20))
    x = x * g[:, None]
    # rise limit: the level (0.1 s blocks) follows the music down at once, up only RISE dB / s
    rms = np.sqrt((x[:n * hop] ** 2).mean(1).reshape(n, hop).mean(1))
    lin = 20 * np.log10(np.maximum(rms, 1e-6))
    out = lin.copy()
    for k in range(1, n):
        out[k] = min(lin[k], out[k - 1] + RISE / 10)
    cut = smooth(np.minimum(out - lin, 0), 3)
    cut = np.minimum.reduce([cut, np.roll(cut, -1), np.roll(cut, 1)])
    x = x * np.interp(np.arange(len(x)) / hop, np.arange(n) + 0.5, 10 ** (cut / 20))[:, None]
    # soft limit
    x = PEAK * np.tanh(x / PEAK)
    # loop: tail over head (equal power)
    f = int(a.fade * rate)
    t = np.linspace(0, np.pi / 2, f)[:, None]
    head = x[:f] * np.sin(t) + x[-f:] * np.cos(t)
    x = np.concatenate([head, x[f:-f]])
    write(a.dst, x, rate)
    r = np.sqrt((x ** 2).mean())
    print("wrote %s: %.0f s, RMS %.1f dB, peak %.2f" % (a.dst, len(x) / rate, 20 * np.log10(r), np.abs(x).max()))


if __name__ == "__main__":
    sys.exit(main())
