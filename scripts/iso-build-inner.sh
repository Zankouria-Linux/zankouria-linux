#!/usr/bin/env bash
# Se ejecuta como root dentro del contenedor archlinux.
# El workspace está en NTFS: pacman no puede crear rutas con ':' (epochs).
# Por eso todo el chroot y el perfil viven en /tmp del contenedor.
set -euo pipefail

ROOT=/work
BUILD=/tmp/zankouria-build
PROFILE="$BUILD/iso-profile"
ISO_OUT="$ROOT/out/iso"

echo "== Dependencias de build (contenedor) =="
pacman -Sy --noconfirm --needed archiso base-devel python >/dev/null

echo "== Perfil base releng + overlay Zankouria =="
rm -rf "$BUILD"
mkdir -p "$PROFILE" "$ISO_OUT"
cp -a /usr/share/archiso/configs/releng/. "$PROFILE/"
cp -a "$ROOT/iso/profile/." "$PROFILE/"

echo "== Consola serie en las entradas de arranque =="
find "$PROFILE/syslinux" "$PROFILE/efiboot/loader/entries" -type f \( -name '*.cfg' -o -name '*.conf' \) \
    -exec sed -i -e 's/archisosearchuuid=[^ ]*//g' \
        -e 's/\(archisobasedir=[^ ]*\)/\1 console=ttyS0,115200 archisolabel=ZANKOURIA_0_1/' \
        -e 's/Arch Linux/Zankouria Linux/g' {} +

echo "== Repositorio firmado dentro de la ISO (para el sistema live) =="
mkdir -p "$PROFILE/airootfs/opt/zankouria/repo/x86_64"
cp -f "$ROOT"/out/repo/x86_64/*.pkg.tar.zst \
      "$ROOT"/out/repo/x86_64/*.sig \
      "$ROOT"/out/repo/x86_64/zankouria.db* \
      "$ROOT"/out/repo/x86_64/zankouria.files* \
      "$PROFILE/airootfs/opt/zankouria/repo/x86_64/" 2>/dev/null || true

echo "== Repositorio de build sin firmas (solo para pacstrap) =="
BUILD_REPO="$PROFILE/airootfs/opt/zankouria/buildrepo/x86_64"
rm -rf "$PROFILE/airootfs/opt/zankouria/buildrepo"
mkdir -p "$BUILD_REPO"
cp -f "$ROOT"/out/packages/*.pkg.tar.zst "$BUILD_REPO/"
repo-add "$BUILD_REPO/zankouria.db.tar.zst" "$BUILD_REPO"/*.pkg.tar.zst >/dev/null
mkdir -p /opt/zankouria/buildrepo/x86_64
cp -f "$BUILD_REPO"/* /opt/zankouria/buildrepo/x86_64/

echo "== Clave de desarrollo dentro de la ISO =="
mkdir -p "$PROFILE/airootfs/usr/share/zankouria/keys"
cp -f "$ROOT/out/zankouria-dev-key.gpg" "$PROFILE/airootfs/usr/share/zankouria/keys/zankouria-dev.gpg"

echo "== Configuración de build contra el repo por file:// local =="
# shellcheck disable=SC1091
source "$ROOT/out/zankouria-dev-key.env"
sed -i "s|@ZANKOURIA_REPO_SERVER@|file:///opt/zankouria/buildrepo/\$arch|" "$PROFILE/pacman.conf"

sed "s|@ZANKOURIA_DEV_FPR@|$ZANKOURIA_DEV_KEY|" \
    "$PROFILE/airootfs/root/customize_airootfs.sh.in" \
    > "$PROFILE/airootfs/root/customize_airootfs.sh"
chmod 700 "$PROFILE/airootfs/root/customize_airootfs.sh"
rm -f "$PROFILE/airootfs/root/customize_airootfs.sh.in"

sed "s|@ZANKOURIA_DEV_FPR@|$ZANKOURIA_DEV_KEY|" \
    "$PROFILE/airootfs/etc/systemd/system/zankouria-dev-key.service.in" \
    > "$PROFILE/airootfs/etc/systemd/system/zankouria-dev-key.service"
rm -f "$PROFILE/airootfs/etc/systemd/system/zankouria-dev-key.service.in"

echo "== mkarchiso =="
cd "$BUILD"
mkarchiso -v -o "$BUILD/out" "$PROFILE"

echo "== Copiando artefactos al workspace =="
cp -f "$BUILD"/out/*.iso "$ISO_OUT"/
for iso in "$ISO_OUT"/*.iso; do
    sha256sum "$iso" > "$iso.sha256"
done
sha256sum "$ISO_OUT"/*.iso

chown -R "${HOST_UID:-0}:${HOST_GID:-0}" "$ISO_OUT" 2>/dev/null || true
