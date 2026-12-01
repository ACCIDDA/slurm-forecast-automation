#!/usr/bin/env bash
#SBATCH --job-name=forecast-analysis
#SBATCH --time=00:20:00
#SBATCH --cpus-per-task=2
#SBATCH --mem=2G
#SBATCH --output=logs/%x_%j.out
set -euo pipefail

REPO_ROOT="${REPO_ROOT:-$(pwd)}"
if [[ -f "${REPO_ROOT}/config/workflow.env" ]]; then
  set -a; source "${REPO_ROOT}/config/workflow.env"; set +a
fi

python3 "${REPO_ROOT}/scripts/run_analysis.py" \
  --run-dir "${RUN_DIR}" \
  --run-id "${RUN_ID}"
