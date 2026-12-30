#!/usr/bin/env bash
# Se ejecuta como root dentro del contenedor Arch aislado. El chroot, las
# fuentes estageadas y los logs viven en el volumen POSIX /var/tmp/zankouria-build.
# Solo se copian artefactos/logs ya validados a /out/builds/<build_id>.
set -euo pipefail
umask 022

export PATH="/usr/local/bin:$PATH"

WORK="/var/tmp/zankouria-build"
STAGE="$WORK/stage"
PKG_STAGE="$STAGE/packages"
LOG_STAGE="$STAGE/logs"
META_STAGE="$STAGE/pkgmeta"
CHROOT_STAGE="$WORK/chroot"
CHROOT_ROOT="$CHROOT_STAGE/root"
SRC_STAGE="$WORK/sources"
BUILD_OUT="/out"
SNAPSHOT_MOUNT_OPTS=""
INPUTS_DIR="/inputs"
BUILD_INPUTS_MANIFEST="/build-inputs.host.json"
BUILD_INPUTS_TOOL="/usr/local/bin/zankouria-build-inputs.py"
EFFECTIVE_PACMAN_CHECK_TOOL="/usr/local/bin/zankouria-check-effective-pacman.py"
BUILD_INPUTS_SHA=""
SNAPSHOT_KEYRING_VERSION=""
SNAPSHOT_KEYRING_REL_DIR=""
SNAPSHOT_KEYRING_GPG_SHA256=""
SNAPSHOT_KEYRING_TRUSTED_SHA256=""
SNAPSHOT_KEYRING_REVOKED_SHA256=""
KEYRING_SOURCE=""
GPG_DIR_CONTAINER=""
GPG_DIR_PROBE=""
BUILD_MAKEPKG_CONF_SHA256=""
BUILDER_UID="${ZANKOURIA_INNER_BUILDER_UID:-65532}"
BUILDER_GID="${ZANKOURIA_INNER_BUILDER_GID:-65532}"
ISOLATION_CAP_EFF=""
ISOLATION_CAP_BND=""
ISOLATION_NO_NEW_PRIVS=""
ISOLATION_SECCOMP=""
ISOLATION_CGROUP_MODE=""
ISOLATION_DEVICES_SHA256=""
ISOLATION_DEVICES_COUNT=""
UPSTREAM_PGP_KEY_FILE="/usr/local/share/zankouria/upstream-keys/7FEA3DA6169C77D6.asc"
UPSTREAM_PGP_KEY_SHA256="bfb80be9209582d07ede75dcae05f192d21b5e52539d7131d373fcd849c1264a"
UPSTREAM_PGP_KEY_PRIMARY="00ACD15E25A79FEE028B0EE57FEA3DA6169C77D6"
UPSTREAM_PGP_KEY_SIGNING_SUBKEY="6D0837841C068A233F24127B14B6CC381BC256D6"

# Orden de dependencias: wallpapers -> branding -> kde-theme;
# profiles -> cli; zankouria-calamares -> zankouria-calamares-config.
EXPECTED_PACKAGES=(
    zankouria-base
    zankouria-wallpapers
    zankouria-branding
    zankouria-kde-theme
    zankouria-profiles
    zankouria-cli
    zankouria-keyring
    zankouria-calamares
    zankouria-calamares-config
    hardware-probe
)

die() { echo "STOP: $*" >&2; exit 1; }

verify_upstream_pgp_key() {
    [ -f "$UPSTREAM_PGP_KEY_FILE" ] && [ ! -L "$UPSTREAM_PGP_KEY_FILE" ] && [ -s "$UPSTREAM_PGP_KEY_FILE" ] || \
        die "Falta clave PGP upstream regular, no vacía y no symlink: $UPSTREAM_PGP_KEY_FILE"
    [ "$(sha256sum "$UPSTREAM_PGP_KEY_FILE" | awk '{print $1}')" = "$UPSTREAM_PGP_KEY_SHA256" ] || \
        die "SHA-256 de clave PGP upstream no coincide con el pin versionado"
}

upstream_key_fingerprints() {
    local gnupg_home="$1" home_dir="$2"
    runuser -u builder -- env -i \
        PATH=/usr/local/sbin:/usr/local/bin:/usr/bin:/bin \
        HOME="$home_dir" \
        gpg --homedir "$gnupg_home" --batch --with-colons --fingerprint \
        --list-keys "$UPSTREAM_PGP_KEY_PRIMARY" 2>/dev/null
}

import_upstream_pgp_key() {
    local gnupg_home="$1" home_dir="$2" owner_uid="$3" owner_gid="$4" label="$5" listing
    install -d -m 700 -o "$owner_uid" -g "$owner_gid" "$gnupg_home"
    runuser -u builder -- env -i \
        PATH=/usr/local/sbin:/usr/local/bin:/usr/bin:/bin \
        HOME="$home_dir" \
        gpg --homedir "$gnupg_home" --batch --quiet --import "$UPSTREAM_PGP_KEY_FILE" || \
        die "No se pudo importar la clave PGP upstream en $label ($gnupg_home)"
    listing="$(upstream_key_fingerprints "$gnupg_home" "$home_dir")" || \
        die "No se pudo consultar la clave PGP upstream en $label ($gnupg_home)"
    printf '%s\n' "$listing" | awk -F: '$1 == "fpr" {print $10}' | grep -Fxq "$UPSTREAM_PGP_KEY_PRIMARY" || \
        die "Huella primaria PGP upstream ausente en $label ($gnupg_home)"
    printf '%s\n' "$listing" | awk -F: '$1 == "fpr" {print $10}' | grep -Fxq "$UPSTREAM_PGP_KEY_SIGNING_SUBKEY" || \
        die "Subclave de firma PGP upstream ausente en $label ($gnupg_home)"
}

# Lee pkgname estáticamente del PKGBUILD (sin ejecutarlo en el host).
read_pkgname() {
    local pkgbuild="$1" line
    line="$(grep -m1 -E '^[[:space:]]*pkgname[[:space:]]*=' "$pkgbuild" 2>/dev/null || true)"
    if [[ ! "$line" =~ ^[[:space:]]*pkgname[[:space:]]*=[[:space:]]*[\"']?([a-z0-9][a-z0-9@._+-]*)[\"']?[[:space:]]*(#.*)?$ ]]; then
        echo "STOP: PKGBUILD sin pkgname estático válido: $pkgbuild" >&2
        exit 1
    fi
    printf '%s\n' "${BASH_REMATCH[1]}"
}

verify_container_isolation() {
    local cap_eff cap_bnd got expected no_new seccomp path target
    [ -r /proc/self/status ] || die "No se puede leer /proc/self/status en el contenedor"
    cap_eff="$(awk '/^CapEff:/{print $2; exit}' /proc/self/status)"
    cap_bnd="$(awk '/^CapBnd:/{print $2; exit}' /proc/self/status)"
    no_new="$(awk '/^NoNewPrivs:/{print $2; exit}' /proc/self/status)"
    seccomp="$(awk '/^Seccomp:/{print $2; exit}' /proc/self/status)"
    [[ "$cap_eff" =~ ^[0-9a-fA-F]+$ ]] || die "CapEff ausente/ilegible en /proc/self/status"
    [[ "$cap_bnd" =~ ^[0-9a-fA-F]+$ ]] || die "CapBnd ausente/ilegible en /proc/self/status"
    # Allowlist exacta: CHOWN, DAC_OVERRIDE, FOWNER, FSETID, KILL, SETGID,
    # SETUID, SETPCAP, SYS_CHROOT, SYS_ADMIN, MKNOD, SETFCAP (sin --privileged).
    expected=$(( (1 << 0) | (1 << 1) | (1 << 3) | (1 << 4) | (1 << 5) | (1 << 6) | \
        (1 << 7) | (1 << 8) | (1 << 18) | (1 << 21) | (1 << 27) | (1 << 31) ))
    got=$((16#$cap_eff))
    [ "$got" -eq "$expected" ] || \
        die "CapEff ($cap_eff) no coincide con la allowlist del builder (sin --privileged)"
    got=$((16#$cap_bnd))
    [ "$got" -eq "$expected" ] || \
        die "CapBnd ($cap_bnd) no coincide con la allowlist del builder (sin --privileged)"
    [ "$no_new" = "1" ] || die "El contenedor no tiene NoNewPrivs=1 (falta --security-opt=no-new-privileges=true)"
    [ "$seccomp" = "2" ] || die "El contenedor no tiene seccomp en modo filtro (Seccomp=$seccomp)"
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
    ISOLATION_CAP_EFF="$cap_eff"
    ISOLATION_CAP_BND="$cap_bnd"
    ISOLATION_NO_NEW_PRIVS="$no_new"
    ISOLATION_SECCOMP="$seccomp"
    ISOLATION_DEVICES_SHA256="$(find /dev -mindepth 1 -maxdepth 1 -printf '%f\n' 2>/dev/null | LC_ALL=C sort | sha256sum | awk '{print $1}')"
    ISOLATION_DEVICES_COUNT="$(find /dev -mindepth 1 -maxdepth 1 2>/dev/null | wc -l | tr -d '[:space:]')"
}

set_cgroup_rw() {
    local fstype opts
    fstype="$(findmnt -n -o FSTYPE /sys/fs/cgroup 2>/dev/null || true)"
    [ "$fstype" = "cgroup2" ] || \
        die "El contenedor no expone cgroup2 en /sys/fs/cgroup (fstype: ${fstype:-desconocido})"
    mount -o remount,rw /sys/fs/cgroup 2>/dev/null || \
        die "No se pudo remontar /sys/fs/cgroup rw dentro del cgroup namespace privado"
    opts="$(findmnt -n -o OPTIONS /sys/fs/cgroup 2>/dev/null || true)"
    case ",$opts," in
        *,rw,*) ;;
        *) die "cgroup2 no quedó en lectura/escritura para systemd-nspawn (opciones: ${opts:-desconocidas})" ;;
    esac
    ISOLATION_CGROUP_MODE="cgroup2-rw-private"
}

case "${BUILD_MODE:-}" in
    rolling-experimental) IS_SNAPSHOT_MODE=0 ;;
    snapshot-experimental) IS_SNAPSHOT_MODE=1 ;;
    release-candidate|production-release)
        die "El modo $BUILD_MODE falla cerrado: cadena de confianza de producción no aprobada (ZK-030, ZK-007)"
        ;;
    *) die "BUILD_MODE inválido: ${BUILD_MODE:-}" ;;
esac

command -v python3 >/dev/null 2>&1 || \
    die "La imagen builder (${BUILDER_IMAGE:-desconocida}) no incluye python3; el inner lo necesita antes de instalar herramientas. Usa una imagen experimental derivada con python3 (p. ej. construida localmente desde el snapshot, sin publicar); archlinux:latest stock no es suficiente."

require_ro_mount() {
    local path="$1" label="$2" opts=""
    if command -v findmnt >/dev/null 2>&1; then
        opts="$(findmnt -n -o OPTIONS "$path" 2>/dev/null | head -n1 || true)"
    fi
    if [ -z "$opts" ] && [ -r /proc/self/mountinfo ]; then
        opts="$(awk -v p="$path" '$5 == p {print $6; exit}' /proc/self/mountinfo 2>/dev/null || true)"
    fi
    case ",$opts," in
        *,ro,*) ;;
        *) die "$label no está montado read-only (mount options: ${opts:-desconocidas})" ;;
    esac
}

check_posix_fs() {
    local path="$1" label="$2" fs fs_lower
    [ -e "$path" ] || die "$label no existe: $path"
    fs="$(stat -f -c '%T' "$path" 2>/dev/null || true)"
    fs_lower="${fs,,}"
    case "$fs_lower" in
        *ntfs*|*0x7366746e*|*fuse*|*0x65735546*|*cifs*|smb*|*0xff534d42*|*0xfe534d42*|exfat*|*0x2011bab0*|vfat*|msdos*|umsdos*)
            die "$label está en un filesystem no POSIX ($fs): $path"
            ;;
    esac
}

mkdir -p "$PKG_STAGE" "$LOG_STAGE" "$META_STAGE" "$SRC_STAGE" "$CHROOT_STAGE" "$BUILD_OUT/logs"
: > "$LOG_STAGE/dependencies.log"

persisted=0
cleaned=0

unmount_chroot_mounts() {
    local target
    if command -v findmnt >/dev/null 2>&1; then
        while IFS= read -r target; do
            [ -n "$target" ] || continue
            umount -l "$target" >/dev/null 2>&1 || umount "$target" >/dev/null 2>&1 || true
            echo "umount: $target"
        done < <(findmnt -R -n -o TARGET "$CHROOT_STAGE" 2>/dev/null | awk -v root="$CHROOT_STAGE" '$0 != root' | sort -r)
    fi
    if [ -r /proc/self/mountinfo ]; then
        while IFS= read -r target; do
            [ -n "$target" ] || continue
            umount -l "$target" >/dev/null 2>&1 || umount "$target" >/dev/null 2>&1 || true
            echo "umount: $target"
        done < <(awk -v prefix="$CHROOT_STAGE/" 'index($5, prefix) == 1 {print $5}' /proc/self/mountinfo 2>/dev/null | sort -r)
    fi
}

