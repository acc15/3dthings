"""Battery organizer — hex tray, algebra-mode build123d."""
from pathlib import Path

from collections.abc import Iterable

from build123d import *
from fillet_islands import fillet_islands
from layouts import lattice_count, lattice_slots  # noqa: F401 # used by preview layouts
from morph_close import connect_by_closing
from ocp_vscode import *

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
    locations: Iterable[Location],
    *,
    collar_h: float | None = None,
    floor_t: float = 0.8,
    wall_t: float = 1.2,
    seat_w: float | None = None,
    inner_r: float = 0.2,
    close_r: float | None = None,
    close_gap: float | None = None,
) -> Part:
    """Round-cell organizer: thin floor and a wall around the cell cluster.

    Args:
        d: working cell diameter: measured max + clearance.
        locations: cell centers, e.g. HexLocations(...), GridLocations(...) or a list.
        collar_h: wall height; default clamp(0.45*d, 5, 10).
        floor_t: floor thickness.
        wall_t: outer wall thickness.
        seat_w: radial width of the floor ring under each cell; default wall_t.
        inner_r: fillet radius of the walls between cells; default 0.2.
        close_r: explicit morphological-closing radius for the outline.  When
            omitted it is derived from the gaps between the isolated cells.
        close_gap: optional cap on the gap that closing may bridge; wider gaps
            are left disconnected.
    """
    r = d / 2
    h = collar_h if collar_h is not None else min(max(0.45 * d, 5.0), 10.0)
    sw = min(seat_w if seat_w is not None else wall_t, 0.9 * r)

    locs = list(locations)

    cells = Sketch(Sketch() + [loc * Circle(r) for loc in locs])
    grown = Sketch(Sketch() + offset(cells, wall_t))
    was_connected = len(grown.faces()) <= 1
    outline = connect_by_closing(
        grown,
        radius=close_r,
        component_radius=r + wall_t,
        max_gap=close_gap,
    )


    material_faces = list((outline - cells).faces())

    # The largest face is the outer ring (plus any bridges); the rest are the
    # gap islands, which are the only faces that can and should be filleted.
    outer_index = max(range(len(material_faces)), key=lambda i: material_faces[i].area)
    islands = fillet_islands(
        (face for i, face in enumerate(material_faces) if i != outer_index),
        inner_r,
    )

    if was_connected:
        # Tangent cluster: keep the offset-rounded outer wall and only add the
        # filleted internal gaps, exactly like the original construction.
        wall_region = (outline - offset(outline, -wall_t)).faces()
        wall_faces = [wall_region[0]] + islands
    else:
        # Closing expanded the footprint, so its outer side is already smooth;
        # the wall is the full material band with the cell seats as holes.
        wall_faces = [material_faces[outer_index]] + islands

    floor = extrude(Sketch(outline - [loc * Circle(r - sw) for loc in locs]), floor_t)
    wall = extrude(Sketch(wall_faces), h)

    return Part(floor + wall)


if __name__ == "__main__":
    d = BATTERIES["AA"] + 0.2
    # locs = HexLocations(
    #     radius=d / 2,
    #     x_count=3,
    #     y_count=3,
    #     major_radius=False,
    #     align=(Align.MIN, Align.MIN),
    # )
    # locs = lattice_slots(lattice_count(5), d)
    locs = GridLocations(d, d, 6, 5)

    print("cell count =", len(locs))

    organizer = battery_organizer(d, locs)

    show(organizer)

    build = Path("build")
    build.mkdir(parents=True, exist_ok=True)
    export_step(organizer, build / f"organizer_{len(locs)}.step")
