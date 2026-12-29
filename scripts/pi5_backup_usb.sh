#!/usr/bin/env bash
# BharatAI Pro — Offline AES-256 (PBKDF2 100k) SQLite USB Backup + 7-Day Rotation
# Follows: Code-on-GitHub, Data-Offline & USB Health Safety Rules

set -euo pipefail

DATA_DIR="${BHARATAI_DATA_DIR:-/home/pi/bharatai_data}"
USB_MOUNT="${USB_MOUNT:-/mnt/usb_backup}"
LOCAL_BACKUP_DIR="${LOCAL_BACKUP_DIR:-/home/pi/bharatai_backups}"
PASS_FILE="${PASS_FILE:-/home/pi/bharatai/.backup_pass}"
RETENTION_DAYS=7
TS="$(date +%Y%m%d_%H%M%S)"
WORK_DIR="$(mktemp -d /tmp/bharatai_bk_XXXXXX)"

cleanup() { rm -rf "$WORK_DIR"; }
trap cleanup EXIT

mkdir -p "$LOCAL_BACKUP_DIR" "$LOCAL_BACKUP_DIR/quarantine"

if [ ! -f "$PASS_FILE" ]; then
    echo "[ERROR] Password file missing: $PASS_FILE"
    exit 1
fi

echo "[1/5] Performing SQLite online .backup & integrity_check..."
FOUND_DB=0
for db in "$DATA_DIR"/*.db; do
    [ -e "$db" ] || continue
    FOUND_DB=1
    base="$(basename "$db")"
    sqlite3 "$db" ".backup '$WORK_DIR/$base'"
    check="$(sqlite3 "$WORK_DIR/$base" "PRAGMA integrity_check;")"
    if [ "$check" != "ok" ]; then
        echo "[ERROR] Integrity check failed for $base: $check"
        exit 1
    fi
done

if [ "$FOUND_DB" -eq 0 ]; then
    echo "[WARN] No .db files found in $DATA_DIR"
    exit 0
fi

echo "[2/5] Creating compressed archive & AES-256-CBC (PBKDF2 100,000 iter)..."
ARCHIVE_TAR="$WORK_DIR/bharatai_${TS}.tar.gz"
ARCHIVE_ENC="$LOCAL_BACKUP_DIR/bharatai_${TS}.tar.gz.enc"
tar -czf "$ARCHIVE_TAR" -C "$WORK_DIR" .

openssl enc -aes-256-cbc -salt -pbkdf2 -iter 100000 \
    -in "$ARCHIVE_TAR" -out "$ARCHIVE_ENC" -pass "file:$PASS_FILE"

echo "[3/5] Generating SHA256 checksum..."
(cd "$LOCAL_BACKUP_DIR" && sha256sum "$(basename "$ARCHIVE_ENC")" > "${ARCHIVE_ENC}.sha256")

echo "[4/5] Checking USB mount health ($USB_MOUNT)..."
if mountpoint -q "$USB_MOUNT" && touch "$USB_MOUNT/.write_test" 2>/dev/null; then
    rm -f "$USB_MOUNT/.write_test"
    cp "$ARCHIVE_ENC" "$USB_MOUNT/"
    cp "${ARCHIVE_ENC}.sha256" "$USB_MOUNT/"
    sync
    echo "[OK] Synced encrypted backup to USB: $USB_MOUNT"

    echo "[5/5] Applying ${RETENTION_DAYS}-day rotation on USB & local..."
    find "$USB_MOUNT" -maxdepth 1 -name "bharatai_*.tar.gz.enc*" -mtime +$RETENTION_DAYS -delete
else
    echo "[WARN] USB not mounted or read-only! Backup saved safely in local dir: $LOCAL_BACKUP_DIR"
fi

find "$LOCAL_BACKUP_DIR" -maxdepth 1 -name "bharatai_*.tar.gz.enc*" -mtime +$RETENTION_DAYS -delete
echo "[DONE] Backup complete: $(basename "$ARCHIVE_ENC")"
