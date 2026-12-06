"""M24 / M20 adapter: water heater on one side, shower head on the other.

Port of ``m24m20_converter.scad`` to build123d with two thread backends:

* ``THREAD_BACKEND = "bd_warehouse"`` (default): standard ISO M24x1.25-ish
  large thread via ``IsoThread`` and standard BSPP G1/2 small thread via
  ``BSPPThread``.  The truncated thread ribs are fused to a solid revolved
  body blank and a solid hex collar; the stepped bore is subtracted last.
* ``THREAD_BACKEND = "scad"``: exact sharp-V port of the SCAD via
  ``swept_thread.thread_cutter``; the groove cutters are subtracted from the
  same body-blank/hex assembly, then the bore is subtracted last.

Other geometry:

* hexagonal grip ring: 5 mm high, across-corners 20 mm + 2 mm rounded offset;
* stepped bore 19 mm -> 15 mm.

The large ISO thread is 23.8 mm over the crest (0.2 mm below nominal for print
clearance); the small BSPP thread is standard G1/2 (20.955 mm nominal).  The
free thread ends get a conical lead-in, and the ends at the hex shoulder get a
conical relief.  These are cut with revolved cones because bd_warehouse 0.4.0's
own fade/chamfer end finishes are broken on BSPP threads (IndexError or a
shifted first turn).

Note on the SCAD fallback: ``threads-scad`` treats ``tooth_angle`` as a
half-angle, so the SCAD's 60/55 are actually 120/110 degree included profiles
and are shallower than standard.  ``swept_thread.ThreadSpec`` calls the same
value ``half_angle`` and reproduces that geometry exactly.  The bd_warehouse
backend uses real truncated 60/55 degree thread forms instead.
"""

from pathlib import Path

from bd_warehouse.thread import BSPPThread, IsoThread
from build123d import *
from ocp_vscode import show
from swept_thread import ThreadSpec, thread_cutter

# "bd_warehouse" = standard truncated ISO/BSPP profiles (default);
# "scad" = exact sharp-V port of the original SCAD.
THREAD_BACKEND = "bd_warehouse"

BIG_THREAD_LENGTH = 4.75
SMALL_THREAD_LENGTH = 7.0

# SCAD fallback values.  threads-scad's tooth_angle is a half-angle, so 60/55
# here mean 120/110 degree included profiles.
BIG_THREAD = ThreadSpec(
    diameter=23.8,
    length=BIG_THREAD_LENGTH,
    pitch=1.25,
    half_angle=60.0,
)
SMALL_THREAD = ThreadSpec(
    diameter=20.0,
    length=SMALL_THREAD_LENGTH,
    pitch=1.814,
    half_angle=55.0,
)

# bd_warehouse backend dimensions.
BIG_ISO_DIAMETER = 23.8
BIG_ISO_PITCH = 1.25
SMALL_BSPP_SIZE = "G1/2"

NUT_HEIGHT = 5.0
NUT_ACROSS_CORNERS = 20.0
NUT_CORNER_OFFSET = 2.0

# Radial clearance between the revolved core blank and the bd_warehouse rib
# roots.  It turns the union into a volume overlap instead of a tangent contact.
CORE_CLEARANCE = 0.02

# bd_warehouse 0.4.0 has broken end finishes on BSPP threads: a start chamfer
# raises IndexError, and a start fade shifts the first turn.  The threads
# therefore use square ends, and these revolved cones provide the lead-in at
# the free ends and the relief at the hex shoulder.
LEAD_IN_LENGTH = 0.8
SHOULDER_RELIEF_LENGTH = 0.4
# Keep the lead-in/relief cones slightly away from the exact root and crest
# surfaces.  A cone tangent to the crest, or a zero-thickness sliver at the
# root, creates unmeshable faces in OCC's STL writer.
END_ROOT_CLEARANCE = 0.05
END_CREST_UNDERCUT = 0.1

