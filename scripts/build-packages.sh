#!/usr/bin/env bash
# Construye los paquetes Zankouria con makepkg. No instala nada en el host.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/out/packages"
PKGS="${ZANKOURIA_PACKAGES_DIR:-$ROOT/deps/zankouria-packages}"
BRANDING="${ZANKOURIA_BRANDING_DIR:-$ROOT/deps/zankouria-branding}"

for tree in "$PKGS" "$BRANDING"; do
    [ -d "$tree" ] || {
        echo "Falta $tree. Ejecuta make deps o define ZANKOURIA_PACKAGES_DIR/ZANKOURIA_BRANDING_DIR" >&2
        exit 1
    }
done

mkdir -p "$OUT"

mapfile -t dirs < <(find "$PKGS/packages" "$BRANDING/packages/branding" -name PKGBUILD -printf '%h\n' | sort)

if [ "${#dirs[@]}" -eq 0 ]; then
    echo "No se encontraron PKGBUILDs" >&2
    exit 1
fi

keyring_dir="$PKGS/packages/keyring/zankouria-keyring"
cleanup() { rm -f "$keyring_dir/zankouria-dev.gpg"; }
trap cleanup EXIT

for dir in "${dirs[@]}"; do
    name="$(basename "$dir")"
    if [ "$name" = "zankouria-keyring" ]; then
        if [ ! -f "$ROOT/out/zankouria-dev-key.gpg" ]; then
            echo "== $name: omitido (sin clave dev; ejecuta make-dev-key.sh)"
            continue
        fi
        cp "$ROOT/out/zankouria-dev-key.gpg" "$dir/zankouria-dev.gpg"
    fi

    echo "== Construyendo $name"
    ( cd "$dir" && makepkg --nodeps --noconfirm --cleanbuild --force )
    find "$dir" -maxdepth 1 -name '*.pkg.tar.zst' -exec mv -f {} "$OUT/" \;
    rm -rf "$dir/src" "$dir/pkg"
done

if [ -n "${ZANKOURIA_SIGN_KEY:-}" ]; then
    export GNUPGHOME="${ZANKOURIA_KEYRING_DIR:-$HOME/.zankouria-dev-keys}"
    for pkg in "$OUT"/*.pkg.tar.zst; do
        [ -e "$pkg.sig" ] && continue
        gpg --batch --yes --detach-sign --local-user "$ZANKOURIA_SIGN_KEY" "$pkg"
    done
    echo "Paquetes firmados con $ZANKOURIA_SIGN_KEY"
fi

echo "Paquetes en $OUT"
