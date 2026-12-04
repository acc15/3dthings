"""Battery organizer — hex tray, algebra-mode build123d."""

from __future__ import annotations

import math
from collections.abc import Iterable

from build123d import *
from ocp_vscode import *

# Nominal diameters. The model expects the working diameter:
# measured max + clearance (for example +0.2).
BATTERIES = {
    "AAA": 10.5,
    "AA": 14.5,
    "C": 26.2,
    "D": 34.2,
    "18650": 18.4,
    "21700": 21.2,
    "26650": 26.5,
}


def lattice_slots(count: int, pitch: float, angle: float = 60.0) -> list[Pos]:
    """Centers of the first `count` lattice slots, filled ring by ring.

    The lattice basis is (pitch, 0) and pitch * (cos(angle), sin(angle)).
    angle=60 gives a centered hexagonal patch.

    Args:
        count: number of slots, starting at the center and filling rings.
        pitch: distance between adjacent lattice points.
        angle: angle between the basis vectors, in degrees.
    """
    if count <= 0:
        return []

    a = math.radians(angle)
    ax, ay = pitch, 0.0
    bx, by = pitch * math.cos(a), pitch * math.sin(a)

    slots = [Pos(0, 0)]
    ring = 1
    while len(slots) < count:
        q, r = ring, 0
        for dq, dr in ((0, -1), (-1, 0), (-1, 1), (0, 1), (1, 0), (1, -1)):
            for _ in range(ring):
                q += dq
                r += dr
                slots.append(Pos(q * ax + r * bx, q * ay + r * by))
                if len(slots) == count:
                    return slots
        ring += 1
    return slots


def lattice_rings(rings: int) -> int:
    """Centers of a full lattice patch of `rings` rings (center is ring 0)."""
    return 3 * rings * (rings + 1) + 1


def battery_organizer(
    d: float,
    locations: Iterable[Location],
    *,
    collar_h: float | None = None,
    floor_t: float = 0.6,
    wall_t: float = 0.8,
    seat_w: float | None = None,
) -> Part:
    """Round-cell organizer: thin floor and a wall around the cell cluster.

    Args:
        d: working cell diameter: measured max + clearance.
        locations: cell centers, e.g. HexLocations(...), GridLocations(...) or a list.
        collar_h: wall height; default clamp(0.45*d, 5, 10).
        floor_t: floor thickness.
        wall_t: outer wall thickness.
        seat_w: radial width of the floor ring under each cell; default wall_t.
    """
    r = d / 2
    h = collar_h if collar_h is not None else min(max(0.45 * d, 5.0), 10.0)
    sw = min(seat_w if seat_w is not None else wall_t, 0.9 * r)

    locs = list(locations)

    outer = Sketch(Sketch() + [loc * Circle(r + wall_t) for loc in locs])
    inner = offset(outer, -wall_t)

    show(outer, inner)

    floor_profile = outer - [loc * Circle(r - sw) for loc in locs]
    floor = extrude(Sketch(floor_profile), floor_t)
    wall = extrude(Sketch(outer - inner), h)

    return Part(floor + wall)


def battery_organizer_web(
    d: float,
    locations: Iterable[Location],
    *,
    collar_h: float | None = None,
    floor_t: float = 0.6,
    wall_t: float = 0.8,
    web: float | None = None,
    seat_w: float | None = None,
) -> Part:
    """Organizer with solid internal pads, rounded by `web`, no internal holes.

    Args:
        d: working cell diameter: measured max + clearance.
        locations: cell centers.
        collar_h: wall height; default clamp(0.45*d, 5, 10).
        floor_t: floor thickness.
        wall_t: outer wall thickness.
        web: pad rounding radius; default min(0.2, 0.2*gap).
        seat_w: radial width of the floor ring; default wall_t.
    """
    r = d / 2
    h = collar_h if collar_h is not None else min(max(0.45 * d, 5.0), 10.0)
    sw = min(seat_w if seat_w is not None else wall_t, 0.9 * r)

    locs = list(locations)

    a_base = Sketch(Sketch() + [loc * Circle(r) for loc in locs])
    a_outline = Sketch(Sketch() + offset(a_base, wall_t))

    outer_face = make_face(a_outline.faces()[0].outer_wire())
    outer_wall = outer_face - offset(outer_face, -wall_t)
    pads = (a_outline - a_base) - outer_wall

    gap_r = d / math.sqrt(3) - r
    w = min(web if web is not None else min(0.2, 0.2 * gap_r), 0.8 * gap_r)

    pad_faces = []
    for face in pads.faces():
        pad = make_face(face.outer_wire())
        if w > 0:
            opened = None
            try:
                opened = offset(offset(pad, -w), w)
            except ValueError, RuntimeError, AssertionError:
                opened = None
            if opened is not None and opened.is_valid and opened.area > 1e-9:
                pad = opened
        pad_faces.append(pad)

    floor = extrude(Sketch(outer_face - [loc * Circle(r - sw) for loc in locs]), floor_t)
    part = floor + extrude(Sketch(outer_wall), h)
    for pad in pad_faces:
        part += extrude(Sketch(pad), h)

    return Part(part.solids())


def battery_organizer_sharp(
    d: float,
    locations: Iterable[Location],
    *,
    collar_h: float | None = None,
    floor_t: float = 0.6,
    wall_t: float = 0.8,
    seat_w: float | None = None,
    inner_r: float | None = None,
) -> Part:
    """Round-cell organizer: thin floor and a wall around the cell cluster.

    Args:
        d: working cell diameter: measured max + clearance.
        locations: cell centers, e.g. HexLocations(...), GridLocations(...) or a list.
        collar_h: wall height; default clamp(0.45*d, 5, 10).
        floor_t: floor thickness.
        wall_t: outer wall thickness.
        seat_w: radial width of the floor ring under each cell; default wall_t.
    """
    r = d / 2
    h = collar_h if collar_h is not None else min(max(0.45 * d, 5.0), 10.0)
    sw = min(seat_w if seat_w is not None else wall_t, 0.9 * r)
    gap_r = d / math.sqrt(3) - r
    w = min(inner_r if inner_r is not None else min(0.2, 0.2 * gap_r), 0.8 * gap_r)

    locs = list(locations)

    cells = Sketch(Sketch() + [loc * Circle(r) for loc in locs])
    outline = Sketch(Sketch() + offset(cells, wall_t))

    wall_face = (outline - offset(outline, -wall_t)).faces()[0]

    internal_faces = fillet(Sketch(
        make_face(f.outer_wire()) for f in (outline - cells).faces()[1:]
    ).vertices(), w)

    floor = extrude(Sketch(outline - [loc * Circle(r - sw) for loc in locs]), floor_t)
    wall = extrude(Sketch(wall_face + internal_faces), h)

    return Part(floor + wall)


if __name__ == "__main__":
    d = BATTERIES["AAA"] + 0.2
    # locs = HexLocations(
    #     radius=d / 2,
    #     x_count=3,
    #     y_count=3,
    #     major_radius=False,
    #     align=(Align.MIN, Align.MIN),
    # )
    locs = lattice_slots(lattice_rings(2), d)
    # locs = GridLocations(d, d, 3, 3)
    show(battery_organizer_sharp(d, locs, wall_t=0.8, inner_r=0.1))
