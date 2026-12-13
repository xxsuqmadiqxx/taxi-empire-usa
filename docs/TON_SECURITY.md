# TON payment and payout security boundary

## Required payment verifier

A production verifier must fetch the transaction from a trusted TON indexer/provider using a server-side API credential and validate all of the following before fulfilling an order:

- mainnet/testnet matches the configured environment;
- destination is the exact merchant wallet;
- transaction is successful/final according to the provider's confirmation policy;
- inbound value exactly matches the payment intent amount in nanoton;
- payload/comment exactly matches the unique server-generated intent;
- transaction hash has not previously been consumed;
- intent belongs to the requesting Telegram user and is still pending;
- transaction timestamp is within the intent expiry window.

Perform fulfillment and marking the transaction consumed in one database transaction with unique constraints. Never trust a client-supplied transaction hash, screenshot, wallet UI state or callback alone.

## Payout custody

The current build only accepts a withdrawal request if the configured reward pool has uncommitted funds. It does not sign or broadcast transactions. Production payout signing should run in an isolated signer service or hardware-backed custody environment with strict per-transaction and daily limits, multisig/manual approval for treasury operations, allowlisted destinations where practical, and immutable reconciliation records. Do not store seed phrases in source control, browser code, SQL rows, logs or the normal web container environment.

## Accounting

Maintain separate ledgers for game coins, TON receipts, treasury balance, reward pool allocation, payout liabilities and actual chain transfers. TAXI COINS are not TON and have no implied redemption value. Revenue, reserve and available liquidity are not interchangeable metrics.

## Withdrawal limits added in v1.1

The withdrawal request endpoint checks the configured minimum and maximum, the user's rolling UTC-day request total against `daily_withdrawal_limit_nano`, and the remaining reward reserve after all active requests. The reward pool setting row is locked where supported before the reserve check. This is still a request/review workflow only: no transaction is signed or broadcast by this application release. Do not mark a request Completed without independently verifying an outgoing transaction on-chain and recording its hash.

## Release 1.2 reward accounting

- A withdrawal can only be requested against the user's separately granted `reward_balance_nano`; the existence of a global reward pool alone does not entitle every user to withdraw.
- The user's reward balance is reduced when a request is created and restored if the request is rejected.
- Admin reward grants are blocked if they would make outstanding player reward balances plus active withdrawal liabilities exceed the configured reward pool.
- The pool cannot be reduced below those outstanding liabilities through the settings endpoint.
- Every reward grant, withdrawal debit and rejected-request restoration is recorded in `reward_ledger`; admin actions are also written to `audit_logs`.
- Admin `MARK PAID` records a hash supplied after manual chain verification. It does not broadcast or independently verify the transaction.
