#!/usr/bin/env python3
"""Step 2: Helloworld nowcasting placeholder for a single Slurm array task.

Reads reference_data.json, runs a simple placeholder nowcast/forecast for one target,
and occasionally simulates a fallback-to-data-as-is so downstream validation alerts
have realistic metadata to report.
"""

from __future__ import annotations

import argparse
import json
import os
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Run helloworld nowcast for one array task.")
    parser.add_argument("--run-dir", required=True, help="Workflow run directory")
    parser.add_argument(
        "--task-index",
        type=int,
        default=int(os.environ.get("SLURM_ARRAY_TASK_ID", "0")),
        help="Slurm array task index (0-based)",
    )
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    ref_data = json.loads((run_dir / "reference_data.json").read_text(encoding="utf-8"))
    targets: list[str] = ref_data["targets"]

    if args.task_index < 0 or args.task_index >= len(targets):
        raise IndexError(
            f"Task index {args.task_index} out of range for {len(targets)} targets: {targets}"
        )

    target = targets[args.task_index]
    history = ref_data["series"][target]
    last_point = history[-1]
    prev_point = history[-2]

    fallback_rate = float(os.environ.get("SIMULATE_FALLBACK_RATE", "0.2"))
    rng = random.Random(f"{ref_data['run_id']}-{target}-nowcast")
    used_fallback = rng.random() < fallback_rate

    # Helloworld nowcast + 2-step horizon forecast
    last_val = float(last_point["observed"])
    slope = 0.0 if used_fallback else (last_val - float(prev_point["observed"])) * 0.5
    last_date = datetime.fromisoformat(last_point["date"]).date()

    predictions = []
    for horizon in (0, 1, 2):  # 0 = nowcast, 1..2 = short-term forecast
        pred_date = (last_date + timedelta(days=7 * horizon)).isoformat()
        point_est = round(last_val + slope * (horizon + 0.5), 2)
        spread = round(6.0 + 3.5 * horizon, 2)
        predictions.append(
            {
                "horizon_weeks": horizon,
                "date": pred_date,
                "point": point_est,
                "lower_95": round(point_est - spread, 2),
                "upper_95": round(point_est + spread, 2),
            }
        )

    out_dir = run_dir / "nowcasts"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"nowcast_{target}.json"
    result = {
        "run_id": ref_data["run_id"],
        "target": target,
        "task_index": args.task_index,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "fallback_to_data_as_is": used_fallback,
        "fallback_reason": "Simulated sparse recent reporting" if used_fallback else None,
        "predictions": predictions,
    }
    out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        f"[run_nowcast] Target={target} (task {args.task_index}) "
        f"fallback={used_fallback} -> {out_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
