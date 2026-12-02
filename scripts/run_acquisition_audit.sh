#!/usr/bin/env bash
set -euo pipefail
APP_DIR="${APP_DIR:-/opt/conecta-pro-ia-generativa}"
cd "$APP_DIR"
(
  flock -n 9 || exit 0
  docker compose -f docker-compose.prod.yml --env-file .env run --rm --no-deps \
    --volume /etc/conectapro-reporting:/run/reporting:ro \
    social_automation python scripts/run_acquisition_audit.py --send
) 9>/tmp/conectapro_acquisition_audit.lock