BORE_DIAMETER_LARGE = 19.0
BORE_DIAMETER_SMALL = 15.0


def hex_collar(
    height: float = NUT_HEIGHT,
    across_corners: float = NUT_ACROSS_CORNERS,
    corner_offset: float = NUT_CORNER_OFFSET,
) -> Part:
    """Hexagonal grip ring with rounded corners, as in the SCAD.

    ``RegularPolygon`` puts a vertex at 0 degrees, matching OpenSCAD's
    ``circle(d=20, $fn=6)``; ``Kind.ARC`` reproduces ``offset(2)``.
    """

    profile = Sketch(
        offset(
            RegularPolygon(across_corners / 2, 6),
            corner_offset,
            kind=Kind.ARC,
        )
    )
    return extrude(profile, height)


def stepped_bore(total_height: float) -> Part:
    """Water passage as one revolved profile (19 mm -> 15 mm)."""

    taper_height = BORE_DIAMETER_LARGE - BORE_DIAMETER_SMALL
    profile = (
        Plane.XZ
        * Polygon(
            (0, -1),
            (BORE_DIAMETER_LARGE / 2, -1),
            (BORE_DIAMETER_LARGE / 2, 1),
            (BORE_DIAMETER_SMALL / 2, 1 + taper_height),
            (BORE_DIAMETER_SMALL / 2, total_height + 1),
            (0, total_height + 1),
            align=None,
        )
    ).faces()[0]
    return revolve(profile, Axis.Z)


def body_blank(big_radius: float, small_radius: float) -> Part:
    """Solid revolved core blank for the adapter body.

    The caller passes the blank radius for each threaded section: the thread
    root for additive bd_warehouse ribs, or the crest for subtractive groove
    cutters.  The middle section uses the small-thread blank radius; the hex
    collar sits on top of it.  The stepped bore is subtracted later, after the
    hex and threads are fused, so the solid hex does not block the water
    passage.
    """

    total_height = BIG_THREAD_LENGTH + NUT_HEIGHT + SMALL_THREAD_LENGTH

    profile = (
        Plane.XZ
        * Polygon(
            (0, 0),
            (big_radius, 0),
            (big_radius, BIG_THREAD_LENGTH),
            (small_radius, BIG_THREAD_LENGTH),
            (small_radius, total_height),
            (0, total_height),
            align=None,
        )
    ).faces()[0]
    return revolve(profile, Axis.Z)


def _end_cone(
    inner_start: float,
    inner_end: float,
    z_start: float,
    z_end: float,
    outer_radius: float,
) -> Part:
    """Revolved conical cutter for a thread lead-in or shoulder relief.

    At ``z_start`` the cutter's inner radius is ``inner_start``; at ``z_end``
    it is ``inner_end``.  Subtracting it removes everything outside the cone,
    so the thread crest is tapered off over the interval.
    """

    profile = (
        Plane.XZ
        * Polygon(
            (inner_start, z_start),
            (inner_end, z_end),
            (outer_radius, z_end),
            (outer_radius, z_start),
            align=None,
        )
    ).faces()[0]
    return revolve(profile, Axis.Z)


def converter_scad(
    big: ThreadSpec = BIG_THREAD,
    small: ThreadSpec = SMALL_THREAD,
) -> Part:
    """Build the adapter with the exact sharp-V SCAD thread profile."""

    total_height = big.length + small.length + NUT_HEIGHT
    outer_big = (big.diameter + 0.25 * big.tolerance) / 2
    outer_small = (small.diameter + 0.25 * small.tolerance) / 2

    body = (
        body_blank(outer_big, outer_small)
        + Pos(0, 0, big.length) * hex_collar()
        - thread_cutter(big)
        - Pos(0, 0, big.length + NUT_HEIGHT) * thread_cutter(small)
    )
    return Part(body - stepped_bore(total_height))


