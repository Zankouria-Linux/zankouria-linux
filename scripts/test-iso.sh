#!/usr/bin/env bash
# Arranca la ISO en QEMU y recoge evidencia. No certifica GPU física.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ISO="$(find "$ROOT/out/iso" -maxdepth 1 -name '*.iso' | head -1)"
LOG="$ROOT/out/logs"
mkdir -p "$LOG"

if [ -z "$ISO" ]; then
    echo "No hay ISO en out/iso" >&2
    exit 1
fi
if ! command -v qemu-system-x86_64 >/dev/null 2>&1; then
    echo "QEMU no disponible: prueba bloqueada" >&2
    exit 1
fi

ACCEL="tcg"
if [ -w /dev/kvm ]; then
    ACCEL="kvm"
fi

SERIAL="$LOG/qemu-serial.log"
MON="$LOG/qemu-monitor.sock"
rm -f "$SERIAL" "$MON"

timeout 150 qemu-system-x86_64 \
    -name aion-live-test \
    -m 4096 -smp 2 \
    -machine q35,accel="$ACCEL" \
    -drive file="$ROOT/out/iso-test-disk.qcow2",if=virtio,format=qcow2 \
    -cdrom "$ISO" \
    -boot d \
    -display none \
    -vnc 127.0.0.1:1 \
    -serial "file:$SERIAL" \
    -monitor "unix:$MON,server,nowait" \
    >/dev/null 2>&1 || true

echo "== Serial (últimas líneas) =="
tail -30 "$SERIAL" 2>/dev/null || echo "sin log serial"
echo
echo "Resultado: revisar $SERIAL. Estados válidos: Passed, Failed, Blocked, Not Tested."
