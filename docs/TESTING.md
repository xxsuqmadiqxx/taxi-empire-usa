# Test plan and current evidence

## Automated backend tests

Run `cd backend && pytest -q`.

Current suite covers:
- passive income persistence and duplicate collection protection;
- admin catalog update audit;
- manual order minting disabled;
- withdrawal requires a user's earned TON reward balance;
- payment intent creation fails closed without a configured receiving wallet;
- reward grant cannot overcommit reserve and reserve cannot be reduced below liabilities;
- RFC 6238 TOTP verifier accepts a valid current code and rejects an invalid code.

## Required pre-launch tests not performed in this environment

- Build frontend and admin bundles with npm; npm registry installation timed out here.
- Docker Compose build and clean VPS deployment.
- PostgreSQL concurrency test with simultaneous collect requests and simultaneous withdrawal requests.
- Redis outage/rate-limit integration test in Docker.
- Telegram real initData, tampered signature and expired signature tests using a real bot.
- TON mainnet/testnet payment intent, confirmation/finality, duplicate transaction and refund/reversal tests.
- Payout signing and reconciliation tests in a separately secured signer service.
- Backup restore drill, load test, penetration test and legal/tax review.

Do not interpret passing backend unit/API tests as production certification or proof of TON readiness.


## v1.3 game release checks

Run backend tests against a fresh SQLite database:

```bash
cd backend
DATABASE_URL=sqlite:///./test_run.db pytest -q
rm -f test_run.db
```

The suite covers the health endpoint, passive income collection and duplicate prevention, admin catalog audit, disabled manual order minting, fail-closed TON endpoints, daily task claim idempotency, leaderboard and the 15-city / 25-vehicle catalog with individual image paths.

Frontend and admin production builds must be run with `npm ci` (or `npm install` if no lockfile is supplied) followed by `npm run build` in each directory. Docker image builds must also be completed on the target VPS; they were not executable in the authoring environment.
