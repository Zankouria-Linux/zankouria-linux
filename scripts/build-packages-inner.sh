#!/usr/bin/env bash
# Se ejecuta como root dentro del contenedor Arch aislado. El chroot, las
# fuentes estageadas y los logs viven en el volumen POSIX /var/tmp/zankouria-build.
# Solo se copian artefactos/logs ya validados a /out/builds/<build_id>.
set -euo pipefail

export PATH="/usr/local/bin:$PATH"

WORK="/var/tmp/zankouria-build"
STAGE="$WORK/stage"
PKG_STAGE="$STAGE/packages"
LOG_STAGE="$STAGE/logs"
META_STAGE="$STAGE/pkgmeta"
CHROOT_STAGE="$WORK/chroot"
CHROOT_ROOT="$CHROOT_STAGE/root"
SRC_STAGE="$WORK/sources"
BUILD_OUT="/out/builds/$BUILD_ID"

EXPECTED_PACKAGES=(
    zankouria-base
    zankouria-branding
    zankouria-cli
    zankouria-kde-theme
    zankouria-keyring
    zankouria-wallpapers
)

die() { echo "STOP: $*" >&2; exit 1; }

mkdir -p "$PKG_STAGE" "$LOG_STAGE" "$META_STAGE" "$SRC_STAGE" "$CHROOT_STAGE" "$BUILD_OUT/logs"

persisted=0
cleaned=0

cleanup_chroot_safe() {
    local log="$LOG_STAGE/chroot-cleanup.log"
    mkdir -p "$LOG_STAGE"
    {
        echo "chroot_stage=$CHROOT_STAGE"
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
    fi
    chown -R "$HOST_UID:$HOST_GID" "$BUILD_OUT" 2>/dev/null || true
    exit "$rc"
}
trap on_exit EXIT

echo "== Zankouria clean chroot build: $BUILD_ID =="
echo "mode=$BUILD_MODE source_date_epoch=$SOURCE_DATE_EPOCH packager=$PACKAGER"
if [ "$BUILD_MODE" = "experimental-rolling" ]; then
    echo "CLASIFICACIÓN: NON-REPRODUCIBLE/experimental (repos Arch rolling, flag explícito)"
fi

FS_TYPE="$(stat -f -c %T "$WORK")"
echo "filesystem del chroot/volumen: $FS_TYPE"
case "$FS_TYPE" in
    *ntfs*|fuseblk|cifs|smb*|exfat|vfat)
        die "El volumen de build está en un filesystem no POSIX ($FS_TYPE); nunca usar NTFS"
        ;;
esac

if [ ! -s /etc/machine-id ]; then
    systemd-machine-id-setup >/dev/null 2>&1 || echo "0123456789abcdef0123456789abcdef" > /etc/machine-id
fi

# Configuración pacman: snapshot de D o copia explícita rolling para la prueba.
PACMAN_CONF_SRC=""
if [ "$BUILD_MODE" = "snapshot" ]; then
    [ -f "$SNAPSHOT_CONF_IN" ] || die "Falta $SNAPSHOT_CONF_IN"
    PACMAN_CONF_SRC="$SNAPSHOT_CONF_IN"
    if grep -vE '^[[:space:]]*#' "$PACMAN_CONF_SRC" | grep -qiE 'TrustAll|SigLevel[^#]*\bNever\b'; then
        die "El pacman.conf del snapshot contiene TrustAll o SigLevel Never"
    fi
    if grep -vE '^[[:space:]]*#' "$PACMAN_CONF_SRC" | grep -qE '@[A-Za-z0-9_./:+-]*[A-Za-z0-9_]@'; then
        die "El pacman.conf del snapshot contiene marcadores @...@ sin renderizar"
    fi
    if grep -vE '^[[:space:]]*#' "$PACMAN_CONF_SRC" | grep -qiE '<PENDIENTE[^>]*>'; then
        die "El pacman.conf del snapshot contiene marcadores <PENDIENTE...> sin renderizar"
    fi
    if grep -vE '^[[:space:]]*#' "$PACMAN_CONF_SRC" | grep -qiE '^[[:space:]]*Include[[:space:]]*=[[:space:]]*/etc/pacman\.d/mirrorlist'; then
        die "El pacman.conf del snapshot no debe incluir /etc/pacman.d/mirrorlist"
    fi
