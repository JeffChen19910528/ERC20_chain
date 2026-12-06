#!/bin/bash
# Delete one user account (keystore file and stored password). Irreversible.
source "$(dirname "$0")/lib.sh"

require jq

mapfile -t accounts < <(user_accounts)
[ "${#accounts[@]}" -gt 0 ] || die "no user accounts"

for i in "${!accounts[@]}"; do
    echo "$((i + 1))) 0x${accounts[$i]%%$'\t'*}"
done

read -rp "Number of the account to delete: " choice
[[ $choice =~ ^[1-9][0-9]*$ ]] && ((choice <= ${#accounts[@]})) || die "invalid selection"

IFS=$'\t' read -r address key_file <<<"${accounts[$((choice - 1))]}"
read -rp "Permanently delete the key of 0x$address? Type 'yes': " confirm
[ "$confirm" = "yes" ] || die "aborted"

rm -f -- "$key_file" "$SECRETS_DIR/$address.pass"
echo "Deleted 0x$address. Its genesis balance stays on chain until ./init.sh --reset."
