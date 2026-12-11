"""Generate the mod's sound effects procedurally as .wav files in <mod>/sounds/.

Run from anywhere:
    python tools/make_sounds.py              # every sound
    python tools/make_sounds.py svpist svspk # only these
    python tools/make_sounds.py --list       # names and descriptions

Needs numpy and scipy (pip install numpy scipy), unlike the other tools, which are
pure standard library. Output: 16-bit mono PCM at RATE Hz. Every sound has its own
fixed seed (from its name), so rerunning gives identical files.

File names are lump names: SV prefix, at most 8 characters (the engine truncates
longer lump names in some places). To use one in game, give it a logical name in
SNDINFO, e.g.  weapons/survpistol  svpist  , then A_StartSound("weapons/survpistol").

Adding a sound: write a function taking a numpy Generator and returning a float
array in -1..1, and decorate it with @sound("name", "description").
"""
import argparse
import os
import sys
import zlib

import numpy as np
from scipy import signal
from scipy.io import wavfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "sounds")
RATE = 22050
PEAK = 0.89                 # normalise to this (about -1 dBFS)

SOUNDS = {}                 # name -> (function, description)


LOOPS = set()               # sounds that loop: no fade-out at the end


def sound(name, desc, loop=False):
    assert len(name) <= 8 and name.startswith("sv"), name

    def reg(fn):
        SOUNDS[name] = (fn, desc)
        if loop:
            LOOPS.add(name)
        return fn
    return reg


# --- building blocks ---------------------------------------------------------

def t_axis(dur):
    return np.arange(int(dur * RATE)) / RATE


def noise(rng, dur):
    return rng.uniform(-1.0, 1.0, int(dur * RATE))


def env_exp(dur, decay, attack=0.002):
    """Fast linear attack, exponential decay (decay = seconds to fall to 1/e)."""
    t = t_axis(dur)
    a = np.clip(t / max(attack, 1e-6), 0, 1)
    return a * np.exp(-t / decay)


def env_adsr(dur, a, d, s, r):
    n = int(dur * RATE)
    na, nd, nr = int(a * RATE), int(d * RATE), int(r * RATE)
    ns = max(0, n - na - nd - nr)
    e = np.concatenate([np.linspace(0, 1, na, endpoint=False),
                        np.linspace(1, s, nd, endpoint=False),
                        np.full(ns, s),
                        np.linspace(s, 0, nr)])
    return np.pad(e, (0, max(0, n - len(e))))[:n]


def bandpass(x, lo, hi, order=4):
    sos = signal.butter(order, [lo, hi], btype="bandpass", fs=RATE, output="sos")
    return signal.sosfilt(sos, x)


def lowpass(x, f, order=4):
    return signal.sosfilt(signal.butter(order, f, btype="lowpass", fs=RATE, output="sos"), x)


def highpass(x, f, order=4):
    return signal.sosfilt(signal.butter(order, f, btype="highpass", fs=RATE, output="sos"), x)


def sweep(f0, f1, dur, kind="sine", method="logarithmic"):
    t = t_axis(dur)
    s = signal.chirp(t, f0, dur, f1, method=method)
    if kind == "square":
        return np.sign(s)
    return s


def tone(freq, dur, phase=0.0):
    return np.sin(2 * np.pi * freq * t_axis(dur) + phase)


def modes(freqs, decays, amps, dur, rng):
    """Sum of decaying sine partials: struck metal, glass, wood."""
    t = t_axis(dur)
    out = np.zeros_like(t)
    for f, d, a in zip(freqs, decays, amps):
        out += a * np.sin(2 * np.pi * f * t + rng.uniform(0, 2 * np.pi)) * np.exp(-t / d)
    return out


def at(x, offset, total):
    """Place x starting at offset seconds in a buffer total seconds long."""
    out = np.zeros(int(total * RATE))
    i = int(offset * RATE)
    n = min(len(x), len(out) - i)
    out[i:i + n] += x[:n]
    return out


def mix(*parts):
    n = max(len(p) for p in parts)
    return sum(np.pad(p, (0, n - len(p))) for p in parts)