cleanup_chroot_safe() {
    local log="$LOG_STAGE/chroot-cleanup.log"
    mkdir -p "$LOG_STAGE"
    {
        echo "chroot_stage=$CHROOT_STAGE"
        unmount_chroot_mounts
        for d in "$CHROOT_STAGE"/*; do
            [ -e "$d" ] || continue
            if command -v btrfs >/dev/null 2>&1 && btrfs subvolume show "$d" >/dev/null 2>&1; then
                btrfs subvolume delete "$d" >/dev/null 2>&1 || true
            fi
        done
        rm -rf "$CHROOT_STAGE" >/dev/null 2>&1 || true
        if [ -e "$CHROOT_STAGE" ]; then
            echo "ERROR: no se pudo eliminar $CHROOT_STAGE"
        else
            echo "OK: chroot eliminado; artefactos y logs conservados en $BUILD_OUT"
        fi
    } >> "$log" 2>&1
    cleaned=1
}

finalize_build_output_permissions() {
    local path
    # Solo rutas escribibles por el build. No atravesar /out/inputs,
    # /out/build-inputs.host.json ni /out/arch-snapshot-verification.json,
    # que están montados :ro dentro de /out.
    for path in \
        "$BUILD_OUT/packages" \
        "$BUILD_OUT/logs" \
        "$BUILD_OUT/pkgmeta" \
        "$BUILD_OUT/manifest.json" \
        "$BUILD_OUT/SHA256SUMS" \
        "$BUILD_OUT/manifest.sha256" \
        "$BUILD_OUT/build-inputs.json" \
        "$BUILD_OUT/build-inputs.sha256" \
        "$BUILD_OUT/arch-build-reference.json" \
        "$BUILD_OUT/NON-REPRODUCIBLE-EXPERIMENTAL.txt"; do
        [ -e "$path" ] || [ -L "$path" ] || continue
        if [ -d "$path" ] && [ ! -L "$path" ]; then
            chown -R "$HOST_UID:$HOST_GID" "$path"
            chmod -R go-w "$path"
        else
            chown "$HOST_UID:$HOST_GID" "$path"
            chmod go-w "$path"
        fi
    done
}

on_exit() {
    local rc=$?
    set +e
    if [ "$cleaned" -eq 0 ]; then
        cleanup_chroot_safe
    fi
    if [ "$persisted" -eq 0 ]; then
        mkdir -p "$BUILD_OUT/logs"
        if [ -d "$LOG_STAGE" ]; then
            cp -a "$LOG_STAGE/." "$BUILD_OUT/logs/" 2>/dev/null || true
        fi
        finalize_build_output_permissions
    fi
    exit "$rc"
}
trap on_exit EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

verify_container_isolation
set_cgroup_rw
verify_upstream_pgp_key

remove_chroot_copy() {
    local copydir="$1" target
    if command -v findmnt >/dev/null 2>&1; then
        while IFS= read -r target; do
            [ -n "$target" ] || continue
            umount -l "$target" >/dev/null 2>&1 || umount "$target" >/dev/null 2>&1 || true
        done < <(findmnt -R -n -o TARGET "$copydir" 2>/dev/null | awk -v root="$copydir" '$0 != root' | sort -r)
    fi
    if [ -r /proc/self/mountinfo ]; then
        while IFS= read -r target; do
            [ -n "$target" ] || continue
            umount -l "$target" >/dev/null 2>&1 || umount "$target" >/dev/null 2>&1 || true
        done < <(awk -v prefix="$copydir/" 'index($5, prefix) == 1 {print $5}' /proc/self/mountinfo 2>/dev/null | sort -r)
    fi
    rm -rf "$copydir" || die "No se pudo eliminar la copia de chroot $copydir"
}

sanitize_chroot_elevation() {
    local copydir="$1" forbidden_bin
    rm -f "$copydir/usr/bin/sudo" "$copydir/usr/bin/sudoedit" \
        "$copydir/usr/bin/su" "$copydir/usr/bin/doas" \
        "$copydir/usr/bin/pkexec" "$copydir/usr/bin/run0" \
        "$copydir/usr/bin/systemd-run" "$copydir/etc/sudoers.d/builder-pacman" || \
        die "No se pudieron eliminar binarios/archivos de elevación del chroot: $copydir"
    for forbidden_bin in usr/bin/sudo usr/bin/sudoedit usr/bin/su usr/bin/doas \
        usr/bin/pkexec usr/bin/run0 usr/bin/systemd-run etc/sudoers.d/builder-pacman; do
        if [ -e "$copydir/$forbidden_bin" ] || [ -L "$copydir/$forbidden_bin" ]; then
            die "Binario/archivo de elevación no eliminado del chroot: $forbidden_bin"
        fi
    done
}

prepare_chroot_copy() {
    local copydir="$1" build_uid build_gid shadow_day
    rm -rf "$copydir"
    cp -a --reflink=auto "$CHROOT_ROOT" "$copydir"
    [ -f "$copydir/.arch-chroot" ] || die "Copia de chroot inválida: $copydir"
    build_uid="$(id -u builder)"
    build_gid="$(id -g builder)"
    [ "$build_uid" != "0" ] || die "El usuario builder no puede ser root"
    sed -i '/^builder:/d' "$copydir/etc/passwd" "$copydir/etc/group" "$copydir/etc/shadow"
    printf 'builder:x:%s:%s:builder:/build:/bin/bash\n' "$build_uid" "$build_gid" >> "$copydir/etc/passwd"
    printf 'builder:x:%s:\n' "$build_gid" >> "$copydir/etc/group"
    shadow_day="$(( $(date -u +%s) / 86400 ))"
    printf 'builder:!!:%s::::::\n' "$shadow_day" >> "$copydir/etc/shadow"
    install -d -o "$build_uid" -g "$build_gid" -m 755 \
        "$copydir/build" "$copydir/startdir" "$copydir/pkgdest" \
        "$copydir/srcpkgdest" "$copydir/srcdest" "$copydir/logdest"
    import_upstream_pgp_key "$copydir/build/.gnupg" "$copydir/build" \
        "$build_uid" "$build_gid" "chroot"
    sanitize_chroot_elevation "$copydir"
    sed -i -E '/^(BUILDDIR|PKGDEST|SRCPKGDEST|SRCDEST|LOGDEST|NPROC|MAKEFLAGS|PACKAGER|PACMAN_AUTH)=/d' \
        "$copydir/etc/makepkg.conf"
    {
        printf 'BUILDDIR=/build\n'
        printf 'PKGDEST=/pkgdest\n'
        printf 'SRCPKGDEST=/srcpkgdest\n'
        printf 'SRCDEST=/srcdest\n'
        printf 'LOGDEST=/logdest\n'
        printf 'NPROC=%q\n' "${NPROC:-}"
        printf 'MAKEFLAGS=%q\n' "${MAKEFLAGS:-}"
        printf 'PACKAGER=%q\n' "$PACKAGER"
        # makepkg nunca debe elevar privilegios vía sudo/su/doas; deps ya están.
        printf 'PACMAN_AUTH=(/bin/false)\n'
    } >> "$copydir/etc/makepkg.conf"
    {
        echo '#!/bin/bash'
        echo 'set -euo pipefail'
        echo 'export PATH=/usr/local/sbin:/usr/local/bin:/usr/bin:/usr/sbin:/bin:/sbin'
        echo 'cd /startdir'
        echo 'RUNUSER=/usr/bin/runuser; [ -x "$RUNUSER" ] || RUNUSER=/usr/sbin/runuser'
        echo '[ -x "$RUNUSER" ] || { echo "STOP: falta runuser en el chroot" >&2; exit 1; }'
        echo 'for forbidden in /usr/bin/sudo /usr/bin/sudoedit /usr/bin/su /usr/bin/doas /usr/bin/pkexec /usr/bin/run0 /usr/bin/systemd-run; do'
        echo '    [ ! -e "$forbidden" ] || { echo "STOP: binario de elevación en chroot: $forbidden" >&2; exit 1; }'
        echo 'done'
        echo 'exec "$RUNUSER" -u builder -- env HOME=/build makepkg --printsrcinfo'
    } > "$copydir/chrootdeps"
    chmod 0755 "$copydir/chrootdeps"
    {
        echo '#!/bin/bash'
        echo 'set -euo pipefail'
        echo 'export PATH=/usr/local/sbin:/usr/local/bin:/usr/bin:/usr/sbin:/bin:/sbin'
        printf 'export SOURCE_DATE_EPOCH=%q\n' "$SOURCE_DATE_EPOCH"
        printf 'export PACKAGER=%q\n' "$PACKAGER"
        echo 'cd /startdir'
        echo 'RUNUSER=/usr/bin/runuser; [ -x "$RUNUSER" ] || RUNUSER=/usr/sbin/runuser'
        echo '[ -x "$RUNUSER" ] || { echo "STOP: falta runuser en el chroot" >&2; exit 1; }'
        echo 'for forbidden in /usr/bin/sudo /usr/bin/sudoedit /usr/bin/su /usr/bin/doas /usr/bin/pkexec /usr/bin/run0 /usr/bin/systemd-run; do'
        echo '    [ ! -e "$forbidden" ] || { echo "STOP: binario de elevación en chroot: $forbidden" >&2; exit 1; }'
        echo 'done'
        echo 'exec "$RUNUSER" -u builder -- env HOME=/build SOURCE_DATE_EPOCH="$SOURCE_DATE_EPOCH" PACKAGER="$PACKAGER" makepkg --syncdeps --noconfirm --log --holdver'
    } > "$copydir/chrootbuild"
    chmod 0755 "$copydir/chrootbuild"
    if [ -z "$BUILD_MAKEPKG_CONF_SHA256" ]; then
        BUILD_MAKEPKG_CONF_SHA256="$(sha256sum "$copydir/etc/makepkg.conf" | awk '{print $1}')"
        echo "build_makepkg_conf_sha256=$BUILD_MAKEPKG_CONF_SHA256" >> "$META_STAGE/arch-environment.txt"
    fi
}

install_built_packages_in_chroot() {
    local copydir="$1" name="$2"
    local -a built=() local_files=()
    local pkg base count
    shopt -s nullglob
    built=("$PKG_STAGE"/*.pkg.tar.zst)
    shopt -u nullglob
    [ "${#built[@]}" -gt 0 ] || return 0
    install -d -m 0755 "$copydir/var/lib/zankouria-built"
    for pkg in "${built[@]}"; do
        base="${pkg##*/}"
        cp -- "$pkg" "$copydir/var/lib/zankouria-built/$base"
        local_files+=("/var/lib/zankouria-built/$base")
    done
    count="$(grep -cE '^[[:space:]]*LocalFileSigLevel[[:space:]]*=' "$copydir/etc/pacman.conf" || true)"
    [ "$count" -eq 1 ] || \
        die "pacman.conf del chroot sin LocalFileSigLevel único para $name"
    # Solo en la copia desechable del chroot: los paquetes recién construidos
    # aún no llevan firma de repo; la política Required del chroot base y del
    # repositorio publicado no cambia.
    sed -E 's|^[[:space:]]*LocalFileSigLevel[[:space:]]*=.*|LocalFileSigLevel = Optional|' \
        "$copydir/etc/pacman.conf" > "$copydir/etc/pacman-local.conf"
    arch-nspawn "$copydir" --no-new-privileges=yes \
        /usr/bin/pacman --config /etc/pacman-local.conf -U --noconfirm --nodeps --nodeps \
        "${local_files[@]}" > "$LOG_STAGE/local-built-$name.log" 2>&1 || \
        die "No se pudieron preinstalar paquetes Zankouria ya construidos para $name"
    rm -rf "$copydir/var/lib/zankouria-built" "$copydir/etc/pacman-local.conf"
}

install_chroot_dependencies() {
    local copydir="$1" pkg_dir="$2" name="$3"
    local srcinfo="$LOG_STAGE/deps-$name.srcinfo"
    local errlog="$LOG_STAGE/deps-$name-print.err"
    local installlog="$LOG_STAGE/deps-$name-install.log"
    local zaklog="$LOG_STAGE/deps-$name-zankouria-check.log"
    local deps_output rc kind dep
    local -a repo_deps=() zak_deps=() all_deps=()
    set +e
    arch-nspawn "$copydir" --no-new-privileges=yes \
        --bind-ro="$pkg_dir:/startdir" /chrootdeps > "$srcinfo" 2> "$errlog"
    rc=$?
    set -e
    [ "$rc" -eq 0 ] || die "makepkg --printsrcinfo falló para $name (rc=$rc); ver $errlog"
    if ! deps_output="$(python3 - "$srcinfo" <<'PY'
import re
import sys

deps = []
for line in open(sys.argv[1], encoding="utf-8"):
    match = re.match(r"^\t(?:depends|makedepends|checkdepends) = (.+)$", line.rstrip("\n"))
    if not match:
        continue
    value = match.group(1).strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9@._+:<>=-]*", value):
        raise SystemExit(f"STOP: dependencia inválida en .SRCINFO: {value!r}")
    deps.append(value)
for item in sorted(set(deps)):
    kind = "zankouria" if item.startswith("zankouria-") else "repo"
    print(kind, item)
PY
)"; then
        die "Dependencias .SRCINFO inválidas para $name"
    fi
    while read -r kind dep; do
        [ -n "${kind:-}" ] || continue
        all_deps+=("$dep")
        case "$kind" in
            zankouria) zak_deps+=("$dep") ;;
            repo) repo_deps+=("$dep") ;;
            *) die "Tipo de dependencia desconocido para $name: $kind" ;;
        esac
    done <<< "$deps_output"
    install_built_packages_in_chroot "$copydir" "$name"
    if [ "${#zak_deps[@]}" -gt 0 ]; then
        arch-nspawn "$copydir" --no-new-privileges=yes \
            /usr/bin/pacman -T "${zak_deps[@]}" > "$zaklog" 2>&1 || \
            die "Dependencias Zankouria no satisfechas por el orden de build para $name: ${zak_deps[*]}"
    fi
    if [ "${#repo_deps[@]}" -gt 0 ]; then
        arch-nspawn "$copydir" --no-new-privileges=yes \
            /usr/bin/pacman -Sy --noconfirm --needed "${repo_deps[@]}" \
            > "$installlog" 2>&1 || \
            die "No se pudieron preinstalar dependencias del snapshot para $name: ${repo_deps[*]}"
    else
        : > "$installlog"
    fi
    echo "preinstalled_deps=$name:${all_deps[*]:-none}" >> "$LOG_STAGE/dependencies.log"
}

echo "== Zankouria clean chroot build: $BUILD_ID =="
echo "mode=$BUILD_MODE source_date_epoch=$SOURCE_DATE_EPOCH packager=$PACKAGER"
if [ "$BUILD_MODE" = "rolling-experimental" ]; then
    echo "CLASIFICACIÓN: NON-REPRODUCIBLE/experimental (repos Arch rolling, flag explícito)"
else
    echo "modo=$BUILD_MODE trust_domain=${ZANKOURIA_TRUST_DOMAIN:-}"
fi

check_posix_fs "$WORK" "El volumen de build"
if [ "$IS_SNAPSHOT_MODE" -eq 1 ] && [ -d /arch-snapshot ]; then
    check_posix_fs /arch-snapshot "El snapshot montado"
fi

# Verificación exacta del staging de inputs y del manifiesto host.
[ -f "$BUILD_INPUTS_TOOL" ] || die "Falta herramienta de inputs $BUILD_INPUTS_TOOL"
[ -f "$EFFECTIVE_PACMAN_CHECK_TOOL" ] || die "Falta validador de pacman efectivo $EFFECTIVE_PACMAN_CHECK_TOOL"
[ -f "$BUILD_INPUTS_MANIFEST" ] || die "Falta $BUILD_INPUTS_MANIFEST"
[ -n "${BUILD_INPUTS_HOST_SHA256:-}" ] && [[ "$BUILD_INPUTS_HOST_SHA256" =~ ^[0-9a-f]{64}$ ]] || \
    die "Falta BUILD_INPUTS_HOST_SHA256 válido"
