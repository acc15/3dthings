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

from dataclasses import dataclass
from typing import Any

from build123d import *

from .config import Config
from .features import BodyFeature, ProfileFeature
from .footprints import Footprint


@dataclass(frozen=True, slots=True, init=False)
class Clip:
    """A clip built from a footprint, config overrides and features.

    ``Clip(Sop(8))`` resolves the footprint against the default config.
    ``Clip(Sop(14), thickness=2.2)`` applies overrides on both sides of the
    resolution: before, so inputs such as ``dip_pitch``, ``clip`` and
    ``board`` affect the derived dimensions, and after, so explicit values
    such as ``chip`` or ``name`` always win.

    ``Clip(Sop(8), features=[Feet()])`` adds features without naming the
    stage: profile and body features are picked out by ``isinstance`` at
    construction.  The resulting ``cfg`` is frozen; the geometry methods read
    it directly.
    """

    cfg: Config
    profile_features: tuple[ProfileFeature, ...]
    body_features: tuple[BodyFeature, ...]

    def __init__(
        self,
        footprint: Footprint,
        cfg: Config | None = None,
        **overrides: Any,
    ) -> None:
        cfg = footprint.build(cfg, **overrides)
        profile: list[ProfileFeature] = []
        body: list[BodyFeature] = []
        for feature in cfg.features:
            if isinstance(feature, ProfileFeature):
                profile.append(feature)
            elif isinstance(feature, BodyFeature):
                body.append(feature)
            else:
                raise TypeError(f"{type(feature).__name__} is not a clip feature")
        object.__setattr__(self, "cfg", cfg)
        object.__setattr__(self, "profile_features", tuple(profile))
        object.__setattr__(self, "body_features", tuple(body))

    def cavity(self) -> Polyline:
        """Inner contour of the slot, as an *open* polyline.

        The bottom edge is intentionally missing: the outward offset closes
        both ends, which is what turns them into the lip lead-ins.
        """
        cfg = self.cfg
        half = cfg.clip[0] / 2
        # Right half bottom to top, then its mirror top to bottom: the contour
        # is counter-clockwise, so the material (the offset) is on its right.
        side = [
            (half - cfg.lock_height * cfg.taper, cfg.bottom_z),
            (half + cfg.board_half * cfg.taper, 0.0),
            (half - cfg.contact_height * cfg.taper, cfg.top_z),
        ]
        return Polyline(*(side + [(-x, z) for x, z in reversed(side)]))

    def band(self) -> Compound:
        """Material band: the cavity offset outward by ``thickness``.

        ``Side.RIGHT`` is the outside of the cavity (the polyline runs
        counter-clockwise).  The offset of an open wire is closed at both
        ends, so the result is one closed loop: inner contour, end caps and
        outer contour.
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

    def pcb(self) -> Part:
        """Preview-only adapter PCB; not part of the printed clip."""
        cfg = self.cfg
        return Box(cfg.board[0], cfg.board[1], cfg.board_thickness)


def printable(part: Part) -> Part:
    """Flip the part so the open side faces down for printing."""
    return Rot(180, 0, 0) * Part(part)
