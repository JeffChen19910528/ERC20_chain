#!/bin/bash
# Create the chain: a dedicated block-sealing key, a genesis block that
# pre-funds every user account, and the two node databases.
#   ./init.sh            first-time initialisation
#   ./init.sh --reset    start a new chain; the old databases are renamed, not
#                        deleted, and the keystore is kept
source "$(dirname "$0")/lib.sh"

BALANCE_WEI=${BALANCE_WEI:-200000000000000000000}

require_geth
require jq
ensure_dirs

if chain_initialised; then
    [ "${1:-}" = "--reset" ] || die "chain already initialised; use ./init.sh --reset to start over"
    ! node_running || die "stop the nodes before resetting the chain"
    stamp=$(date +%Y%m%d%H%M%S)
    for node_dir in "$SEALER_DIR" "$RPC_DIR"; do
        mv "$node_dir/geth" "$node_dir/geth.old-$stamp"
        echo "Previous database kept at $node_dir/geth.old-$stamp"
    done
fi

# The sealing key lives in the sealer node's own keystore. That node has no
# HTTP server, so no RPC client can ask it to sign anything.
if [ ! -f "$SEALER_FILE" ]; then
    random_password >"$SECRETS_DIR/sealer.pass"
    new_account "$SEALER_DIR/keystore" "$SECRETS_DIR/sealer.pass" >"$SEALER_FILE"
fi
sealer=$(<"$SEALER_FILE")

accounts=$(user_accounts)
[ -n "$accounts" ] || die "no user accounts; run ./createAccount.sh first"

alloc=$(cut -f1 <<<"$accounts" |
    jq -R -n --arg balance "$BALANCE_WEI" '[inputs | {key: ("0x" + .), value: {balance: $balance}}] | from_entries')

zeros() { printf '%0*d' "$1" 0; }
jq --argjson alloc "$alloc" --arg extra "0x$(zeros 64)$sealer$(zeros 130)" \
    '.alloc = $alloc | .extraData = $extra' genesis.json >"$NODES_DIR/genesis.json"

for node_dir in "$SEALER_DIR" "$RPC_DIR"; do
    "$GETH" --datadir "$node_dir" init "$NODES_DIR/genesis.json"
done

echo "Chain initialised with $(wc -l <<<"$accounts") funded account(s). Next: ./start.sh"
