#!/usr/bin/env bash
#SBATCH --job-name=forecast-display
#SBATCH --time=00:05:00
#SBATCH --cpus-per-task=1
#SBATCH --mem=1G
#SBATCH --output=logs/%x_%j.out
set -euo pipefail

REPO_ROOT="${REPO_ROOT:-$(pwd)}"
if [[ -f "${REPO_ROOT}/config/workflow.env" ]]; then
  set -a; source "${REPO_ROOT}/config/workflow.env"; set +a
fi

# Submit dependent secondary analysis job (with a brief grace window if desired, e.g. --begin=now+5minutes)
ANALYSIS_JOB_ID=$(sbatch --parsable \
  --export=ALL,REPO_ROOT="${REPO_ROOT}",RUN_ID="${RUN_ID}",RUN_DIR="${RUN_DIR}" \
  "${REPO_ROOT}/slurm/05_secondary_analysis.sbatch")

# Attach failure handler for the secondary analysis job
sbatch --parsable \
  --dependency="afternotok:${ANALYSIS_JOB_ID}" \
  --export=ALL,REPO_ROOT="${REPO_ROOT}",RUN_ID="${RUN_ID}",RUN_DIR="${RUN_DIR}",FAILED_STAGE="05_secondary_analysis",FAILED_JOB_ID="${ANALYSIS_JOB_ID}" \
  "${REPO_ROOT}/slurm/on_failure.sbatch" >/dev/null

python3 "${REPO_ROOT}/scripts/display_and_trigger.py" \
  --run-dir "${RUN_DIR}" \
  --run-id "${RUN_ID}" \
  --next-job-id "${ANALYSIS_JOB_ID}"
