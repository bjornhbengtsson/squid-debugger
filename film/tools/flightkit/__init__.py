# SPDX-License-Identifier: GPL-3.0-or-later AND BSD-3-Clause
"""Flightkit: scripted shots, exploded assemblies and attitude playback.

curves, attitude and tiers are plain Python and import without Blender.
scene, explode, playback, film and ui need bpy, so they load on demand.

Parts are generalised from the Mahony-Attitude-Filter-Maiden-Flight film
scripts (BSD-3-Clause, see LICENSES/). The rest is GPL-3.0-or-later.
"""


def register():
    from . import ui
    ui.register()


def unregister():
    from . import ui
    ui.unregister()
