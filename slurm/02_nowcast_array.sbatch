#!/usr/bin/env bash
#SBATCH --job-name=forecast-nowcast
#SBATCH --array=0-4
#SBATCH --time=00:20:00
#SBATCH --cpus-per-task=2
#SBATCH --mem=2G
#SBATCH --output=logs/%x_%A_%a.out
set -euo pipefail

REPO_ROOT="${REPO_ROOT:-$(pwd)}"
if [[ -f "${REPO_ROOT}/config/workflow.env" ]]; then
  set -a; source "${REPO_ROOT}/config/workflow.env"; set +a
fi

python3 "${REPO_ROOT}/scripts/run_nowcast.py" \
  --run-dir "${RUN_DIR}" \
  --task-index "${SLURM_ARRAY_TASK_ID}"
