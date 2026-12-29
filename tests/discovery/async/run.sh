#!/usr/bin/env bash
set -euo pipefail
d=$(realpath "$(dirname "$0")")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp "$d"/{node.js,exercise.py,probe.py,client.go,container.sh} "$work"
cat Dockerfile "$d/go.tail" | docker buildx build --target discovery-async-bin \
    --build-context discovery="$work" --output="type=local,dest=$work" -f - .
chmod 755 "$work" "$work/client"
chmod 644 "$work"/*.{js,py,sh}
image=${1:-pg-connref:local}
if (( $# > 0 )); then shift; fi
docker run --rm --network none --entrypoint bash \
    -v "$work:/home/ubuntu/postgres-auth/tests/discovery/async:ro" "$image" tests/discovery/async/container.sh "$@"
