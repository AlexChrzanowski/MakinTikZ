from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence, Sized
from dataclasses import dataclass
from importlib import import_module
from typing import TYPE_CHECKING, Literal, cast

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Subplot
from matplotlib.colorbar import Colorbar
from matplotlib.colors import Colormap, LinearSegmentedColormap, ListedColormap
from matplotlib.projections.polar import PolarAxes
from matplotlib.scale import SymmetricalLogTransform
from matplotlib.ticker import FormatStrFormatter, ScalarFormatter
from mpl_toolkits.axes_grid1.mpl_axes import Axes as AxesGrid
from mpl_toolkits.mplot3d.axes3d import Axes3D

from . import _color
from ._util import _common_texification

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.axis import Axis
    from matplotlib.lines import Line2D

    from ._tikzdata import TikzData


def _first_visible_gridline(gridlines: Iterable[Line2D]) -> Line2D | None:
    for ln in gridlines:
        if ln.get_visible():
            return ln
    return None


def _first_visible_minor_gridline(axis: object) -> Line2D | None:
    for tick in axis.get_minor_ticks():  # type: ignore[attr-defined]
        gl = tick.gridline
        if gl.get_visible():
            return gl
    return None


def _pgf_grid_style_brace_contents(data: TikzData, line: Line2D) -> str | None:
    """Build comma-separated TikZ / PGFPlots style keys for a matplotlib grid Line2D."""
    parts: list[str] = []
    col, _ = _color.mpl_color2xcolor(data, line.get_color())
    if col != "black":
        parts.append(col)
    ls_str = _mpl_linestyle2pgfplots_linestyle(data, line.get_linestyle(), line)
    if ls_str not in (None, "solid"):
        parts.append(str(ls_str))
    if not parts:
        return None
    return ",".join(parts)


def _mpl_linestyle2pgfplots_linestyle(
    data: TikzData,
    line_style: str | tuple[float, Sequence[float] | None],
    line: Line2D | None = None,
) -> str | None:
    """Load linestyle converter lazily to avoid circular imports."""
    path_module = import_module(". _path".replace(" ", ""), package=__package__)
    converter = path_module.mpl_linestyle2pgfplots_linestyle
    return converter(data, line_style, line)


@dataclass
class _AxisGridStyleSpec:
    xyz: str
    has_major: bool
    has_minor: bool
    major_line: Line2D | None
    minor_line: Line2D | None
    orphan_style_line: Line2D | None


def _add_axis_grid_styles(
    data: TikzData,
    spec: _AxisGridStyleSpec,
) -> None:
    """Emit `x grid style` / `y grid style` or per-major/minor styles when they differ.

    When neither major nor minor grid is on, Matplotlib may still expose default `Line2D`
    grid objects; `orphan_style_line` (historically ``lines[0]``) preserves their color /
    linestyle in the output so PGFPlots matches prior makintikz behavior.
    """
    maj_brace = (
        _pgf_grid_style_brace_contents(data, spec.major_line)
        if spec.major_line is not None
        else None
    )
    min_brace = (
        _pgf_grid_style_brace_contents(data, spec.minor_line)
        if spec.minor_line is not None
        else None
    )

    split = (
        spec.has_major
        and spec.has_minor
        and spec.major_line is not None
        and spec.minor_line is not None
        and maj_brace != min_brace
    )

    if split:
        if maj_brace:
            data.current_axis_options.add(
                f"every major {spec.xyz} grid/.append style={{{maj_brace}}}"
            )
        if min_brace:
            data.current_axis_options.add(
                f"every minor {spec.xyz} grid/.append style={{{min_brace}}}"
            )
        return

    if spec.has_major or spec.has_minor:
        unified = maj_brace if spec.has_major else min_brace
        if unified:
            data.current_axis_options.add(f"{spec.xyz} grid style={{{unified}}}")
        return

    if spec.orphan_style_line is not None:
        orphan_brace = _pgf_grid_style_brace_contents(data, spec.orphan_style_line)
        if orphan_brace:
            data.current_axis_options.add(f"{spec.xyz} grid style={{{orphan_brace}}}")


