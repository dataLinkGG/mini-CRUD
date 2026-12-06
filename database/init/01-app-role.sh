#!/bin/sh
# Runs only when the data directory is empty. Recreate the volume to create app_rw.
set -eu

if [ "${POSTGRES_APP_USER:-}" != "app_rw" ]; then
  echo "POSTGRES_APP_USER must be app_rw" >&2
  exit 1
fi

if [ -z "${POSTGRES_APP_PASSWORD:-}" ]; then
  echo "POSTGRES_APP_PASSWORD is required" >&2
  exit 1
fi

escaped_password=$(printf '%s' "$POSTGRES_APP_PASSWORD" | sed "s/'/''/g")

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_rw') THEN
    CREATE ROLE app_rw LOGIN PASSWORD '${escaped_password}';
  END IF;
END
\$\$;
SQL
