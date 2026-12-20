#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p bin
go build -p 3 -o bin/verify-svid .
cd bin
if ! [ -f vault.zip ]; then
  curl -fsSL --retry 3 https://releases.hashicorp.com/vault/1.21.4/vault_1.21.4_linux_amd64.zip -o vault.zip
fi
if ! [ -f bao.tar.gz ]; then
  curl -fsSL --retry 3 https://github.com/openbao/openbao/releases/download/v2.7.4/openbao_2.7.4_linux_amd64.tar.gz -o bao.tar.gz
fi
sha256sum -c <<'SUMS'
889b681990fe221b884b7932fa9c9dd0ee9811b9349554f1aa287ab63c9f3dae  vault.zip
07da74902ea02b35acf06dd5e446e02fd8dd982f82ca06a0ae6c4e27a38d0cd4  bao.tar.gz
SUMS
unzip -oq vault.zip vault
tar -xzf bao.tar.gz bao
