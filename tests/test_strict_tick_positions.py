"""Regression coverage for tick sides in strict exports."""

import matplotlib.pyplot as plt
import pytest

import makintikz


@pytest.mark.parametrize("strict", [False, True])
@pytest.mark.parametrize("side", ["left", "right"])
def test_tick_positions(*, strict: bool, side: str) -> None:
    fig, ax = plt.subplots()
    try:
        ax.plot([0, 1], [0, 1])
        if side == "right":
            ax.xaxis.tick_top()
            ax.yaxis.tick_right()
        assert f"tick pos={side}" in makintikz.get_tikz_code(figure=fig, strict=strict)
    finally:
        plt.close(fig)
