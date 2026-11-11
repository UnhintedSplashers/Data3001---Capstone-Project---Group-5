# Transport & uncertainty — markov series

- Segments: `endpoint_model/endpoint_06/endpoint_model_segments_2deg.csv.gz`
- OUT label: `OUT_AT_DAY7`; UNRESOLVED kept separate, no renormalisation
- Training: 12592 segments from 323 drifters; 49/82 origin states supported (>= 10 drifters)
- Bootstrap: 300 whole-drifter resamples (training drifters), 95% percentile intervals
- Region averages are uniform over supported origin cells.

## Region summary

| horizon | metric | estimate | 95% CI |
|---|---|---|---|
| 7 | retained_in_region | 0.847 | [0.828, 0.860] |
| 7 | export_OUT | 0.153 | [0.140, 0.171] |
| 7 | unresolved | 0.000 | [0.000, 0.000] |
| 7 | stay_in_origin_cell | 0.304 | [0.273, 0.319] |
| 14 | retained_in_region | 0.735 | [0.709, 0.758] |
| 14 | export_OUT | 0.252 | [0.229, 0.277] |
| 14 | unresolved | 0.014 | [0.007, 0.021] |
| 14 | stay_in_origin_cell | 0.148 | [0.134, 0.164] |
| 21 | retained_in_region | 0.655 | [0.625, 0.684] |
| 21 | export_OUT | 0.325 | [0.296, 0.356] |
| 21 | unresolved | 0.020 | [0.011, 0.031] |
| 21 | stay_in_origin_cell | 0.089 | [0.079, 0.101] |
| 28 | retained_in_region | 0.591 | [0.558, 0.628] |
| 28 | export_OUT | 0.386 | [0.350, 0.421] |
| 28 | unresolved | 0.024 | [0.014, 0.036] |
| 28 | stay_in_origin_cell | 0.059 | [0.052, 0.071] |
| absorbing | residence_days | 67.608 | [58.777, 82.796] |
| absorbing | eventual_OUT | 0.964 | [0.941, 0.982] |
| absorbing | eventual_UNRESOLVED | 0.036 | [0.018, 0.059] |

## Connectivity at 7 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY7 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|--------------:|-------------:|
| ECS_shelf       |       0.484 |             0.411 |            0.05  |       0     |      0.016 |         0.039 |        0     |
| Upstream_Ryukyu |       0.009 |             0.597 |            0.207 |       0     |      0.124 |         0.062 |        0.001 |
| South_of_Japan  |       0.003 |             0.028 |            0.536 |       0.113 |      0.124 |         0.196 |        0     |
| Extension       |       0     |             0     |            0.001 |       0.549 |      0.101 |         0.35  |        0     |
| Offshore        |       0     |             0.014 |            0.049 |       0.047 |      0.811 |         0.08  |        0     |

## Connectivity at 14 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY7 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|--------------:|-------------:|
| ECS_shelf       |       0.22  |             0.39  |            0.198 |       0     |      0.065 |         0.06  |        0.067 |
| Upstream_Ryukyu |       0.007 |             0.38  |            0.31  |       0.017 |      0.168 |         0.115 |        0.003 |
| South_of_Japan  |       0.003 |             0.023 |            0.301 |       0.146 |      0.177 |         0.317 |        0.033 |
| Extension       |       0     |             0     |            0.001 |       0.33  |      0.149 |         0.52  |        0     |
| Offshore        |       0     |             0.017 |            0.066 |       0.068 |      0.694 |         0.155 |        0     |

## Connectivity at 21 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY7 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|--------------:|-------------:|
| ECS_shelf       |       0.105 |             0.286 |            0.313 |       0.013 |      0.108 |         0.078 |        0.098 |
| Upstream_Ryukyu |       0.005 |             0.253 |            0.313 |       0.048 |      0.21  |         0.163 |        0.009 |
| South_of_Japan  |       0.002 |             0.019 |            0.189 |       0.142 |      0.197 |         0.405 |        0.046 |
| Extension       |       0     |             0     |            0.001 |       0.221 |      0.166 |         0.612 |        0     |
| Offshore        |       0     |             0.018 |            0.068 |       0.081 |      0.608 |         0.225 |        0.001 |

## Connectivity at 28 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY7 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|--------------:|-------------:|
| ECS_shelf       |       0.051 |             0.199 |            0.342 |       0.038 |      0.154 |         0.099 |        0.116 |
| Upstream_Ryukyu |       0.003 |             0.172 |            0.274 |       0.076 |      0.247 |         0.212 |        0.015 |
| South_of_Japan  |       0.002 |             0.017 |            0.13  |       0.127 |      0.202 |         0.471 |        0.052 |
| Extension       |       0     |             0     |            0.001 |       0.162 |      0.168 |         0.669 |        0     |
| Offshore        |       0     |             0.018 |            0.064 |       0.088 |      0.539 |         0.29  |        0.001 |

## Seasonal (common supported set, >= 10 drifters/season)

| season   |   train_segments |   train_drifters |   supported_cells_this_season |   common_supported_cells |   retained_in_region_7d |   export_OUT_7d |   unresolved_7d |   stay_in_origin_cell_7d |   retained_in_region_14d |   export_OUT_14d |   unresolved_14d |   stay_in_origin_cell_14d |   retained_in_region_21d |   export_OUT_21d |   unresolved_21d |   stay_in_origin_cell_21d |   retained_in_region_28d |   export_OUT_28d |   unresolved_28d |   stay_in_origin_cell_28d |
|:---------|-----------------:|-----------------:|------------------------------:|-------------------------:|------------------------:|----------------:|----------------:|-------------------------:|-------------------------:|-----------------:|-----------------:|--------------------------:|-------------------------:|-----------------:|-----------------:|--------------------------:|-------------------------:|-----------------:|-----------------:|--------------------------:|
| DJF      |             3492 |              117 |                            19 |                        8 |                   0.965 |           0.035 |           0     |                    0.271 |                    0.605 |            0.051 |            0.343 |                     0.115 |                    0.39  |            0.059 |            0.551 |                     0.053 |                    0.251 |            0.063 |            0.686 |                     0.026 |
| MAM      |             2373 |              100 |                            13 |                        8 |                   0.941 |           0.059 |           0     |                    0.231 |                    0.527 |            0.087 |            0.386 |                     0.1   |                    0.297 |            0.101 |            0.602 |                     0.047 |                    0.16  |            0.107 |            0.733 |                     0.023 |
| JJA      |             3147 |              134 |                            27 |                        8 |                   0.872 |           0.126 |           0.002 |                    0.136 |                    0.492 |            0.152 |            0.356 |                     0.033 |                    0.264 |            0.157 |            0.579 |                     0.009 |                    0.121 |            0.159 |            0.72  |                     0.003 |
| SON      |             3580 |              142 |                            21 |                        8 |                   0.943 |           0.057 |           0     |                    0.23  |                    0.558 |            0.084 |            0.359 |                     0.089 |                    0.328 |            0.096 |            0.575 |                     0.039 |                    0.189 |            0.102 |            0.709 |                     0.019 |

Note: multi-step results assume Markov + time homogeneity. OUT_AT_DAY7 (outside R at a 7-day step) is treated as absorbing, so later re-entry is not modelled; residence days are a lower bound because UNRESOLVED also stops the clock.