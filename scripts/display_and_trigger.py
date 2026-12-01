#!/usr/bin/env python3
"""Step 4: Display nowcast data summary to Slack with easy cancellation info for analysis job."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from slack_notify import send_slack_message


def main() -> int:
    parser = argparse.ArgumentParser(description="Post data summary to Slack with scancel instructions.")
    parser.add_argument("--run-dir", required=True, help="Workflow run directory")
    parser.add_argument("--run-id", default=os.environ.get("RUN_ID", "local-run"))
    parser.add_argument(
        "--next-job-id",
        default=os.environ.get("NEXT_ANALYSIS_JOB_ID", "<ANALYSIS_JOB_ID>"),
        help="Slurm job ID of the dependent secondary analysis job",
    )
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    summary = json.loads((run_dir / "nowcast_summary.json").read_text(encoding="utf-8"))

    lines = []
    for r in summary["results"]:
        h0 = r["predictions"][0]
        h1 = r["predictions"][1]
        flag = " [FALLBACK]" if r.get("fallback_to_data_as_is") else ""
        lines.append(
            f"• `{r['target']}`{flag}: nowcast={h0['point']} ({h0['date']}), "
            f"+1wk={h1['point']} [{h1['lower_95']}, {h1['upper_95']}]"
        )

    table_text = "\n".join(lines)
    send_slack_message(
        text=(
            f":bar_chart: *[{args.run_id}] Nowcast Data Summary*\n"
            f"{table_text}\n\n"
            f"Dependent secondary analysis job queued: `{args.next_job_id}`\n"
            f":octagonal_sign: *To cancel before/during analysis*, run:\n"
            f"```scancel {args.next_job_id}```"
        ),
        level="info",
        run_dir=str(run_dir),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
