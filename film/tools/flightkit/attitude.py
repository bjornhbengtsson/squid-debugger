# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 Bjorn Bengtsson
"""Quaternion maths and attitude logs. Plain Python, no Blender needed.

Quaternions are (w, x, y, z) tuples. Inside Blender an attitude is body to world
with the world as ENU (X east, Y north, Z up) and the body as FLU (X forward,
Y left, Z up). `to_blender` converts logs that use other conventions.
"""
import csv
import math
from bisect import bisect_right

_H = math.sqrt(0.5)
# Rotations that take each frame's coordinates to ENU (world) or FLU (body).
WORLD_FRAMES = {"ENU": (1.0, 0.0, 0.0, 0.0), "NED": (0.0, _H, _H, 0.0)}
BODY_FRAMES = {"FLU": (1.0, 0.0, 0.0, 0.0), "FRD": (0.0, 1.0, 0.0, 0.0)}
COLUMNS = ("t", "qw", "qx", "qy", "qz")


def normalize(q):
    n = math.sqrt(sum(c * c for c in q))
    if not math.isfinite(n) or n < 1e-6:
        raise ValueError(f"not a usable quaternion: {tuple(q)}")
    return tuple(c / n for c in q)


def conjugate(q):
    return (q[0], -q[1], -q[2], -q[3])


def multiply(a, b):
    """Hamilton product: rotate by b, then by a."""
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw)


def rotate(q, v):
    return multiply(multiply(q, (0.0, *v)), conjugate(q))[1:]


def slerp(a, b, t):
    """Constant-rate rotation from a to b the short way round."""
    d = sum(p * q for p, q in zip(a, b))
    if d < 0:
        b, d = tuple(-c for c in b), -d
    if d > 0.9995:  # nearly equal: sin(angle) would lose precision
        return normalize(tuple(p + (q - p) * t for p, q in zip(a, b)))
    angle = math.acos(d)
    wa, wb = math.sin((1 - t) * angle), math.sin(t * angle)
    return normalize(tuple(wa * p + wb * q for p, q in zip(a, b)))


def to_blender(q, world="ENU", body="FLU", world_to_body=False):
    """Convert a logged attitude to body-FLU to world-ENU.

    Set world_to_body when the log holds the world-to-body rotation.
    """
    q = normalize(q)
    if world_to_body:
        q = conjugate(q)
    return multiply(multiply(WORLD_FRAMES[world], q), conjugate(BODY_FRAMES[body]))


class AttitudeTrack:
    """Attitude over time. Call it with a time in seconds to get a quaternion."""

    def __init__(self, times, quats):
        self.t = [float(t) for t in times]
        if not self.t or len(self.t) != len(quats):
            raise ValueError("need one quaternion per time, and at least one row")
        if not all(map(math.isfinite, self.t)):
            raise ValueError("times must be finite")
        if any(b <= a for a, b in zip(self.t, self.t[1:])):
            raise ValueError("times must be strictly increasing")
        self.q = []
        for q in map(normalize, quats):
            # q and -q are the same attitude: keep neighbours on the same side
            if self.q and sum(a * b for a, b in zip(self.q[-1], q)) < 0:
                q = tuple(-c for c in q)
            self.q.append(q)

    @property
    def duration(self):
        return self.t[-1] - self.t[0]

    def __call__(self, t):
        if t <= self.t[0]:
            return self.q[0]
        if t >= self.t[-1]:
            return self.q[-1]
        i = bisect_right(self.t, t) - 1
        return slerp(self.q[i], self.q[i + 1], (t - self.t[i]) / (self.t[i + 1] - self.t[i]))


def load_csv(path, columns=COLUMNS, time_scale=1.0, **frames):
    """Read an attitude log with a header row.

    columns     header names for time, w, x, y, z (case does not matter)
    time_scale  seconds per time unit: 0.001 for milliseconds
    frames      world, body and world_to_body, as in to_blender
    """
    times, quats = [], []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = [h.strip().lower() for h in next(reader, [])]
        missing = [c for c in columns if c.lower() not in header]
        if missing:
            raise ValueError(f"{path}: no column {', '.join(missing)}; found {', '.join(header) or 'nothing'}")
        index = [header.index(c.lower()) for c in columns]
        for row in reader:
            if not row:
                continue
            try:
                t, *q = (float(row[i]) for i in index)
                quats.append(to_blender(q, **frames))
            except (ValueError, IndexError) as e:
                raise ValueError(f"{path}, line {reader.line_num}: {e}") from None
            times.append(t * time_scale)
    return AttitudeTrack(times, quats)
