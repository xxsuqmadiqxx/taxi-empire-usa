# TAXI EMPIRE USA — v1.1 development increment

## Implemented
- Server-calculated passive income collection for each player vehicle.
- Vehicle-specific accrual cursors persisted in PostgreSQL/SQLite.
- Offline accrual capped to the latest 24 hours; older backlog is discarded to prevent repeated collection of unlimited historic income.
- Driver assignment increases order throughput by a bounded 8%.
- Vehicle condition, level, city multiplier and configured wear are applied server-side.
- Player Mini App exposes a real collect-income action.
- Admin catalog editing: model, category, price, rates, expenses, durability, image URL, TON reference price and enabled flag.
- Admin city economy editing: unlock cost, demand, competition and multiplier.
- Admin economy simulation endpoint for game-balance review.
- Withdrawal requests now check daily per-user limits and available reward reserve.
- Production startup refuses the default admin secret and missing Telegram bot token.
- All catalog/city edits and financial adjustments append audit records.

## Verification
- Python compileall: passed.
- Backend pytest suite: 3 passed (passive accrual/idempotent collection and admin audit coverage).
- Frontend dependency installation timed out in this environment; frontend/admin production build remains unverified.

## Still blocked from public-money production use
- TON Connect manifest/domain setup and UI wallet flow.
- TONAPI transaction lookup and independent incoming transfer verification.
- Secure payout signer (isolated service/HSM or equivalent custody controls), transaction broadcast and reconciliation.
- Admin RBAC, mandatory 2FA and stronger admin session management.
- Alembic baseline migration and staged upgrade test on a production-like PostgreSQL instance.
- Automated background scheduler/worker deployment and monitoring.
- Complete image licensing/asset catalog.

This release must not be advertised as a fully production-ready TON financial product. TON purchase verification and payouts remain fail-closed.
