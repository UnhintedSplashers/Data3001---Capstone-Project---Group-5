# Transport & uncertainty — direct series

- Segments: `endpoint_28d/out06/endpoint_model_segments_1deg.csv.gz`
- OUT label: `OUT_AT_DAY28`; UNRESOLVED kept separate, no renormalisation
- Training: 8542 segments from 227 drifters; 25/250 origin states supported (>= 20 drifters)
- Bootstrap: 300 whole-drifter resamples (training drifters), 95% percentile intervals
- Region averages are uniform over supported origin cells.

## Region summary

| horizon | metric | estimate | 95% CI |
|---|---|---|---|
| 28 | retained_in_region | 0.579 | [0.519, 0.631] |
| 28 | export_OUT | 0.421 | [0.369, 0.481] |
| 28 | unresolved | 0.000 | [0.000, 0.000] |
| 28 | stay_in_origin_cell | 0.014 | [0.006, 0.022] |

## Connectivity at 28 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY28 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|---------------:|-------------:|
| ECS_shelf       |       0.104 |             0.119 |            0.339 |       0.09  |      0.301 |          0.047 |            0 |
| Upstream_Ryukyu |       0.059 |             0.105 |            0.306 |       0.098 |      0.332 |          0.1   |            0 |
| South_of_Japan  |       0     |             0     |            0.253 |       0     |      0     |          0.747 |            0 |
| Extension       |       0     |             0     |            0     |       0.193 |      0.135 |          0.672 |            0 |
| Offshore        |       0     |             0     |            0.212 |       0.199 |      0.36  |          0.23  |            0 |

## Seasonal (common supported set, >= 10 drifters/season)

| season   |   train_segments |   train_drifters |   supported_cells_this_season |   common_supported_cells |
|:---------|-----------------:|-----------------:|------------------------------:|-------------------------:|
| DJF      |             2185 |               82 |                             9 |                        0 |
| MAM      |             1456 |               59 |                             1 |                        0 |
| JJA      |             2327 |              101 |                            24 |                        0 |
| SON      |             2574 |              102 |                            10 |                        0 |

Note: OUT is the endpoint location only; drifters that leave and return count as inside.