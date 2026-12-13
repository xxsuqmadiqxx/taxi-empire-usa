# TAXI EMPIRE USA — game-only release

A Telegram Mini App tycoon game for building an American taxi fleet. This release includes the playable game loop, server-side TAXI COINS economy, 25 vehicle renders, 15 US markets, driver management, passive order accrual, daily objectives, ride/ledger history, leaderboard, a separate admin console, Telegram launch bot, PostgreSQL, Redis, Docker Compose and Caddy HTTPS.

**Real-money operations are intentionally excluded.** TON Connect payments, deposits, vehicle purchases for TON and withdrawals are not enabled. TAXI COINS are virtual game points and have no cash value. Do not describe game income as investment return.

## Included gameplay

- New player receives 1,000 TAXI COINS and a Toyota Prius 2012 in New York.
- 25 vehicle models across Economy, Comfort, Business, Premium, Luxury and SUV classes.
- Individual purchase cost, fare, daily order rate, maintenance and driver salary per model.
- Server-calculated offline order accrual with a 24-hour cap and per-vehicle cursor.
- Vehicle wear, repairs, upgrades, resale, driver assignment and training.
- 15 unlockable US city markets with individual demand, competition and fare multipliers.
- Daily login, ride, earnings, service and recruitment objectives with one-time daily claims.
- Company level progression, reputation, ride history, coin ledger and leaderboard.
- Admin console at `/control/` for users, coin adjustments, vehicle catalog, city parameters, economy settings, simulation, audit history and the disabled TON record screens retained for future integration.
- Telegram bot with `/start` launch button and persistent Mini App menu button.

## Technology

- Mini App: React, TypeScript, Vite, Framer Motion, Lucide.
- API: FastAPI, SQLAlchemy, PostgreSQL, Redis rate limiting.
- Admin: React, TypeScript, Vite.
- Bot: aiogram 3.
- Deployment: Docker Compose, Caddy, automatic HTTPS.

## Documentation

- `INSTALL.md` — VPS and local installation.
- `UPDATE.md` — updating an existing deployment.
- `BACKUP.md` — database and volume backups.
- `docs/ECONOMY.md` — game economy notes.
- `docs/TESTING.md` — test commands and release checks.
- `docs/TON_SECURITY.md` — future TON integration security boundary; payment functions remain disabled.
