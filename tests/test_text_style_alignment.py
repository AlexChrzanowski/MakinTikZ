"""Regression coverage for supported Matplotlib text styles."""

import matplotlib.pyplot as plt
import pytest

import makintikz


@pytest.mark.parametrize(("style", "expected"), [("oblique", r"\slshape"), ("italic", r"\itshape")])
def test_text_fontstyle(style: str, expected: str) -> None:
    fig, ax = plt.subplots()
    try:
        ax.text(0.5, 0.5, "label", fontstyle=style)
        assert expected in makintikz.get_tikz_code(figure=fig)
    finally:
        plt.close(fig)


@pytest.mark.parametrize(
    ("ha", "expected"), [("left", "mid west"), ("center", "mid"), ("right", "mid east")]
)
def test_center_baseline_alignment(ha: str, expected: str) -> None:
    fig, ax = plt.subplots()
    try:
        ax.text(0.5, 0.5, "label", ha=ha, va="center_baseline")
        assert f"anchor={expected}" in makintikz.get_tikz_code(figure=fig)
    finally:
        plt.close(fig)
