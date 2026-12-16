#!/usr/bin/env bash
# Se ejecuta como root dentro del contenedor Arch sin --privileged.
# El workspace está en NTFS: pacman no puede crear rutas con ':' (epochs).
# Por eso todo el chroot y el perfil viven en /tmp del contenedor.
# Los inputs llegan en /staging (solo lectura) y la salida se escribe en /out.
set -euo pipefail

ROOT=/staging
BUILD=/tmp/zankouria-build
PROFILE="$BUILD/iso-profile"
ISO_OUT=/out

die() { echo "STOP: $*" >&2; exit 1; }

is_readonly_mount() {
    local opts
    opts="$(findmnt -n -o OPTIONS -T "$1" 2>/dev/null || true)"
    case ",$opts," in
        *,ro,*) return 0 ;;
        *) return 1 ;;
    esac
}

verify_container_isolation() {
    local cap_eff cap_bnd cap_prm cap_inh cap_amb got expected no_new seccomp
    local path target fstype
    [ -r /proc/self/status ] || die "No se puede leer /proc/self/status en el contenedor"
    cap_eff="$(awk '/^CapEff:/{print $2; exit}' /proc/self/status)"
    cap_bnd="$(awk '/^CapBnd:/{print $2; exit}' /proc/self/status)"
    cap_prm="$(awk '/^CapPrm:/{print $2; exit}' /proc/self/status)"
    cap_inh="$(awk '/^CapInh:/{print $2; exit}' /proc/self/status)"
    cap_amb="$(awk '/^CapAmb:/{print $2; exit}' /proc/self/status)"
    no_new="$(awk '/^NoNewPrivs:/{print $2; exit}' /proc/self/status)"
    seccomp="$(awk '/^Seccomp:/{print $2; exit}' /proc/self/status)"
    for value in "$cap_eff" "$cap_bnd" "$cap_prm" "$cap_inh" "$cap_amb"; do
        [[ "$value" =~ ^[0-9a-fA-F]+$ ]] || die "Campo Cap* ausente/ilegible en /proc/self/status"
    done
    # Allowlist exacta y mínima: CHOWN, DAC_OVERRIDE, FSETID, FOWNER, SETGID,
    # SETUID, SYS_CHROOT, SYS_ADMIN (sin --privileged; sin KILL, SETPCAP,
    # MKNOD ni SETFCAP).
    expected=$(( (1 << 0) | (1 << 1) | (1 << 3) | (1 << 4) | \
        (1 << 6) | (1 << 7) | (1 << 18) | (1 << 21) ))
    got=$((16#$cap_eff))
    [ "$got" -eq "$expected" ] || \
        die "CapEff ($cap_eff) no coincide con la allowlist mínima del builder ISO (sin --privileged)"
    got=$((16#$cap_bnd))
    [ "$got" -eq "$expected" ] || \
        die "CapBnd ($cap_bnd) no coincide con la allowlist mínima del builder ISO (sin --privileged)"
    got=$((16#$cap_prm))
    [ "$got" -eq "$expected" ] || \
        die "CapPrm ($cap_prm) no coincide con la allowlist mínima del builder ISO (sin --privileged)"
    got=$((16#$cap_inh))
    [ "$got" -eq 0 ] || die "CapInh ($cap_inh) debe ser 0"
    got=$((16#$cap_amb))
    [ "$got" -eq 0 ] || die "CapAmb ($cap_amb) debe ser 0"
    [ "$no_new" = "1" ] || die "El contenedor no tiene NoNewPrivs=1 (falta --security-opt=no-new-privileges=true)"
    [ "$seccomp" = "2" ] || die "El contenedor no tiene seccomp en modo filtro (Seccomp=$seccomp)"

    fstype="$(findmnt -n -o FSTYPE -T /dev 2>/dev/null || true)"
    [ "$fstype" = "tmpfs" ] || die "/dev no está montado sobre tmpfs (FSTYPE=${fstype:-desconocido})"
    if find /dev -xdev -type b -print -quit 2>/dev/null | grep -q .; then
        die "El contenedor expone dispositivos de bloque del host en /dev"
    fi
    while IFS= read -r -d '' path; do
        case "$path" in
            /dev/null|/dev/zero|/dev/full|/dev/random|/dev/urandom|/dev/tty|/dev/console|/dev/ptmx|/dev/pts/ptmx) ;;
            *) die "Dispositivo de carácter no permitido en /dev: $path" ;;
        esac
    done < <(find /dev -xdev -type c -print0 2>/dev/null)
    while IFS= read -r -d '' path; do
        target="$(readlink "$path" 2>/dev/null || true)"
        case "$target" in
            /proc/*|/dev/*|pts/*) ;;
            *) die "Symlink no permitido en /dev: $path -> ${target:-desconocido}" ;;
        esac
    done < <(find /dev -xdev -type l -print0 2>/dev/null)

    for path in /sys /sys/fs/cgroup /proc/sys; do
        is_readonly_mount "$path" || die "Superficie del host no está read-only: $path"
    done
    for path in /staging /out; do
        [ "$(findmnt -n -o TARGET -T "$path" 2>/dev/null || true)" = "$path" ] || \
            die "$path no es un punto de montaje dedicado"
    done
    while IFS= read -r path; do
        [ -n "$path" ] || continue
        case "$path" in
            /staging|/out) ;;
            /staging/*|/out/*) die "Mount no permitido dentro de /staging o /out: $path" ;;
        esac
    done < <(findmnt -rn -o TARGET | awk '$1 == "/staging" || $1 == "/out" || index($1, "/staging/") == 1 || index($1, "/out/") == 1')

    echo "== Perfil de aislamiento verificado (sin --privileged) =="
    echo "CapEff=$cap_eff CapBnd=$cap_bnd CapPrm=$cap_prm CapInh=$cap_inh CapAmb=$cap_amb NoNewPrivs=$no_new Seccomp=$seccomp"
}

[ "$(id -u)" -eq 0 ] || die "El inner debe ejecutarse como root dentro del contenedor"
verify_container_isolation

[[ "${HOST_UID:-}" =~ ^[0-9]+$ ]] || die "HOST_UID inválido"
[[ "${HOST_GID:-}" =~ ^[0-9]+$ ]] || die "HOST_GID inválido"
DEV_KEY_FPR="${ZANKOURIA_DEV_KEY_FPR:-}"
[[ "$DEV_KEY_FPR" =~ ^([0-9A-Fa-f]{40}|[0-9A-Fa-f]{64})$ ]] || \
    die "ZANKOURIA_DEV_KEY_FPR inválida (se esperan 40 o 64 hex)"

for path in "$ROOT/iso/profile" "$ROOT/out/repo" "$ROOT/out/repo/x86_64" \
        "$ROOT/out/packages" "$ROOT/out/zankouria-dev-key.gpg" \
        "$ROOT/scripts/iso-build-inner.sh"; do
    [ ! -L "$path" ] || die "Input de staging rechazado por ser symlink: $path"
done
[ -d "$ROOT/iso/profile" ] || die "Falta /staging/iso/profile"
[ -f "$ROOT/iso/profile/profiledef.sh" ] || die "Falta /staging/iso/profile/profiledef.sh"
[ -d "$ROOT/out/repo/x86_64" ] || die "Falta /staging/out/repo/x86_64"
[ -f "$ROOT/out/repo/x86_64/zankouria.db.tar.zst" ] || die "Falta zankouria.db.tar.zst en staging"
[ -d "$ROOT/out/packages" ] || die "Falta /staging/out/packages"
compgen -G "$ROOT/out/packages/*.pkg.tar.zst" >/dev/null || die "No hay paquetes en /staging/out/packages"
[ -f "$ROOT/out/zankouria-dev-key.gpg" ] && [ ! -L "$ROOT/out/zankouria-dev-key.gpg" ] || \
    die "Falta /staging/out/zankouria-dev-key.gpg regular"
for staged in "$ROOT/iso/profile" "$ROOT/out/repo" "$ROOT/out/packages" \
        "$ROOT/out/zankouria-dev-key.gpg" "$ROOT/scripts/iso-build-inner.sh"; do
    is_readonly_mount "$staged" || die "Input de staging no está montado read-only: $staged"
done
[ -d "$ISO_OUT" ] && [ ! -L "$ISO_OUT" ] || die "/out debe ser un directorio regular"

echo "== Dependencias de build (contenedor) =="
pacman -Sy --noconfirm --needed archiso base-devel python >/dev/null
pacman -Q archiso base-devel python

echo "== Perfil base releng + overlay Zankouria =="
rm -rf "$BUILD"
mkdir -p "$PROFILE"
cp -a /usr/share/archiso/configs/releng/. "$PROFILE/"
cp -a "$ROOT/iso/profile/." "$PROFILE/"

echo "== Entradas de arranque Zankouria (placeholders Archiso) =="
find "$PROFILE/syslinux" "$PROFILE/efiboot/loader/entries" -type f \( -name '*.cfg' -o -name '*.conf' \) \
    -exec sed -i -e 's/Arch Linux/Zankouria Linux/g' {} +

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
sed -i "s|@ZANKOURIA_REPO_SERVER@|file:///opt/zankouria/buildrepo/\$arch|" "$PROFILE/pacman.conf"

sed "s|@ZANKOURIA_DEV_FPR@|$DEV_KEY_FPR|" \
    "$PROFILE/airootfs/root/customize_airootfs.sh.in" \
    > "$PROFILE/airootfs/root/customize_airootfs.sh"
chmod 700 "$PROFILE/airootfs/root/customize_airootfs.sh"
rm -f "$PROFILE/airootfs/root/customize_airootfs.sh.in"

sed "s|@ZANKOURIA_DEV_FPR@|$DEV_KEY_FPR|" \
    "$PROFILE/airootfs/etc/systemd/system/zankouria-dev-key.service.in" \
    > "$PROFILE/airootfs/etc/systemd/system/zankouria-dev-key.service"
rm -f "$PROFILE/airootfs/etc/systemd/system/zankouria-dev-key.service.in"

echo "== mkarchiso =="
cd "$BUILD"
mkarchiso -v -o "$BUILD/out" "$PROFILE"

echo "== Copiando artefactos al workspace =="
shopt -s nullglob
isos=("$BUILD"/out/*.iso)
[ "${#isos[@]}" -gt 0 ] || die "mkarchiso no generó ninguna ISO"
for iso in "${isos[@]}"; do
    base="${iso##*/}"
    [[ "$base" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*\.iso$ ]] || die "Nombre de ISO no permitido: $base"
    [ -f "$iso" ] && [ ! -L "$iso" ] || die "ISO generada inválida (no regular o symlink): $iso"
    tmp_iso="$ISO_OUT/.$base.tmp.$$"
    tmp_chk="$ISO_OUT/.$base.sha256.tmp.$$"
    rm -f -- "$tmp_iso" "$tmp_chk"
    cp -- "$iso" "$tmp_iso"
    ( cd "$ISO_OUT" && sha256sum -- ".$base.tmp.$$" ) | \
        awk -v name="$base" '{ print $1 "  " name }' > "$tmp_chk"
    mv -fT -- "$tmp_iso" "$ISO_OUT/$base"
    mv -fT -- "$tmp_chk" "$ISO_OUT/$base.sha256"
done
for iso in "$ISO_OUT"/*.iso; do
    base="${iso##*/}"
    [ -f "$iso" ] && [ ! -L "$iso" ] || die "ISO de salida inválida: $iso"
    [ -f "$ISO_OUT/$base.sha256" ] && [ ! -L "$ISO_OUT/$base.sha256" ] || die "Checksum de salida inválido: $base"
    chown -- "${HOST_UID}:${HOST_GID}" "$iso" "$ISO_OUT/$base.sha256"
    sha256sum -- "$iso"
done
