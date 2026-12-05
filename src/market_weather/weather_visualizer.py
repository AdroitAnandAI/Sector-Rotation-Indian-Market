"""Static 2.5D landscape. Wind and historical playback are added in later phases.

The camera, dark field, contour rings, and floating labels follow the reference
animation. Colour is RS acceleration, not the reference legend's strength scale.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from market_weather.animation_controller import playback_steps
from market_weather.terrain_generator import IslandShape, contour_rings, gaussian_mesh, shapes_for_date
from market_weather.weather_calculator import WeatherUniverse
from market_weather.wind_field import island_wind


# Violet (deceleration) through teal (steady) to amber (acceleration).
ACCEL_COLORSCALE = [
    [0.00, "#4c1d95"],
    [0.18, "#1d4ed8"],
    [0.36, "#22d3ee"],
    [0.50, "#2dd4bf"],
    [0.66, "#22c55e"],
    [0.82, "#bef264"],
    [1.00, "#fbbf24"],
]

_STOPS = (
    (0.00, (76, 29, 149)),
    (0.18, (29, 78, 216)),
    (0.36, (34, 211, 238)),
    (0.50, (45, 212, 191)),
    (0.66, (34, 197, 94)),
    (0.82, (190, 242, 100)),
    (1.00, (251, 191, 36)),
)


def acceleration_color(acceleration: float, limit: float) -> str:
    """Same diverging scale for mountains and reverse mountains."""
    if not np.isfinite(acceleration) or limit <= 0:
        t = 0.5
    else:
        t = float(np.clip((acceleration / limit + 1.0) / 2.0, 0.0, 1.0))
    for (left_t, left_rgb), (right_t, right_rgb) in zip(_STOPS, _STOPS[1:]):
        if t <= right_t:
            span = right_t - left_t
            mix = 0.0 if span == 0 else (t - left_t) / span
            rgb = tuple(int(round(a + (b - a) * mix)) for a, b in zip(left_rgb, right_rgb))
            return "#{:02x}{:02x}{:02x}".format(*rgb)
    return "#fbbf24"


def build_static_figure(
    universe: WeatherUniverse,
    when=None,
    shapes: list[IslandShape] | None = None,
) -> go.Figure:
    """One completed date. No animation frames and no wind traces."""
    shapes = shapes_for_date(universe, when) if shapes is None else shapes
    figure = go.Figure()
    if not shapes:
        figure.update_layout(
            paper_bgcolor="#05070e",
            title="No completed observations",
            font=dict(color="#e2e8f0"),
        )
        return figure

    limit = universe.scales.accel_limit
    for index, shape in enumerate(shapes):
        x_grid, y_grid, z_grid = gaussian_mesh(shape.x, shape.y, shape.height, shape.sigma)
        color_value = shape.acceleration if np.isfinite(shape.acceleration) else 0.0
        figure.add_trace(
            go.Surface(
                x=x_grid,
                y=y_grid,
                z=z_grid,
                surfacecolor=np.full(z_grid.shape, color_value),
                cmin=-limit,
                cmax=limit,
                colorscale=ACCEL_COLORSCALE,
                showscale=index == 0,
                colorbar=_colorbar(limit),
                opacity=0.97,
                lighting=dict(ambient=0.48, diffuse=0.72, specular=0.62, roughness=0.28, fresnel=0.35),
                lightposition=dict(x=40, y=-80, z=140),
                contours=_terrain_contours(shape.height),
                hoverinfo="skip",
                name=shape.name,
            )
        )
        ring_color = acceleration_color(shape.acceleration, limit)
        for ring_index, (rx, ry, rz) in enumerate(contour_rings(shape.x, shape.y, shape.sigma)):
            width = 7 - ring_index
            figure.add_trace(
                go.Scatter3d(
                    x=rx,
                    y=ry,
                    z=rz,
                    mode="lines",
                    line=dict(color=ring_color, width=width),
                    opacity=max(0.28, 0.72 - ring_index * 0.12),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )
        label_z = max(shape.height, 0.0) + 0.22
        figure.add_trace(
            go.Scatter3d(
                x=[shape.x],
                y=[shape.y],
                z=[label_z],
                mode="text",
                text=[f"<b>{shape.name}</b><br>{shape.rs_momentum:.1f}"],
                textfont=dict(size=13, color="#f8fafc", family="Arial"),
                textposition="top center",
                hovertext=[shape.hover],
                hoverinfo="text",
                showlegend=False,
            )
        )

    when = universe.dates[-1] if when is None else when
    date_text = pd_date_label(when, universe)
    extent = _extent(shapes)
    figure.update_layout(
        paper_bgcolor="#05070e",
        margin=dict(l=8, r=8, t=8, b=8),
        showlegend=False,
        scene=dict(
            domain=dict(x=[0.0, 1.0], y=[0.10, 0.90]),
            bgcolor="#07111f",
            aspectmode="manual",
            aspectratio=dict(x=1.45, y=1.15, z=0.58),
            camera=dict(
                eye=dict(x=0.08, y=-1.72, z=0.82),
                center=dict(x=0.0, y=0.02, z=-0.06),
                up=dict(x=0, y=0, z=1),
                projection=dict(type="perspective"),
            ),
            xaxis=dict(visible=False, showbackground=False, showgrid=False, range=[-extent, extent]),
            yaxis=dict(visible=False, showbackground=False, showgrid=False, range=[-extent, extent]),
            zaxis=dict(visible=False, showbackground=False, showgrid=False, range=[-1.55, 1.7]),
        ),
        annotations=[
            dict(
                text="<b>Market Weather System</b>",
                x=0.012,
                y=0.985,
                xref="paper",
                yref="paper",
                xanchor="left",
                yanchor="top",
                showarrow=False,
                font=dict(size=22, color="#f8fafc", family="Arial"),
            ),
            dict(
                text="Sector strength · relative momentum · rotation",
                x=0.012,
                y=0.935,
                xref="paper",
                yref="paper",
                xanchor="left",
                yanchor="top",
                showarrow=False,
                font=dict(size=12, color="#94a3b8", family="Arial"),
            ),
            dict(
                text=date_text,
                x=0.988,
                y=0.985,
                xref="paper",
                yref="paper",
                xanchor="right",
                yanchor="top",
                showarrow=False,
                font=dict(size=16, color="#e2e8f0", family="Arial"),
            ),
            dict(
                text=(
                    "Mountain = outperforming the benchmark &nbsp;·&nbsp; "
                    "Reverse mountain = underperforming<br>"
                    "Height = |RS-Momentum − 100| &nbsp;·&nbsp; Width = relative strength "
                    "&nbsp;·&nbsp; Colour = change in RS-Momentum<br>"
                    "The number under each name is RS-Momentum. "
                    "100 is unchanged momentum, not a price return. "
                    "RS-Ratio 100 is a rolling baseline, not percent outperformance."
                ),
                x=0.50,
                y=0.012,
                xref="paper",
                yref="paper",
                xanchor="center",
                yanchor="bottom",
                showarrow=False,
                align="center",
                font=dict(size=11, color="#cbd5e1", family="Arial"),
            ),
        ],
    )
    return figure


def _colorbar(limit: float) -> dict:
    return dict(
        title=dict(text="RS acceleration", font=dict(color="#e2e8f0", size=12)),
        tickmode="array",
        tickvals=[-limit, 0, limit],
        ticktext=["slowing", "steady", "speeding up"],
        tickfont=dict(color="#cbd5e1", size=10),
        len=0.32,
        thickness=12,
        x=0.015,
        y=0.24,
        bgcolor="rgba(0,0,0,0)",
        outlinewidth=0,
    )


def _terrain_contours(height: float) -> dict:
    if abs(height) < 0.08:
        return dict(z=dict(show=False))
    size = abs(height) / 5.0
    low = min(0.0, height)
    high = max(0.0, height)
    return dict(
        z=dict(
            show=True,
            usecolormap=False,
            color="rgba(224,242,254,0.55)",
            width=2,
            start=low + size,
            end=high - size * 0.4,
            size=size,
            project=dict(z=False),
        )
    )


def _extent(shapes: list[IslandShape]) -> float:
    reach = 0.0
    for shape in shapes:
        reach = max(reach, abs(shape.x), abs(shape.y), abs(shape.x) + shape.sigma * 3.1, abs(shape.y) + shape.sigma * 3.1)
    return max(4.5, reach + 0.4)


def build_wind_figure(
    universe: WeatherUniverse,
    when=None,
    motion_frames: int = 24,
) -> go.Figure:
    """Static terrain plus a looping wind field. Historical dates do not advance."""
    figure = build_static_figure(universe, when)
    shapes = shapes_for_date(universe, when)
    if not shapes:
        return figure
    motion_frames = max(8, int(motion_frames))
    first = [_wind_trace(shape, universe, 0) for shape in shapes]
    for trace in first:
        figure.add_trace(trace)
    wind_indexes = list(range(len(figure.data) - len(shapes), len(figure.data)))
    frames = []
    for frame_index in range(motion_frames):
        frames.append(
            go.Frame(
                data=[_wind_trace(shape, universe, frame_index) for shape in shapes],
                traces=wind_indexes,
                name=str(frame_index),
            )
        )
    figure.frames = tuple(frames)
    figure.update_layout(
        updatemenus=[
            dict(
                type="buttons",
                showactive=False,
                x=0.012,
                y=0.18,
                xanchor="left",
                yanchor="bottom",
                bgcolor="rgba(15,23,42,0.72)",
                bordercolor="#334155",
                font=dict(color="#e2e8f0", size=12),
                buttons=[
                    dict(
                        label="Play wind",
                        method="animate",
                        args=[
                            None,
                            {
                                "frame": {"duration": 70, "redraw": False},
                                "fromcurrent": True,
                                "mode": "immediate",
                                "transition": {"duration": 0},
                            },
                        ],
                    ),
                    dict(
                        label="Pause",
                        method="animate",
                        args=[
                            [None],
                            {
                                "frame": {"duration": 0, "redraw": False},
                                "mode": "immediate",
                                "transition": {"duration": 0},
                            },
                        ],
                    ),
                ],
            )
        ]
    )
    return figure


def _wind_trace(shape: IslandShape, universe: WeatherUniverse, frame_index: int) -> go.Scatter3d:
    wind = island_wind(shape, universe.scales, universe.config, frame_index)
    return go.Scatter3d(
        x=wind["x"],
        y=wind["y"],
        z=wind["z"],
        mode="lines",
        line=dict(color=wind["color"], width=wind["width"]),
        hoverinfo="skip",
        showlegend=False,
        name=f"wind-{shape.symbol}",
    )


def pd_date_label(when, universe: WeatherUniverse) -> str:
    stamp = pd.Timestamp(when)
    dates = list(universe.dates)
    if stamp in dates:
        step = dates.index(stamp) + 1
    else:
        step = len(dates)
    total = len(dates)
    unit = {"daily": "Day", "weekly": "Week", "monthly": "Month"}.get(universe.config.timeframe, "Period")
    return f"{unit} {step} / {total}<br>{stamp.strftime('%d %b %Y')}"


def build_history_figure(universe: WeatherUniverse, substeps: int = 3) -> go.Figure:
    """Play completed dates. Terrain stays fixed while a date's wind substeps run."""
    steps = playback_steps(universe, substeps=substeps)
    figure = go.Figure()
    if not steps:
        figure.update_layout(paper_bgcolor="#05070e", font=dict(color="#e2e8f0"))
        return figure

    extent = _extent([shape for step in steps for shape in step.shapes])
    frame_traces = []
    frames = []
    for step in steps:
        notes = {note.symbol: note for note in step.notes}
        traces = _history_traces(step.shapes, universe, step.phase, notes)
        frame_traces.append(traces)
        frames.append(
            go.Frame(
                data=traces,
                name=step.name,
                layout=go.Layout(annotations=_history_annotations(universe, step)),
            )
        )
    figure.add_traces(frame_traces[-1])
    figure.frames = tuple(frames)
    figure.update_layout(
        paper_bgcolor="#05070e",
        margin=dict(l=8, r=8, t=8, b=56),
        showlegend=False,
        scene=_scene(extent),
        annotations=_history_annotations(universe, steps[-1]),
        updatemenus=[_play_menu([step.name for step in steps])],
        sliders=[_date_slider(steps)],
    )
    return figure