def converter_bd_warehouse() -> Part:
    """Build the adapter with standard bd_warehouse ISO/BSPP threads."""

    # bd_warehouse's own fade/chamfer end finishes are buggy on BSPP threads
    # (IndexError for a start chamfer, a shifted first turn for a start fade),
    # so use square ends and cut the lead-ins/reliefs with revolved cones.
    big_thread = IsoThread(
        BIG_ISO_DIAMETER,
        BIG_ISO_PITCH,
        BIG_THREAD_LENGTH,
        end_finishes=("square", "square"),
    )
    small_thread = BSPPThread(
        SMALL_BSPP_SIZE,
        SMALL_THREAD_LENGTH,
        end_finishes=("square", "square"),
    )
    total_height = BIG_THREAD_LENGTH + NUT_HEIGHT + SMALL_THREAD_LENGTH

    blank = body_blank(
        big_thread.min_radius + CORE_CLEARANCE,
        small_thread.root_radius + CORE_CLEARANCE,
    )
    body = (
        blank
        + big_thread
        + Pos(0, 0, BIG_THREAD_LENGTH) * hex_collar()
        + Pos(0, 0, BIG_THREAD_LENGTH + NUT_HEIGHT) * small_thread
    )

    big_root = big_thread.min_radius
    small_root = small_thread.root_radius
    big_crest = big_thread.apex_radius
    small_crest = small_thread.apex_radius
    outer_big = big_crest + 0.5
    outer_small = small_crest + 0.5
    small_z = BIG_THREAD_LENGTH + NUT_HEIGHT
    small_top = small_z + SMALL_THREAD_LENGTH

    return Part(
        body
        - stepped_bore(total_height)
        # Free water-heater end and the big-thread relief at the hex.
        - _end_cone(
            big_root + END_ROOT_CLEARANCE,
            big_crest - END_CREST_UNDERCUT,
            0,
            LEAD_IN_LENGTH,
            outer_big,
        )
        - _end_cone(
            big_crest - END_CREST_UNDERCUT,
            big_root + END_ROOT_CLEARANCE,
            BIG_THREAD_LENGTH - SHOULDER_RELIEF_LENGTH,
            BIG_THREAD_LENGTH,
            outer_big,
        )
        # Small-thread relief at the hex and the free shower-head lead-in.
        - _end_cone(
            small_root + END_ROOT_CLEARANCE,
            small_crest - END_CREST_UNDERCUT,
            small_z,
            small_z + SHOULDER_RELIEF_LENGTH,
            outer_small,
        )
        - _end_cone(
            small_crest - END_CREST_UNDERCUT,
            small_root + END_ROOT_CLEARANCE,
            small_top - LEAD_IN_LENGTH,
            small_top,
            outer_small,
        )
    )


def converter(backend: str = THREAD_BACKEND) -> Part:
    """Build the complete adapter with the selected thread backend."""

    if backend == "bd_warehouse":
        return converter_bd_warehouse()
    if backend == "scad":
        return converter_scad()
    raise ValueError(f"unknown thread backend: {backend!r}")


if __name__ == "__main__":
    part = converter()
    print(
        f"backend: {THREAD_BACKEND}, "
        f"volume: {part.volume:.2f} mm^3, "
        f"size: {part.bounding_box().size}, "
        f"faces: {len(part.faces())}, "
        f"solids: {len(part.solids())}, valid: {part.is_valid}"
    )

    build = Path("build")
    build.mkdir(parents=True, exist_ok=True)
    export_stl(
        part,
        build / "m24m20_converter.stl",
        tolerance=0.05,
        angular_tolerance=0.4,
    )
    export_step(part, build / "m24m20_converter.step")

    # Keep the exact-SCAD fallback next to the default build for comparison.
    if THREAD_BACKEND == "bd_warehouse":
        scad = converter("scad")
        export_stl(
            scad,
            build / "m24m20_converter_scad.stl",
            tolerance=0.05,
            angular_tolerance=0.4,
        )
        export_step(scad, build / "m24m20_converter_scad.step")

    show(part)
