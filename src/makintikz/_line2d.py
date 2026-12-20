from __future__ import annotations

import contextlib
import datetime as dt
import re
from collections.abc import Iterable, Sized
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast

import numpy as np
from matplotlib.container import ErrorbarContainer
from matplotlib.dates import num2date
from matplotlib.projections import PolarAxes

from . import _color as mycol
from . import _files
from . import _path as mypath
from ._markers import _mpl_marker2pgfp_marker
from ._util import _common_texification, get_legend_text, has_legend, transform_to_data_coordinates

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.collections import LineCollection
    from matplotlib.lines import Line2D
    from mpl_toolkits.mplot3d.art3d import Line3D

    from ._tikzdata import TikzData


@dataclass
class MarkerData:
    marker: str | None
    mark_options: list
    fc: (
        str
        | tuple[float, float, float]
        | tuple[float, float, float, float]
        | tuple[str | tuple[float, float, float], float]
        | tuple[tuple[float, float, float, float], float]
        | None
    ) = None  # facecolor
    ec: (
        str
        | tuple[float, float, float]
        | tuple[float, float, float, float]
        | tuple[str | tuple[float, float, float], float]
        | tuple[tuple[float, float, float, float], float]
        | None
    ) = None  # edgecolor
    lc: (
        str
        | tuple[float, float, float]
        | tuple[float, float, float, float]
        | tuple[str | tuple[float, float, float], float]
        | tuple[tuple[float, float, float, float], float]
        | None
    ) = None  # linecolor


def draw_line2d(data: TikzData, obj: Line2D) -> list[str]:
    r"""Returns the PGFPlots code for a Line2D environment.

    If line is of length 0, do nothing.  Otherwise, an empty \addplot table will be
    created, which will be interpreted as an external data source in either the file
    '' or '.tex'.  Instead, render nothing.
    """
    # 3D cap lines may have no projected x data until the first canvas draw.
    obj_xdata = obj.get_data_3d()[0] if hasattr(obj, "get_data_3d") else obj.get_xdata()
    xdata = (
        obj_xdata
        if isinstance(obj_xdata, Iterable) and isinstance(obj_xdata, Sized)
        else [obj_xdata]
    )

    if len(xdata) == 0 or obj.axes is None:
        return []

    primitive_legend = obj.axes.get_legend()

    # Get several plot options
    addplot_options = _get_line2d_options(data, obj)
    # Check if a line is in a legend and forget it if not.
    # Fixes <https://github.com/nschloe/tikzplotlib/issues/167>.

    if _is_errorbar_main_line(obj):
        legend_text = _get_errorbar_legend_text(obj)
    else:
        legend_text = get_legend_text(obj)

    if legend_text is None and obj.axes is not None and has_legend(obj.axes):
        addplot_options.append("forget plot")

    # If the axes is Polar, then interpret the data points as radians
    # The matplotlib object stores the data as radians, but PGFPlots by default
    # prefers degrees.
    if isinstance(obj.axes, PolarAxes):
        addplot_options.append("data cs=polarrad")
    is_3d = hasattr(obj, "get_data_3d")

    # process options
    content = ["\\addplot3 "] if is_3d else ["\\addplot "]
    if addplot_options:
        opts = ", ".join(addplot_options)
        content.append(f"[{opts}]\n")

    content += _table(data, obj)

    if legend_text is not None and primitive_legend is not None:
        content.append(f"\\addlegendentry{{{_common_texification(legend_text)}}}\n")
    elif legend_text is not None and primitive_legend is None:
        content.append(f"\\label{{{_common_texification(legend_text) + '_plot'}}}\n")

    return content


def _get_line2d_options(data: TikzData, obj: Line2D) -> list[str]:
    addplot_options = []
    line_width: str | None

    if _is_errorbar_main_line(obj):
        ff = data.float_format
        line_width = f"line width={obj.get_linewidth():{ff}}pt"
    else:
        line_width = mypath.mpl_linewidth2pgfp_linewidth(data, obj.get_linewidth())
    if line_width:
        addplot_options.append(line_width)
    line_xcolor = _get_linecolor_line2d(data, obj)
    addplot_options.append(line_xcolor)
    drawstyle = _get_drawstyle_line2d(obj)
    if drawstyle is not None:
        addplot_options.append(drawstyle)
    alpha = obj.get_alpha()
    if alpha is not None:
        addplot_options.append(f"opacity={alpha}")
    linestyle = mypath.mpl_linestyle2pgfplots_linestyle(data, obj.get_linestyle(), line=obj)
    if linestyle is not None and linestyle != "solid":
        addplot_options.append(linestyle)

    marker_face_color = obj.get_markerfacecolor()
    marker_edge_color = obj.get_markeredgecolor()

    is_filled = marker_face_color is not None and not (
        isinstance(marker_face_color, str) and marker_face_color.lower() == "none"
    )
    mpl_marker = obj.get_marker()
    if not isinstance(mpl_marker, str):
        raise NotImplementedError
    marker, extra_mark_options = _mpl_marker2pgfp_marker(data, mpl_marker, is_filled=is_filled)
    if marker:
        _marker(
            data,
            obj,
            MarkerData(
                marker=marker,
                mark_options=extra_mark_options,
                fc=marker_face_color,
                ec=marker_edge_color,
                lc=line_xcolor,
            ),
            addplot_options,
            line_width,
        )

    if marker and linestyle is None:
        addplot_options.append("only marks")

    return addplot_options


