#!/usr/bin/env python3
"""Step 5: Secondary analysis placeholder + validation figure generation + Slack alert."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from slack_notify import send_slack_message


def main() -> int:
    parser = argparse.ArgumentParser(description="Run secondary analysis and generate validation figure.")
    parser.add_argument("--run-dir", required=True, help="Workflow run directory")
    parser.add_argument("--run-id", default=os.environ.get("RUN_ID", "local-run"))
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    summary = json.loads((run_dir / "nowcast_summary.json").read_text(encoding="utf-8"))
    ref_data = json.loads((run_dir / "reference_data.json").read_text(encoding="utf-8"))

    # Helloworld secondary analysis metrics
    target_metrics = {}
    for r in summary["results"]:
        target = r["target"]
        obs_vals = [pt["observed"] for pt in ref_data["series"][target]]
        nowcast_pt = r["predictions"][0]["point"]
        last_obs = obs_vals[-1]
        abs_diff = round(abs(nowcast_pt - last_obs), 2)
        target_metrics[target] = {
            "last_observed": last_obs,
            "nowcast_point": nowcast_pt,
            "abs_diff_vs_last_obs": abs_diff,
            "fallback": bool(r.get("fallback_to_data_as_is")),
        }

    report = {
        "run_id": args.run_id,
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "total_targets": summary["total_targets"],
        "fallback_count": summary["fallback_count"],
        "metrics": target_metrics,
    }
    report_path = run_dir / "analysis_report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    fig_path = run_dir / "validation_figure.png"
    gen_script = Path(__file__).resolve().parent / "generate_validation_figure.py"
    subprocess.run(
        [sys.executable, str(gen_script), "--run-dir", str(run_dir), "--output", str(fig_path)],
        check=True,
    )

    send_slack_message(
        text=(
            f":mag: *[{args.run_id}] Secondary analysis complete — Validation figure ready*\n"
            f"Targets: *{summary['total_targets']}* | Fallbacks: *{summary['fallback_count']}*\n"
            f"Figure: `{fig_path}`\n\n"
            f":point_right: *Next step (manual action):* If the validation figure looks good, "
            f"manually trigger the submit action:\n"
            f"```sbatch slurm/06_manual_submit.sbatch --export=ALL,RUN_ID={args.run_id},RUN_DIR={run_dir}```\n"
            f"(or locally: `./scripts/manual_submit.sh {args.run_id} {run_dir}`)"
        ),
        level="success",
        image_path=str(fig_path),
        run_dir=str(run_dir),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
