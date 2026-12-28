# SPDX-License-Identifier: BSD-3-Clause
# Copyright (c) 2025 Sun Devil Rocketry, 2026 Bjorn Bengtsson
"""Render quality tiers, one per stage of BLENDER_FILM_WORKFLOW.md. Plain Python, no Blender needed."""
from typing import NamedTuple, Optional


class Tier(NamedTuple):
    width: int
    height: int
    samples: int
    clay: bool
    about: str
    engine: str = "cycles"
    fps: Optional[int] = None       # None: the film's own rate


TIERS = {
    "storyboard": Tier(960, 540, 25, False, "Storyboard and look test"),
    "still": Tier(1920, 1080, 64, False, "Polished stills"),
    "motion": Tier(640, 360, 12, False, "Rough film: check speed and camera moves", "eevee", 12),
    "final": Tier(1920, 1080, 192, False, "Finished frames"),
    "grey": Tier(480, 270, 8, True, "Optional clay preview: framing only"),
}
