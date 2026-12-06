"""Decrypt a geth keystore file into a raw private key.

The password is read with getpass. The key is only revealed when asked for:
--show prints it, --output writes it to a new owner-only file.
"""

import argparse
import getpass
import os
import sys

from web3 import Web3

import config


def choose_keystore_file(keystore_dir):
    files = sorted(f for f in os.listdir(keystore_dir) if os.path.isfile(os.path.join(keystore_dir, f)))
    if not files:
        sys.exit(f"No keystore files found in {keystore_dir}")

    print("Keystore files:")
    for idx, name in enumerate(files, start=1):
        print(f"{idx}. {name}")

    choice = input("Select a keystore file by number: ").strip()
    if not choice.isdigit() or not 1 <= int(choice) <= len(files):
        sys.exit("Invalid selection")
    return os.path.join(keystore_dir, files[int(choice) - 1])


def write_private_file(path, content):
    # O_EXCL: never overwrite, and never follow a pre-planted link.
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as f:
        f.write(content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keystore-dir", default=config.KEYSTORE_DIR, help="Folder to pick a keystore file from")
    parser.add_argument("--keystore-file", help="Path to a specific keystore file (skips the interactive picker)")
    parser.add_argument("--show", action="store_true", help="Print the private key to the terminal")
    parser.add_argument("--output", help="Save the private key to this new file (owner read/write only)")
    args = parser.parse_args()

    if not args.show and not args.output:
        parser.error("nothing to do: pass --show and/or --output FILE")

    keystore_path = args.keystore_file or choose_keystore_file(args.keystore_dir)
    with open(keystore_path) as f:
        keystore = f.read()

    try:
        private_key = Web3().eth.account.decrypt(keystore, getpass.getpass("Keystore password: "))
    except ValueError as exc:
        sys.exit(f"Error: {exc}")

    if args.output:
        write_private_file(args.output, Web3.to_hex(private_key))
        print(f"Private key saved to {args.output}")
    if args.show:
        print(f"Private key: {Web3.to_hex(private_key)}")


if __name__ == "__main__":
    main()
