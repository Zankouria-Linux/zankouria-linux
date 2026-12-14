#!/usr/bin/env bash
# Genera el repositorio pacman y firma paquetes y base de datos.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$ROOT/out/repo/x86_64"
PKGS="$ROOT/out/packages"

if [ ! -f "$ROOT/out/zankouria-dev-key.env" ]; then
    echo "Falta out/zankouria-dev-key.env. Ejecuta repositories/scripts/make-dev-key.sh" >&2
    exit 1
fi
# shellcheck disable=SC1091
source "$ROOT/out/zankouria-dev-key.env"
export GNUPGHOME="$ZANKOURIA_KEYRING_DIR"

mkdir -p "$REPO"
cp -f "$PKGS"/*.pkg.tar.zst "$REPO"/
if compgen -G "$PKGS/*.sig" >/dev/null; then
    cp -f "$PKGS"/*.sig "$REPO"/
fi

if [ ! -f "$REPO"/zankouria.db.tar.zst ]; then
    repo-add "$REPO/zankouria.db.tar.zst" >/dev/null
fi

mapfile -t packages < <(find "$REPO" -maxdepth 1 -name '*.pkg.tar.zst' | sort)
repo-add --sign --key "$ZANKOURIA_DEV_KEY" "$REPO/zankouria.db.tar.zst" "${packages[@]}"

rm -f "$REPO"/*.old "$REPO"/*.old.sig
echo "Repositorio generado en $REPO"
ls -la "$REPO"
