#!/usr/bin/env bash
# Atajo de compatibilidad: la construcción real está en scripts/build-iso.sh.
set -euo pipefail
exec "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/scripts/build-iso.sh" "$@"
