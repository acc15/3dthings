"""Optional clip features applied to the profile or the body.

``ProfileFeature`` changes the 2D cross-section before it is extruded, so it
can add material anywhere along the clip length (for example a handle).
``BodyFeature`` changes the extruded body: ``ChipWindow`` cuts the chip
opening and the configured features (feet, seats, ...) are applied after it.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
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


def contacts(cfg: Config, width: float, amount: float) -> Part:
    """Two lead contacts on the bridge underside, mirrored across the chip.

    Both start at the chip window edge and extend outward by ``width``
    into the exposed PCB strip, so they must fit inside that band.
    ``amount`` grows along the cavity-facing bridge normal: a positive
    value adds material downwards, a negative one cuts upwards.
    """
    if not 0 < width <= cfg.band_y:
        raise ValueError(f"{width:.2f} mm contacts do not fit in a {cfg.band_y:.2f} mm band")

    # Full cavity width at the bridge underside (the profile's top edge).
    strip_x = 2 * cfg.top_x
    center_y = cfg.chip[1] / 2 + width / 2

    return extrude(
        cfg.bridge
        * Sketch(Pos(0, sign * center_y) * Rectangle(strip_x, width) for sign in (1, -1)),
        amount=amount,
    )


@dataclass(frozen=True, slots=True)
class ChipWindow(BodyFeature):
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

    A ~1.0 mm thick silicone strip (0.6-0.7 mm wide, cut to ``strip_x``)
    is pressed into each pocket: the press fit holds it without glue, it
    protrudes ~0.4 mm and is compressed ~0.2 mm by the SMD leads.
    """

    width: float = 0.5
    depth: float = 0.6

    def apply(self, cfg: Config, body: Part) -> Part:
        return Part(body - contacts(cfg, self.width, -self.depth))


@dataclass(frozen=True, slots=True)
class LipBridge(ProfileFeature):
    """Handle that leaves the lip horizontally and rises to the top face.

    The bar starts at the outer end of the 45 degree lip lead-in, so the
    snap-on surface stays exposed, and the pillar goes up to
    ``top_z + thickness``.  In print orientation the pillar stands on the bed
    and the bar becomes a bridge between it and the lip, so it needs no
    supports.  Pulling the pillar outward pulls the lip at its softest point.
    """

    reach: float = 6.0
    thickness: float = 2.0

    def apply(self, cfg: Config, profile: Sketch) -> Sketch:
        angle = math.radians(cfg.angle)
        # Outer end of the lip lead-in and the lowest point of the clip.
        x_in = cfg.bottom_x + cfg.thickness * math.cos(angle)
        z_min = cfg.bottom_z - cfg.thickness * math.sin(angle)
        x_out = x_in + self.reach

        bar = Pos(x_in, z_min) * Rectangle(self.reach, self.thickness, align=(Align.MIN, Align.MIN))
        pillar = Pos(x_out - self.thickness, z_min) * Rectangle(
            self.thickness,
            cfg.top_z + cfg.thickness - z_min,
            align=(Align.MIN, Align.MIN),
        )
        grip = bar + pillar
        return Sketch(profile + grip + mirror(grip, about=Plane.YZ))
