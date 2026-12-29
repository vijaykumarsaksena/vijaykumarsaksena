#!/usr/bin/env bash
# BharatAI Pro — Backup Go/No-Go Verification (--deep-decrypt)
set -euo pipefail

BACKUP_DIR="${1:-/mnt/usb_backup}"
PASS_FILE="${PASS_FILE:-/home/pi/bharatai/.backup_pass}"
TMP_VERIFY="$(mktemp -d /tmp/bharatai_verify_XXXXXX)"
trap 'rm -rf "$TMP_VERIFY"' EXIT

LATEST="$(ls -t "$BACKUP_DIR"/bharatai_*.tar.gz.enc 2>/dev/null | head -n 1 || true)"
if [ -z "$LATEST" ]; then
    echo "[NO-GO] No encrypted backup found in $BACKUP_DIR"
    exit 1
fi

echo "[CHECK] Verifying SHA256 for $(basename "$LATEST")..."
(cd "$BACKUP_DIR" && sha256sum -c "$(basename "$LATEST").sha256")

echo "[CHECK] Running deep decrypt test (PBKDF2 100,000 iter)..."
openssl enc -d -aes-256-cbc -pbkdf2 -iter 100000 \
    -in "$LATEST" -out "$TMP_VERIFY/test.tar.gz" -pass "file:$PASS_FILE"

tar -tzf "$TMP_VERIFY/test.tar.gz" >/dev/null
echo "[GO] Latest backup passed SHA256 + Deep Decrypt + Tar integrity check!"
