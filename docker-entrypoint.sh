#!/bin/bash
# Container start: on first run create $ACCOUNTS user accounts with random
# passwords (saved in secrets/), initialise the chain, then run the node.
source "$(dirname "$0")/lib.sh"

if ! chain_initialised; then
    ensure_dirs
    if [ -z "$(user_accounts)" ]; then
        for _ in $(seq "${ACCOUNTS:-3}"); do
            random_password | ./createAccount.sh
        done
    fi
    ./init.sh
fi

exec ./start.sh "$@"
