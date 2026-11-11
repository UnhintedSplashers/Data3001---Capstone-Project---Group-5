# Transport & uncertainty — markov series

- Segments: `endpoint_model/endpoint_06/endpoint_model_segments_1deg.csv.gz`
- OUT label: `OUT_AT_DAY7`; UNRESOLVED kept separate, no renormalisation
- Training: 12592 segments from 323 drifters; 47/250 origin states supported (>= 20 drifters)
- Bootstrap: 300 whole-drifter resamples (training drifters), 95% percentile intervals
- Region averages are uniform over supported origin cells.

## Region summary

| horizon | metric | estimate | 95% CI |
|---|---|---|---|
| 7 | retained_in_region | 0.843 | [0.821, 0.856] |
| 7 | export_OUT | 0.156 | [0.143, 0.179] |
| 7 | unresolved | 0.000 | [0.000, 0.001] |
| 7 | stay_in_origin_cell | 0.081 | [0.062, 0.090] |
| 14 | retained_in_region | 0.491 | [0.458, 0.516] |
| 14 | export_OUT | 0.229 | [0.211, 0.261] |
| 14 | unresolved | 0.280 | [0.258, 0.302] |
| 14 | stay_in_origin_cell | 0.024 | [0.020, 0.030] |
| 21 | retained_in_region | 0.299 | [0.261, 0.330] |
| 21 | export_OUT | 0.269 | [0.248, 0.303] |
| 21 | unresolved | 0.432 | [0.400, 0.462] |
| 21 | stay_in_origin_cell | 0.010 | [0.008, 0.013] |
| 28 | retained_in_region | 0.177 | [0.141, 0.207] |
| 28 | export_OUT | 0.293 | [0.268, 0.327] |
| 28 | unresolved | 0.530 | [0.493, 0.564] |
| 28 | stay_in_origin_cell | 0.005 | [0.004, 0.007] |
| absorbing | residence_days | 21.463 | [20.054, 22.831] |
| absorbing | eventual_OUT | 0.338 | [0.306, 0.375] |
| absorbing | eventual_UNRESOLVED | 0.662 | [0.625, 0.694] |

## Connectivity at 7 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY7 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|--------------:|-------------:|
| ECS_shelf       |       0.204 |             0.59  |            0.066 |       0     |      0.133 |         0.007 |        0     |
| Upstream_Ryukyu |       0.102 |             0.421 |            0.222 |       0     |      0.246 |         0.007 |        0.002 |
| South_of_Japan  |       0     |             0     |            0.603 |       0.073 |      0.167 |         0.157 |        0     |
| Extension       |       0     |             0     |            0     |       0.56  |      0.137 |         0.303 |        0     |
| Offshore        |       0     |             0.001 |            0.397 |       0.139 |      0.448 |         0.014 |        0     |

## Connectivity at 14 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY7 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|--------------:|-------------:|
| ECS_shelf       |       0.032 |             0.263 |            0.267 |       0     |      0.218 |         0.008 |        0.21  |
| Upstream_Ryukyu |       0.03  |             0.16  |            0.358 |       0.015 |      0.205 |         0.009 |        0.224 |
| South_of_Japan  |       0     |             0     |            0.17  |       0.043 |      0.04  |         0.231 |        0.516 |
| Extension       |       0     |             0     |            0     |       0.335 |      0.112 |         0.441 |        0.112 |
| Offshore        |       0     |             0     |            0.237 |       0.133 |      0.167 |         0.029 |        0.434 |

## Connectivity at 21 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY7 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|--------------:|-------------:|
| ECS_shelf       |       0.006 |             0.09  |            0.315 |       0.015 |      0.159 |         0.009 |        0.406 |
| Upstream_Ryukyu |       0.007 |             0.055 |            0.285 |       0.023 |      0.132 |         0.011 |        0.487 |
| South_of_Japan  |       0     |             0     |            0.064 |       0.029 |      0.015 |         0.268 |        0.625 |
| Extension       |       0     |             0     |            0     |       0.212 |      0.08  |         0.515 |        0.193 |
| Offshore        |       0     |             0     |            0.095 |       0.095 |      0.072 |         0.047 |        0.691 |

## Connectivity at 28 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY7 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|--------------:|-------------:|
| ECS_shelf       |       0.001 |             0.028 |            0.218 |       0.02  |      0.096 |         0.011 |        0.625 |
| Upstream_Ryukyu |       0.001 |             0.018 |            0.17  |       0.022 |      0.073 |         0.013 |        0.702 |
| South_of_Japan  |       0     |             0     |            0.025 |       0.019 |      0.008 |         0.286 |        0.663 |
| Extension       |       0     |             0     |            0     |       0.137 |      0.053 |         0.559 |        0.251 |
| Offshore        |       0     |             0     |            0.036 |       0.065 |      0.034 |         0.064 |        0.801 |

## Seasonal (common supported set, >= 10 drifters/season)

| season   |   train_segments |   train_drifters |   supported_cells_this_season |   common_supported_cells |   retained_in_region_7d |   export_OUT_7d |   unresolved_7d |   stay_in_origin_cell_7d |   retained_in_region_14d |   export_OUT_14d |   unresolved_14d |   stay_in_origin_cell_14d |   retained_in_region_21d |   export_OUT_21d |   unresolved_21d |   stay_in_origin_cell_21d |   retained_in_region_28d |   export_OUT_28d |   unresolved_28d |   stay_in_origin_cell_28d |
|:---------|-----------------:|-----------------:|------------------------------:|-------------------------:|------------------------:|----------------:|----------------:|-------------------------:|-------------------------:|-----------------:|-----------------:|--------------------------:|-------------------------:|-----------------:|-----------------:|--------------------------:|-------------------------:|-----------------:|-----------------:|--------------------------:|
| DJF      |             3492 |              117 |                            20 |                        4 |                   1     |           0     |               0 |                    0.069 |                    0.189 |            0     |            0.811 |                     0.015 |                    0.029 |            0     |            0.971 |                     0.003 |                    0.006 |            0     |            0.994 |                     0.001 |
| MAM      |             2373 |              100 |                             9 |                        4 |                   0.994 |           0.006 |               0 |                    0     |                    0.181 |            0.006 |            0.813 |                     0     |                    0.006 |            0.006 |            0.988 |                     0     |                    0     |            0.006 |            0.994 |                     0     |
| JJA      |             3147 |              134 |                            38 |                        4 |                   0.958 |           0.042 |               0 |                    0     |                    0.087 |            0.042 |            0.871 |                     0     |                    0     |            0.042 |            0.958 |                     0     |                    0     |            0.042 |            0.958 |                     0     |
| SON      |             3580 |              142 |                            27 |                        4 |                   0.98  |           0.02  |               0 |                    0.015 |                    0.176 |            0.02  |            0.803 |                     0     |                    0.015 |            0.02  |            0.965 |                     0     |                    0.001 |            0.02  |            0.979 |                     0     |

Note: multi-step results assume Markov + time homogeneity. OUT_AT_DAY7 (outside R at a 7-day step) is treated as absorbing, so later re-entry is not modelled; residence days are a lower bound because UNRESOLVED also stops the clock.