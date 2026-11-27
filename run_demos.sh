#!/usr/bin/env bash
# Runs both committed demonstrations end to end, unattended. Artifacts land in runs/.
set -euo pipefail
python -m forgeai build --brief demos/hr/brief.txt          --docs demos/hr/docs          --out runs/hr_policy
python -m forgeai build --brief demos/procurement/brief.txt --docs demos/procurement/docs --out runs/spares_procurement
echo "Done. Commit runs/ (requirements, agent definitions, evals, iteration logs, scorecards, reports)."
