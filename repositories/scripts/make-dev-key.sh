#!/usr/bin/env bash
# Genera una clave GPG de DESARROLLO fuera del repositorio.
# No es un ancla de confianza de producción.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
KEYDIR="${Zankouria_KEYRING_DIR:-$HOME/.zankouria-dev-keys}"
NAME="Zankouria Development Signing"
EMAIL="dev@zankouria.invalid"

mkdir -p "$KEYDIR"
chmod 700 "$KEYDIR"
export GNUPGHOME="$KEYDIR"

if ! gpg --batch --list-secret-keys "$EMAIL" >/dev/null 2>&1; then
    echo "Generando clave de desarrollo en $KEYDIR"
    gpg --batch --pinentry-mode loopback --passphrase '' \
        --quick-generate-key "$NAME <$EMAIL>" rsa4096 sign 0
fi

FPR="$(gpg --batch --list-secret-keys --with-colons "$EMAIL" \
    | awk -F: '/^fpr/{print $10; exit}')"

mkdir -p "$ROOT/out"
gpg --batch --armor --export "$FPR" > "$ROOT/out/dev-key.asc"
gpg --batch --export "$FPR" > "$ROOT/out/dev-key.gpg"
printf 'Zankouria_DEV_KEY=%s\nZankouria_KEYRING_DIR=%s\n' "$FPR" "$KEYDIR" > "$ROOT/out/dev-key.env"

echo "Clave de desarrollo: $FPR"
echo "Directorio privado: $KEYDIR (fuera del repositorio)"
echo "Clave pública: $ROOT/out/dev-key.gpg"
