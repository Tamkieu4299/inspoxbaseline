#!/usr/bin/env bash
# Snapshot production SQLite + MinIO on the VPS and download to this Mac.
#
#   bash deploy/pull-production-backup.sh              # export on server + download
#   bash deploy/pull-production-backup.sh --skip-export  # download existing server backup only
#
# Output (gitignored): deploy/backup-from-production/<UTC-timestamp>/
#
# Requires: sshpass, deploy/vps.credentials
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$DIR/.." && pwd)"
CRED="$ROOT/deploy/vps.credentials"
SKIP_EXPORT=0

for arg in "$@"; do
  case "$arg" in
    --skip-export) SKIP_EXPORT=1 ;;
    -h | --help)
      sed -n '1,12p' "$0"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg (try --help)" >&2
      exit 1
      ;;
  esac
done

die() {
  echo "ERROR: $*" >&2
  exit 1
}

[ -f "$CRED" ] || die "Missing $CRED (copy deploy/vps.credentials.example)"
# shellcheck disable=SC1090
source "$CRED"
: "${VPS_HOST:?}"
: "${VPS_USER:?}"
: "${VPS_PASSWORD:?}"
VPS_INSTALL_DIR="${VPS_INSTALL_DIR:-/root/inspo}"

command -v sshpass >/dev/null 2>&1 || die "Install sshpass: brew install hudochenkov/sshpass/sshpass"

STAMP="$(date -u +"%Y-%m-%dT%H%M%SZ")"
DEST="${BACKUP_DEST:-$DIR/backup-from-production/$STAMP}"
REMOTE_BACKUP="$VPS_INSTALL_DIR/deploy/backup"

export SSHPASS="$VPS_PASSWORD"
ssh() {
  sshpass -e ssh -o StrictHostKeyChecking=no -o ConnectTimeout=30 "${VPS_USER}@${VPS_HOST}" "$@"
}
scp_from() {
  sshpass -e scp -o StrictHostKeyChecking=no "${VPS_USER}@${VPS_HOST}:$1" "$2"
}

echo "→ VPS ${VPS_USER}@${VPS_HOST} (${VPS_INSTALL_DIR})"

if [ "$SKIP_EXPORT" -eq 0 ]; then
  echo "→ Running export-data.sh on server (consistent SQLite snapshot + MinIO tar)..."
  ssh "cd '$VPS_INSTALL_DIR' && bash deploy/export-data.sh" || {
    echo "Remote export reported an error (often verify-backup on VPS without sqlite3)."
    echo "Checking remote backup files anyway..."
    ssh "test -s '$REMOTE_BACKUP/inspo.db' && test -s '$REMOTE_BACKUP/minio-data.tar.gz'" \
      || die "Remote backup missing after export — fix VPS export-data.sh (git pull) and retry."
  }
else
  echo "→ Skipping remote export (using files already in $REMOTE_BACKUP)"
fi

for f in inspo.db minio-data.tar.gz manifest.json; do
  ssh "test -f '$REMOTE_BACKUP/$f'" || die "Remote missing $REMOTE_BACKUP/$f — run without --skip-export"
done

mkdir -p "$DEST"
echo "→ Downloading to $DEST (MinIO archive can be large; this may take several minutes)..."
scp_from "$REMOTE_BACKUP/inspo.db" "$DEST/inspo.db"
scp_from "$REMOTE_BACKUP/manifest.json" "$DEST/manifest.json"
scp_from "$REMOTE_BACKUP/minio-data.tar.gz" "$DEST/minio-data.tar.gz"

# Convenience symlink to latest
LATEST_LINK="$DIR/backup-from-production/latest"
rm -f "$LATEST_LINK"
ln -s "$STAMP" "$LATEST_LINK"

echo
echo "Downloaded:"
ls -lh "$DEST"
echo
if [ -f "$DIR/verify-backup.sh" ] && command -v sqlite3 >/dev/null 2>&1; then
  BACKUP="$DEST" bash "$DIR/verify-backup.sh" && echo "Local verify: OK"
else
  echo "Tip: install sqlite3 locally and run: BACKUP='$DEST' bash deploy/verify-backup.sh"
fi
echo
echo "Save a copy outside the repo (Time Machine, cloud drive, external disk)."
echo
echo "Debug locally with production data:"
echo "  bash deploy/restore-production-snapshot.sh"
echo "  # or: bash deploy/restore-production-snapshot.sh '$DEST'"
echo "Then open storefront (e.g. http://127.0.0.1:3001 for baseline) against restored DB + media."