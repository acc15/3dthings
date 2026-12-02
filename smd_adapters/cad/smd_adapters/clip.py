"""SMD -> DIP adapter clip.

Port of ``smd_adapter_clip.scad`` to build123d (algebra mode).

``Clip`` is a builder: ``Footprint`` (SOT-23, SOP, ...) resolves the
package-specific dimensions into a ``Config``, and the constructor applies
explicit overrides on top.  The geometry is a 2D cross-section (the "omega"
profile that wraps around the board) extruded along Y, with a rectangular
cut-out for the chip.

Optional features go through ``features=`` and are applied to the stage they
belong to: ``ProfileFeature`` before the extrusion, ``BodyFeature`` after the
chip window is cut out.
"""
import dataclasses
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from build123d import *

from .config import Config
from .features import BodyFeature, Feature, ProfileFeature, Window, merge_features
from .footprints import Footprint


def pin_isolator(x_count: int, y_count: int, pitch: float = 2.54, chamfer = 0.4):

    points: list[Vector] = []
    dim = Vector(x_count, y_count) * pitch

    def edge(pos, dir, count):
        """Contacts along one edge.

        Walks ``count`` pitches from ``origin`` along ``direction``.  Every
        pin contributes a flat run from ``chamfer`` to ``pitch - chamfer``;
        the gap to the next pin is a diagonal back to the edge, offset
        ``chamfer`` inward.  The last pin has no diagonal.
        """
        pos, dir, normal = Vector(pos), Vector(dir), Vector(-dir[1], dir[0])
        for i in range(count):
            points.append(pos + dir * (i * pitch + chamfer))
            points.append(pos + dir * ((i + 1) * pitch - chamfer))
            if i < count - 1:
                points.append(pos + dir * ((i + 1) * pitch) + normal * chamfer)

    edge((0, 0), (1, 0), x_count)  # bottom, left to right
    edge((dim.X, 0), (0, 1), y_count)  # right, bottom to top
    edge((dim.X, dim.Y), (-1, 0), x_count)  # top, right to left
    edge((0, dim.Y), (0, -1), y_count)  # left, top to bottom

    return Polygon(points)

def pin_header(
    x_count: int,
    y_count: int,
    pitch: float = 2.54,
    align: tuple[Align, Align] = (Align.NONE, Align.NONE),
):
    pin_heights = [6.0, 2.5, 3.0]
    pin_width = 0.64

    isolator = extrude(pin_isolator(x_count, y_count, pitch), pin_heights[1]) 
    isolator.color = Color("black")

    pin = Pos(pitch/2,pitch/2,sum(pin_heights[1:])) * Box(pin_width, pin_width, sum(pin_heights), 
        align=(Align.CENTER, Align.CENTER, Align.MAX))
    pin.color = Color("gold")

    pins = ( loc * pin for loc in GridLocations(pitch, pitch, x_count, y_count, (Align.MIN, Align.MIN)) )
    
    header = Compound(label="pin_header", children=[isolator, *pins])
    offset = header.bounding_box().to_align_offset(align)
    return Pos(0, 0, -pin_heights[1]) * Pos(offset) * header


