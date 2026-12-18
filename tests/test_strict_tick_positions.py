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
        code = makintikz.get_tikz_code(figure=fig, strict=strict)
        assert f"tick pos={side}" in code
        if strict:
            anchor = "south" if side == "right" else "north"
            assert f"xticklabel style={{inner sep=0pt, yshift=0pt, anchor={anchor}}}" in code
        if strict and side == "right":
            assert "xticklabel pos=upper" in code
            assert "yticklabel pos=upper" in code
    finally:
        plt.close(fig)
