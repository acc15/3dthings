"""Cell-centre layouts for the battery organizer."""

import math

from build123d import Pos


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
