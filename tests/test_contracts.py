"""Contract and node behaviour tests against a running local chain.

    python -m unittest discover -s tests
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "python"))
import chain  # noqa: E402
import config  # noqa: E402
import deploy  # noqa: E402
from txsender import RpcError, TxSender  # noqa: E402

MAX_UINT = 2**256 - 1
GAS = 120_000


class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web3 = chain.get_web3()
        cls.owner, cls.spender = chain.load_account(0), chain.load_account(1)
        cls.owner_tx = TxSender(cls.web3, cls.owner)
        cls.spender_tx = TxSender(cls.web3, cls.spender)
        original, config.BUILD_DIR = config.BUILD_DIR, tempfile.mkdtemp()
        try:
            cls.contracts = deploy.deploy(cls.web3, cls.owner_tx, ["MyToken", "VulnerableToken"])
        finally:
            config.BUILD_DIR = original
        cls.token = cls.contracts["MyToken"]

    def allowance(self):
        return self.token.functions.allowance(self.owner.address, self.spender.address).call()

    def pull(self, amount):
        return self.token.functions.transferFrom(self.owner.address, self.spender.address, amount)

    def approve(self, amount):
        self.owner_tx.transact(self.token.functions.approve(self.spender.address, amount))

    def test_allowance_is_spent_once_under_concurrency(self):
        self.approve(100)
        receipts = self.spender_tx.wait_many(self.spender_tx.send_many([self.pull(100)] * 10, gas=GAS))
        self.assertEqual(sum(int(r["status"], 16) for r in receipts), 1)
        self.assertEqual(self.allowance(), 0)

    def test_transfer_without_allowance_reverts(self):
        self.approve(0)
        with self.assertRaises(RpcError):
            self.spender_tx.transact(self.pull(1), gas=GAS)

    def test_infinite_allowance_is_not_decremented(self):
        self.approve(MAX_UINT)
        self.spender_tx.transact(self.pull(5))
        self.assertEqual(self.allowance(), MAX_UINT)

    def test_approve_if_unchanged(self):
        self.approve(50)
        cas = self.token.functions.approveIfUnchanged
        with self.assertRaises(RpcError):
            self.owner_tx.transact(cas(self.spender.address, 49, 70), gas=GAS)
        self.assertEqual(self.allowance(), 50)
        self.owner_tx.transact(cas(self.spender.address, 50, 70))
        self.assertEqual(self.allowance(), 70)

    def test_only_demo_token_has_the_unsafe_function(self):
        names = {item.get("name") for item in self.token.abi}
        self.assertNotIn("unsafeTransferFrom", names)
        self.assertIn("unsafeTransferFrom", {i.get("name") for i in self.contracts["VulnerableToken"].abi})

    def test_rpc_node_holds_no_key(self):
        self.assertEqual(self.web3.eth.accounts, [])

    def test_pipeline_recovers_after_a_rejected_batch(self):
        too_much_gas = 10**9
        with self.assertRaises(RpcError):
            self.owner_tx.send_many([self.token.functions.transfer(self.spender.address, 1)], gas=too_much_gas)
        self.owner_tx.transact(self.token.functions.transfer(self.spender.address, 1))


if __name__ == "__main__":
    unittest.main()