HOST_INPUTS_ACTUAL_SHA="$(sha256sum "$BUILD_INPUTS_MANIFEST" | awk '{print $1}')"
[ "$HOST_INPUTS_ACTUAL_SHA" = "$BUILD_INPUTS_HOST_SHA256" ] || \
    die "build-inputs.json host alterado en el contenedor"
python3 "$BUILD_INPUTS_TOOL" verify \
    --inputs "$INPUTS_DIR" \
    --manifest "$BUILD_INPUTS_MANIFEST" \
    --expected-sha256 "$BUILD_INPUTS_HOST_SHA256" 2>&1 | tee "$LOG_STAGE/build-inputs-verify.log"
require_ro_mount "$INPUTS_DIR" "El staging de inputs /inputs"
if [ "$IS_SNAPSHOT_MODE" -eq 1 ]; then
    [ -d /arch-snapshot ] || die "Falta snapshot montado en /arch-snapshot"
    require_ro_mount /arch-snapshot "El snapshot /arch-snapshot"
    require_ro_mount /arch-pacman.conf "El pacman.conf del snapshot"
    require_ro_mount /arch-snapshot.lock "El lock del snapshot"
fi

if [ ! -s /etc/machine-id ]; then
    systemd-machine-id-setup >/dev/null 2>&1 || echo "0123456789abcdef0123456789abcdef" > /etc/machine-id
fi

# Configuración pacman: snapshot de D o copia explícita rolling para la prueba.
PACMAN_CONF_SRC=""
LOCK_INNER_SHA=""
LOCK_TRUST_DOMAIN=""
if [ "$IS_SNAPSHOT_MODE" -eq 1 ]; then
    [ -f "$SNAPSHOT_CONF_IN" ] || die "Falta $SNAPSHOT_CONF_IN"
    [ -n "${SNAPSHOT_CONF_SHA256:-}" ] && [[ "$SNAPSHOT_CONF_SHA256" =~ ^[0-9a-f]{64}$ ]] || \
        die "Falta SNAPSHOT_CONF_SHA256 válido para el pacman.conf del snapshot"
    PACMAN_CONF_SRC="$SNAPSHOT_CONF_IN"
    PACMAN_CONF_SOURCE_SHA="$(sha256sum "$PACMAN_CONF_SRC" | awk '{print $1}')"
    [ "$PACMAN_CONF_SOURCE_SHA" = "$SNAPSHOT_CONF_SHA256" ] || \
        die "pacman.conf cambió entre la validación del host y el contenedor"
    [ "$(sha256sum "$INPUTS_DIR/config/pacman.conf" | awk '{print $1}')" = "$SNAPSHOT_CONF_SHA256" ] || \
        die "pacman.conf del staging de inputs no coincide con el hash validado"
    [ "$(sha256sum "$INPUTS_DIR/config/arch-snapshot.lock" | awk '{print $1}')" = "${SNAPSHOT_LOCK_SHA256:-}" ] || \
        die "arch-snapshot.lock del staging de inputs no coincide con el hash validado"
    if grep -vE '^[[:space:]]*#' "$PACMAN_CONF_SRC" | grep -iE 'TrustAll|(^|[[:space:]])Never([[:space:]]|$)|(^|[[:space:]])Optional([[:space:]]|$)|^[[:space:]]*Include|^[[:space:]]*Server[[:space:]]*=[[:space:]]*(https?|ftp)://' >/dev/null; then
        die "El pacman.conf del snapshot contiene SigLevel debilitado, Include o Server remoto"
    fi
    if grep -vE '^[[:space:]]*#' "$PACMAN_CONF_SRC" | grep -E '@[A-Za-z0-9_./:+-]*[A-Za-z0-9_]@|<[^<>]*>' >/dev/null; then
        die "El pacman.conf del snapshot contiene marcadores sin renderizar"
    fi
    if grep -vE '^[[:space:]]*#' "$PACMAN_CONF_SRC" | grep -iE '^[[:space:]]*Include[[:space:]]*=[[:space:]]*/etc/pacman\.d/mirrorlist' >/dev/null; then
        die "El pacman.conf del snapshot no debe incluir /etc/pacman.d/mirrorlist"
    fi
    for repo in core extra; do
        [ -d "/arch-snapshot/repos/$repo/os/x86_64" ] || \
            die "El snapshot no expone repos/$repo/os/x86_64 dentro del contenedor (arch-nspawn file://)"
    done
    if grep -qE '^[[:space:]]*\[zankouria\]' "$PACMAN_CONF_SRC"; then
        [ -f /arch-snapshot/repos/zankouria/os/x86_64/zankouria.db ] || \
            die "El snapshot no expone la DB de [zankouria] dentro del contenedor"
    fi
elif [ "$BUILD_MODE" = "rolling-experimental" ]; then
    PACMAN_CONF_SRC="/etc/pacman.conf"
    if grep -vE '^[[:space:]]*#' "$PACMAN_CONF_SRC" | grep -iE 'TrustAll|SigLevel[^#]*\bNever\b' >/dev/null; then
        die "pacman.conf del contenedor contiene TrustAll o SigLevel Never"
    fi
    PACMAN_CONF_SOURCE_SHA="$(sha256sum "$PACMAN_CONF_SRC" | awk '{print $1}')"
fi

cp "$PACMAN_CONF_SRC" "$WORK/pacman.conf"
if [ "$BUILD_MODE" = "rolling-experimental" ]; then
    # El contenedor Arch trae LocalFileSigLevel=Optional; la prueba rolling lo endurece.
    if grep -qE '^[[:space:]]*#?[[:space:]]*LocalFileSigLevel' "$WORK/pacman.conf"; then
        sed -i -E 's|^[[:space:]]*#?[[:space:]]*LocalFileSigLevel.*|LocalFileSigLevel = Required|' "$WORK/pacman.conf"
    else
        sed -i '0,/^\[options\]/s//[options]\nLocalFileSigLevel = Required/' "$WORK/pacman.conf"
    fi
    if grep -qE '^[[:space:]]*#?[[:space:]]*RemoteFileSigLevel' "$WORK/pacman.conf"; then
        sed -i -E 's|^[[:space:]]*#?[[:space:]]*RemoteFileSigLevel.*|RemoteFileSigLevel = Required|' "$WORK/pacman.conf"
    else
        sed -i '0,/^\[options\]/s//[options]\nRemoteFileSigLevel = Required/' "$WORK/pacman.conf"
    fi
    if grep -vE '^[[:space:]]*#' "$WORK/pacman.conf" | grep -iE 'TrustAll|(^|[[:space:]])Never([[:space:]]|$)|(^|[[:space:]])Optional([[:space:]]|$)' >/dev/null; then
        die "pacman.conf efectivo rolling contiene política de firma debilitada"
    fi
    if ! grep -qE '^[[:space:]]*LocalFileSigLevel[[:space:]]*=[[:space:]]*Required[[:space:]]*$' "$WORK/pacman.conf" || \
       ! grep -qE '^[[:space:]]*RemoteFileSigLevel[[:space:]]*=[[:space:]]*Required[[:space:]]*$' "$WORK/pacman.conf"; then
        die "pacman.conf efectivo rolling no exige LocalFileSigLevel/RemoteFileSigLevel Required"
    fi
fi
if ! grep -qE '^[[:space:]]*NoExtract[[:space:]]*=.*etc/pacman\.conf' "$WORK/pacman.conf"; then
    printf '\nNoExtract = etc/pacman.conf etc/pacman.d/mirrorlist\n' >> "$WORK/pacman.conf"
fi
grep -qE '^[[:space:]]*NoExtract[[:space:]]*=.*etc/pacman\.conf' "$WORK/pacman.conf" || \
    die "No se pudo fijar NoExtract en el pacman.conf efectivo"
PACMAN_CONF="$WORK/pacman.conf"
# El hash original ($SNAPSHOT_CONF_SHA256) se valida sobre el archivo fuente
# montado y el staging; este hash es el del archivo efectivo derivado en $WORK.
PACMAN_CONF_EFFECTIVE_SHA="$(sha256sum "$PACMAN_CONF" | awk '{print $1}')"
CONTAINER_PACMAN_CONF_SHA="$(sha256sum /etc/pacman.conf | awk '{print $1}')"

if [ "$IS_SNAPSHOT_MODE" -eq 1 ]; then
    [ -n "${ARCH_SNAPSHOT_ID:-}" ] || die "Falta ARCH_SNAPSHOT_ID en modo snapshot"
    [ -n "${ZANKOURIA_TRUST_DOMAIN:-}" ] || die "Falta ZANKOURIA_TRUST_DOMAIN en modo snapshot"
    case "$ZANKOURIA_TRUST_DOMAIN" in
        zankouria-test|zankouria-production) ;;
        upstream-arch) die "ZANKOURIA_TRUST_DOMAIN='upstream-arch' es incompatible con snapshot Zankouria" ;;
        *) die "ZANKOURIA_TRUST_DOMAIN desconocido: $ZANKOURIA_TRUST_DOMAIN" ;;
    esac
    [ -n "${SNAPSHOT_LOCK_IN:-}" ] && [ -f "$SNAPSHOT_LOCK_IN" ] && [ ! -L "$SNAPSHOT_LOCK_IN" ] || \
        die "Falta arch-snapshot.lock regular montado para validar en el builder"
    LOCK_INNER_SHA="$(sha256sum "$SNAPSHOT_LOCK_IN" | awk '{print $1}')"
    [ "$LOCK_INNER_SHA" = "${SNAPSHOT_LOCK_SHA256:-}" ] || \
        die "arch-snapshot.lock cambió entre la validación del host y el contenedor"
    [ -n "${SNAPSHOT_MANIFEST_SHA256:-}" ] && [[ "$SNAPSHOT_MANIFEST_SHA256" =~ ^[0-9a-f]{64}$ ]] || \
        die "Falta SNAPSHOT_MANIFEST_SHA256 válido"
    [ -n "${SNAPSHOT_CHECKSUMS_SHA256:-}" ] && [[ "$SNAPSHOT_CHECKSUMS_SHA256" =~ ^[0-9a-f]{64}$ ]] || \
        die "Falta SNAPSHOT_CHECKSUMS_SHA256 válido"
    [ -f /arch-snapshot/ARCH-SNAPSHOT.json ] && [ ! -L /arch-snapshot/ARCH-SNAPSHOT.json ] || \
        die "Falta ARCH-SNAPSHOT.json regular en el snapshot montado"
    [ -f /arch-snapshot/checksums.sha256 ] && [ ! -L /arch-snapshot/checksums.sha256 ] || \
        die "Falta checksums.sha256 regular en el snapshot montado"
    if ! snapshot_eval="$(python3 - \
        "$SNAPSHOT_LOCK_IN" "$INPUTS_DIR/config/arch-snapshot.lock" \
        "$PACMAN_CONF_SRC" "$INPUTS_DIR/config/pacman.conf" \
        "$SNAPSHOT_DIR_HOST" /arch-snapshot \
        /arch-snapshot/ARCH-SNAPSHOT.json /arch-snapshot/checksums.sha256 \
        "$ARCH_SNAPSHOT_ID" "$ZANKOURIA_TRUST_DOMAIN" \
        "$SNAPSHOT_LOCK_SHA256" "$SNAPSHOT_CONF_SHA256" \
        "$SNAPSHOT_MANIFEST_SHA256" "$SNAPSHOT_CHECKSUMS_SHA256" <<'PY'
import hashlib
import json
import os
import posixpath
import re
import shlex
import stat
import sys

(
    lock_path,
    inputs_lock_path,
    conf_path,
    inputs_conf_path,
    snapshot_dir_host,
    snapshot_root,
    manifest_path,
    checksums_path,
    expected_id,
    expected_domain,
    expected_lock_sha,
    expected_conf_sha,
    expected_manifest_sha,
    expected_checksums_sha,
) = sys.argv[1:15]
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def fail(message):
    raise SystemExit(f"STOP: {message}")


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class DuplicateKeyError(Exception):
    pass


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKeyError(key)
        result[key] = value
    return result


def load_json_strict(path, label):
    raw = open(path, "rb").read()
    if raw.startswith(b"\xef\xbb\xbf"):
        fail(f"{label}: BOM UTF-8 no permitido")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        fail(f"{label} no es UTF-8 válido: {exc}")
    try:
        value = json.loads(text, object_pairs_hook=no_duplicates)
    except DuplicateKeyError as exc:
        fail(f"{label}: clave duplicada '{exc}'")
    except Exception as exc:
        fail(f"{label}: JSON inválido ({exc})")
    if not isinstance(value, dict):
        fail(f"{label}: debe ser objeto JSON")
    return value


if sha256_file(lock_path) != expected_lock_sha:
    fail("arch-snapshot.lock cambió entre la validación del host y el contenedor")
if sha256_file(inputs_lock_path) != expected_lock_sha:
    fail("arch-snapshot.lock del staging no coincide con el hash validado")
if sha256_file(conf_path) != expected_conf_sha:
    fail("pacman.conf cambió entre la validación del host y el contenedor")
if sha256_file(inputs_conf_path) != expected_conf_sha:
    fail("pacman.conf del staging no coincide con el hash validado")
if sha256_file(manifest_path) != expected_manifest_sha:
    fail("ARCH-SNAPSHOT.json montado no coincide con el hash validado en el host")
if sha256_file(checksums_path) != expected_checksums_sha:
    fail("checksums.sha256 montado no coincide con el hash validado en el host")

lock = load_json_strict(lock_path, "arch-snapshot.lock")
if lock.get("schema_version") != "1.0" or lock.get("kind") != "zankouria.arch-snapshot.lock":
    fail("arch-snapshot.lock no cumple kind/schema_version D")
if lock.get("architecture") != "x86_64" or lock.get("manifest_role") != "release-manifest":
    fail("arch-snapshot.lock con architecture/manifest_role inválidos")
if lock.get("arch_snapshot_id") != expected_id:
    fail("arch_snapshot_id del lock no coincide con ARCH_SNAPSHOT_ID")
domain = lock.get("trust_domain")
if domain not in {"zankouria-test", "zankouria-production"}:
    fail(f"lock.trust_domain inválido: {domain!r}")
if domain != expected_domain:
    fail(f"lock.trust_domain={domain!r} != ZANKOURIA_TRUST_DOMAIN={expected_domain!r}")
