"""Regression coverage for image artist opacity."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pytest

import makintikz


@pytest.mark.parametrize("alpha", [0.0, 0.4, 1.0, None])
def test_image_scalar_opacity(tmp_path: Path, alpha: float | None) -> None:
    fig, ax = plt.subplots()
    try:
        ax.imshow(np.ones((2, 2, 3)), alpha=alpha)
        code = makintikz.get_tikz_code(figure=fig, filepath=tmp_path / "image.tex")
        if alpha in (None, 1.0):
            assert "[forget plot] graphics" in code
        else:
            assert f"[forget plot, opacity={alpha:g}] graphics" in code
    finally:
        plt.close(fig)
