# Transport & uncertainty — direct series

- Segments: `endpoint_14d/out06/endpoint_model_segments_2deg.csv.gz`
- OUT label: `OUT_AT_DAY14`; UNRESOLVED kept separate, no renormalisation
- Training: 10858 segments from 286 drifters; 27/82 origin states supported (>= 20 drifters)
- Bootstrap: 300 whole-drifter resamples (training drifters), 95% percentile intervals
- Region averages are uniform over supported origin cells.

## Region summary

| horizon | metric | estimate | 95% CI |
|---|---|---|---|
| 14 | retained_in_region | 0.768 | [0.741, 0.794] |
| 14 | export_OUT | 0.231 | [0.206, 0.259] |
| 14 | unresolved | 0.000 | [0.000, 0.000] |
| 14 | stay_in_origin_cell | 0.137 | [0.115, 0.149] |

## Connectivity at 14 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY14 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|---------------:|-------------:|
| ECS_shelf       |       0.36  |             0.34  |            0.195 |       0     |      0.052 |          0.053 |        0.001 |
| Upstream_Ryukyu |       0.002 |             0.31  |            0.381 |       0.04  |      0.186 |          0.081 |        0     |
| South_of_Japan  |       0     |             0.008 |            0.344 |       0.102 |      0.265 |          0.28  |        0     |
| Extension       |       0     |             0     |            0     |       0.394 |      0.149 |          0.457 |        0     |
| Offshore        |       0     |             0.044 |            0.079 |       0.168 |      0.611 |          0.098 |        0     |

## Seasonal (common supported set, >= 10 drifters/season)

| season   |   train_segments |   train_drifters |   supported_cells_this_season |   common_supported_cells |   retained_in_region_14d |   export_OUT_14d |   unresolved_14d |   stay_in_origin_cell_14d |
|:---------|-----------------:|-----------------:|------------------------------:|-------------------------:|-------------------------:|-----------------:|-----------------:|--------------------------:|
| DJF      |             2924 |              104 |                            13 |                        2 |                    0.929 |            0.071 |            0     |                     0.087 |
| MAM      |             1963 |               88 |                             5 |                        2 |                    0.974 |            0.026 |            0     |                     0.05  |
| JJA      |             2801 |              122 |                            22 |                        2 |                    0.802 |            0.189 |            0.009 |                     0.018 |
| SON      |             3170 |              126 |                            21 |                        2 |                    0.959 |            0.041 |            0     |                     0.038 |

Note: OUT is the endpoint location only; drifters that leave and return count as inside.