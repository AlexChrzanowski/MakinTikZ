"""Regression coverage for independent annotation coordinate systems."""

import matplotlib.pyplot as plt
import pytest

import makintikz


@pytest.mark.parametrize(
    ("xycoords", "textcoords", "target", "label"),
    [
        ("data", "axes fraction", "(axis cs:0.2,0.3)", "(rel axis cs:0.7,0.8)"),
        ("axes fraction", "data", "(rel axis cs:0.2,0.3)", "(axis cs:0.7,0.8)"),
        ("axes fraction", "axes fraction", "(rel axis cs:0.2,0.3)", "(rel axis cs:0.7,0.8)"),
    ],
)
def test_annotation_coordinate_systems(
    xycoords: str, textcoords: str, target: str, label: str
) -> None:
    fig, ax = plt.subplots()
    try:
        ax.annotate(
            "label",
            (0.2, 0.3),
            xycoords=xycoords,
            xytext=(0.7, 0.8),
            textcoords=textcoords,
            arrowprops={"arrowstyle": "->"},
        )
        code = makintikz.get_tikz_code(figure=fig)
        assert f"(makintikzannotation) -- {target}" in code
        assert code.index("name=makintikzannotation") < code.index(
            f"(makintikzannotation) -- {target}"
        )
        assert f"{label} node" in code
    finally:
        plt.close(fig)
