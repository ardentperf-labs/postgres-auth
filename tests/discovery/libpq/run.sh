#!/bin/bash
# Run from repository root. Optional arguments select driver groups.
set -eu
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
cp tests/discovery/libpq/*.{py,c} tests/discovery/libpq/container.sh tests/references/probe.py "$scratch"
mkdir "$scratch/system"
ln -s /proc/self/cwd/use-system-service "$scratch/system/pg_service.conf"
chmod -R a+rX "$scratch"
docker run --rm --init --network none -v "$scratch:/audit:ro" -v "$scratch/system:/etc/postgresql-common:ro" -e TEST_JOBS -e ROUTES -e FORMS -e FUNCTIONS --entrypoint bash "${IMAGE:-pg-connref:local}" /audit/container.sh "$@"
