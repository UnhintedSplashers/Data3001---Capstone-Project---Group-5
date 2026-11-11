# Transport and uncertainty analysis (Hennie)

Export, retention, residence time and subregion connectivity for the Kuroshio region, with whole-drifter bootstrap confidence intervals. Everything here uses the **endpoint** definition (Series A direct P7/P14/P28, and Series B Markov iteration of the 7-day endpoint matrix). Only training drifters from the fixed `drifter_split.csv` are used.

## Files

| File | What it is |
|---|---|
| `hennie_transport_analysis.py` | Main script. Reads the 06 segment files, builds the transition matrix from training drifters, and computes export, retention, residence time and subregion connectivity. Runs a whole-drifter bootstrap (300 resamples) for 95% CIs, checks seasonal support, and writes tables, maps and a `summary.md`. |
| `subregions.json` | Subregion boundaries used for connectivity. Order matters: each cell goes to the first box it falls in, so the ECS shelf takes the overlap with Upstream Ryukyu. Anything not in a box is Offshore. |
| `figures/01_export_14d.png` | Probability of being outside the region after 14 days, by origin cell (direct P14). Grey hatched cells don't have enough drifters, which is not the same as zero. |
| `figures/02_export_28d.png` | Same as above for 28 days (direct P28). Fewer supported cells (25) because fewer drifters can be tracked for 28 days. |
| `figures/03_connectivity_14d.png` | Subregion connectivity at 14 days (direct P14). Rows are where the water starts, columns are where it is after 14 days, including OUT and UNRESOLVED. Each cell shows the probability and its 95% CI. |
| `figures/04_residence_days.png` | Expected days before leaving the region or reaching an unsupported cell, from the 7-day endpoint matrix. A lower bound, because UNRESOLVED also stops the clock. |
| `figures/05_export_14d_ci_width_appendix.png` | Width of the 95% CI for the 14-day export map. Shows where the estimates are less certain (appendix). |
| `markov_summary.md` | Markov results at 7/14/21/28 days: region-average export, retention and UNRESOLVED with CIs, residence time, connectivity tables, seasonal support check. |
| `direct_14d_summary.md` | Direct P14 results: export, retention, connectivity, seasonal support. |
| `direct_28d_summary.md` | Direct P28 results: export, retention, connectivity, seasonal support. |
| `markov_min10_sensitivity.md` | Same Markov analysis with the support threshold lowered from 20 to 10 drifters, to check how sensitive the results are. |

## Key results

- Export (direct): 15.6% at 7 days, 23.7% at 14 days, 42.1% at 28 days.
- Markov matches direct at 14 days (22.9% vs 23.7%) but underestimates at 28 days (29.3% vs 42.1%), so Markov projections are only reliable up to about two weeks.
- Most UNRESOLVED mass in the Markov projection is water that's still inside the region in poorly sampled cells (Markov retained + UNRESOLVED at 14 days = 77.1%, direct retained = 76.3%).
- Export is robust to the support threshold. Multi-step retention and residence time are not, so they should be read as lower bounds.
- Seasonal analysis isn't supported (4 common cells at 7 days, 1 at 14 days, 0 at 28 days).

## How to reproduce

Run from `Kuroshio_Python_Files/` after the endpoint 05/06 stages (Kyle's 7-day, Ivy's 14/28-day):

```bash
EP=endpoint_model/endpoint_06
python hennie_transport_analysis.py --series markov --steps 1 2 3 4 --segments $EP/endpoint_model_segments_1deg.csv.gz --states $EP/water_states_1deg.geojson --subregions subregions.json --out hennie_results/markov_ivy
python hennie_transport_analysis.py --series markov --steps 1 2 3 --min-drifters 10 --segments $EP/endpoint_model_segments_1deg.csv.gz --states $EP/water_states_1deg.geojson --subregions subregions.json --out hennie_results/markov_ivy_min10
python hennie_transport_analysis.py --series direct --horizon-days 14 --segments endpoint_14d/out06/endpoint_model_segments_1deg.csv.gz --states endpoint_14d/out06/water_states_1deg.geojson --subregions subregions.json --out hennie_results/direct_14d
python hennie_transport_analysis.py --series direct --horizon-days 28 --segments endpoint_28d/out06/endpoint_model_segments_1deg.csv.gz --states endpoint_28d/out06/water_states_1deg.geojson --subregions subregions.json --out hennie_results/direct_28d
```

Needs `numpy`, `pandas`, `matplotlib`, `tabulate`. Training sample at 7 days: 12,593 segments from 323 drifters (one segment with an unassigned coastal origin is skipped), which matches Kyle's run.
