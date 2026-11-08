"""Audit candidate versus formal endpoint-valid starts; do not refit the model."""
import pandas as pd
import numpy as np
from eda_extension_common import (
    KEY, add_calendar, base_parser, daily_candidates, ids, inside, load_inputs,
    plt, prepare_output, provenance, read_table, require, save_json, times,
)


def summarize(frame, groups):
    result = frame.groupby(groups, dropna=False).agg(
        candidate_starts=("retained", "size"), retained_starts=("retained", "sum"),
        candidate_drifters=("drifter_id", "nunique"))
    keep = frame.loc[frame.retained].groupby(groups, dropna=False).drifter_id.nunique()
    result["retained_drifters"] = keep.reindex(result.index, fill_value=0)
    result["excluded_starts"] = result.candidate_starts - result.retained_starts
    result["retention_rate"] = result.retained_starts / result.candidate_starts
    for status, label in [(True, "retained"), (False, "excluded")]:
        count = frame.loc[frame.retained.eq(status)].groupby(groups, dropna=False).size()
        result[f"{label}_share"] = count.reindex(result.index, fill_value=0) / max(int(frame.retained.eq(status).sum()), 1)
    return result.reset_index()


def main():
    p = base_parser(__doc__)
    p.add_argument("--candidates", help="Optional authoritative candidate-start DataFrame exported by stage 05")
    args = p.parse_args()
    tracks, segments, config, counts = load_inputs(args)
    if args.candidates:
        raw = read_table(args.candidates)
        cc = config["candidates"]
        require(raw, [cc["id"], cc["start_time"]], "candidates")
        candidate_keys = pd.DataFrame({"drifter_id": ids(raw[cc["id"]]),
                                      "start_time": times(raw[cc["start_time"]], cc.get("time_unit"))})
        if candidate_keys.duplicated(KEY).any():
            raise ValueError("Candidate keys must be unique.")
        # Filter IDs using the same scope, before joining exact observations.
        if args.scope != "all":
            candidate_keys = candidate_keys.loc[candidate_keys.drifter_id.isin(tracks.drifter_id)]
        candidates = candidate_keys.merge(tracks.rename(columns={"time": "start_time", "lon": "start_lon", "lat": "start_lat"}),
                                         on=KEY, how="left", validate="one_to_one", indicator=True)
        if not candidates._merge.eq("both").all():
            raise ValueError("Some supplied candidates have no exact observation in full tracks.")
        candidates = candidates.drop(columns="_merge")
        if not inside(candidates.start_lon, candidates.start_lat).all():
            raise ValueError("Candidate starts must have valid in-region positions.")
        candidate_source = "authoritative candidate-start keys supplied by user"
    else:
        candidates = daily_candidates(tracks)
        candidate_source = "reconstructed first position-valid in-region observation per drifter per UTC day; verify against stage 05"
    membership = segments.merge(candidates[KEY], on=KEY, how="left", indicator=True)
    if not membership._merge.eq("both").all():
        raise ValueError("Formal valid starts are absent from candidate starts. Supply --candidates from stage 05; do not change formal eligibility.")
    candidates = candidates.merge(segments[KEY].assign(retained=True), on=KEY, how="left", validate="one_to_one")
    candidates["retained"] = candidates.retained.eq(True)
    candidates = add_calendar(candidates)
    candidates["lon_bin"] = 124 + np.floor((candidates.start_lon - 124) / 2) * 2
    candidates["lat_bin"] = 27 + np.floor((candidates.start_lat - 27) / 2) * 2
    dc = config.get("drogue", {})
    if "drogue" in candidates:
        known = candidates.drogue.astype(str).str.strip().str.lower()
        attached = {str(v).strip().lower() for v in dc.get("attached_values", [])}
        detached = {str(v).strip().lower() for v in dc.get("detached_values", [])}
        if not attached or not detached or attached & detached:
            raise ValueError("Configure disjoint nonempty drogue attached_values and detached_values.")
        candidates["start_drogue"] = np.select([known.isin(attached), known.isin(detached)], ["attached", "detached"], default="unknown")
    else:
        candidates["start_drogue"] = "not_available"
    out = prepare_output(args)
    # No raw SST columns in this selection-only handoff.
    columns = KEY + ["start_lon", "start_lat", "split", "retained", "year", "month", "season", "start_drogue", "lon_bin", "lat_bin"]
    candidates[columns].to_csv(out / "candidate_selection.csv", index=False)
    tables = {}
    for name, groups in [("month", ["month"]), ("season", ["season"]), ("year", ["year"]),
                         ("grid", ["lon_bin", "lat_bin"]), ("start_drogue", ["start_drogue"]), ("split", ["split"])]:
        tables[name] = summarize(candidates, groups)
        tables[name].to_csv(out / f"selection_by_{name}.csv", index=False)
    n = len(candidates)
    k = int(candidates.retained.sum())
    save_json(out / "selection_summary.json", {"candidate_source": candidate_source,
        "candidate_starts": n, "endpoint_valid_starts": k, "excluded_starts": n-k,
        "retention_rate": k/n, "candidate_drifters": int(candidates.drifter_id.nunique()),
        "retained_drifters": int(candidates.loc[candidates.retained, "drifter_id"].nunique()),
        "candidate_starts_without_split": int(candidates.split.isna().sum()),
        "caution": "Membership is from formal endpoint-valid input, not a recomputed quality rule. Start drogue status is not whole-window status; exclusion reasons are not inferred."})
    save_json(out / "run_manifest.json", provenance(args, config, counts))
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.5), constrained_layout=True)
    axes[0].bar(["Candidate", "Retained", "Excluded"], [n, k, n-k], color=["#64748b", "#168a8a", "#d99b44"])
    axes[0].set_ylabel("Daily starts (overlapping 7-day windows)")
    axes[0].set_title(f"Selection audit ({args.scope})")
    month = tables["month"].set_index("month").reindex(range(1, 13))
    axes[1].plot(month.index, month.retention_rate, "o-", color="#168a8a")
    axes[1].set(xticks=range(1, 13), ylim=(0, 1), xlabel="Start month (UTC)", ylabel="Retained / candidate starts", title="Monthly retention")
    grid = tables["grid"].pivot(index="lat_bin", columns="lon_bin", values="retention_rate").reindex(index=[27, 29, 31, 33, 35], columns=range(124, 148, 2))
    mesh = axes[2].pcolormesh(list(range(124, 149, 2)), [27, 29, 31, 33, 35, 36], grid.to_numpy(), vmin=0, vmax=1, cmap="viridis", shading="flat")
    axes[2].set(xlabel="Longitude (E)", ylabel="Latitude (N)", title="Retention in nominal 2-degree bins")
    fig.colorbar(mesh, ax=axes[2], label="Retained / candidate starts")
    fig.savefig(out / "selection_overview.png", dpi=200)
    plt.close(fig)
    print(f"Saved selection EDA: {out.resolve()} ({k}/{n} retained; scope={args.scope})")


if __name__ == "__main__":
    main()
