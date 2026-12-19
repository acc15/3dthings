"""Filament dust cleaner: body with male thread and screw-on cap.

Port of ``dust_cleaner.scad`` to build123d (algebra mode).  The revolved wall
profile is identical to the SCAD.  The thread keeps the SCAD's 90 degree
included tooth (45 degree flanks) instead of the ISO 60 degree form hard-coded
in ``IsoThread``: the steeper flanks print without sagging.
"""

from pathlib import Path

from bd_warehouse.thread import Thread
from build123d import *
from ocp_vscode import show

PTFE_D = 4.2
PTFE_H = 4
FILAMENT_D = 3

ROUNDING = 2

THREAD_H = 8
THREAD_PITCH = 2
# 90 degree included tooth (45 degree flanks), like the SCAD's tooth_angle=45.
# The small flats keep the sweep out of a zero-width apex, and the radial
# compensation gives the printed pair clearance.
THREAD_DEPTH = 0.85
THREAD_FLAT = 0.1
THREAD_COMPENSATION = 0.1

D = 20
H = 30
T = 2

THREAD_D = D - 2 * T
THREAD_Z = H / 2 - THREAD_H / 2


def make_thread(external: bool) -> Thread:
    """Thread with a 90 degree included tooth.

    ``IsoThread`` hard-codes the ISO 60 degree profile.  The generic ``Thread``
    takes explicit apex/base widths, so a 45 degree flank is just geometry.
    """
    crest = THREAD_D / 2
    tip = crest - THREAD_DEPTH
    return Thread(
        apex_radius=crest if external else tip,
        apex_width=THREAD_FLAT,
        root_radius=tip if external else crest,
        root_width=2 * THREAD_DEPTH + THREAD_FLAT,
        pitch=THREAD_PITCH,
        length=THREAD_H,
        end_finishes=("square", "square"),
        manufacturing_compensation=THREAD_COMPENSATION,
    )


def profile(inner: bool) -> Sketch:
    """Revolved wall cross-section (radius, z) in the XZ plane.

    ``inner=True`` is the body with the external thread: its top rim has a
    chamfered bore.  ``inner=False`` is the cap: a straight bore for the
    internal thread.
    """
    r = (PTFE_D - FILAMENT_D) / 2

    points = [(PTFE_D / 2, 0), (D / 2, 0), (D / 2, THREAD_Z)]
    if inner:
        points += [(D / 2 - 2 * T, THREAD_Z), (D / 2 - T, THREAD_Z - T)]
    else:
        points += [(D / 2 - T, THREAD_Z)]
    points += [
        (D / 2 - T, T),
        (PTFE_D / 2 + T, T),
        (PTFE_D / 2 + T, PTFE_H + T - r),
        (PTFE_D / 2 + T - r, PTFE_H + T),
        (FILAMENT_D / 2, PTFE_H + T),
        (FILAMENT_D / 2, PTFE_H + r),
        (PTFE_D / 2, PTFE_H),
    ]

    # Round only the bottom outer corner, like bl_arc(rounding, [-90, 0]).
    radii = [ROUNDING if p == (D / 2, 0) else 0 for p in points]
    return Plane.XZ * make_face(FilletPolyline(*points, radius=radii, close=True))


def part(inner: bool = True) -> Part:
    """Body with external thread (``inner=True``) or cap (``inner=False``)."""
    body = revolve(profile(inner).faces(), Axis.Z)
    thread = Pos(0, 0, THREAD_Z) * make_thread(external=inner)

    if inner:
        # bd_warehouse's external thread is just the ribs, so add the core it
        # sits on, then open the d=12 bore through the threaded ring.
        core = Pos(0, 0, THREAD_Z) * Cylinder(
            thread.root_radius, THREAD_H, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        bore = Pos(0, 0, THREAD_Z - 1) * Cylinder(
            THREAD_D / 2 - T, THREAD_H + 2, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        return Part([body + core + thread - bore])

    # Threaded socket: d=20 collar, hole at the thread root, then the
    # bd_warehouse thread material fused into the hole wall.
    collar = Pos(0, 0, THREAD_Z) * Cylinder(
        D / 2, THREAD_H, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    hole = Pos(0, 0, THREAD_Z) * Cylinder(
        thread.root_radius, THREAD_H, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    return Part([body + collar - hole + thread])


if __name__ == "__main__":
    inner = False
    name = f"part_{'inner' if inner else 'outer'}"
    p = part(inner)

    build = Path("build")
    build.mkdir(parents=True, exist_ok=True)
    print(
        f"volume {p.volume:.1f} mm^3, "
        f"size {p.bounding_box().size}, "
        f"solids {len(p.solids())}, valid {p.is_valid}"
    )
    # export_stl(p, build / f"{name}.stl", tolerance=0.05, angular_tolerance=0.4)
    export_step(p, build / f"{name}.step")

    show(p)
