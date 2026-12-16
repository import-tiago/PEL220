#!/bin/sh
set -eu
export FES_DB_PASSWORD="$(cat /run/fes/mysql-password)"
exec /run.sh "$@"
