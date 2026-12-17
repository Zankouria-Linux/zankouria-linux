#!/usr/bin/env bash
# Genera una clave GPG de DESARROLLO fuera del repositorio y exporta solo su
# material público a out/. No es un ancla de confianza de producción y su
# clave privada nunca debe copiarse a la ISO ni al sistema instalado.
set -euo pipefail
umask 077

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)"
OUT="$ROOT/out"
KEYDIR="${ZANKOURIA_KEYRING_DIR:-$HOME/.zankouria-dev-keys}"
NAME="Zankouria Development Signing"
EMAIL="dev@zankouria.invalid"

die() { echo "ERROR: $*" >&2; exit 1; }

[ -n "$KEYDIR" ] || die "ZANKOURIA_KEYRING_DIR vacío"
KEYDIR_ABS="$(realpath -m -- "$KEYDIR")"
case "$KEYDIR_ABS/" in
    "$ROOT"/*) die "ZANKOURIA_KEYRING_DIR no puede estar dentro del repositorio: $KEYDIR" ;;
esac
[ ! -L "$KEYDIR" ] || die "ZANKOURIA_KEYRING_DIR no puede ser symlink: $KEYDIR"
mkdir -p -- "$KEYDIR"
chmod 700 -- "$KEYDIR"
[ ! -L "$OUT" ] || die "out/ no puede ser symlink"
mkdir -p -- "$OUT"
[ -d "$OUT" ] || die "out no es un directorio regular"

export GNUPGHOME="$KEYDIR"

if ! gpg --batch --list-secret-keys "$EMAIL" >/dev/null 2>&1; then
    echo "Generando clave de desarrollo en $KEYDIR"
    gpg --batch --pinentry-mode loopback --passphrase '' \
        --quick-generate-key "$NAME <$EMAIL>" rsa4096 sign 0
fi

FPR="$(gpg --batch --list-secret-keys --with-colons "$EMAIL" \
    | awk -F: '/^fpr/{print $10; exit}')"
[ -n "$FPR" ] || die "No se encontró la fingerprint de la clave de desarrollo"

tmp_asc="$OUT/.zankouria-dev-key.asc.$$"
tmp_gpg="$OUT/.zankouria-dev-key.gpg.$$"
tmp_env="$OUT/.zankouria-dev-key.env.$$"
trap 'rm -f -- "$tmp_asc" "$tmp_gpg" "$tmp_env"' EXIT

gpg --batch --armor --export "$FPR" > "$tmp_asc"
gpg --batch --export "$FPR" > "$tmp_gpg"
[ -s "$tmp_asc" ] && [ -s "$tmp_gpg" ] || die "Exportación de clave pública vacía"
if grep -qa 'PRIVATE KEY' "$tmp_asc" "$tmp_gpg"; then
    die "La exportación contiene material privado; se aborta"
fi
chmod 0644 "$tmp_asc" "$tmp_gpg"
mv -f -- "$tmp_asc" "$OUT/zankouria-dev-key.asc"
mv -f -- "$tmp_gpg" "$OUT/zankouria-dev-key.gpg"
printf 'ZANKOURIA_DEV_KEY=%s\nZANKOURIA_KEYRING_DIR=%s\n' "$FPR" "$KEYDIR" > "$tmp_env"
chmod 0600 "$tmp_env"
mv -f -- "$tmp_env" "$OUT/zankouria-dev-key.env"
trap - EXIT

echo "Clave de desarrollo: $FPR"
echo "Directorio privado: $KEYDIR (fuera del repositorio; nunca entra en la ISO)"
echo "Clave pública: $OUT/zankouria-dev-key.gpg"
