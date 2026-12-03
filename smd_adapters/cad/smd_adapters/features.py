"""Optional clip features applied to the profile or the body.

``ProfileFeature`` changes the 2D cross-section before it is extruded, so it
can add material anywhere along the clip length (for example a handle).
``BodyFeature`` changes the extruded body: ``ChipWindow`` cuts the chip
opening and the configured features (feet, seats, ...) are applied after it.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from build123d import *

if TYPE_CHECKING:
    from .config import Config


class ProfileFeature(ABC):
    """Feature modifying the 2D profile before it is extruded."""

    @abstractmethod
    def apply(self, cfg: Config, profile: Sketch) -> Sketch: ...


class BodyFeature(ABC):
    """Feature modifying the extruded body."""

    @abstractmethod
    def apply(self, cfg: Config, body: Part) -> Part: ...


type Feature = ProfileFeature | BodyFeature

def merge_features(
    base: Sequence[Feature],
    extra: Sequence[Feature],
) -> tuple[Feature, ...]:
    """Merge features by class; a later feature replaces an earlier one."""
    merged: dict[type, Feature] = {}
    for feature in (*base, *extra):
        merged[type(feature)] = feature
    return tuple(merged.values())

def contacts(
    cfg: Config,
    width: float,
    amount: float,
    length: float | None = None,
    plane_offset: float = 0.0,
) -> Part:
    """Two lead contacts on the bridge underside, mirrored across the chip.

    ``width`` is the Y size, ``length`` the X size (defaults to the full
    cavity width at the bridge, ``2*cfg.top_x``).  ``plane_offset`` moves the
    bridge plane along its normal (negative = upwards).  ``amount`` grows
    along the plane normal: positive adds material downwards, negative cuts
    upwards.
    """
    if not 0 < width <= cfg.band_y:
        raise ValueError(f"{width:.2f} mm contacts do not fit in a {cfg.band_y:.2f} mm band")

    length = 2 * cfg.top_x if length is None else length
    center_y = cfg.chip[1] / 2 + width / 2

    return extrude(
        cfg.bridge.offset(plane_offset)
        * Sketch(Pos(0, sign * center_y) * Rectangle(length, width) for sign in (1, -1)),
        amount=amount,
    )


@dataclass(frozen=True, slots=True)
class Window(BodyFeature):
    """Cut through the bridge that the chip body sits in.

    ``inset`` shrinks the opening on every side, which packages without
    protruding leads need so the bridge presses the body itself.
    ``inset=None`` disables the window.
    """

    inset: float | None = 0.0

    def apply(self, cfg: Config, body: Part) -> Part:
        if self.inset is None:
            return body
        window = Rectangle(cfg.chip[0], cfg.chip[1])
        if self.inset:
            window = offset(window, -self.inset)
        return Part(body - extrude(Sketch(cfg.bridge * window), amount=-cfg.thickness))

@dataclass(frozen=True, slots=True)
class Feet(BodyFeature):
    """Rigid pads on the bridge underside, pressing the leads onto the PCB."""

    foot_width_max: float = 1.5

    def apply(self, cfg: Config, body: Part) -> Part:
        width = min(self.foot_width_max, cfg.band_y)
        return Part(body + contacts(cfg, width, cfg.contact_height))


@dataclass(frozen=True, slots=True)
class Seats(BodyFeature):
    """Pockets in the bridge underside for a silicone contact strip.

    A ~1.0 mm thick silicone strip is pressed into each pocket and continues
    horizontally through both side walls, so it cannot fall out.  The strip
    stays flat; its ends exit the walls and can be trimmed.  Cut it to
    :meth:`strip_length`.

    Only the strip thickness is needed: the through-channel is cut from the
    strip top down by ``strip_thickness``, so it opens the pocket and both
    side walls while leaving the bridge above intact.
    """

    width: float = 0.5
    strip_thickness: float = 1.0

    def apply(self, cfg: Config, body: Part) -> Part:
        # One channel per seat (contacts mirrors across the chip): start at
        # the strip top, cut down through the pocket and both side walls.
        length = self.strip_length(cfg)
        plane_offset = cfg.contact_height - self.strip_thickness
        body = Part(
            body
            - contacts(
                cfg,
                self.width,
                self.strip_thickness,
                length=length,
                plane_offset=plane_offset,
            )
        )
        return body

    def strip_length(self, cfg: Config) -> float:
        """Silicone strip length, from one outer wall extreme to the other."""
        # The outer corner is mitred, so the perpendicular wall thickness
        # projects to thickness / cos(angle) horizontally at the widest point.
        return 2 * (cfg.wide_x + cfg.thickness / math.cos(math.radians(cfg.angle)))


@dataclass(frozen=True, slots=True)
class Grip(ProfileFeature):
    """Handle that leaves the lip horizontally and rises to the top face.

    The bar starts at the outer end of the 45 degree lip lead-in, so the
    snap-on surface stays exposed, and the pillar goes up to
    ``top_z + thickness``.  In print orientation the pillar stands on the bed
    and the bar becomes a bridge between it and the lip, so it needs no
    supports.  Pulling the pillar outward pulls the lip at its softest point.

    ``pillar_angle`` tilts the pillar in the profile plane, in degrees from
    vertical: a positive angle leans the top outward, a negative one inward.
    The pillar is made just long enough to reach the top face once tilted and
    the part above ``top_z + thickness`` is trimmed, so the bed contact stays
    flat and horizontal.
    """

    reach: float = 8.0
    pillar_angle: float = 0.0
    thickness: float | None = None

    def apply(self, cfg: Config, profile: Sketch) -> Sketch:
        if not -90 < self.pillar_angle < 90:
            raise ValueError("pillar_angle must be between -90 and 90 degrees")

        angle = math.radians(cfg.angle)
        tilt = math.radians(self.pillar_angle)

        # Outer end of the lip lead-in and the lowest point of the clip.
        x_in = cfg.bottom_x + cfg.thickness * math.cos(angle)
        z_min = cfg.bottom_z - cfg.thickness * math.sin(angle)
        x_out = x_in + self.reach
        z_max = cfg.top_z + cfg.thickness
        x_top = x_out + (z_max - z_min) * math.tan(tilt)

        thickness = self.thickness if self.thickness is not None else cfg.thickness

        # One polygon: bar outer edge, pillar outer face, flat top, pillar
        # inner face, inner miter, bar inner edge.
        # The loop is CCW by construction: bottom outer edge, up the outer
        # pillar face, flat top, down the inner face, inner miter, bar top.
        pillar = Polygon(            
            (x_in, z_min),
            (x_out, z_min),
            (x_top, z_max),
            (x_top - thickness / math.cos(tilt), z_max),
            (x_out - thickness * math.tan(math.pi / 4 - tilt / 2), z_min + thickness),
            (x_in, z_min + thickness), 
            align=None)
        if not pillar.is_valid:
            raise ValueError(f"LipBridge self-intersects at pillar_angle={self.pillar_angle}")

        return Sketch(profile + pillar + mirror(pillar, about=Plane.YZ))
