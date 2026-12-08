"""Regression tests for the projected aspect of three-dimensional axes."""

from typing import TYPE_CHECKING, cast

import matplotlib.pyplot as plt
import pytest

import makintikz

if TYPE_CHECKING:
    from mpl_toolkits.mplot3d import Axes3D


@pytest.mark.parametrize(
    ("aspect", "expected"),
    [(None, "1 1 0.75"), ((2, 4, 1), "0.5 1 0.25"), ((1, 1, 1), "1 1 1")],
)
def test_3d_box_aspect(aspect: tuple[int, int, int] | None, expected: str) -> None:
    fig = plt.figure(figsize=(9, 4))
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    if aspect is not None:
        ax.set_box_aspect(aspect)
    ax.plot([0, 8], [0, 2], [0, 1])
    ax.view_init(elev=35, azim=-50)
    code = makintikz.get_tikz_code(figure=fig)
    plt.close(fig)

    assert f"plot box ratio={expected}" in code
    assert "scale only axis" in code
    assert "view={40}{35}" in code
    assert "width={min((9in),(4in)/" in code
    assert "height={min((4in),(9in)*" in code


def test_2d_box_aspect_unchanged() -> None:
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    code = makintikz.get_tikz_code(figure=fig)
    plt.close(fig)
    assert "plot box ratio=" not in code
    assert "scale only axis" not in code


def test_3d_projection_dimensions() -> None:
    fig = plt.figure()
    ax = cast("Axes3D", fig.add_subplot(projection="3d"))
    ax.plot([0, 10], [0, 2], [0, 1])
    ax.view_init(elev=0, azim=-90)
    ax.set_box_aspect((2, 3, 1))
    code = makintikz.get_tikz_code(figure=fig, axis_width=r"\linewidth")
    plt.close(fig)

    # Looking straight along Y, only the X and Z extents are visible.
    assert r"width=\linewidth" in code
    assert r"height={0.5*(\linewidth)}" in code