elif [ "$BUILD_MODE" = "experimental-rolling" ]; then
    PACMAN_CONF_SRC="/etc/pacman.conf"
    if grep -vE '^[[:space:]]*#' "$PACMAN_CONF_SRC" | grep -qiE 'TrustAll|SigLevel[^#]*\bNever\b'; then
        die "pacman.conf del contenedor contiene TrustAll o SigLevel Never"
    fi
else
    die "BUILD_MODE inválido: $BUILD_MODE"
fi

PACMAN_CONF_SOURCE_SHA="$(sha256sum "$PACMAN_CONF_SRC" | awk '{print $1}')"
cp "$PACMAN_CONF_SRC" "$WORK/pacman.conf"
if ! grep -qE '^[[:space:]]*NoExtract[[:space:]]*=.*etc/pacman\.conf' "$WORK/pacman.conf"; then
    printf '\nNoExtract = etc/pacman.conf etc/pacman.d/mirrorlist\n' >> "$WORK/pacman.conf"
fi
PACMAN_CONF="$WORK/pacman.conf"
PACMAN_CONF_EFFECTIVE_SHA="$(sha256sum "$PACMAN_CONF" | awk '{print $1}')"
CONTAINER_PACMAN_CONF_SHA="$(sha256sum /etc/pacman.conf | awk '{print $1}')"

LOCK_INNER_SHA=""
if [ "$BUILD_MODE" = "snapshot" ]; then
    [ -n "${ARCH_SNAPSHOT_ID:-}" ] || die "Falta ARCH_SNAPSHOT_ID en modo snapshot"
    [ -n "${SNAPSHOT_LOCK_IN:-}" ] && [ -f "$SNAPSHOT_LOCK_IN" ] || \
        die "Falta arch-snapshot.lock montado para validar en el builder"
    LOCK_INNER_SHA="$(sha256sum "$SNAPSHOT_LOCK_IN" | awk '{print $1}')"
    [ "$LOCK_INNER_SHA" = "${SNAPSHOT_LOCK_SHA256:-}" ] || \
        die "arch-snapshot.lock cambió entre la validación del host y el contenedor"
    cp "$SNAPSHOT_LOCK_IN" "$META_STAGE/arch-snapshot.lock"
fi

pacman-key --init >/dev/null 2>&1
pacman-key --populate archlinux >/dev/null 2>&1 || die "No se pudo poblar el keyring archlinux del contenedor"

echo "== Instalando devtools y utilidades en el contenedor =="
pacman -Sy --noconfirm --needed --config "$PACMAN_CONF" \
    devtools dbus namcap btrfs-progs libarchive 2>&1 | tee "$LOG_STAGE/tools-install.log"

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

if ! id builder >/dev/null 2>&1; then
    useradd -m -u "$HOST_UID" -s /bin/bash builder
fi
export SUDO_USER=builder

