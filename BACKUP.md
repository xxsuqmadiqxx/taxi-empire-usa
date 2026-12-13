# BACKUP & RESTORE

Create a compressed PostgreSQL dump:

```bash
./scripts/backup.sh
```

Copy `backups/*.sql.gz` to encrypted off-site storage. PostgreSQL restore example (maintenance window required):

```bash
gunzip -c backups/taxi_empire_TIMESTAMP.sql.gz | docker compose exec -T db psql -U taxi -d taxi_empire
```

Also back up `.env` separately in a secrets manager; never commit it. Redis is used as a cache/queue layer and must not be treated as the source of truth for balances. PostgreSQL ledger is authoritative.
