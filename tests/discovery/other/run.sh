#!/usr/bin/env bash
set -eu
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp "$here"/*.{py,rs,d,pas} "$work/"
cp "$here"/{rotate.jl,container.sh} "$work/"
chmod -R a+rX "$work"
docker run --rm --network none --entrypoint bash -v "$work:/other:ro" "${IMAGE:-pg-connref:local}" /other/container.sh "$@"