def reverb(x, room=0.25, wet=0.25, rng=None):
    """Cheap room: convolve with an exponentially decaying noise burst."""
    rng = rng or np.random.default_rng(0)
    ir = rng.standard_normal(int(room * RATE)) * np.exp(-t_axis(room) / (room / 5))
    ir = lowpass(ir, 5000)
    ir /= np.abs(ir).sum() ** 0.5 * 8
    wetsig = signal.fftconvolve(x, ir)                      # len(x) + len(ir) - 1
    return np.pad(x, (0, len(ir) - 1)) * (1 - wet) + wetsig * wet


def fade_tail(x, ms=8):
    n = min(len(x), int(ms / 1000 * RATE))
    x = x.copy()
    x[-n:] *= np.linspace(1, 0, n)
    return x


# --- weapons ---------------------------------------------------------------

@sound("svpist", "hand-made pistol shot: crack, low thump, rattle of loose parts")
def pistol(rng):
    dur = 0.55
    crack = highpass(noise(rng, dur), 1800) * env_exp(dur, 0.012)
    body = bandpass(noise(rng, dur), 180, 1400) * env_exp(dur, 0.06)
    thump = sweep(140, 45, dur) * env_exp(dur, 0.08, 0.001)
    rattle = modes([2300, 3100, 4170], [0.05, 0.04, 0.03], [0.25, 0.2, 0.15], dur, rng)
    x = mix(1.1 * crack, 0.9 * body, 1.2 * thump, at(rattle, 0.03, dur))
    x = np.tanh(2.2 * x)                                    # cheap, crude: a bit overdriven
    return reverb(x, 0.35, 0.3, rng)


@sound("svpdry", "pistol dry fire: hammer click on an empty chamber")
def pistol_dry(rng):
    dur = 0.18
    click = highpass(noise(rng, dur), 2500) * env_exp(dur, 0.004)
    ring = modes([1900, 3400], [0.02, 0.015], [0.3, 0.2], dur, rng)
    return mix(click, at(ring, 0.002, dur))


@sound("svcylop", "pistol reload: cylinder swings out, ratchets")
def cylinder_open(rng):
    dur = 0.3
    x = np.zeros(int(dur * RATE))
    for i, o in enumerate((0.0, 0.035, 0.07, 0.10)):         # pawl clicking past the ratchet
        c = highpass(noise(rng, 0.02), 2800) * env_exp(0.02, 0.003)
        x += at(c * (0.5 + 0.12 * i), o, dur)
    clack = modes([1250, 2050, 3300], [0.05, 0.035, 0.02], [0.5, 0.35, 0.2], dur, rng)
    clack += lowpass(noise(rng, dur), 900) * env_exp(dur, 0.01)
    return mix(x, at(clack, 0.14, dur))


@sound("svround", "pistol reload: a round thumbed into a chamber")
def round_in(rng):
    dur = 0.16
    slide = bandpass(noise(rng, 0.05), 1500, 6000, 2) * env_adsr(0.05, 0.01, 0.02, 0.4, 0.02)
    seat = modes([2650, 4100, 5600], [0.025, 0.018, 0.012], [0.5, 0.3, 0.2], dur, rng)
    seat += highpass(noise(rng, dur), 3000) * env_exp(dur, 0.003) * 0.7
    return mix(0.5 * slide, at(seat, 0.04, dur))


@sound("svcylcl", "pistol reload: cylinder snapped shut")
def cylinder_close(rng):
    dur = 0.35
    snap = highpass(noise(rng, dur), 1200) * env_exp(dur, 0.006)
    body = modes([640, 1430, 2210, 3480], [0.09, 0.07, 0.05, 0.03], [0.5, 0.4, 0.25, 0.15], dur, rng)
    thump = lowpass(noise(rng, dur), 400) * env_exp(dur, 0.02)
    return np.tanh(1.5 * mix(snap, body, 0.8 * thump))


@sound("svwswg", "wrench swing: short airy whoosh")
def wrench_swing(rng):
    dur = 0.32
    n = noise(rng, dur)
    t = t_axis(dur)
    # sweep a band-pass centre up then down by filtering short blocks
    out = np.zeros_like(n)
    blk = 256
    for i in range(0, len(n), blk):
        c = 400 + 1600 * np.sin(np.pi * min(1, i / len(n)))
        seg = bandpass(n[max(0, i - 512):i + blk], c * 0.6, c * 1.5, 2)[-min(blk, len(n) - i):]
        out[i:i + len(seg)] = seg
    return out * np.sin(np.pi * t / dur) ** 2


