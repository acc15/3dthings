from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from build123d import Plane

if TYPE_CHECKING:
    from .features import Feature


@dataclass(frozen=True, slots=True)
class Config:
    name: str = ""
    clip: tuple[float, float] = (0.0, 0.0)
    # Package envelope: lead span for leaded parts, body size for leadless.
    chip: tuple[float, float] = (0.0, 0.0)
    board: tuple[float, float] = (0.0, 0.0)
    board_thickness: float = 1.5
    dip_pitch: float = 2.54
    thickness: float = 2.0
    contact_height: float = 0.4
    lock_height: float = 0.4
    angle: float = 45
    features: Sequence[Feature] = ()

    def __post_init__(self) -> None:
        from .features import merge_features

        object.__setattr__(self, "features", merge_features(self.features, ()))

    @property
    def band_y(self) -> float:
        """Free PCB band on either side of the chip."""
        return (self.clip[1] - self.chip[1]) / 2

    @property
    def taper(self) -> float:
        """Horizontal run of each cavity wall per unit of height."""
        return math.tan(math.radians(self.angle))

    @property
    def board_half(self) -> float:
        return self.board_thickness / 2

    @property
    def bottom_x(self) -> float:
        """Slot half-width at the lip openings."""
        return self.clip[0] / 2 - self.lock_height * self.taper

    @property
    def wide_x(self) -> float:
        """Slot half-width at the widest mid-plane."""
        return self.clip[0] / 2 + self.board_half * self.taper

    @property
    def top_x(self) -> float:
        """Slot half-width at the ceiling (bridge underside)."""
        return self.clip[0] / 2 - self.contact_height * self.taper

    @property
    def top_z(self) -> float:
        """Cavity ceiling, which is also the underside of the bridge."""
        return self.board_half + self.contact_height

    @property
    def bottom_z(self) -> float:
        """Inner lip corner; the offset lead-in extends below it."""
        return -self.board_half - self.lock_height

    @property
    def bridge(self) -> Plane:
        """Bridge underside, normal pointing into the cavity.

        "+" adds a pad downwards, "-" cuts a pocket upwards.
        """
        return Plane(
            origin=(0, 0, self.top_z),
            x_dir=(1, 0, 0),
            z_dir=(0, 0, -1),
        )

    def export_name(self, suffix = ".step") -> str:
        from .features import Window
        return f"{self.name}_{"_".join(f.__class__.__name__.lower() for f in self.features if not isinstance(f, Window))}{suffix}"