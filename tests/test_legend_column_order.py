"""Regression for column-major two-column legends."""

import matplotlib.pyplot as plt
import pytest

import makintikz


@pytest.mark.parametrize("count", [4, 5])
@pytest.mark.parametrize("strict", [False, True])
def test_legend_column_order(count: int, *, strict: bool) -> None:
    fig, ax = plt.subplots()
    try:
        for index in range(count):
            ax.plot([0, 1], [index, index + 1], label=f"Series {index}")
        ax.legend(ncols=2)
        code = makintikz.get_tikz_code(figure=fig, strict=strict)
        assert ("transpose legend" in code) == strict
        assert f"legend columns={(count + 1) // 2 if strict else 2}" in code
        assert code.count(r"\addlegendentry") == count
    finally:
        plt.close(fig)
