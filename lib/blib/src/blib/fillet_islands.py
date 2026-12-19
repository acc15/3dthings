"""2D fillet helpers for the gap islands between cells.

An island is a face of ``outline - cells``: either an annular band with the
cavity still open, or a filled plug once the cavity is too small for the
requested radius.  These helpers round the island walls and pick the radius
the OpenCascade 2D fillet solver can actually handle.
"""

from collections.abc import Iterable
from contextlib import suppress

from build123d import Face, make_face


def _try_fillet(face: Face, radius: float) -> Face | None:
    """Single 2D fillet attempt; ``None`` when the kernel rejects the radius."""
    filleted: Face | None = None
    with suppress(Exception):
        filleted = face.fillet_2d(radius, face.vertices())
    return filleted if filleted is not None and filleted.is_valid else None


def max_fillet_2d(face: Face, tolerance: float = 1e-4) -> float:
    """Largest radius for which ``face.fillet_2d`` still builds a valid face.

    The search uses the same vertex set as the real operation: a single corner
    tolerates a much larger radius than the whole contour.
    """
    high = face.bounding_box().diagonal
    low = 0.0

    def fits(radius: float) -> bool:
        return _try_fillet(face, radius) is not None

    if fits(high):
        return high
    for _ in range(60):
        middle = (low + high) / 2
        if fits(middle):
            low = middle
        else:
            high = middle
        if high - low <= tolerance:
            break
    return low


def fillet_island(face: Face, radius: float) -> Face:
    """Fillet the walls of one gap island.

    The cavity is kept whenever the radius can be applied to the whole face.
    It is filled only when the radius truly does not fit the cavity.  A
    full-circle boundary is a wall ring around an isolated cell, not a gap, so
    it is kept untouched.
    """
    if len(face.outer_wire().vertices()) < 3:
        return face

    filleted = _try_fillet(face, radius)
    if filleted is not None:
        return filleted

    # Filling only makes sense for a single cavity; never punch extra holes in
    # a multi-hole face just because its fillet failed.
    if len(face.inner_wires()) > 1:
        return face

    filled = make_face(face.outer_wire()).faces()[0]
    filleted = _try_fillet(filled, radius)
    if filleted is not None:
        return filleted

    limit = max_fillet_2d(filled)
    if limit <= 1e-9:
        return filled
    if radius > limit:
        # The requested radius does not fit; use the largest one that does.
        return _try_fillet(filled, 0.99 * limit) or filled
    return filled


def fillet_islands(faces: Iterable[Face], radius: float) -> list[Face]:
    """Fillet every gap island in ``faces``; see :func:`fillet_island`."""
    return [fillet_island(face, radius) for face in faces]