class MyAxes:
    def __init__(self, data: TikzData, obj: Axes) -> None:
        """Returns the PGFPlots code for an axis environment."""
        self.data = data
        self.obj = obj
        self.content: list[str] = []
        self.side_title_content: list[str] = []
        self.is_3d = isinstance(obj, Axes3D)

        # must be instantiated before _setup_standable_colorbar()
        self.is_polar = False

        # Are we dealing with an axis that hosts a colorbar? Skip then, those are
        # treated implicitily by the associated axis. Exception: standalone colorbar
        # (figure has only this axes) must be processed.
        self.is_colorbar = _is_colorbar_heuristic(obj)
        if self.is_colorbar:
            if not _is_standalone_colorbar_figure(obj):
                return
            # Standalone colorbar: run reduced setup
            self._setup_standalone_colorbar()
            return

        # instantiation
        self.nsubplots = 1
        self.subplot_index = 0
        self.is_subplot = False

        if isinstance(obj, Subplot):
            self._subplot()

        if isinstance(obj, AxesGrid):
            self._set_axes_grid()

        if isinstance(obj, PolarAxes):
            self._polar()

        data.current_axis_options = set()  # Reset axis options

        self._set_hide_axis()
        self._set_plot_title()
        self._set_axis_titles()
        xlim, ylim, _zlim = self._set_axis_limits()
        self._set_axis_scaling()
        self._set_axis_on_top()
        self._set_axis_dimensions(None if self.is_3d else self._get_aspect_ratio(), xlim, ylim)
        self._set_view()
        self._set_axis_positions()
        self._set_ticks()
        self._set_grid()
        self._set_axis_line_styles()
        self._set_background_color()
        self._set_colorbar()
        self._content_end()

    def _setup_standalone_colorbar(self) -> None:
        """Reduced setup for a figure that contains only a colorbar (no main plot)."""
        self.nsubplots = 1
        self.subplot_index = 0
        self.is_subplot = False

        colorbar = _find_colorbar_for_axes(self.obj)
        if not colorbar:
            return

        self.data.current_axis_options = set()

        xlim, ylim, _ = self._set_axis_limits()

        # Hide the axis box, ticks, and labels completely. The colorbar draws its
        # own ticks and label via colorbar style.
        self.data.current_axis_options.add("axis line style={draw=none}")
        self.data.current_axis_options.add("hide x axis")
        self.data.current_axis_options.add("hide y axis")

        self._set_axis_dimensions(None, xlim, ylim)
        self._set_colorbar()
        self._content_end()

    def _set_hide_axis(self) -> None:
        # check if axes need to be displayed at all
        axis_on = getattr(self.obj, "_axis3don", self.obj.axison) if self.is_3d else self.obj.axison
        if not axis_on:
            self.data.current_axis_options.add("hide x axis")
            self.data.current_axis_options.add("hide y axis")
            if self.is_3d:
                self.data.current_axis_options.add("hide z axis")

    def _set_plot_title(self) -> None:
        title = self.obj.get_title()
        self.data.current_axis_title = title
        if title:
            title = _common_texification(title)
            if "\n" in title:
                title = title.replace("\n", r"\\")
                self.data.current_axis_options.add(r"title style={align=center}")
            self.data.current_axis_options.add(f"title={{{title}}}")

        for loc, anchor in (("left", "base west"), ("right", "base east")):
            side_title = self.obj.get_title(loc=cast("Literal['left', 'right']", loc))
            if side_title:
                side_title = _common_texification(side_title)
                if "\n" in side_title:
                    side_title = side_title.replace("\n", r"\\")
                self.data.current_axis_options.add(
                    "clip=false"
                )  # necessary to allow side titles to be outside the axis box
                self.side_title_content.append(
                    f"\\draw (axis description cs:{0 if loc == 'left' else 1},1) "
                    f"node[anchor={anchor}, align={loc}, inner sep=0pt, "
                    f"yshift=0.3em]{{{side_title}}};\n"
                )

    def _set_axis_titles(self) -> None:
        # Matplotlib will ignore the rotation of axis labels for 3D plots, do the same for PGFPlots

        xlabel = self.obj.get_xlabel()
        if xlabel:
            xlabel = _common_texification(xlabel)

            labelcolor = self.obj.xaxis.label.get_color()

            if labelcolor != "black":
                col, _ = _color.mpl_color2xcolor(self.data, labelcolor)
                self.data.current_axis_options.add(f"xlabel=\\textcolor{{{col}}}{{{xlabel}}}")
            else:
                self.data.current_axis_options.add(f"xlabel={{{xlabel}}}")

            xrotation = self.obj.xaxis.get_label().get_rotation()
            if xrotation != 0:
                self.data.current_axis_options.add(f"xlabel style={{rotate={xrotation - 90}}}")

        ylabel = self.obj.get_ylabel()
        if ylabel:
            ylabel = _common_texification(ylabel)

            labelcolor = self.obj.yaxis.label.get_color()
            if labelcolor != "black":
                col, _ = _color.mpl_color2xcolor(self.data, labelcolor)
                self.data.current_axis_options.add(f"ylabel=\\textcolor{{{col}}}{{{ylabel}}}")
            else:
                self.data.current_axis_options.add(f"ylabel={{{ylabel}}}")

            yrotation = self.obj.yaxis.get_label().get_rotation()

            # The default yrotation for 3D plots (0) is not the same as for 2D plots (90)
            if not self.is_3d and yrotation != 90:  # noqa: PLR2004
                self.data.current_axis_options.add(f"ylabel style={{rotate={yrotation - 90}}}")

        if self.is_3d:
            ax3d = cast("Axes3D", self.obj)
            zlabel = ax3d.get_zlabel()
            if zlabel:
                zlabel = _common_texification(zlabel)

                labelcolor = self.obj.yaxis.label.get_color()
                if labelcolor != "black":
                    col, _ = _color.mpl_color2xcolor(self.data, labelcolor)
                    self.data.current_axis_options.add(f"zlabel=\\textcolor{{{col}}}{{{zlabel}}}")
                else:
                    self.data.current_axis_options.add(f"zlabel={{{zlabel}}}")
            # Do not handle zlabel rotation for 3D plots, Matplotlib ignores zlabel rotation

    def _set_axis_limits(self) -> tuple[list[float], list[float], list[float] | None]:
        ff = self.data.float_format
        xlim = list(self.obj.get_xlim())
        xlim0, xlim1 = sorted(xlim)
        ylim = list(self.obj.get_ylim())
        ylim0, ylim1 = sorted(ylim)
        # Sort the limits so make sure that the smaller of the two is actually *min.
        if hasattr(self, "is_polar") and self.is_polar:
            xlim0 = np.degrees(xlim0)
            xlim1 = np.degrees(xlim1)

        self.data.current_axis_options.add(f"xmin={xlim0:{ff}}, xmax={xlim1:{ff}}")
        if not self.is_polar:
            # If the plot is polar, allow PGFPlots to manage ymax, since polar plots
            # require additional margin in the radius to display tick marks that do not
            # collide with the theta axis.
            self.data.current_axis_options.add(f"ymin={ylim0:{ff}}, ymax={ylim1:{ff}}")

        # When the axis is inverted add additional option
        if xlim != sorted(xlim):
            self.data.current_axis_options.add("x dir=reverse")
        if ylim != sorted(ylim):
            self.data.current_axis_options.add("y dir=reverse")

        zlim = None
        if self.is_3d:
            zlim = list(cast("Axes3D", self.obj).get_zlim())
            zlim0, zlim1 = sorted(zlim)
            self.data.current_axis_options.add(f"zmin={zlim0:{ff}}, zmax={zlim1:{ff}}")
            if zlim != sorted(zlim):
                self.data.current_axis_options.add("z dir=reverse")

        return xlim, ylim, zlim

    def _set_axis_scaling(self) -> None:
        # PGFPlots has no native symlog mode. Transform original data coordinates
        # and provide the inverse so labels and coordinate references remain valid.
        for name, axis in (("x", self.obj.xaxis), ("y", self.obj.yaxis)):
            transform = axis.get_transform()
            if isinstance(transform, SymmetricalLogTransform):
                self.data.current_axis_options.update(_symlog_options(name, transform))
        if self.obj.get_xscale() == "log":
            self.data.current_axis_options.add("xmode=log")
            self.data.current_axis_options.add(
                f"log basis x={{{_try_f2i(self.obj.xaxis._scale.base)}}}"  # type: ignore[attr-defined]  # noqa: SLF001
            )
        if self.obj.get_yscale() == "log":
            self.data.current_axis_options.add("ymode=log")
            self.data.current_axis_options.add(
                f"log basis y={{{_try_f2i(self.obj.yaxis._scale.base)}}}"  # type: ignore[attr-defined]  # noqa: SLF001
            )
        if self.is_3d and cast("Axes3D", self.obj).get_zscale() == "log":
            self.data.current_axis_options.add("zmode=log")
            self.data.current_axis_options.add(
                f"log basis z={{{_try_f2i(self.obj.zaxis._scale.base)}}}"  # type: ignore[attr-defined]  # noqa: SLF001
            )

    def _set_axis_on_top(self) -> None:
        # Possible values for get_axisbelow():
        #   True (zorder = 0.5):   Ticks and gridlines are below all Artists.
        #   'line' (zorder = 1.5): Ticks and gridlines are above patches (e.g.
        #                          rectangles) but still below lines / markers.
        #   False (zorder = 2.5):  Ticks and gridlines are above patches and lines /
        #                          markers.
        if not self.obj.get_axisbelow():
            self.data.current_axis_options.add("axis on top")

    def _get_aspect_ratio(self) -> float | None:
        aspect = self.obj.get_aspect()
        if aspect in ["auto", "normal"]:
            return None  # just take the given width/height values
        if aspect == "equal":
            return 1.0
        return float(aspect)

    def _set_axis_dimensions(
        self, aspect_num: float | None, xlim: list[float], ylim: list[float]
    ) -> None:
        if self.is_3d:
            self._apply_3d_axis_dimensions()
        else:
            self._apply_2d_axis_dimensions(aspect_num, xlim, ylim)

    def _apply_3d_axis_dimensions(self) -> None:
        # Preserve the physical box proportions and fit its orthographic
        # projection into the requested dimensions without stretching it.
        ax = cast("Axes3D", self.obj)
        box_aspect = ax.get_box_aspect()
        if box_aspect is None:
            self._sync_dimension_options()
            return

        ratio = box_aspect / np.max(box_aspect)
        formatted = " ".join(f"{value:.8g}" for value in ratio)
        azim, elev = np.deg2rad([ax.azim + 90, ax.elev])
        projected_width = ratio[0] * abs(np.cos(azim)) + ratio[1] * abs(np.sin(azim))
        projected_height = (ratio[0] * abs(np.sin(azim)) + ratio[1] * abs(np.cos(azim))) * abs(
            np.sin(elev)
        ) + ratio[2] * abs(np.cos(elev))
        height_ratio = f"{projected_height / projected_width:.8g}"

        self.data.current_axis_options.update({f"plot box ratio={formatted}", "scale only axis"})
        width = self.data.axis_width
        height = self.data.axis_height
        if width is None and height is None:
            width, height = r"\axisdefaultwidth", r"\axisdefaultheight"
        if width is not None and height is not None:
            self.data.current_axis_options.update(
                {
                    f"width={{min(({width}),({height})/{height_ratio})}}",
                    f"height={{min(({height}),({width})*{height_ratio})}}",
                }
            )
        elif width is not None:
            self.data.current_axis_options.update(
                {f"width={width}", f"height={{{height_ratio}*({width})}}"}
            )
        elif height is not None:
            self.data.current_axis_options.update(
                {f"height={height}", f"width={{({height})/{height_ratio}}}"}
            )

    def _apply_2d_axis_dimensions(
        self, aspect_num: float | None, xlim: list[float], ylim: list[float]
    ) -> None:
        if aspect_num == 1.0:
            self.data.current_axis_options.add("axis equal image")

        has_width = bool(self.data.axis_width)
        has_height = bool(self.data.axis_height)

        # Infer the missing dimension if exactly one is provided
        if has_width != has_height and aspect_num:
            alpha = aspect_num * (ylim[1] - ylim[0]) / (xlim[1] - xlim[0])
            if self.data.axis_width is not None:
                self.data.axis_height = self._scale_dimension(alpha, self.data.axis_width)
            elif self.data.axis_height is not None:
                self.data.axis_width = self._scale_dimension(1.0 / alpha, self.data.axis_height)

        self._sync_dimension_options()

    def _scale_dimension(self, factor: float, base_dim: str) -> str:
        """Scale a dimension string or LaTeX length variable."""
        return base_dim if factor == 1.0 else f"{factor}*{base_dim}"

    def _sync_dimension_options(self) -> None:
        """Add width and height to current_axis_options if defined."""
        if self.data.axis_width:
            self.data.current_axis_options.add(f"width={self.data.axis_width}")
        if self.data.axis_height:
            self.data.current_axis_options.add(f"height={self.data.axis_height}")

    def _set_axis_positions(self) -> None:
        # In 3D, you are not able to set the positions of the axes. Return
        if self.is_3d:
            return

        yaxis_pos = self.obj.get_yaxis().label_position
        if yaxis_pos == "right":
            # By default, y-axis position is "left"
            # Use axis y line*=right (no arrow) to match matplotlib, which has no axis arrows
            self.data.current_axis_options.add("axis y line*=right")

    def _set_ticks(self) -> None:
        self._get_ticks()
        self._get_tick_style()
        self._get_tick_direction()
        self._set_tick_rotation()
        self._set_tick_positions()

    @staticmethod
    def _get_axis_grid_state(axis: Axis) -> tuple[bool, bool]:
        """Extract (has_major, has_minor) grid visibility across mpl versions."""
        try:
            # mpl 3.3.3+
            return (
                axis._major_tick_kw["gridOn"],  # type: ignore[attr-defined] # noqa: SLF001
                axis._minor_tick_kw["gridOn"],  # type: ignore[attr-defined] # noqa: SLF001
            )
        except KeyError:
            return (
                getattr(axis, "_gridOnMajor", False),
                getattr(axis, "_gridOnMinor", False),
            )

    def _process_axis_grid(self, name: str, axis: Axis, gridlines: list[Line2D]) -> None:
        """Process grid state, options, and styling for a single axis."""
        has_major, has_minor = self._get_axis_grid_state(axis)

        if has_major:
            self.data.current_axis_options.add(f"{name}majorgrids")
        if has_minor:
            self.data.current_axis_options.add(f"{name}minorgrids")

        orphan_line = gridlines[0] if (not has_major and not has_minor and gridlines) else None

        _add_axis_grid_styles(
            self.data,
            _AxisGridStyleSpec(
                xyz=name,
                has_major=has_major,
                has_minor=has_minor,
                major_line=_first_visible_gridline(gridlines) if has_major else None,
                minor_line=_first_visible_minor_gridline(axis) if has_minor else None,
                orphan_style_line=orphan_line,
            ),
        )

    def _set_grid(self) -> None:
        # Don't use get_{x,y}gridlines for gridlines; see discussion on
        # <http://sourceforge.net/p/matplotlib/mailman/message/25169234/>
        # Coordinates of the lines are entirely meaningless, but styles are respected.
        axes: list[tuple[str, Axis, list[Line2D]]] = [
            ("x", self.obj.xaxis, self.obj.get_xgridlines()),
            ("y", self.obj.yaxis, self.obj.get_ygridlines()),
        ]

        if self.is_3d:
            ax3d = cast("Axes3D", self.obj)
            axes.append(("z", ax3d.zaxis, ax3d.get_zgridlines()))

        for name, axis, lines in axes:
            self._process_axis_grid(name, axis, lines)

    def _set_axes_grid(self) -> None:
        # https://github.com/AlexChrzanowski/MakinTikZ/issues/64
        if self.obj.figure is not None:
            axes = [ax for ax in self.obj.figure.get_axes() if type(ax) is type(self.obj)]
            if len(axes) > 1:
                self.is_subplot = True
            else:
                return
        else:
            return

        # locator_cols and locator_rows ensures that plots in the same row/col
        # are not double-counted.
        locator_cols = set()
        locator_rows = set()
        col_size = 0
        row_size = 0

        for ax in axes:
            loc = getattr(ax.get_axes_locator(), "args", None)  # nx, ny, nx1, ny1
            if loc is None:
                continue
            x_coords = (loc[2], loc[0])
            y_coords = (loc[3], loc[1])

            if x_coords not in locator_cols and loc[2] - loc[0] > 0:
                locator_cols.add(x_coords)
                col_size += 1
            if y_coords not in locator_rows and loc[3] - loc[1] > 0:
                locator_rows.add(y_coords)
                row_size += 1

        if not self.data.is_in_groupplot_env:
            group_style = [f"group size={col_size} by {row_size}"]
            group_style.extend(self.data.extra_groupstyle_options)
            options = ["group style={{{}}}".format(", ".join(group_style))]
            self.content.append(self.data.flavor.start("groupplot") + f"[{', '.join(options)}]")
            self.data.is_in_groupplot_env = True
            self.data.pgfplots_libs.add("groupplots")

    def _polar(self) -> None:
        self.is_polar = True
        self.data.pgfplots_libs.add("polaraxis")

    def _set_axis_line_styles(self) -> None:
        default_linewidth = plt.rcParams.get("axes.linewidth", 0.8)

        if self.is_3d:
            # Axes3D stores boundary lines on the individual 3D axis objects
            line = getattr(self.obj.xaxis, "line", None)
            if line is not None:
                axcol = line.get_color()
                linewidth = line.get_linewidth()
            else:
                axcol = plt.rcParams.get("axes.edgecolor", "black")
                linewidth = default_linewidth
        else:
            # Assume that the bottom edge color is the color of the entire box.
            if hasattr(self.obj.spines, "bottom"):
                spine = self.obj.spines["bottom"]
            else:
                spine = self.obj.spines["polar"]

            if spine is not None:
                axcol = spine.get_edgecolor()
                linewidth = spine.get_linewidth()
            else:
                axcol = plt.rcParams.get("axes.edgecolor", "black")
                linewidth = default_linewidth

        col, _ = _color.mpl_color2xcolor(self.data, axcol)

        style_parts = []

        if col != "black":
            style_parts.append(col)

        if not np.isclose(linewidth, default_linewidth):
            style_parts.append(f"line width={linewidth:g}pt")

        if style_parts:
            self.data.current_axis_options.add(f"axis line style={{{','.join(style_parts)}}}")

    def _set_background_color(self) -> None:
        bgcolor = self.obj.get_facecolor()
        col, _ = _color.mpl_color2xcolor(self.data, bgcolor)
        if col != "white":
            self.data.current_axis_options.add(f"axis background/.style={{fill={col}}}")

    def _set_colorbar(self) -> None:
        colorbar = _find_colorbar_for_axes(self.obj)
        if not colorbar:
            return

        colorbar_styles = []

        orientation = colorbar.orientation
        limits = colorbar.mappable.get_clim()

        if orientation == "horizontal":
            self.data.current_axis_options.add("colorbar horizontal")

            colorbar_ticks = colorbar.ax.get_xticks()
            colorbar_ticks_minor = colorbar.ax.get_xticks(minor=True)
            axis_limits = colorbar.ax.get_xlim()

            # In matplotlib, the colorbar color limits are determined by get_clim(), and
            # the tick positions are as usual with respect to {x,y}lim. In PGFPlots,
            # however, they are mixed together.  Hence, scale the tick positions just
            # like {x,y}lim are scaled to clim.
            colorbar_ticks = (colorbar_ticks - axis_limits[0]) / (
                axis_limits[1] - axis_limits[0]
            ) * (limits[1] - limits[0]) + limits[0]
            colorbar_ticks_minor = (colorbar_ticks_minor - axis_limits[0]) / (
                axis_limits[1] - axis_limits[0]
            ) * (limits[1] - limits[0]) + limits[0]
            # Getting the labels via get_* might not actually be suitable:
            # they might not reflect the current state.
            colorbar_ticklabels = colorbar.ax.get_xticklabels()
            colorbar_ticklabels_minor = colorbar.ax.get_xticklabels(minor=True)
            colorbar_styles.extend(_get_ticks(self.data, "x", colorbar_ticks, colorbar_ticklabels))
            colorbar_styles.extend(
                _get_ticks(
                    self.data,
                    "minor x",
                    colorbar_ticks_minor,
                    colorbar_ticklabels_minor,
                )
            )
            # Horizontal colorbar label is on the x-axis
            colorbar_xlabel = colorbar.ax.get_xlabel()
            if colorbar_xlabel:
                colorbar_styles.append("xlabel={" + _common_texification(colorbar_xlabel) + "}")

        elif orientation == "vertical":
            self.data.current_axis_options.add("colorbar")
            colorbar_ticks = colorbar.ax.get_yticks()
            colorbar_ticks_minor = colorbar.ax.get_yticks(minor=True)
            axis_limits = colorbar.ax.get_ylim()

            # In matplotlib, the colorbar color limits are determined by get_clim(), and
            # the tick positions are as usual with respect to {x,y}lim. In PGFPlots,
            # however, they are mixed together.  Hence, scale the tick positions just
            # like {x,y}lim are scaled to clim.
            colorbar_ticks = (colorbar_ticks - axis_limits[0]) / (
                axis_limits[1] - axis_limits[0]
            ) * (limits[1] - limits[0]) + limits[0]
            colorbar_ticks_minor = (colorbar_ticks_minor - axis_limits[0]) / (
                axis_limits[1] - axis_limits[0]
            ) * (limits[1] - limits[0]) + limits[0]

            # Getting the labels via get_* might not actually be suitable:
            # they might not reflect the current state.
            colorbar_ticklabels = colorbar.ax.get_yticklabels()
            colorbar_ylabel = colorbar.ax.get_ylabel()
            colorbar_ticklabels_minor = colorbar.ax.get_yticklabels(minor=True)
            colorbar_styles.extend(_get_ticks(self.data, "y", colorbar_ticks, colorbar_ticklabels))
            colorbar_styles.extend(
                _get_ticks(
                    self.data,
                    "minor y",
                    colorbar_ticks_minor,
                    colorbar_ticklabels_minor,
                )
            )
            colorbar_styles.append("ylabel={" + colorbar_ylabel + "}")
        else:
            msg = f"Orientation must be either 'horizontal' or 'vertical', but is '{orientation}'."
            raise ValueError(msg)

        mycolormap, is_custom_cmap = _mpl_cmap2pgf_cmap(colorbar.mappable.get_cmap(), self.data)
        if is_custom_cmap:
            self.data.current_axis_options.add("colormap=" + mycolormap)
        else:
            self.data.current_axis_options.add("colormap/" + mycolormap)

        ff = self.data.float_format
        self.data.current_axis_options.add(f"point meta min={limits[0]:{ff}}")
        self.data.current_axis_options.add(f"point meta max={limits[1]:{ff}}")

        if colorbar_styles:
            self.data.current_axis_options.add(
                "colorbar style={{{}}}".format(",".join(colorbar_styles))
            )

    def _content_end(self) -> None:
        if self.is_subplot:
            self.content.append("\n\\nextgroupplot")
        elif self.is_polar:
            self.content.append(self.data.flavor.start("polaraxis"))
        else:
            self.content.append(self.data.flavor.start("axis"))

    def get_begin_code(self) -> list[str]:
        if self.data.current_axis_options or self.data.extra_axis_parameters:
            # Apply extra_axis_parameters after defaults so they override (e.g. height=custom
            # overrides height=default). Remove from defaults any option whose key conflicts.
            default_opts = set(self.data.current_axis_options)
            for extra in self.data.extra_axis_parameters:
                if "=" in extra:
                    key = extra.split("=", 1)[0].strip()
                    default_opts = {o for o in default_opts if o.split("=", 1)[0].strip() != key}
            # Output defaults first, then extra (deterministic order to avoid diff churn).
            all_opts = sorted(default_opts) + sorted(self.data.extra_axis_parameters)
            self.content.append("[\n" + ",\n".join(all_opts) + "\n]\n")
        self.content.extend(self.side_title_content)
        return self.content

    def get_end_code(self) -> str:
        if not self.is_subplot:
            if self.is_polar:
                return self.data.flavor.end("polaraxis") + "\n\n"
            return self.data.flavor.end("axis") + "\n\n"

        if self.is_subplot and self.nsubplots == self.subplot_index:
            self.data.is_in_groupplot_env = False
            return self.data.flavor.end("groupplot") + "\n\n"

        return ""

    def _get_ticks(self) -> None:
        force_x_ticklabels = (
            _uses_plain_scalar_tick_format(self.obj, "x") or self.obj.get_xscale() == "symlog"
        )
        force_y_ticklabels = (
            _uses_plain_scalar_tick_format(self.obj, "y") or self.obj.get_yscale() == "symlog"
        )

        # Automatic 3D tick labels depend on the rendered view; preserve
        # PGFPlots' existing formatting unless an explicit formatter is used.
        if self.data.strict and not self.is_3d and not self.is_polar:
            force_x_ticklabels |= _has_decimal_padding(self.obj.get_xticklabels())
            force_y_ticklabels |= _has_decimal_padding(self.obj.get_yticklabels())

        # Limits for plain notation. If the exponent (order of magnitude) of the ticks
        # are below the lower limit or above the upper limit, then uses sci notation.
        powlimits = _get_powerlimits(self.obj)
        self.data.power_limits = powlimits

        if isinstance(self.obj, AxesGrid) and self.data.strict:
            # Forces a redraw of the canvas so all ticks are rendered correctly
            # Otherwise AxesGrid/ImageGrid doesn't return correct tick values/labels
            self.obj.figure.canvas.draw()

        self.data.current_axis_options.update(
            _get_ticks(
                self.data,
                "x" + (" polar" if self.is_polar else ""),
                self.obj.get_xticks(),
                self.obj.get_xticklabels(),
                force_label_required=force_x_ticklabels,
            )
        )
        self.data.current_axis_options.update(
            _get_ticks(
                self.data,
                "y" + (" polar" if self.is_polar else ""),
                self.obj.get_yticks(),
                self.obj.get_yticklabels(),
                force_label_required=force_y_ticklabels,
            )
        )
        if self.is_3d:
            ax3d = cast("Axes3D", self.obj)
            force_z_ticklabels = _uses_plain_scalar_tick_format(self.obj, "z")
            self.data.current_axis_options.update(
                _get_ticks(
                    self.data,
                    "z",
                    ax3d.get_zticks(),
                    ax3d.get_zticklabels(),
                    force_label_required=force_z_ticklabels,
                )
            )
        self.data.current_axis_options.update(
            _get_ticks(
                self.data,
                "minor x" + (" polar" if self.is_polar else ""),
                self.obj.get_xticks(minor=True),
                self.obj.get_xticklabels(minor=True),
            )
        )
        self.data.current_axis_options.update(
            _get_ticks(
                self.data,
                "minor y" + (" polar" if self.is_polar else ""),
                self.obj.get_yticks(minor=True),
                self.obj.get_yticklabels(minor=True),
            )
        )
        if self.is_3d:
            ax3d = cast("Axes3D", self.obj)
            self.data.current_axis_options.update(
                _get_ticks(
                    self.data,
                    "minor z",
                    ax3d.get_zticks(minor=True),
                    ax3d.get_zticklabels(minor=True),
                )
            )

    def _get_tick_style(self) -> None:
        """Gets tick styling options, such as tick color, length, size, and label font size."""
        axes: list[tuple[str, Axis, Callable[..., Sequence[Line2D]]]] = [
            ("x", self.obj.xaxis, self.obj.get_xticklines),
            ("y", self.obj.yaxis, self.obj.get_yticklines),
        ]

        if self.is_3d:
            ax3d = cast("Axes3D", self.obj)
            axes.append(("z", ax3d.zaxis, ax3d.get_zticklines))

        for axis_name, axis_obj, get_lines_fn in axes:
            self._process_single_axis_tick_style(axis_name, axis_obj, get_lines_fn)

        if self.data.strict:
            self._get_minor_tick_style()

    def _process_single_axis_tick_style(
        self,
        axis_name: str,
        axis_obj: Axis,
        get_lines_fn: Callable[[], Sequence[Line2D]],
    ) -> None:
        """Extract and set tick and label styling options for an individual axis."""
        lines = get_lines_fn()
        if not lines:
            if axis_name == "z":
                self.data.current_axis_options.add("ztick style={color=black}")
            return

        tick_color, _ = _color.mpl_color2xcolor(self.data, lines[0].get_color())
        tick_options = ""

        if self.data.strict:
            params = axis_obj.get_tick_params()
            if axis_name != "z":
                style_opts = self._get_tick_style_options(params, axis_name, is_minor=False)
                if style_opts:
                    tick_options += f", {style_opts}"
                # 2D ticklabel styles (anchors and 2D shifts) corrupt 3D projection placement
                if not self.is_3d:
                    label_opts = self._get_tick_label_options(params, axis_name)
                    self.data.current_axis_options.add(
                        f"{axis_name}ticklabel style={{{label_opts}}}"
                    )
        elif self.is_polar and axis_name == "x":
            # If polar plot and strict=False, adds a little bit of padding for theta axis labels
            self.data.current_axis_options.add("xticklabel shift=4pt")

        self.data.current_axis_options.add(
            f"{axis_name}tick style={{color={tick_color}{tick_options.strip()}}}"
        )

    def _get_minor_tick_style(self) -> None:
        try:
            self.obj.get_xticklines(minor=True)[0]
        except IndexError:
            pass
        else:
            minor_params = self.obj.get_xaxis().get_tick_params(which="minor")
            minor_tick_options = self._get_tick_style_options(minor_params, "x", is_minor=True)
            self.data.current_axis_options.add(
                f"minor x tick style={{{minor_tick_options.strip()}}}"
            )

        try:
            self.obj.get_yticklines(minor=True)[0]
        except IndexError:
            pass
        else:
            minor_params = self.obj.get_yaxis().get_tick_params(which="minor")
            minor_tick_options = self._get_tick_style_options(minor_params, "y", is_minor=True)
            self.data.current_axis_options.add(
                f"minor y tick style={{{minor_tick_options.strip()}}}"
            )

        if self.is_3d:
            ax3d = cast("Axes3D", self.obj)
            try:
                ax3d.get_zticklines(minor=True)[0]
            except IndexError:
                pass
            else:
                minor_params = ax3d.get_zaxis().get_tick_params(which="minor")
                minor_tick_options = self._get_tick_style_options(minor_params, "z", is_minor=True)
                self.data.current_axis_options.add(
                    f"minor z tick style={{{minor_tick_options.strip()}}}"
                )

    def _get_tick_style_options(self, params: dict, axis: str, *, is_minor: bool) -> str:
        # NOT SUPPORTED FOR 3D PLOTS
        # No support for z ticks, as Matplotlib does not have z tick rcParams
        tick_options = ""
        minor_or_major = "major" if is_minor is False else "minor"
        rcparams_key = axis + "tick." + minor_or_major + "."
        length = plt.rcParams[rcparams_key + "size"] if "length" not in params else params["length"]
        width = plt.rcParams[rcparams_key + "width"] if "width" not in params else params["width"]
        # Updates tick length and tick width
        tick_options += f"/pgfplots/{minor_or_major} tick length={length}pt, "
        tick_options += f"line width={width}pt, "
        return tick_options.removesuffix(", ")

    def _get_tick_label_options(self, params: dict, axis: str) -> str:
        # NOT SUPPORTED FOR 3D PLOTS
        # No support for z ticks, as Matplotlib does not have z tick rcParams

        label_options = ""
        opposite_axis = "x" if "y" in axis else "y"
        # Labels can move to the top or right independently of the tick marks.
        ticks = (self.obj.xaxis if axis == "x" else self.obj.yaxis).get_major_ticks()
        upper = any(t.label2.get_visible() for t in ticks) and not any(
            t.label1.get_visible() for t in ticks
        )
        if upper:
            self.data.current_axis_options.add(f"{axis}ticklabel pos=upper")
        rcparams_key = axis + "tick.major."
        length = plt.rcParams[rcparams_key + "size"] if "length" not in params else params["length"]

        # Shifts label options to account for tick length
        # removes initial offset
        if not self.is_polar:
            label_options += f"inner sep=0pt, {opposite_axis}shift=0pt, "

        if not self.is_polar and "y" not in axis:
            # Allow PGFPlots to handle polar plot tick label position, to avoid
            # colliding tick labels with the theta axis
            anchor = "south" if upper else "north"
            label_options += f"anchor={anchor}, "

        self.data.current_axis_options.add(f"{opposite_axis}ticklabel shift={length}pt")

        # Updates label color
        label_color = (
            plt.rcParams["xtick.labelcolor"] if "labelcolor" not in params else params["labelcolor"]
        )
        if label_color != "inherit":
            formatted_label_color = _color.mpl_color2xcolor(self.data, label_color)
            label_options += f"color={formatted_label_color[0]}, "
        return label_options.removesuffix(", ")

    def _get_tick_direction(self) -> None:
        direction = self._get_3d_tick_direction() if self.is_3d else self._get_2d_tick_direction()
        if not direction:
            return

        align_map = {
            "in": None,  # 'tick align=inside' is the PGFPlots default
            "out": "tick align=outside",
            "inout": "tick align=center",
        }

        if direction not in align_map:
            msg = f"Direction can be 'in', 'out', or 'inout', but is '{direction}'."
            raise ValueError(msg)

        pgf_option = align_map[direction]
        if pgf_option is not None:
            self.data.current_axis_options.add(pgf_option)

    def _get_2d_tick_direction(self) -> str | None:
        """Get common tick direction for 2D plots."""
        x_ticks = self.obj.xaxis.get_major_ticks()
        y_ticks = self.obj.yaxis.get_major_ticks()

        x_dir = getattr(x_ticks[0], "_tickdir", None) if x_ticks else None
        y_dir = getattr(y_ticks[0], "_tickdir", None) if y_ticks else None

        if x_dir and y_dir:
            return x_dir if x_dir == y_dir else None
        return x_dir or y_dir

    def _get_3d_tick_direction(self) -> str | None:
        """Get common tick direction for 3D plots."""
        if not self.data.strict:
            return None

        ax3d = cast("Axes3D", self.obj)
        ticks_list = (
            self.obj.xaxis.get_major_ticks(),
            self.obj.yaxis.get_major_ticks(),
            ax3d.zaxis.get_major_ticks(),
        )

        dirs = {
            getattr(ticks[0], "_tickdir", None)
            for ticks in ticks_list
            if ticks and hasattr(ticks[0], "_tickdir")
        }
        dirs.discard(None)

        if len(dirs) == 1:
            return dirs.pop()
        return None

    def _set_tick_rotation(self) -> None:
        x_tick_rotation_and_horizontal_alignment = (
            self._get_label_rotation_and_horizontal_alignment("x")
        )
        if x_tick_rotation_and_horizontal_alignment:
            self.data.current_axis_options.add(x_tick_rotation_and_horizontal_alignment)

        y_tick_rotation_and_horizontal_alignment = (
            self._get_label_rotation_and_horizontal_alignment("y")
        )
        if y_tick_rotation_and_horizontal_alignment:
            self.data.current_axis_options.add(y_tick_rotation_and_horizontal_alignment)

        if self.is_3d:
            z_tick_rotation_and_horizontal_alignment = (
                self._get_label_rotation_and_horizontal_alignment("z")
            )
            if z_tick_rotation_and_horizontal_alignment:
                self.data.current_axis_options.add(z_tick_rotation_and_horizontal_alignment)

    def _set_tick_positions(self) -> None:
        # 3D plots use the default PGFPlots tick positions and styles.

        x_tick_position_string, x_tick_position = _get_effective_tick_position(self.obj, "x")
        y_tick_position_string, y_tick_position = _get_effective_tick_position(self.obj, "y")

        # When x-ticks are only on top (tick_top), use xtick pos=right only - do NOT
        # use axis x line*=top, which would remove the bottom axis line. Matplotlib
        # keeps the bottom axis line and only moves ticks to top.
        if not self.is_3d:
            if x_tick_position == y_tick_position and x_tick_position is not None:
                self.data.current_axis_options.add(f"tick pos={x_tick_position}")
            else:
                if x_tick_position_string is not None:
                    self.data.current_axis_options.add(x_tick_position_string)
                if y_tick_position_string is not None:
                    self.data.current_axis_options.add(y_tick_position_string)

    def _subplot(self) -> None:
        # https://github.com/matplotlib/matplotlib/issues/7225#issuecomment-252173667
        subplotspec = self.obj.get_subplotspec()
        if subplotspec is None:
            return
        geom = subplotspec.get_topmost_subplotspec().get_geometry()

        self.nsubplots = geom[0] * geom[1]
        if self.nsubplots > 1:
            # Is this an axis-colorbar pair? No need for groupplot then.
            is_groupplot = self.nsubplots != 2 or not _find_associated_colorbar(self.obj)  # noqa: PLR2004

            if is_groupplot:
                self.is_subplot = True
                # subplotspec geometry positioning is 0-based
                self.subplot_index = geom[2] + 1
                if not self.data.is_in_groupplot_env:
                    group_style = [f"group size={geom[1]} by {geom[0]}"]
                    group_style.extend(self.data.extra_groupstyle_options)
                    options = ["group style={{{}}}".format(", ".join(group_style))]
                    self.content.append(
                        self.data.flavor.start("groupplot") + f"[{', '.join(options)}]"
                    )
                    self.data.is_in_groupplot_env = True
                    self.data.pgfplots_libs.add("groupplots")

    def _get_major_tick_labels(self, x_or_y_or_z: str) -> Sequence[object]:
        """Fetch major tick label objects for a given axis in 2D or 3D."""
        if self.is_3d:
            ax3d = cast("Axes3D", self.obj)
            if x_or_y_or_z == "x":
                return self.obj.xaxis.get_majorticklabels()
            if x_or_y_or_z == "y":
                return self.obj.yaxis.get_majorticklabels()
            return ax3d.zaxis.get_majorticklabels()

        return (
            self.obj.xaxis.get_majorticklabels()
            if x_or_y_or_z == "x"
            else self.obj.yaxis.get_majorticklabels()
        )

    @staticmethod
    def _get_tick_label_rotation_style(major_tick_labels: Sequence[object]) -> str | None:
        """Compute PGFPlots rotation style for tick labels."""
        rotations = [label.get_rotation() for label in major_tick_labels]  # type: ignore[attr-defined]
        if len(set(rotations)) == 1:
            return f"rotate={rotations[0]}" if rotations[0] != 0 else None

        rotations_str = ",".join(str(r) for r in rotations)
        return f"rotate={{{rotations_str},0}}[\\ticknum]"

    def _get_2d_tick_label_anchor_style(
        self, x_or_y: str, major_tick_labels: Sequence[object]
    ) -> str | None:
        """Compute 2D anchor alignment style for tick labels."""
        if self.is_3d:
            return None

        alignments = [label.get_horizontalalignment() for label in major_tick_labels]  # type: ignore[attr-defined]
        if len(set(alignments)) != 1:
            return None

        anchor = {"right": "east", "left": "west", "center": "center"}.get(alignments[0])
        if not anchor:
            return None

        # Suppress default anchors for x=center and y=east
        if (
            (x_or_y == "x" and anchor == "center")
            or (x_or_y == "y" and anchor == "east")
            or (self.is_polar and x_or_y == "y")
        ):
            return None

        return f"anchor={anchor}"

    def _get_label_rotation_and_horizontal_alignment(self, x_or_y: str) -> str:
        major_tick_labels = self._get_major_tick_labels(x_or_y)
        if not major_tick_labels:
            return ""

        tick_label_text_width_identifier = f"{x_or_y} tick label text width"
        self.data.current_axis_options.discard(tick_label_text_width_identifier)

        values: list[str] = []

        rotation_opt = self._get_tick_label_rotation_style(major_tick_labels)
        if rotation_opt:
            values.append(rotation_opt)

        anchor_opt = self._get_2d_tick_label_anchor_style(x_or_y, major_tick_labels)
        if anchor_opt:
            values.append(anchor_opt)

        if not values:
            return ""

        return f"{x_or_y}ticklabel style={{{','.join(values)}}}"

    def _set_view(self) -> None:
        if not self.is_3d:
            return
        # Matplotlib exposes elev and azim on Axes3D
        azim = getattr(self.obj, "azim", None)
        elev = getattr(self.obj, "elev", None)
        # MakinTikz will directly use the view and not a "default"
        if azim is not None and elev is not None:
            self.data.current_axis_options.add(f"view={{{azim + 90}}}{{{elev}}}")


