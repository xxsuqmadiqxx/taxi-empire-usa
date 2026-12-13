# TAXI EMPIRE USA — v1.3 game release

## Player experience

- Rebuilt the Mini App layout around a premium automotive/financial visual system.
- Added a complete five-section bottom navigation: Overview, Garage, Drivers, Markets and Company.
- Added vehicle detail sheets, condition bars, repair/upgrade/sell actions, category filters and dealership purchase actions.
- Added driver recruitment, training, rarity styling and vehicle assignment controls.
- Added a US market network view and all 15 unlockable cities.
- Added daily objectives with server-side progress and idempotent reward claims.
- Added ride history, coin ledger, company leaderboard and in-game guide.
- Added 25 individual optimized WebP car renders.

## Game systems

- Added daily tasks: check-in, complete rides, earn ride profit, service a vehicle and recruit a driver.
- Added one-time-per-UTC-day claims protected by a database unique constraint.
- Added leaderboard rank and fleet statistics.
- Added referral codes, bot deep links, referral statistics and a one-time inviter bonus after 10 completed rides by the referred player.
- Company level and reputation now progress from completed rides.
- Corrected income status to show zero eligible orders for broken vehicles.
- Seed logic fills local image paths for existing catalog rows that had no image.

## Operations

- Added an aiogram Telegram bot with `/start` Web App button and persistent menu button.
- Added bot container to Docker Compose.
- Added an economy simulation view in the admin panel.
- Updated player and admin visual styling for mobile and desktop.
- Added installation and gameplay documentation.

## Payment boundary

TON Connect, TON purchases, withdrawals and reward grants are disabled in this release. Payment routes fail closed with HTTP 410. No real-money operations should be enabled in production until a separately audited payment service is developed.

## Verification

- Backend test suite: 11 tests pass on a fresh SQLite test database.
- Python compile check: passed.
- Frontend/admin TSX syntax transpilation: passed.
- Docker Compose YAML parse: passed.
- Full npm production build and Docker image build: not verified in this environment because npm dependency installation timed out and Docker Engine is unavailable. Complete those checks on the VPS during deployment.
