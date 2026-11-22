# -*- coding: utf-8 -*-
"""Match each drifter to its exact seven-day endpoint and classify inside, outside and missing outcomes."""
import json
import pandas as pd
import matplotlib.pyplot as plt
from kuroshio_common import OUT, load_processed, save_json, in_box, support_table, map_values

def main():
    clean, regional, source = load_processed()
    print("Matching exact seven-day endpoints...", flush=True)

    starts = regional.copy()
    starts["date_utc"] = starts.time.dt.floor("D")
    starts = starts.drop_duplicates(["id", "date_utc"]).copy()
    starts["target_time"] = starts.time + pd.Timedelta(days=7)

    future_vars = ["id", "time", "lon", "lat"]
    if "drogue_status" in clean:
        future_vars.append("drogue_status")
    future = clean[future_vars].rename(columns={
        "time": "target_time", "lon": "future_lon", "lat": "future_lat", "drogue_status": "future_drogue_status"
    })
    pairs = starts.merge(future, on=["id", "target_time"], how="left", validate="many_to_one", indicator=True)
    pairs["valid_future"] = pairs["_merge"].eq("both")
    pairs["destination"] = "missing_future"
    inside_future = in_box(pairs["future_lon"], pairs["future_lat"])
    pairs.loc[pairs.valid_future & inside_future, "destination"] = "inside"
    pairs.loc[pairs.valid_future & ~inside_future, "destination"] = "outside"
    pairs = pairs.drop(columns="_merge")
    valid_pairs = pairs.loc[pairs.valid_future].copy()
    pair_summary = {
        "daily_starts": len(pairs), "valid_7day_pairs": len(valid_pairs),
        "distinct_drifters_with_valid_pairs": int(valid_pairs.id.nunique()),
        "missing_future_fraction": float((~pairs.valid_future).mean()),
        "outside_fraction_among_valid_pairs": float(valid_pairs.destination.eq("outside").mean()) if len(valid_pairs) else None,
    }
    if "drogue_status" in pairs:
        # Endpoint status check only; do not claim this proves every intermediate hour was drogued.
        both_drogued = pairs.valid_future & pairs.drogue_status.eq(1) & pairs.future_drogue_status.eq(1)
        pair_summary["pairs_drogued_at_both_endpoints"] = int(both_drogued.sum())
        pair_summary["drifters_drogued_at_both_endpoints"] = int(pairs.loc[both_drogued, "id"].nunique())
    save_json(pair_summary, "seven_day_summary.json")
    pairs.to_pickle(OUT / "seven_day_pairs.pkl")
    print(json.dumps(pair_summary, ensure_ascii=False, indent=2))

    pair_support = support_table(valid_pairs)
    pair_support = pair_support.rename(columns={"obs": "pairs"})
    pair_support.reset_index().to_json(OUT / "seven_day_grid_support.json", orient="records", indent=2)
    fig, ax = plt.subplots(figsize=(11, 4))
    map_values(ax, pair_support["drifters"], "Distinct drifters with valid 7-day endpoints")
    fig.tight_layout(); fig.savefig(OUT / "05_seven_day_support.png", dpi=160); plt.close(fig)
    print(pair_support)

    print("Seven-day checks complete. Results in:", OUT)


if __name__ == "__main__":
    main()