def _get_tick_position(obj: Axes, x_or_y: str) -> tuple[str | None, str | None]:
    # 3D plots use the default PGFPlots tick positions and styles.

    major_ticks = obj.xaxis.majorTicks if x_or_y == "x" else obj.yaxis.majorTicks

    major_ticks_bottom = [tick.tick1line.get_visible() for tick in major_ticks]
    major_ticks_top = [tick.tick2line.get_visible() for tick in major_ticks]

    major_ticks_visible = [tick.get_visible() for tick in major_ticks]

    major_ticks_bottom_show_all = False
    if len(set(major_ticks_bottom)) == 1 and major_ticks_bottom[0] is True:
        major_ticks_bottom_show_all = True

    major_ticks_top_show_all = False
    if len(set(major_ticks_top)) == 1 and major_ticks_top[0] is True:
        major_ticks_top_show_all = True

    position_string = None
    major_ticks_position = None
    if not major_ticks_visible:
        position_string = f"{x_or_y}majorticks=false"
    elif not major_ticks_bottom_show_all and not major_ticks_top_show_all:
        major_tick_labels = (
            obj.xaxis.get_majorticklabels() if x_or_y == "x" else obj.yaxis.get_majorticklabels()
        )

        has_visible_labels = any(label.get_visible() for label in major_tick_labels)

        if has_visible_labels:
            position_string = f"{x_or_y}tick style={{draw=none}}"
        else:
            position_string = f"{x_or_y}majorticks=false"
    elif major_ticks_bottom_show_all and major_ticks_top_show_all:
        major_ticks_position = "both"
    elif major_ticks_bottom_show_all:
        major_ticks_position = "left"
    elif major_ticks_top_show_all:
        major_ticks_position = "right"

    if major_ticks_position:
        position_string = f"{x_or_y}tick pos={major_ticks_position}"

    return position_string, major_ticks_position


