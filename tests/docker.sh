#!/usr/bin/env bash
# Only the build needs network access. Publish files after all checks succeed.
set -euo pipefail
cd "$(dirname "$0")/.."
image=postgres-auth-tests
docker build -t "$image" .
container=$(docker create --init --network none --shm-size=1g --ulimit core=0 \
  -e TEST_JOBS="${TEST_JOBS:-4}" "$image" "$@")
trap 'docker rm -f "$container" >/dev/null' EXIT
docker start -a "$container"
status=$(docker inspect -f '{{.State.ExitCode}}' "$container")
if (( status != 0 )); then exit "$status"; fi
if (( $# == 0 )) || [[ $# == 1 && $1 == --lengths ]]; then
  docker cp "$container:/home/ubuntu/postgres-auth/tests/length-results.json" tests/length-results.json
fi
if (( $# == 0 )); then
  for file in tests/{results,combined-results,handoff-results}.json docs/index.html docs/sitemap.xml; do
    docker cp "$container:/home/ubuntu/postgres-auth/$file" "$file"
  done
  for dir in docs/{matrix,c,guide,testing}; do
    mkdir -p "$dir"
    docker cp "$container:/home/ubuntu/postgres-auth/$dir/." "$dir"
  done
fi
