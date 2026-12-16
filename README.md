# US business AI adoption by state

An animated hex map of the share of US firms that use AI, by state, built from the U.S. Census Bureau's
Business Trends and Outlook Survey (BTOS). The animation switches between two views:

- **Using AI now:** firms that used AI in any business function in the two weeks before the survey round.
- **Expect to use AI:** firms that expect to use AI in any business function in the next six months.

Each state is colored by its gap from the US estimate, in percentage points. A bar chart below the map
compares the four Census regions.

![Animated map of business AI use by state](output/btos_ai_by_state.gif)

## Headline numbers

Averaged over three survey rounds collected Oct 19 to Nov 29, 2026:

| | US estimate |
|---|---|
| Firms using AI (two weeks before each round) | 24.6% |
| Firms expecting to use AI in the next six months | 28.0% |

Highest and lowest states for current use (gap vs. the US estimate, and whether the gap is clear at 95%):

| State | Using AI now | Gap (pp) | Clear at 95% |
|---|---|---|---|
| DC | 34.8% | +10.2 | no |
| CO | 30.0% | +5.4 | yes |
| FL | 29.3% | +4.7 | yes |
| NV | 28.8% | +4.2 | no |
| DE | 28.6% | +4.0 | no |
| ... | | | |
| AR | 18.4% | -6.2 | yes |
| ID | 16.4% | -8.2 | yes |
| HI | 15.7% | -8.9 | yes |
| WV | 13.8% | -10.8 | yes |
| MS | 12.2% | -12.4 | yes |

All states are in [`data/processed/btos_ai_by_state_pooled.csv`](data/processed/btos_ai_by_state_pooled.csv).

## Data source

U.S. Census Bureau, [Business Trends and Outlook Survey (BTOS)](https://www.census.gov/hfp/btos/data).
BTOS is a biweekly survey of US employer businesses. The estimates are shares of firms, with standard
errors published by the Census Bureau.

The values were taken from the BTOS data API (`https://www.census.gov/hfp/btos/api/`):

- State estimates: `periods/{period}/data/state/{state}`, answer "Yes" for the items labeled
  `AI current` and `AI future`.
- National estimates: `periods/{period}/data`, the record where every stratum (state, sector, size,
  metro area) is empty.

The same figures are in the BTOS download `State.xlsx` (Yes responses).

### Survey rounds used

| API period | Collected | Current use refers to | US, using AI | US, expect to use |
|---|---|---|---|---|
| 112 | Oct 19 to Nov 1, 2026 | Oct 5 to Oct 18 | 24.2% | 27.6% |
| 113 | Nov 2 to Nov 15, 2026 | Oct 19 to Nov 1 | 25.0% | 28.2% |
| 114 | Nov 16 to Nov 29, 2026 | Nov 2 to Nov 15 | 24.6% | 28.3% |

### Question wording

From period 112 on, the survey calls the technology "Super Intelligence or SI (formerly referred to as
Artificial Intelligence or AI)" and lists new examples (SI-powered data analysis, generative SI for
marketing, product design or coding, virtual SI agents for customer service, SI-powered forecasting or
pricing, SI-driven computer vision for quality control). The API still labels the items `AI current` and
`AI future`.

Because the wording changed, these figures are **not comparable with earlier BTOS AI estimates**, so only
the three rounds with the new wording are used. (Earlier changes: in November 2025 the question moved from
AI used "in producing goods or services" to AI used "in any of its business functions".)

## Method

1. **Pooling.** For each state and measure, the estimate is the simple mean of the published estimates in
   the three rounds. The pooled standard error is `sqrt(SE1² + SE2² + SE3²) / k`, treating the rounds as
   independent samples. This is an approximation: BTOS rotates its sample panels between rounds, so
   consecutive rounds mostly survey different firms, but not entirely.
2. **Gap vs. US.** Gap = state estimate minus the pooled US estimate, in percentage points. The color bins
   are ±1, 3, 5, 7 and 10 pp.
3. **Significance.** A gap is marked as statistically clear when
   `|gap| > 1.96 × sqrt(SE_state² + SE_US²)` (about 95% confidence). States whose gap is within the margin
   of error are drawn with a colored outline and a light fill.
4. **Missing values.** The Census Bureau suppresses estimates that don't meet its quality standards
   (shown as "S" in the downloads, null in the API). A state needs at least two published rounds for a
   measure to be shown. **Wyoming** "using AI now" was published only for period 112 (40.1%, SE 11.2), so it
   is shown as n/a. Other suppressed values: Alaska in period 112 (both measures), and North Dakota,
   Rhode Island and South Dakota "using AI now" in period 114. Those states are averaged over the rounds
   that were published.
5. **Regions.** Each bar is the simple (unweighted) average of the states in a Census region, compared with
   the simple average of all states. It is not compared with the US estimate, which weights firms rather
   than states: against that benchmark every region would look below average.

These are survey estimates of the share of firms. They don't measure how intensively firms use AI, and
small states have wide margins of error.

## Repository layout

```
data/raw/btos_ai_by_state_periods.csv     state estimates and SEs, per round (periods 112-114)
data/raw/btos_ai_national_periods.csv     US estimates and SEs, per round
data/processed/btos_ai_by_state_pooled.csv  pooled estimates, gaps, 95% flags (made by the script)
src/make_btos_ai_map.py                   builds the pooled table, the GIF, the MP4 and two still frames
output/                                   btos_ai_by_state.gif, btos_ai_by_state.mp4, frame_now.png, frame_future.png
```

Columns in the raw files: `period, state, ai_current, ai_current_se, ai_future, ai_future_se` (percent of
firms; empty cell = suppressed).

## Reproduce

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python src/make_btos_ai_map.py
```

The MP4 export needs the `ffmpeg` binary on your PATH (the GIF does not). The graphic uses the
[Inter](https://rsms.me/inter/) font when it is installed and falls back to DejaVu Sans otherwise.

To update the map with a newer round, add its rows to the two files in `data/raw/`, check that the
question wording hasn't changed, and update the dates in the subtitle and footer in the script.

## License

Code and documentation: MIT, see [LICENSE](LICENSE). BTOS data: U.S. Census Bureau, public domain.

Visualization: Guilherme Maranhão