manifest_hash_obj = lock.get("manifest_sha256")
checksums_hash_obj = lock.get("checksums_sha256")
if not isinstance(manifest_hash_obj, dict) or set(manifest_hash_obj) != {"algorithm", "value"}:
    fail("lock.manifest_sha256 inválido")
if manifest_hash_obj.get("algorithm") != "sha256" or manifest_hash_obj.get("value") != expected_manifest_sha:
    fail("lock.manifest_sha256 no coincide con el manifiesto montado")
if not isinstance(checksums_hash_obj, dict) or set(checksums_hash_obj) != {"algorithm", "value"}:
    fail("lock.checksums_sha256 inválido")
if checksums_hash_obj.get("algorithm") != "sha256" or checksums_hash_obj.get("value") != expected_checksums_sha:
    fail("lock.checksums_sha256 no coincide con checksums.sha256 montado")

manifest = load_json_strict(manifest_path, "ARCH-SNAPSHOT.json")
if manifest.get("schema_version") != "1.0" or manifest.get("kind") != "zankouria.arch-snapshot":
    fail("ARCH-SNAPSHOT.json no cumple kind/schema_version")
if manifest.get("architecture") != "x86_64":
    fail("ARCH-SNAPSHOT.json con architecture inválida")
if manifest.get("arch_snapshot_id") != expected_id:
    fail("ARCH-SNAPSHOT.json con arch_snapshot_id distinto")
if manifest.get("trust_domain") is not None and manifest.get("trust_domain") != expected_domain:
    fail("ARCH-SNAPSHOT.json con trust_domain incoherente")

raw_repos = manifest.get("repositories")
if not isinstance(raw_repos, list) or not raw_repos:
    fail("ARCH-SNAPSHOT.json sin repositories")
repos = {}
for entry in raw_repos:
    if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
        fail("ARCH-SNAPSHOT.json repositories[] inválido")
    name = entry["name"]
    if name in repos:
        fail(f"ARCH-SNAPSHOT.json repositorio duplicado: {name}")
    repos[name] = entry
for required_repo in ("core", "extra"):
    if required_repo not in repos:
        fail(f"ARCH-SNAPSHOT.json sin repositorio {required_repo}")
root_real = os.path.realpath(snapshot_root)
db_expected = {}
for repo_name in ("core", "extra"):
    entry = repos[repo_name]
    db_filename = entry.get("db_filename")
    db_sha = entry.get("db_sha256")
    db_size = entry.get("db_size_bytes")
    if not isinstance(db_filename, str) or not db_filename or "/" in db_filename or db_filename in {".", ".."}:
        fail(f"ARCH-SNAPSHOT.json db_filename inválido en {repo_name}")
    if not isinstance(db_sha, str) or not HEX64.fullmatch(db_sha):
        fail(f"ARCH-SNAPSHOT.json db_sha256 inválido en {repo_name}")
    if not isinstance(db_size, int) or isinstance(db_size, bool) or db_size <= 0:
        fail(f"ARCH-SNAPSHOT.json db_size_bytes inválido en {repo_name}")
    rel = f"repos/{repo_name}/os/x86_64/{db_filename}"
    full = os.path.join(root_real, rel)
    if os.path.islink(full):
        fail(f"Snapshot: DB symlink no permitido: {rel}")
    if not os.path.isfile(full):
        fail(f"Snapshot: falta DB regular {rel}")
    real = os.path.realpath(full)
    if not real.startswith(root_real + os.sep):
        fail(f"Snapshot: DB fuera del snapshot: {rel}")
    if os.path.getsize(real) != db_size:
        fail(f"Snapshot: tamaño de DB {rel} no coincide con el manifiesto")
    if sha256_file(real) != db_sha:
        fail(f"Snapshot: sha256 de DB {rel} no coincide con el manifiesto")
    db_expected[rel] = db_sha

keyring = manifest.get("keyring")
if not isinstance(keyring, dict):
    fail("ARCH-SNAPSHOT.json sin keyring fijado")
if keyring.get("package") != "archlinux-keyring":
    fail("ARCH-SNAPSHOT.json keyring.package inválido")
key_version = keyring.get("version")
if not isinstance(key_version, str) or not key_version.strip():
    fail("ARCH-SNAPSHOT.json keyring.version inválido")
key_dir_rel = keyring.get("extracted_directory")
if not isinstance(key_dir_rel, str) or not key_dir_rel or key_dir_rel.startswith("/") or "\\" in key_dir_rel:
    fail("ARCH-SNAPSHOT.json keyring.extracted_directory inválido")
parts = key_dir_rel.split("/")
if any(part in ("", ".", "..") for part in parts) or posixpath.normpath(key_dir_rel) != key_dir_rel:
    fail("ARCH-SNAPSHOT.json keyring.extracted_directory insegura")
raw_files = keyring.get("extracted_files")
if not isinstance(raw_files, list) or len(raw_files) != 3:
    fail("ARCH-SNAPSHOT.json keyring.extracted_files inválido")
required_names = {"archlinux.gpg", "archlinux-trusted", "archlinux-revoked"}
key_hashes = {}
for item in raw_files:
    if not isinstance(item, dict) or set(item) != {"path", "sha256", "size_bytes"}:
        fail("ARCH-SNAPSHOT.json keyring.extracted_files[] con claves inválidas")
    name = item["path"]
    digest = item["sha256"]
    size = item["size_bytes"]
    if name not in required_names or name in key_hashes:
        fail(f"ARCH-SNAPSHOT.json archivo de keyring inesperado/duplicado: {name!r}")
    if not isinstance(digest, str) or not HEX64.fullmatch(digest):
        fail(f"ARCH-SNAPSHOT.json keyring {name} sha256 inválido")
    if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
        fail(f"ARCH-SNAPSHOT.json keyring {name} size_bytes inválido")
    rel = f"{key_dir_rel}/{name}"
    full = os.path.join(root_real, rel)
    if os.path.islink(full) or not os.path.isfile(full):
        fail(f"Snapshot: falta archivo de keyring regular {rel}")
    if os.path.getsize(full) != size:
        fail(f"Snapshot: tamaño de keyring {rel} no coincide con el manifiesto")
    if sha256_file(full) != digest:
        fail(f"Snapshot: sha256 de keyring {rel} no coincide con el manifiesto")
    key_hashes[name] = digest
if set(key_hashes) != required_names:
    fail("ARCH-SNAPSHOT.json keyring incompleto")

try:
    checksums_raw = open(checksums_path, "rb").read()
except OSError as exc:
    fail(f"checksums.sha256 ilegible: {exc}")
if checksums_raw.startswith(b"\xef\xbb\xbf"):
    fail("checksums.sha256: BOM UTF-8 no permitido")
try:
    checksums_text = checksums_raw.decode("utf-8")
except UnicodeDecodeError as exc:
    fail(f"checksums.sha256 UTF-8 inválido: {exc}")
checksum_entries = {}
line_re = re.compile(r"^([0-9a-f]{64}) [ *](.+)$")
for lineno, line in enumerate(checksums_text.splitlines(), 1):
    if not line.strip():
        continue
    match = line_re.fullmatch(line)
    if not match:
        fail(f"checksums.sha256:{lineno}: formato inválido")
    digest, rel = match.groups()
    if rel.startswith("/") or ".." in rel.split("/") or rel in checksum_entries:
        fail(f"checksums.sha256:{lineno}: ruta inválida/duplicada: {rel}")
    checksum_entries[rel] = digest
if checksum_entries.get("ARCH-SNAPSHOT.json") != expected_manifest_sha:
    fail("checksums.sha256 no fija ARCH-SNAPSHOT.json con el hash del lock")
for rel, digest in db_expected.items():
    if checksum_entries.get(rel) != digest:
        fail(f"checksums.sha256 no fija la DB {rel} con el hash del manifiesto")
for name, digest in key_hashes.items():
    rel = f"{key_dir_rel}/{name}"
    if checksum_entries.get(rel) != digest:
        fail(f"checksums.sha256 no fija el keyring {rel} con su hash")


def walk_tree(root):
    found = set()
    for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        for dirname in dirnames:
            candidate = os.path.join(dirpath, dirname)
            info = os.lstat(candidate)
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
                fail(f"Snapshot: entrada no regular/symlink: {os.path.relpath(candidate, root)}")
        for filename in filenames:
            candidate = os.path.join(dirpath, filename)
            rel = os.path.relpath(candidate, root).replace(os.sep, "/")
            info = os.lstat(candidate)
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
                fail(f"Snapshot: archivo no regular/symlink: {rel}")
            found.add(rel)
    return found


actual_tree = walk_tree(root_real)
allowed_tree = set(checksum_entries) | {"checksums.sha256", "checksums.sha256.sig"}
required_tree = set(checksum_entries) | {"checksums.sha256"}
missing_tree = sorted(required_tree - actual_tree)
extra_tree = sorted(actual_tree - allowed_tree)
if missing_tree or extra_tree:
    fail(
        "Snapshot: árbol no coincide con checksums.sha256: "
        f"faltan={missing_tree} sobran={extra_tree}"
    )
for rel, digest in checksum_entries.items():
    if sha256_file(os.path.join(root_real, rel)) != digest:
        fail(f"Snapshot: checksum no coincide: {rel}")

print(f"LOCK_TRUST_DOMAIN={shlex.quote(domain)}")
print(f"SNAPSHOT_KEYRING_VERSION={shlex.quote(key_version)}")
print(f"SNAPSHOT_KEYRING_REL_DIR={shlex.quote(key_dir_rel)}")
print(f"SNAPSHOT_KEYRING_GPG_SHA256={shlex.quote(key_hashes['archlinux.gpg'])}")
print(f"SNAPSHOT_KEYRING_TRUSTED_SHA256={shlex.quote(key_hashes['archlinux-trusted'])}")
print(f"SNAPSHOT_KEYRING_REVOKED_SHA256={shlex.quote(key_hashes['archlinux-revoked'])}")
PY
)"; then
        die "Snapshot/keyring/lock inválidos dentro del contenedor; fallo cerrado"
    fi
    eval "$snapshot_eval"
    cp "$SNAPSHOT_LOCK_IN" "$META_STAGE/arch-snapshot.lock"
    SNAPSHOT_MOUNT_OPTS="$(findmnt -n -o OPTIONS /arch-snapshot 2>/dev/null || true)"
    case ",$SNAPSHOT_MOUNT_OPTS," in
        *,ro,*) ;;
        *) die "El snapshot montado en /arch-snapshot no es read-only (mount options: ${SNAPSHOT_MOUNT_OPTS:-desconocidas})" ;;
    esac
fi

