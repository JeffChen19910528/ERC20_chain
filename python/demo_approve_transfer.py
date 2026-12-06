"""Demo: approve + transferFrom happy path, signed locally."""

from chain import get_web3, load_account, load_contract
from txsender import TxSender


def main():
    web3 = get_web3()
    token = load_contract(web3)

    alice, bob = load_account(0), load_account(1)
    amount = 10000

    TxSender(web3, alice).transact(token.functions.approve(bob.address, amount))
    TxSender(web3, bob).transact(token.functions.transferFrom(alice.address, bob.address, amount))

    print(f"Alice's balance: {token.functions.balanceOf(alice.address).call()}")
    print(f"Bob's balance: {token.functions.balanceOf(bob.address).call()}")


if __name__ == "__main__":
    main()
