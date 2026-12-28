# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2025 Sun Devil Rocketry, 2026 Bjorn Bengtsson
"""Easing and keyframe curves. Plain Python, no Blender needed."""
from bisect import bisect_right


def clamp01(x):
    return min(max(x, 0.0), 1.0)


def ease(x):
    """Smootherstep: 0 to 1 with zero velocity and acceleration at both ends."""
    x = clamp01(x)
    return x * x * x * (x * (6 * x - 15) + 10)


def ramp(t, start, end):
    """Eased 0 to 1 as t goes from start to end. start == end gives a step."""
    if start == end:
        return float(t >= end)
    return ease((t - start) / (end - start))


def lerp(a, b, t):
    """Linear blend of two numbers or two equal-length sequences."""
    if isinstance(a, (int, float)):
        return a + (b - a) * t
    return tuple(p + (q - p) * t for p, q in zip(a, b, strict=True))


class Keys:
    """Smooth curve through (time, value) keys that never overshoots a key.

    Values are numbers or equal-length sequences; calling the curve returns a
    float or a tuple to match. Each component is a cubic Hermite with
    Fritsch-Butland tangents, so between two keys it stays between their values.
    The curve is at rest at the first and last key, and holds outside them.
    """

    def __init__(self, keys):
        keys = list(keys)
        if not keys:
            raise ValueError("Keys needs at least one (time, value) pair")
        self.scalar = isinstance(keys[0][1], (int, float))
        self.t = [float(k[0]) for k in keys]
        if any(b <= a for a, b in zip(self.t, self.t[1:])):
            raise ValueError("Key times must be strictly increasing")
        rows = [(k[1],) if self.scalar else tuple(k[1]) for k in keys]
        if len({len(r) for r in rows}) != 1:
            raise ValueError("Key values must all have the same length")
        self.channels = [tuple(map(float, c)) for c in zip(*rows)]
        self.slopes = [self._tangents(c) for c in self.channels]

    def _tangents(self, v):
        t, n = self.t, len(self.t)
        m = [0.0] * n
        for i in range(1, n - 1):
            h0, h1 = t[i] - t[i - 1], t[i + 1] - t[i]
            d0, d1 = (v[i] - v[i - 1]) / h0, (v[i + 1] - v[i]) / h1
            if d0 * d1 > 0:  # otherwise a peak, a dip or a hold: stay flat
                w0, w1 = 2 * h1 + h0, h1 + 2 * h0
                m[i] = (w0 + w1) / (w0 / d0 + w1 / d1)
        return m

    def __call__(self, x):
        t = self.t
        if x <= t[0] or x >= t[-1]:
            out = tuple(c[0 if x <= t[0] else -1] for c in self.channels)
        else:
            i = bisect_right(t, x) - 1
            h = t[i + 1] - t[i]
            s = (x - t[i]) / h
            blend = s * s * (3 - 2 * s)
            d0, d1 = h * s * (1 - s) ** 2, h * s * s * (s - 1)
            out = tuple(v[i] + (v[i + 1] - v[i]) * blend + m[i] * d0 + m[i + 1] * d1
                        for v, m in zip(self.channels, self.slopes))
        return out[0] if self.scalar else out
