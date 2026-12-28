"""Soundtrack for the Squid Debugger assembly film: score, room and one sound for every part that lands.

  python score.py ../media/film.mp4 out.mp4       (needs numpy, scipy, ffmpeg)

Same world as the Mahony film: D minor, the A-D-E horn call, low dark synths, no bells.
Music is synthesised here. sfx/ holds eight CC0 sounds from the SFX Kit by Wyzowl.
The current section is locked to the picture: a new wave of light leaves USB every 85 mm / 30 mm/s = 2.833 s,
and the harmony changes on each wave.
"""
import csv
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt, sosfiltfilt

HERE = Path(__file__).resolve().parent
FILM, SR = HERE.parent, 48000
events = {r["name"]: float(r["seconds"]) for r in csv.DictReader(open(FILM / "events.csv"))}
landings = json.loads((FILM / "landings.json").read_text())
END = 658 / 24
N = int(END * SR)
rng = np.random.default_rng(12)
bus = {k: np.zeros((N + 6 * SR, 2)) for k in ("music", "bass", "fx", "parts", "air")}
WAVE = 85 / 30                                  # seconds between waves of current
FIRST = events["current starts"]


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def filt(x, f, kind="low", order=2):
    return sosfilt(butter(order, f, kind, fs=SR, output="sos"), x, axis=0)


def ramp(t, a, b):
    x = np.clip((t - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def put(name, x, at, gain=1.0, pan=0.0):
    """pan -1 left, 1 right. A mono sound also reaches the far ear a little later, which gives it a place."""
    i = int(at * SR)
    if x.ndim == 1:
        late = int(abs(pan) * 0.00055 * SR)
        near, far = np.pad(x, (0, late)), np.pad(x, (late, 0))
        l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        x = np.stack([(near if pan <= 0 else far) * l, (near if pan >= 0 else far) * r], 1)
    if i < 0:
        x, i = x[-i:], 0
    x = x[:len(bus[name]) - i]
    bus[name][i:i + len(x)] += x * gain


def moving(x, pan):
    p = (np.clip(pan, -1, 1) + 1) * np.pi / 4
    return np.stack([x * np.cos(p), x * np.sin(p)], 1)


def saw(f, n, phase=0.0, top=24):
    t = np.arange(n) / SR
    return sum(np.sin(2 * np.pi * f * k * t + phase * k) / k for k in range(1, top) if f * k < 15000) * 0.6


def pad(notes, dur, attack, release, bright=900, spread=0.10):
    n = int((dur + release) * SR)
    t = np.arange(n) / SR
    x = np.zeros((n, 2))
    for m in notes:
        for d in (-spread, -spread / 3, spread / 3, spread):
            y = saw(hz(m + d), n, rng.random() * 6, 16)
            x += np.stack([y * (0.5 - d * 3.5), y * (0.5 + d * 3.5)], 1)
    dark, open_ = filt(x, bright * 0.45), filt(x, bright)
    m = (0.5 - 0.5 * np.cos(2 * np.pi * np.clip(t / dur, 0, 1)))[:, None]    # the filter breathes once per chord
    return (dark * (1 - m) + open_ * m) * (ramp(t, 0, attack) * (1 - ramp(t, dur, dur + release)))[:, None] / len(notes)


def horn(m, dur, soft=1.0):
    """Low, breathy brass: brightness follows loudness."""
    n = int((dur + 0.9) * SR)
    t = np.arange(n) / SR
    e = ramp(t, 0, 0.16) * (1 - ramp(t, dur * 0.7, dur + 0.85))
    vib = 1 + 0.0028 * np.sin(2 * np.pi * 4.6 * t) * ramp(t, 0.35, 0.9)
    ph = 2 * np.pi * np.cumsum(hz(m) * vib) / SR
    x = sum(np.sin(k * ph + 0.3 * k) * e ** (1 + 0.42 * k) / k ** 1.15 for k in range(1, 9))
    return (x + filt(rng.normal(size=n), 900) * 0.05 * e) * 0.4 * soft


def sub(f0, f1, dur, body=0.3):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.05)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (dur * 0.26)) * ramp(t, 0, 0.004)
    return np.tanh(x * (1 + body)) * (1 - ramp(t, dur * 0.8, dur))


