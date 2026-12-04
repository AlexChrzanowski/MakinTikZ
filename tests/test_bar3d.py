"""Regression tests for basic three-dimensional bar export."""

from typing import TYPE_CHECKING, cast

import matplotlib.pyplot as plt
import numpy as np
import pytest
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

import makintikz

if TYPE_CHECKING:
    from mpl_toolkits.mplot3d import Axes3D


def test_bar3d_rectangular_patches() -> None:
    """Export two bars, each made of six four-corner rectangular faces."""
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(111, projection="3d"))
    try:
        bars = ax.bar3d(
            [0, 1],
            [0, 1],
            [0, 0],
            [0.5, 0.5],
            [0.5, 0.5],
            [2, 3],
            color="blue",
            shade=False,
        )
        assert isinstance(bars, Poly3DCollection)
        code = makintikz.get_tikz_code(figure=fig, include_disclaimer=False)
        expected_faces = 12
        corners_per_face = 4
        assert code.count(r"\addplot3") == 1
        assert "patch type=rectangle" in code
        assert "fill=blue" in code
        assert code.count("coordinates {") == 1
        # Count coordinate tuples in the patch block, not all surrounding TeX.
        patch_data = code.split("patch type=rectangle", maxsplit=1)[1].split("};", maxsplit=1)[0]
        assert patch_data.count("(") == expected_faces * corners_per_face
        assert "(1.5, 1.5, 3)" in patch_data
    finally:
        plt.close(fig)


@pytest.mark.parametrize(("azim", "elev"), [(-60, 30), (120, 30), (0, 30), (-60, -30)])
def test_bar3d_overlapping_projection(azim: float, elev: float) -> None:
    """Keep all faces of rear bars behind foreground bars in the reviewer's grid."""
    fig = plt.figure(figsize=(8, 6))
    ax = cast("Axes3D", fig.add_subplot(111, projection="3d"))
    try:
        x, y = np.meshgrid(np.arange(4), np.arange(3))
        x, y = x.ravel(), y.ravel()
        ax.bar3d(
            x,
            y,
            np.zeros_like(x),
            0.6,
            0.6,
            [2, 5, 3, 7, 4, 8, 6, 2, 9, 3, 5, 4],
            color="steelblue",
            shade=False,
        )
        ax.view_init(elev=elev, azim=azim)
        code = makintikz.get_tikz_code(figure=fig, include_disclaimer=False)
        fig.canvas.draw()
        assert code == makintikz.get_tikz_code(figure=fig, include_disclaimer=False)
        assert "z buffer=none" in code
        assert "draw=black" in code
        block = code.split("coordinates {", maxsplit=1)[1].split("};", maxsplit=1)[0]
        points = np.array(
            [
                [float(value) for value in line.strip()[1:-1].split(",")]
                for line in block.strip().splitlines()
            ]
        )
        bars = points.reshape(12, 6, 4, 3)
        lower = bars.min(axis=(1, 2))
        upper = bars.max(axis=(1, 2))
        # Every contiguous set of six faces must describe one full prism.
        np.testing.assert_allclose(upper[:, :2] - lower[:, :2], 0.6)
        locations = {tuple(position[:2]): i for i, position in enumerate(lower)}
        assert len(locations) == len(x)
        # Neighboring prisms in each depth direction must be painted rear first.
        for (col, row), index in locations.items():
            if (col + 1, row) in locations:
                assert (index < locations[col + 1, row]) == (np.cos(np.deg2rad(azim)) > 0)
            if azim != 0 and (col, row + 1) in locations:
                assert (index < locations[col, row + 1]) == (np.sin(np.deg2rad(azim)) > 0)
    finally:
        plt.close(fig)


@pytest.mark.parametrize(("elev", "first_z"), [(30, 0), (-30, 2)])
def test_bar3d_stacked_depth(elev: float, first_z: int) -> None:
    """The camera elevation reverses the order of vertically separated bars."""
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(111, projection="3d"))
    try:
        ax.bar3d([0, 0], [0, 0], [0, 2], 1, 1, 1, color="blue", shade=False)
        ax.view_init(elev=elev, azim=-60)
        code = makintikz.get_tikz_code(figure=fig, include_disclaimer=False)
        assert "z buffer=none" in code
        block = code.split("coordinates {", maxsplit=1)[1].split("};", maxsplit=1)[0]
        points = [
            [float(value) for value in line.strip()[1:-1].split(",")]
            for line in block.strip().splitlines()
        ]
        first_bar = np.array(points).reshape(2, 6, 4, 3)[0]
        assert first_bar[:, :, 2].min() == first_z
    finally:
        plt.close(fig)
