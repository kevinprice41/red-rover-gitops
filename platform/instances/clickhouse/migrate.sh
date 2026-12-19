#!/bin/sh
# Apply pending ClickHouse migrations. Safe to re-run.
# Applied files are append-only. A later schema change is a new numbered file.
set -eu

HOST="${CLICKHOUSE_HOST:-clickhouse-data.data.svc.cluster.local}"
USER_NAME="${CLICKHOUSE_USER:-schema_migrator}"
DIR="${MIGRATIONS_DIR:-/migrations}"

ch() {
  clickhouse-client --host "$HOST" --user "$USER_NAME" --password "$CLICKHOUSE_PASSWORD" "$@"
}

echo "waiting for ClickHouse at ${HOST}"
i=0
until ch --query "SELECT 1" >/dev/null 2>&1; do
  i=$((i + 1))
  if [ "$i" -gt 60 ]; then
    echo "ClickHouse did not become ready" >&2
    exit 1
  fi
  sleep 5
done

ch --query "
CREATE TABLE IF NOT EXISTS default.schema_migrations (
  version String,
  applied_at DateTime
) ENGINE = MergeTree ORDER BY version
"

applied=0
for file in "$DIR"/*.sql; do
  version=$(basename "$file")
  existing=$(ch --query "SELECT version FROM default.schema_migrations WHERE version = '${version}' LIMIT 1")
  if [ -n "$existing" ]; then
    echo "skip ${version}"
    continue
  fi
  echo "apply ${version}"
  ch --multiquery < "$file"
  ch --query "INSERT INTO default.schema_migrations (version, applied_at) VALUES ('${version}', now())"
  applied=$((applied + 1))
done

echo "migrations complete; applied ${applied}"
