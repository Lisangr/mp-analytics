#!/usr/bin/env bash
# Ежедневный бэкап PostgreSQL: pg_dump -Fc + ротация (7 дневных / 4 недельных).
# Опционально выгружает в S3-совместимое хранилище через rclone, если задан S3_REMOTE.
#
# Использование: ./infra/scripts/backup-pg.sh
# Переменные: BACKUP_DIR (default ./backups), COMPOSE_FILE (auto-detect prod),
#             S3_REMOTE (напр. s3:backups/mp-analytics), RCLONE_CONFIG
set -euo pipefail
cd "$(dirname "$0")/../.."

BACKUP_DIR="${BACKUP_DIR:-./backups}"
if [ -z "${COMPOSE_FILE:-}" ]; then
  if [ -f docker-compose.prod.yml ]; then
    COMPOSE_FILE=docker-compose.prod.yml
  else
    COMPOSE_FILE=docker-compose.yml
  fi
fi

mkdir -p "$BACKUP_DIR/daily" "$BACKUP_DIR/weekly"
STAMP="$(date +%Y%m%d_%H%M%S)"
DUMP="$BACKUP_DIR/daily/mp_analytics_${STAMP}.dump"

echo "[$(date '+%F %T')] Dumping mp_analytics -> $DUMP"
docker compose -f "$COMPOSE_FILE" exec -T db \
  pg_dump -U app -Fc mp_analytics > "$DUMP"

# Еженедельный снимок (воскресенье, ISO-неделя в имени)
if [ "$(date +%u)" = "7" ]; then
  WEEKLY="$BACKUP_DIR/weekly/mp_analytics_$(date +%G-W%V).dump"
  cp "$DUMP" "$WEEKLY"
  echo "Weekly snapshot: $WEEKLY"
fi

# Ротация: 7 дневных, 4 недельных
(ls -1t "$BACKUP_DIR"/daily/*.dump 2>/dev/null | tail -n +8 | xargs -r rm --) || true
(ls -1t "$BACKUP_DIR"/weekly/*.dump 2>/dev/null | tail -n +5 | xargs -r rm --) || true

# Опциональная выгрузка в S3-совместимое хранилище
if [ -n "${S3_REMOTE:-}" ]; then
  if command -v rclone >/dev/null 2>&1; then
    rclone copy "$BACKUP_DIR" "$S3_REMOTE" --include "*.dump"
    echo "Uploaded to $S3_REMOTE"
  else
    echo "WARN: S3_REMOTE задан, но rclone не установлен — выгрузка пропущена" >&2
  fi
fi

echo "[$(date '+%F %T')] Backup done: $DUMP"