@sound("svwhit", "wrench hitting flesh / something solid: thud with a metal ring")
def wrench_hit(rng):
    dur = 0.4
    thud = lowpass(noise(rng, dur), 600) * env_exp(dur, 0.03)
    knock = sweep(220, 70, dur) * env_exp(dur, 0.05)
    ring = modes([830, 1290, 2210], [0.12, 0.08, 0.05], [0.25, 0.18, 0.1], dur, rng)
    return np.tanh(1.6 * mix(1.3 * thud, 0.9 * knock, ring))


@sound("svwmtl", "wrench hitting metal: bright clang")
def wrench_metal(rng):
    dur = 0.9
    hitn = highpass(noise(rng, dur), 1500) * env_exp(dur, 0.006)
    ring = modes([523, 1187, 1893, 2741, 3650], [0.4, 0.3, 0.2, 0.12, 0.08],
                 [0.5, 0.35, 0.25, 0.18, 0.12], dur, rng)
    return mix(0.8 * hitn, ring)


@sound("svnbhit", "nail board hitting flesh: dull wooden thwack with a wet edge")
def nailboard_hit(rng):
    dur = 0.4
    thud = lowpass(noise(rng, dur), 500) * env_exp(dur, 0.035)
    knock = sweep(180, 60, dur) * env_exp(dur, 0.05)
    wood = modes([310, 720, 1180], [0.04, 0.03, 0.02], [0.35, 0.22, 0.12], dur, rng)   # short, dead: wood
    tear = bandpass(noise(rng, 0.12), 900, 3500, 2) * env_exp(0.12, 0.03)             # the nails
    return np.tanh(1.6 * mix(1.3 * thud, 0.9 * knock, wood, at(0.4 * tear, 0.01, dur)))


@sound("svnbwal", "nail board hitting a wall / floor: hard wooden clack, nails scraping")
def nailboard_wall(rng):
    dur = 0.5
    clack = bandpass(noise(rng, dur), 600, 4000, 2) * env_exp(dur, 0.008)
    wood = modes([420, 960, 1610, 2300], [0.05, 0.035, 0.025, 0.015], [0.5, 0.3, 0.2, 0.1], dur, rng)
    scrape = highpass(noise(rng, 0.15), 3000) * env_exp(0.15, 0.05) * 0.35
    return np.tanh(1.4 * mix(clack, wood, at(scrape, 0.02, dur)))


@sound("svtlbrk", "a worn-out tool breaking: wood snapping, splinters, nails clattering down")
def tool_break(rng):
    dur = 0.9
    snap = highpass(noise(rng, dur), 1200) * env_exp(dur, 0.012)
    crack = modes([260, 610, 1040, 1720], [0.05, 0.04, 0.03, 0.02], [0.6, 0.4, 0.25, 0.15], dur, rng)
    x = np.zeros(int(dur * RATE))
    for _ in range(7):                                      # splinters
        o = rng.uniform(0.01, 0.12)
        d = rng.uniform(0.02, 0.05)
        x += at(bandpass(noise(rng, d), 800, 4000, 2) * env_exp(d, 0.01) * rng.uniform(0.2, 0.5), o, dur)
    for _ in range(4):                                      # nails hitting the floor
        o = rng.uniform(0.25, 0.6)
        x += at(modes([rng.uniform(3000, 4500), rng.uniform(5000, 6500)], [0.03, 0.02], [0.25, 0.15], 0.1, rng), o, dur)
    return np.tanh(1.5 * mix(snap, crack, x))


# --- world -------------------------------------------------------------------

@sound("svspk", "electrical spark: crackling zap")
def spark(rng):
    dur = 0.35
    x = np.zeros(int(dur * RATE))
    for _ in range(rng.integers(5, 9)):                     # a burst of tiny arcs
        o = rng.uniform(0, 0.22)
        d = rng.uniform(0.005, 0.03)
        arc = highpass(noise(rng, d), 2500) * env_exp(d, d / 3)
        x += at(arc * rng.uniform(0.4, 1.0), o, dur)
    buzz = signal.sawtooth(2 * np.pi * 120 * t_axis(dur)) * env_adsr(dur, 0.005, 0.05, 0.3, 0.2)
    return mix(x, 0.15 * lowpass(buzz, 2000))


