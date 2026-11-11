# Transport & uncertainty — direct series

- Segments: `endpoint_14d/out06/endpoint_model_segments_1deg.csv.gz`
- OUT label: `OUT_AT_DAY14`; UNRESOLVED kept separate, no renormalisation
- Training: 10858 segments from 286 drifters; 45/250 origin states supported (>= 20 drifters)
- Bootstrap: 300 whole-drifter resamples (training drifters), 95% percentile intervals
- Region averages are uniform over supported origin cells.

## Region summary

| horizon | metric | estimate | 95% CI |
|---|---|---|---|
| 14 | retained_in_region | 0.763 | [0.729, 0.789] |
| 14 | export_OUT | 0.237 | [0.211, 0.271] |
| 14 | unresolved | 0.000 | [0.000, 0.001] |
| 14 | stay_in_origin_cell | 0.041 | [0.030, 0.047] |

## Connectivity at 14 days

|                 |   ECS_shelf |   Upstream_Ryukyu |   South_of_Japan |   Extension |   Offshore |   OUT_AT_DAY14 |   UNRESOLVED |
|:----------------|------------:|------------------:|-----------------:|------------:|-----------:|---------------:|-------------:|
| ECS_shelf       |       0.098 |             0.384 |            0.307 |       0     |      0.197 |          0.014 |        0     |
| Upstream_Ryukyu |       0.073 |             0.23  |            0.417 |       0.032 |      0.224 |          0.024 |        0.001 |
| South_of_Japan  |       0     |             0     |            0.393 |       0.101 |      0.216 |          0.29  |        0     |
| Extension       |       0     |             0     |            0     |       0.42  |      0.164 |          0.416 |        0     |
| Offshore        |       0     |             0.002 |            0.283 |       0.223 |      0.447 |          0.044 |        0     |

## Seasonal (common supported set, >= 10 drifters/season)

| season   |   train_segments |   train_drifters |   supported_cells_this_season |   common_supported_cells |   retained_in_region_14d |   export_OUT_14d |   unresolved_14d |   stay_in_origin_cell_14d |
|:---------|-----------------:|-----------------:|------------------------------:|-------------------------:|-------------------------:|-----------------:|-----------------:|--------------------------:|
| DJF      |             2924 |              104 |                            17 |                        1 |                    1     |            0     |            0     |                         0 |
| MAM      |             1963 |               88 |                             6 |                        1 |                    1     |            0     |            0     |                         0 |
| JJA      |             2801 |              122 |                            28 |                        1 |                    0.714 |            0.238 |            0.048 |                         0 |
| SON      |             3170 |              126 |                            17 |                        1 |                    0.827 |            0.173 |            0     |                         0 |

Note: OUT is the endpoint location only; drifters that leave and return count as inside.