def _get_linecolor_line2d(data: TikzData, obj: Line2D) -> str:
    color = obj.get_color()
    return mycol.mpl_color2xcolor(data, color)[0]


def _get_errorbar_legend_text(obj: Line2D) -> str | None:
    axes = obj.axes
    if axes is None:
        return None

    legend = axes.get_legend()
    if legend is None:
        return None

    handles, _ = cast("Axes", axes).get_legend_handles_labels()
    legend_texts = [text.get_text() for text in legend.texts]

    for index, handle in enumerate(handles):
        if not isinstance(handle, ErrorbarContainer):
            continue

        with contextlib.suppress(AttributeError, IndexError, TypeError):
            if handle.lines[0] is obj and index < len(legend_texts):
                return legend_texts[index]

    return None


def _is_errorbar_main_line(obj: Line2D) -> bool:
    axes = obj.axes
    if axes is None:
        return False
    for container in axes.containers:
        if not isinstance(container, ErrorbarContainer):
            continue
        with contextlib.suppress(AttributeError, IndexError, TypeError):
            if container.lines[0] is obj:
                return True
    return False


def _get_drawstyle_line2d(obj: Line2D) -> str | None:
    drawstyle = obj.get_drawstyle()
    if drawstyle in [None, "default"]:
        return None
    if drawstyle == "steps-mid":
        return "const plot mark mid"
    if drawstyle in ["steps-pre", "steps"]:
        return "const plot mark right"
    if drawstyle == "steps-post":
        return "const plot mark left"
    msg = f"Unknown drawstyle '{drawstyle}'."
    raise NotImplementedError(msg)


def draw_linecollection(data: TikzData, obj: LineCollection) -> list[str]:
    """Returns Pgfplots code for a number of patch objects."""
    content = []

    obj.update_scalarmappable()

    edgecolors = obj.get_edgecolors()  # type: ignore[attr-defined]
    linestyles = obj.get_linestyles()  # type: ignore[attr-defined]
    linewidths = obj.get_linewidths()  # type: ignore[attr-defined]
    paths = obj.get_paths()

    for i, path in enumerate(paths):
        # Skip segments with NaN vertices (e.g. error bars on a NaN data point).
        # Matplotlib itself doesn't render these, so we shouldn't emit broken
        # `\path [...];` commands with no coordinates for them either.
        if np.any(np.isnan(path.vertices)):
            continue

        color = edgecolors[i % len(edgecolors)]
        style = linestyles[i % len(linestyles)]
        # Ensure that if style is a tuple, that first element is a float
        if isinstance(style, tuple):
            style = (float(style[0]), style[1])
        width = float(linewidths[i % len(linewidths)])

        options = mypath.get_draw_options(
            data, mypath.LineData(obj=obj, ec=color, ls=style, lw=width)
        )
        # LineCollection linewidths are specified in points by Matplotlib.
        # Use explicit pt values here so users get the same visual width they set,
        # instead of the generic Line2D semantic width mapping.
        width_keywords = {
            "ultra thin",
            "very thin",
            "semithick",
            "thick",
            "very thick",
            "ultra thick",
        }
        options = [
            opt
            for opt in options
            if not opt.startswith("line width=") and opt not in width_keywords
        ]
        ff = data.float_format
        options.append(f"line width={width:{ff}}pt")

        cont, _ = mypath.draw_path(data, path, draw_options=options, simplify=False)
        content.append(cont + "\n")

    return content


def _marker(
    data: TikzData,
    obj: Line2D,
    marker_data: MarkerData,
    addplot_options: list[str],
    line_width: str | None,
) -> None:
    if marker_data.marker is None:
        msg = "Marker must be set."
        raise ValueError(msg)
    addplot_options.append("mark=" + marker_data.marker)

    pgf_size = _marker_size(data, obj, addplot_options)
    _marker_every(data, obj, addplot_options)
    marker_controls = [line_width, pgf_size]
    _marker_options(data, obj, marker_data, addplot_options, marker_controls)


