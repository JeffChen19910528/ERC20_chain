"""Shared Web3 connection, account and contract-loading helpers."""

import getpass
import json
import os
from functools import lru_cache

from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

import config


def get_web3(rpc_url=None):
    url = rpc_url or config.RPC_URL
    web3 = Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": 60}))
    # Clique block headers carry the seal in extraData.
    web3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    if not web3.is_connected():
        raise ConnectionError(f"Failed to connect to the Ethereum node at {url}")
    return web3


@lru_cache(maxsize=None)
def user_keystores():
    """(address, keystore path) of every user account, oldest first."""
    accounts = []
    for name in sorted(os.listdir(config.KEYSTORE_DIR)):
        path = os.path.join(config.KEYSTORE_DIR, name)
        with open(path) as f:
            accounts.append((json.load(f)["address"], path))
    return tuple(accounts)


@lru_cache(maxsize=None)
def load_account(index):
    """Decrypt the index-th user account for local signing.

    The password comes from secrets/<address>.pass if present, otherwise it is
    prompted for. Decryption is deliberately slow (scrypt), hence the cache.
    """
    accounts = user_keystores()
    if not 0 <= index < len(accounts):
        raise IndexError(f"Account #{index} requested but only {len(accounts)} user account(s) exist")
    address, path = accounts[index]

    password_file = os.path.join(config.SECRETS_DIR, f"{address}.pass")
    if os.path.exists(password_file):
        with open(password_file) as f:
            password = f.read().rstrip("\r\n")
    else:
        password = getpass.getpass(f"Password for 0x{address}: ")

    with open(path) as f:
        keystore = json.load(f)
    web3 = Web3()
    return web3.eth.account.from_key(web3.eth.account.decrypt(keystore, password))


@lru_cache(maxsize=None)
def _artifact(contract_name):
    path = os.path.join(config.BUILD_DIR, f"{contract_name}.json")
    if not os.path.exists(path):
        raise FileNotFoundError(f"{path} not found; run: python python/deploy.py")
    with open(path) as f:
        return json.load(f)


def load_contract(web3, contract_name=None):
    artifact = _artifact(contract_name or config.CONTRACT_NAME)
    if not web3.eth.get_code(artifact["address"]):
        raise RuntimeError("No contract at the saved address (chain was reset?); redeploy with python/deploy.py")
    return web3.eth.contract(address=artifact["address"], abi=artifact["abi"])
