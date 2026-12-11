#!/usr/bin/env bash
set -eu

: "${POSTGRES_APP_PASSWORD:?POSTGRES_APP_PASSWORD must be set}"

psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    --set=app_password="$POSTGRES_APP_PASSWORD" <<'SQL'
ALTER ROLE airgap_app PASSWORD :'app_password';
SQL
