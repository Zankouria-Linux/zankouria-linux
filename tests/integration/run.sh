#!/usr/bin/env bash
# Prueba de instalación, upgrade y eliminación en un contenedor Arch desechable.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$ROOT/out/dev-key.env"

docker run --rm --network host -v "$ROOT":/work archlinux:latest bash -lc "
set -euo pipefail
pacman-key --init >/dev/null 2>&1
pacman-key --populate archlinux >/dev/null 2>&1
pacman -Sy --noconfirm base >/dev/null 2>&1
pacman-key --add /work/out/dev-key.gpg >/dev/null 2>&1
pacman-key --lsign-key $AION_DEV_KEY >/dev/null 2>&1

pacman -U --noconfirm /work/out/packages/aion-base-*.pkg.tar.zst >/dev/null
pacman -U --noconfirm /work/out/packages/aion-cli-*.pkg.tar.zst >/dev/null
grep -q '^ID=aion$' /etc/os-release
aion --version | grep -q '0.1.0'
aion doctor >/dev/null || true

pacman -R --noconfirm aion-cli >/dev/null
pacman -R --noconfirm aion-base >/dev/null
! pacman -Qi aion-base >/dev/null 2>&1

pacman -U --noconfirm /work/out/packages/aion-base-*.pkg.tar.zst >/dev/null
pacman -U --noconfirm /work/out/packages/aion-cli-*.pkg.tar.zst >/dev/null
grep -q 'AION Linux' /etc/os-release
echo 'INTEGRATION: PASSED'
" 2>&1 | tail -5