def _get_ticks(
    data: TikzData,
    xyz: str,
    ticks: list | np.ndarray,
    ticklabels: list,
    *,
    force_label_required: bool = False,
) -> list[str]:
    """Gets a {'x','y','z'}, a number of ticks and ticks labels.

    Returns the necessary axis options for the given configuration.
    """
    axis_options = []
    is_minor = "minor" in xyz
    is_label_required = not is_minor and (
        force_label_required or _is_label_required(ticks, ticklabels)
    )
    pgfplots_ticklabels = _get_pgfplots_ticklabels(ticklabels)

    is_polar = "polar" in xyz
    if is_polar:
        ticks = [np.degrees(t) for t in ticks]
    xyz = xyz.replace(" polar", "")

    # PGFPlots does not support custom labels for minor ticks (e.g., "minor xticklabels"
    # is not a valid key), so skip ticklabels for minor ticks.
    # if the labels are all missing, then we need to output an empty set of labels
    if not is_minor and len(ticklabels) == 0 and len(ticks) != 0:
        axis_options.append(f"{xyz}ticklabels={{}}")
        # remove the multiplier too
        axis_options.append(f"scaled {xyz} ticks=" + r"manual:{}{\pgfmathparse{#1}}")

    # Leave the ticks to PGFPlots if not in STRICT mode and if there are no explicit
    # labels.
    if data.strict or is_label_required:
        if len(ticks) > 0:
            ff = data.float_format
            axis_options.append(
                "{}tick={{{}}}".format(xyz, ",".join([f"{el:{ff}}" for el in ticks]))
            )
        else:
            val = "{}" if is_minor else "\\empty"
            axis_options.append(f"{xyz}tick={val}")

        if is_label_required and not is_minor:
            length = sum(len(label) for label in pgfplots_ticklabels)
            max_line_length = 75
            sep = ("", ",", "") if length < max_line_length else ("\n  ", ",\n  ", "\n")
            string = sep[1].join(pgfplots_ticklabels)
            axis_options.append(f"{xyz}ticklabels={{{sep[0]}{string}{sep[2]}}}")
            # Keep plain scalar tick formatting from matplotlib by disabling
            # PGFPlots' tick scaling multiplier (e.g., "x 10^10" label).
            if force_label_required and not data.strict:
                axis_options.append(f"scaled {xyz} ticks=false")
        limits = data.power_limits
        if limits is not None:
            axis_options.append(f"scale ticks below exponent={limits[0] + 1}")
            axis_options.append(f"scale ticks above exponent={limits[1] - 1}")
    return axis_options


