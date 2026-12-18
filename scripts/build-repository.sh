#!/usr/bin/env bash
# Genera el repositorio pacman y firma cada paquete y la base de datos.
# La clave privada dev vive fuera del repositorio (ver make-dev-key.sh) y nunca
# entra en la ISO; solo se usa aquí, en el host, para firmar out/repo.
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
[ -n "${ZANKOURIA_KEYRING_DIR:-}" ] || { echo "ZANKOURIA_KEYRING_DIR vacío" >&2; exit 1; }
if [ ! -d "$ZANKOURIA_KEYRING_DIR" ]; then
    echo "Falta el keyring de desarrollo: $ZANKOURIA_KEYRING_DIR" >&2
    exit 1
fi
export GNUPGHOME="$ZANKOURIA_KEYRING_DIR"

shopt -s nullglob
mapfile -t input_pkgs < <(find "$PKGS" -maxdepth 1 -type f -name '*.pkg.tar.zst' | sort)
[ "${#input_pkgs[@]}" -gt 0 ] || { echo "No hay paquetes *.pkg.tar.zst en $PKGS" >&2; exit 1; }

mkdir -p "$REPO"
# Limpia restos de paquetes/firmas antiguos para que el repo sea exactamente out/packages.
find "$REPO" -maxdepth 1 -type f \( -name '*.pkg.tar.zst' -o -name '*.pkg.tar.zst.sig' \) -delete
# El paquete dev zankouria-keyring no se publica en el repositorio de la ISO
# (política: sin keyring dev en ISO; solo se usa la clave pública inyectada).
repo_pkgs=()
for pkg in "${input_pkgs[@]}"; do
    base="${pkg##*/}"
    case "$base" in
        zankouria-keyring-*.pkg.tar.zst)
            echo "Omitido del repositorio (solo dev, no va en ISO): $base" >&2
            continue
            ;;
    esac
    cp -f -- "$pkg" "$REPO/$base"
    repo_pkgs+=("$REPO/$base")
done
[ "${#repo_pkgs[@]}" -gt 0 ] || { echo "No quedan paquetes para el repositorio" >&2; exit 1; }

# Firma cada paquete con la clave dev; pacman live exige firma por paquete.
for pkg in "${repo_pkgs[@]}"; do
    base="${pkg##*/}"
    gpg --batch --yes --pinentry-mode loopback --passphrase '' \
        --local-user "$ZANKOURIA_DEV_KEY" \
        --detach-sign --output "$REPO/$base.sig" "$REPO/$base"
    gpg --batch --verify "$REPO/$base.sig" "$REPO/$base" >/dev/null 2>&1 || {
        echo "Firma inválida para $base" >&2
        exit 1
    }
done
shopt -u nullglob

if [ ! -f "$REPO"/zankouria.db.tar.zst ]; then
    repo-add "$REPO/zankouria.db.tar.zst" >/dev/null
fi

mapfile -t packages < <(find "$REPO" -maxdepth 1 -type f -name '*.pkg.tar.zst' | sort)
repo-add --sign --key "$ZANKOURIA_DEV_KEY" "$REPO/zankouria.db.tar.zst" "${packages[@]}"
[ -f "$REPO/zankouria.db.tar.zst.sig" ] || { echo "Falta firma de la base de datos del repo" >&2; exit 1; }
gpg --batch --verify "$REPO/zankouria.db.tar.zst.sig" "$REPO/zankouria.db.tar.zst" >/dev/null 2>&1 || {
    echo "Firma inválida de la base de datos del repo" >&2
    exit 1
}

rm -f "$REPO"/*.old "$REPO"/*.old.sig
echo "Repositorio generado y firmado (paquetes + DB) en $REPO"
ls -la "$REPO"
