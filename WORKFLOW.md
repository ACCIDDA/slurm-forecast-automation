# Slurm Forecast Automation — Workflow & Placeholder Guide

This directory implements a runnable **helloworld** skeleton for the workflow outlined in [README.md](README.md).

## Workflow DAG

1. **Schedule Trigger** (`slurm/scrontab.example` or `slurm/orchestrate.sh --schedule-next`)
2. **Poll & Fetch** (`slurm/01_poll_fetch.sbatch` → `scripts/poll_and_fetch.py`)
   - Polls `DATA_SOURCE_URL` with `POLL_MAX_ATTEMPTS` retries.
   - Alerts Slack on success, or alerts Slack with failure details + *"Human intervention required"* on exhaustion.
3. **Nowcasting Array** (`slurm/02_nowcast_array.sbatch` → `scripts/run_nowcast.py`)
   - Runs `--array=0-4` in parallel (`afterok` on step 2), simulating occasional fallbacks-to-data-as-is.
4. **Aggregate & Commit** (`slurm/03_aggregate_commit.sbatch` → `scripts/aggregate_and_commit.py`)
   - Aggregates array outputs, commits/pushes to `GITHUB_REPO_DIR` (or writes a dry-run commit record), and alerts Slack with the fallback count.
5. **Display & Trigger Analysis** (`slurm/04_display_trigger.sbatch` → `scripts/display_and_trigger.py`)
   - Submits `slurm/05_secondary_analysis.sbatch`, posts a data summary to Slack, and includes the exact `scancel <job_id>` command to cancel the analysis job if needed.
6. **Secondary Analysis & Validation Figure** (`slurm/05_secondary_analysis.sbatch` → `scripts/run_analysis.py` + `scripts/generate_validation_figure.R`)
   - Generates `validation_figure.png` via R / `ggplot2` and posts it to Slack with a reminder of the manual submit command (`sbatch slurm/06_manual_submit.sbatch`).
7. **Failure Handler** (`slurm/on_failure.sbatch`)
   - Wired via `--dependency=afternotok:<job_id>` on every stage to alert Slack if any Slurm job fails.
8. **Manual Submit** (`slurm/06_manual_submit.sbatch` → `scripts/manual_submit.sh`)
   - Triggered manually after a human reviews the validation figure.

## Local Verification (No Slurm Required)

```bash
./scripts/verify_workflow_local.sh
```

This runs all stages in `DRY_RUN=1` mode, prints the Slack notifications, and writes the generated `validation_figure.png` under `runs/<RUN_ID>/`.

To also test retry/failure behavior locally:
```bash
SIMULATE_POLL_FAILURES=1 POLL_RETRY_DELAY_SEC=1 ./scripts/verify_workflow_local.sh   # fails once, then succeeds
SIMULATE_POLL_FAILURES=99 POLL_RETRY_DELAY_SEC=1 ./scripts/verify_workflow_local.sh  # exhausts retries & alerts human intervention
```

## Periodic Cycles on Slurm

- **Option A (`scrontab`, Slurm 20.11+):** Edit paths in `slurm/scrontab.example` and install with `scrontab slurm/scrontab.example`.
- **Option B (Self-resubmitting `sbatch`):** Run `./slurm/orchestrate.sh --schedule-next`, which submits the current cycle and queues the next trigger via `sbatch --begin=${RESUBMIT_INTERVAL}`.