@sound("svhum", "broken generator: uneven electrical hum (loops, 2 s)", loop=True)
def hum(rng):
    dur = 2.0
    t = t_axis(dur)
    # 60 Hz mains with harmonics; whole-cycle durations keep the loop seamless
    wob = 1 + 0.15 * np.sin(2 * np.pi * 1.5 * t)
    x = sum(a * np.sin(2 * np.pi * 60 * k * t) for k, a in [(1, 1.0), (2, 0.5), (3, 0.35), (5, 0.15)])
    spec = np.fft.rfft(noise(rng, dur))                     # low noise, filtered circularly
    spec[np.fft.rfftfreq(len(t), 1 / RATE) > 300] = 0       # so it wraps round too
    x = x * wob + 0.08 * np.fft.irfft(spec, len(t)) * 8
    return np.tanh(1.5 * x) * 0.6                          # 2 s = whole cycles of every term


@sound("svmwhum", "microwave running: transformer hum, turntable fan (loops, 1 s)", loop=True)
def microwave_hum(rng):
    dur = 1.0
    t = t_axis(dur)
    x = sum(a * np.sin(2 * np.pi * 120 * k * t) for k, a in [(1, 1.0), (2, 0.45), (3, 0.25), (4, 0.12)])
    spec = np.fft.rfft(noise(rng, dur))                     # fan: band-limited noise, circular
    f = np.fft.rfftfreq(len(t), 1 / RATE)
    spec[(f < 300) | (f > 2500)] = 0
    fan = np.fft.irfft(spec, len(t))
    fan /= np.abs(fan).max()
    return np.tanh(1.2 * x) * 0.45 + 0.25 * fan * (1 + 0.2 * np.sin(2 * np.pi * 4 * t))


@sound("svmwdng", "microwave done: a bright ding")
def microwave_ding(rng):
    dur = 1.6
    bell = modes([1568, 1568 * 2.76, 1568 * 5.4, 1568 * 1.002], [0.6, 0.25, 0.1, 0.55], [1.0, 0.4, 0.15, 0.6], dur, rng)
    click = bandpass(noise(rng, 0.02), 1500, 6000) * env_exp(0.02, 0.003)
    return mix(bell, 0.5 * click)


@sound("svgenst", "generator starting: starter motor cranks, the diesel coughs and catches")
def generator_start(rng):
    dur = 2.6
    t = t_axis(dur)
    crank = np.zeros(len(t))
    for k in range(9):                                      # starter: whine plus slow compression thumps
        o = 0.1 + k * 0.13
        crank += at(lowpass(noise(rng, 0.09), 400) * env_exp(0.09, 0.03), o, dur)
    whine = signal.sawtooth(2 * np.pi * (180 + 40 * t) * t) * env_adsr(dur, 0.05, 0.1, 1.0, 0.1) * (t < 1.35)
    eng = np.zeros(len(t))
    rate = 6.0
    o = 1.3
    while o < dur:                                          # firing pulses, speeding up to idle
        eng += at(lowpass(noise(rng, 0.06), 300) * env_exp(0.06, 0.02), o, dur)
        rate = min(rate * 1.12, 24)
        o += 1 / rate
    return mix(0.8 * crank, 0.12 * lowpass(whine, 1200), 1.1 * eng)


@sound("svgenrun", "generator running: steady diesel idle (loops, 1 s)", loop=True)
def generator_run(rng):
    dur = 1.0
    t = t_axis(dur)
    x = np.zeros(len(t))
    n = 24                                                  # 24 firing pulses a second, whole cycle
    pulse = lowpass(noise(rng, 0.05), 260) * env_exp(0.05, 0.015)
    for k in range(n):
        o = int(k / n * len(t))
        p = pulse * rng.uniform(0.8, 1.0)
        idx = (np.arange(len(p)) + o) % len(t)              # wrap round: seamless loop
        x[idx] += p
    hum = 0.25 * np.sin(2 * np.pi * 48 * t) + 0.1 * np.sin(2 * np.pi * 96 * t)
    return np.tanh(2.0 * x) * 0.8 + hum


@sound("sveldng", "elevator arrival chime: two soft descending tones")
def elevator_ding(rng):
    dur = 1.8
    hi = modes([1046, 1046 * 2.0, 1046 * 3.01], [0.7, 0.3, 0.15], [1.0, 0.25, 0.08], 1.0, rng)
    lo = modes([830, 830 * 2.0, 830 * 3.01], [0.9, 0.35, 0.15], [1.0, 0.25, 0.08], 1.2, rng)
    return mix(at(hi, 0.0, dur), at(lo, 0.45, dur))


