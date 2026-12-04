"""Battery organizer — algebra-mode build123d port of battery_organizer.scad."""

from build123d import *
from ocp_vscode import show

THICKNESS = 1.2
TOLERANCE = 0.25
HEIGHT_RATIO = 0.75
# The SCAD perimeter wall ended exactly on the battery bores (a tangent, zero
# width contact). Keep a small clearance so the frame overlaps the cup walls.
FRAME_CLEARANCE = 0.2


def rounded_rect(width: float, height: float, radius: float) -> Sketch:
    """Rounded rectangle; degenerates to a stadium/circle for 1×N grids."""
    if width > 2 * radius and height > 2 * radius:
        return RectangleRounded(width, height, radius)
    corners = {
        (sx * (width / 2 - radius), sy * (height / 2 - radius))
        for sx in (-1, 1)
        for sy in (-1, 1)
    }
    return make_hull([(Pos(x, y) * Circle(radius)).edges() for x, y in corners])


def battery_organizer(dia: float = 10, grid: tuple[int, int] = (5, 5)) -> Part:
    pitch = dia + 2 * TOLERANCE  # cell spacing equals the bore: cups touch
    height = dia * HEIGHT_RATIO
    cols, rows = grid

    span_x = pitch * (cols - 1)
    span_y = pitch * (rows - 1)
    outer = rounded_rect(
        span_x + pitch + 2 * THICKNESS,
        span_y + pitch + 2 * THICKNESS,
        pitch / 2 + THICKNESS,
    )
    inner = rounded_rect(
        span_x + pitch + 2 * FRAME_CLEARANCE,
        span_y + pitch + 2 * FRAME_CLEARANCE,
        pitch / 2 + FRAME_CLEARANCE,
    )

    xs = [(i - (cols - 1) / 2) * pitch for i in range(cols)]
    ys = [(j - (rows - 1) / 2) * pitch for j in range(rows)]
    cells = [Pos(x, y) for x in xs for y in ys]

    # Solid floor with push-out holes (no fragile offset/through-slot lattice).
    floor = extrude(outer - [pos * Circle(pitch / 3) for pos in cells], THICKNESS)
    cups = [
        pos * (Circle(pitch / 2 + THICKNESS) - Circle(pitch / 2)) for pos in cells
    ]
    walls = extrude(outer - inner + cups, height)

    return floor + walls


if __name__ == "__main__":
    show(battery_organizer(10, (5, 5)))
