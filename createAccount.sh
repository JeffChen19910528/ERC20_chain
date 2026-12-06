#!/bin/bash
# Create one user account.
#   ./createAccount.sh             store the password in secrets/ for the scripts
#   ./createAccount.sh --no-save   don't store it; Python scripts will prompt
source "$(dirname "$0")/lib.sh"

save=1
[ "${1:-}" = "--no-save" ] && save=0

require_geth
ensure_dirs

if [ -t 0 ]; then
    read -rsp "password (min 8 characters): " password
    echo
    read -rsp "repeat password: " repeat
    echo
    [ "$password" = "$repeat" ] || die "passwords do not match"
else
    IFS= read -r password || true
fi
[ "${#password}" -ge 8 ] || die "password must be at least 8 characters"

pass_file=$(mktemp "$SECRETS_DIR/.new.XXXXXX")
trap 'rm -f "$pass_file"' EXIT
printf '%s' "$password" >"$pass_file"
address=$(new_account "$KEYSTORE_DIR" "$pass_file")
if [ "$save" -eq 1 ]; then
    mv "$pass_file" "$SECRETS_DIR/$address.pass"
fi

echo "Created account 0x$address"
if chain_initialised; then
    echo "The chain already exists: fund this account with a transfer, or rebuild with ./init.sh --reset"
fi
