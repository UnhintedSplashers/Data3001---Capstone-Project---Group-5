# Transport & uncertainty — markov series

- Segments: `endpoint_model/endpoint_06/endpoint_model_segments_2deg.csv.gz`
- OUT label: `OUT_AT_DAY7`; UNRESOLVED kept separate, no renormalisation
- Training: 12592 segments from 323 drifters; 35/82 origin states supported (>= 20 drifters)
- Bootstrap: 300 whole-drifter resamples (training drifters), 95% percentile intervals
- Region averages are uniform over supported origin cells.

## Region summary

| horizon | metric | estimate | 95% CI |
|---|---|---|---|
| 7 | retained_in_region | 0.863 | [0.846, 0.875] |
| 7 | export_OUT | 0.137 | [0.125, 0.154] |
| 7 | unresolved | 0.000 | [0.000, 0.000] |
| 7 | stay_in_origin_cell | 0.274 | [0.245, 0.293] |
| 14 | retained_in_region | 0.688 | [0.658, 0.709] |
| 14 | export_OUT | 0.220 | [0.200, 0.244] |
| 14 | unresolved | 0.092 | [0.079, 0.108] |
| 14 | stay_in_origin_cell | 0.126 | [0.113, 0.143] |
| 21 | retained_in_region | 0.562 | [0.523, 0.592] |
| 21 | export_OUT | 0.280 | [0.253, 0.308] |
| 21 | unresolved | 0.158 | [0.135, 0.182] |
| 21 | stay_in_origin_cell | 0.071 | [0.062, 0.085] |
| 28 | retained_in_region | 0.464 | [0.418, 0.502] |
| 28 | export_OUT | 0.327 | [0.295, 0.358] |
| 28 | unresolved | 0.209 | [0.180, 0.237] |
| 28 | stay_in_origin_cell | 0.044 | [0.038, 0.056] |
| absorbing | residence_days | 41.370 | [36.594, 46.920] |
| absorbing | eventual_OUT | 0.579 | [0.520, 0.638] |
| absorbing | eventual_UNRESOLVED | 0.421 | [0.362, 0.480] |

## Connectivity at 7 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY7 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|--------------:|-------------:|
| ECS_shelf       |       0.484 |             0.411 |            0.05  |       0     |      0.016 |         0.039 |        0     |
| Upstream_Ryukyu |       0.009 |             0.597 |            0.207 |       0     |      0.124 |         0.062 |        0.001 |
| South_of_Japan  |       0     |             0.023 |            0.554 |       0.11  |      0.171 |         0.142 |        0     |
| Extension       |       0     |             0     |            0.001 |       0.551 |      0.115 |         0.333 |        0     |
| Offshore        |       0     |             0.022 |            0.068 |       0.084 |      0.763 |         0.063 |        0     |

## Connectivity at 14 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY7 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|--------------:|-------------:|
| ECS_shelf       |       0.218 |             0.384 |            0.168 |       0     |      0.065 |         0.06  |        0.105 |
| Upstream_Ryukyu |       0.007 |             0.378 |            0.297 |       0.013 |      0.163 |         0.114 |        0.028 |
| South_of_Japan  |       0     |             0.01  |            0.292 |       0.147 |      0.186 |         0.237 |        0.127 |
| Extension       |       0     |             0     |            0.001 |       0.34  |      0.165 |         0.489 |        0.006 |
| Offshore        |       0     |             0.021 |            0.07  |       0.117 |      0.541 |         0.116 |        0.135 |

## Connectivity at 21 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY7 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|--------------:|-------------:|
| ECS_shelf       |       0.102 |             0.274 |            0.262 |       0.01  |      0.103 |         0.077 |        0.172 |
| Upstream_Ryukyu |       0.004 |             0.249 |            0.289 |       0.038 |      0.183 |         0.159 |        0.078 |
| South_of_Japan  |       0     |             0.005 |            0.159 |       0.148 |      0.16  |         0.309 |        0.218 |
| Extension       |       0     |             0     |            0.001 |       0.234 |      0.18  |         0.576 |        0.01  |
| Offshore        |       0     |             0.016 |            0.053 |       0.127 |      0.417 |         0.164 |        0.223 |

## Connectivity at 28 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY7 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|--------------:|-------------:|
| ECS_shelf       |       0.049 |             0.183 |            0.278 |       0.029 |      0.133 |         0.097 |        0.231 |
| Upstream_Ryukyu |       0.003 |             0.167 |            0.242 |       0.061 |      0.187 |         0.2   |        0.141 |
| South_of_Japan  |       0     |             0.003 |            0.088 |       0.134 |      0.136 |         0.362 |        0.277 |
| Extension       |       0     |             0     |            0.001 |       0.173 |      0.175 |         0.633 |        0.018 |
| Offshore        |       0     |             0.011 |            0.037 |       0.126 |      0.331 |         0.208 |        0.287 |

## Seasonal (common supported set, >= 10 drifters/season)

| season   |   train_segments |   train_drifters |   supported_cells_this_season |   common_supported_cells |   retained_in_region_7d |   export_OUT_7d |   unresolved_7d |   stay_in_origin_cell_7d |   retained_in_region_14d |   export_OUT_14d |   unresolved_14d |   stay_in_origin_cell_14d |   retained_in_region_21d |   export_OUT_21d |   unresolved_21d |   stay_in_origin_cell_21d |   retained_in_region_28d |   export_OUT_28d |   unresolved_28d |   stay_in_origin_cell_28d |
|:---------|-----------------:|-----------------:|------------------------------:|-------------------------:|------------------------:|----------------:|----------------:|-------------------------:|-------------------------:|-----------------:|-----------------:|--------------------------:|-------------------------:|-----------------:|-----------------:|--------------------------:|-------------------------:|-----------------:|-----------------:|--------------------------:|
| DJF      |             3492 |              117 |                            19 |                        8 |                   0.965 |           0.035 |           0     |                    0.271 |                    0.605 |            0.051 |            0.343 |                     0.115 |                    0.39  |            0.059 |            0.551 |                     0.053 |                    0.251 |            0.063 |            0.686 |                     0.026 |
| MAM      |             2373 |              100 |                            13 |                        8 |                   0.941 |           0.059 |           0     |                    0.231 |                    0.527 |            0.087 |            0.386 |                     0.1   |                    0.297 |            0.101 |            0.602 |                     0.047 |                    0.16  |            0.107 |            0.733 |                     0.023 |
| JJA      |             3147 |              134 |                            27 |                        8 |                   0.872 |           0.126 |           0.002 |                    0.136 |                    0.492 |            0.152 |            0.356 |                     0.033 |                    0.264 |            0.157 |            0.579 |                     0.009 |                    0.121 |            0.159 |            0.72  |                     0.003 |
| SON      |             3580 |              142 |                            21 |                        8 |                   0.943 |           0.057 |           0     |                    0.23  |                    0.558 |            0.084 |            0.359 |                     0.089 |                    0.328 |            0.096 |            0.575 |                     0.039 |                    0.189 |            0.102 |            0.709 |                     0.019 |

Note: multi-step results assume Markov + time homogeneity. OUT_AT_DAY7 (outside R at a 7-day step) is treated as absorbing, so later re-entry is not modelled; residence days are a lower bound because UNRESOLVED also stops the clock.