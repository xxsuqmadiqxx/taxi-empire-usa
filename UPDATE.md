# UPDATE

1. Take a verified off-server PostgreSQL backup with `./scripts/backup.sh`.
2. Review release notes and schema compatibility.
3. Run `./scripts/update.sh` (the backend applies Alembic migrations before starting).
4. Check `docker compose ps`, backend logs, `/health`, player bootstrap and admin sign-in with a fresh TOTP code.
5. Test garage, driver assignment, city selection, passive income collection, reward balance and admin audit.
6. If the release fails, restore the database backup and redeploy the previous known-good source/image.

Never remove or rewrite financial ledger rows. Do not deploy schema changes without a backup and restore rehearsal.
