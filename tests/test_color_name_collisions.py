"""Regression test for distinct RGB values sharing a generated name."""

import matplotlib.pyplot as plt

import makintikz


def test_distinct_rgb_colors_have_distinct_names() -> None:
    fig, ax = plt.subplots()
    try:
        ax.plot([0, 1], [0, 1], color=(1 / 255, 11 / 255, 11 / 255))
        ax.plot([0, 1], [1, 0], color=(11 / 255, 1 / 255, 11 / 255))
        code = makintikz.get_tikz_code(figure=fig)
        assert "{RGB}{1,11,11}" in code
        assert "{RGB}{11,1,11}" in code
        assert "semithick, black11111" in code
        assert "semithick, rgb011001011" in code
    finally:
        plt.close(fig)
