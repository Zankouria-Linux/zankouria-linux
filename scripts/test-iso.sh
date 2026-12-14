#!/usr/bin/env bash
# Arranca la ISO en QEMU y verifica el sistema live por consola serie.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec python3 "$ROOT/scripts/test-iso.py" "$@"
