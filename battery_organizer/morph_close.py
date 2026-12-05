"""Morphological closing (dilate then erode) for planar sketches.

Closing joins components whose gap is narrow enough and rounds concave corners,
while leaving larger holes alone.  It is the "inflate and deflate" alternative
to drawing explicit bridges: the connection is smooth and grows out of the
geometry instead of being a thin capsule.

The closing radius is not simply half the gap.  Two circular boundaries of
radius ``R`` whose closest points are ``g`` apart only survive erosion when the
structuring element is at least

    r = g / 2 + g ** 2 / (8 * R)

so ``gap / 2`` underestimates the radius, especially for small components.

The module is self-contained (build123d only) and can be moved into a larger
library as is.
"""

from typing import cast

from build123d import Sketch, offset


def morphological_closing(shape: Sketch, radius: float) -> Sketch:
    """Close ``shape`` with a disk structuring element of the given radius.

    ``offset`` does not fuse overlapping results itself, so the dilated faces
    are unioned explicitly before eroding; without that the two offsets simply
    cancel out and nothing gets connected.
    """
    if radius <= 0:
        return shape
    dilated = cast(Sketch, offset(shape, radius))
    dilated = cast(Sketch, Sketch() + list(dilated.faces()))
    return cast(Sketch, offset(dilated, -radius))


def component_gaps(shape: Sketch) -> list[float]:
    """All pairwise boundary distances between the components of ``shape``."""
    faces = list(shape.faces())
    return [
        faces[i].distance_to(faces[j])
        for i in range(len(faces))
        for j in range(i + 1, len(faces))
    ]


def bottleneck_gap(shape: Sketch) -> float:
    """Largest edge of the minimum spanning tree between the components.

    This is the widest gap that must be bridged to make the sketch connected.
    """
    faces = list(shape.faces())
    count = len(faces)
    if count < 2:
        return 0.0

    edges = sorted(
        (faces[i].distance_to(faces[j]), i, j)
        for i in range(count)
        for j in range(i + 1, count)
    )
    parent = list(range(count))

    def find(node: int) -> int:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    components = count
    bottleneck = 0.0
    for gap, i, j in edges:
        root_i, root_j = find(i), find(j)
        if root_i == root_j:
            continue
        parent[root_i] = root_j
        components -= 1
        bottleneck = gap
        if components == 1:
            break
    return bottleneck


def disk_closing_radius(
    gap: float, component_radius: float, margin: float = 1.05
) -> float:
    """Closing radius that leaves a real neck between two round boundaries.

    Args:
        gap: distance between the closest points of the two components.
        component_radius: local radius of curvature at those points.
        margin: safety factor, so the neck is not a tangent point.
    """
    if gap <= 0:
        return 0.0
    if component_radius <= 0:
        raise ValueError(f"component_radius must be positive, got {component_radius}")
    return margin * (gap / 2 + gap * gap / (8 * component_radius))


def connect_by_closing(
    shape: Sketch,
    radius: float | None = None,
    *,
    component_radius: float | None = None,
    max_gap: float | None = None,
    margin: float = 1.05,
) -> Sketch:
    """Close the components of ``shape`` into one smooth outline.

    Args:
        shape: a planar sketch, possibly with several disjoint faces.
        radius: explicit structuring element radius.  When omitted it is
            derived from the widest gap that closing has to bridge.
        component_radius: local curvature radius of the component boundaries,
            needed when ``radius`` is omitted (for grown cells this is
            ``cell_radius + wall_thickness``).
        max_gap: optional cap on the gap that closing may bridge; wider gaps
            are left disconnected.
        margin: safety factor forwarded to :func:`disk_closing_radius`.

    Returns:
        The closed sketch, or ``shape`` when it was already connected.
    """
    if len(shape.faces()) <= 1:
        return shape

    if radius is None:
        if component_radius is None:
            raise ValueError("Provide either radius or component_radius")
        gap = bottleneck_gap(shape)
        if max_gap is not None:
            gap = min(gap, max_gap)
        radius = disk_closing_radius(gap, component_radius, margin)

    return morphological_closing(shape, radius)
