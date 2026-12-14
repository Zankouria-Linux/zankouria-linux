#!/usr/bin/env bash
# Construye la ISO en un contenedor Arch aislado y privilegiado.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ ! -f out/repo/x86_64/zankouria.db.tar.zst ]; then
    echo "Falta el repositorio. Ejecuta make build-packages && make build-repository" >&2
    exit 1
fi
if [ ! -f out/zankouria-dev-key.gpg ]; then
    echo "Falta out/zankouria-dev-key.gpg. Ejecuta repositories/scripts/make-dev-key.sh" >&2
    exit 1
fi
if ! docker info >/dev/null 2>&1; then
    echo "Docker no disponible. Es un bloqueo de entorno, no de código." >&2
    exit 1
fi

mkdir -p out/iso out/logs

docker run --rm \
    --network host \
    --privileged \
    -v "$ROOT":/work \
    -v zankouria-pacman-cache:/var/cache/pacman/pkg \
    -e HOST_UID="$(id -u)" \
    -e HOST_GID="$(id -g)" \
    -w /work \
    archlinux:latest \
    bash /work/scripts/iso-build-inner.sh 2>&1 | tee out/logs/iso-build.log

echo "ISO en out/iso"
ls -la out/iso
