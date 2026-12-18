"""Regression coverage for underscore-containing image filenames."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

import makintikz


def test_image_filename(tmp_path: Path) -> None:
    fig, ax = plt.subplots()
    try:
        ax.imshow(np.arange(4).reshape(2, 2))
        target = tmp_path / "image_with_underscores.tex"
        makintikz.save(target, figure=fig)
        code = target.read_text()
        filename = "image_with_underscores-000.png"
        assert "{" + filename + "}" in code
        with Image.open(tmp_path / filename) as image:
            assert image.size == (2, 2)
    finally:
        plt.close(fig)