def _marker_size(
    data: TikzData,
    obj: Line2D,
    addplot_options: list[str],
) -> float:
    mark_size = obj.get_markersize()
    if mark_size:
        ff = data.float_format
        # Only scale down Matplotlib's '.' point marker; keep existing 0.5x scaling for others
        is_dot = obj.get_marker() == "."
        scale = 0.25 if is_dot else 0.5
        pgf_size = scale * mark_size
        addplot_options.append(f"mark size={pgf_size:{ff}}")

    return pgf_size


def _marker_every(data: TikzData, obj: Line2D, addplot_options: list[str]) -> None:
    mark_every = obj.get_markevery()
    if mark_every:
        if isinstance(mark_every, (int, float)):
            addplot_options.append(f"mark repeat={mark_every:d}")
        elif isinstance(mark_every, slice):
            raise NotImplementedError
        else:
            # python starts at index 0, pgfplots at index 1
            pgf_marker = [1 + m for m in mark_every]
            addplot_options.append("mark indices = {" + ", ".join(map(str, pgf_marker)) + "}")

            if obj.axes is not None and obj.axes.get_legend() is not None:
                data.current_axis_options.add("legend image post style={mark indices={}}")


def _marker_options(
    data: TikzData,
    obj: Line2D,
    marker_data: MarkerData,
    addplot_options: list[str],
    marker_controls: list[Any],
) -> None:
    mark_options = ["solid"]
    mark_options += marker_data.mark_options
    if marker_data.fc is None or (isinstance(marker_data.fc, str) and marker_data.fc == "none"):
        mark_options.append("fill opacity=0")
    else:
        face_xcolor, _ = mycol.mpl_color2xcolor(data, marker_data.fc)
        if face_xcolor != marker_data.lc:
            mark_options.append("fill=" + face_xcolor)

    face_and_edge_have_equal_color = marker_data.ec == marker_data.fc
    # Sometimes, the colors are given as arrays. Collapse them into a
    # single boolean.
    if isinstance(face_and_edge_have_equal_color, Iterable):
        face_and_edge_have_equal_color = all(face_and_edge_have_equal_color)

    if not face_and_edge_have_equal_color and marker_data.ec is not None:
        draw_xcolor, _ = mycol.mpl_color2xcolor(data, marker_data.ec)
        if draw_xcolor != marker_data.lc:
            mark_options.append("draw=" + draw_xcolor)

    if data.strict and marker_controls[0]:
        linewidth_list = re.findall("[0-9]+[.]*[0-9]*", marker_controls[0])
        if linewidth_list and float(linewidth_list[0]) > marker_controls[1]:
            mark_options.append("line width=0pt")

    if isinstance(obj.axes, PolarAxes):
        container = obj.axes.containers[0]
        error_points = getattr(container[0], "_x", [])

        xdata = _get_xy_data(data, obj)[0]
        rotation = np.degrees(xdata[0])
        if xdata in error_points:
            # An error bar is radial if the Line2D caps match the angle of the error marker
            # Then rotate the marker 90 more degrees to be perpendicular to the radial axis
            rotation += 90
        mark_options.append("rotate=" + str(rotation))

    opts = ",".join(mark_options)
    addplot_options.append(f"mark options={{{opts}}}")


# Minimum number of points required before externalizing table data to a .dat file
# when externalize_tables=True (avoids creating separate files for tiny 1-2 row tables).
MIN_EXTERN_LENGTH = 3
DATE_FMT = "%Y-%m-%d %H:%M"


def _table(data: TikzData, obj: Line2D) -> list[str]:
    is_3d = hasattr(obj, "get_data_3d")

    if is_3d:
        plot_table, opts, n_points = _process_3d_table(data, obj)
    else:
        plot_table, opts, n_points = _process_2d_table(data, obj)

    if data.table_row_sep != "\n":
        opts.append("row sep=" + data.table_row_sep.strip())

    content = []
    if data.externalize_tables and n_points >= MIN_EXTERN_LENGTH:
        filepath, rel_filepath = _files.new_filepath(data, "table", ".dat")
        with filepath.open("w") as f:
            # No encoding handling required: plot_table is only ASCII
            f.write("".join(plot_table))

        if data.externals_search_path is not None:
            esp = data.externals_search_path
            opts.append(f"search path={{{esp}}}")

        opts_str = ("[" + ",".join(opts) + "] ") if len(opts) > 0 else ""
        posix_filepath = rel_filepath.as_posix()
        content.append(f"table {{{opts_str}}}{{{posix_filepath}}};\n")
    else:
        if len(opts) > 0:
            opts_str = ",".join(opts)
            content.append(f"table [{opts_str}] {{%\n")
        else:
            content.append("table {%\n")
        content.extend(plot_table)
        content.append("};\n")

    return content


