#!/bin/bash
# Shared settings and helpers. Sourced by the other scripts, not run directly.

set -euo pipefail
umask 077  # everything these scripts create is private to the current user

cd "$(dirname "${BASH_SOURCE[0]}")"

GETH=${GETH:-geth}
DATA_DIR=${DATA_DIR:-data}
SECRETS_DIR=${SECRETS_DIR:-secrets}
KEYSTORE_DIR=$DATA_DIR/keystore    # user keys; no node ever loads these
NODES_DIR=$DATA_DIR/nodes
SEALER_DIR=$NODES_DIR/sealer       # holds the unlocked key, has no HTTP
RPC_DIR=$NODES_DIR/rpc             # serves HTTP, holds no key
IPC_DIR=${IPC_DIR:-$PWD/$NODES_DIR}
SEALER_IPC=$IPC_DIR/sealer.ipc
RPC_IPC=$IPC_DIR/rpc.ipc
# shellcheck disable=SC2034  # used by the scripts that source this file
SEALER_FILE=$SEALER_DIR/address
# shellcheck disable=SC2034
NETWORK_ID=10

die() {
    echo "error: $*" >&2
    exit 1
}

require() {
    command -v "$1" >/dev/null 2>&1 || die "'$1' is not installed"
}

require_geth() {
    require "$GETH"
    # Clique block sealing was removed in geth 1.14.
    local version
    version=$("$GETH" version 2>/dev/null) || die "cannot run '$GETH'"
    grep -q '^Version: 1\.13\.' <<<"$version" || die "geth 1.13.x is required (or use docker compose)"
}

ensure_dirs() {
    mkdir -p "$KEYSTORE_DIR" "$SECRETS_DIR" "$SEALER_DIR" "$RPC_DIR"
    chmod 700 "$DATA_DIR" "$KEYSTORE_DIR" "$SECRETS_DIR" "$NODES_DIR" 2>/dev/null || true
}

# ipc_exec <socket> <javascript>
ipc_exec() {
    [ -S "$1" ] && "$GETH" attach --exec "$2" "$1" 2>/dev/null
}

node_running() {
    ipc_exec "$SEALER_IPC" 1 >/dev/null || ipc_exec "$RPC_IPC" 1 >/dev/null
}

chain_initialised() {
    [ -d "$RPC_DIR/geth/chaindata" ]
}

random_password() {
    head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n'
}

# new_account <keystore-dir> <password-file>: creates a keystore account and
# prints its address (lowercase, no 0x - like the keystore "address" field).
new_account() {
    local output address
    output=$("$GETH" account new --keystore "$1" --password "$2" 2>&1) || die "$output"
    address=$(grep -oE '0x[0-9a-fA-F]{40}' <<<"$output" | head -n 1) || die "could not read new address"
    address=${address#0x}
    echo "${address,,}"
}

# Prints "address<TAB>keystore-file" for every user account, reading the whole
# keystore with a single jq process.
user_accounts() {
    local files
    shopt -s nullglob
    files=("$KEYSTORE_DIR"/*)
    shopt -u nullglob
    [ "${#files[@]}" -gt 0 ] || return 0
    jq -r '"\(.address)\t\(input_filename)"' "${files[@]}"
}
