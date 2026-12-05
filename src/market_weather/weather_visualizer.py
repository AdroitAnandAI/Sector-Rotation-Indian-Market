"""Static 2.5D landscape. Wind and historical playback are added in later phases.

The camera, dark field, contour rings, and floating labels follow the reference
animation. Colour is RS acceleration, not the reference legend's strength scale.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from market_weather.terrain_generator import IslandShape, contour_rings, gaussian_mesh, shapes_for_date
from market_weather.weather_calculator import WeatherUniverse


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
