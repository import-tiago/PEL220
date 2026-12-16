#!/bin/sh
set -eu
export CYGNUS_MYSQL_PASS="$(cat /run/fes/mysql-password)"
exec /cygnus-entrypoint.sh "$@"
