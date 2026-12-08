"""Regression tests for filled 3D surfaces."""

from typing import TYPE_CHECKING, cast

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np

import makintikz

if TYPE_CHECKING:
    from mpl_toolkits.mplot3d import Axes3D

mpl.use("Agg")


def test_surface3d() -> None:
    x, y = np.meshgrid(np.arange(3), np.arange(3))
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    ax.plot_surface(x, y, x + y, color="red", shade=False, edgecolor="blue", linewidth=1.5)
    code = makintikz.get_tikz_code(figure=fig, standalone=True)
    plt.close(fig)

    assert code.count("\\addplot3") == 1
    assert "patch type=polygon" in code
    assert "vertex count=4" in code
    assert "mesh/color input=explicit" in code
    assert "draw=blue" in code
    assert "line width=1.5pt" in code
    assert "(2, 2, 4) [color=red]" in code
    assert "patchplots" in code
    expected_vertices = 16
    assert code.count(" [color=red]") == expected_vertices


def test_surface3d_colormap_and_stride() -> None:
    x, y = np.meshgrid(np.arange(5), np.arange(5))
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    ax.plot_surface(x, y, x + y, cmap="viridis", rstride=2, cstride=2)
    code = makintikz.get_tikz_code(figure=fig)
    fig.canvas.draw()
    drawn_code = makintikz.get_tikz_code(figure=fig)
    plt.close(fig)

    assert code == drawn_code
    assert "vertex count=8" in code
    assert "(4, 4, 8)" in code
    minimum_colors = 3
    assert code.count("\\definecolor") >= minimum_colors


def test_surface3d_missing_values() -> None:
    x, y = np.meshgrid(np.arange(3), np.arange(3))
    z = (x + y).astype(float)
    z[0, 0] = np.nan
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    ax.plot_surface(x, y, z, color="red", shade=False, alpha=0.5)
    code = makintikz.get_tikz_code(figure=fig)
    plt.close(fig)

    assert "vertex count=4" in code
    assert "fill opacity=0.5" in code
    assert "(0, 0," not in code
    assert "(2, 2, 4)" in code


def test_surface3d_and_bar3d_dispatch() -> None:
    """Six surface faces are not a cuboid, even on a mixed 3D axis."""
    x, y = np.meshgrid(np.arange(4), np.arange(3))
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    try:
        ax.plot_surface(x, y, x + y, color="red", shade=False)
        ax.bar3d([5], [5], [0], 1, 1, 2, color="blue", shade=False)
        code = makintikz.get_tikz_code(figure=fig)
        expected_plots = 2
        assert code.count(r"\addplot3") == expected_plots
        assert "patch type=polygon" in code
        assert "patch type=rectangle, fill=blue" in code
        assert "z buffer=none" in code
    finally:
        plt.close(fig)


def test_surface3d_does_not_replace_zero_height_bars() -> None:
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    try:
        ax.bar3d([0, 2], [0, 0], [0, 0], 1, 1, [0, 2], color="blue", shade=False)
        code = makintikz.get_tikz_code(figure=fig)
        assert "patch type=rectangle, fill=blue" in code
        assert "patch type=polygon" not in code
    finally:
        plt.close(fig)


def test_shaded_negative_and_zero_height_bars() -> None:
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    try:
        ax.bar3d([0, 2, 4], [0, 0, 0], [0, 0, 0], [1, -1, 1], 1, [0, -2, 3])
        code = makintikz.get_tikz_code(figure=fig)
        assert r"\addplot3" in code
        assert "(5, 1, 3)" in code
        assert "(1, 1, -2)" in code
    finally:
        plt.close(fig)


def test_surface_global_alpha_with_edges() -> None:
    x, y = np.meshgrid(np.arange(3), np.arange(3))
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    try:
        ax.plot_surface(x, y, x + y, alpha=0.55, edgecolor="blue")
        code = makintikz.get_tikz_code(figure=fig)
        assert "opacity=0.55" in code
        assert "draw opacity=0.55" not in code
    finally:
        plt.close(fig)


def test_surface_fully_transparent_faces() -> None:
    x, y = np.meshgrid(np.arange(3), np.arange(3))
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    try:
        colors = np.ones((3, 3, 4))
        colors[0, 0, -1] = 0
        ax.plot_surface(x, y, x + y, facecolors=colors, shade=False, edgecolor="none")
        # plot_surface sets edgecolors from facecolors; disable those explicitly.
        ax.collections[0].set_edgecolor("none")
        code = makintikz.get_tikz_code(figure=fig)
        assert "(0, 0, 0)" not in code
        assert "(2, 2, 4)" in code
    finally:
        plt.close(fig)


def test_surface_dashed_edges() -> None:
    x, y = np.meshgrid(np.arange(3), np.arange(3))
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    try:
        ax.plot_surface(x, y, x + y, edgecolor="red", linestyle="--")
        code = makintikz.get_tikz_code(figure=fig)
        assert "draw=red" in code
        assert "dash pattern=" in code
    finally:
        plt.close(fig)


def test_surface_transparent_fill_and_visible_edges() -> None:
    x, y = np.meshgrid(np.arange(3), np.arange(3))
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    try:
        ax.plot_surface(x, y, x + y, color=(1, 0, 0, 0), edgecolor="blue", shade=False)
        code = makintikz.get_tikz_code(figure=fig)
        assert "fill opacity=0" in code
        assert "draw=blue" in code
    finally:
        plt.close(fig)


def test_surface_all_transparent() -> None:
    x, y = np.meshgrid(np.arange(3), np.arange(3))
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    try:
        ax.plot_surface(x, y, x + y, alpha=0, edgecolor="none")
        assert r"\addplot3" not in makintikz.get_tikz_code(figure=fig)
    finally:
        plt.close(fig)


def test_triangulated_surface() -> None:
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    try:
        ax.plot_trisurf([0, 1, 0, 1], [0, 0, 1, 1], [0, 1, 1, 2], color="red", shade=False)
        code = makintikz.get_tikz_code(figure=fig)
        assert "vertex count=3" in code
        assert code.count("[color=red]") == 6  # noqa: PLR2004
    finally:
        plt.close(fig)
