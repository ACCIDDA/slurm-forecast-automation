# slurm-forecast-automation

This project captures the following workflow for routine forecasting activity:

 - on set schedule on slurm, kick off the following workflow
 - poll a reference data source which updates on a schedule, but isn't always available
 - fetch if available, alert slack success
 - reattempt some amount, alert slack with failure details and indicating human intervention required
 - upon success: trigger nowcasting array job => commit to reference github
 - upon success: alert slack with validation information (e.g. number of fallbacks-to-data as-is)
 - after success, run a dependent job to display the data to slack and trigger the analysis dependent job
 - slack notice should provide necessary info to easily cancel
 - after success for secondary analysis, alert slack with some validation figures
 - if failure, provide alert of failure
 - if validation figure looks good, next step is manual action; validation figure notice should provide reminder about how to manually trigger "submit" action
 - verify plan for routine run creating periodic workflow cycles

---

## Step-by-Step HPC Testing Guide

See [WORKFLOW.md](WORKFLOW.md) for the architecture overview. Follow the steps below to test each stage on your Slurm HPC cluster.

### 0. Clone and Configure on the HPC

```bash
git clone https://github.com/ACCIDDA/slurm-forecast-automation.git
cd slurm-forecast-automation
cp config/workflow.env.example config/workflow.env
mkdir -p logs runs
```

Check Python 3 and R (`ggplot2` + `jsonlite`, used by `scripts/generate_validation_figure.R`):

```bash
python3 --version
Rscript -e "library(ggplot2); library(jsonlite); cat('R plotting OK\n')"
```

If R or those packages are not available in your default environment, load your HPC `R` module (e.g. `module load R`) or install `ggplot2` and `jsonlite`, and ensure `Rscript` is on `PATH` inside `slurm/05_secondary_analysis.sbatch`.

Edit `config/workflow.env` as needed:
- Set `SLURM_ACCOUNT` and `SLURM_PARTITION` if your cluster requires `#SBATCH --account` / `--partition` (or pass `-A <account> -p <partition>` to `sbatch`).
- Leave `DRY_RUN=1` for your initial Slurm test so Slack messages are printed to `logs/` and `runs/<RUN_ID>/slack_log.jsonl`. Once ready for live Slack alerts, set `DRY_RUN=0` and populate `SLACK_WEBHOOK_URL` (or `SLACK_BOT_TOKEN` + `SLACK_CHANNEL_ID` for PNG figure uploads).

### 1. Smoke-Test Locally on the Login Node (No Slurm)

```bash
./scripts/verify_workflow_local.sh
```

Verify that `runs/local-verify-*/validation_figure.png` and `slack_log.jsonl` are created and all 5 steps exit `0`.

### 2. Test Each Slurm Stage Step-by-Step

Set a shared `RUN_ID` and `RUN_DIR` in your shell so each manual `sbatch` step writes to the same run directory:

```bash
export REPO_ROOT="$(pwd)"
export RUN_ID="hpc-step-test-$(date -u +%Y%m%dT%H%M%SZ)"
export RUN_DIR="${REPO_ROOT}/runs/${RUN_ID}"
mkdir -p "${RUN_DIR}" logs
```

#### Step 2a: Poll & Fetch (`01_poll_fetch.sbatch`)

```bash
JOB1=$(sbatch --parsable --export=ALL,REPO_ROOT,RUN_ID,RUN_DIR slurm/01_poll_fetch.sbatch)
echo "Submitted JOB1=${JOB1}"
squeue -u "$USER"
```

Once `JOB1` finishes, inspect `logs/forecast-poll_${JOB1}.out` and verify `runs/${RUN_ID}/reference_data.json` exists.

*(Optional) Test retry exhaustion & failure alert:*

```bash
JOB_FAIL=$(sbatch --parsable \
  --export=ALL,REPO_ROOT,RUN_ID="${RUN_ID}-fail",RUN_DIR="${REPO_ROOT}/runs/${RUN_ID}-fail",SIMULATE_POLL_FAILURES=99,POLL_MAX_ATTEMPTS=2,POLL_RETRY_DELAY_SEC=1 \
  slurm/01_poll_fetch.sbatch)
sbatch --dependency="afternotok:${JOB_FAIL}" \
  --export=ALL,REPO_ROOT,RUN_ID="${RUN_ID}-fail",RUN_DIR="${REPO_ROOT}/runs/${RUN_ID}-fail",FAILED_STAGE=01_poll_fetch,FAILED_JOB_ID="${JOB_FAIL}" \
  slurm/on_failure.sbatch
```

