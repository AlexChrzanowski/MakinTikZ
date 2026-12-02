"""Verify mapped scatter exports do not depend on prior rendering."""

from io import BytesIO

import matplotlib.pyplot as plt
import pytest

import makintikz


@pytest.mark.parametrize("edgecolors", ["face", "black", "none"])
def test_savefig_stability(edgecolors: str) -> None:
    fig, ax = plt.subplots()
    try:
        ax.scatter([1, 2, 3], [3, 2, 1], c=[1, 2, 3], edgecolors=edgecolors)
        before = makintikz.get_tikz_code(figure=fig)
        fig.savefig(BytesIO(), format="png")
        after = makintikz.get_tikz_code(figure=fig)
        assert before == after
    finally:
        plt.close(fig)
