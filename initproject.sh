#!/bin/bash
# One-time setup: create private data/ and secrets/ folders.
source "$(dirname "$0")/lib.sh"

require_geth
require jq
ensure_dirs
chmod 700 ./*.sh

echo "Ready. Next: ./createAccount.sh (repeat per account), then ./init.sh"
