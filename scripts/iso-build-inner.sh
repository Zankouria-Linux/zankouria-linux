#!/usr/bin/env bash
# Se ejecuta como root dentro del contenedor archlinux.
set -euo pipefail

ROOT=/work
# mkarchiso cachea work/iso.pacman.conf entre ejecuciones: limpiar siempre.
rm -rf "$ROOT/work"
PROFILE="$ROOT/work/iso-profile"
ISO_OUT="$ROOT/out/iso"

echo "== Dependencias de build (contenedor) =="
pacman -Sy --noconfirm --needed archiso base-devel python >/dev/null

echo "== Perfil base releng + overlay AION =="
rm -rf "$PROFILE"
mkdir -p "$PROFILE"
cp -a /usr/share/archiso/configs/releng/. "$PROFILE/"
cp -a "$ROOT/iso/profile/." "$PROFILE/"

echo "== Repositorio firmado dentro de la ISO (para el sistema live) =="
mkdir -p "$PROFILE/airootfs/opt/aion/repo/x86_64"
cp -f "$ROOT"/out/repo/x86_64/*.pkg.tar.zst \
      "$ROOT"/out/repo/x86_64/*.sig \
      "$ROOT"/out/repo/x86_64/aion.db* \
      "$ROOT"/out/repo/x86_64/aion.files* \
      "$PROFILE/airootfs/opt/aion/repo/x86_64/" 2>/dev/null || true

echo "== Repositorio de build sin firmas (solo para pacstrap) =="
BUILD_REPO="$PROFILE/airootfs/opt/aion/buildrepo/x86_64"
rm -rf "$PROFILE/airootfs/opt/aion/buildrepo"
mkdir -p "$BUILD_REPO"
cp -f "$ROOT"/out/packages/*.pkg.tar.zst "$BUILD_REPO/"
repo-add "$BUILD_REPO/aion.db.tar.zst" "$BUILD_REPO"/*.pkg.tar.zst >/dev/null
# Copia también en el root del contenedor: pacman resuelve file:// en el host.
mkdir -p /opt/aion/buildrepo/x86_64
cp -f "$BUILD_REPO"/* /opt/aion/buildrepo/x86_64/

echo "== Clave de desarrollo dentro de la ISO =="
mkdir -p "$PROFILE/airootfs/usr/share/aion/keys"
cp -f "$ROOT/out/dev-key.gpg" "$PROFILE/airootfs/usr/share/aion/keys/aion-dev.gpg"

echo "== Configuración de build contra el repo por file:// local =="
# shellcheck disable=SC1091
source "$ROOT/out/dev-key.env"
sed -i "s|@AION_REPO_SERVER@|file:///opt/aion/buildrepo/\$arch|" "$PROFILE/pacman.conf"

sed "s|@AION_DEV_FPR@|$AION_DEV_KEY|" \
    "$PROFILE/airootfs/root/customize_airootfs.sh.in" \
    > "$PROFILE/airootfs/root/customize_airootfs.sh"
chmod 700 "$PROFILE/airootfs/root/customize_airootfs.sh"
rm -f "$PROFILE/airootfs/root/customize_airootfs.sh.in"


echo "== mkarchiso =="
mkarchiso -v -o "$ISO_OUT" "$PROFILE"

chown -R "${HOST_UID:-0}:${HOST_GID:-0}" "$ISO_OUT" "$ROOT/work" 2>/dev/null || true

echo "== Checksum =="
for iso in "$ISO_OUT"/*.iso; do
    sha256sum "$iso" > "$iso.sha256"
    cat "$iso.sha256"
done
