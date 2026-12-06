"""Locally signed, pipelined transaction submission.

Sending one transaction and waiting for its receipt costs a full block per
transaction. This module keeps the nonce locally, signs N transactions up
front, submits them in JSON-RPC batches and confirms them by reading each new
block once:

    round trips to submit   N / BATCH_SIZE
    work to confirm         O(N + blocks), instead of O(N * polls)
"""

import threading
import time

import requests
from web3 import Web3

import config

BATCH_SIZE = 100  # must not exceed geth's --rpc.batch-request-limit (start.sh)
GAS_MARGIN = 30_000
PRIORITY_FEE = 10**9
POLL_SECONDS = 0.1
INDEXING_TIMEOUT = 30


class RpcError(RuntimeError):
    pass


def _chunks(items, size=BATCH_SIZE):
    for start in range(0, len(items), size):
        yield items[start:start + size]


class TxSender:
    """Signs and submits the transactions of one account. Thread safe, but only
    one TxSender (or process) should send for an account at a time."""

    def __init__(self, web3, account, rpc_url=None):
        self.web3 = web3
        self.account = account
        self.rpc_url = rpc_url or config.RPC_URL
        self.chain_id = web3.eth.chain_id
        self._session = requests.Session()
        self._lock = threading.Lock()
        self._nonce = None
        self._head_before = {}  # tx hash -> chain head just before it was sent

    def _post(self, body):
        """POST one batch, retrying while geth is still indexing new blocks."""
        deadline = time.monotonic() + INDEXING_TIMEOUT
        while True:
            response = self._session.post(self.rpc_url, json=body, timeout=60)
            response.raise_for_status()
            replies = response.json()
            indexing = isinstance(replies, list) and any(
                "indexing is in progress" in r.get("error", {}).get("message", "") for r in replies)
            if not indexing or time.monotonic() > deadline:
                return replies
            time.sleep(POLL_SECONDS)

    def _batch(self, method, params_list):
        results = []
        for chunk in _chunks(params_list):
            body = [{"jsonrpc": "2.0", "id": i, "method": method, "params": p} for i, p in enumerate(chunk)]
            replies = self._post(body)
            if not isinstance(replies, list):
                raise RpcError(f"{method} batch rejected: {replies.get('error')}")
            for reply in sorted(replies, key=lambda r: r["id"]):
                if "error" in reply:
                    raise RpcError(f"{method} failed: {reply['error'].get('message')}")
                results.append(reply["result"])
        return results

    def _fees(self):
        base_fee = self.web3.eth.get_block("latest")["baseFeePerGas"]
        return {"maxFeePerGas": 2 * base_fee + PRIORITY_FEE, "maxPriorityFeePerGas": PRIORITY_FEE}

    def send_many(self, calls, gas=None):
        """Submit contract calls in order and return their transaction hashes.

        `gas` is applied to every call. When omitted it is estimated from the
        first call only, so pass it explicitly for a mix of different calls.
        """
        calls = list(calls)
        if not calls:
            return []
        if gas is None:
            gas = calls[0].estimate_gas({"from": self.account.address}) + GAS_MARGIN

        with self._lock:
            if self._nonce is None:
                self._nonce = self.web3.eth.get_transaction_count(self.account.address, "pending")
            fees = self._fees()
            signed = []
            for offset, call in enumerate(calls):
                tx = call.build_transaction({
                    "from": self.account.address,
                    "nonce": self._nonce + offset,
                    "gas": gas,
                    "chainId": self.chain_id,
                    **fees,
                })
                signed.append([Web3.to_hex(self.account.sign_transaction(tx).raw_transaction)])
            head = self.web3.eth.block_number
            try:
                hashes = self._batch("eth_sendRawTransaction", signed)
            except Exception:
                self._nonce = None  # some may have been accepted: re-read from the node
                raise
            self._nonce += len(calls)
            self._head_before.update((h.lower(), head) for h in hashes)
        return hashes

    def wait_many(self, hashes, timeout=120, on_mined=None):
        """Wait until every hash is mined and return the receipts in order.

        `on_mined(tx_hash)` is called as each transaction is first seen.
        """
        pending = {h.lower() for h in hashes}
        if not pending:
            return []
        deadline = time.monotonic() + timeout
        # None of them can be in a block that existed before it was sent.
        next_block = min(self._head_before.pop(h, -1) for h in pending) + 1

        while pending:
            head = self.web3.eth.block_number
            while next_block <= head and pending:
                for tx_hash in self.web3.eth.get_block(next_block)["transactions"]:
                    key = Web3.to_hex(tx_hash)
                    if key in pending:
                        pending.remove(key)
                        if on_mined:
                            on_mined(key)
                next_block += 1
            if pending:
                if time.monotonic() > deadline:
                    raise TimeoutError(f"{len(pending)} transaction(s) not mined after {timeout}s")
                time.sleep(POLL_SECONDS)

        return self._batch("eth_getTransactionReceipt", [[h] for h in hashes])

    def transact(self, call, gas=None, timeout=120):
        """Send a single call, wait for it, and raise if it reverted."""
        receipt = self.wait_many(self.send_many([call], gas=gas), timeout=timeout)[0]
        if int(receipt["status"], 16) != 1:
            raise RpcError(f"transaction {receipt['transactionHash']} reverted")
        return receipt
