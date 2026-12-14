#!/usr/bin/env bash
# Validación estática y unitaria. No requiere privilegios ni red.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

fail=0

echo "== Sintaxis de scripts =="
while IFS= read -r script; do
    if bash -n "$script"; then
        echo "OK  $script"
    else
        echo "FAIL $script"
        fail=1
    fi
done < <(find scripts repositories/scripts iso -name '*.sh' -type f | sort)

echo "== Python =="
python3 -m compileall -q packages/tools/zankouria-cli/zankourialib tests/unit scripts/test-iso.py
python3 -m unittest discover -s tests/unit -q

echo "== PKGBUILDs =="
while IFS= read -r pkgbuild; do
    dir="$(dirname "$pkgbuild")"
    if ( cd "$dir" && makepkg --printsrcinfo >/dev/null ); then
        echo "OK  $pkgbuild"
    else
        echo "FAIL $pkgbuild"
        fail=1
    fi
done < <(find packages -name PKGBUILD | sort)

echo "== Claves privadas en el repositorio =="
if grep -rIl 'BEGIN PGP PRIVATE KEY' . --exclude-dir=.git --exclude-dir=out \
        --exclude=validate-packages.sh 2>/dev/null; then
    echo "FAIL: clave privada detectada"
    fail=1
else
    echo "OK: sin claves privadas"
fi

echo "== shellcheck (opcional) =="
if command -v shellcheck >/dev/null 2>&1; then
    shellcheck -S warning scripts/*.sh repositories/scripts/*.sh iso/build.sh || fail=1
else
    echo "SKIP: shellcheck no instalado"
fi

if [ "$fail" -ne 0 ]; then
    echo "Validación con errores" >&2
    exit 1
fi
echo "Validación correcta"
