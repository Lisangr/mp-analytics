#!/usr/bin/env bash
# Восстановление дампа в ОТДЕЛЬНУЮ тестовую БД (не трогает боевую mp_analytics).
#
# Использование: ./infra/scripts/restore-pg.sh <dump-file> [test-db-name]
# Пример:      ./infra/scripts/restore-pg.sh backups/daily/mp_analytics_20261223_120000.dump
set -euo pipefail
cd "$(dirname "$0")/../.."

DUMP="${1:?Usage: restore-pg.sh <dump-file> [test-db-name]}"
TEST_DB="${2:-mp_analytics_restore_test}"

if [ ! -f "$DUMP" ]; then
  echo "Dump not found: $DUMP" >&2
  exit 1
fi

if [ -z "${COMPOSE_FILE:-}" ]; then
  if [ -f docker-compose.prod.yml ]; then
    COMPOSE_FILE=docker-compose.prod.yml
  else
    COMPOSE_FILE=docker-compose.yml
  fi
fi

echo "[$(date '+%F %T')] Restoring $DUMP -> test db '$TEST_DB'"

docker compose -f "$COMPOSE_FILE" exec -T db \
  psql -U app -d postgres -v ON_ERROR_STOP=1 \
  -c "DROP DATABASE IF EXISTS ${TEST_DB};" \
  -c "CREATE DATABASE ${TEST_DB};"

docker compose -f "$COMPOSE_FILE" exec -T db \
  pg_restore -U app -d "$TEST_DB" --no-owner --exit-on-error < "$DUMP"

echo "Verification (alembic version in $TEST_DB):"
docker compose -f "$COMPOSE_FILE" exec -T db \
  psql -U app -d "$TEST_DB" -c "SELECT version_num FROM alembic_version;"

echo "Restore OK. Тестовая БД '$TEST_DB' оставлена — удалить:"
echo "  docker compose -f $COMPOSE_FILE exec -T db psql -U app -d postgres -c 'DROP DATABASE ${TEST_DB};'"
