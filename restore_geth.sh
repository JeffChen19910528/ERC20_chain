#!/bin/bash
# Restore a backup made by backup_geth.sh. Current data is moved aside, not
# overwritten.
source "$(dirname "$0")/lib.sh"

BACKUP_DIR=${BACKUP_DIR:-$HOME/backup}

! node_running || die "stop geth first"

shopt -s nullglob
backups=("$BACKUP_DIR"/*.tar.gz)
shopt -u nullglob
[ "${#backups[@]}" -gt 0 ] || die "no backups in $BACKUP_DIR"

for i in "${!backups[@]}"; do
    echo "[$i] ${backups[$i]}"
done
read -rp "Number of the backup to restore: " choice
[[ $choice =~ ^(0|[1-9][0-9]*)$ ]] && ((choice < ${#backups[@]})) || die "invalid selection"
backup=${backups[$choice]}

# Refuse archives that could write outside data/ and secrets/, including
# through links.
listing=$(tar -tzf "$backup") || die "cannot read $backup"
if grep -qvE "^($DATA_DIR|$SECRETS_DIR)(/|$)" <<<"$listing" || grep -qE '(^|/)\.\.(/|$)' <<<"$listing"; then
    die "archive has unexpected paths; not restoring"
fi
details=$(tar -tvzf "$backup") || die "cannot read $backup"
if grep -qvE '^[-d]' <<<"$details"; then
    die "archive contains links or special files; not restoring"
fi

staging=$(mktemp -d "$PWD/.restore.XXXXXX")
trap 'rm -rf "$staging"' EXIT
tar -xzf "$backup" -C "$staging"

stamp=$(date +%Y%m%d%H%M%S)
for dir in "$DATA_DIR" "$SECRETS_DIR"; do
    [ -d "$staging/$dir" ] || continue
    [ ! -e "$dir" ] || mv "$dir" "$dir.before-restore-$stamp"
    mv "$staging/$dir" "$dir"
done

echo "Restored from $backup (previous folders kept as *.before-restore-$stamp)"
