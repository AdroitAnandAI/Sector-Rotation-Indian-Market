# Sector Rotation Dynamics: Indian Market

**Discover emerging sector leaders. Identify capital rotation. Find your next investment opportunity.**

![Sector Rotation Dynamics](imgs/sector_rotation_visualization.gif)

Sector Rotation Dynamics is an interactive analytics and visualization platform for the Indian stock market (NSE, BSE, NIFTY 50, SENSEX). Built for equity investors and swing traders, it helps identify outperforming sectors, emerging stocks and ETFs, shifting market trends, and potential investment opportunities through dynamic sector analysis.

## See Where the Market Is Heading

Unlike conventional price charts, the platform compares sectors, stocks and ETFs against a common benchmark in an interactive 3D landscape. Its eight benchmark-centred regions reveal which areas are gaining ground, building strength, losing momentum or coming under pressure.

## Turn Market Insights into Investment Decisions

Powered by exponential moving averages (EMA), the platform gives greater weight to recent market activity while preserving historical movement. Explore sector transitions, compare investment opportunities and identify potential market leaders for more informed sector allocation, positional trading and swing-trading decisions.

**Explore. Compare. Identify. Invest.**

## Why this matters for swing trading

- **Early entry.** A sector moving from Early Recovery or Building Strength into Full Throttle is gathering pace before the move looks obvious on a price chart.
- **Exit timing.** A name leaving Full Throttle for Losing Steam or Weakening Trend is still strong on performance, but the pace is fading.
- **Risk management.** Under Pressure means performance, velocity, and acceleration are all below the benchmark. Those are the names to stand aside from.
- **Portfolio rebalancing.** Rotate capital from sectors that are fading toward sectors that are gathering pace, instead of waiting for the price trend to make the shift obvious.

## Sector Rotation Computation

Both the Performance Index and the Velocity Index use an exponential moving average. The span **m** defaults to 14 on every timeframe. The smoothing weight is

```
α = 2 / (m + 1)
```

The Velocity Index also uses a shift **k**. Changing the timeframe restores k to 20 on daily bars, 10 on weekly bars, and 3 on monthly bars. Both spans can be moved in Data Settings.

### Performance Index

The price ratio is the sector close divided by the benchmark close. That ratio is smoothed, then compared with its own rolling mean over the same span m.

<img src="imgs/performance_index.png" alt="Performance Index" width="60%">

Formulas in text:

```
PriceRatio(t) = Close_sector(t) / Close_benchmark(t)

Smoothed(t) = α × PriceRatio(t) + (1 − α) × Smoothed(t − 1)
              where α = 2 / (m + 1)

PerformanceIndex(t) = 100 × Smoothed(t) / RollingMean(Smoothed, m)
```

A reading of 100 means the smoothed price ratio is at its own recent average. A reading of 105 means that smoothed ratio is 5% above its rolling mean. It is not a percent price return against the benchmark.

The exponential average gives more weight to recent closes than an equal-weighted average of the same window, so the index turns when the price ratio leaves its recent baseline.

### Velocity Index

The change compares the Performance Index with its value k bars earlier. That change is smoothed with the same span m, then placed on a scale where 100 means no change.

<img src="imgs/velocity_index.png" alt="Velocity Index" width="60%">

Formulas in text:

```
Change(t) = (PerformanceIndex(t) − PerformanceIndex(t − k)) / PerformanceIndex(t − k)

SmoothedChange(t) = α × Change(t) + (1 − α) × SmoothedChange(t − 1)
                    where α = 2 / (m + 1)

VelocityIndex(t) = 100 + 100 × SmoothedChange(t)
```

A reading of 100 means the smoothed change was zero. A reading of 102 means that smoothed change was +0.02, which is a 2% rise in the Performance Index over the k-bar shift, after smoothing. It is not a price return.

k is the ROC Shift Period in Data Settings. The default looks back far enough to see the current swing and not a full year of older bars.

### Acceleration Index

