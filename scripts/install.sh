#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
command -v docker >/dev/null || { echo 'Install Docker Engine + Compose plugin first.'; exit 1; }
if [ ! -f .env ]; then cp .env.example .env; echo 'Edit .env before continuing.'; exit 1; fi
required=(DOMAIN WEBAPP_URL POSTGRES_PASSWORD TELEGRAM_BOT_TOKEN TELEGRAM_BOT_USERNAME ADMIN_API_KEY ADMIN_TOTP_SECRET APP_SECRET)
for name in "${required[@]}"; do
  value="$(grep -E "^${name}=" .env | tail -n1 | cut -d= -f2- || true)"
  if [ -z "$value" ] || [[ "$value" == *replace* ]] || [[ "$value" == *REPLACE* ]] || [[ "$value" == your-domain.com ]]; then
    echo "Set a real value for ${name} in .env before installation." >&2
    exit 1
  fi
done
docker compose config >/dev/null
docker compose up -d --build
echo 'Services started. Check: docker compose ps'
