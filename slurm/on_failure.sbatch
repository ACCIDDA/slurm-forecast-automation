#!/usr/bin/env bash
#SBATCH --job-name=forecast-failure-alert
#SBATCH --time=00:05:00
#SBATCH --cpus-per-task=1
#SBATCH --mem=512M
#SBATCH --output=logs/%x_%j.out
set -euo pipefail

REPO_ROOT="${REPO_ROOT:-$(pwd)}"
if [[ -f "${REPO_ROOT}/config/workflow.env" ]]; then
  set -a; source "${REPO_ROOT}/config/workflow.env"; set +a
fi

FAILED_STAGE="${FAILED_STAGE:-unknown}"
FAILED_JOB_ID="${FAILED_JOB_ID:-unknown}"

python3 "${REPO_ROOT}/scripts/slack_notify.py" \
  --run-dir "${RUN_DIR}" \
  --level "error" \
  --message ":x: *[${RUN_ID}] Slurm job failed* in stage \`${FAILED_STAGE}\` (Job ID: \`${FAILED_JOB_ID}\`). Check \`logs/\` for details."
