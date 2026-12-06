"""Central configuration for the Python scripts.

All values can be overridden with environment variables so the scripts work
against different chains/paths without editing code.
"""

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _path(variable, *default):
    return os.environ.get(variable, os.path.join(ROOT, *default))


RPC_URL = os.environ.get("ETH_RPC_URL", "http://127.0.0.1:8545")
KEYSTORE_DIR = _path("KEYSTORE_DIR", "data", "keystore")
SECRETS_DIR = _path("SECRETS_DIR", "secrets")
BUILD_DIR = _path("BUILD_DIR", "build")
CONTRACT_NAME = os.environ.get("CONTRACT_NAME", "MyToken")