# Keyring: snapshot-experimental usa exclusivamente el keyring fijado del snapshot.
GPG_DIR_CONTAINER="$(pacman-conf --config "$PACMAN_CONF" GPGDir 2>/dev/null | head -n1 | tr -d '[:space:]' || true)"
[ -n "$GPG_DIR_CONTAINER" ] || die "No se pudo resolver GPGDir de pacman.conf"
case "$GPG_DIR_CONTAINER" in
    /*) ;;
    *) die "GPGDir efectivo no es absoluto: $GPG_DIR_CONTAINER" ;;
esac
if [ "$IS_SNAPSHOT_MODE" -eq 1 ]; then
    KEYRING_SRC="/arch-snapshot/$SNAPSHOT_KEYRING_REL_DIR"
    [ -d "$KEYRING_SRC" ] || die "Falta directorio de keyring fijado en el snapshot: $KEYRING_SRC"
    key_hashes=(
        "archlinux.gpg:$SNAPSHOT_KEYRING_GPG_SHA256"
        "archlinux-trusted:$SNAPSHOT_KEYRING_TRUSTED_SHA256"
        "archlinux-revoked:$SNAPSHOT_KEYRING_REVOKED_SHA256"
    )
    for item in "${key_hashes[@]}"; do
        name="${item%%:*}"
        expected="${item##*:}"
        [ -f "$KEYRING_SRC/$name" ] && [ ! -L "$KEYRING_SRC/$name" ] || \
            die "Falta archivo regular de keyring fijado: $KEYRING_SRC/$name"
        [ "$(sha256sum "$KEYRING_SRC/$name" | awk '{print $1}')" = "$expected" ] || \
            die "Hash de keyring fijado no coincide: $name"
        install -m 0644 "$KEYRING_SRC/$name" "/usr/share/pacman/keyrings/$name"
    done
    KEYRING_SOURCE="snapshot-pinned"
    for probe_dir in "$GPG_DIR_CONTAINER" /etc/pacman.d/gnupg; do
        probe_dir="${probe_dir%/}"
        [ -n "$probe_dir" ] || continue
        if [ "$probe_dir" = "$GPG_DIR_PROBE" ] && [ -n "$GPG_DIR_PROBE" ]; then
            continue
        fi
        GPG_DIR_PROBE="$probe_dir"
        rm -rf "$probe_dir"
        install -d -m 700 "$probe_dir"
        pacman-key --gpgdir "$probe_dir" --init >/dev/null 2>&1 || \
            die "No se pudo inicializar GPGDir $probe_dir con keyring fijado"
        pacman-key --gpgdir "$probe_dir" --populate-from /usr/share/pacman/keyrings --populate archlinux \
            >/dev/null 2>&1 || die "No se pudo poblar GPGDir $probe_dir desde keyring fijado"
    done
else
    KEYRING_SOURCE="rolling-image-experimental"
    rm -rf "$GPG_DIR_CONTAINER"
    install -d -m 700 "$GPG_DIR_CONTAINER"
    pacman-key --gpgdir "$GPG_DIR_CONTAINER" --init >/dev/null 2>&1 || die "No se pudo inicializar GPGDir rolling"
    pacman-key --gpgdir "$GPG_DIR_CONTAINER" --populate archlinux >/dev/null 2>&1 || \
        die "No se pudo poblar el keyring archlinux del contenedor"
fi

echo "== Instalando devtools y utilidades en el contenedor =="
command -v makepkg >/dev/null 2>&1 || die "Falta makepkg en el contenedor builder"
MAKEPKG_VERSION="$(makepkg --version 2>/dev/null | head -n1 || true)"
[ -n "$MAKEPKG_VERSION" ] || die "No se pudo leer la versión de makepkg"
if ! MAKEPKG_HELP_OUTPUT="$(makepkg --help 2>/dev/null)"; then
    die "No se pudo ejecutar makepkg --help (versión: $MAKEPKG_VERSION)"
fi
grep -F -- '--verifysource' <<< "$MAKEPKG_HELP_OUTPUT" >/dev/null || \
    die "makepkg del contenedor no soporta --verifysource (versión: $MAKEPKG_VERSION)"
MAKEPKG_CONF_SHA256="$(sha256sum /etc/makepkg.conf | awk '{print $1}')"
pacman -Sy --noconfirm --needed --config "$PACMAN_CONF" \
    devtools dbus namcap btrfs-progs libarchive 2>&1 | tee "$LOG_STAGE/tools-install.log"
DEVTOOLS_VERSION="$(pacman -Q devtools 2>/dev/null | awk '{print $2}')"
[ -n "$DEVTOOLS_VERSION" ] || die "No se pudo verificar la versión de devtools instalada"

mkdir -p /run/systemd/nspawn /run/dbus
dbus-daemon --system --fork
sleep 1

# Docker no ejecuta systemd como PID 1: --keep-unit evita crear un scope systemd.
mkdir -p /usr/local/bin
cat > /usr/local/bin/systemd-nspawn <<'EOF'
#!/bin/bash
exec /usr/bin/systemd-nspawn --keep-unit "$@"
EOF
chmod +x /usr/local/bin/systemd-nspawn

[[ "$BUILDER_UID" =~ ^[0-9]+$ ]] || die "ZANKOURIA_INNER_BUILDER_UID debe ser numérico"
[[ "$BUILDER_GID" =~ ^[0-9]+$ ]] || die "ZANKOURIA_INNER_BUILDER_GID debe ser numérico"
[ "$BUILDER_UID" -ne 0 ] || die "El UID interno de builder no puede ser 0"
[ "$BUILDER_GID" -ne 0 ] || die "El GID interno de builder no puede ser 0"
[ "$BUILDER_UID" != "$HOST_UID" ] || \
    die "El UID interno de builder ($BUILDER_UID) no puede coincidir con HOST_UID"
[ "$BUILDER_GID" != "$HOST_GID" ] || \
    die "El GID interno de builder ($BUILDER_GID) no puede coincidir con HOST_GID"
if ! getent group "$BUILDER_GID" >/dev/null 2>&1; then
    groupadd -g "$BUILDER_GID" builder
fi
if ! id builder >/dev/null 2>&1; then
    if getent passwd "$BUILDER_UID" >/dev/null 2>&1; then
        die "El UID interno $BUILDER_UID ya está en uso por otro usuario del contenedor"
    fi
    useradd -m -u "$BUILDER_UID" -g "$BUILDER_GID" -s /bin/bash builder
fi
BUILDER_UID_ACTUAL="$(id -u builder)"
BUILDER_GID_ACTUAL="$(id -g builder)"
[ "$BUILDER_UID_ACTUAL" = "$BUILDER_UID" ] || \
    die "UID efectivo de builder ($BUILDER_UID_ACTUAL) != UID interno configurado ($BUILDER_UID)"
[ "$BUILDER_GID_ACTUAL" = "$BUILDER_GID" ] || \
    die "GID efectivo de builder ($BUILDER_GID_ACTUAL) != GID interno configurado ($BUILDER_GID)"
export SUDO_USER=builder

import_upstream_pgp_key "/home/builder/.gnupg" "/home/builder" \
    "$BUILDER_UID_ACTUAL" "$BUILDER_GID_ACTUAL" "builder"

cat > "$META_STAGE/arch-environment.txt" <<EOF
builder_image=${BUILDER_IMAGE:-unknown}
builder_image_digest=${BUILDER_IMAGE_DIGEST:-}
build_context=${BUILD_CONTEXT:-local}
mode=$BUILD_MODE
trust_domain=${TRUST_DOMAIN:-}
zankouria_trust_domain=${ZANKOURIA_TRUST_DOMAIN:-}
lock_trust_domain=$LOCK_TRUST_DOMAIN
arch_snapshot_id=${ARCH_SNAPSHOT_ID:-}
snapshot_label=${SNAPSHOT_LABEL:-}
snapshot_dir_host=${SNAPSHOT_DIR_HOST:-}
snapshot_lock_sha256=$LOCK_INNER_SHA
snapshot_manifest_sha256=${SNAPSHOT_MANIFEST_SHA256:-}
snapshot_checksums_sha256=${SNAPSHOT_CHECKSUMS_SHA256:-}
snapshot_verification_status=${SNAPSHOT_VERIFICATION_STATUS:-}
verifier_sha256=${VERIFIER_SHA256:-}
verifier_version=${VERIFIER_VERSION:-}
verifier_report_sha256=${VERIFIER_REPORT_SHA256:-}
verifier_generated_at=${VERIFIER_GENERATED_AT:-}
verified_at_utc=${VERIFIED_AT_UTC:-}
snapshot_mount_options=$SNAPSHOT_MOUNT_OPTS
chroot_build_method=arch-nspawn-makepkg-nonroot-sin-flags-de-omision
builder_uid=$BUILDER_UID
builder_gid=$BUILDER_GID
builder_uid_differs_host=1
builder_sudoers=none
builder_sudo_binary=removed-in-chroot
chroot_no_new_privileges=yes
dependency_installation=preinstalled-root-before-builder
keyring_source=${KEYRING_SOURCE:-}
keyring_archlinux_gpg_sha256=${SNAPSHOT_KEYRING_GPG_SHA256:-}
keyring_archlinux_trusted_sha256=${SNAPSHOT_KEYRING_TRUSTED_SHA256:-}
keyring_archlinux_revoked_sha256=${SNAPSHOT_KEYRING_REVOKED_SHA256:-}
upstream_pgp_key_sha256=$UPSTREAM_PGP_KEY_SHA256
upstream_pgp_key_primary_fpr=$UPSTREAM_PGP_KEY_PRIMARY
upstream_pgp_key_signing_subkey=$UPSTREAM_PGP_KEY_SIGNING_SUBKEY
upstream_pgp_key_gnupg=builder-home-and-chroot-build
container_privileged=0
container_cap_drop=all
container_cap_effective=$ISOLATION_CAP_EFF
container_cap_bounding=$ISOLATION_CAP_BND
container_no_new_privileges=$ISOLATION_NO_NEW_PRIVS
container_seccomp=$ISOLATION_SECCOMP
container_cgroup_mode=$ISOLATION_CGROUP_MODE
container_devices_sha256=$ISOLATION_DEVICES_SHA256
container_devices_count=$ISOLATION_DEVICES_COUNT
container_isolation_profile=cap-drop-all-explicit-caps-default-seccomp-no-new-privileges
pacman_conf_sha256=$PACMAN_CONF_SOURCE_SHA
effective_pacman_conf_sha256=$PACMAN_CONF_EFFECTIVE_SHA
container_pacman_conf_sha256=$CONTAINER_PACMAN_CONF_SHA
container_id=$(sed -n 's/^ID=//p' /etc/os-release | tr -d '"' | head -n1)
container_pretty_name=$(sed -n 's/^PRETTY_NAME=//p' /etc/os-release | tr -d '"' | head -n1)
container_build_id=$(sed -n 's/^BUILD_ID=//p' /etc/os-release | head -n1)
pacman_version=$(pacman -Q pacman 2>/dev/null | awk '{print $2}')
makepkg_version=$MAKEPKG_VERSION
makepkg_conf_sha256=$MAKEPKG_CONF_SHA256
gpg_version=$(gpg --version 2>/dev/null | awk 'NR==1{print $3}')
devtools_version=$DEVTOOLS_VERSION
fakeroot_version=$(pacman -Q fakeroot 2>/dev/null || echo unknown)
namcap_version=$(pacman -Q namcap 2>/dev/null || echo unknown)
btrfs_progs_version=$(pacman -Q btrfs-progs 2>/dev/null || echo unknown)
archlinux_keyring_version=$(pacman -Q archlinux-keyring 2>/dev/null || echo unknown)
snapshot_dir_mounted=$([ -d /arch-snapshot ] && echo 1 || echo 0)
snapshot_conf_present=$([ -f /arch-pacman.conf ] && echo 1 || echo 0)
EOF

if [ -d /arch-snapshot ]; then
    find /arch-snapshot -type f \( \
        -name '*.db' -o -name '*.db.tar.*' -o -name '*.db.sig' -o -name '*.db.tar.*.sig' \
        -o -name '*.files' -o -name '*.files.tar.*' \) -print0 2>/dev/null |
        sort -z | xargs -0 -r sha256sum > "$LOG_STAGE/snapshot-db.sha256" 2>/dev/null || true
fi
if [ "$BUILD_MODE" = "rolling-experimental" ]; then
    pacman -Q > "$LOG_STAGE/container-packages.txt" 2>/dev/null || true
fi

echo "== Estageando fuentes fijadas en volumen POSIX =="
cp -a "$INPUTS_DIR/sources/zankouria-packages" "$SRC_STAGE/zankouria-packages"
cp -a "$INPUTS_DIR/sources/zankouria-branding" "$SRC_STAGE/zankouria-branding"
python3 "$BUILD_INPUTS_TOOL" verify-tree \
    --manifest "$BUILD_INPUTS_MANIFEST" \
    --prefix "sources/zankouria-packages" \
    --dir "$SRC_STAGE/zankouria-packages"
python3 "$BUILD_INPUTS_TOOL" verify-tree \
    --manifest "$BUILD_INPUTS_MANIFEST" \
    --prefix "sources/zankouria-branding" \
    --dir "$SRC_STAGE/zankouria-branding"
if [ -d "$INPUTS_DIR/sources/upstream-cache" ]; then
    [ ! -L "$INPUTS_DIR/sources/upstream-cache" ] || \
        die "sources/upstream-cache no puede ser symlink"
    cp -a "$INPUTS_DIR/sources/upstream-cache" "$SRC_STAGE/upstream-cache"
    python3 "$BUILD_INPUTS_TOOL" verify-tree \
        --manifest "$BUILD_INPUTS_MANIFEST" \
        --prefix "sources/upstream-cache" \
        --dir "$SRC_STAGE/upstream-cache"
fi
chown -R "$HOST_UID:$HOST_GID" "$SRC_STAGE"
chmod -R a+rX "$SRC_STAGE"

declare -A pkg_dir_of
mapfile -t discovered_dirs < <(find "$SRC_STAGE/zankouria-packages/packages" "$SRC_STAGE/zankouria-branding/packages/branding" -name PKGBUILD -printf '%h\n' | sort)
for dir in "${discovered_dirs[@]}"; do
    pkgname="$(read_pkgname "$dir/PKGBUILD")"
    [ -z "${pkg_dir_of[$pkgname]:-}" ] || die "pkgname duplicado entre PKGBUILDs: $pkgname"
    pkg_dir_of["$pkgname"]="$dir"
done
mapfile -t found_sorted < <(printf '%s\n' "${!pkg_dir_of[@]}" | sort)
mapfile -t expected_sorted < <(printf '%s\n' "${EXPECTED_PACKAGES[@]}" | sort)
if [ "${found_sorted[*]}" != "${expected_sorted[*]}" ]; then
    die "PKGBUILDs inesperados: ${found_sorted[*]}"
fi

# Orden explícito de dependencias entre paquetes Zankouria (no alfabético).
build_names=("${EXPECTED_PACKAGES[@]}")
if [ -n "${ONLY_PACKAGE:-}" ]; then
    [ -n "${pkg_dir_of[$ONLY_PACKAGE]:-}" ] || die "Paquete desconocido: $ONLY_PACKAGE"
    build_names=("$ONLY_PACKAGE")
fi

echo "== Creando chroot limpio con mkarchroot =="
mkdir -p "$CHROOT_STAGE"
mkarchroot -C "$PACMAN_CONF" -f "$PACMAN_CONF:/etc/pacman.conf" \
    "$CHROOT_ROOT" base-devel 2>&1 | tee "$LOG_STAGE/mkarchroot.log"
[ -f "$CHROOT_ROOT/.arch-chroot" ] || die "mkarchroot no creó .arch-chroot"
[ -f "$CHROOT_ROOT/etc/pacman.conf" ] || die "mkarchroot no dejó /etc/pacman.conf"
cp "$PACMAN_CONF" "$CHROOT_ROOT/etc/pacman.conf"
rm -f "$CHROOT_ROOT/etc/pacman.conf.pacnew"

# Keyring fijado del snapshot dentro del chroot (nunca el de la imagen base en snapshot).
if [ "$IS_SNAPSHOT_MODE" -eq 1 ]; then
    install -d -m 0755 "$CHROOT_ROOT/usr/share/pacman/keyrings"
    for item in "${key_hashes[@]}"; do
        name="${item%%:*}"
        install -m 0644 "$KEYRING_SRC/$name" "$CHROOT_ROOT/usr/share/pacman/keyrings/$name"
    done
fi
CHROOT_GPG_DIR="$CHROOT_ROOT${GPG_DIR_CONTAINER%/}"
rm -rf "$CHROOT_GPG_DIR"
install -d -m 700 "$CHROOT_GPG_DIR"
install -d -m 700 "$CHROOT_ROOT/etc/pacman.d/gnupg"
arch-nspawn "$CHROOT_ROOT" pacman-key --gpgdir "${GPG_DIR_CONTAINER%/}" --init \
    > "$LOG_STAGE/chroot-keyring-init.log" 2>&1 || die "No se pudo inicializar el keyring del chroot"
arch-nspawn "$CHROOT_ROOT" pacman-key --gpgdir "${GPG_DIR_CONTAINER%/}" \
    --populate-from /usr/share/pacman/keyrings --populate archlinux \
    > "$LOG_STAGE/chroot-keyring-populate.log" 2>&1 || \
    die "No se pudo poblar el keyring del chroot"
CHROOT_MAKEPKG_VERSION="$(arch-nspawn "$CHROOT_ROOT" makepkg --version 2>/dev/null | head -n1 || true)"
[ -n "$CHROOT_MAKEPKG_VERSION" ] || die "No se pudo leer la versión de makepkg del chroot"
[ "$CHROOT_MAKEPKG_VERSION" = "$MAKEPKG_VERSION" ] || \
    die "Versión de makepkg del chroot ('$CHROOT_MAKEPKG_VERSION') no coincide con la del contenedor ('$MAKEPKG_VERSION')"
CHROOT_PACMAN_VERSION="$(arch-nspawn "$CHROOT_ROOT" pacman -Q pacman 2>/dev/null | awk '{print $2}' || true)"
[ -n "$CHROOT_PACMAN_VERSION" ] || die "No se pudo verificar pacman dentro del chroot"
CHROOT_MAKEPKG_CONF_SHA256="$(sha256sum "$CHROOT_ROOT/etc/makepkg.conf" | awk '{print $1}')"
# Validación de la configuración efectiva real dentro del chroot.
arch-nspawn "$CHROOT_ROOT" pacman-conf > "$LOG_STAGE/effective-pacman-conf.txt" 2> "$LOG_STAGE/effective-pacman-conf.err"
python3 "$EFFECTIVE_PACMAN_CHECK_TOOL" \
    --mode "$BUILD_MODE" \
    --input "$LOG_STAGE/effective-pacman-conf.txt" \
    --source-conf "$PACMAN_CONF" 2>&1 | tee "$LOG_STAGE/effective-pacman-validation.log"
cp "$CHROOT_ROOT/etc/pacman.conf" "$LOG_STAGE/effective-chroot-pacman.conf"
CHROOT_PACMAN_CONF_EFFECTIVE_SHA="$(sha256sum "$CHROOT_ROOT/etc/pacman.conf" | awk '{print $1}')"
cat >> "$META_STAGE/arch-environment.txt" <<EOF
chroot_pacman_version=$CHROOT_PACMAN_VERSION
chroot_makepkg_version=$CHROOT_MAKEPKG_VERSION
chroot_makepkg_conf_sha256=$CHROOT_MAKEPKG_CONF_SHA256
effective_chroot_pacman_conf_sha256=$CHROOT_PACMAN_CONF_EFFECTIVE_SHA
EOF

declare -A pkg_version_of pkg_arch_of pkg_file_of pkg_repo_of pkg_commit_of pkg_relpath_of pkg_pkgname_of

for name in "${build_names[@]}"; do
    pkg_dir="${pkg_dir_of[$name]}"
    echo "===== BUILD $name ====="
    case "$pkg_dir" in
        "$SRC_STAGE/zankouria-packages"/*)
            src_repo="zankouria-packages"
            src_commit="$LOCK_PACKAGES_SHA"
            ;;
        "$SRC_STAGE/zankouria-branding"/*)
            src_repo="zankouria-branding"
            src_commit="$LOCK_BRANDING_SHA"
            ;;
        *)
            die "Paquete fuera de los checkouts esperados: $pkg_dir"
            ;;
    esac
    rel_path="${pkg_dir#"$SRC_STAGE"/}"
    python3 "$BUILD_INPUTS_TOOL" verify-tree \
        --manifest "$BUILD_INPUTS_MANIFEST" \
        --prefix "sources/$rel_path" \
        --dir "$pkg_dir"
    chmod -R a-w "$pkg_dir"
    # El PKGBUILD se evalúa como usuario builder no root sobre árbol read-only.
    read -r e_pkgname e_pkgver e_pkgrel e_arch < <(
        cd "$pkg_dir"
        runuser -u builder -- env -i \
            PATH=/usr/local/sbin:/usr/local/bin:/usr/bin:/bin \
            HOME=/home/builder \
            CARCH=x86_64 \
            bash --noprofile --norc -c \
            'set -euo pipefail; source ./PKGBUILD >&2; printf "%s %s %s %s\n" "$pkgname" "$pkgver" "$pkgrel" "${arch[0]}"'
    )
    [ -n "$e_pkgname" ] && [ -n "$e_pkgver" ] && [ -n "$e_pkgrel" ] && [ -n "$e_arch" ] || \
        die "No se pudo leer pkgname/pkgver/pkgrel/arch de $name"
    [ "$e_pkgname" = "$name" ] || \
        die "$name: pkgname '$e_pkgname' no coincide con el PKGBUILD descubierto"

    pkg_out="$WORK/pkgout/$name"
    rm -rf "$pkg_out"
    mkdir -p "$pkg_out/pkg" "$pkg_out/log" "$pkg_out/srcpkg" "$pkg_out/src" \
        "$pkg_out/verify-build" "$pkg_out/verify-log"
    chown -R "$BUILDER_UID:$BUILDER_GID" "$pkg_out"
    if [ -d "$SRC_STAGE/upstream-cache" ]; then
        mapfile -t upstream_cache_files < <(find "$SRC_STAGE/upstream-cache" -mindepth 1 -maxdepth 1 -type f | sort)
        for upstream_cache_file in "${upstream_cache_files[@]}"; do
            install -m 0644 -o "$BUILDER_UID" -g "$BUILDER_GID" \
                -- "$upstream_cache_file" "$pkg_out/src/$(basename "$upstream_cache_file")"
        done
    fi

    echo "== Verificación de fuentes con makepkg --verifysource (usuario builder no root): $name =="
    set +e
    (
        cd "$pkg_dir"
        runuser -u builder -- env \
            HOME=/home/builder \
            CARCH=x86_64 \
            PKGDEST="$pkg_out/pkg" \
            LOGDEST="$pkg_out/verify-log" \
            SRCPKGDEST="$pkg_out/srcpkg" \
            SRCDEST="$pkg_out/src" \
            BUILDDIR="$pkg_out/verify-build" \
            SOURCE_DATE_EPOCH="$SOURCE_DATE_EPOCH" \
            PACKAGER="$PACKAGER" \
            makepkg --noconfirm --verifysource
    ) 2>&1 | tee "$LOG_STAGE/verifysource-$name.log"
    vrc=${PIPESTATUS[0]}
    set -e
    if [ "$vrc" -ne 0 ]; then
        die "makepkg --verifysource falló para $name (rc=$vrc); no se ejecuta el build en chroot"
    fi
    python3 "$BUILD_INPUTS_TOOL" verify-tree \
        --manifest "$BUILD_INPUTS_MANIFEST" \
        --prefix "sources/$rel_path" \
        --dir "$pkg_dir"

    copydir="$CHROOT_STAGE/work-$name"
    prepare_chroot_copy "$copydir"
    install_chroot_dependencies "$copydir" "$pkg_dir" "$name"
    # Las dependencias (p. ej. polkit vía KDE/SDDM) pueden reinstalar pkexec u
    # otros binarios de elevación en la copia; limpiar de nuevo antes del build.
    sanitize_chroot_elevation "$copydir"
    extra_bind_args=()
    if [ "$src_repo" = "zankouria-branding" ]; then
        extra_bind_args=("--bind-ro=$SRC_STAGE/zankouria-branding/branding:/branding")
    fi
    set +e
    arch-nspawn "$copydir" --no-new-privileges=yes \
        --bind="$pkg_out/pkg:/pkgdest" \
        --bind="$pkg_out/log:/logdest" \
        --bind="$pkg_out/srcpkg:/srcpkgdest" \
        --bind="$pkg_out/src:/srcdest" \
        --bind-ro="$pkg_dir:/startdir" \
        "${extra_bind_args[@]}" \
        --tmpfs="/tmp:mode=1777,nosuid,nodev,size=50%,nr_inodes=2m" \
        /chrootbuild 2>&1 | tee "$LOG_STAGE/build-$name.log"
    brc=${PIPESTATUS[0]}
    set -e
    [ "$brc" -eq 0 ] || die "makepkg en chroot falló para $name (rc=$brc)"
    remove_chroot_copy "$copydir"

    expected_file="${e_pkgname}-${e_pkgver}-${e_pkgrel}-${e_arch}.pkg.tar.zst"
    mapfile -t produced < <(find "$pkg_out/pkg" -maxdepth 1 -name '*.pkg.tar.zst' -printf '%f\n' | sort)
    [ "${#produced[@]}" -eq 1 ] || die "$name produjo ${#produced[@]} paquetes (esperado 1)"
    [ "${produced[0]}" = "$expected_file" ] || die "$name produjo ${produced[0]} (esperado $expected_file)"
    cp -a "$pkg_out/pkg/$expected_file" "$PKG_STAGE/"

    mkdir -p "$LOG_STAGE/makepkg-$name"
    cp -a "$pkg_out/log/." "$LOG_STAGE/makepkg-$name/" 2>/dev/null || true

    pkg_version_of["$name"]="${e_pkgver}-${e_pkgrel}"
    pkg_arch_of["$name"]="$e_arch"
    pkg_file_of["$name"]="$expected_file"
    pkg_pkgname_of["$name"]="$e_pkgname"
    pkg_repo_of["$name"]="$src_repo"
    pkg_commit_of["$name"]="$src_commit"
    pkg_relpath_of["$name"]="$rel_path"
done

get_pkginfo() {
    awk -F' = ' -v key="$2" '$1 == key { print $2; exit }' "$1"
}

required_paths_for() {
    case "$1" in
        zankouria-base)
            printf '%s\n' usr/share/zankouria/os-release etc/zankouria/version
            ;;
        zankouria-keyring)
            printf '%s\n' usr/share/pacman/keyrings/zankouria.gpg usr/share/pacman/keyrings/zankouria-trusted
            ;;
        zankouria-cli)
            printf '%s\n' usr/bin/zankouria usr/lib/zankouria/zankourialib/cli.py usr/share/bash-completion/completions/zankouria
            ;;
        zankouria-branding)
            printf '%s\n' usr/share/zankouria/branding/logo-horizontal.svg usr/share/sddm/themes/zankouria/theme.conf etc/sddm.conf.d/10-zankouria-theme.conf
            ;;
        zankouria-kde-theme)
            printf '%s\n' usr/bin/zankouria-theme-apply usr/share/color-schemes/ZankouriaDark.colors usr/share/plasma/look-and-feel/org.zankouria.desktop/metadata.json
            ;;
        zankouria-wallpapers)
            printf '%s\n' usr/share/wallpapers/Zankouria/metadata.json usr/share/wallpapers/Zankouria/contents/images/3840x2160.png
            ;;
        zankouria-profiles)
            printf '%s\n' usr/share/zankouria/profiles/validate_profiles.py usr/share/zankouria/profiles/base/profile.yaml usr/share/zankouria/profiles/catalog/verified-packages.yaml
            ;;
        zankouria-calamares)
            printf '%s\n' usr/bin/calamares
            ;;
        zankouria-calamares-config)
            printf '%s\n' etc/calamares/settings.conf
            ;;
        hardware-probe)
            printf '%s\n' usr/bin/hardware-probe
            ;;
        *)
            return 1
            ;;
    esac
}

echo "== Validando artefactos =="
command -v bsdtar >/dev/null 2>&1 || die "Falta bsdtar en el contenedor builder"
: > "$LOG_STAGE/validation.log"
for name in "${build_names[@]}"; do
    file="${pkg_file_of[$name]}"
    pkgfile="$PKG_STAGE/$file"
    [ -f "$pkgfile" ] || die "Falta artefacto $pkgfile"

    bsdtar -xOf "$pkgfile" .PKGINFO > "$META_STAGE/$name.PKGINFO"
    bsdtar -xOf "$pkgfile" .BUILDINFO > "$META_STAGE/$name.BUILDINFO" 2>/dev/null || \
        die "$name: falta .BUILDINFO"
    bsdtar -tf "$pkgfile" | sed 's#^\./##; s#^/##' > "$META_STAGE/$name.contents"

    p_name="$(get_pkginfo "$META_STAGE/$name.PKGINFO" pkgname)"
    p_ver="$(get_pkginfo "$META_STAGE/$name.PKGINFO" pkgver)"
    p_arch="$(get_pkginfo "$META_STAGE/$name.PKGINFO" arch)"
    p_builddate="$(get_pkginfo "$META_STAGE/$name.PKGINFO" builddate)"
    p_packager="$(get_pkginfo "$META_STAGE/$name.PKGINFO" packager)"
    p_license="$(get_pkginfo "$META_STAGE/$name.PKGINFO" license)"

    [ "$p_name" = "${pkg_pkgname_of[$name]}" ] || die "$name: .PKGINFO pkgname=$p_name"
    [ "$p_ver" = "${pkg_version_of[$name]}" ] || die "$name: .PKGINFO pkgver=$p_ver"
    [ "$p_arch" = "${pkg_arch_of[$name]}" ] || die "$name: .PKGINFO arch=$p_arch"
    [ -n "$p_builddate" ] || die "$name: .PKGINFO sin builddate"
    [ -n "$p_packager" ] || die "$name: .PKGINFO sin packager"
    [ -n "$p_license" ] || die "$name: .PKGINFO sin license"
    [ "$p_packager" = "$PACKAGER" ] || die "$name: packager '$p_packager' != '$PACKAGER'"
    [ -s "$META_STAGE/$name.contents" ] || die "$name: paquete sin contenido"
    if grep -Eq '^/|(^|/)\.\.(/|$)' "$META_STAGE/$name.contents"; then
        die "$name: ruta peligrosa en el paquete"
    fi
    while IFS= read -r req; do
        grep -Fxq "$req" "$META_STAGE/$name.contents" || die "$name: falta ruta requerida $req"
    done < <(required_paths_for "$name")

    if [ "$name" = "zankouria-keyring" ] && [ -n "${DEV_KEY_SHA256:-}" ]; then
        embedded_sha="$(bsdtar -xOf "$pkgfile" usr/share/pacman/keyrings/zankouria.gpg | sha256sum | awk '{print $1}')"
        [ "$embedded_sha" = "$DEV_KEY_SHA256" ] || die "zankouria-keyring: clave embebida no coincide con la clave dev"
    fi

    namcap_log="$LOG_STAGE/namcap-$name.log"
    namcap_rc=127
    namcap_pkgbuild_rc=127
    if command -v namcap >/dev/null 2>&1; then
        set +e
        echo "== namcap $file ==" > "$namcap_log"
        namcap "$pkgfile" >> "$namcap_log" 2>&1
        namcap_rc=$?
        echo "== namcap ${pkg_relpath_of[$name]}/PKGBUILD ==" >> "$namcap_log"
        namcap "${pkg_dir_of[$name]}/PKGBUILD" >> "$namcap_log" 2>&1
        namcap_pkgbuild_rc=$?
        set -e
    else
        echo "namcap no disponible en el contenedor" > "$namcap_log"
    fi

    {
        echo "pkgname=$p_name"
        echo "pkgver=$p_ver"
        echo "arch=$p_arch"
        echo "filename=$file"
        echo "builddate=$p_builddate"
        echo "packager=$p_packager"
        echo "license=$p_license"
        echo "source_repository=${pkg_repo_of[$name]}"
        echo "source_commit=${pkg_commit_of[$name]}"
        echo "pkgbuild_path=${pkg_relpath_of[$name]}/PKGBUILD"
        echo "namcap_exit=$namcap_rc"
        echo "namcap_pkgbuild_exit=$namcap_pkgbuild_rc"
    } > "$META_STAGE/$name.meta"

    echo "OK $name $p_ver $p_arch $file (namcap=$namcap_rc, pkgbuild_namcap=$namcap_pkgbuild_rc)" | tee -a "$LOG_STAGE/validation.log"
done

staged_count="$(find "$PKG_STAGE" -maxdepth 1 -name '*.pkg.tar.zst' | wc -l)"
[ "$staged_count" -eq "${#build_names[@]}" ] || die "Cantidad inesperada de artefactos estageados: $staged_count"

if [ "$IS_SNAPSHOT_MODE" -eq 1 ]; then
    {
        echo "snapshot_immutability_check=start"
        [ "$(sha256sum "$SNAPSHOT_LOCK_IN" | awk '{print $1}')" = "$SNAPSHOT_LOCK_SHA256" ] || die "arch-snapshot.lock cambió durante el build (inmutabilidad)"
        [ "$(sha256sum /arch-snapshot/ARCH-SNAPSHOT.json | awk '{print $1}')" = "$SNAPSHOT_MANIFEST_SHA256" ] || die "ARCH-SNAPSHOT.json cambió durante el build (inmutabilidad)"
        [ "$(sha256sum /arch-snapshot/checksums.sha256 | awk '{print $1}')" = "$SNAPSHOT_CHECKSUMS_SHA256" ] || die "checksums.sha256 cambió durante el build (inmutabilidad)"
        [ "$(sha256sum "$SNAPSHOT_CONF_IN" | awk '{print $1}')" = "$SNAPSHOT_CONF_SHA256" ] || die "pacman.conf cambió durante el build (inmutabilidad)"
        [ "$(sha256sum "$INPUTS_DIR/config/pacman.conf" | awk '{print $1}')" = "$SNAPSHOT_CONF_SHA256" ] || die "pacman.conf del staging cambió durante el build (inmutabilidad)"
        [ "$(sha256sum "$INPUTS_DIR/config/arch-snapshot.lock" | awk '{print $1}')" = "$SNAPSHOT_LOCK_SHA256" ] || die "lock del staging cambió durante el build (inmutabilidad)"
        for item in "${key_hashes[@]}"; do
            name="${item%%:*}"
            expected="${item##*:}"
            [ "$(sha256sum "/arch-snapshot/$SNAPSHOT_KEYRING_REL_DIR/$name" | awk '{print $1}')" = "$expected" ] || \
                die "keyring fijado $name cambió durante el build (inmutabilidad)"
        done
        echo "snapshot_immutability_check=ok"
    } > "$LOG_STAGE/snapshot-immutability.log"
fi

echo "== Limpiando chroot =="
cleanup_chroot_safe
[ ! -e "$CHROOT_STAGE" ] || die "El chroot no se eliminó: $CHROOT_STAGE"

classification=""
case "$BUILD_MODE" in
    rolling-experimental)
        classification="NON-REPRODUCIBLE/experimental"
        cat > "$STAGE/NON-REPRODUCIBLE-EXPERIMENTAL.txt" <<EOF
NON-REPRODUCIBLE / experimental build
build_id=$BUILD_ID
mode=rolling-experimental
reason=ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1 con repos Arch rolling sin snapshot fijado de D
Uso permitido: prueba técnica de ZK-020. No usar como release ni como evidencia de reproducibilidad.
EOF
        ;;
    snapshot-experimental)
        classification="$BUILD_MODE"
        ;;
    *)
        die "BUILD_MODE inválido en clasificación: $BUILD_MODE"
        ;;
esac

python3 - "$META_STAGE/arch-environment.txt" "$WORK/container-inputs.json" <<'PY'
import json
import pathlib
import sys


def read_kv(path):
    data = {}
    for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            data[key.strip()] = value.strip()
    return data


env = read_kv(sys.argv[1])
container = {
    "toolchain": {
        "pacman_version": env.get("pacman_version", ""),
        "devtools_version": env.get("devtools_version", ""),
        "makepkg_version": env.get("makepkg_version", ""),
        "gpg_version": env.get("gpg_version", ""),
        "chroot_pacman_version": env.get("chroot_pacman_version", ""),
        "chroot_makepkg_version": env.get("chroot_makepkg_version", ""),
    },
    "makepkg_conf_sha256": env.get("makepkg_conf_sha256", ""),
    "chroot_makepkg_conf_sha256": env.get("chroot_makepkg_conf_sha256", ""),
    "build_makepkg_conf_sha256": env.get("build_makepkg_conf_sha256", ""),
    "pacman_conf_sha256": env.get("pacman_conf_sha256", ""),
    "effective_pacman_conf_sha256": env.get("effective_pacman_conf_sha256", ""),
    "effective_chroot_pacman_conf_sha256": env.get(
        "effective_chroot_pacman_conf_sha256", ""
    ),
    "container_pacman_conf_sha256": env.get("container_pacman_conf_sha256", ""),
    "keyring_source": env.get("keyring_source", ""),
    "upstream_pgp_key": {
        "sha256": env.get("upstream_pgp_key_sha256", ""),
        "primary_fingerprint": env.get("upstream_pgp_key_primary_fpr", ""),
        "signing_subkey": env.get("upstream_pgp_key_signing_subkey", ""),
        "gnupg_homes": env.get("upstream_pgp_key_gnupg", ""),
    },
    "builder_uid": env.get("builder_uid", ""),
    "builder_gid": env.get("builder_gid", ""),
    "builder_uid_differs_host": env.get("builder_uid_differs_host", ""),
    "builder_sudoers": env.get("builder_sudoers", ""),
    "builder_sudo_binary": env.get("builder_sudo_binary", ""),
    "chroot_no_new_privileges": env.get("chroot_no_new_privileges", ""),
    "dependency_installation": env.get("dependency_installation", ""),
    "chroot_build_method": env.get(
        "chroot_build_method", "arch-nspawn-makepkg-nonroot-sin-flags-de-omision"
    ),
    "source_verification": "makepkg-verifysource-non-root",
    "full_build_integrity": "makepkg-non-root-sin-flags-de-omision",
    "container_isolation": {
        "privileged": env.get("container_privileged", ""),
        "cap_drop": env.get("container_cap_drop", ""),
        "cap_effective": env.get("container_cap_effective", ""),
        "cap_bounding": env.get("container_cap_bounding", ""),
        "no_new_privileges": env.get("container_no_new_privileges", ""),
        "seccomp": env.get("container_seccomp", ""),
        "cgroup_mode": env.get("container_cgroup_mode", ""),
        "devices_sha256": env.get("container_devices_sha256", ""),
        "devices_count": env.get("container_devices_count", ""),
        "profile": env.get("container_isolation_profile", ""),
    },
}
pathlib.Path(sys.argv[2]).write_text(
    json.dumps(container, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
    encoding="utf-8",
)
PY
BUILD_INPUTS_SHA="$(python3 "$BUILD_INPUTS_TOOL" finalize \
    --manifest "$BUILD_INPUTS_MANIFEST" \
    --container-json "$WORK/container-inputs.json" \
    --output "$STAGE/build-inputs.json" \
    --expected-host-sha256 "$BUILD_INPUTS_HOST_SHA256")"
[[ "$BUILD_INPUTS_SHA" =~ ^[0-9a-f]{64}$ ]] || die "No se pudo finalizar build_inputs_sha256"
printf '%s  build-inputs.json\n' "$BUILD_INPUTS_SHA" > "$STAGE/build-inputs.sha256"
( cd "$STAGE" && sha256sum -c build-inputs.sha256 >/dev/null ) || \
    die "build-inputs.sha256 no verifica build-inputs.json"

echo "== Generando manifiesto y checksums =="
BUILD_INPUTS_SHA="$BUILD_INPUTS_SHA" python3 - "$STAGE" <<'PY'
import hashlib
import json
import os
import pathlib
import re
import sys

stage = pathlib.Path(sys.argv[1])


class DuplicateKeyError(Exception):
    pass


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKeyError(key)
        result[key] = value
    return result


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_kv(path: pathlib.Path) -> dict:
    data = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                data[k.strip()] = v.strip()
    return data


def lock_hash(lock, key):
    value = lock.get(key) if isinstance(lock, dict) else None
    if isinstance(value, dict):
        return value.get("value")
    return value


def load_json_strict(path: pathlib.Path, label: str) -> dict:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raise SystemExit(f"STOP: {label}: BOM UTF-8 no permitido")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SystemExit(f"STOP: {label} no es UTF-8 válido: {exc}")
    try:
        value = json.loads(text, object_pairs_hook=no_duplicates)
    except DuplicateKeyError as exc:
        raise SystemExit(f"STOP: {label}: clave duplicada '{exc}'")
    except Exception as exc:
        raise SystemExit(f"STOP: {label}: JSON inválido ({exc})")
    if not isinstance(value, dict):
        raise SystemExit(f"STOP: {label}: debe ser un objeto JSON")
    return value


def extracted_hash(raw_keyring, filename):
    extracted = raw_keyring.get("extracted_files")
    if isinstance(extracted, dict):
        return extracted.get(filename)
    if isinstance(extracted, list):
        for item in extracted:
            if isinstance(item, dict) and item.get("path") == filename:
                return item.get("sha256")
    return None


arch_env = read_kv(stage / "pkgmeta" / "arch-environment.txt")
mode = os.environ["BUILD_MODE"]
if mode not in {"rolling-experimental", "snapshot-experimental"}:
    raise SystemExit(f"STOP: BUILD_MODE inválido en manifiesto: {mode}")
try:
    release_ready = False
    blockers = json.loads(os.environ.get("VERIFIER_BLOCKERS_JSON", "[]"))
    verifier_checks = json.loads(os.environ.get("VERIFIER_CHECKS_JSON", "{}"))
except Exception as exc:
    raise SystemExit(f"STOP: metadatos del verificador inválidos: {exc}")
if mode == "snapshot-experimental":
    if not isinstance(blockers, list) or "ZK-030" not in blockers or "ZK-007" not in blockers:
        raise SystemExit("STOP: blockers experimentales ZK-030/ZK-007 ausentes")
    if not isinstance(verifier_checks, dict) or set(verifier_checks) != {
        "lock_schema", "file_hashes", "package_signatures", "database_integrity"
    } or not all(value is True for value in verifier_checks.values()):
        raise SystemExit("STOP: checks del verificador incompletos")
else:
    blockers = []
    verifier_checks = {}
packages = []
for meta_file in sorted((stage / "pkgmeta").glob("*.meta")):
    meta = read_kv(meta_file)
    pkgfile = stage / "packages" / meta["filename"]
    packages.append({
        "name": meta["pkgname"],
        "version": meta["pkgver"],
        "architecture": meta["arch"],
        "filename": meta["filename"],
        "sha256": sha256(pkgfile),
        "size_bytes": pkgfile.stat().st_size,
        "builddate": meta.get("builddate", ""),
        "packager": meta.get("packager", ""),
        "license": meta.get("license", ""),
        "source_repository": meta.get("source_repository", ""),
        "source_commit": meta.get("source_commit", ""),
        "pkgbuild_path": meta.get("pkgbuild_path", ""),
        "namcap_exit": meta.get("namcap_exit", ""),
        "namcap_pkgbuild_exit": meta.get("namcap_pkgbuild_exit", ""),
    })

logs = []
for path in sorted((stage / "logs").rglob("*")):
    if path.is_file():
        logs.append({
            "path": path.relative_to(stage).as_posix(),
            "sha256": sha256(path),
            "size_bytes": path.stat().st_size,
        })

complete_set = sorted(p["name"] for p in packages) == sorted([
    "hardware-probe", "zankouria-calamares", "zankouria-base",
    "zankouria-branding", "zankouria-calamares-config", "zankouria-cli",
    "zankouria-kde-theme", "zankouria-keyring", "zankouria-profiles",
    "zankouria-wallpapers",
])

snapshot_id = os.environ.get("ARCH_SNAPSHOT_ID", "")
snapshot_dir_host = os.environ.get("SNAPSHOT_DIR_HOST") or None
lock_obj = None
lock_sha = ""
snap_manifest = None
arch_snapshot = {}
arch_build_reference = None

if mode != "rolling-experimental":
    expected_domain = os.environ.get("ZANKOURIA_TRUST_DOMAIN", "")
    if expected_domain not in {"zankouria-test", "zankouria-production"}:
        raise SystemExit(f"STOP: ZANKOURIA_TRUST_DOMAIN inválido en contenedor: {expected_domain!r}")
    verification_status = os.environ.get("SNAPSHOT_VERIFICATION_STATUS", "")
    if verification_status != "experimental-pass":
        raise SystemExit("STOP: snapshot sin SNAPSHOT_VERIFICATION_STATUS=experimental-pass")
    lock_path = stage / "pkgmeta" / "arch-snapshot.lock"
    if not lock_path.is_file():
        raise SystemExit("STOP: falta copia de arch-snapshot.lock en el staging")
    lock_sha = sha256(lock_path)
    expected_lock_sha = os.environ.get("SNAPSHOT_LOCK_SHA256", "")
    if not expected_lock_sha or lock_sha != expected_lock_sha:
        raise SystemExit("STOP: arch-snapshot.lock no coincide con el hash validado en el host")
    lock_obj = load_json_strict(lock_path, "arch-snapshot.lock copiado")
    if lock_obj.get("arch_snapshot_id") != snapshot_id:
        raise SystemExit("STOP: arch_snapshot_id del lock no coincide con ARCH_SNAPSHOT_ID")
    trust_domain = lock_obj.get("trust_domain")
    if trust_domain not in {"zankouria-test", "zankouria-production"}:
        raise SystemExit(f"STOP: lock.trust_domain inválido: {trust_domain!r}")
    if trust_domain != expected_domain:
        raise SystemExit("STOP: lock.trust_domain no coincide con ZANKOURIA_TRUST_DOMAIN")

    snap_manifest_path = pathlib.Path("/arch-snapshot/ARCH-SNAPSHOT.json")
    if not snap_manifest_path.is_file():
        raise SystemExit("STOP: falta /arch-snapshot/ARCH-SNAPSHOT.json en el snapshot montado")
    snap_manifest = load_json_strict(snap_manifest_path, "ARCH-SNAPSHOT.json")
    if snap_manifest.get("arch_snapshot_id") != snapshot_id:
        raise SystemExit("STOP: arch_snapshot_id de ARCH-SNAPSHOT.json no coincide")
    if snap_manifest.get("architecture") != "x86_64":
        raise SystemExit("STOP: ARCH-SNAPSHOT.json con architecture distinta de x86_64")
    if snap_manifest.get("kind") != "zankouria.arch-snapshot" or snap_manifest.get("schema_version") != "1.0":
        raise SystemExit("STOP: ARCH-SNAPSHOT.json no cumple kind/schema_version")
    if sha256(snap_manifest_path) != os.environ.get("SNAPSHOT_MANIFEST_SHA256", ""):
        raise SystemExit("STOP: ARCH-SNAPSHOT.json no coincide con el hash pin del host")
    checksums_path = pathlib.Path("/arch-snapshot/checksums.sha256")
    if not checksums_path.is_file() or sha256(checksums_path) != os.environ.get("SNAPSHOT_CHECKSUMS_SHA256", ""):
        raise SystemExit("STOP: checksums.sha256 no coincide con el hash pin del host")

    manifest_sha = lock_hash(lock_obj, "manifest_sha256") or ""
    checksums_sha = lock_hash(lock_obj, "checksums_sha256") or ""
    snapshot_date = snap_manifest.get("snapshot_date_utc")
    captured_at = snap_manifest.get("captured_at_utc")
    architecture = lock_obj.get("architecture")
    repositories = []
    keyring = None
    closure = None
    raw_repos = snap_manifest.get("repositories")
    if isinstance(raw_repos, list):
        repositories = [
            {
                "name": repo.get("name"),
                "db_filename": repo.get("db_filename"),
                "db_sha256": repo.get("db_sha256"),
                "db_size_bytes": repo.get("db_size_bytes"),
                "source_url": repo.get("source_url"),
            }
            for repo in raw_repos if isinstance(repo, dict)
        ]
    raw_keyring = snap_manifest.get("keyring")
    if isinstance(raw_keyring, dict):
        signature = raw_keyring.get("signature")
        package_signature_sha = raw_keyring.get("package_signature_sha256")
        if package_signature_sha is None and isinstance(signature, dict):
            package_signature_sha = signature.get("sha256")
        keyring = {
            "package": raw_keyring.get("package"),
            "version": raw_keyring.get("version"),
            "package_sha256": raw_keyring.get("package_sha256") or raw_keyring.get("sha256"),
            "package_signature_sha256": package_signature_sha,
            "archlinux_gpg_sha256": raw_keyring.get("archlinux_gpg_sha256") or extracted_hash(raw_keyring, "archlinux.gpg"),
            "archlinux_trusted_sha256": raw_keyring.get("archlinux_trusted_sha256") or extracted_hash(raw_keyring, "archlinux-trusted"),
            "archlinux_revoked_sha256": raw_keyring.get("archlinux_revoked_sha256") or extracted_hash(raw_keyring, "archlinux-revoked"),
        }
    raw_closure = snap_manifest.get("closure")
    if isinstance(raw_closure, dict):
        closure = {
            "mode": raw_closure.get("mode"),
            "package_count": raw_closure.get("package_count"),
            "sha256": raw_closure.get("sha256"),
        }
    else:
        raw_scope = snap_manifest.get("scope")
        if isinstance(raw_scope, dict):
            closure = {
                "mode": raw_scope.get("mode"),
                "package_count": raw_scope.get("package_count"),
                "sha256": raw_scope.get("closure_sha256"),
            }
    if not snapshot_date:
        match = re.match(r"^arch-x86_64-(\d{4}-\d{2}-\d{2})-", snapshot_id)
        if match:
            snapshot_date = match.group(1)

    arch_snapshot = {
        "label": os.environ.get("SNAPSHOT_LABEL", ""),
        "mode": mode,
        "arch_snapshot_id": snapshot_id,
        "schema_version": lock_obj.get("schema_version"),
        "kind": lock_obj.get("kind"),
        "architecture": architecture,
        "manifest_role": lock_obj.get("manifest_role"),
        "trust_domain": trust_domain,
        "manifest_sha256": manifest_sha,
        "checksums_sha256": checksums_sha,
        "lock_sha256": lock_sha,
        "snapshot_base_url": lock_obj.get("snapshot_base_url"),
        "offline_bundle": lock_obj.get("offline_bundle"),
        "snapshot_date_utc": snapshot_date,
        "captured_at_utc": captured_at,
        "snapshot_dir": snapshot_dir_host,
        "lock_fields": lock_obj,
        "pacman_conf_sha256": arch_env.get("pacman_conf_sha256", ""),
        "effective_pacman_conf_sha256": arch_env.get(
            "effective_pacman_conf_sha256", arch_env.get("pacman_conf_sha256", "")
        ),
        "container_pacman_conf_sha256": arch_env.get("container_pacman_conf_sha256", ""),
        "snapshot_dir_mounted": arch_env.get("snapshot_dir_mounted", ""),
        "snapshot_mount_options": arch_env.get("snapshot_mount_options", ""),
        "verification_status": verification_status,
        "verifier_sha256": os.environ.get("VERIFIER_SHA256") or None,
        "verifier_version": os.environ.get("VERIFIER_VERSION") or None,
        "verifier_result": "pass",
        "verifier_scope": "experimental",
        "verifier_report_sha256": os.environ.get("VERIFIER_REPORT_SHA256") or None,
        "verifier_generated_at": os.environ.get("VERIFIER_GENERATED_AT") or None,
        "verifier_checks": verifier_checks,
        "release_ready": False,
        "blockers": blockers,
        "verified_at_utc": os.environ.get("VERIFIED_AT_UTC") or None,
        "immutability_verified": True,
    }

    raw_devtools = arch_env.get("devtools_version", "")
    devtools_version = raw_devtools
    if raw_devtools.startswith("devtools "):
        devtools_version = raw_devtools.split(" ", 1)[1]
    arch_build_reference = {
        "schema_version": "1.0",
        "arch_snapshot_id": snapshot_id,
        "arch_snapshot_lock_sha256": lock_sha,
        "manifest_sha256": manifest_sha,
        "checksums_sha256": checksums_sha,
        "pacman_conf_sha256": arch_env.get("pacman_conf_sha256", ""),
        "trust_domain": trust_domain,
        "architecture": architecture,
        "snapshot_date_utc": snapshot_date,
        "captured_at_utc": captured_at,
        "repositories": repositories,
        "keyring": keyring,
        "closure": closure,
        "verification_status": verification_status,
        "release_ready": False,
        "blockers": blockers,
        "verifier": {
            "name": "verify-arch-snapshot",
            "version": os.environ.get("VERIFIER_VERSION") or None,
            "sha256": os.environ.get("VERIFIER_SHA256") or None,
            "result": "pass",
            "scope": "experimental",
            "trust_domain": "upstream-arch",
            "report_sha256": os.environ.get("VERIFIER_REPORT_SHA256") or None,
            "generated_at": os.environ.get("VERIFIER_GENERATED_AT") or None,
            "checks": verifier_checks,
        },
        "build_inputs_sha256": os.environ.get("BUILD_INPUTS_SHA", ""),
        "build_inputs_host_sha256": os.environ.get("BUILD_INPUTS_HOST_SHA256", ""),
        "build_environment": {
            "builder": arch_env.get("build_context") or os.environ.get("BUILD_CONTEXT", "local"),
            "image_digest": arch_env.get("builder_image_digest") or None,
            "devtools_version": devtools_version or None,
            "devtools_package_sha256": None,
            "pacman_version": arch_env.get("pacman_version") or None,
            "gpg_version": arch_env.get("gpg_version") or None,
        },
        "verified_at_utc": os.environ.get("VERIFIED_AT_UTC") or None,
    }
    (stage / "arch-build-reference.json").write_text(
        json.dumps(arch_build_reference, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
else:
    arch_snapshot = {
        "label": "",
        "mode": mode,
        "arch_snapshot_id": None,
        "lock_sha256": None,
        "manifest_sha256": None,
        "checksums_sha256": None,
        "trust_domain": None,
        "snapshot_dir": None,
        "pacman_conf_sha256": arch_env.get("pacman_conf_sha256", ""),
        "effective_pacman_conf_sha256": arch_env.get(
            "effective_pacman_conf_sha256", arch_env.get("pacman_conf_sha256", "")
        ),
        "container_pacman_conf_sha256": arch_env.get("container_pacman_conf_sha256", ""),
        "snapshot_dir_mounted": arch_env.get("snapshot_dir_mounted", ""),
    }

classification_map = {
    "rolling-experimental": "NON-REPRODUCIBLE/experimental",
    "snapshot-experimental": "snapshot-experimental",
}
classification = classification_map[mode]
manifest = {
    "schema": "zankouria-build-manifest/0.1",
    "build_id": os.environ["BUILD_ID"],
    "classification": classification,
    "reproducibility_status": "not-claimed" if mode == "rolling-experimental" else "not-evaluated",
    "mode": mode,
    "release_ready": False,
    "blockers": blockers,
    "build_inputs_sha256": os.environ.get("BUILD_INPUTS_SHA", ""),
    "build_inputs_host_sha256": os.environ.get("BUILD_INPUTS_HOST_SHA256", ""),
    "build_inputs_file": "build-inputs.json",
    "build_inputs_host_file": "build-inputs.host.json",
    "complete_set": complete_set and not os.environ.get("ONLY_PACKAGE", ""),
    "only_package": os.environ.get("ONLY_PACKAGE", ""),
    "arch_snapshot": arch_snapshot,
    "arch_build_reference": arch_build_reference,
    "arch_environment": arch_env,
    "source_inputs": {
        "dependencies_lock_sha256": os.environ.get("LOCK_SHA256", ""),
        "zankouria_packages_sha": os.environ.get("LOCK_PACKAGES_SHA", ""),
        "zankouria_branding_sha": os.environ.get("LOCK_BRANDING_SHA", ""),
        "zankouria_linux_base": os.environ.get("LINUX_BASE", ""),
        "dev_key_sha256": os.environ.get("DEV_KEY_SHA256", ""),
        "dev_key_classification": "development-public-key-not-for-release" if os.environ.get("DEV_KEY_SHA256", "") else "",
    },
    "build_env": {
        "source_date_epoch": os.environ.get("SOURCE_DATE_EPOCH", ""),
        "packager": os.environ.get("PACKAGER", ""),
        "clean_chroot": True,
        "tool": "mkarchroot + arch-nspawn (makepkg no root, integridad activa)",
        "chroot_build_method": arch_env.get(
            "chroot_build_method", "arch-nspawn-makepkg-nonroot-sin-flags-de-omision"
        ),
        "builder_uid": arch_env.get("builder_uid", ""),
        "builder_gid": arch_env.get("builder_gid", ""),
        "builder_uid_differs_host": arch_env.get("builder_uid_differs_host", ""),
        "builder_sudoers": arch_env.get("builder_sudoers", ""),
        "builder_sudo_binary": arch_env.get("builder_sudo_binary", ""),
        "chroot_no_new_privileges": arch_env.get("chroot_no_new_privileges", ""),
        "dependency_installation": arch_env.get("dependency_installation", ""),
        "source_verification": "makepkg --verifysource como usuario builder no root; staging de PKGBUILD read-only",
        "full_build_integrity": "makepkg no root dentro del chroot sin flags de omision de integridad",
        "makepkg_version": arch_env.get("makepkg_version", ""),
        "chroot_makepkg_version": arch_env.get("chroot_makepkg_version", ""),
        "pacman_version": arch_env.get("pacman_version", ""),
        "devtools_version": arch_env.get("devtools_version", ""),
        "makepkg_conf_sha256": arch_env.get("makepkg_conf_sha256", ""),
        "chroot_makepkg_conf_sha256": arch_env.get("chroot_makepkg_conf_sha256", ""),
        "build_makepkg_conf_sha256": arch_env.get("build_makepkg_conf_sha256", ""),
        "keyring_source": arch_env.get("keyring_source", ""),
        "package_staging_readonly": True,
        "container_privileged": arch_env.get("container_privileged", ""),
        "container_cap_drop": arch_env.get("container_cap_drop", ""),
        "container_cap_effective": arch_env.get("container_cap_effective", ""),
        "container_no_new_privileges": arch_env.get("container_no_new_privileges", ""),
        "container_seccomp": arch_env.get("container_seccomp", ""),
        "container_cgroup_mode": arch_env.get("container_cgroup_mode", ""),
        "container_isolation_profile": arch_env.get("container_isolation_profile", ""),
    },
    "packages": packages,
    "logs": logs,
    "checksums_file": "SHA256SUMS",
}

(stage / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

checksum_lines = []
for sub in ("packages", "logs", "pkgmeta"):
    root = stage / sub
    if root.exists():
        for path in sorted(root.rglob("*")):
            if path.is_file():
                checksum_lines.append(f"{sha256(path)}  {path.relative_to(stage).as_posix()}")
for root_file in ("arch-build-reference.json", "build-inputs.json", "build-inputs.sha256"):
    if (stage / root_file).is_file():
        checksum_lines.append(f"{sha256(stage / root_file)}  {root_file}")
(stage / "SHA256SUMS").write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")
(stage / "manifest.sha256").write_text(f"{sha256(stage / 'manifest.json')}  manifest.json\n", encoding="utf-8")
PY

( cd "$STAGE" && sha256sum -c SHA256SUMS >/dev/null )
( cd "$STAGE" && sha256sum -c manifest.sha256 >/dev/null )

echo "== Persistiendo artefactos y logs en $BUILD_OUT =="
mkdir -p "$BUILD_OUT/logs" "$BUILD_OUT/packages" "$BUILD_OUT/pkgmeta"
cp -a "$PKG_STAGE/." "$BUILD_OUT/packages/"
cp -a "$LOG_STAGE/." "$BUILD_OUT/logs/"
cp -a "$META_STAGE/." "$BUILD_OUT/pkgmeta/"
cp -a "$STAGE/manifest.json" "$STAGE/SHA256SUMS" "$STAGE/manifest.sha256" \
    "$STAGE/build-inputs.json" "$STAGE/build-inputs.sha256" "$BUILD_OUT/"
if [ -f "$STAGE/arch-build-reference.json" ]; then
    cp -a "$STAGE/arch-build-reference.json" "$BUILD_OUT/"
fi
if [ -f "$STAGE/NON-REPRODUCIBLE-EXPERIMENTAL.txt" ]; then
    cp -a "$STAGE/NON-REPRODUCIBLE-EXPERIMENTAL.txt" "$BUILD_OUT/"
fi
finalize_build_output_permissions
persisted=1

# El log del orquestador lo escribe el host con tee; el host añade su hash al
# terminar para no incluirlo en el manifiesto mientras aún se está escribiendo.

echo "== Build OK: $BUILD_ID ($classification) =="
