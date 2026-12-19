"""Swept external threads for build123d.

The core primitive is ``thread_cutter``: a closed groove profile swept along a
helix and trimmed to the thread length.  Subtract it from a blank (a cylinder
or a larger body) to cut a thread.  ``external_thread`` is a convenience that
does the blank subtraction for a standalone rod.

This is the same approach as FreeCAD's Fasteners workbench, and it is much more
robust than sweeping a positive thread rib and fusing it with a core:

* the cutter is a groove, not a raised rib, and its outer edge lies outside the
  blank, so the cut opens cleanly at the surface;
* the helix is rotated 180 degrees so its seam does not coincide with the seam
  of the cylinder being cut.  Without that, OCC often returns an empty boolean
  result even though both solids are valid;
* a small flat is left at the crest so consecutive cutter turns do not touch.

The module covers straight (cylindrical) external threads with a constant
profile.  Tapered threads, threads fading to zero, and internal threads need a
different cutter/blank and are intentionally not handled here:

* tapered thread: sweep the same cutter along a conical helix (a ``Spline``
  through ``(R(z) cos t, R(z) sin t, z)``) and use a conical blank;
* fading thread / pointed screw: use a multi-section loft with a profile that
  scales along the path, or the additive approach;
* internal thread: subtract a male-thread-shaped cutter from a nut blank.

The generated groove is a sharp V.  Standard ISO/Whitworth threads use a
truncated profile (flat crest, rounded root), which is not implemented here;
for deep standard threads the sharp V may be too deep for OCC's sweep.

Example:
    from swept_thread import ThreadSpec, external_thread

    thread = external_thread(
        ThreadSpec(diameter=23.8, length=4.75, pitch=1.25, half_angle=60.0)
    )
"""

from dataclasses import dataclass
from math import radians, tan
from typing import Literal

from build123d import (
    Align,
    Cylinder,
    Helix,
    Keep,
    Part,
    Plane,
    Polygon,
    Pos,
    Rot,
    Transition,
    Vector,
    split,
    sweep,
)


@dataclass(frozen=True)
class ThreadSpec:
    """Dimensions of one straight external thread.

    Args:
        diameter: nominal diameter before the threads-scad tolerance
            correction.  The actual blank/crest diameter is
            ``diameter + 0.25 * tolerance``.  For a generic thread set
            ``tolerance=0`` and put the actual crest diameter here.
        length: thread length along Z.
        pitch: axial distance of one revolution.
        half_angle: half-angle of the V profile in degrees; the included angle
            is ``2 * half_angle``.  A standard 60 degree metric thread has
            ``half_angle=30``; a standard 55 degree Whitworth thread has
            ``half_angle=27.5``.  The generated groove is a sharp V, so a deep
            standard profile may be too much for OCC's sweep; this module does
            not implement the truncated (flat crest, rounded root) form.
        tolerance: threads-scad plastic-shrinkage allowance.  The blank radius
            is ``(diameter + 0.25 * tolerance) / 2``.
    """

    diameter: float
    length: float
    pitch: float
    half_angle: float
    tolerance: float = 0.4


def thread_root_radius(spec: ThreadSpec) -> float:
    """Radius at the bottom of the sharp-V thread profile."""

    return (spec.diameter - spec.pitch / tan(radians(spec.half_angle))) / 2


def thread_cutter(
    spec: ThreadSpec,
    *,
    length: float | None = None,
    crest_flat: float = 0.1,
    margin: float = 0.3,
    hand: Literal["right", "left"] = "right",
) -> Part:
    """Swept helical groove cutter (a negative thread), trimmed to length.

    Subtract this from a blank whose radius is the thread crest radius.  The
    cutter itself extends ``margin`` outside the crest, so the cut opens
    cleanly at the surface.

    Args:
        spec: thread dimensions.
        length: optional override of ``spec.length``.
        crest_flat: axial width of the flat left at the crest.
        margin: how far the cutter extends outside the blank.
        hand: "right" or "left" hand.

    Returns:
        A single solid groove cutter spanning ``z = 0 .. length``.
    """

    length = spec.length if length is None else length
    pitch = spec.pitch
    outer_radius = (spec.diameter + 0.25 * spec.tolerance) / 2
    root_radius = thread_root_radius(spec)
    thread_depth = outer_radius - root_radius
    half_width = (pitch - crest_flat) / 2

    # Profile in the radial/axial plane, relative to the helix radius.  The
    # first coordinate is radial, the second is axial.
    profile_points = [
        (margin, -half_width),
        (0, -half_width),
        (-thread_depth, 0),
        (0, half_width),
        (margin, half_width),
    ]

    helix = Pos(0, 0, -pitch) * Helix(
        pitch=pitch,
        height=length + 2 * pitch,
        radius=outer_radius,
        lefthand=hand == "left",
    )
    # Avoid the cylinder seam coinciding with the helix seam; see the module
    # docstring.  This is the same trick as in FreeCAD's Fasteners workbench.
    helix = Rot(0, 0, 180) * helix

    start = helix @ 0
    tangent = (helix % 0).normalized()
    radial = Vector(start.X, start.Y, 0).normalized()
    plane = Plane(origin=start, x_dir=radial, z_dir=tangent)
    profile = plane * Polygon(*profile_points, align=None)

    cutter = sweep(
        profile,
        path=helix,
        is_frenet=True,
        transition=Transition.RIGHT,
    )
    # The sweep is built one pitch beyond both ends so its start and end are
    # clean.  Split it to the requested axial range: when the cutter is
    # subtracted from a larger body it must not reach into the hex or into the
    # neighbouring thread section.
    first = split(
        cutter.solids()[0],
        bisect_by=Plane.XY,
        keep=Keep.TOP,
    )
    return split(
        first.solids()[0],
        bisect_by=Plane.XY.offset(length),
        keep=Keep.BOTTOM,
    )


def external_thread(
    spec: ThreadSpec,
    *,
    length: float | None = None,
    z_offset: float = 0.0,
    crest_flat: float = 0.1,
    margin: float = 0.3,
    hand: Literal["right", "left"] = "right",
) -> Part:
    """Build a standalone threaded rod (a blank minus :func:`thread_cutter`).

    This is a convenience wrapper around :func:`thread_cutter` for cases where
    the thread is not part of a larger body.

    Args:
        spec: thread dimensions.
        length: optional override of ``spec.length``.
        z_offset: position of the thread start along Z.
        crest_flat: axial width of the flat at the crest.
        margin: how far the cutter extends outside the blank.
        hand: "right" or "left" hand.

    Returns:
        A single solid threaded rod, oriented along +Z.
    """

    length = spec.length if length is None else length
    outer_radius = (spec.diameter + 0.25 * spec.tolerance) / 2
    cutter = thread_cutter(
        spec,
        length=length,
        crest_flat=crest_flat,
        margin=margin,
        hand=hand,
    )
    blank = Cylinder(
        outer_radius,
        length,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    return Part(Pos(0, 0, z_offset) * (blank - cutter))
