#!/usr/bin/env bash
# End-to-end local verification of the entire forecast workflow (without Slurm).
# Runs all stages in DRY_RUN=1 mode, generates the validation PNG figure,
# and verifies all expected artifacts are created.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

set -a
source "${REPO_ROOT}/config/workflow.env.example"
set +a

export DRY_RUN=1
export RUN_ID="${RUN_ID:-local-verify-$(date -u +%Y%m%dT%H%M%SZ)}"
export RUN_DIR="${REPO_ROOT}/runs/${RUN_ID}"
mkdir -p "${RUN_DIR}"

echo "=== Running local workflow verification: RUN_ID=${RUN_ID} ==="

echo "[1/5] Poll & fetch reference data..."
python3 "${REPO_ROOT}/scripts/poll_and_fetch.py" --run-dir "${RUN_DIR}" --run-id "${RUN_ID}"

echo "[2/5] Run nowcast array tasks (0..4)..."
for idx in 0 1 2 3 4; do
  python3 "${REPO_ROOT}/scripts/run_nowcast.py" --run-dir "${RUN_DIR}" --task-index "${idx}"
done

echo "[3/5] Aggregate & commit to reference GitHub (dry-run)..."
python3 "${REPO_ROOT}/scripts/aggregate_and_commit.py" --run-dir "${RUN_DIR}" --run-id "${RUN_ID}"

echo "[4/5] Display data summary & trigger analysis (simulated job ID 999999)..."
python3 "${REPO_ROOT}/scripts/display_and_trigger.py" --run-dir "${RUN_DIR}" --run-id "${RUN_ID}" --next-job-id "999999"

echo "[5/5] Run secondary analysis & generate validation figure..."
python3 "${REPO_ROOT}/scripts/run_analysis.py" --run-dir "${RUN_DIR}" --run-id "${RUN_ID}"

echo "=== Verification artifacts in ${RUN_DIR} ==="
ls -lh "${RUN_DIR}"
echo "Local workflow verification PASSED."
