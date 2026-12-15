#!/bin/sh
set -eu
: "${PGDATA:=/var/lib/postgresql/data}"
: "${REPLICATION_PASSWORD:?REPLICATION_PASSWORD is required}"
export PGPASSWORD="${REPLICATION_PASSWORD}"
mkdir -p "${PGDATA}"
chown -R postgres:postgres "${PGDATA}"
until pg_isready -h postgres-primary -p 5432 -U replicator -d postgres >/dev/null 2>&1; do
  echo "Waiting for PostgreSQL primary..."
  sleep 2
done
if [ ! -s "${PGDATA}/PG_VERSION" ]; then
  echo "Taking initial physical base backup..."
  rm -rf "${PGDATA:?}"/*
  gosu postgres pg_basebackup -h postgres-primary -p 5432 -D "${PGDATA}" -U replicator -Fp -Xs -P -R
fi
# The standby's WAL receiver needs credentials after the init container has exited.
# Compose examples require an alphanumeric generated password to avoid .pgpass escaping.
printf 'postgres-primary:5432:replication:replicator:%s\n' "${REPLICATION_PASSWORD}" > "${PGDATA}/.pgpass"
chown postgres:postgres "${PGDATA}/.pgpass"
chmod 0600 "${PGDATA}/.pgpass"
export PGPASSFILE="${PGDATA}/.pgpass"
unset PGPASSWORD
exec docker-entrypoint.sh postgres -c hot_standby=on
