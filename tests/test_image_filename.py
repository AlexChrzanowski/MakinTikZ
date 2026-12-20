"""Regression coverage for underscore-containing image filenames."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pytest
from PIL import Image

import makintikz


@pytest.mark.parametrize("stem", ["image_with_underscores", "my plot_a", "café_test"])
def test_image_filename(tmp_path: Path, stem: str) -> None:
    fig, ax = plt.subplots()
    try:
        ax.imshow(np.arange(4).reshape(2, 2))
        target = tmp_path / f"{stem}.tex"
        makintikz.save(target, figure=fig)
        code = target.read_text()
        filename = f"{stem}-000.png"
        assert "{" + filename + "}" in code
        if stem != "image_with_underscores":
            assert r"includegraphics cmd=\includegraphics" in code
        with Image.open(tmp_path / filename) as image:
            assert image.size == (2, 2)
    finally:
        plt.close(fig)