def _uses_plain_scalar_tick_format(obj: Axes, x_or_y_or_z: str) -> bool:
    """Return True when explicit Matplotlib tick labels must be preserved."""
    axis = (
        obj.xaxis
        if x_or_y_or_z == "x"
        else obj.yaxis
        if x_or_y_or_z == "y"
        else cast("Axes3D", obj).zaxis
    )

    formatter = axis.get_major_formatter()

    # Explicit printf-style formatting, e.g. FormatStrFormatter("%.3f").
    if isinstance(formatter, FormatStrFormatter):
        return True

    # matplotlib ticklabel_format(style="plain") sets _scientific=False.
    if isinstance(formatter, ScalarFormatter):
        return not bool(getattr(formatter, "_scientific", True))

    return False


def _has_decimal_padding(ticklabels: list) -> bool:
    """Detect displayed trailing decimal zeros without inferring precision."""
    return any(
        re.fullmatch(r"[+-]?\d+\.\d*0", label.get_text().replace("\N{MINUS SIGN}", "-"))
        for label in ticklabels
    )


def _is_label_required(ticks: list | np.ndarray, ticklabels: list) -> bool:
    """Check if the label is necessary.

    If one of the labels is, then all of them must appear in the TikZ plot.
    """
    for tick, ticklabel in zip(ticks, ticklabels, strict=False):
        # store the label anyway
        label = ticklabel.get_text()

        if not ticklabel.get_visible():
            return True

        if not label:
            continue

        try:
            label_float = float(label.replace("\N{MINUS SIGN}", "-"))
        except ValueError:
            # Check if label is in format "$\matchdefault{<base>^{<exponent>}}$" (for log plots)
            match = re.search(r"\$\\mathdefault\{(\d+)\^\{(-?\d+(?:\.\d+)?)\}\}\$", label)
            if match is None:
                return True
            label_float = float(match.group(1)) ** float(match.group(2))
        if abs(label_float - tick) > 1.0e-10 + 1.0e-10 * abs(tick):
            return True
    return False