{
    echo "builder_image=${BUILDER_IMAGE:-unknown}"
    echo "builder_image_digest=${BUILDER_IMAGE_DIGEST:-}"
    echo "build_context=${BUILD_CONTEXT:-local}"
    echo "mode=$BUILD_MODE"
    echo "arch_snapshot_id=${ARCH_SNAPSHOT_ID:-}"
    echo "snapshot_label=${SNAPSHOT_LABEL:-}"
    echo "snapshot_dir_host=${SNAPSHOT_DIR_HOST:-}"
    echo "snapshot_lock_sha256=$LOCK_INNER_SHA"
    echo "container_id=$(sed -n 's/^ID=//p' /etc/os-release | tr -d '"' | head -n1)"
    echo "container_pretty_name=$(sed -n 's/^PRETTY_NAME=//p' /etc/os-release | tr -d '"' | head -n1)"
    echo "container_build_id=$(sed -n 's/^BUILD_ID=//p' /etc/os-release | head -n1)"
    echo "pacman_version=$(pacman -Q pacman 2>/dev/null | awk '{print $2}')"
    echo "gpg_version=$(gpg --version 2>/dev/null | awk 'NR==1{print $3}')"
    echo "devtools_version=$(pacman -Q devtools 2>/dev/null || echo unknown)"
    echo "fakeroot_version=$(pacman -Q fakeroot 2>/dev/null || echo unknown)"
    echo "namcap_version=$(pacman -Q namcap 2>/dev/null || echo unknown)"
    echo "btrfs_progs_version=$(pacman -Q btrfs-progs 2>/dev/null || echo unknown)"
    echo "archlinux_keyring_version=$(pacman -Q archlinux-keyring 2>/dev/null || echo unknown)"
    echo "pacman_conf_sha256=$PACMAN_CONF_SOURCE_SHA"
    echo "effective_pacman_conf_sha256=$PACMAN_CONF_EFFECTIVE_SHA"
    echo "container_pacman_conf_sha256=$CONTAINER_PACMAN_CONF_SHA"
    echo "snapshot_dir_mounted=$([ -d /arch-snapshot ] && echo 1 || echo 0)"
    echo "snapshot_conf_present=$([ -f /arch-pacman.conf ] && echo 1 || echo 0)"
} > "$META_STAGE/arch-environment.txt"

if [ -d /arch-snapshot ]; then
    find /arch-snapshot -type f \( \
        -name '*.db' -o -name '*.db.tar.*' -o -name '*.db.sig' -o -name '*.db.tar.*.sig' \
        -o -name '*.files' -o -name '*.files.tar.*' \) -print0 2>/dev/null |
        sort -z | xargs -0 -r sha256sum > "$LOG_STAGE/snapshot-db.sha256" 2>/dev/null || true
fi
if [ "$BUILD_MODE" = "experimental-rolling" ]; then
    pacman -Q > "$LOG_STAGE/container-packages.txt" 2>/dev/null || true
fi

echo "== Estageando fuentes fijadas en volumen POSIX =="
cp -a /sources/packages "$SRC_STAGE/zankouria-packages"
cp -a /sources/branding "$SRC_STAGE/zankouria-branding"
rm -rf "$SRC_STAGE/zankouria-packages/.git" "$SRC_STAGE/zankouria-branding/.git"
if [ -n "${DEV_KEY_IN:-}" ] && [ -f "$DEV_KEY_IN" ]; then
    cp "$DEV_KEY_IN" "$SRC_STAGE/zankouria-packages/packages/keyring/zankouria-keyring/zankouria-dev.gpg"
fi
chown -R "$HOST_UID:$HOST_GID" "$SRC_STAGE"

declare -A pkg_dir_of
mapfile -t discovered_dirs < <(find "$SRC_STAGE/zankouria-packages/packages" "$SRC_STAGE/zankouria-branding/packages/branding" -name PKGBUILD -printf '%h\n' | sort)
for dir in "${discovered_dirs[@]}"; do
    pkg_dir_of["$(basename "$dir")"]="$dir"
done
mapfile -t found_sorted < <(printf '%s\n' "${!pkg_dir_of[@]}" | sort)
if [ "${found_sorted[*]}" != "${EXPECTED_PACKAGES[*]}" ]; then
    die "PKGBUILDs inesperados: ${found_sorted[*]}"
fi

mapfile -t build_names < <(printf '%s\n' "${!pkg_dir_of[@]}" | sort)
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