def air(dur, lo, hi, peak=0.5):
    """A breath of moving air. The band rises to the peak and falls away."""
    n = int(dur * SR)
    t = np.arange(n) / n
    noise = rng.normal(size=n)
    shape = np.where(t < peak, t / peak, (1 - t) / (1 - peak))
    edges = np.geomspace(lo, hi, 6)
    out = np.zeros(n)
    for i, (a, b) in enumerate(zip(edges, edges[1:])):
        w = np.exp(-((shape * 5 - i - 0.5) ** 2) / 1.6)
        out += sosfilt(butter(2, (a, b), "band", fs=SR, output="sos"), noise) * w
    return out * shape ** 1.6


def load(name):
    sr, x = wavfile.read(HERE / "sfx" / f"{name}.wav")
    x = x.astype(float) / np.iinfo(x.dtype).max if x.dtype.kind == "i" else x.astype(float)
    x = x.mean(1) if x.ndim > 1 else x
    g = np.gcd(sr, SR)
    x = resample_poly(x, SR // g, sr // g)
    return x / np.abs(x).max()


def pitch(x, r):
    i = np.arange(0, len(x) - 1, r)
    return np.interp(i, np.arange(len(x)), x)


FX = {k: load(k) for k in ("click-latch-soft", "mechanical-switch-light", "mechanical-latch-heavy", "mechanical-lock-heavy",
                           "impact-deep-soft", "boom-hit-soft", "whoosh-slow-soft", "reverse-whoosh-long-soft")}

# ---- the room: a low D that never quite holds still, and a large quiet space around it
t = np.arange(N) / SR
lfo = 0.72 + 0.28 * np.sin(2 * np.pi * t / 7.1)
low = np.stack([saw(hz(38) * (1 + d), N, p, 10) + 0.5 * saw(hz(45) * (1 - d), N, p + 1, 8) for d, p in ((-.0012, .2), (.0012, 2.1))], 1)
bed = filt(low, 210) * lfo[:, None] * 0.13
bed += 0.10 * (np.sin(2 * np.pi * hz(26) * t) * (0.8 + 0.2 * np.sin(2 * np.pi * t / 4.3)))[:, None]
level = ramp(t, 0, 1.8) * (1 - 0.35 * ramp(t, 17.3, 18.0) * (1 - ramp(t, 18.1, 18.8))) * (1 - ramp(t, 26.3, END - 0.05))
bus["music"][:N] += bed * level[:, None]
hall = np.stack([filt(filt(rng.normal(size=N), 1400), 120, "high") for _ in (0, 1)], 1)
bus["air"][:N] += hall * (0.011 * ramp(t, 0, 2) * (1 - ramp(t, 26.3, END - 0.05)))[:, None]

# ---- 0.0 logo: light crosses left to right, the call from far away
x = air(2.9, 700, 6500, 0.55)
bus["fx"][int(.1 * SR):int(.1 * SR) + len(x)] += moving(x, np.linspace(-.85, .85, len(x))) * 0.10
for m, at, d in ((57, 0.55, 0.5), (62, 1.15, 0.5), (64, 1.75, 1.3)):                 # A, D, E
    put("music", horn(m - 12, d, 0.8), at, 0.20, -0.12)

# ---- 2.8 pull back, 7.2 the name, 10.4 the turn
put("fx", air(2.4, 90, 2600, 0.42), 2.3, 0.42)
put("fx", sub(62, 36.7, 2.2), 2.9, 0.42)
put("music", pad((50, 57, 60, 65), 3.0, 1.2, 1.4, 700), 4.4, 0.34)                    # Dm7
put("fx", air(1.9, 80, 1800, 0.6), 6.8, 0.30)
put("music", pad((46, 53, 57, 62, 65), 2.5, 0.8, 1.3, 1300), events["name"] + 0.7, 0.50)   # B flat major 7: the warm moment
for m, at, d in ((57, 8.35, 0.55), (62, 9.0, 0.5), (65, 9.55, 1.0)):                   # the call again, answered on F
    put("music", horn(m, d, 0.9), at, 0.13, 0.1)
x = air(2.9, 900, 7500, 0.55)
bus["fx"][int(7.6 * SR):int(7.6 * SR) + len(x)] += moving(x, np.linspace(-.8, .8, len(x))) * 0.085
edge = events["board edge-on"]
rev = FX["reverse-whoosh-long-soft"]
put("fx", rev, edge - len(rev) / SR, 0.12)
x = air(2.2, 70, 3200, 0.5)
bus["fx"][int((edge - 1.1) * SR):int((edge - 1.1) * SR) + len(x)] += moving(x, np.linspace(-.6, .6, len(x))) * 0.62
put("fx", sub(58, 36.7, 2.0), edge + 0.05, 0.45)

# ---- every part, on the frame it touches the board. USB end is on the right of the picture
for ref, at, side, y, across, size in landings:
    at -= 0.13 if ref == "U1" else 0.10                  # parts settle softly: the eye sees contact a little before the end
    pan = float(np.clip(y / 5.5, -1, 1)) * 0.85
    kind = ref.rstrip("0123456789")
    r = float(rng.uniform(0.86, 1.22))
    if ref == "U1":                                                                    # the Pico, last and heaviest
        put("parts", pitch(FX["mechanical-lock-heavy"], 0.80), at - 0.03, 0.62, pan * 0.5)
        put("parts", FX["mechanical-latch-heavy"], at + 0.05, 0.34, pan * 0.7)
        put("fx", FX["impact-deep-soft"], at, 0.34)
        put("fx", sub(74, 36.7, 2.6), at, 0.85)
    elif kind == "TP":                                                                 # five metal jacks, each with weight
        n = int(0.5 * SR)
        k = np.arange(n) / SR
        body = sum(np.sin(2 * np.pi * f * r ** 0.4 * k + f) * np.exp(-k / d) * a for f, d, a in ((196, .10, 1), (523, .06, .5), (1190, .035, .28)))
        put("parts", body, at, 0.20, pan)
        put("parts", pitch(FX["mechanical-latch-heavy"], r * 0.86), at - 0.01, 0.40, pan)
        put("fx", sub(92, 49, 0.5), at, 0.30, pan * 0.3)
    elif ref in ("J1", "P2", "P3", "P4", "SW1", "L1", "Y1"):
        put("parts", pitch(FX["mechanical-latch-heavy"], r * 1.15), at - 0.01, 0.30, pan)
        put("parts", pitch(FX["mechanical-switch-light"], r), at, 0.30, pan)
    else:                                                                              # rain of small parts
        g = 0.10 + 0.16 * min(size, 1.0)
        put("parts", pitch(FX["click-latch-soft" if rng.random() < .55 else "mechanical-switch-light"], r * (1.25 - 0.4 * min(size, 1))),
            at - 0.004, g * float(rng.uniform(.75, 1.1)), pan)

# ---- 12.6 the front: the bed opens slowly under the parts
put("music", pad((50, 57, 62, 65), 4.0, 2.4, 0.9, 900), 12.9, 0.42)
grid = WAVE / 4
for i in range(7, 0, -1):                                                              # a heartbeat walks up to the current
    at = FIRST - i * grid
    if at < 17.2:
        put("bass", sub(66, 36.7, 0.55, 0.6), at, 0.20 + 0.035 * (7 - i))

# ---- 18.2 current: one chord per wave of light
chords = ((38, (50, 57, 60, 64, 65), 1500), (34, (46, 53, 57, 62, 65), 1900), (38, (50, 57, 62, 66, 69), 2300))   # Dm9, B flat maj7, D major
for i, (root, notes, bright) in enumerate(chords):
    at = FIRST + i * WAVE
    dur = WAVE if i < 2 else END - at - 0.7
    put("music", pad(notes, dur, 0.55, 0.7, bright), at - 0.12, 0.80 if i < 2 else 0.92)
    put("bass", sub(70, hz(root - 12) if root > 36 else hz(root), 2.4, 0.5), at, 0.62)
    for k in range(4 if i < 2 else 3):                                                 # soft pulse on the quarter waves
        n = int(0.62 * SR)
        q = np.arange(n) / SR
        b = filt(saw(hz(root), n, 0, 14) + saw(hz(root) * 1.004, n, 1, 14), 260 + 110 * i) * np.exp(-q / 0.20) * ramp(q, 0, 0.012) * (1 - ramp(q, .5, .62))
        put("bass", b, at + k * grid, (0.34, 0.20, 0.27, 0.20)[k])
    # the electricity itself: mains hum and a fizz that travel with the light, right to left, then with the board as it turns
    n = int(WAVE * SR) if i < 2 else int((END - at) * SR)
    q = np.arange(n) / SR
    swell = ramp(q, 0, 0.7) * np.exp(-q / 1.5)
    hum = sum(np.sin(2 * np.pi * 73.42 * h * q + h) / h ** 1.1 for h in (1, 2, 3, 4, 6, 8))
    fizz = filt(filt(rng.normal(size=n), 2600, "high"), 8000) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 73.42 * q)))
    x = moving(hum * 0.055 + filt(fizz, 5200) * 0.045, np.linspace(0.85, -0.85, n)) * swell[:, None]
    bus["fx"][int(at * SR):int(at * SR) + n] += x[:len(bus["fx"]) - int(at * SR)]