def _get_pgfplots_ticklabels(ticklabels: list) -> list[str]:
    pgfplots_ticklabels = []
    for ticklabel in ticklabels:
        label = ticklabel.get_text()
        if "," in label:
            label = "{" + label + "}"
        pgfplots_ticklabels.append(_common_texification(label))
    return pgfplots_ticklabels


def _get_effective_tick_position(obj: Axes, x_or_y: str) -> tuple[str | None, str | None]:
    # 3D plots use the default PGFPlots tick positions and styles.
    """Get tick position, considering shared axes in twinx()/twiny() setups.

    When axes are overlaid (twin) and share an axis, use the tick config from
    any sibling so that tick_top()/tick_right() on one axis is reflected in all.
    """
    position_string, position = _get_tick_position(obj, x_or_y)

    fig = obj.get_figure()
    double_axis_threshold = 2
    if fig is None or len(fig.axes) < double_axis_threshold:
        return position_string, position

    # Check overlaid siblings (same bbox) that share this axis
    shared_getter = obj.get_shared_x_axes() if x_or_y == "x" else obj.get_shared_y_axes()
    siblings = shared_getter.get_siblings(obj)

    for sibling in siblings:
        if sibling is obj:
            continue
        if _is_colorbar_heuristic(sibling):
            continue
        if sibling.bbox.bounds != obj.bbox.bounds:
            continue  # Not overlaid (e.g. sharex subplots have different positions)

        # Overlaid sibling shares this axis - use its tick position if more specific
        _, sibling_pos = _get_tick_position(sibling, x_or_y)
        if sibling_pos == "right":
            position = "right"
            position_string = f"{x_or_y}tick pos=right"
        elif sibling_pos == "both" and position != "right":
            position = "both"
            position_string = f"{x_or_y}tick pos=both"

    return position_string, position


