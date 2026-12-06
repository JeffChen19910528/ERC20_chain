#!/bin/bash
# Run the chain as two local geth processes:
#   sealer  unlocks the block-sealing key; IPC only, no HTTP
#   rpc     serves JSON-RPC on 127.0.0.1; holds no key at all
# A single node cannot do both safely: whatever it unlocks for sealing (which
# also collects the fees) can be spent by any RPC client.
# Extra arguments are passed to the RPC node.
source "$(dirname "$0")/lib.sh"

require_geth
chain_initialised && [ -f "$SEALER_FILE" ] || die "chain not initialised; run ./init.sh"
! node_running || die "the chain is already running"
sealer=$(<"$SEALER_FILE")

common=(--networkid "$NETWORK_ID" --syncmode full
    --nodiscover --nat none --netrestrict 127.0.0.1/32 --maxpeers 4
    --txpool.accountslots 1024 --txpool.globalslots 20000
    --txpool.accountqueue 2048 --txpool.globalqueue 4096
    --cache "${GETH_CACHE:-512}")

pids=()
shutdown() {
    kill "${pids[@]}" 2>/dev/null || true
    wait || true
}
trap shutdown EXIT
trap 'exit 0' INT TERM

"$GETH" --datadir "$SEALER_DIR" --ipcpath "$SEALER_IPC" "${common[@]}" \
    --port "${SEALER_P2P_PORT:-30304}" --authrpc.port "${SEALER_AUTH_PORT:-8552}" \
    --unlock "0x$sealer" --password "$SECRETS_DIR/sealer.pass" \
    --mine --miner.etherbase "0x$sealer" --miner.gaslimit 60000000 \
    >"$NODES_DIR/sealer.log" 2>&1 &
pids+=($!)

"$GETH" --datadir "$RPC_DIR" --ipcpath "$RPC_IPC" "${common[@]}" \
    --port "${RPC_P2P_PORT:-30303}" \
    --http --http.addr "${HTTP_ADDR:-127.0.0.1}" --http.port "${HTTP_PORT:-8545}" \
    --http.vhosts "${HTTP_VHOSTS:-localhost}" --http.api eth,net,web3 \
    --rpc.batch-request-limit 100 --rpc.batch-response-max-size 10000000 --rpc.gascap 30000000 \
    "$@" &
pids+=($!)

# Connect the two over loopback once both IPC sockets answer.
connected=0
for _ in $(seq 60); do
    if enode=$(ipc_exec "$SEALER_IPC" admin.nodeInfo.enode) &&
        ipc_exec "$RPC_IPC" "admin.addPeer($enode)" >/dev/null; then
        connected=1
        break
    fi
    sleep 1
done
[ "$connected" -eq 1 ] || die "could not connect the nodes; see $NODES_DIR/sealer.log"

wait -n || true  # if either node exits, stop the other one too
die "a node stopped unexpectedly; see the output above and $NODES_DIR/sealer.log"
