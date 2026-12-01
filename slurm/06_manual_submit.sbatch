#!/usr/bin/env bash
#SBATCH --job-name=forecast-manual-submit
#SBATCH --time=00:10:00
#SBATCH --cpus-per-task=1
#SBATCH --mem=1G
#SBATCH --output=logs/%x_%j.out
set -euo pipefail

REPO_ROOT="${REPO_ROOT:-$(pwd)}"
if [[ -f "${REPO_ROOT}/config/workflow.env" ]]; then
  set -a; source "${REPO_ROOT}/config/workflow.env"; set +a
fi

bash "${REPO_ROOT}/scripts/manual_submit.sh" "${RUN_ID}" "${RUN_DIR}"