def _is_colorbar_heuristic(obj: Axes) -> bool:
    """Find out if the object is in fact a color bar.

    To come up with something more accurate, see
    # <https://discourse.matplotlib.org/t/find-out-if-an-axes-object-is-a-colorbar/22563>
    # Might help: Are the colorbars exactly the l.collections.PolyCollection's?
    """
    # Not sure if these properties are always present
    if hasattr(obj, "_colorbar") or hasattr(obj, "_colorbar_info"):
        return True

    try:
        aspect = float(obj.get_aspect())
    except ValueError:
        # e.g., aspect in ['equal', 'auto']
        return False

    # Assume that something is a colorbar if and only if the ratio is above 5.0
    # and there are no ticks on the corresponding axis. This isn't always true,
    # though: The ratio of a color can be freely adjusted by the aspect
    # keyword, e.g.,
    #
    #    plt.colorbar(im, aspect=5)  # noqa: ERA001
    #
    threshold_ratio = 5.0

    return (aspect >= threshold_ratio and len(obj.get_xticks()) == 0) or (
        aspect <= 1.0 / threshold_ratio and len(obj.get_yticks()) == 0
    )


# Public alias for use by _save when computing default axis dimensions.
is_colorbar_heuristic = _is_colorbar_heuristic


def _mpl_cmap2pgf_cmap(cmap: Colormap, data: TikzData) -> tuple[str, bool]:
    """Converts a color map as given in matplotlib to a color map as represented in PGFPlots."""
    if isinstance(cmap, LinearSegmentedColormap):
        return _handle_linear_segmented_color_map(cmap, data)
    if isinstance(cmap, ListedColormap):
        return _handle_listed_color_map(cmap, data)
    msg = "Only LinearSegmentedColormap and ListedColormap are supported."
    raise NotImplementedError(msg)


def _handle_linear_segmented_color_map(
    cmap: LinearSegmentedColormap, data: TikzData
) -> tuple[str, bool]:
    if cmap.is_gray():
        is_custom_colormap = False
        return "blackwhite", is_custom_colormap

    # For an explanation of what _segmentdata contains, see
    # http://matplotlib.org/mpl_examples/pylab_examples/custom_cmap.py
    # A key sentence:
    # If there are discontinuities, then it is a little more complicated. Label the 3
    # elements in each row in the cdict entry for a given color as (x, y0, y1). Then
    # for values of x between x[i] and x[i+1] the color value is interpolated between
    # y1[i] and y0[i+1].
    segdata = cmap._segmentdata  # type: ignore[attr-defined]  # noqa: SLF001
    red = segdata["red"]
    green = segdata["green"]
    blue = segdata["blue"]

    # Loop over the data, stop at each spot where the linear interpolations is
    # interrupted, and set a color mark there.
    #
    # Set initial color.
    k_red = 0
    k_green = 0
    k_blue = 0
    colors = []
    xx = []
    while True:
        # find next x
        x = min(red[k_red][0], green[k_green][0], blue[k_blue][0])

        if red[k_red][0] == x:
            red_comp = red[k_red][1]
            k_red += 1
        else:
            red_comp = _linear_interpolation(
                x,
                (red[k_red - 1][0], red[k_red][0]),
                (red[k_red - 1][2], red[k_red][1]),
            )

        if green[k_green][0] == x:
            green_comp = green[k_green][1]
            k_green += 1
        else:
            green_comp = _linear_interpolation(
                x,
                (green[k_green - 1][0], green[k_green][0]),
                (green[k_green - 1][2], green[k_green][1]),
            )

        if blue[k_blue][0] == x:
            blue_comp = blue[k_blue][1]
            k_blue += 1
        else:
            blue_comp = _linear_interpolation(
                x,
                (blue[k_blue - 1][0], blue[k_blue][0]),
                (blue[k_blue - 1][2], blue[k_blue][1]),
            )

        xx.append(x)
        colors.append((red_comp, green_comp, blue_comp))

        if x >= 1.0:
            break

    # The PGFPlots color map has an actual physical scale, like (0cm,10cm), and the
    # points where the colors change is also given in those units. As of now
    # (2010-05-06) it is crucial for PGFPlots that the difference between two successive
    # points is an integer multiple of a given unity (parameter to the colormap; e.g.,
    # 1cm).  At the same time, TeX suffers from significant round-off errors, so make
    # sure that this unit is not too small such that the round-off errors don't play
    # much of a role. A unit of 1pt, e.g., does most often not work.
    unit = "pt"

    # Scale to integer (too high integers will firstly be slow and secondly may produce
    # dimension errors or memory errors in latex)
    # 0-1000 is the internal granularity of PGFplots.
    # 16300 was the maximum value for pgfplots<=1.13
    xx = _scale_to_int(np.array(xx), 1000)

    color_changes = []
    ff = data.float_format
    for k, x in enumerate(xx):
        color_changes.append(
            f"rgb({x}{unit})=({colors[k][0]:{ff}},{colors[k][1]:{ff}},{colors[k][2]:{ff}})"
        )

    colormap_string = "{{mymap}}{{[1{}]\n  {}\n}}".format(unit, ";\n  ".join(color_changes))
    is_custom_colormap = True
    return colormap_string, is_custom_colormap


