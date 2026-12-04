"""Battery organizer — hex tray, algebra-mode build123d."""

from __future__ import annotations

from build123d import *

# Nominal diameters. The model expects the working diameter:
# measured max + clearance (for example +0.2).
BATTERIES = {
    "AAA": 10.5,
    "AA": 14.5,
    "C": 26.2,
    "D": 34.2,
    "18650": 18.4,
    "21700": 21.2,
    "26650": 26.5,
}


def battery_organizer(
    d: float,
    grid: tuple[int, int],
    *,
    collar_h: float | None = None,
    floor_t: float = 0.6,
    wall_t: float = 0.8,
    seat_w: float | None = None,
) -> Part:
    """Round-cell organizer: thin floor and a wall around the hex cluster.

    Args:
        d: working cell diameter: measured max + clearance.
        grid: (cells along Y per column, columns along X).
        collar_h: wall height; default clamp(0.45*d, 5, 10).
        floor_t: floor thickness.
        wall_t: outer wall thickness.
        seat_w: radial width of the floor ring under each cell; default wall_t.
    """
    r = d / 2
    h = collar_h if collar_h is not None else min(max(0.45 * d, 5.0), 10.0)
    sw = min(seat_w if seat_w is not None else wall_t, 0.9 * r)

    rows, cols = grid
    locs = HexLocations(
        radius=r,
        x_count=cols,
        y_count=rows,
        major_radius=False,
        align=(Align.MIN, Align.MIN),
    )
    outer = Sketch(Sketch() + [loc * Circle(r + wall_t) for loc in locs])
    inner = offset(outer, -wall_t)

    floor_profile = outer - [loc * Circle(r - sw) for loc in locs]
    floor = extrude(Sketch(floor_profile), floor_t)
    part = floor + extrude(Sketch(outer - inner), h)

    return Part(part.solids())


if __name__ == "__main__":
    from ocp_vscode import show

    show(battery_organizer(BATTERIES["18650"] + 0.2, (3, 2), floor_t = 0.8))