def _history_traces(shapes, universe: WeatherUniverse, phase: int, notes: dict) -> list:
    limit = universe.scales.accel_limit
    traces = []
    for index, shape in enumerate(shapes):
        x_grid, y_grid, z_grid = gaussian_mesh(shape.x, shape.y, shape.height, shape.sigma, resolution=17)
        color_value = shape.acceleration if np.isfinite(shape.acceleration) else 0.0
        traces.append(
            go.Surface(
                x=x_grid,
                y=y_grid,
                z=z_grid,
                surfacecolor=np.full(z_grid.shape, color_value),
                cmin=-limit,
                cmax=limit,
                colorscale=ACCEL_COLORSCALE,
                showscale=index == 0,
                colorbar=_colorbar(limit),
                opacity=0.97,
                lighting=dict(ambient=0.48, diffuse=0.72, specular=0.62, roughness=0.28, fresnel=0.35),
                lightposition=dict(x=40, y=-80, z=140),
                contours=_terrain_contours(shape.height),
                hoverinfo="skip",
                name=shape.name,
            )
        )
        ring_color = acceleration_color(shape.acceleration, limit)
        for ring_index, (rx, ry, rz) in enumerate(contour_rings(shape.x, shape.y, shape.sigma)):
            traces.append(
                go.Scatter3d(
                    x=rx,
                    y=ry,
                    z=rz,
                    mode="lines",
                    line=dict(color=ring_color, width=7 - ring_index),
                    opacity=max(0.28, 0.72 - ring_index * 0.12),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )
        note = notes.get(shape.symbol)
        hover = shape.hover if note is None else f"{shape.hover}<br><b>{note.state}</b><br>{note.narrative}"
        traces.append(
            go.Scatter3d(
                x=[shape.x],
                y=[shape.y],
                z=[max(shape.height, 0.0) + 0.22],
                mode="text",
                text=[f"<b>{shape.name}</b><br>{shape.rs_momentum:.1f}"],
                textfont=dict(size=13, color="#f8fafc", family="Arial"),
                textposition="top center",
                hovertext=[hover],
                hoverinfo="text",
                customdata=[[shape.symbol]],
                showlegend=False,
                name=f"label-{shape.symbol}",
            )
        )
        traces.append(_wind_trace(shape, universe, phase))
    return traces


def _history_annotations(universe: WeatherUniverse, step) -> list[dict]:
    base = [
        dict(
            text="<b>Market Weather System</b>",
            x=0.012, y=0.985, xref="paper", yref="paper",
            xanchor="left", yanchor="top", showarrow=False,
            font=dict(size=22, color="#f8fafc", family="Arial"),
        ),
        dict(
            text="Sector strength · relative momentum · rotation",
            x=0.012, y=0.935, xref="paper", yref="paper",
            xanchor="left", yanchor="top", showarrow=False,
            font=dict(size=12, color="#94a3b8", family="Arial"),
        ),
        dict(
            text=pd_date_label(step.date, universe),
            x=0.988, y=0.985, xref="paper", yref="paper",
            xanchor="right", yanchor="top", showarrow=False,
            font=dict(size=16, color="#e2e8f0", family="Arial"),
        ),
        dict(
            text=f"<b>Rotation</b><br>{step.headline}",
            x=0.988, y=0.86, xref="paper", yref="paper",
            xanchor="right", yanchor="top", showarrow=False,
            align="right",
            bgcolor="rgba(15,23,42,0.82)",
            bordercolor="#38bdf8",
            borderwidth=1,
            borderpad=6,
            font=dict(size=13, color="#f8fafc", family="Arial"),
        ),
        dict(
            text=(
                "Mountain = outperforming the benchmark · Reverse mountain = underperforming<br>"
                "Height = |RS-Momentum − 100| · Width = relative strength · Colour = RS acceleration<br>"
                "Wind direction = sign of RS-Momentum − 100 · Wind speed = that distance · "
                "Brighter wind = acceleration<br>"
                "RS-Ratio 100 is a rolling baseline, not percent outperformance."
            ),
            x=0.50, y=0.012, xref="paper", yref="paper",
            xanchor="center", yanchor="bottom", showarrow=False, align="center",
            font=dict(size=11, color="#cbd5e1", family="Arial"),
        ),
    ]
    return base


def _scene(extent: float) -> dict:
    return dict(
        domain=dict(x=[0.0, 1.0], y=[0.12, 0.90]),
        bgcolor="#07111f",
        aspectmode="manual",
        aspectratio=dict(x=1.45, y=1.15, z=0.58),
        camera=dict(
            eye=dict(x=0.08, y=-1.72, z=0.82),
            center=dict(x=0.0, y=0.02, z=-0.06),
            up=dict(x=0, y=0, z=1),
            projection=dict(type="perspective"),
        ),
        xaxis=dict(visible=False, showbackground=False, showgrid=False, range=[-extent, extent]),
        yaxis=dict(visible=False, showbackground=False, showgrid=False, range=[-extent, extent]),
        zaxis=dict(visible=False, showbackground=False, showgrid=False, range=[-1.55, 1.7]),
    )


def _play_menu(frame_names: list[str]) -> dict:
    play_args = [
        frame_names,
        {
            "frame": {"duration": 150, "redraw": True},
            "fromcurrent": False,
            "mode": "immediate",
            "transition": {"duration": 40},
        },
    ]
    pause_args = [
        [None],
        {"frame": {"duration": 0, "redraw": False}, "mode": "immediate", "transition": {"duration": 0}},
    ]
    return dict(
        type="buttons",
        showactive=False,
        x=0.012,
        y=0.20,
        xanchor="left",
        yanchor="bottom",
        bgcolor="rgba(15,23,42,0.72)",
        bordercolor="#334155",
        font=dict(color="#e2e8f0", size=12),
        buttons=[
            dict(label="Play", method="animate", args=play_args),
            dict(label="Pause", method="animate", args=pause_args),
        ],
    )


def _date_slider(steps) -> dict:
    slider_steps = []
    for step in steps:
        label = step.date.strftime("%d %b") if step.substep == 0 else ""
        slider_steps.append(
            dict(
                label=label,
                method="animate",
                args=[
                    [step.name],
                    {
                        "frame": {"duration": 0, "redraw": True},
                        "mode": "immediate",
                        "transition": {"duration": 0},
                    },
                ],
            )
        )
    return dict(
        active=len(steps) - 1,
        pad=dict(t=28, b=0),
        bgcolor="#0f172a",
        bordercolor="#334155",
        font=dict(color="#94a3b8", size=10),
        currentvalue=dict(prefix="Showing ", font=dict(color="#e2e8f0", size=12), visible=True),
        steps=slider_steps,
    )
