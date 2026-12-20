"""A one-point scatter collection must export its offset, not its marker path."""

import matplotlib.pyplot as plt
import numpy as np
import pytest

import makintikz


def test_single_point_export() -> None:
    fig, ax = plt.subplots()
    try:
        ax.scatter([0.5, 0.3, 0.2], [0.2, 0.3, 0.5], s=10, color="red")
        ax.scatter([0.4], [0.4], s=10, color="blue")
        code = makintikz.get_tikz_code(figure=fig)
        assert any(row.split()[:2] == ["0.4", "0.4"] for row in code.splitlines())
        expected_collections = 2
        assert code.count("only marks") == expected_collections
    finally:
        plt.close(fig)


@pytest.mark.parametrize("case", ["masked", "nan", "mapped", "cleared"])
def test_single_marker_edge_cases(case: str) -> None:
    fig, ax = plt.subplots()
    try:
        if case == "masked":
            ax.scatter(np.ma.array([0.4], mask=[True]), [0.4])
        elif case == "nan":
            ax.scatter([np.nan], [0.4])
        elif case == "mapped":
            ax.scatter([0.4], [0.4], c=[0.7], vmin=0, vmax=1)
        else:
            ax.scatter([0.4], [0.4]).set_sizes([])
        code = makintikz.get_tikz_code(figure=fig)
        if case in {"masked", "nan"}:
            assert r"\addplot" not in code
        else:
            assert "only marks" in code
            assert "0.4 0.4" in code
        if case == "mapped":
            assert "point meta min=0" in code
            assert "point meta max=1" in code
            assert "meta=colordata" in code
            assert "scatter/@pre marker code" not in code
    finally:
        plt.close(fig)