@sound("svelsld", "elevator doors sliding apart: motor whir, rumble, a soft thud at the end")
def elevator_slide(rng):
    dur = 1.5
    t = t_axis(dur)
    motor = signal.sawtooth(2 * np.pi * (90 + 30 * np.sin(np.pi * t / dur)) * t)
    run = env_adsr(dur, 0.15, 0.1, 1.0, 0.35) * (t < 1.25)
    rumble = lowpass(noise(rng, dur), 180) * run
    thud = at(lowpass(noise(rng, 0.12), 200) * env_exp(0.12, 0.03), 1.22, dur)
    return mix(0.25 * lowpass(motor * run, 700), 0.9 * rumble, 0.9 * thud)


@sound("svcreak", "door hinge creak")
def creak(rng):
    dur = 0.8
    t = t_axis(dur)
    f = 300 + 180 * np.sin(2 * np.pi * 0.9 * t) + 40 * rng.standard_normal(len(t)).cumsum() / RATE * 20
    phase = 2 * np.pi * np.cumsum(f) / RATE
    # stick-slip: a pulse train at f, band-limited
    x = (np.sin(phase) > 0.85).astype(float) - 0.15
    x = bandpass(x, 400, 3500)
    return x * env_adsr(dur, 0.05, 0.1, 0.8, 0.25)


@sound("svlockd", "locked door: latch rattle against the strike plate")
def locked(rng):
    dur = 0.5
    x = np.zeros(int(dur * RATE))
    for o in (0.0, 0.07, 0.13, 0.22):
        hitd = 0.12
        k = modes([1450, 2380, 3900], [0.04, 0.03, 0.02], [0.4, 0.3, 0.2], hitd, rng)
        k += highpass(noise(rng, hitd), 2000) * env_exp(hitd, 0.004) * 0.6
        x += at(k * rng.uniform(0.6, 1.0), o, dur)
    thunk = lowpass(noise(rng, dur), 250) * env_exp(dur, 0.03)
    return mix(x, 0.6 * thunk)


@sound("svsrch", "searching a container: rummaging, things shifting")
def search(rng):
    dur = 0.9
    x = np.zeros(int(dur * RATE))
    for _ in range(9):
        o = rng.uniform(0, 0.75)
        d = rng.uniform(0.03, 0.12)
        g = bandpass(noise(rng, d), rng.uniform(300, 900), rng.uniform(2000, 5000), 2)
        x += at(g * env_adsr(d, d * 0.2, d * 0.3, 0.5, d * 0.4) * rng.uniform(0.3, 1), o, dur)
    return x


@sound("svknock", "hitting a crate / container with a wrench: hollow knock and rattle")
def knock(rng):
    dur = 0.45
    body = modes([190, 410, 760], [0.09, 0.06, 0.04], [0.6, 0.35, 0.2], dur, rng)  # hollow box
    hitn = bandpass(noise(rng, dur), 500, 3000, 2) * env_exp(dur, 0.012)
    rattle = np.zeros(int(dur * RATE))
    for _ in range(4):                                       # loose things inside
        o = rng.uniform(0.03, 0.2)
        d = 0.04
        rattle += at(bandpass(noise(rng, d), 1500, 5000, 2) * env_exp(d, 0.01) * rng.uniform(0.2, 0.5), o, dur)
    return np.tanh(1.4 * mix(body, 0.9 * hitn, rattle))


@sound("svbreak", "a container smashed apart: crack, splintering crash, debris clattering down")
def smash(rng):
    dur = 1.1
    crack = highpass(noise(rng, dur), 800) * env_exp(dur, 0.02)
    boom = lowpass(noise(rng, dur), 300) * env_exp(dur, 0.08)
    thump = sweep(140, 45, dur) * env_exp(dur, 0.09)
    debris = np.zeros(int(dur * RATE))
    for _ in range(18):                                      # pieces landing
        o = rng.uniform(0.05, 0.85)
        d = rng.uniform(0.03, 0.09)
        f = rng.uniform(600, 2500)
        piece = bandpass(noise(rng, d), f * 0.6, f * 1.8, 2) * env_exp(d, d / 4)
        debris += at(piece * rng.uniform(0.2, 0.7) * (1 - o), o, dur)
    return reverb(np.tanh(1.5 * mix(crack, 1.2 * boom, 0.8 * thump, debris)), room=0.2, wet=0.2, rng=rng)


