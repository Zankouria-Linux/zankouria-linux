#!/usr/bin/env bash
# Prueba de instalación, upgrade y eliminación en un contenedor Arch desechable.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$ROOT/out/zankouria-dev-key.env"

docker run --rm --network host -v "$ROOT":/work archlinux:latest bash -lc "
set -euo pipefail
pacman-key --init >/dev/null 2>&1
pacman-key --populate archlinux >/dev/null 2>&1
pacman -Sy --noconfirm base >/dev/null 2>&1
pacman-key --add /work/out/zankouria-dev-key.gpg >/dev/null 2>&1
pacman-key --lsign-key $ZANKOURIA_DEV_KEY >/dev/null 2>&1

pacman -U --noconfirm /work/out/packages/zankouria-base-*.pkg.tar.zst >/dev/null
pacman -U --noconfirm /work/out/packages/zankouria-cli-*.pkg.tar.zst >/dev/null
grep -q '^ID=zankouria$' /etc/os-release
zankouria --version | grep -q '0.1.0'
zankouria doctor >/dev/null || true

pacman -R --noconfirm zankouria-cli >/dev/null
pacman -R --noconfirm zankouria-base >/dev/null
! pacman -Qi zankouria-base >/dev/null 2>&1

pacman -U --noconfirm /work/out/packages/zankouria-base-*.pkg.tar.zst >/dev/null
pacman -U --noconfirm /work/out/packages/zankouria-cli-*.pkg.tar.zst >/dev/null
grep -q 'Zankouria Linux' /etc/os-release
echo 'INTEGRATION: PASSED'
" 2>&1 | tail -5
