"""Hennie — transport & uncertainty analysis (DATA3001 Group 5).

Works on the segment files produced by the group pipeline:

  Series A (direct endpoint), e.g. Kyle's
      endpoint_model/.../endpoint_model_segments_1deg.csv.gz   (OUT label: OUT_AT_DAY7)
      or Ivy's 14/28-day equivalents                          (OUT label: OUT_AT_ENDPOINT etc.)
  Series B (7-day first-exit Markov), e.g.
      .../model_segments_1deg.csv.gz from the first-exit 06    (OUT label: OUT)

Required columns: id, split, origin_state, destination_state. Optional: start_time
(for seasonal analysis). The water-state GeoJSON comes from the same 06 run.

Outputs (in --out):
  cell_metrics.csv          per-origin retention / export / unresolved (+ residence for markov), with bootstrap CI
  region_summary.csv        region-averaged metrics per horizon, with CI
  connectivity_<h>d.csv     subregion -> subregion (+OUT, UNRESOLVED) matrices, point + CI
  seasonal_summary.csv      seasonal region metrics on a common supported set (if start_time exists)
  maps/*.png, connectivity_<h>d.png
  summary.md                short write-up of the numbers

Rules followed from the group proposal:
  * training drifters only; fixed split untouched
  * OUT and UNRESOLVED kept separate; nothing is renormalised after excluding them
  * markov: OUT and UNRESOLVED absorbing; mass reaching an unsupported water state goes to UNRESOLVED next step
  * bootstrap resamples whole drifters (not segments)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import warnings

import numpy as np

warnings.filterwarnings("ignore", category=RuntimeWarning)
import pandas as pd

UNRESOLVED = "UNRESOLVED"
UNASSIGNED = "UNASSIGNED"

# Provisional subregions (first match wins). Override with --subregions JSON:
# [{"name": "ECS", "west":124, "east":128, "south":27, "north":36}, ...]; unmatched -> "Offshore".
DEFAULT_SUBREGIONS = [
    {"name": "ECS_shelf", "west": 124, "east": 128, "south": 27, "north": 36},
    {"name": "South_of_Japan", "west": 128, "east": 140, "south": 31, "north": 36},
    {"name": "Extension", "west": 140, "east": 148, "south": 33, "north": 36},
]
OTHER_SUBREGION = "Offshore"
SEASONS = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM",
           6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"}


# ----------------------------------------------------------------------------- io
def load_segments(path: Path) -> pd.DataFrame:
    path = Path(path)
    if path.suffix == ".pkl":
        df = pd.read_pickle(path)
    else:
        df = pd.read_csv(path, dtype={"id": str})
    df["id"] = df["id"].astype(str)
    need = {"id", "split", "origin_state", "destination_state"}
    missing = need - set(df.columns)
    if missing:
        raise ValueError(f"Segment file is missing columns: {sorted(missing)}")
    if "start_time" in df.columns:
        df["start_time"] = pd.to_datetime(df["start_time"], utc=True, errors="coerce")
    return df


def load_states(path: Path):
    gj = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    rows, geoms = [], {}
    for f in gj["features"]:
        p = f["properties"]
        rows.append(p)
        geoms[p["state_id"]] = f["geometry"]
    states = pd.DataFrame(rows).sort_values("state_id").reset_index(drop=True)
    return states, geoms


def detect_out_label(dest: pd.Series, given: str | None) -> str:
    if given:
        return given
    cands = sorted({d for d in dest.unique() if str(d).upper().startswith("OUT")})
    if len(cands) != 1:
        raise ValueError(f"Cannot auto-detect OUT label (found {cands}); pass --out-label.")
    return cands[0]


def assign_subregions(states: pd.DataFrame, boxes) -> pd.Series:
    lon, lat = states["representative_lon"].to_numpy(), states["representative_lat"].to_numpy()
    out = np.full(len(states), OTHER_SUBREGION, dtype=object)
    done = np.zeros(len(states), bool)
    for b in boxes:
        m = (~done) & (lon >= b["west"]) & (lon < b["east"]) & (lat >= b["south"]) & (lat < b["north"])
        out[m] = b["name"]
        done |= m
    return pd.Series(out, index=states["state_id"].to_numpy())


# ----------------------------------------------------------------------------- model
class Model:
    """Holds state indexing and turns (weighted) training counts into P."""

    def __init__(self, train: pd.DataFrame, states: list[str], out_label: str, min_drifters: int,
                 supported: list[str] | None = None):
        self.states = states
        self.out_label = out_label
        self.outcomes = states + [out_label, UNRESOLVED]
        self.n_s = len(states)
        self.i_out, self.i_unres = self.n_s, self.n_s + 1
        sidx = {s: i for i, s in enumerate(states)}
        oidx = {s: i for i, s in enumerate(self.outcomes)}

        t = train.loc[train.origin_state.isin(sidx) & train.destination_state.isin(oidx)].copy()
        self.dropped = int(len(train) - len(t))
        self.o = t.origin_state.map(sidx).to_numpy(int)
        self.d = t.destination_state.map(oidx).to_numpy(int)
        ids = t["id"].to_numpy()
        self.drifters, self.seg_drifter = np.unique(ids, return_inverse=True)
        self.train = t

        if supported is None:
            nd = t.groupby("origin_state")["id"].nunique()
            supported = sorted(nd.index[nd >= min_drifters])
        self.supported = supported
        self.sup_mask = np.zeros(self.n_s, bool)
        self.sup_mask[[sidx[s] for s in supported]] = True

    def counts(self, seg_weights=None) -> np.ndarray:
        k = len(self.outcomes)
        flat = np.bincount(self.o * k + self.d, weights=seg_weights, minlength=self.n_s * k)
        return flat.reshape(self.n_s, k)

    def endpoint_P(self, counts) -> np.ndarray:
        """Rectangular P (water origins x outcomes). Unsupported / empty rows are NaN."""
        tot = counts.sum(1)
        P = np.full(counts.shape, np.nan)
        ok = self.sup_mask & (tot > 0)
        P[ok] = counts[ok] / tot[ok, None]
        return P

    def markov_S(self, counts) -> np.ndarray:
        """Square absorbing operator over water states + OUT + UNRESOLVED."""
        P = self.endpoint_P(counts)
        n = self.n_s + 2
        S = np.zeros((n, n))
        ok = np.isfinite(P).all(1)
        S[:self.n_s][ok] = P[ok]
        S[np.where(~ok)[0], self.i_unres] = 1.0          # no reliable outgoing row
        S[self.i_out, self.i_out] = 1.0
        S[self.i_unres, self.i_unres] = 1.0
        return S


# ----------------------------------------------------------------------------- metrics
def horizon_matrices(model: Model, counts, series: str, steps, horizon_days: int):
    """Return {days: P_h (water origins x outcomes)}."""
    if series == "direct":
        return {horizon_days: model.endpoint_P(counts)}
    S = model.markov_S(counts)
    out, Sn, k = {}, np.eye(len(S)), 0
    for n in sorted(steps):
        while k < n:
            Sn = Sn @ S
            k += 1
        Ph = Sn[:model.n_s].copy()
        Ph[~model.sup_mask] = np.nan                     # only report supported origins
        out[7 * n] = Ph
    return out


def cell_metrics(model: Model, Ph: np.ndarray) -> dict[str, np.ndarray]:
    ns = model.n_s
    return {
        "retained_in_region": Ph[:, :ns].sum(1) if np.isfinite(Ph).any() else np.full(ns, np.nan),
        "export_OUT": Ph[:, model.i_out],
        "unresolved": Ph[:, model.i_unres],
        "stay_in_origin_cell": np.diag(Ph[:, :ns]),
    }


def residence(model: Model, counts):
    """Markov only: expected 7-day steps before OUT/UNRESOLVED, and absorption split."""
    S = model.markov_S(counts)
    ns = model.n_s
    Q = S[:ns, :ns]
    N = np.linalg.solve(np.eye(ns) - Q, np.eye(ns))
    steps = N.sum(1)
    absorb = N @ S[:ns, ns:]
    res = {"residence_days": 7 * steps, "eventual_OUT": absorb[:, 0], "eventual_UNRESOLVED": absorb[:, 1]}
    for k in res:
        res[k] = np.where(model.sup_mask, res[k], np.nan)
    return res


def connectivity(model: Model, Ph: np.ndarray, sub: pd.Series, names: list[str]) -> pd.DataFrame:
    """Uniform average over supported origin cells in A of mass landing in B (+OUT, UNRESOLVED)."""
    ns = model.n_s
    sub_arr = sub.reindex(model.states).to_numpy()
    cols = names + [model.out_label, UNRESOLVED]
    M = pd.DataFrame(np.nan, index=names, columns=cols)
    for a in names:
        rows = np.where((sub_arr == a) & model.sup_mask & np.isfinite(Ph).all(1))[0]
        if not len(rows):
            continue
        block = Ph[rows]
        for b in names:
            M.loc[a, b] = block[:, np.where(sub_arr == b)[0]].sum(1).mean()
        M.loc[a, model.out_label] = block[:, model.i_out].mean()
        M.loc[a, UNRESOLVED] = block[:, model.i_unres].mean()
    return M


def everything(model, counts, series, steps, horizon_days, sub, names):
    """All point quantities for one set of counts (used for fit and every bootstrap draw)."""
    res = {}
    for h, Ph in horizon_matrices(model, counts, series, steps, horizon_days).items():
        cm = cell_metrics(model, Ph)
        res[h] = {
            "cell": cm,
            "region": {k: np.nanmean(v[model.sup_mask]) for k, v in cm.items()},
            "conn": connectivity(model, Ph, sub, names),
        }
    if series == "markov":
        res["residence"] = residence(model, counts)
    return res


# ----------------------------------------------------------------------------- bootstrap
def bootstrap(model, series, steps, horizon_days, sub, names, B, seed):
    rng = np.random.default_rng(seed)
    nd = len(model.drifters)
    draws = []
    for b in range(B):
        w = rng.multinomial(nd, np.full(nd, 1 / nd)).astype(float)
        draws.append(everything(model, model.counts(w[model.seg_drifter]), series, steps,
                                horizon_days, sub, names))
        if (b + 1) % max(1, B // 10) == 0:
            print(f"  bootstrap {b + 1}/{B}", flush=True)
    return draws


def ci(stack, axis=0):
    with np.errstate(all="ignore"):
        return np.nanquantile(stack, .025, axis=axis), np.nanquantile(stack, .975, axis=axis)


# ----------------------------------------------------------------------------- seasonal
def seasonal(train, states, out_label, series, steps, horizon_days, min_drifters):
    if "start_time" not in train or train["start_time"].isna().all():
        return None
    t = train.assign(season=train["start_time"].dt.month.map(SEASONS))
    models = {s: Model(t.loc[t.season.eq(s)], states, out_label, min_drifters) for s in ["DJF", "MAM", "JJA", "SON"]}
    common = sorted(set.intersection(*[set(m.supported) for m in models.values()]))
    rows = []
    for s, m in models.items():
        row = {"season": s, "train_segments": len(m.train), "train_drifters": len(m.drifters),
               "supported_cells_this_season": len(m.supported), "common_supported_cells": len(common)}
        if common:
            mc = Model(m.train, states, out_label, min_drifters, supported=common)
            for h, Ph in horizon_matrices(mc, mc.counts(), series, steps, horizon_days).items():
                for k, v in cell_metrics(mc, Ph).items():
                    row[f"{k}_{h}d"] = np.nanmean(v[mc.sup_mask])
        rows.append(row)
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- plots
def _rings(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"][0]]
    return [poly[0] for poly in geom["coordinates"]]


def draw_map(path, title, values: pd.Series, geoms, supported, region, cmap="viridis", vmin=None, vmax=None,
             label="", annotate=True, fmt="{:.0%}"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MPoly
    from matplotlib.collections import PatchCollection

    fig, ax = plt.subplots(figsize=(11, 4.8))
    patches, vals, grey = [], [], []
    for sid, g in geoms.items():
        for ring in _rings(g):
            p = MPoly(np.asarray(ring), closed=True)
            if sid in supported and np.isfinite(values.get(sid, np.nan)):
                patches.append(p)
                vals.append(values[sid])
            else:
                grey.append(p)
    ax.add_collection(PatchCollection(grey, facecolor="#e6e6e6", edgecolor="white", hatch="//", lw=.3))
    pc = PatchCollection(patches, cmap=cmap, edgecolor="white", lw=.4)
    pc.set_array(np.asarray(vals))
    pc.set_clim(vmin if vmin is not None else np.nanmin(vals), vmax if vmax is not None else np.nanmax(vals))
    ax.add_collection(pc)
    fig.colorbar(pc, ax=ax, label=label, shrink=.85)
    if annotate:
        for sid in supported:
            v = values.get(sid, np.nan)
            if not np.isfinite(v):
                continue
            ring = np.asarray(_rings(geoms[sid])[0])
            ax.text(ring[:, 0].mean(), ring[:, 1].mean(), fmt.format(v), ha="center", va="center", fontsize=5.5)
    ax.set_xlim(region[0], region[1]); ax.set_ylim(region[2], region[3])
    ax.set_aspect("equal"); ax.set_xlabel("Longitude (°E)"); ax.set_ylabel("Latitude (°N)")
    ax.set_title(title + "\n(grey hatched = unsupported origin, not zero)", fontsize=10)
    fig.tight_layout(); fig.savefig(path, dpi=200); plt.close(fig)


def draw_conn(path, M: pd.DataFrame, lo: pd.DataFrame | None, hi: pd.DataFrame | None, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(1.3 * M.shape[1] + 2, 1.0 * M.shape[0] + 1.8))
    im = ax.imshow(M.to_numpy(float), cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(M.shape[1]), M.columns, rotation=30, ha="right")
    ax.set_yticks(range(M.shape[0]), M.index)
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            v = M.iat[i, j]
            if not np.isfinite(v):
                continue
            txt = f"{v:.0%}"
            if lo is not None:
                txt += f"\n[{lo.iat[i, j]:.0%}, {hi.iat[i, j]:.0%}]"
            ax.text(j, i, txt, ha="center", va="center", fontsize=7, color="white" if v > .55 else "black")
    ax.set_xlabel("Destination"); ax.set_ylabel("Origin subregion"); ax.set_title(title, fontsize=10)
    fig.colorbar(im, ax=ax, shrink=.8); fig.tight_layout(); fig.savefig(path, dpi=200); plt.close(fig)


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--series", choices=["direct", "markov"], required=True)
    ap.add_argument("--segments", required=True, help="model segments .csv.gz or .pkl")
    ap.add_argument("--states", required=True, help="water_states_<grid>.geojson from the same 06 run")
    ap.add_argument("--out", required=True)
    ap.add_argument("--out-label", default=None, help="OUT label in destination_state (auto-detected)")
    ap.add_argument("--horizon-days", type=int, default=7, help="direct series: lag of this file")
    ap.add_argument("--steps", type=int, nargs="+", default=[1, 2, 3, 4], help="markov: powers of P7")
    ap.add_argument("--min-drifters", type=int, default=20, help="same threshold as 06/07")
    ap.add_argument("--season-min-drifters", type=int, default=10)
    ap.add_argument("--bootstrap", type=int, default=300)
    ap.add_argument("--seed", type=int, default=20261111)
    ap.add_argument("--subregions", default=None, help="JSON file with subregion boxes")
    ap.add_argument("--region", type=float, nargs=4, default=[124, 148, 27, 36], metavar=("W", "E", "S", "N"))
    ap.add_argument("--no-plots", action="store_true")
    a = ap.parse_args()

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    seg = load_segments(a.segments)
    states_df, geoms = load_states(a.states)
    states = states_df["state_id"].tolist()
    out_label = detect_out_label(seg["destination_state"], a.out_label)
    boxes = json.loads(Path(a.subregions).read_text()) if a.subregions else DEFAULT_SUBREGIONS
    sub = assign_subregions(states_df, boxes)
    names = [b["name"] for b in boxes] + ([OTHER_SUBREGION] if (sub == OTHER_SUBREGION).any() else [])

    train = seg.loc[seg["split"].eq("train")].copy()
    model = Model(train, states, out_label, a.min_drifters)
    print(f"[1/5] {a.series}: {len(model.train)} train segments, {len(model.drifters)} drifters, "
          f"{len(model.supported)}/{len(states)} supported origins (>= {a.min_drifters} drifters); "
          f"OUT label = {out_label}; dropped {model.dropped} rows (unassigned/unknown labels)", flush=True)

    print("[2/5] point estimates", flush=True)
    fit = everything(model, model.counts(), a.series, a.steps, a.horizon_days, sub, names)
    horizons = [h for h in fit if h != "residence"]

    print(f"[3/5] whole-drifter bootstrap, B = {a.bootstrap}", flush=True)
    draws = bootstrap(model, a.series, a.steps, a.horizon_days, sub, names, a.bootstrap, a.seed) if a.bootstrap else []

    print("[4/5] writing tables", flush=True)
    cell = states_df[["state_id", "cell_id", "representative_lon", "representative_lat"]].copy()
    cell["subregion"] = sub.reindex(states).to_numpy()
    cell["supported"] = model.sup_mask
    cell["train_drifters"] = model.train.groupby("origin_state")["id"].nunique().reindex(states).fillna(0).astype(int).to_numpy()
    region_rows = []
    for h in horizons:
        for k, v in fit[h]["cell"].items():
            cell[f"{k}_{h}d"] = v
            row = {"horizon_days": h, "metric": k, "estimate": fit[h]["region"][k]}
            if draws:
                lo, hi = ci(np.vstack([d[h]["cell"][k] for d in draws]))
                cell[f"{k}_{h}d_lo"], cell[f"{k}_{h}d_hi"] = lo, hi
                row["ci_lo"], row["ci_hi"] = ci(np.array([d[h]["region"][k] for d in draws]))
            region_rows.append(row)
        M = fit[h]["conn"]
        M.to_csv(out / f"connectivity_{h}d.csv", index_label="origin_subregion")
        lo = hi = None
        if draws:
            stack = np.stack([d[h]["conn"].to_numpy(float) for d in draws])
            l, u = ci(stack)
            lo, hi = pd.DataFrame(l, index=M.index, columns=M.columns), pd.DataFrame(u, index=M.index, columns=M.columns)
            lo.to_csv(out / f"connectivity_{h}d_ci_lo.csv", index_label="origin_subregion")
            hi.to_csv(out / f"connectivity_{h}d_ci_hi.csv", index_label="origin_subregion")
        fit[h]["conn_ci"] = (lo, hi)
    if "residence" in fit:
        for k, v in fit["residence"].items():
            cell[k] = v
            row = {"horizon_days": "absorbing", "metric": k, "estimate": np.nanmean(v[model.sup_mask])}
            if draws:
                stack = np.vstack([d["residence"][k] for d in draws])
                cell[f"{k}_lo"], cell[f"{k}_hi"] = ci(stack)
                row["ci_lo"], row["ci_hi"] = ci(np.nanmean(stack[:, model.sup_mask], axis=1))
            region_rows.append(row)
    cell.to_csv(out / "cell_metrics.csv", index=False)
    region = pd.DataFrame(region_rows)
    region.to_csv(out / "region_summary.csv", index=False)
    sub.rename("subregion").to_csv(out / "subregion_assignment.csv", index_label="state_id")

    seas = seasonal(train, states, out_label, a.series, a.steps, a.horizon_days, a.season_min_drifters)
    if seas is not None:
        seas.to_csv(out / "seasonal_summary.csv", index=False)

    if not a.no_plots:
        print("[5/5] plots", flush=True)
        mp = out / "maps"; mp.mkdir(exist_ok=True)
        supported = set(model.supported)
        for h in horizons:
            s = pd.Series(fit[h]["cell"]["export_OUT"], index=states)
            draw_map(mp / f"export_{h}d.png", f"{a.series}: P({out_label}) at {h} d", s, geoms, supported,
                     a.region, cmap="Reds", vmin=0, vmax=1, label="probability")
            s = pd.Series(fit[h]["cell"]["retained_in_region"], index=states)
            draw_map(mp / f"retention_{h}d.png", f"{a.series}: P(in a water cell of R) at {h} d", s, geoms,
                     supported, a.region, cmap="Blues", vmin=0, vmax=1, label="probability")
            if draws:
                w = cell[f"export_OUT_{h}d_hi"] - cell[f"export_OUT_{h}d_lo"]
                draw_map(mp / f"export_{h}d_ci_width.png", f"{a.series}: 95% CI width of export at {h} d",
                         pd.Series(w.to_numpy(), index=states), geoms, supported, a.region, cmap="magma_r",
                         vmin=0, label="CI width")
            lo, hi = fit[h]["conn_ci"]
            draw_conn(out / f"connectivity_{h}d.png", fit[h]["conn"], lo, hi,
                      f"{a.series}: subregion connectivity at {h} d (uniform over supported origins)")
        if "residence" in fit:
            s = pd.Series(fit["residence"]["residence_days"], index=states)
            draw_map(mp / "residence_days.png", "markov: expected days before first exit / unresolved",
                     s, geoms, supported, a.region, cmap="viridis", vmin=0, label="days", fmt="{:.0f}")

    # ---- summary.md
    L = [f"# Transport & uncertainty — {a.series} series", "",
         f"- Segments: `{a.segments}`", f"- OUT label: `{out_label}`; UNRESOLVED kept separate, no renormalisation",
         f"- Training: {len(model.train)} segments from {len(model.drifters)} drifters; "
         f"{len(model.supported)}/{len(states)} origin states supported (>= {a.min_drifters} drifters)",
         f"- Bootstrap: {a.bootstrap} whole-drifter resamples (training drifters), 95% percentile intervals",
         "- Region averages are uniform over supported origin cells.", "",
         "## Region summary", "", "| horizon | metric | estimate | 95% CI |", "|---|---|---|---|"]
    for r in region.itertuples():
        c = f"[{r.ci_lo:.3f}, {r.ci_hi:.3f}]" if draws else "—"
        L.append(f"| {r.horizon_days} | {r.metric} | {r.estimate:.3f} | {c} |")
    for h in horizons:
        L += ["", f"## Connectivity at {h} days", "", fit[h]["conn"].round(3).to_markdown()]
    if seas is not None:
        L += ["", f"## Seasonal (common supported set, >= {a.season_min_drifters} drifters/season)", "",
              seas.round(3).to_markdown(index=False)]
    if a.series == "markov":
        what = ("OUT is first exit (no re-entry)" if out_label == "OUT" else
                f"{out_label} (outside R at a 7-day step) is treated as absorbing, so later re-entry is not modelled")
        L += ["", f"Note: multi-step results assume Markov + time homogeneity. {what}; "
              "residence days are a lower bound because UNRESOLVED also stops the clock."]
    else:
        L += ["", "Note: OUT is the endpoint location only; drifters that leave and return count as inside."]
    (out / "summary.md").write_text("\n".join(L), encoding="utf-8")
    print("Done ->", out, flush=True)


if __name__ == "__main__":
    main()
