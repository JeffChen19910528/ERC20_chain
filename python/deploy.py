"""Compile and deploy the contracts, writing build/<Name>.json (abi + address).

    python python/deploy.py          MyToken
    python python/deploy.py --demo   also the intentionally VulnerableToken
"""

import argparse
import json
import os

import solcx

import chain
import config
from txsender import TxSender

SOLC_VERSION = "0.8.26"
EVM_VERSION = "london"  # newest fork a Clique chain on geth 1.13 supports
SOURCES = {
    "MyToken": os.path.join("contracts", "MyToken.sol"),
    "VulnerableToken": os.path.join("contracts", "demo", "VulnerableToken.sol"),
}


def compile_contracts(names):
    openzeppelin = os.path.join(config.ROOT, "node_modules", "@openzeppelin")
    if not os.path.isdir(openzeppelin):
        raise FileNotFoundError("OpenZeppelin is missing; run: npm ci")
    solcx.install_solc(SOLC_VERSION)
    compiled = solcx.compile_files(
        [os.path.join(config.ROOT, SOURCES[name]) for name in names],
        output_values=["abi", "bin"],
        import_remappings={"@openzeppelin/": openzeppelin.replace(os.sep, "/") + "/"},
        allow_paths=[config.ROOT],
        evm_version=EVM_VERSION,
        optimize=True,
        optimize_runs=200,
        solc_version=SOLC_VERSION,
    )
    by_name = {key.rsplit(":", 1)[1]: value for key, value in compiled.items()}
    return {name: by_name[name] for name in names}


def deploy(web3, sender, names):
    os.makedirs(config.BUILD_DIR, exist_ok=True)
    deployed = {}
    for name, output in compile_contracts(names).items():
        constructor = web3.eth.contract(abi=output["abi"], bytecode=output["bin"]).constructor()
        receipt = sender.transact(constructor)
        address = web3.to_checksum_address(receipt["contractAddress"])
        with open(os.path.join(config.BUILD_DIR, f"{name}.json"), "w") as f:
            json.dump({"address": address, "abi": output["abi"]}, f, indent=2)
        deployed[name] = web3.eth.contract(address=address, abi=output["abi"])
    return deployed


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--demo", action="store_true", help="also deploy the intentionally vulnerable token")
    args = parser.parse_args()

    web3 = chain.get_web3()
    sender = TxSender(web3, chain.load_account(0))
    names = ["MyToken", "VulnerableToken"] if args.demo else ["MyToken"]
    for name, contract in deploy(web3, sender, names).items():
        print(f"{name} deployed at {contract.address}")


if __name__ == "__main__":
    main()
