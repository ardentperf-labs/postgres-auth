#!/bin/sh
# Compatibility with existing replay commands. New callers can use Bake directly.
set -eu
cd "$(dirname "$0")/.."
target="test"
case ${1-} in
  --?*) target=${1#--}; shift ;;
esac
CASES="$*" exec docker buildx bake -- "$target"
