"""Builds the textured front skin for the cover from a photo of the wall.

The photo's brightness is used as a stand-in for height, so this reproduces the
character of the plaster and not an exact scan of it.

Run with trimesh, manifold3d, shapely, numpy and pillow installed:
    python texture_skin.py
Prints texture-up with the flat back on the plate, so it needs no supports.
"""
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageFilter
from shapely.geometry import Point, box as shapely_box

import housing as h

PHOTO = Path(__file__).parent / "wall_texture_crop.jpg"
PX_PER_MM = 5.07       # photo scale, from the iSense width measured with a tape
GRID = 0.4             # mesh step, about one nozzle width
BLUR_MM = 0.5          # removes photo compression and detail too fine to print
LARGE_MM = 12.0        # brightness changes wider than this are lighting, not texture
FADE_MM = 1.5          # relief fades out towards the outer edge and the window
CLEARANCE = 0.1


def height_map(x0, x1, y0, y1):
    """Relief in mm, from 0 to SKIN_RELIEF, on a grid covering the skin."""
    grey = Image.open(PHOTO).convert("L")
    fine = np.asarray(grey.filter(ImageFilter.GaussianBlur(BLUR_MM * PX_PER_MM)), float)
    broad = np.asarray(grey.filter(ImageFilter.GaussianBlur(LARGE_MM * PX_PER_MM)), float)
    detail = fine - broad

    xs = np.arange(x0, x1 + GRID, GRID)
    ys = np.arange(y0, y1 + GRID, GRID)
    px = ((xs - xs[0]) * PX_PER_MM + (detail.shape[1] - (xs[-1] - xs[0]) * PX_PER_MM) / 2).astype(int)
    py = ((ys[-1] - ys) * PX_PER_MM + (detail.shape[0] - (ys[-1] - ys[0]) * PX_PER_MM) / 2).astype(int)
    if px.min() < 0 or py.min() < 0 or px.max() >= detail.shape[1] or py.max() >= detail.shape[0]:
        raise SystemExit("The wall photo crop is too small for this housing at this scale.")
    sample = detail[np.ix_(py, px)]
    low, high = np.percentile(sample, (2, 98))
    relief = np.clip((sample - low) / (high - low), 0, 1) * h.SKIN_RELIEF

    # Fade the relief out so the outer edge and window edge stay crisp
    grid_x, grid_y = np.meshgrid(xs, ys)
    to_outer = np.minimum.reduce([grid_x - x0, x1 - grid_x, grid_y - y0, y1 - grid_y])
    win_x0 = h.WINDOW_DX - h.WINDOW_W / 2 - h.WINDOW_CHAMFER
    win_x1 = h.WINDOW_DX + h.WINDOW_W / 2 + h.WINDOW_CHAMFER
    win_y0 = h.PCB_CY - h.WINDOW_H / 2 - h.WINDOW_CHAMFER
    win_y1 = h.PCB_CY + h.WINDOW_H / 2 + h.WINDOW_CHAMFER
    dx = np.maximum.reduce([win_x0 - grid_x, grid_x - win_x1, np.zeros_like(grid_x)])
    dy = np.maximum.reduce([win_y0 - grid_y, grid_y - win_y1, np.zeros_like(grid_y)])
    to_window = np.hypot(dx, dy)
    fade = np.clip(np.minimum(to_outer, to_window) / FADE_MM, 0, 1)
    return xs, ys, relief * fade


def height_field_solid(xs, ys, relief, base):
    """Closed mesh: textured top, straight sides and a flat bottom."""
    ny, nx = relief.shape
    grid_x, grid_y = np.meshgrid(xs, ys)
    top = np.column_stack([grid_x.ravel(), grid_y.ravel(), (base + relief).ravel()])
    idx = np.arange(nx * ny).reshape(ny, nx)
    a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
    faces = [np.column_stack([a, b, c]), np.column_stack([a, c, d])]

    ring = np.concatenate([idx[0, :-1], idx[:-1, -1], idx[-1, :0:-1], idx[:0:-1, 0]])
    bottom_ring = np.arange(len(top), len(top) + len(ring))
    bottom = top[ring].copy()
    bottom[:, 2] = 0.0
    centre = len(top) + len(ring)
    centre_point = [[(xs[0] + xs[-1]) / 2, (ys[0] + ys[-1]) / 2, 0.0]]
    next_ring = np.roll(ring, -1)
    next_bottom = np.roll(bottom_ring, -1)
    faces.append(np.column_stack([ring, bottom_ring, next_bottom]))
    faces.append(np.column_stack([ring, next_bottom, next_ring]))
    faces.append(np.column_stack([np.full(len(ring), centre), next_bottom, bottom_ring]))
    return trimesh.Trimesh(np.vstack([top, bottom, centre_point]), np.vstack(faces), process=True)


def build():
    fit = h.SKIN_RIM + CLEARANCE
    x0, x1, y0, y1 = h.OUT_X0 + fit, h.OUT_X1 - fit, fit, h.H - fit
    xs, ys, relief = height_map(x0, x1, y0, y1)
    solid = height_field_solid(xs, ys, relief, h.SKIN_RECESS)

    tall = h.SKIN_RECESS + h.SKIN_RELIEF + 2
    radius = h.CORNER_R - 1.0 - CLEARANCE
    outline = shapely_box(x0 + radius, y0 + radius, x1 - radius, y1 - radius).buffer(radius, 16)
    window = shapely_box(h.WINDOW_DX - h.WINDOW_W / 2, h.PCB_CY - h.WINDOW_H / 2,
                         h.WINDOW_DX + h.WINDOW_W / 2, h.PCB_CY + h.WINDOW_H / 2)
    knob = Point(h.KNOB_X, h.KNOB_Y).buffer(h.KNOB_HOLE_D / 2, 32)
    shape = trimesh.creation.extrude_polygon(outline.difference(window).difference(knob), tall)
    shape.apply_translation((0, 0, -1))
    skin = trimesh.boolean.intersection([solid, shape], engine="manifold")

    # Bevel the window edge through the skin, towards the room
    wx0, wx1 = h.WINDOW_DX - h.WINDOW_W / 2, h.WINDOW_DX + h.WINDOW_W / 2
    wy0, wy1 = h.PCB_CY - h.WINDOW_H / 2, h.PCB_CY + h.WINDOW_H / 2
    c, top_z = h.WINDOW_CHAMFER, h.SKIN_RECESS
    lift = 1.0
    grow = c * (top_z + lift) / top_z
    points = [(wx0, wy0, 0), (wx1, wy0, 0), (wx1, wy1, 0), (wx0, wy1, 0),
              (wx0 - grow, wy0 - grow, top_z + lift), (wx1 + grow, wy0 - grow, top_z + lift),
              (wx1 + grow, wy1 + grow, top_z + lift), (wx0 - grow, wy1 + grow, top_z + lift)]
    bevel = trimesh.Trimesh(np.array(points, float)).convex_hull
    return trimesh.boolean.difference([skin, bevel], engine="manifold")


if __name__ == "__main__":
    part = build()
    part.export(Path(__file__).parent / "t5_housing_skin.stl")
    print(f"Skin: {part.extents.round(1).tolist()} mm, watertight {part.is_watertight}, "
          f"{len(part.faces)} triangles, {part.volume / 1000:.1f} cm3")
