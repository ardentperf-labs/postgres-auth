#!/usr/bin/env bash
# Keep the PGDG server and psql isolated from the system libpq used by clients.
set -euo pipefail
cd "$(dirname "$0")"
if [[ -n ${PG19_BIN:-} || -x /usr/lib/postgresql/19/bin/postgres ]]; then exit 0; fi
mkdir -p extra/bin/pgdg
cd extra/bin/pgdg
if [[ -e .installed ]]; then exit 0; fi
source /etc/os-release
key=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc
if [[ ! -f $key ]]; then
  key=$PWD/pgdg.asc
  curl -fsSL https://www.postgresql.org/media/keys/ACCC4CF8.asc -o "$key"
fi
mkdir -p lists/partial
echo "deb [signed-by=$key] https://apt.postgresql.org/pub/repos/apt $VERSION_CODENAME-pgdg main" >pgdg.list
opts=(-o Dir::Etc::SourceList="$PWD/pgdg.list" -o Dir::Etc::SourceParts=-
      -o Dir::State::Lists="$PWD/lists" -o Dir::Cache="$PWD" -o Acquire::Languages=none)
apt-get "${opts[@]}" update
apt-get "${opts[@]}" download postgresql-19 postgresql-client-19 libpq5
for pkg in *.deb; do dpkg-deb -x "$pkg" root; done
root/usr/lib/postgresql/19/bin/postgres --version
touch .installed