declare -A pkg_version_of pkg_arch_of pkg_file_of pkg_repo_of pkg_commit_of pkg_relpath_of

for name in "${build_names[@]}"; do
    pkg_dir="${pkg_dir_of[$name]}"
    echo "===== BUILD $name ====="
    read -r e_pkgver e_pkgrel e_arch < <(
        cd "$pkg_dir"
        bash -c 'source ./PKGBUILD; printf "%s %s %s\n" "$pkgver" "$pkgrel" "${arch[0]}"'
    )
    [ -n "$e_pkgver" ] && [ -n "$e_pkgrel" ] && [ -n "$e_arch" ] || die "No se pudo leer pkgver/pkgrel/arch de $name"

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

    pkg_out="$WORK/pkgout/$name"
    rm -rf "$pkg_out"
    mkdir -p "$pkg_out/pkg" "$pkg_out/log" "$pkg_out/srcpkg" "$pkg_out/src"
    chown -R "$HOST_UID:$HOST_GID" "$pkg_out"

    extra_args=()
    if [ "$src_repo" = "zankouria-branding" ]; then
        extra_args=(-D "$SRC_STAGE/zankouria-branding/branding:/branding")
    fi

    (
        cd "$pkg_dir"
        env \
            PKGDEST="$pkg_out/pkg" \
            LOGDEST="$pkg_out/log" \
            SRCPKGDEST="$pkg_out/srcpkg" \
            SRCDEST="$pkg_out/src" \
            SOURCE_DATE_EPOCH="$SOURCE_DATE_EPOCH" \
            PACKAGER="$PACKAGER" \
            SUDO_USER=builder \
            makechrootpkg -c -T -r "$CHROOT_STAGE" -l "work-$name" \
                "${extra_args[@]}" -- --syncdeps --noconfirm
    ) 2>&1 | tee "$LOG_STAGE/build-$name.log"

    expected_file="${name}-${e_pkgver}-${e_pkgrel}-${e_arch}.pkg.tar.zst"
    mapfile -t produced < <(find "$pkg_out/pkg" -maxdepth 1 -name '*.pkg.tar.zst' -printf '%f\n' | sort)
    [ "${#produced[@]}" -eq 1 ] || die "$name produjo ${#produced[@]} paquetes (esperado 1)"
    [ "${produced[0]}" = "$expected_file" ] || die "$name produjo ${produced[0]} (esperado $expected_file)"
    cp -a "$pkg_out/pkg/$expected_file" "$PKG_STAGE/"

    mkdir -p "$LOG_STAGE/makepkg-$name"
    cp -a "$pkg_out/log/." "$LOG_STAGE/makepkg-$name/" 2>/dev/null || true

    pkg_version_of["$name"]="${e_pkgver}-${e_pkgrel}"
    pkg_arch_of["$name"]="$e_arch"
    pkg_file_of["$name"]="$expected_file"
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

    [ "$p_name" = "$name" ] || die "$name: .PKGINFO pkgname=$p_name"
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

echo "== Limpiando chroot =="
cleanup_chroot_safe
[ ! -e "$CHROOT_STAGE" ] || die "El chroot no se eliminó: $CHROOT_STAGE"

classification="snapshot-lock-shape-validated"
if [ "$BUILD_MODE" = "experimental-rolling" ]; then
    classification="NON-REPRODUCIBLE/experimental"
    cat > "$STAGE/NON-REPRODUCIBLE-EXPERIMENTAL.txt" <<EOF
NON-REPRODUCIBLE / experimental build
build_id=$BUILD_ID
mode=experimental-rolling
reason=ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1 con repos Arch rolling sin snapshot fijado de D
Uso permitido: prueba técnica de ZK-020. No usar como release ni como evidencia de reproducibilidad.
EOF
fi

echo "== Generando manifiesto y checksums =="
python3 - "$STAGE" <<'PY'
import hashlib
import json
import os
import pathlib
import re
import sys

