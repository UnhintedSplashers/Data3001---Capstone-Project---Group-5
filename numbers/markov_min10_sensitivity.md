# Transport & uncertainty — markov series

- Segments: `endpoint_model/endpoint_06/endpoint_model_segments_1deg.csv.gz`
- OUT label: `OUT_AT_DAY7`; UNRESOLVED kept separate, no renormalisation
- Training: 12592 segments from 323 drifters; 128/250 origin states supported (>= 10 drifters)
- Bootstrap: 300 whole-drifter resamples (training drifters), 95% percentile intervals
- Region averages are uniform over supported origin cells.

## Region summary

| horizon | metric | estimate | 95% CI |
|---|---|---|---|
| 7 | retained_in_region | 0.874 | [0.857, 0.883] |
| 7 | export_OUT | 0.126 | [0.117, 0.143] |
| 7 | unresolved | 0.000 | [0.000, 0.000] |
| 7 | stay_in_origin_cell | 0.121 | [0.099, 0.125] |
| 14 | retained_in_region | 0.710 | [0.685, 0.729] |
| 14 | export_OUT | 0.206 | [0.190, 0.230] |
| 14 | unresolved | 0.084 | [0.071, 0.099] |
| 14 | stay_in_origin_cell | 0.048 | [0.043, 0.054] |
| 21 | retained_in_region | 0.600 | [0.566, 0.631] |
| 21 | export_OUT | 0.264 | [0.241, 0.296] |
| 21 | unresolved | 0.136 | [0.115, 0.157] |
| 21 | stay_in_origin_cell | 0.025 | [0.022, 0.029] |
| absorbing | residence_days | 47.439 | [42.156, 53.947] |
| absorbing | eventual_OUT | 0.612 | [0.552, 0.680] |
| absorbing | eventual_UNRESOLVED | 0.388 | [0.320, 0.448] |

## Connectivity at 7 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY7 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|--------------:|-------------:|
| ECS_shelf       |       0.308 |             0.469 |            0.117 |       0     |      0.099 |         0.005 |        0     |
| Upstream_Ryukyu |       0.074 |             0.548 |            0.122 |       0     |      0.196 |         0.058 |        0.001 |
| South_of_Japan  |       0     |             0.001 |            0.501 |       0.137 |      0.227 |         0.133 |        0     |
| Extension       |       0     |             0     |            0     |       0.545 |      0.133 |         0.322 |        0     |
| Offshore        |       0     |             0.008 |            0.083 |       0.065 |      0.77  |         0.074 |        0     |

## Connectivity at 14 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY7 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|--------------:|-------------:|
| ECS_shelf       |       0.07  |             0.258 |            0.231 |       0     |      0.186 |         0.008 |        0.247 |
| Upstream_Ryukyu |       0.043 |             0.31  |            0.255 |       0.01  |      0.233 |         0.088 |        0.062 |
| South_of_Japan  |       0     |             0     |            0.238 |       0.162 |      0.236 |         0.232 |        0.131 |
| Extension       |       0     |             0     |            0     |       0.35  |      0.167 |         0.48  |        0.003 |
| Offshore        |       0     |             0.01  |            0.093 |       0.083 |      0.595 |         0.133 |        0.086 |

## Connectivity at 21 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY7 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|--------------:|-------------:|
| ECS_shelf       |       0.018 |             0.12  |            0.311 |       0.02  |      0.18  |         0.013 |        0.338 |
| Upstream_Ryukyu |       0.017 |             0.179 |            0.3   |       0.034 |      0.245 |         0.113 |        0.11  |
| South_of_Japan  |       0     |             0     |            0.124 |       0.15  |      0.21  |         0.306 |        0.21  |
| Extension       |       0     |             0     |            0     |       0.252 |      0.178 |         0.566 |        0.004 |
| Offshore        |       0     |             0.01  |            0.087 |       0.092 |      0.485 |         0.185 |        0.142 |

## Seasonal (common supported set, >= 10 drifters/season)

| season   |   train_segments |   train_drifters |   supported_cells_this_season |   common_supported_cells |   retained_in_region_7d |   export_OUT_7d |   unresolved_7d |   stay_in_origin_cell_7d |   retained_in_region_14d |   export_OUT_14d |   unresolved_14d |   stay_in_origin_cell_14d |   retained_in_region_21d |   export_OUT_21d |   unresolved_21d |   stay_in_origin_cell_21d |
|:---------|-----------------:|-----------------:|------------------------------:|-------------------------:|------------------------:|----------------:|----------------:|-------------------------:|-------------------------:|-----------------:|-----------------:|--------------------------:|-------------------------:|-----------------:|-----------------:|--------------------------:|
| DJF      |             3492 |              117 |                            20 |                        4 |                   1     |           0     |               0 |                    0.069 |                    0.189 |            0     |            0.811 |                     0.015 |                    0.029 |            0     |            0.971 |                     0.003 |
| MAM      |             2373 |              100 |                             9 |                        4 |                   0.994 |           0.006 |               0 |                    0     |                    0.181 |            0.006 |            0.813 |                     0     |                    0.006 |            0.006 |            0.988 |                     0     |
| JJA      |             3147 |              134 |                            38 |                        4 |                   0.958 |           0.042 |               0 |                    0     |                    0.087 |            0.042 |            0.871 |                     0     |                    0     |            0.042 |            0.958 |                     0     |
| SON      |             3580 |              142 |                            27 |                        4 |                   0.98  |           0.02  |               0 |                    0.015 |                    0.176 |            0.02  |            0.803 |                     0     |                    0.015 |            0.02  |            0.965 |                     0     |

Note: multi-step results assume Markov + time homogeneity. OUT is first exit (no re-entry); residence days are a lower bound because UNRESOLVED also stops the clock.