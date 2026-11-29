"""Package footprints resolving SMD packages into a clip config."""

from __future__ import annotations

import dataclasses
import math
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from .config import Config
from .features import ChipWindow, Feature


class Footprint(ABC):
    @abstractmethod
    def resolve(self, cfg: Config) -> Config: ...

    def build(self, cfg: Config | None = None, **overrides: Any) -> Config:
        """Resolve this footprint against a config plus explicit overrides.

        Overrides are applied on both sides of ``resolve``: before, so inputs
        such as ``dip_pitch``, ``clip`` and ``board`` affect the derived
        dimensions, and after, so explicit values always win even if the
        footprint sets the same field unconditionally.

        ``features`` is the exception: it is applied before ``resolve`` so the
        footprint sees it, and the second pass leaves the resolved list alone
        so footprint defaults (such as ``ChipWindow``) are not dropped.
        """
        cfg = cfg if cfg is not None else Config()
        if overrides:
            cfg = dataclasses.replace(cfg, **overrides)
        cfg = self.resolve(cfg)
        if overrides:
            rest = {key: value for key, value in overrides.items() if key != "features"}
            if rest:
                cfg = dataclasses.replace(cfg, **rest)
        return cfg

    @staticmethod
    def with_default_window(features: Sequence[Feature], default: ChipWindow) -> list[Feature]:
        """Prepend ``default`` unless the config already names a window."""
        if any(isinstance(feature, ChipWindow) for feature in features):
            return list(features)
        return [default, *features]

    @staticmethod
    def compute_clip_board(
        cfg: Config, footprint_clip: tuple[float, float]
    ) -> dict[str, tuple[float, float]]:
        """Fill in whichever of ``clip``/``board`` the config leaves unset."""
        board, clip = cfg.board, cfg.clip
        if clip[0] <= 0 or clip[1] <= 0:
            clip = (
                (board[0], board[1] - cfg.dip_pitch * 2)
                if board[0] > 0 and board[1] > 0
                else footprint_clip
            )
        if board[0] <= 0 or board[1] <= 0:
            board = (clip[0], clip[1] + cfg.dip_pitch * 2)
        return {"clip": clip, "board": board}

    @staticmethod
    def compute_chip(cfg: Config, footprint_chip: tuple[float, float]) -> tuple[float, float]:
        """Keep an explicitly set chip size, otherwise use the footprint's."""
        if cfg.chip[0] > 0 and cfg.chip[1] > 0:
            return cfg.chip
        return footprint_chip


@dataclass(frozen=True, slots=True)
class Sot23(Footprint):
    def resolve(self, cfg: Config):
        return dataclasses.replace(
            cfg,
            name=cfg.name or "sot23",
            chip=self.compute_chip(cfg, (3.0, 1.7)),
            features=self.with_default_window(cfg.features, ChipWindow()),
            **self.compute_clip_board(cfg, (3 * cfg.dip_pitch, 2 * cfg.dip_pitch)),
        )


@dataclass(frozen=True, slots=True)
class Sop(Footprint):
    pins: int
    pitch: float
    lead_span: float
    board_pitches: int
    body_len: float

    def __init__(
        self,
        pins: int,
        pitch=1.27,
        lead_span=5.1,
        board_pitches: int | None = None,
        body_len: int | None = None,
    ):
        per_side = pins // 2
        object.__setattr__(self, "pins", pins)
        object.__setattr__(self, "pitch", pitch)
        object.__setattr__(self, "lead_span", lead_span)
        object.__setattr__(
            self,
            "board_pitches",
            board_pitches if board_pitches is not None else max(3, math.ceil(per_side / 2)),
        )
        object.__setattr__(
            self,
            "body_len",
            body_len if body_len is not None else float(round(per_side * self.pitch)),
        )

    def resolve(self, cfg: Config):
        return dataclasses.replace(
            cfg,
            name=cfg.name or f"sop{self.pins}",
            chip=self.compute_chip(cfg, (self.body_len, self.lead_span)),
            features=self.with_default_window(cfg.features, ChipWindow()),
            **self.compute_clip_board(
                cfg,
                ((self.pins // 2) * cfg.dip_pitch, self.board_pitches * cfg.dip_pitch),
            ),
        )
