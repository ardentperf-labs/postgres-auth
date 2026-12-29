#!/usr/bin/env bash
set -euo pipefail
bash tests/pools/setup.sh rpool
cd tests/native/odbc
curl -fsSL --retry 3 https://cloud.r-project.org/src/contrib/odbc_1.7.2.tar.gz -o odbc.tar.gz ||
  curl -fsSL --retry 3 https://cloud.r-project.org/src/contrib/Archive/odbc/odbc_1.7.2.tar.gz -o odbc.tar.gz
echo "7efbb3f58d00f745153e7d235427939ef0e3e7430433e484187ddba756b109ec  odbc.tar.gz" | sha256sum -c -
MAKEFLAGS=-j2 R CMD INSTALL -l ../../extra/bin/rlib odbc.tar.gz
rm odbc.tar.gz
PYTHON=/usr/bin/python3 npm_config_nodedir=/usr npm_config_build_from_source=true npm ci --no-audit