def _handle_listed_color_map(cmap: ListedColormap, data: TikzData) -> tuple[str, bool]:
    # check for predefined colormaps in both matplotlib and pgfplots
    cm_translate = {
        # All the rest are LinearSegmentedColorMaps. :/
        # 'autumn': 'autumn',  # noqa: ERA001
        # 'cool': 'cool',  # noqa: ERA001
        # 'copper': 'copper',  # noqa: ERA001
        # 'gray': 'blackwhite',  # noqa: ERA001
        # 'hot': 'hot2',  # noqa: ERA001
        # 'hsv': 'hsv',  # noqa: ERA001
        # 'jet': 'jet',  # noqa: ERA001
        # 'spring': 'spring',  # noqa: ERA001
        # 'summer': 'summer',  # noqa: ERA001
        "viridis": "viridis",
        # 'winter': 'winter',  # noqa: ERA001
    }
    for mpl_cm_name, pgf_cm in cm_translate.items():
        mpl_cm = plt.get_cmap(mpl_cm_name)
        if isinstance(mpl_cm, ListedColormap):
            arr_mpl_cm = np.asarray(mpl_cm.colors)
        arr_cmap = np.asarray(cmap.colors)

        are_arrays_equal = False
        if (np.shape(arr_cmap)[1]) > np.shape(arr_mpl_cm)[1]:
            # truncates columns to match the expected rgb column values
            arr_cmap = arr_cmap[:, :3]
            are_arrays_equal = np.array_equal(arr_cmap, arr_mpl_cm)
        elif np.shape(arr_cmap) == np.shape(arr_mpl_cm):
            are_arrays_equal = mpl_cm == cmap

        if are_arrays_equal:
            is_custom_colormap = False
            return pgf_cm, is_custom_colormap

    unit = "pt"
    ff = data.float_format
    if cmap.N is None or (
        isinstance(cmap.colors, Sized)
        and len(cmap.colors) == cmap.N
        and isinstance(cmap.colors, Iterable)
    ):
        colors = [
            f"rgb({k}{unit})=({rgb[0]:{ff}},{rgb[1]:{ff}},{rgb[2]:{ff}})"
            for k, rgb in enumerate(cmap.colors)
            if isinstance(rgb, (list, np.ndarray))
        ]
    elif isinstance(cmap.colors, list):
        reps = int(float(cmap.N) / len(cmap.colors) - 0.5) + 1
        repeated_cols = reps * cmap.colors
        colors = [
            f"rgb({k}{unit})=({rgb[0]:{ff}},{rgb[1]:{ff}},{rgb[2]:{ff}})"
            for k, rgb in enumerate(repeated_cols[: cmap.N])
        ]
    colormap_string = "{{mymap}}{{[1{}]\n {}\n}}".format(unit, ";\n  ".join(colors))
    is_custom_colormap = True
    return colormap_string, is_custom_colormap


def _scale_to_int(array: np.ndarray, max_val: float) -> list[int]:
    """Scales the array X such that it contains only integers."""
    array = array / max(1 / max_val, _gcd_array(array))
    return [int(entry) for entry in array]


def _gcd_array(array: np.ndarray) -> float:
    """Return the largest real value h such that all elements in x are integer multiples of h."""
    greatest_common_divisor = 0.0
    for x in array:
        greatest_common_divisor = _gcd(greatest_common_divisor, x)

    return greatest_common_divisor


def _gcd(a: float, b: float) -> float:
    """Euclidean algorithm for calculating the GCD of two numbers a, b.

    This algorithm also works for real numbers:
    Find the greatest number h such that a and b are integer multiples of h.
    """
    # Keep the tolerance somewhat significantly above machine precision as otherwise
    # round-off errors will be accounted for, returning 1.0e-10 instead of 1.0 for the
    # values
    #   [1.0, 2.0000000001, 3.0, 4.0].
    tolerance = 1e-5
    while a > tolerance:
        a, b = b % a, a
    return b


def _linear_interpolation(x: float, a: tuple[float, float], b: tuple[float, float]) -> float:
    """Given two data points [a,b], linearly interpolate those at x."""
    return (b[1] * (x - a[0]) + b[0] * (a[1] - x)) / (a[1] - a[0])


def _is_standalone_colorbar_figure(obj: Axes) -> bool:
    """True if figure has only one axes and it is this one (colorbar-only figure)."""
    fig = obj.figure
    if fig is None:
        return False
    return len(fig.axes) == 1 and fig.axes[0] is obj


def _find_colorbar_for_axes(axes: Axes) -> Colorbar | None:
    """Find Colorbar that uses this axes (works for cax=ax standalone case)."""
    cbar = _find_associated_colorbar(axes)
    if cbar is not None:
        return cbar
    # When using cax=ax, Colorbar is stored on the axes as _colorbar
    cbar = getattr(axes, "_colorbar", None)
    if isinstance(cbar, Colorbar) and getattr(cbar, "ax", None) is axes:
        return cbar
    # Fallback: search axes and figure children
    for child in axes.get_children():
        if isinstance(child, Colorbar) and getattr(child, "ax", None) is axes:
            return child
    fig = axes.figure
    if fig is None:
        return None
    for child in fig.get_children():
        if isinstance(child, Colorbar) and getattr(child, "ax", None) is axes:
            return child
    return None


def _find_associated_colorbar(obj: Axes) -> Colorbar | None:
    """Find associated colorbar, if any.

    A rather poor way of telling whether an axis has a colorbar associated: Check the
    next axis environment, and see if it is de facto a color bar; if yes, return the
    color bar object.
    """
    for child in obj.get_children():
        try:
            cbar = child.colorbar  # type: ignore[attr-defined]
        except AttributeError:
            continue
        if cbar is not None:  # really necessary?
            # if fetch was successful, cbar contains
            # (reference to colorbar, reference to axis containing colorbar)
            return cbar

    # Fallback: check figure axes for colorbars attached via a standalone ScalarMappable
    fig = obj.figure
    if fig is not None:
        for ax in fig.axes:
            if ax is obj:
                continue
            cbar = getattr(ax, "_colorbar", None)
            if isinstance(cbar, Colorbar):
                info = getattr(ax, "_colorbar_info", {})
                if obj in info.get("parents", ()):
                    return cbar

    return None


def _symlog_options(name: str, transform: SymmetricalLogTransform) -> list[str]:
    """Translate Matplotlib's piecewise symlog transform, normalized by linthresh."""
    threshold = float(transform.linthresh)
    base = float(transform.base)
    adjusted = float(transform.linscale) / (1 - 1 / base)
    # Normalize by threshold; this common scaling leaves relative positions intact.
    # Clamp the logarithm input to keep the expression defined at zero.
    forward = (
        f"abs(#1)<={threshold:.15g} ? #1/{threshold:.15g}*{adjusted:.15g}"
        f" : sign(#1)*({adjusted:.15g}+"
        f"(ln(max(abs(#1),{threshold:.15g}))-ln({threshold:.15g}))/ln({base:.15g}))"
    )
    inverse = (
        f"abs(#1)<={adjusted:.15g} ? #1/{adjusted:.15g}*{threshold:.15g}"
        f" : sign(#1)*{threshold:.15g}*{base:.15g}^(abs(#1)-{adjusted:.15g})"
    )

    # Keep intermediate values out of TeX's fixed-point dimension range.
    # Return a decimal to PGFPlots and restore the caller's math settings.
    def parse(expression: str) -> str:
        return (
            r"{\begingroup\pgfkeys{/pgf/fpu=true,/pgf/fpu/output format=fixed}"
            r"\pgfmathparse{" + expression + r"}\pgfmathsmuggle\pgfmathresult\endgroup}"
        )

    return [
        f"{name} coord trafo/.code=" + parse(forward),
        f"{name} coord inv trafo/.code=" + parse(inverse),
        f"scaled {name} ticks=false",
    ]


def _try_f2i(x: float) -> float:
    """If possible, convert float to int without rounding.

    Used for log base: if not used, base for log scale can be "10.0" (and then
    printed as such  by pgfplots).
    """
    return int(x) if int(x) == x else x


def _get_powerlimits(obj: Axes) -> list[int] | None:
    """Gets the limits used for scientific/plain notation.

    If the formatter isn't a ScalarFormatter, it won't have _powerlimits,
    so returns None.
    """
    if hasattr(obj, "yaxis") and obj.yaxis.get_visible():
        formatter = obj.yaxis.get_major_formatter()
    else:
        formatter = obj.xaxis.get_major_formatter()

    if not isinstance(formatter, ScalarFormatter):
        return None
    return getattr(formatter, "_powerlimits", None)
