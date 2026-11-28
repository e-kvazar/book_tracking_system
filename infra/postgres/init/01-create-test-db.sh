#!/bin/sh
# Runs once, only when the pgdata volume is first initialised.
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -c "CREATE DATABASE bookshelf_test OWNER \"$POSTGRES_USER\";"
