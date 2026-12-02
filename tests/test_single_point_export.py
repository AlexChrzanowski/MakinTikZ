"""A one-point scatter collection must export its offset, not its marker path."""

import matplotlib.pyplot as plt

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
