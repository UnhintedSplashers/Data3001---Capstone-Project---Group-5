r"""Run the endpoint-based DATA3001 analysis pipeline without overwriting old work.

Example (PowerShell):
python run_endpoint_analysis.py `
  --data-dir "outputs\kuroshio_124_148_27_36(degree 1)" `
  --land "assets\kuroshio_land_10m.geojson" `
  --split-file "drifter_split.csv" `
  --first-exit-segments "first_exit_check_...\first_exit_segments.pkl" `
  --output-dir "endpoint_rerun"

Stages 05–09 are run.  Add --multihorizon to also run the 7/14/28-day
feasibility extension (stage 10), which scans the full-track cache again.
"""
from pathlib import Path
import argparse
import subprocess
import sys


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir", required=True, type=Path)
    p.add_argument("--land", required=True, type=Path)
    p.add_argument("--split-file", required=True, type=Path)
    p.add_argument("--first-exit-segments", type=Path,
                   help="Optional old first_exit_segments.pkl for direct definition comparison")
    p.add_argument("--output-dir", required=True, type=Path)
    p.add_argument("--bootstrap", type=int, default=1000)
    p.add_argument("--multihorizon", action="store_true")
    a = p.parse_args()

    code = Path(__file__).resolve().parent
    root = a.output_dir.expanduser().resolve()
    if root.exists() and any(root.iterdir()):
        raise SystemExit("Choose a new empty --output-dir.")
    root.mkdir(parents=True, exist_ok=True)

    data_dir = a.data_dir.expanduser().resolve()
    land = a.land.expanduser().resolve()
    split = a.split_file.expanduser().resolve()
    first_exit = a.first_exit_segments.expanduser().resolve() if a.first_exit_segments else None
    for path in [data_dir / "full_tracks_clean.pkl", data_dir / "source_metadata.json", land, split]:
        if not path.exists():
            raise SystemExit(f"Missing required input: {path}")

    def run(script, *args):
        command = [sys.executable, str(code / script), *map(str, args)]
        print("\n>", " ".join(command), flush=True)
        subprocess.run(command, check=True)

    d05 = root / "05_endpoint"
    d06 = root / "06_endpoint_coast"
    d07 = root / "07_endpoint_model"
    d08 = root / "08_endpoint_figures"
    d09 = root / "09_first_exit_vs_endpoint"
    d10 = root / "10_multihorizon"
    d11 = root / "poster_endpoint_update.md"

    run("05_seven_day_endpoint_diagnostics.py",
        "--data-dir", data_dir, "--output-dir", d05)
    run("06_endpoint_training_coast_check.py",
        "--segments", d05, "--land", land, "--split-file", split,
        "--output-dir", d06)
    run("07_endpoint_fit_and_validate.py",
        "--model-dir", d06, "--split-file", split, "--output-dir", d07,
        "--bootstrap", a.bootstrap)
    run("08_endpoint_make_poster_figures.py",
        "--model-dir", d06, "--results-dir", d07,
        "--land", land, "--output-dir", d08)

    comparison_args = []
    if first_exit:
        if not first_exit.exists():
            raise SystemExit(f"Old first-exit segment file not found: {first_exit}")
        run("09_compare_first_exit_endpoint.py",
            "--endpoint-segments", d05, "--first-exit-segments", first_exit,
            "--output-dir", d09, "--bootstrap", a.bootstrap)
        comparison_args = ["--comparison-summary", d09 / "first_exit_vs_endpoint_summary.json"]
    else:
        print("\nNo --first-exit-segments supplied; stage 09 comparison was skipped.")

    run("11_build_poster_update_notes.py",
        "--endpoint-summary", d05 / "endpoint_summary.json",
        "--coast-summary", d06 / "endpoint_training_coast_summary.json",
        "--model-summary", d07 / "endpoint_model_summary.json",
        "--figures-dir", d08,
        *comparison_args,
        "--output", d11)

    if a.multihorizon:
        run("10_multihorizon_endpoint_support.py",
            "--data-dir", data_dir, "--output-dir", d10)

    print("\nEndpoint pipeline complete.")
    print("Primary poster/model outputs:", d07, "and", d08)
    print("Poster handoff note:", d11)
    print("Test-set scoring remains intentionally untouched.")


if __name__ == "__main__":
    main()
