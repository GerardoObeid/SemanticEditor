#!/usr/bin/env bash
# One-command local setup: .env, dependencies, PostgreSQL, migrations, seed.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  cp .env.example .env
  echo "created .env from .env.example"
fi

command -v pnpm >/dev/null || { echo "pnpm is required (corepack enable)"; exit 1; }
pnpm install

echo "starting PostgreSQL (port 15477)..."
docker compose up -d postgres
for i in $(seq 1 30); do
  if docker compose exec -T postgres pg_isready -U semproj_migrator -d semproj >/dev/null 2>&1; then break; fi
  sleep 1
done

# The runtime role: schema use, read/write on tables, sequences; no DDL.
docker compose exec -T postgres psql -U semproj_migrator -d semproj <<'SQL'
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'semproj_app') THEN
    CREATE ROLE semproj_app LOGIN PASSWORD 'app';
  END IF;
END $$;
GRANT USAGE ON SCHEMA public TO semproj_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO semproj_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO semproj_app;
SQL

pnpm db:migrate
pnpm db:seed

echo
echo "Done. Start everything with:  pnpm dev"
echo "  API  http://127.0.0.1:4421"
echo "  Web  http://127.0.0.1:4420"
echo "  Mock sign-in: http://127.0.0.1:15478 (users in tools/mock-idp)"
