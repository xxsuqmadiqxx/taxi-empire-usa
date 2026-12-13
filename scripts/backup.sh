#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p backups
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
docker compose exec -T db pg_dump -U taxi taxi_empire | gzip > "backups/taxi_empire_${STAMP}.sql.gz"
echo "Backup created: backups/taxi_empire_${STAMP}.sql.gz"