Acceleration is the one-bar change in the Velocity Index, placed on the same 100 origin. It is not smoothed again.

<img src="imgs/acceleration_index.png" alt="Acceleration Index" width="60%">

Formulas in text:

```
AccelerationIndex(t) = 100 + (VelocityIndex(t) − VelocityIndex(t − 1))
```

A reading of 100 means the Velocity Index was unchanged from the previous completed bar. A calendar gap leaves that change missing, so a hole in the history is not treated as a real step.

Above 100, the Velocity Index rose on the latest bar. That rise is what later shows up as a higher Performance Index, so it is the near-term signal on the landscape.

### How a reading sits in the cube

| Index | At 100 | Above 100 |
|---|---|---|
| Performance Index | The smoothed price ratio is at its rolling mean | The smoothed ratio is above that mean |
| Velocity Index | The smoothed change in the Performance Index was zero | The Performance Index has been rising |
| Acceleration Index | The Velocity Index was unchanged on the last bar | The Velocity Index rose on the last bar |

Position score is the average of the three distances from 100:

```
PositionScore = ((PerformanceIndex − 100) + (VelocityIndex − 100) + (AccelerationIndex − 100)) / 3
```

The five highest scores on the selected date are the top performers. Ties share a rank. Emerging names are the three sectors outside those five with the highest Acceleration Index.

| Region | Performance | Velocity | Acceleration | Name |
|---|---|---|---|---|
| P1 | Above | Above | Above | Full Throttle |
| P2 | Below | Above | Above | Building Strength |
| P3 | Below | Below | Above | Early Recovery |
| P4 | Above | Below | Above | Velocity Rebuilding |
| P5 | Above | Above | Below | Losing Steam |
| P6 | Below | Below | Below | Under Pressure |
| P7 | Below | Above | Below | Recovery Slowing |
| P8 | Above | Below | Below | Weakening Trend |

A sector sitting exactly on 100 along any axis is on a benchmark plane, not inside a region. `docs/SECTOR_ROTATION_DYNAMICS.md` describes the same landscape, including playback and the arrow.

## Setup

Python 3.10 or newer, and an Angel One SmartAPI account or a Kite Connect app with the historical-data add-on.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

`.env.example` lists the variable names. For Angel One, set `DATA_PROVIDER=angel` and fill in `API_KEY`, `CLIENT_ID`, `PASSWORD`, and `TOTP_TOKEN`. For Kite, set `DATA_PROVIDER=kite` and fill in `KITE_API_KEY` and `KITE_ACCESS_TOKEN`. The access token expires each day. Regenerate it with:

```bash
python kite_login.py
```

Do not commit `.env`.

```bash
python -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

The app opens at `http://localhost:8501`.

## Using it

1. Choose the price provider, the benchmark, and the timeframe. The default benchmark is NIFTY 500. Weekly bars are the usual starting point. Daily and monthly are available.
2. Select indices, stocks, or ETFs in the right pane. Removing a name removes it from the landscape. The view draws up to 20 names.
3. EMA Window Period (m) smooths the price ratio and the change in the Performance Index. ROC Shift Period (k) is how far back that change looks. Changing the timeframe restores m = 14 and the matching k.
4. Tail Count, from 2 to 10, sets how many completed readings the trail draws. The default is 8.
5. Read the current date under Current Readings. Performance Index, Velocity Index, Acceleration Index, and Region are the same numbers drawn in the cube.
6. Press Refresh after a credential or selection change if the landscape should be built again from the broker.

## Tests

```bash
PYTHONPATH=src .venv/bin/python -m pytest tests -q
```

## Layout

```
app.py                            Streamlit page
src/index_calculator.py           Performance Index and Velocity Index
src/sector_history.py             Shared dates and the one-bar acceleration change
src/sector_rotation_dynamics/     Landscape, regions, and playback
src/loaders/                      Angel One and Kite Connect price history
docs/SECTOR_ROTATION_DYNAMICS.md  How to read the cube
imgs/                             Formula figures
```
