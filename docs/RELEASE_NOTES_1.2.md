# Release 1.2

- Disabled user-triggered manual order minting (HTTP 410).
- Improved passive accrual revenue using city demand and competition factors.
- Added vehicle resale, driver training/dismissal and consistent driver reassignment.
- Added earned TON reward balance and append-only reward ledger.
- Withdrawals now require earned rewards, reserve checks and liability accounting; rejection restores the balance.
- Added server-priced TON payment intents; client-supplied purchase amount is ignored.
- Kept on-chain payment verification fail-closed and payouts manual-review only.
- Added admin payment listing, user detail, reward grants, completion record and reserve liability checks.
- Added production TOTP enforcement for admin requests and Redis-backed rate limiting.
- Added Alembic schema bootstrap and same-origin production API configuration.
- Added backend tests for anti-minting, reward gating and payment-intent fail-closed behavior.

## Verified in this environment

- Python syntax compilation: passed.
- Backend pytest: 8 passed.
- API smoke and database integration: covered by backend tests.
- npm install: timed out in the build environment; frontend/admin production bundles remain unverified.
- Docker build and VPS deployment: not run in this environment.
- TON mainnet: no provider key or funded wallet supplied; payment verification and signing remain disabled.
