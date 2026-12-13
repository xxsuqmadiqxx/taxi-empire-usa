# TAXI EMPIRE USA — Release 1.3 status

## Included
- React + TypeScript Telegram Mini App with HOME / GARAGE / DRIVERS / CITIES / PROFILE navigation.
- FastAPI game API, Telegram initData validation, server-side game currency ledger.
- 25 vehicle catalog entries with 25 individual WebP image assets.
- 15 US city markets, vehicle purchase/repair/upgrade/resale, driver hiring/assignment/training, passive order accrual, daily tasks, leaderboard, referral milestone.
- Separate React admin console with user controls, coin adjustments, catalog/city editing, economy simulation and audit log.
- Telegram bot, PostgreSQL, Redis rate limiting, Alembic migration framework, Docker Compose and Caddy.

## Verified in this workspace
- Backend pytest: 12 passed.
- Catalog asset check: 25 catalog image paths and 25 corresponding WebP files.
- `npm install` did not complete in this workspace because the package registry request timed out. Therefore frontend/admin TypeScript and production builds are NOT certified here. Docker builds on the VPS require outbound access to npm and Docker registries.

## Deliberately excluded
All TON payments, deposits, paid items and withdrawals are disabled. No TON transaction is accepted or simulated. TAXI COINS are non-redeemable virtual game points.

## Before public launch
1. Build frontend and admin images on a network-enabled build host and resolve any TypeScript/build errors.
2. Deploy to a staging VPS and run end-to-end Telegram WebApp tests.
3. Review admin access, secrets, database migrations, backups and restore procedure.
4. Perform an independent security review and load test.