def _process_3d_table(data: TikzData, obj: Line3D) -> tuple[list[str], list[str], int]:
    xdata, ydata, zdata = _get_xyz_data(obj)

    has_nans = not (
        np.all(np.isfinite(xdata)) and np.all(np.isfinite(ydata)) and np.all(np.isfinite(zdata))
    )
    if has_nans:
        data.current_axis_options.add("unbounded coords=jump")

    ff = data.float_format
    sep = data.table_row_sep
    plot_table = [
        f"{x:{ff}} {y:{ff}} {z:{ff}}{sep}" for x, y, z in zip(xdata, ydata, zdata, strict=True)
    ]
    return plot_table, [], len(xdata)


def _process_2d_table(data: TikzData, obj: Line2D) -> tuple[list[str], list[str], int]:
    xdata, ydata = _get_xy_data(data, obj)
    ydata_mask = _get_ydata_mask(obj)

    ydata[ydata_mask] = np.nan

    if np.any(ydata_mask) or not np.all(np.isfinite(ydata)):
        data.current_axis_options.add("unbounded coords=jump")

    is_datetime = len(xdata) > 0 and isinstance(xdata[0], dt.datetime)

    if is_datetime:
        xdata = np.array([date.strftime(DATE_FMT) for date in xdata])
        xformat = ""
        col_sep = ","
        opts = ["header=false", "col sep=comma"]
        _configure_datetime_axis(data)
    else:
        opts = []
        xformat = data.float_format
        col_sep = " "

    ff = data.float_format
    sep = data.table_row_sep
    plot_table = [f"{x:{xformat}}{col_sep}{y:{ff}}{sep}" for x, y in zip(xdata, ydata, strict=True)]
    return plot_table, opts, len(xdata)


def _configure_datetime_axis(data: TikzData) -> None:
    if data.current_mpl_axes is None:
        msg = "Matplotlib axes should be set to get the x-axis limits."
        raise ValueError(msg)

    xmin, xmax = data.current_mpl_axes.get_xlim()
    mindate = num2date(xmin).strftime(DATE_FMT)
    maxdate = num2date(xmax).strftime(DATE_FMT)

    data.current_axis_options = {
        opt
        for opt in data.current_axis_options
        if not opt.startswith(("xmin", "xtick=", "xticklabels="))
    }
    data.current_axis_options.add("date coordinates in=x")
    data.current_axis_options.add(f"xmin={mindate}, xmax={maxdate}")


def _get_xy_data(data: TikzData, obj: Line2D) -> tuple[np.ndarray, np.ndarray]:
    # get_xydata() always gives float data, no matter what
    xy = obj.get_xydata()
    if isinstance(xy, np.ndarray):
        xdata, ydata = xy.T
    else:
        msg = "xy data must be a numpy array."
        raise TypeError(msg)

    # get_{x,y}data gives datetime or string objects if so specified in the plotter
    xdata_alt = obj.get_xdata()
    xdata_iterable: list[Any] = list(xdata_alt) if isinstance(xdata_alt, Iterable) else [xdata_alt]

    ff = data.float_format

    if isinstance(xdata_iterable[0], dt.datetime):
        xdata = np.array(xdata_iterable)
    else:
        if isinstance(xdata_iterable[0], str):
            # Remove old xtick,xticklabels (if any).
            data.current_axis_options = {
                option
                for option in data.current_axis_options
                if not option.startswith(("xtick=", "xticklabels="))
            }
            data.current_axis_options.update(
                [
                    "xtick={{{}}}".format(",".join([f"{x:{ff}}" for x in xdata])),
                    "xticklabels={{{}}}".format(",".join([str(x) for x in xdata_iterable])),
                ]
            )
        xdata, ydata = transform_to_data_coordinates(obj, xdata, ydata)[:2]

    # matplotlib allows plotting of data containing `astropy.units`, but they will break
    # the formatted string here. Try to strip the units from the data.
    xdata = getattr(xdata, "value", xdata)
    ydata = getattr(ydata, "value", ydata)

    return xdata, ydata


def _get_ydata_mask(obj: Line2D) -> np.ndarray:
    ydata = obj.get_ydata()
    if not hasattr(ydata, "mask"):
        return np.array([], dtype=bool)
    ydata_mask = ydata.mask
    if isinstance(ydata_mask, np.bool_) and not ydata_mask:
        return np.array([], dtype=bool)
    if callable(ydata_mask):
        # pandas.Series have the method mask
        # https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.Series.mask.html
        return np.array([], dtype=bool)
    return ydata_mask


def _get_xyz_data(obj: Line3D) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    xdata, ydata, zdata = (np.asarray(a, dtype=float) for a in obj.get_data_3d())

    # Strip Astropy / Pint units if present
    with contextlib.suppress(AttributeError):
        xdata = getattr(xdata, "value", xdata)
    with contextlib.suppress(AttributeError):
        ydata = getattr(ydata, "value", ydata)
    with contextlib.suppress(AttributeError):
        zdata = getattr(zdata, "value", zdata)

    return xdata, ydata, zdata
