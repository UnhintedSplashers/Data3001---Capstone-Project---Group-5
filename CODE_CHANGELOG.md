# Endpoint code changelog

- **Primary target changed:** first observed exit within 7 days → exact position at `t + 168 h`.
- **Quality window changed:** early-exit records are no longer allowed to stop tracking/drogue validation at the boundary; endpoint eligibility is checked through the full 168 h.
- **OUT semantics changed:** `OUT_AT_DAY7` means the endpoint is outside R, not that the track ever crossed the boundary.
- **Return behaviour retained:** `observed_outside_within_7d` and `returned_by_day7` are secondary diagnostics.
- **Spatial support recalculated:** 06 uses endpoint-valid training segments, so old support counts are historical first-exit results only.
- **Transition export changed:** endpoint matrices have in-region origin rows and destination columns for water states + `OUT_AT_DAY7` + `UNRESOLVED`. No artificial absorbing outside row is added.
- **Validation retained:** whole-drifter split, Brier scoring, baselines, bootstrap and common-grid comparison remain, but are recomputed on endpoint labels.
- **New comparison stage:** 09 quantifies the first-exit vs endpoint distinction directly.
- **New multihorizon stage:** 10 measures direct 7/14/28-day support without assuming Markov iteration.
- **New poster handoff stage:** 11 exports the exact endpoint numbers and wording needed for poster revision.