for m, at, d in ((57, FIRST + WAVE + 0.1, 0.55), (62, FIRST + WAVE + grid, 0.6), (64, FIRST + WAVE + 2 * grid, 1.15), (66, FIRST + 2 * WAVE + 0.02, 1.9)):
    put("music", horn(m, d, 1.0), at, 0.27, -0.05)                                      # A, D, E, and home to F sharp over D major
    put("music", horn(m - 12, d, 0.8), at, 0.17, 0.08)

# ---- 22.8 the last turn, and out
x = air(2.6, 70, 3000, 0.46)
at = events["mantis"] - 0.15
bus["fx"][int(at * SR):int(at * SR) + len(x)] += moving(x, np.linspace(.6, -.6, len(x))) * 0.55
x = air(3.0, 800, 6500, 0.5)
at = events["mantis"] + 1.0
bus["fx"][int(at * SR):int(at * SR) + len(x)] += moving(x, np.linspace(-.8, .8, len(x))) * 0.07

# ---- mix: one large dark room for everything, more of it on what is far away
k = np.arange(int(3.2 * SR)) / SR
room = np.stack([filt(rng.normal(size=len(k)) * np.exp(-k * 2.2), 3600) for _ in (0, 1)], 1)
room[:int(.018 * SR)] = 0
room /= np.sqrt((room ** 2).sum(0))
send = bus["music"] * 0.50 + bus["parts"] * 0.34 + bus["fx"] * 0.30 + bus["bass"] * 0.06
wet = np.stack([fftconvolve(send[:, c], room[:, c])[:len(send)] for c in (0, 1)], 1)
hits = np.abs(bus["parts"]).max(1)                                                       # the music leans back while parts land
lean = 1 - 0.42 * np.clip(sosfiltfilt(butter(1, 1.6, "low", fs=SR, output="sos"), hits) * 22, 0, 1)
mix = bus["music"] * 0.95 * lean[:, None] + bus["bass"] * 0.80 + bus["fx"] * 0.85 + bus["parts"] * 2.3 + bus["air"] + filt(wet, 160, "high") * 0.62
mix = filt(mix, 27, "high")[:N]
lows = sosfiltfilt(butter(2, 110, "low", fs=SR, output="sos"), mix, axis=0)
mix += lows.mean(1, keepdims=True) - lows                                               # keep the deep end in the middle
mix *= (ramp(t, 0, 0.05) * (1 - ramp(t, END - 0.55, END - 0.01)))[:, None]
mix = np.tanh(mix / np.percentile(np.abs(mix), 99.8) * 0.8)

wav = HERE / "score.wav"
wavfile.write(wav, SR, (mix * 0.8 * 32767).astype(np.int16))
if "--stems" in sys.argv:
    for name, x in bus.items():
        wavfile.write(HERE / f"stem_{name}.wav", SR, (np.clip(x[:N], -1, 1) * 32767).astype(np.int16))
if len(sys.argv) > 2 and not sys.argv[1].startswith("-"):
    def ff(*a):
        return subprocess.run(["ffmpeg", "-y", "-hide_banner", *a], capture_output=True, text=True, check=True).stderr
    aim = "loudnorm=I=-16:TP=-1.5:LRA=14"
    said = ff("-i", str(wav), "-af", aim + ":print_format=json", "-f", "null", "-")
    m = json.loads(said[said.rindex("{"):said.rindex("}") + 1])
    aim += "".join(f":measured_{k}={m[v]}" for k, v in (("I", "input_i"), ("TP", "input_tp"), ("LRA", "input_lra"), ("thresh", "input_thresh")))
    ff("-i", sys.argv[1], "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", aim + f":offset={m['target_offset']}:linear=true",
       "-ar", "48000", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", sys.argv[2])
