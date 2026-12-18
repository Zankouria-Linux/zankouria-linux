#!/usr/bin/env bash
# Arranca la ISO en QEMU y verifica el live endurecido (sin root serial):
# ausencia de prompt root por consola y pantalla gráfica real vía QMP.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec python3 "$ROOT/scripts/test-iso.py" "$@"
