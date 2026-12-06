#!/bin/bash
# Back up the chain, keystore and secrets to $BACKUP_DIR (owner-readable only).
# The archive contains passwords: treat it like the keys themselves.
source "$(dirname "$0")/lib.sh"

BACKUP_DIR=${BACKUP_DIR:-$HOME/backup}

[ -d "$DATA_DIR" ] || die "$DATA_DIR does not exist"
! node_running || die "stop the nodes first, otherwise the copy of the database is inconsistent"

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
backup_file="$BACKUP_DIR/ethereum_backup_$(date +%Y%m%d%H%M%S).tar.gz"
tar -czf "$backup_file" --exclude='*.ipc' "$DATA_DIR" "$SECRETS_DIR"

echo "Backup saved to $backup_file"
