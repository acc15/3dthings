"""Cell-centre layouts for the battery organizer."""

import math

from build123d import Pos

# Axial neighbour steps. Walking each step `ring` times traces one hex ring.
RING_STEPS = ((0, -1), (-1, 0), (-1, 1), (0, 1), (1, 0), (1, -1))


def lattice_slots(count: int, pitch: float, angle: float = 60.0) -> list[Pos]:
    """Centers of the first `count` lattice slots, filled ring by ring.

    A lattice point is q*A + r*B with A=(pitch, 0) and
    B=pitch*(cos(angle), sin(angle)). RING_STEPS are the six axial neighbour
    steps of the triangular lattice; the inner loop walks one ring in axial
    coordinates. angle=60 gives the usual centered hexagonal patch; other
    angles only shear the same combinatorial patch.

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
        for dq, dr in RING_STEPS:
            for _ in range(ring):
                q += dq
                r += dr
                slots.append(Pos(q * ax + r * bx, q * ay + r * by))
                if len(slots) == count:
                    return slots
        ring += 1
    return slots


def lattice_count(rings: int) -> int:
    """Slots in a full lattice patch of `rings` rings (center is ring 0)."""
    return 3 * rings * (rings + 1) + 1