# --- inventory / survival ----------------------------------------------------

@sound("svpkup", "item pickup: short soft blip")
def pickup(rng):
    dur = 0.14
    x = tone(880, dur) * env_exp(dur, 0.03) + 0.5 * tone(1320, dur) * env_exp(dur, 0.02)
    return lowpass(x, 4000)


@sound("svcraft", "crafting: a few tool taps and a ratchet")
def craft(rng):
    dur = 1.0
    x = np.zeros(int(dur * RATE))
    for o in (0.0, 0.18, 0.36):
        x += at(wrench_metal(rng)[:int(0.25 * RATE)] * 0.5, o, dur)
    for i in range(6):                                       # ratchet clicks
        c = highpass(noise(rng, 0.02), 3000) * env_exp(0.02, 0.003)
        x += at(c * 0.6, 0.6 + i * 0.05, dur)
    return x


@sound("sveat", "eating: a few crunchy bites")
def eat(rng):
    dur = 0.9
    x = np.zeros(int(dur * RATE))
    for o in (0.0, 0.3, 0.58):
        d = 0.18
        crunch = np.zeros(int(d * RATE))
        for _ in range(14):
            c = bandpass(noise(rng, 0.012), 1500, 6000, 2) * env_exp(0.012, 0.003)
            crunch += at(c * rng.uniform(0.3, 1), rng.uniform(0, d * 0.8), d)
        x += at(crunch + 0.3 * lowpass(noise(rng, d), 400) * env_exp(d, 0.05), o, dur)
    return x


@sound("svdrink", "drinking: gulps")
def drink(rng):
    dur = 1.0
    x = np.zeros(int(dur * RATE))
    for o in (0.05, 0.38, 0.7):
        d = 0.22
        g = sweep(180, 420, d) * env_adsr(d, 0.01, 0.05, 0.6, 0.12)
        g = lowpass(g + 0.3 * bandpass(noise(rng, d), 300, 1200, 2) * env_exp(d, 0.05), 1500)
        x += at(g, o, dur)
    return x


# --- monster portal ----------------------------------------------------------

def portal_core(rng, dur):
    """The rift itself, opening over dur: a roaring flame whoosh whose band sweeps up,
    a sub-bass swell, crackling embers and a low, uneasy detuned drone rising in pitch."""
    t = t_axis(dur)
    u = t / dur                                             # 0 -> 1 over the opening
    roar = np.zeros(len(t))
    bands = [(80, 300), (200, 700), (500, 1600), (1200, 3600)]
    for k, (lo, hi) in enumerate(bands):                    # the whoosh: brighter bands fade in as it widens
        w = np.clip(u * len(bands) - k * 0.8, 0, 1)
        roar += bandpass(noise(rng, dur), lo, hi, order=2) * w * (0.9 - 0.15 * k)
    flutter = 1 + 0.35 * np.sin(2 * np.pi * (6 + 9 * u) * t + rng.uniform(0, 6.3))
    roar *= flutter
    sub = np.sin(2 * np.pi * np.cumsum(38 + 30 * u) / RATE) * u ** 1.5
    drone = np.zeros(len(t))
    for f, a in ((55, 0.5), (58.3, 0.45), (82.4, 0.3), (110.6, 0.2)):   # beating, slightly off-key
        drone += a * signal.sawtooth(2 * np.pi * np.cumsum(f * (1 + 0.6 * u)) / RATE)
    drone = lowpass(drone, 700) * u
    crackle = np.zeros(len(t))
    for _ in range(int(60 * dur)):                          # embers popping, thicker once it's open
        o = dur * rng.uniform(0, 1) ** 0.6
        c = highpass(noise(rng, 0.012), 1800) * env_exp(0.012, 0.003) * rng.uniform(0.3, 1)
        crackle += at(c, o, dur)
    return mix(0.9 * roar, 0.8 * sub, 0.35 * drone, 0.5 * crackle)


