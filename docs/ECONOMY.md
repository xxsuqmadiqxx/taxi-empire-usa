# Economy notes

All game coin calculations execute server-side. Each completed ride records gross revenue, expense and net TAXI COINS in the append-only ledger. Vehicle catalog fields are individually configurable in the database; the admin settings API currently exposes operational guardrails and reward-pool values.

The current dispatch endpoint executes a batch when explicitly called. Its per-call order count is intentionally small in this first release; it is not a true wall-clock idle accrual scheduler. Before launch, decide whether the game is session-based or idle-based, then implement idempotent time-window settlement with a maximum offline cap, deterministic event IDs, and row-level locking. Never calculate retroactive earnings from untrusted client timestamps.

## Passive income collection (v1.1)

Each owned vehicle has an independent `last_order_at` cursor. `POST /api/income/collect` calculates completed rides from elapsed server time (capped to 24 hours per collection), current city multiplier, vehicle condition and level, and driver assignment. The cursor advances only for processed rides; no client-supplied amount is accepted. Rows are locked with `SELECT FOR UPDATE` on databases that support it. TAXI COINS remain non-redeemable game credits and are never converted to TON.

Admin catalog endpoints: `GET /admin/catalog`, `PATCH /admin/catalog/{id}`. City economy endpoints: `GET /admin/cities`, `PATCH /admin/cities/{id}`. `GET /admin/economy/simulation?days=7` gives an in-game balance estimate only; it is not a promise of real-world yield.