@dataclass(frozen=True, slots=True, init=False)
class Clip:
    """A clip built from a footprint, config overrides and features.

    ``Clip(Sop(8))`` resolves the footprint against the default config.
    ``Clip(Sop(14), thickness=2.2)`` applies overrides on both sides of the
    resolution: before, so inputs such as ``dip_pitch``, ``clip`` and
    ``board`` affect the derived dimensions, and after, so explicit values
    such as ``chip`` or ``name`` always win.

    ``features`` are additive and unique by class: a later feature replaces an
    earlier one of the same class.  They are merged with ``cfg.features`` (the
    footprint's defaults) before resolution, so a user ``Window`` replaces the
    default one.  Profile and body features are picked out by ``isinstance``
    at construction, and the body applies the window first.  The resulting
    ``cfg`` is frozen; the geometry methods read it directly.
    """

    cfg: Config
    profile_features: tuple[ProfileFeature, ...]
    body_features: tuple[BodyFeature, ...]

    def __init__(
        self,
        footprint: Footprint | None = None,
        cfg: Config | None = None,
        features: Sequence[Feature] = (),
        **overrides: Any,
    ) -> None:

        cfg = cfg if cfg is not None else Config()
        if overrides:
            cfg = dataclasses.replace(cfg, **overrides)

        # Features are additive and unique by class.  Merge them before
        # resolving the footprint so a user feature replaces a default one.
        cfg = dataclasses.replace(
            cfg,
            features=merge_features(cfg.features, features),
        )

        if footprint is not None:
            cfg = footprint.resolve(cfg)
            if overrides:
                cfg = dataclasses.replace(cfg, **overrides)

        profile: list[ProfileFeature] = []
        body: list[BodyFeature] = []
        for feature in cfg.features:
            if isinstance(feature, ProfileFeature):
                profile.append(feature)
            elif isinstance(feature, BodyFeature):
                body.append(feature)
            else:
                raise TypeError(f"{type(feature).__name__} is not a clip feature")

        # The window must be cut before contact features are added or removed.
        body.sort(key=lambda feature: not isinstance(feature, Window))

        object.__setattr__(self, "cfg", cfg)
        object.__setattr__(self, "profile_features", tuple(profile))
        object.__setattr__(self, "body_features", tuple(body))

    def cavity(self) -> Polyline:
        """Inner contour of the slot, as an *open* polyline."""
        cfg = self.cfg
        # Right half bottom to top, then its mirror top to bottom: the contour
        # is counter-clockwise, so the material (the offset) is on its right.
        side = [
            (cfg.bottom_x, cfg.bottom_z),
            (cfg.wide_x, 0.0),
            (cfg.top_x, cfg.top_z),
        ]
        return Polyline(*(side + [(-x, z) for x, z in reversed(side)]))

    def band(self) -> Compound:
        """Material band: the cavity offset outward by ``thickness``.

        ``Side.RIGHT`` is the outside of the cavity (the polyline runs
        counter-clockwise).  The offset of an open wire is closed at both
        ends, so the result is one closed loop: inner contour, end caps and
        outer contour.

        Side selection in ``offset_2d`` raises IndexError for steep walls
        (``angle`` above ~84) until build123d ``3e5a80be`` (fixes #1091) is
        released, so extreme angles are not supported for now.
        """
        return offset(
            self.cavity().edges(),
            self.cfg.thickness,
            side=Side.RIGHT,
            kind=Kind.INTERSECTION,
        )

    def profile(self) -> Sketch:
        """Material cross-section: the cavity grown outward by ``thickness``.

        The cavity is the slot the adapter PCB sits in: ``clip[0]`` is its
        width at the board faces, and the walls taper at ``angle`` away from
        the widest mid-plane.  A mitered 2D offset (``Kind.INTERSECTION``)
        gives exactly the outer contour that used to be computed by hand with
        ``2 / cos(angle)`` and ``tan(45 - angle / 2)``.

        ``make_face`` fills the closed loop returned by :meth:`band`; profile
        features are applied on top.
        """
        sketch = make_face(self.band().wires())
        for feature in self.profile_features:
            sketch = feature.apply(self.cfg, sketch)
        return sketch

    def body(self) -> Part:
        """Clip body around the adapter board, with the body features applied."""
        part = Part(
            extrude(
                Plane.XZ * self.profile(),
                amount=self.cfg.clip[1] / 2,
                both=True,
            )
        )
        for feature in self.body_features:
            part = feature.apply(self.cfg, part)
        return part

    def pcb(self) -> Compound:
        """Preview-only adapter PCB; not part of the printed clip."""
        cfg = self.cfg
        box = Box(cfg.board[0], cfg.board[1], cfg.board_thickness)

        x_count = int(cfg.board[0] // cfg.dip_pitch)
        y_spacing = cfg.board[1] - cfg.dip_pitch

        hole_locs = GridLocations(cfg.dip_pitch, cfg.board[1] - cfg.dip_pitch, x_count, 2) 
        holes = [ loc * Hole(radius = 0.5, depth = cfg.board_thickness) for loc in hole_locs ]

        pcb = box - holes
        pcb.color = Color("green")

        hdr = Pos(0, 0, -cfg.board_thickness / 2) * pin_header(
            x_count, 1, cfg.dip_pitch, align=(Align.CENTER, Align.CENTER)
        )

        hdrs = ( loc * hdr for loc in GridLocations(1, y_spacing, 1, 2) )
        return Compound(label = "pcb", children=[pcb, *hdrs])


def printable(part: Part) -> Part:
    """Flip the part so the open side faces down for printing."""
    return Rot(180, 0, 0) * Part(part)