stage = pathlib.Path(sys.argv[1])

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

arch_env = read_kv(stage / "pkgmeta" / "arch-environment.txt")
mode = os.environ["BUILD_MODE"]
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
    "zankouria-base", "zankouria-branding", "zankouria-cli",
    "zankouria-kde-theme", "zankouria-keyring", "zankouria-wallpapers",
])

snapshot_id = os.environ.get("ARCH_SNAPSHOT_ID", "")
snapshot_dir_host = os.environ.get("SNAPSHOT_DIR_HOST") or None
lock_obj = None
lock_sha = ""
snap_manifest = None
snap_manifest_error = None
arch_snapshot = {}
arch_build_reference = None

if mode == "snapshot":
    lock_path = stage / "pkgmeta" / "arch-snapshot.lock"
    if not lock_path.is_file():
        raise SystemExit("STOP: falta copia de arch-snapshot.lock en el staging")
    lock_sha = sha256(lock_path)
    expected_lock_sha = os.environ.get("SNAPSHOT_LOCK_SHA256", "")
    if expected_lock_sha and lock_sha != expected_lock_sha:
        raise SystemExit("STOP: arch-snapshot.lock no coincide con el hash validado en el host")
    try:
        lock_obj = json.loads(lock_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise SystemExit(f"STOP: arch-snapshot.lock copiado no es JSON válido: {exc}")
    if not isinstance(lock_obj, dict):
        raise SystemExit("STOP: arch-snapshot.lock copiado no es un objeto JSON")
    if lock_obj.get("arch_snapshot_id") != snapshot_id:
        raise SystemExit("STOP: arch_snapshot_id del lock no coincide con ARCH_SNAPSHOT_ID")

    snap_manifest_path = pathlib.Path("/arch-snapshot/ARCH-SNAPSHOT.json")
    if snap_manifest_path.is_file():
        try:
            parsed = json.loads(snap_manifest_path.read_text(encoding="utf-8"))
            if not isinstance(parsed, dict):
                raise ValueError("no es un objeto JSON")
            snap_manifest = parsed
        except Exception as exc:
            snap_manifest_error = str(exc)

    manifest_sha = lock_hash(lock_obj, "manifest_sha256") or ""
    checksums_sha = lock_hash(lock_obj, "checksums_sha256") or ""
    trust_domain = lock_obj.get("trust_domain") or ""
    snapshot_date = lock_obj.get("snapshot_date_utc")
    captured_at = lock_obj.get("captured_at_utc")
    architecture = lock_obj.get("architecture")
    repositories = []
    keyring = None
    closure = None
    if snap_manifest is not None:
        snapshot_date = snapshot_date or snap_manifest.get("snapshot_date_utc")
        captured_at = captured_at or snap_manifest.get("captured_at_utc")
        architecture = architecture or snap_manifest.get("architecture")
        raw_repos = snap_manifest.get("repositories")
        if isinstance(raw_repos, list):
            repositories = [
                {
                    "name": repo.get("name"),
                    "db_sha256": repo.get("db_sha256"),
                    "db_size_bytes": repo.get("db_size_bytes"),
                    "source_url": repo.get("source_url"),
                }
                for repo in raw_repos if isinstance(repo, dict)
            ]
        raw_keyring = snap_manifest.get("keyring")
        if isinstance(raw_keyring, dict):
            extracted_gpg = None
            extracted = raw_keyring.get("extracted_files")
            if isinstance(extracted, dict):
                extracted_gpg = extracted.get("archlinux.gpg")
            elif isinstance(extracted, list):
                for item in extracted:
                    if isinstance(item, dict) and item.get("path") == "archlinux.gpg":
                        extracted_gpg = item.get("sha256")
            keyring = {
                "package": raw_keyring.get("package"),
                "version": raw_keyring.get("version"),
                "package_sha256": raw_keyring.get("package_sha256") or raw_keyring.get("sha256"),
                "archlinux_gpg_sha256": raw_keyring.get("archlinux_gpg_sha256") or extracted_gpg,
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
        "verification_status": "not-verified-by-a",
        "verification_note": (
            "A solo valida forma y coherencia del lock y pacman.conf; no ejecuta "
            "verify-arch-snapshot ni verifica firmas, checksums o identidad de contenido "
            "(pendiente ZK-032/ZK-030)."
        ),
    }
    if snap_manifest_error:
        arch_snapshot["snapshot_manifest_parse_error"] = snap_manifest_error

    raw_devtools = arch_env.get("devtools_version", "")
    devtools_version = raw_devtools
    if raw_devtools.startswith("devtools "):
        devtools_version = raw_devtools.split(" ", 1)[1]
    arch_build_reference = {
        "schema_version": "1.0",
        "arch_snapshot_id": snapshot_id,
        "arch_snapshot_manifest_sha256": manifest_sha,
        "arch_snapshot_checksums_sha256": checksums_sha,
        "arch_snapshot_lock_sha256": lock_sha,
        "architecture": architecture,
        "snapshot_date_utc": snapshot_date,
        "captured_at_utc": captured_at,
        "trust_domain": trust_domain,
        "repositories": repositories,
        "keyring": keyring,
        "closure": closure,
        "pacman_conf_sha256": arch_env.get("pacman_conf_sha256", ""),
        "verifier": {
            "name": "verify-arch-snapshot",
            "version": None,
            "sha256": None,
            "result": "not-run",
        },
        "build_environment": {
            "builder": arch_env.get("build_context") or os.environ.get("BUILD_CONTEXT", "local"),
            "image_digest": arch_env.get("builder_image_digest") or None,
            "devtools_version": devtools_version or None,
            "devtools_package_sha256": None,
            "pacman_version": arch_env.get("pacman_version") or None,
            "gpg_version": arch_env.get("gpg_version") or None,
        },
        "verified_at_utc": None,
        "verification": {
            "performed": False,
            "status": "not-verified-by-a",
            "verify_arch_snapshot": "pending-ZK-032/ZK-030",
        },
    }
    (stage / "arch-build-reference.json").write_text(
        json.dumps(arch_build_reference, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
else:
    arch_snapshot = {
        "label": os.environ.get("SNAPSHOT_LABEL", ""),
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

classification = "NON-REPRODUCIBLE/experimental" if mode == "experimental-rolling" else "snapshot-lock-shape-validated"
manifest = {
    "schema": "zankouria-build-manifest/0.1",
    "build_id": os.environ["BUILD_ID"],
    "classification": classification,
    "reproducibility_status": "not-claimed" if mode == "experimental-rolling" else "not-evaluated",
    "mode": mode,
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
        "tool": "mkarchroot + makechrootpkg --syncdeps",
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
if (stage / "arch-build-reference.json").is_file():
    checksum_lines.append(
        f"{sha256(stage / 'arch-build-reference.json')}  arch-build-reference.json"
    )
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
cp -a "$STAGE/manifest.json" "$STAGE/SHA256SUMS" "$STAGE/manifest.sha256" "$BUILD_OUT/"
if [ -f "$STAGE/arch-build-reference.json" ]; then
    cp -a "$STAGE/arch-build-reference.json" "$BUILD_OUT/"
fi
if [ -f "$STAGE/NON-REPRODUCIBLE-EXPERIMENTAL.txt" ]; then
    cp -a "$STAGE/NON-REPRODUCIBLE-EXPERIMENTAL.txt" "$BUILD_OUT/"
fi
persisted=1
chown -R "$HOST_UID:$HOST_GID" "$BUILD_OUT"

# El log del orquestador lo escribe el host con tee; el host añade su hash al
# terminar para no incluirlo en el manifiesto mientras aún se está escribiendo.

echo "== Build OK: $BUILD_ID ($classification) =="
