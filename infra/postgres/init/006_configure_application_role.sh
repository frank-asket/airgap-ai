#!/usr/bin/env bash
set -eu

: "${POSTGRES_APP_PASSWORD:?POSTGRES_APP_PASSWORD must be set}"
: "${POSTGRES_AUDIT_READER_PASSWORD:?POSTGRES_AUDIT_READER_PASSWORD must be set}"

psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    --set=app_password="$POSTGRES_APP_PASSWORD" \\
    --set=audit_reader_password="$POSTGRES_AUDIT_READER_PASSWORD" <<'SQL'
ALTER ROLE airgap_app PASSWORD :'app_password';
ALTER ROLE airgap_audit_reader PASSWORD :'audit_reader_password';
SQL
