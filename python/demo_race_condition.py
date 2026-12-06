"""Demo: ten transfers racing for one allowance of a single transfer.

On VulnerableToken.unsafeTransferFrom all ten succeed; on MyToken.transferFrom
exactly one does, with no lock needed. Requires: python python/deploy.py --demo
"""

from chain import get_web3, load_account, load_contract
from txsender import TxSender

ATTEMPTS = 10
AMOUNT = 100
GAS = 120_000  # fixed: calls that are expected to revert cannot be estimated


def race(web3, token, function_name, owner, attacker, recipient):
    TxSender(web3, owner).transact(token.functions.approve(attacker.address, AMOUNT))
    before = token.functions.balanceOf(recipient.address).call()

    # Submitted together, so they compete inside the same block(s).
    sender = TxSender(web3, attacker)
    call = token.functions[function_name](owner.address, recipient.address, AMOUNT)
    receipts = sender.wait_many(sender.send_many([call] * ATTEMPTS, gas=GAS))

    succeeded = sum(int(r["status"], 16) for r in receipts)
    moved = token.functions.balanceOf(recipient.address).call() - before
    print(f"{function_name}: {succeeded}/{ATTEMPTS} succeeded, {moved} units moved (approved: {AMOUNT})")


def main():
    web3 = get_web3()
    owner, attacker, recipient = (load_account(i) for i in range(3))

    race(web3, load_contract(web3, "VulnerableToken"), "unsafeTransferFrom", owner, attacker, recipient)
    race(web3, load_contract(web3, "MyToken"), "transferFrom", owner, attacker, recipient)


if __name__ == "__main__":
    main()
