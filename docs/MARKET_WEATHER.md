# Market Weather System

Fixed sector islands. Each island's shape is a financial reading, and the island does not move when the reading changes.

This view does not use the four-quadrant scatter, tails, or the 100/100 cross. Enhanced RS-Ratio and RS-Momentum are taken from `RRGCalculator` unchanged.

## Reference animation

The attached animation is the visual reference. Nine frames, about 300 ms apart, were inspected (weeks 1, 5, and 9 of a 12-week sequence, plus the frames between them).

1. Camera. A high oblique view, roughly 25–35 degrees above the ground, looking slightly toward the back of the scene. Perspective is strong: rings closer to the viewer look larger.
2. Island arrangement. Eight islands keep the same places for the whole clip. Banking sits at the back center. FMCG is mid-left, Metal and Auto sit in the middle, IT and Energy sit on the right, Pharma and Realty sit at the front. Nothing swaps places when leadership changes.
3. Terrain. Each island is a smooth bell. Taller bells are the larger readings. The reference does not show downward terrain; this project adds reverse mountains for sectors that are behind the benchmark on actual price return.
4. Contour rings. Three or four glowing concentric rings lie on the ground around every island. Outer rings are fainter. Rings tint with the island.
5. Wind. Short cyan arrows circulate around each island. The loop continues across frames. Direction and speed are per island. Wind is specified in phase 2; it is not in the static landscape.
6. Labels. The sector name sits above the island with one number under it, in the reference about 96–104. Here that number is Enhanced RS-Momentum. The hover text carries the other readings.
7. Colour in the reference runs from violet and blue through teal to green and amber, and it tracks the printed number. This project keeps that palette but maps it to RS acceleration, so colour is not a second copy of the printed momentum.
8. Composition. Near-black navy field, no axes, a title at the top left, the week count at the top right, a rotation note at the upper right of the later frames, and a compact legend along the bottom.

## Encodings

| What you see | What it measures |
|---|---|
| Mountain or reverse mountain | Sector price return minus benchmark price return over the same completed bars |
| Height or depth | Distance of Enhanced RS-Momentum from 100 |
| Width | Enhanced RS-Ratio, the normalised relative-price series |
| Colour | Change in Enhanced RS-Momentum from the previous completed bar |
| Fixed place | Which sector it is |

RS-Ratio equal to 100 is that series' rolling baseline. It is not a percent return against the benchmark, and it does not decide the mountain direction. RS-Momentum equal to 100 means the smoothed RS-Ratio did not change. It is not a price return.

A sector can sit below the benchmark and still have RS-Momentum above 100. It stays a reverse mountain until the excess price return turns positive. A flat reading inside the neutral band (default half a percent) is a low island, not a peak or a pit.

Width uses RS-Ratio because raw close divided by the benchmark is not comparable across sectors. The hover text shows that raw relative price separately.

Clips for height, width, and colour are computed once for the whole displayed window and reused on every date.

## Data rules

- Enhanced formulas are not reimplemented. Standard JDK is refused.
- Sector and benchmark dates are matched. Missing closes are dropped, not filled.
- Acceleration is missing when the previous bar is more than the timeframe's gap limit away.
- Excess return is missing when the lookback skips too much calendar time.
- The open week, month, or session is removed before the landscape is built.
- Only dates where excess return, RS-Ratio, and RS-Momentum all exist are shown.

## Wind

Arrows circulate on the ground rings.

* RS-Momentum above 100 moves them counterclockwise when viewed from above.
* RS-Momentum below 100 moves them clockwise.
* A reading inside 0.15 of 100 leaves them still.
* A larger distance from 100 moves them farther each frame. The step is clipped with the same momentum limit as terrain height.
* Brighter arrows mean RS-Momentum rose since the previous bar. Dimmer arrows mean it fell.

The loop is the same every time it is replayed. Playing the wind does not advance the historical date.

## Playback and rotation

The slider and Play control walk completed dates only. Between the wind steps of one date, height, width, colour, and the printed numbers stay on that date. The next date is the next completed bar, not an invented price.

States, in the order they are checked:

* Losing Momentum: RS-Ratio above 100 and RS-Momentum falling.
* Established Strength: RS-Ratio and RS-Momentum above 100, held for several bars, and not in Losing Momentum.
* Emerging Strength: RS-Ratio rising, RS-Momentum above 100, and RS-Momentum accelerating.
* Recovering: RS-Ratio below 100, RS-Momentum still at or below 100, and that momentum turning up.
* Deteriorating Strength: RS-Ratio falling, RS-Momentum below 100, and RS-Ratio rank worsening.
* Neutral/Transitioning: anything else.

Each sentence names that sector and uses its excess return, relative-strength change, and acceleration. Rank 1 is the highest RS-Ratio that day.

## In the app

The chart page has a view switch. **Current chart** is the existing display. **Market Weather** uses the same benchmark, timeframe, Enhanced parameters, and the names selected on the Index, Stock, or ETF list.

The landscape is cached for that selection. Play and the date slider run in the browser, so they do not reload prices or recalculate the indicators. Choose a sector under the chart, or click its label, for excess return, relative price, RS-Ratio, RS-Momentum, acceleration, rank, and the three history lines.

Market Weather stays on the Enhanced calculation. The Standard JDK setting keeps the existing chart and does not open this view.

## Phase status

The landscape, wind, playback, and Streamlit view are on `feature/market-weather-viz`. This branch is not merged into main.
