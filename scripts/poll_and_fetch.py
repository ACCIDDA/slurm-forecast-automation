#!/usr/bin/env python3
"""Step 1: Poll reference data source with retries and fetch data.

In DRY_RUN mode (or when DATA_SOURCE_URL points to example.org), generates
realistic helloworld reference time-series data for downstream steps.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from slack_notify import send_slack_message


def _generate_helloworld_reference_data(targets: list[str], run_id: str) -> dict:
    """Create synthetic weekly/daily reference observations for each target."""
    now = datetime.now(timezone.utc).date()
    dates = [(now - timedelta(days=7 * i)).isoformat() for i in range(11, -1, -1)]
    series = {}
    for idx, target in enumerate(targets):
        base = 100.0 + idx * 35.0
        values = []
        for t, d in enumerate(dates):
            seasonal = 18.0 * math.sin(t / 2.2 + idx)
            trend = 1.8 * t
            noise = random.Random(f"{run_id}-{target}-{t}").uniform(-4.0, 4.0)
            values.append({"date": d, "observed": round(base + trend + seasonal + noise, 2)})
        series[target] = values

    return {
        "run_id": run_id,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": os.environ.get("DATA_SOURCE_URL", "placeholder://reference-data"),
        "targets": targets,
        "series": series,
    }


def _fetch_once(url: str, attempt: int, sim_failures: int, targets: list[str], run_id: str) -> dict:
    if attempt <= sim_failures:
        raise RuntimeError(f"Simulated upstream 503 Service Unavailable (attempt {attempt})")

    dry_run = os.environ.get("DRY_RUN", "0") == "1"
    if dry_run or "example.org" in url:
        return _generate_helloworld_reference_data(targets, run_id)

    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=20) as resp:
        if resp.status != 200:
            raise RuntimeError(f"Unexpected HTTP status {resp.status} from {url}")
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Poll and fetch reference forecast data.")
    parser.add_argument("--run-dir", required=True, help="Output directory for this workflow run")
    parser.add_argument("--run-id", default=os.environ.get("RUN_ID", "local-run"))
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    url = os.environ.get("DATA_SOURCE_URL", "https://example.org/reference-data/latest.json")
    max_attempts = int(os.environ.get("POLL_MAX_ATTEMPTS", "3"))
    retry_delay = int(os.environ.get("POLL_RETRY_DELAY_SEC", "5"))
    sim_failures = int(os.environ.get("SIMULATE_POLL_FAILURES", "0"))
    targets = [
        t.strip()
        for t in os.environ.get("NOWCAST_TARGETS", "US-01,US-02,US-03,US-04,US-05").split(",")
        if t.strip()
    ]

    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            print(f"[poll_and_fetch] Attempt {attempt}/{max_attempts}: polling {url}")
            data = _fetch_once(url, attempt, sim_failures, targets, args.run_id)
            out_path = run_dir / "reference_data.json"
            out_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

            send_slack_message(
                text=(
                    f":white_check_mark: *[{args.run_id}] Reference data fetched* "
                    f"(attempt {attempt}/{max_attempts}).\n"
                    f"Targets: `{', '.join(targets)}` | Saved to `{out_path}`.\n"
                    f"Triggering nowcasting array job next."
                ),
                level="success",
                run_dir=str(run_dir),
            )
            return 0
        except Exception as exc:
            last_error = str(exc)
            print(f"[poll_and_fetch] Attempt {attempt} failed: {last_error}", file=sys.stderr)
            if attempt < max_attempts:
                print(f"[poll_and_fetch] Waiting {retry_delay}s before retry...")
                time.sleep(retry_delay)

    send_slack_message(
        text=(
            f":rotating_light: *[{args.run_id}] Reference data poll FAILED* "
            f"after {max_attempts} attempts.\n"
            f"Source: `{url}`\n"
            f"Last error: `{last_error}`\n"
            f"*Human intervention required:* verify upstream data availability and "
            f"re-run `sbatch slurm/orchestrate.sh` (or `./slurm/orchestrate.sh`)."
        ),
        level="error",
        run_dir=str(run_dir),
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
