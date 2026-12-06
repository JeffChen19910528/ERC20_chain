"""Write-path load test: ERC20 transfers against a local test chain.

--signing node   node-unlocked account, one eth_sendTransaction per transfer
                 (how the original project worked)
--signing local  keystore account signed locally, pipelined via txsender

    python tests/stress_test.py --signing local --count 3000
"""

import argparse
import json
import os
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "python"))
import chain  # noqa: E402
from txsender import TxSender  # noqa: E402

TRANSFER_GAS = 90_000


def percentile(values, pct):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * pct / 100))]


def node_wait(web3, hashes, on_mined, timeout):
    """Block-scanning confirmation for the node-signing mode."""
    pending = set(hashes)
    block = max(0, web3.eth.block_number - 200)
    deadline = time.monotonic() + timeout
    while pending and time.monotonic() < deadline:
        head = web3.eth.block_number
        while block <= head:
            for tx_hash in web3.eth.get_block(block)["transactions"]:
                key = "0x" + bytes(tx_hash).hex()
                if key in pending:
                    pending.remove(key)
                    on_mined(key)
            block += 1
        time.sleep(0.1)
    return pending


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rpc", default="http://127.0.0.1:8545")
    parser.add_argument("--artifact", default=os.path.join("build", "MyToken.json"))
    parser.add_argument("--signing", choices=["node", "local"], default="local")
    parser.add_argument("--count", type=int, default=3000, help="transfers in the burst phase")
    parser.add_argument("--sequential", type=int, default=20, help="send-and-wait transfers")
    parser.add_argument("--workers", type=int, default=32, help="client threads in node mode")
    parser.add_argument("--timeout", type=int, default=600)
    args = parser.parse_args()

    web3 = chain.get_web3(args.rpc)
    with open(args.artifact) as f:
        artifact = json.load(f)
    token = web3.eth.contract(address=artifact["address"], abi=artifact["abi"])

    if args.signing == "local":
        account = chain.load_account(0)
        sender = TxSender(web3, account, rpc_url=args.rpc)
        source = account.address
    else:
        source = web3.eth.accounts[0]

    def recipients(n):
        return [web3.eth.account.create().address for _ in range(n)]

    def calls(n):
        return [token.functions.transfer(to, 1) for to in recipients(n)]

    # Phase 1: one at a time, as the demo scripts do.
    latencies = []
    for call in calls(args.sequential):
        start = time.monotonic()
        if args.signing == "local":
            sender.transact(call, gas=TRANSFER_GAS, timeout=args.timeout)
        else:
            web3.eth.wait_for_transaction_receipt(call.transact({"from": source, "gas": TRANSFER_GAS}),
                                                  timeout=args.timeout, poll_latency=0.1)
        latencies.append(time.monotonic() - start)
    if latencies:
        print(f"sequential  n={len(latencies)} mean={statistics.mean(latencies):.2f}s "
              f"p95={percentile(latencies, 95):.2f}s max={max(latencies):.2f}s "
              f"throughput={len(latencies) / sum(latencies):.1f} tx/s")

    # Phase 2: burst.
    burst = calls(args.count)
    mined_at, errors = {}, []

    def on_mined(tx_hash):
        mined_at[tx_hash] = time.monotonic()

    start = time.monotonic()
    if args.signing == "local":
        hashes = sender.send_many(burst, gas=TRANSFER_GAS)
        submitted = time.monotonic()
        receipts = sender.wait_many(hashes, timeout=args.timeout, on_mined=on_mined)
        reverted = sum(1 for r in receipts if int(r["status"], 16) != 1)
        missing = 0
    else:
        def submit(call):
            try:
                return "0x" + bytes(call.transact({"from": source, "gas": TRANSFER_GAS})).hex()
            except Exception as exc:  # a load test records failures and carries on
                errors.append(str(exc))
                return None

        with ThreadPoolExecutor(args.workers) as pool:
            hashes = [h for h in pool.map(submit, burst) if h]
        submitted = time.monotonic()
        missing = len(node_wait(web3, hashes, on_mined, args.timeout))
        reverted = sum(1 for h in list(mined_at)[:200] if web3.eth.get_transaction_receipt(h)["status"] != 1)

    if not mined_at:
        sys.exit(f"burst: nothing was mined; errors={errors[:3]}")
    total = max(mined_at.values()) - start
    waits = [t - start for t in mined_at.values()]
    print(f"burst       n={args.count} mined={len(mined_at)} rejected={len(errors)} unmined={missing} reverted={reverted}")
    print(f"            submit={submitted - start:.1f}s ({len(hashes) / (submitted - start):.0f} tx/s) "
          f"all-mined={total:.1f}s throughput={len(mined_at) / total:.1f} tx/s")
    print(f"            confirm latency p50={percentile(waits, 50):.1f}s p95={percentile(waits, 95):.1f}s "
          f"p99={percentile(waits, 99):.1f}s")
    if errors:
        print(f"            first error: {errors[0][:200]}")
    sys.exit(1 if errors or missing or reverted else 0)


if __name__ == "__main__":
    main()
