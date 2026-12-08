"""Export simple Matplotlib 3D bars as PGFPlots polygon patches."""

from __future__ import annotations

import warnings
from graphlib import CycleError, TopologicalSorter
from typing import TYPE_CHECKING

import numpy as np
from mpl_toolkits.mplot3d import Axes3D

from . import _color

if TYPE_CHECKING:
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

if TYPE_CHECKING:
    from ._tikzdata import TikzData


def is_bar_faces(faces: np.ndarray) -> bool:
    """Recognize the six ordered cuboid faces produced by Matplotlib bar3d."""
    faces_per_bar = 6
    if not len(faces) or len(faces) % faces_per_bar:
        return False
    bars = faces.reshape(-1, faces_per_bar, 4, 3)
    origin = bars[:, 0, 0]
    opposite = bars[:, 1, 2]
    # Each bit selects the opposite rather than origin coordinate. This
    # also recognizes zero-height bars and bars with negative dimensions.
    corners = np.array(
        [
            [0, 2, 6, 4],
            [1, 5, 7, 3],
            [0, 4, 5, 1],
            [2, 3, 7, 6],
            [0, 1, 3, 2],
            [4, 6, 7, 5],
        ]
    )
    use_opposite = (corners[..., None] & np.array([4, 2, 1])) != 0
    expected = np.where(use_opposite, opposite[:, None, None], origin[:, None, None])
    return bool(np.array_equal(bars, expected))


def _order_bar_faces(faces: np.ndarray, axes: Axes3D) -> np.ndarray | None:
    """Return complete cuboids in back-to-front order for the exported view.

    Sorting individual faces by their average depth can put a tall rear
    bar's side in front of a short foreground bar. For disjoint cuboids,
    a separating axis determines which entire bar can occlude the other.
    """
    faces_per_bar = 6
    if len(faces) % faces_per_bar:
        return None
    bars = faces.reshape(-1, faces_per_bar, 4, 3)
    lower = bars.min(axis=(1, 2))
    upper = bars.max(axis=(1, 2))
    # Check that each consecutive group actually is a rectangular prism.
    on_bounds = (bars == lower[:, None, None, :]) | (bars == upper[:, None, None, :])
    if np.any(lower == upper) or not np.all(on_bounds):
        return None
    constant = np.all(bars == bars[:, :, :1, :], axis=2)
    faces_per_axis = 2
    if not np.all(constant.sum(axis=2) == 1) or not np.all(constant.sum(axis=1) == faces_per_axis):
        return None

    low_faces = np.all(bars == lower[:, None, None, :], axis=2) & constant
    if not np.all(low_faces.sum(axis=1) == 1):
        return None

    elev, azim = np.deg2rad([axes.elev, axes.azim])
    direction = np.array([np.cos(elev) * np.cos(azim), np.cos(elev) * np.sin(azim), np.sin(elev)])
    limits = np.array([axes.get_xlim(), axes.get_ylim(), axes.get_zlim()])
    direction *= np.sign(limits[:, 1] - limits[:, 0])
    tolerance = 1e-12
    direction[np.abs(direction) < tolerance] = 0

    indices = _bar_depth_order(lower, upper, direction)
    if indices is None:
        return None

    # Paint the back faces of each bar first and its visible faces last.
    # Adjacent visible faces share only an edge, so their order is immaterial.
    ordered = []
    for i in indices:
        center = (lower[i] + upper[i]) / 2
        front = np.sum((bars[i].mean(axis=1) - center) * constant[i] * direction, axis=1)
        ordered.append(bars[i][np.argsort(front, kind="stable")])
    return np.concatenate(ordered)


def _bar_depth_order(
    lower: np.ndarray, upper: np.ndarray, direction: np.ndarray
) -> list[int] | None:
    """Sort separated boxes by the direction of their separating planes."""
    # Orient coordinate intervals so increasing values point toward the viewer.
    a = lower * np.sign(direction)
    b = upper * np.sign(direction)
    near = np.maximum(a, b)
    far = np.minimum(a, b)
    active = direction != 0
    order = TopologicalSorter(dict[int, list[int]]())
    for i in range(len(lower)):
        order.add(i)
        for j in range(i):
            separated = (upper[i] <= lower[j]) | (upper[j] <= lower[i])
            if np.any(separated & ~active):
                # Their screen projections cannot overlap along this axis.
                continue
            i_behind = np.any((near[i] <= far[j]) & active)
            j_behind = np.any((near[j] <= far[i]) & active)
            if i_behind and not j_behind:
                order.add(j, i)
            elif j_behind and not i_behind:
                order.add(i, j)
            elif not i_behind and not j_behind:
                # Overlapping volumes have no unambiguous whole-bar order.
                return None

    try:
        return list(order.static_order())
    except CycleError:
        return None


def draw_bar3d(data: TikzData, obj: Poly3DCollection) -> list[str]:
    """Export rectangular 3D faces as one solid-color PGFPlots patch plot.

    Initial scope: uniform face color, four-vertex rectangular faces.
    Matplotlib's internal 3D vertex representation is currently private.
    """
    vertices_per_face = 4
    coordinate_dimensions = 3

    # Matplotlib 3.11+ stores polygon coordinates in _faces.
    raw_faces = getattr(obj, "_faces", None)

    if raw_faces is not None:
        faces = np.asarray(raw_faces, dtype=float)
    else:
        # Compatibility with older Matplotlib versions.
        vertices = getattr(obj, "_vec", None)
        face_slices = getattr(obj, "_segslices", None)
        if vertices is None or face_slices is None:
            warnings.warn(
                "3D polygon vertices are unavailable; skipping collection.",
                stacklevel=2,
            )
            return []

        faces = np.asarray(
            [np.asarray(vertices[:3, face_slice], dtype=float).T for face_slice in face_slices],
            dtype=float,
        )

    expected_dimensions = 3
    if faces.ndim != expected_dimensions or faces.shape[1:] != (
        vertices_per_face,
        coordinate_dimensions,
    ):
        warnings.warn(
            "Only four-corner 3D polygon faces are supported.",
            stacklevel=2,
        )
        return []

    if not np.all(np.isfinite(faces)):
        warnings.warn(
            "3D polygon faces contain invalid coordinates.",
            stacklevel=2,
        )
        return []

    if len(faces) == 0:
        return []

    # When shade=False and a single color is passed to bar3d, these are equal.
    facecolors = np.asarray(getattr(obj, "_facecolor3d", obj.get_facecolors()))
    if len(facecolors) == 0 or not np.allclose(facecolors, facecolors[0]):
        warnings.warn(
            "This initial 3D bar exporter supports only a single unshaded color; "
            "use ax.bar3d(..., shade=False, color='blue').",
            stacklevel=2,
        )
        return []

    color, _ = _color.mpl_color2xcolor(data, facecolors[0])
    ordered = _order_bar_faces(faces, obj.axes) if isinstance(obj.axes, Axes3D) else None
    # PGFPlots must preserve the whole-bar order rather than re-sort individual faces.
    z_buffer = "sort" if ordered is None else "none"
    if ordered is not None:
        faces = ordered
    ff = data.float_format
    output = [
        f"\\addplot3 [patch, patch type=rectangle, fill={color}, "
        f"draw=black, shader=flat, z buffer={z_buffer}, forget plot] coordinates {{\n"
    ]
    for face in faces:
        for x, y, z in face:
            output.append(f"({x:{ff}}, {y:{ff}}, {z:{ff}})\n")
    output.append("};\n")
    return output
