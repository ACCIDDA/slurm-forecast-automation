#!/usr/bin/env python3
"""Step 3: Aggregate nowcast array outputs, commit to reference GitHub, and alert Slack."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from slack_notify import send_slack_message


def _commit_to_github(summary_path: Path, run_id: str, run_dir: Path) -> str:
    repo_dir = os.environ.get("GITHUB_REPO_DIR", "").strip()
    dry_run = os.environ.get("DRY_RUN", "0") == "1"

    if dry_run or not repo_dir:
        record = run_dir / "git_commit_dryrun.txt"
        record.write_text(
            f"DRY-RUN git commit for run_id={run_id}\n"
            f"Timestamp: {datetime.now(timezone.utc).isoformat()}\n"
            f"Payload: {summary_path}\n"
            f"Message: Automated nowcast update ({run_id})\n",
            encoding="utf-8",
        )
        return f"dryrun-{run_id[:8]}"

    repo = Path(repo_dir)
    dest_dir = repo / "nowcasts"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_file = dest_dir / f"nowcast_summary_{run_id}.json"
    shutil.copy2(summary_path, dest_file)

    branch = os.environ.get("GITHUB_BRANCH", "main")
    remote = os.environ.get("GITHUB_REMOTE", "origin")

    subprocess.run(["git", "-C", str(repo), "add", str(dest_file)], check=True)
    diff = subprocess.run(["git", "-C", str(repo), "diff", "--cached", "--quiet"])
    if diff.returncode != 0:
        subprocess.run(
            ["git", "-C", str(repo), "commit", "-m", f"Automated nowcast update ({run_id})"],
            check=True,
        )
        subprocess.run(["git", "-C", str(repo), "push", remote, branch], check=True)

    rev = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "--short", "HEAD"], text=True
    ).strip()
    return rev


def main() -> int:
    parser = argparse.ArgumentParser(description="Aggregate nowcast outputs and commit to GitHub.")
    parser.add_argument("--run-dir", required=True, help="Workflow run directory")
    parser.add_argument("--run-id", default=os.environ.get("RUN_ID", "local-run"))
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    nowcast_files = sorted((run_dir / "nowcasts").glob("nowcast_*.json"))
    if not nowcast_files:
        raise FileNotFoundError(f"No nowcast_*.json files found in {run_dir / 'nowcasts'}")

    results = [json.loads(p.read_text(encoding="utf-8")) for p in nowcast_files]
    fallback_targets = [r["target"] for r in results if r.get("fallback_to_data_as_is")]

    summary = {
        "run_id": args.run_id,
        "aggregated_at": datetime.now(timezone.utc).isoformat(),
        "total_targets": len(results),
        "fallback_count": len(fallback_targets),
        "fallback_targets": fallback_targets,
        "results": results,
    }
    summary_path = run_dir / "nowcast_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    commit_ref = _commit_to_github(summary_path, args.run_id, run_dir)

    fallback_note = (
        f"Fallbacks-to-data-as-is: *{len(fallback_targets)}/{len(results)}* "
        f"(`{', '.join(fallback_targets) if fallback_targets else 'none'}`)"
    )
    send_slack_message(
        text=(
            f":rocket: *[{args.run_id}] Nowcast array complete & committed*\n"
            f"Commit: `{commit_ref}` | Targets processed: *{len(results)}*\n"
            f"{fallback_note}"
        ),
        level="success",
        run_dir=str(run_dir),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
