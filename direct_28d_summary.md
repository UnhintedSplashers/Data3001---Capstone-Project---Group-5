# Transport & uncertainty — direct series

- Segments: `endpoint_28d/out06/endpoint_model_segments_2deg.csv.gz`
- OUT label: `OUT_AT_DAY28`; UNRESOLVED kept separate, no renormalisation
- Training: 8542 segments from 227 drifters; 24/82 origin states supported (>= 20 drifters)
- Bootstrap: 300 whole-drifter resamples (training drifters), 95% percentile intervals
- Region averages are uniform over supported origin cells.

## Region summary

| horizon | metric | estimate | 95% CI |
|---|---|---|---|
| 28 | retained_in_region | 0.654 | [0.602, 0.699] |
| 28 | export_OUT | 0.346 | [0.301, 0.398] |
| 28 | unresolved | 0.000 | [0.000, 0.000] |
| 28 | stay_in_origin_cell | 0.070 | [0.052, 0.082] |

## Connectivity at 28 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY28 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|---------------:|-------------:|
| ECS_shelf       |       0.241 |             0.221 |            0.251 |       0.048 |      0.135 |          0.103 |            0 |
| Upstream_Ryukyu |       0.003 |             0.15  |            0.271 |       0.087 |      0.308 |          0.181 |            0 |
| South_of_Japan  |       0     |             0.006 |            0.23  |       0.082 |      0.216 |          0.465 |            0 |
| Extension       |       0     |             0     |            0     |       0.256 |      0.194 |          0.55  |            0 |
| Offshore        |       0     |             0.011 |            0.056 |       0.186 |      0.582 |          0.165 |            0 |

## Seasonal (common supported set, >= 10 drifters/season)

| season   |   train_segments |   train_drifters |   supported_cells_this_season |   common_supported_cells |
|:---------|-----------------:|-----------------:|------------------------------:|-------------------------:|
| DJF      |             2185 |               82 |                             9 |                        0 |
| MAM      |             1456 |               59 |                             2 |                        0 |
| JJA      |             2327 |              101 |                            14 |                        0 |
| SON      |             2574 |              102 |                            17 |                        0 |

Note: OUT is the endpoint location only; drifters that leave and return count as inside.