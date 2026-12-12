#!/bin/bash
set -euo pipefail
umask 077
cd /opt/tableup
: "${DEST:?encrypted offsite mount required}" "${RECIPIENT:?age public key required}" "${KEEP_DAYS:?approved retention required}"
mountpoint -q "$DEST"
[[ "$KEEP_DAYS" =~ ^[1-9][0-9]*$ ]]
dc() { docker compose --env-file deploy/.env "$@"; }
name=tableup-$(date -u +%Y%m%dT%H%M%SZ)
tmp="/state/$name.db"
trap 'dc exec -T api rm -f "$tmp"' EXIT
dc exec -T api python -m app.backup /state/tableup.db "$tmp"
dc exec -T api cat "$tmp" | age -r "$RECIPIENT" -o "$DEST/$name.age.part"
mv "$DEST/$name.age.part" "$DEST/$name.age"
find "$DEST" -maxdepth 1 -type f -name 'tableup-????????T??????Z.age' -mtime "+$KEEP_DAYS" -delete
