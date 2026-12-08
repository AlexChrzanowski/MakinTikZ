"""Convert Matplotlib 3D wireframe meshes to PGFPlots."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from matplotlib.container import ErrorbarContainer

from . import _bar3d, _color, _path

if TYPE_CHECKING:
    from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection

    from ._tikzdata import TikzData

ARRAY_DIMENSIONS = 2
RGB_CHANNELS = 3
RGBA_CHANNELS = 4
MIN_SEGMENT_POINTS = 2


def _normalize_color_cycle(values: np.ndarray | list | tuple) -> list:
    """Normalize Matplotlib color values to one list entry per segment."""
    if values is None:
        return []

    array = np.asarray(values)
    if array.size == 0:
        return []
    if array.ndim == 0:
        return [array.item()]
    if array.ndim == 1 and array.shape[0] in (3, 4):
        return [array]
    if array.ndim == ARRAY_DIMENSIONS and array.shape[1] in (RGB_CHANNELS, RGBA_CHANNELS):
        return list(array)
    return array.tolist()


def _normalize_scalar_cycle(values: np.ndarray | list | tuple) -> list:
    """Normalize non-color scalar values such as line widths to one entry per segment."""
    if values is None:
        return []

    array = np.asarray(values)
    if array.size == 0:
        return []
    if array.ndim == 0:
        return [array.item()]
    return array.reshape(-1).tolist()


def is_errorbar3d(obj: object) -> bool:
    """Recognize error-bar collections by their container, not their geometry."""
    axes = getattr(obj, "axes", None)
    return axes is not None and any(
        isinstance(container, ErrorbarContainer) and any(obj is line for line in container.lines[2])
        for container in axes.containers
    )


def _line_options(
    data: TikzData, color: np.ndarray | None, width: float | None, style: tuple | None
) -> list[str]:
    """Return line options, or an empty list for an invisible line."""
    options = ["no marks"]
    ff = data.float_format
    if color is not None:
        pgf_color, rgba = _color.mpl_color2xcolor(data, color)
        if rgba[-1] == 0:
            return []
        options.append(f"color={pgf_color}")
        if rgba[-1] != 1:
            options.append(f"opacity={rgba[-1]:{ff}}")
    if width is not None:
        if width <= 0:
            return []
        options.append(f"line width={width:{ff}}pt")
    if style is not None and style[1] is not None:
        linestyle = _path.mpl_linestyle2pgfplots_linestyle(
            data, (float(style[0]), [float(value) for value in style[1]])
        )
        if linestyle:
            options.append(linestyle)
    return options


def draw_mesh3d(data: TikzData, obj: Line3DCollection) -> list[str]:
    """Convert a Line3DCollection into PGFPlots 3D lines."""
    content = []

    segments = getattr(obj, "_segments3d", [])
    errorbar = is_errorbar3d(obj)
    styles = obj.get_linestyles()
    colors = _normalize_color_cycle(obj.get_colors())
    linewidths = _normalize_scalar_cycle(obj.get_linewidths())
    ff = data.float_format

    for i, segment in enumerate(segments):
        points = np.ma.asarray(segment, dtype=float).filled(np.nan).copy()

        if points.ndim != ARRAY_DIMENSIONS or points.shape[1] != RGB_CHANNELS:
            continue

        if len(points) < MIN_SEGMENT_POINTS or not np.isfinite(points).any():
            continue

        # Preserve basic line appearance.
        if errorbar and (not np.isfinite(points).all() or np.all(points == points[0])):
            continue

        color = colors[i % len(colors)] if colors else None
        width = linewidths[i % len(linewidths)] if linewidths else None
        style = styles[i % len(styles)] if styles else None
        options = _line_options(data, color, width, style)
        if not options:
            continue
        if errorbar:
            options.insert(1, "forget plot")
        if not np.isfinite(points).all():
            data.current_axis_options.add("unbounded coords=jump")
            points[~np.isfinite(points).all(axis=1)] = np.nan

        # Each wireframe row/column becomes a 3D plot.
        content.append("\\addplot3 [" + ", ".join(options) + "] coordinates {\n")

        for x, y, z in points:
            content.append(f"({x:{ff}}, {y:{ff}}, {z:{ff}})\n")

        content.append("};\n")

    return content


def _surface_polygons(obj: Poly3DCollection) -> list[np.ndarray]:
    """Read original 3D polygons across Matplotlib storage formats."""
    # Matplotlib 3.11+ stores padded XYZ faces and a per-vertex mask.
    faces = getattr(obj, "_faces", None)
    if faces is not None:
        invalid = np.broadcast_to(getattr(obj, "_invalid_vertices", False), faces.shape[:2])
        return [
            np.asarray(face[~mask], dtype=float) for face, mask in zip(faces, invalid, strict=True)
        ]

    # Matplotlib 3.10 and earlier store homogeneous coordinates and slices.
    vertices = getattr(obj, "_vec", None)
    if vertices is None:
        return []
    return [
        np.asarray(vertices[:3, segment].T, dtype=float)
        for segment in getattr(obj, "_segslices", [])
    ]


def draw_poly3d(data: TikzData, obj: Poly3DCollection) -> list[str]:
    """Dispatch prisms to the bar exporter and other polygons to surfaces."""
    polygons = _surface_polygons(obj)
    if (
        polygons
        and all(points.shape == (4, 3) for points in polygons)
        and _bar3d.is_bar_faces(np.asarray(polygons))
    ):
        obj.update_scalarmappable()
        colors = np.asarray(getattr(obj, "_facecolor3d", []))
        if len(colors) and np.allclose(colors, colors[0]):
            return _bar3d.draw_bar3d(data, obj)
        # Shaded or individually colored bars need per-face colors.
    return draw_surface3d(data, obj)


def draw_surface3d(data: TikzData, obj: Poly3DCollection) -> list[str]:
    """Convert filled 3D polygons into one depth-sorted PGFPlots patch plot."""
    # Resolve colormapped face colors without using the depth-sorted 2D colors.
    obj.update_scalarmappable()
    faces = _normalize_color_cycle(
        obj._facecolors if obj._face_is_mapped else obj._facecolor3d  # noqa: SLF001
    )
    if not faces:
        return []

    edges = _normalize_color_cycle(
        obj._edgecolors if obj._edge_is_mapped else obj._edgecolor3d  # noqa: SLF001
    )
    widths = _normalize_scalar_cycle(obj.get_linewidths())

    def visible(index: int) -> bool:
        return bool(
            faces[index % len(faces)][-1] > 0
            or (
                edges
                and widths
                and edges[index % len(edges)][-1] > 0
                and widths[index % len(widths)] > 0
            )
        )

    polygons = [
        (index, points)
        for index, points in enumerate(_surface_polygons(obj))
        if len(points) >= RGB_CHANNELS and np.isfinite(points).all() and visible(index)
    ]

    if not polygons:
        return []

    # Repeat the final vertex of smaller faces; PGFPlots requires a fixed
    # vertex count, but permits repeated vertices in polygon patches.
    vertex_count = max(len(points) for _, points in polygons)
    data.pgfplots_libs.add("patchplots")
    options = [
        "patch",
        "patch type=polygon",
        f"vertex count={vertex_count}",
        "shader=flat",
        "mesh/color input=explicit",
        "z buffer=sort",
        "draw=none",
    ]
    ff = data.float_format
    _surface_style(data, obj, [faces[index % len(faces)] for index, _ in polygons], options)

    content = ["\\addplot3 [" + ", ".join(options) + "] coordinates {\n"]
    for index, points in polygons:
        color = faces[index % len(faces)]
        # Use RGB metadata for each vertex, retaining Matplotlib's flat
        # per-face colors (including the effects of shading and colormaps).
        pgf_color, _ = _color.mpl_color2xcolor(data, color[:3])
        for i in range(vertex_count):
            x, y, z = points[min(i, len(points) - 1)]
            content.append(f"({x:{ff}}, {y:{ff}}, {z:{ff}}) [color={pgf_color}]\n")

    content.append("};\n")
    return content


def _surface_style(data: TikzData, obj: Poly3DCollection, faces: list, options: list[str]) -> None:
    """Apply uniform face opacity and edge styling to the surface."""
    ff = data.float_format
    if all(color[-1] == faces[0][-1] for color in faces) and faces[0][-1] != 1:
        options.append(f"fill opacity={faces[0][-1]:{ff}}")

    edges = _normalize_color_cycle(
        obj._edgecolors if obj._edge_is_mapped else obj._edgecolor3d  # noqa: SLF001
    )
    widths = _normalize_scalar_cycle(obj.get_linewidths())
    if edges and edges[0][-1] > 0 and widths and widths[0] > 0:
        edge_color, rgba = _color.mpl_color2xcolor(data, edges[0])
        options[options.index("draw=none")] = f"draw={edge_color}"
        options.append(f"line width={widths[0]:{ff}}pt")
        styles = obj.get_linestyles()
        if styles and styles[0][1] is not None:
            offset, pattern = styles[0]
            style = _path.mpl_linestyle2pgfplots_linestyle(
                data, (float(offset), [float(value) for value in pattern])
            )
            if style:
                options.append(style)
        if rgba[-1] != 1:
            fill_opacity = f"fill opacity={rgba[-1]:{ff}}"
            if obj.get_alpha() == rgba[-1] and fill_opacity in options:
                # A collection-wide alpha affects both fill and stroke.
                options[options.index(fill_opacity)] = f"opacity={rgba[-1]:{ff}}"
            else:
                options.append(f"draw opacity={rgba[-1]:{ff}}")
