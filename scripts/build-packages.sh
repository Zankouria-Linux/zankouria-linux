#!/usr/bin/env bash
# Construye los paquetes AION con makepkg. No instala nada en el host.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/out/packages"
mkdir -p "$OUT"

mapfile -t dirs < <(find "$ROOT/packages" -name PKGBUILD -printf '%h\n' | sort)

if [ "${#dirs[@]}" -eq 0 ]; then
    echo "No se encontraron PKGBUILDs" >&2
    exit 1
fi

for dir in "${dirs[@]}"; do
    name="$(basename "$dir")"
    if [ "$name" = "aion-keyring" ]; then
        if [ ! -f "$ROOT/out/dev-key.gpg" ]; then
            echo "== $name: omitido (sin clave dev; ejecuta make-dev-key.sh)"
            continue
        fi
        cp "$ROOT/out/dev-key.gpg" "$dir/aion-dev.gpg"
    fi

    echo "== Construyendo $name"
    ( cd "$dir" && makepkg --noconfirm --cleanbuild --force )
    find "$dir" -maxdepth 1 -name '*.pkg.tar.zst' -exec mv -f {} "$OUT/" \;
    rm -rf "$dir/src" "$dir/pkg" "$dir/aion-dev.gpg"
done

if [ -n "${AION_SIGN_KEY:-}" ]; then
    export GNUPGHOME="${AION_KEYRING_DIR:-$HOME/.aion-dev-keys}"
    for pkg in "$OUT"/*.pkg.tar.zst; do
        [ -e "$pkg.sig" ] && continue
        gpg --batch --yes --detach-sign --local-user "$AION_SIGN_KEY" "$pkg"
    done
    echo "Paquetes firmados con $AION_SIGN_KEY"
fi

echo "Paquetes en $OUT"
