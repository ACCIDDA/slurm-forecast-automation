#!/usr/bin/env bash
# Step 6: Helloworld placeholder for the manual "submit" action after reviewing validation figures.
set -euo pipefail

RUN_ID="${1:-${RUN_ID:-local-run}}"
RUN_DIR="${2:-${RUN_DIR:-runs/${RUN_ID}}}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "[manual_submit] Executing final manual submit for RUN_ID=${RUN_ID} (RUN_DIR=${RUN_DIR})"
echo "submitted_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "${RUN_DIR}/MANUAL_SUBMITTED.txt"

python3 "${SCRIPT_DIR}/slack_notify.py" \
  --run-dir "${RUN_DIR}" \
  --level "success" \
  --message ":tada: *[${RUN_ID}] Manual submit action completed* for \`${RUN_DIR}\`."
