# The Financial Flight Dynamics

A benchmark-centred landscape for the existing Enhanced readings. The current chart and Market Weather stay available. This view does not recalculate them.

## Axes

| Axis | Reading | Benchmark |
|---|---|---|
| Performance Index, left to right | Existing performance series | 100 |
| Momentum Index, into the depth of the cube | Existing momentum series | 100 |
| Acceleration Index, upward | 100 plus the existing one-bar change in the Momentum Index | 100 |

100 on the Acceleration Index means the Momentum Index was unchanged. The change itself is not rescaled. The vertical window is fit to that change so a small move is still visible, and the tick labels show the real index. Performance and Momentum share one window, 96–104 unless a reading falls outside it.

The three planes meet at (100, 100, 100). A value sitting on 100 is on a plane. It is not given a region.

## Regions

| Region | Performance | Momentum | Acceleration | Name |
|---|---|---|---|---|
| P1 | above | above | above | Full Throttle |
| P2 | below | above | above | Building Strength |
| P3 | below | below | above | Early Recovery |
| P4 | above | below | above | Momentum Rebuilding |
| P5 | above | above | below | Losing Steam |
| P6 | below | below | below | Under Pressure |
| P7 | below | above | below | Recovery Slowing |
| P8 | above | below | below | Weakening Trend |

## Top performers and emerging sectors

Position Score = ((Performance − 100) + (Momentum − 100) + (Acceleration − 100)) / 3.

The five highest scores at the selected date are the top performers. Equal scores share a rank. The score uses only that date.

Emerging names are the three sectors outside those five with the highest Acceleration Index. Above 100, that index means the Momentum Index rose on the latest bar. A rise in momentum is what later shows up as a higher Performance Index, so it is the near-term signal on this chart. The short arrow sits on the current position and points the same way as the step from the previous position to this one. Right is higher performance, into the depth is higher momentum, and up is higher acceleration.

## Playback

The view opens on the latest date, paused. Play starts the dates and Pause stops them. Prev, Next, and the slider stop on one date. The trail is the visible history. The arrow is only a short direction marker: its tail is the current position and its tip points along the latest step, from the previous point to this one. The Tail Count in the left pane is how many past positions that trail keeps. Changing it changes the trail length. The arrow keeps the direction of that latest step. The brightest trail is the top score; a rising score is the next brightest. The legend under the view names each colour. Clicking a name hides that arrow and trail for the rest of playback. Show all restores every sector, every trail, and the full top-score count, and clears a region or single-name selection. The Top slider at the top keeps the highest position scores for the date on screen. Clicking inside a region keeps the arrows in that region and dims the rest, trails included. Dragging up tilts the view up. Right-drag pans, and the scroll wheel zooms.

## In the app

Choose **Financial Flight Dynamics** beside Current chart and Market Weather. The current chart remains the default. Standard JDK does not open this view.
