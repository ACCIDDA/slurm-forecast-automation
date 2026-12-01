#!/usr/bin/env bash
#SBATCH --job-name=forecast-poll
#SBATCH --time=00:15:00
#SBATCH --cpus-per-task=1
#SBATCH --mem=1G
#SBATCH --output=logs/%x_%j.out
set -euo pipefail

REPO_ROOT="${REPO_ROOT:-$(pwd)}"
if [[ -f "${REPO_ROOT}/config/workflow.env" ]]; then
  set -a; source "${REPO_ROOT}/config/workflow.env"; set +a
fi

python3 "${REPO_ROOT}/scripts/poll_and_fetch.py" \
  --run-dir "${RUN_DIR}" \
  --run-id "${RUN_ID}"