Check `logs/forecast-poll_${JOB_FAIL}.out` and `logs/forecast-failure-alert_*.out` to confirm both the human-intervention poll alert and the Slurm `afternotok` failure alert fired.

#### Step 2b: Nowcast Array Job (`02_nowcast_array.sbatch`)

```bash
JOB2=$(sbatch --parsable --export=ALL,REPO_ROOT,RUN_ID,RUN_DIR slurm/02_nowcast_array.sbatch)
echo "Submitted array JOB2=${JOB2}"
squeue -u "$USER"
```

Once all 5 array tasks (`0-4`) finish, confirm `runs/${RUN_ID}/nowcasts/nowcast_US-01.json` through `nowcast_US-05.json` exist and check `logs/forecast-nowcast_${JOB2}_*.out`.

#### Step 2c: Aggregate & Commit (`03_aggregate_commit.sbatch`)

```bash
JOB3=$(sbatch --parsable --export=ALL,REPO_ROOT,RUN_ID,RUN_DIR slurm/03_aggregate_commit.sbatch)
echo "Submitted JOB3=${JOB3}"
```

Check `logs/forecast-commit_${JOB3}.out` for the fallback count Slack notice and confirm `runs/${RUN_ID}/nowcast_summary.json` (and `git_commit_dryrun.txt` when `DRY_RUN=1`) was created.

#### Step 2d: Display Summary & Trigger Secondary Analysis (`04_display_trigger.sbatch`)

```bash
JOB4=$(sbatch --parsable --export=ALL,REPO_ROOT,RUN_ID,RUN_DIR slurm/04_display_trigger.sbatch)
echo "Submitted JOB4=${JOB4}"
```

`04_display_trigger.sbatch` submits `05_secondary_analysis.sbatch` and posts the summary + `scancel <ANALYSIS_JOB_ID>` instructions in `logs/forecast-display_${JOB4}.out` (and Slack).

*(Optional) Test cancellation:* If you want to verify cancellation, add `#SBATCH --begin=now+2minutes` (or pass `--begin=now+2minutes` inside `04_display_trigger.sbatch`) and run the `scancel <ANALYSIS_JOB_ID>` command shown in the Slack notice.

#### Step 2e: Secondary Analysis & Validation Figure (`05_secondary_analysis.sbatch`)

Wait for the `forecast-analysis` job triggered by Step 2d to complete, then inspect:
- `logs/forecast-analysis_*.out` (should show the Slack notice with the `validation_figure.png` attachment and the manual submit reminder)
- `runs/${RUN_ID}/analysis_report.json`
- `runs/${RUN_ID}/validation_figure.png`

#### Step 2f: Manual Submit Action (`06_manual_submit.sbatch`)

Run the command printed in the Step 2e Slack notice:

```bash
sbatch --export=ALL,REPO_ROOT,RUN_ID,RUN_DIR slurm/06_manual_submit.sbatch
```

Verify `runs/${RUN_ID}/MANUAL_SUBMITTED.txt` is created and the completion Slack notice appears in `logs/forecast-manual-submit_*.out`.

### 3. Test the Full Automated DAG & Periodic Schedule

Once individual stages pass, run the full chained DAG with one command:

```bash
./slurm/orchestrate.sh
```

Monitor the dependency chain with `squeue -u "$USER"`.

To enable periodic cycles on the cluster:
- **Option A (`scrontab`, Slurm 20.11+):** Update the paths in `slurm/scrontab.example` and install with `scrontab slurm/scrontab.example` (verify with `scrontab -l`).
- **Option B (Self-resubmitting `sbatch`):** Run `./slurm/orchestrate.sh --schedule-next` to queue the next cycle via `sbatch --begin=${RESUBMIT_INTERVAL}` (cancel anytime with `scancel`).
