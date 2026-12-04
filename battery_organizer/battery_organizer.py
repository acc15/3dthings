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
    web: float = 0.8,
    seat_w: float | None = None,
) -> Part:

    r = d / 2
    h = collar_h if collar_h is not None else min(max(0.45 * d, 5.0), 10.0)
    sw = min(seat_w if seat_w is not None else web, 0.9 * r)

    locs = list(locations)

    cells = Sketch(Sketch() + [loc * Circle(r + web) for loc in locs])
    inner = offset(cells, -web)
    outer_face = make_face(cells.faces()[0].outer_wire())
    outer_band = offset(outer_face, wall_t - web) - offset(outer_face, -web)

    floor_shape = cells + outer_band
    floor = extrude(Sketch(floor_shape - [loc * Circle(r - sw) for loc in locs]), floor_t)
    internal = extrude(Sketch(cells - inner), h)
    outer = extrude(Sketch(outer_band), h)
    return Part(floor + internal + outer)

def battery_organizer_sharp(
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

    a_base = Sketch(Sketch() + [loc * Circle(r) for loc in locs])

    a_outline = Sketch(Sketch() + offset(a_base, wall_t))
    a_floor = Sketch(a_outline - [loc * Circle(r - sw) for loc in locs])
    
    internal_faces = (a_outline - a_base).faces()[1:]

    # ll = offset(Sketch(internal_faces), wall_t)

    # f_wall = Sketch(fillet(a_wall.vertices(), 0.25))

    inner_face = make_face((a_outline - offset(a_outline, -wall_t)).faces()[0].inner_wires())
    

    show(inner_face, internal_faces[0], offset(offset(internal_faces[0], wall_t), -wall_t, kind=Kind.INTERSECTION))

    floor = extrude(a_floor, floor_t)
    wall = extrude(Sketch(a_outline - a_base), h)

    return Part(floor + wall)


if __name__ == "__main__":
    d = BATTERIES["18650"] + 0.2
    # locs = HexLocations(
    #     radius=d / 2,
    #     x_count=3,
    #     y_count=3,
    #     major_radius=False,
    #     align=(Align.MIN, Align.MIN),
    # )
    locs = lattice_slots(lattice_rings(3), d)
    # locs = GridLocations(d, d, 3, 3)
    show(battery_organizer_web(d, locs, wall_t = 1.2))
