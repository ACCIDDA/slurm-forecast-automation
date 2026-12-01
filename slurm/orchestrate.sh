#!/usr/bin/env bash
# Submit the full Slurm forecasting DAG for one workflow cycle.
# Usage:
#   ./slurm/orchestrate.sh [--schedule-next]
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

if [[ -f "${REPO_ROOT}/config/workflow.env" ]]; then
  set -a; source "${REPO_ROOT}/config/workflow.env"; set +a
elif [[ -f "${REPO_ROOT}/config/workflow.env.example" ]]; then
  set -a; source "${REPO_ROOT}/config/workflow.env.example"; set +a
fi

SCHEDULE_NEXT=0
if [[ "${1:-}" == "--schedule-next" ]]; then
  SCHEDULE_NEXT=1
fi

RUN_ID="${RUN_ID:-$(date -u +%Y%m%dT%H%M%SZ)}"
RUN_DIR="${REPO_ROOT}/runs/${RUN_ID}"
mkdir -p "${RUN_DIR}" "${REPO_ROOT}/${SLURM_LOG_DIR:-logs}"

EXPORT_ENV="ALL,REPO_ROOT=${REPO_ROOT},RUN_ID=${RUN_ID},RUN_DIR=${RUN_DIR}"

echo "Submitting Slurm DAG for RUN_ID=${RUN_ID}..."

JOB1=$(sbatch --parsable --export="${EXPORT_ENV}" "${REPO_ROOT}/slurm/01_poll_fetch.sbatch")
sbatch --parsable --dependency="afternotok:${JOB1}" \
  --export="${EXPORT_ENV},FAILED_STAGE=01_poll_fetch,FAILED_JOB_ID=${JOB1}" \
  "${REPO_ROOT}/slurm/on_failure.sbatch" >/dev/null

JOB2=$(sbatch --parsable --dependency="afterok:${JOB1}" --export="${EXPORT_ENV}" "${REPO_ROOT}/slurm/02_nowcast_array.sbatch")
sbatch --parsable --dependency="afternotok:${JOB2}" \
  --export="${EXPORT_ENV},FAILED_STAGE=02_nowcast_array,FAILED_JOB_ID=${JOB2}" \
  "${REPO_ROOT}/slurm/on_failure.sbatch" >/dev/null

JOB3=$(sbatch --parsable --dependency="afterok:${JOB2}" --export="${EXPORT_ENV}" "${REPO_ROOT}/slurm/03_aggregate_commit.sbatch")
sbatch --parsable --dependency="afternotok:${JOB3}" \
  --export="${EXPORT_ENV},FAILED_STAGE=03_aggregate_commit,FAILED_JOB_ID=${JOB3}" \
  "${REPO_ROOT}/slurm/on_failure.sbatch" >/dev/null

JOB4=$(sbatch --parsable --dependency="afterok:${JOB3}" --export="${EXPORT_ENV}" "${REPO_ROOT}/slurm/04_display_trigger.sbatch")
sbatch --parsable --dependency="afternotok:${JOB4}" \
  --export="${EXPORT_ENV},FAILED_STAGE=04_display_trigger,FAILED_JOB_ID=${JOB4}" \
  "${REPO_ROOT}/slurm/on_failure.sbatch" >/dev/null

echo "Submitted DAG:"
echo "  01_poll_fetch        -> ${JOB1}"
echo "  02_nowcast_array     -> ${JOB2} (afterok:${JOB1})"
echo "  03_aggregate_commit  -> ${JOB3} (afterok:${JOB2})"
echo "  04_display_trigger   -> ${JOB4} (afterok:${JOB3}; submits 05_secondary_analysis)"

if [[ "${SCHEDULE_NEXT}" -eq 1 ]]; then
  INTERVAL="${RESUBMIT_INTERVAL:-now+7days}"
  NEXT_JOB=$(sbatch --parsable --begin="${INTERVAL}" \
    --job-name="forecast-cycle-trigger" \
    --time=00:05:00 --cpus-per-task=1 --mem=512M \
    --output="${REPO_ROOT}/logs/%x_%j.out" \
    --wrap="bash ${REPO_ROOT}/slurm/orchestrate.sh --schedule-next")
  echo "Scheduled next periodic cycle at ${INTERVAL} -> Job ${NEXT_JOB}"
fi
