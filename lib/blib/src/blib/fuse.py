"""Fusing 2D sketch faces."""

from build123d import Compound, Face, Sketch


def fuse_sketch(compound: Compound) -> Sketch:
    """Fuse faces into one Sketch.

    build123d's offset does not fuse overlapping results; this makes the fuse
    explicit and returns a Sketch again.
    """
    faces = compound.faces()
    return Sketch([Face.fuse(*faces)]) if faces else Sketch()
