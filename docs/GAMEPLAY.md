# Gameplay systems

## Fleet income

Each owned vehicle stores a server-side `last_order_at` cursor. Eligible orders are calculated from elapsed time, catalog orders/day, assigned-driver bonus, active city demand, competition, vehicle condition and vehicle level. The offline backlog is capped at 24 hours. The server advances each cursor only for orders it processes; the player cannot provide a reward amount or order count.

Net TAXI COINS are credited to the account ledger. Each completed ride is written to the orders table. Condition decreases per ride. If condition drops below 10%, the vehicle stops generating orders until repaired.

## Operating costs

Catalog maintenance is charged per completed order. If a driver is assigned, the configured driver salary is allocated across that vehicle's catalog daily order volume and charged per completed ride. This is a game-balance model, not a real-world cost estimate.

## Progression

Every 20 completed fleet rides increases company level by one, up to level 50. Reputation increases by one per completed ride. City unlocks are permanent. City demand, competition and order multiplier affect calculated fares.

## Daily objectives

Daily objectives reset at 00:00 UTC. Each task has a server-calculated completion condition and can be claimed once per user per UTC date. A database unique constraint prevents duplicate reward claims.

## Visual assets

The 25 vehicle thumbnails are individually cropped, optimized WebP renders generated for this project. They are illustrative game artwork, not OEM-approved press photographs or a representation of a specific trim/year beyond the catalog label.

## Referrals

Each player receives a unique referral code. The bot creates a Telegram deep link that opens the Mini App with that code. A new account can be attributed once at creation; existing accounts cannot change their inviter. The inviter receives 250 TAXI COINS only after the referred account reaches 10 server-recorded completed rides. Deposits and payments are not involved. The referral milestone is guarded by the referred account's `referral_rewarded` flag and a ledger reference, and is written to the audit log.
