#!/usr/bin/env bash
# Copy a pulled production snapshot into deploy/backup/ and restore local Docker volumes.
#
#   bash deploy/restore-production-snapshot.sh
#   bash deploy/restore-production-snapshot.sh deploy/backup-from-production/2025-01-01T120000Z
#
# Same as restore-from-backup.sh but source is a backup-from-production folder.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$DIR/.." && pwd)"
YES=false
SNAPSHOT=""

for arg in "$@"; do
  case "$arg" in
    --yes | -y) YES=true ;;
    -h | --help)
      sed -n '1,8p' "$0"
      exit 0
      ;;
    *)
      if [ -n "$SNAPSHOT" ]; then
        echo "Unknown argument: $arg" >&2
        exit 1
      fi
      SNAPSHOT="$arg"
      ;;
  esac
done

if [ -z "$SNAPSHOT" ]; then
  if [ -L "$DIR/backup-from-production/latest" ]; then
    SNAPSHOT="$(cd "$DIR/backup-from-production/latest" && pwd)"
  else
    echo "ERROR: No snapshot path and no deploy/backup-from-production/latest" >&2
    echo "Run: bash deploy/pull-production-backup.sh" >&2
    exit 1
  fi
elif [ ! -d "$SNAPSHOT" ]; then
  SNAPSHOT="$DIR/$SNAPSHOT"
fi

[ -f "$SNAPSHOT/inspo.db" ] && [ -f "$SNAPSHOT/minio-data.tar.gz" ] || {
  echo "ERROR: Snapshot missing inspo.db or minio-data.tar.gz: $SNAPSHOT" >&2
  exit 1
}

echo "Using snapshot: $SNAPSHOT"
mkdir -p "$DIR/backup"
cp -f "$SNAPSHOT/inspo.db" "$DIR/backup/inspo.db"
cp -f "$SNAPSHOT/minio-data.tar.gz" "$DIR/backup/minio-data.tar.gz"
[ -f "$SNAPSHOT/manifest.json" ] && cp -f "$SNAPSHOT/manifest.json" "$DIR/backup/manifest.json"

if [ "$YES" = true ]; then
  exec bash "$DIR/restore-from-backup.sh" --yes
fi

echo "Copied into deploy/backup/. Next: bash deploy/restore-from-backup.sh"
echo "(Wipes local Docker volumes and loads production DB + media.)"