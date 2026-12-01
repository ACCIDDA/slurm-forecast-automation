#!/usr/bin/env bash
#SBATCH --job-name=forecast-commit
#SBATCH --time=00:10:00
#SBATCH --cpus-per-task=1
#SBATCH --mem=1G
#SBATCH --output=logs/%x_%j.out
set -euo pipefail

REPO_ROOT="${REPO_ROOT:-$(pwd)}"
if [[ -f "${REPO_ROOT}/config/workflow.env" ]]; then
  set -a; source "${REPO_ROOT}/config/workflow.env"; set +a
fi

python3 "${REPO_ROOT}/scripts/aggregate_and_commit.py" \
  --run-dir "${RUN_DIR}" \
  --run-id "${RUN_ID}"