@sound("svptlop", "monster portal opening: flame whoosh swelling from a point, rising drone, a burst as it opens")
def portal_open(rng):
    dur = 1.1
    core = portal_core(rng, 0.9) * env_adsr(0.9, 0.05, 0.0, 1.0, 0.0)
    burst = lowpass(noise(rng, 0.5), 900) * env_exp(0.5, 0.12)         # the whump of it tearing fully open
    thud = np.sin(2 * np.pi * np.cumsum(np.linspace(70, 35, int(0.5 * RATE))) / RATE) * env_exp(0.5, 0.15)
    tail = portal_core(rng, 0.3)[::-1] * np.linspace(1, 0, int(0.3 * RATE))
    x = mix(at(core, 0, dur), at(0.9 * burst + 0.8 * thud, 0.82, dur), at(0.6 * tail, 0.88, dur))
    return reverb(x, room=0.5, wet=0.3, rng=rng)[:int((dur + 0.2) * RATE)]


@sound("svptlcl", "monster portal closing: the whoosh sucked back in, falling drone, a dull implosion")
def portal_close(rng):
    dur = 1.0
    core = portal_core(rng, 0.85)[::-1]                     # the opening run backwards: shrinking to a point
    core *= env_adsr(0.85, 0.02, 0.0, 1.0, 0.08)
    suck = bandpass(noise(rng, 0.85), 300, 2500) * np.linspace(0.2, 1, int(0.85 * RATE)) ** 2
    pop = np.sin(2 * np.pi * np.cumsum(np.linspace(90, 30, int(0.25 * RATE))) / RATE) * env_exp(0.25, 0.06)
    x = mix(at(core + 0.4 * suck, 0, dur), at(1.2 * pop, 0.82, dur))
    return reverb(x, room=0.5, wet=0.3, rng=rng)[:int((dur + 0.2) * RATE)]


# --- weather -----------------------------------------------------------------

def thunder(rng, dur, crack):
    """Distant thunder: a sharp crack (crack 0..1: how close), then a long low rumble rolling
    in bursts that die away."""
    t = t_axis(dur)
    rumble = lowpass(noise(rng, dur), 160) + 0.5 * bandpass(noise(rng, dur), 120, 420, order=2)
    swell = np.zeros(len(t))
    for _ in range(7):                                      # rolls: bursts of rumble, later ones softer
        c = rng.uniform(0.15, 0.85) * dur
        w = rng.uniform(0.25, 0.7)
        swell += rng.uniform(0.4, 1.0) * np.exp(-((t - c) / w) ** 2) * (1 - c / dur) ** 0.7
    env = env_adsr(dur, 0.08, 0.0, 1.0, 0.0) * np.exp(-t / (dur * 0.45))
    x = rumble * (0.35 + swell) * env
    snap = mix(highpass(noise(rng, 0.35), 600) * env_exp(0.35, 0.05), lowpass(noise(rng, 0.5), 300) * env_exp(0.5, 0.15))
    x = mix(x, at(crack * 1.6 * snap, 0.02, dur))
    return reverb(x, room=0.8, wet=0.35, rng=rng)[:int(dur * RATE)]


@sound("svthndr1", "thunder after a lightning strike in the storm over the facility: crack and long rumble")
def thunder_near(rng):
    return thunder(rng, 5.0, 0.8)


@sound("svthndr2", "distant thunder: no crack, a long low rumble rolling away")
def thunder_far(rng):
    return thunder(rng, 5.5, 0.15)


# --- writing -----------------------------------------------------------------

def finish(x, loop=False):
    x = np.asarray(x, dtype=np.float64)
    x = x - np.mean(x)                                      # no DC offset
    if not loop:
        x = fade_tail(x)
    peak = np.max(np.abs(x))
    if peak > 0:
        x = x / peak * PEAK
    return (x * 32767).astype(np.int16)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("names", nargs="*", help="sounds to make (default: all)")
    ap.add_argument("--list", action="store_true", help="list the sounds and exit")
    args = ap.parse_args()
    if args.list:
        for name, (_, desc) in SOUNDS.items():
            print("%-8s  %s" % (name, desc))
        return 0
    names = args.names or list(SOUNDS)
    unknown = [n for n in names if n not in SOUNDS]
    if unknown:
        print("unknown sound(s): %s (see --list)" % ", ".join(unknown), file=sys.stderr)
        return 1
    os.makedirs(OUT, exist_ok=True)
    for name in SOUNDS:
        if name not in names:
            continue
        fn, _ = SOUNDS[name]
        data = finish(fn(np.random.default_rng(zlib.crc32(name.encode()))), name in LOOPS)
        wavfile.write(os.path.join(OUT, name + ".wav"), RATE, data)
        print("%-8s %5.2f s" % (name, len(data) / RATE))
    print("sounds written to", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
