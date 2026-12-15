#!/usr/bin/env bash
# Construye los seis paquetes Zankouria en un chroot limpio con devtools
# dentro de un contenedor Arch aislado. El chroot vive en un volumen Docker
# POSIX, nunca en el workspace NTFS.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/out"

PKGS="${ZANKOURIA_PACKAGES_DIR:-$ROOT/deps/zankouria-packages}"
BRANDING="${ZANKOURIA_BRANDING_DIR:-$ROOT/deps/zankouria-branding}"
ONLY_PACKAGE="${ZANKOURIA_ONLY_PACKAGE:-}"
DEV_KEY="${ZANKOURIA_DEV_KEY_FILE:-$ROOT/out/zankouria-dev-key.gpg}"
IMAGE="${ZANKOURIA_BUILDER_IMAGE:-archlinux:latest}"
CACHE_VOLUME="${ZANKOURIA_PACMAN_CACHE_VOLUME:-zankouria-pacman-cache}"
EXPECTED_PACKAGES=(
    zankouria-base
    zankouria-branding
    zankouria-cli
    zankouria-kde-theme
    zankouria-keyring
    zankouria-wallpapers
)

die() { echo "STOP: $*" >&2; exit 1; }

usage() {
    cat <<'EOF'
Uso: scripts/build-packages.sh [--package NOMBRE]

Variables relevantes:
  ZANKOURIA_ARCH_SNAPSHOT_DIR      Snapshot Arch definido por D (modo release)
  ZANKOURIA_PACMAN_CONF            pacman.conf del snapshot (por defecto
                                   <snapshot>/pacman.conf)
  ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1
                                   Permite prueba experimental con repos rolling;
                                   el resultado se marca NON-REPRODUCIBLE
  ZANKOURIA_PACKAGES_DIR           Checkout fijado de zankouria-packages
  ZANKOURIA_BRANDING_DIR           Checkout fijado de zankouria-branding
  ZANKOURIA_DEV_KEY_FILE           Clave pública dev para zankouria-keyring
  ZANKOURIA_ONLY_PACKAGE           Construye solo un paquete (no publica)
  ZANKOURIA_BUILD_ID               Identificador de build
  ZANKOURIA_BUILDER_IMAGE          Imagen builder (defecto archlinux:latest)
  SOURCE_DATE_EPOCH                Epoch reproducible (defecto: commits fijados)
  ZANKOURIA_PACKAGER               Packager de .PKGINFO (defecto dev)
EOF
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --package)
            [ "$#" -eq 2 ] || die "--package requiere un nombre"
            ONLY_PACKAGE="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            die "argumento no reconocido: $1 (usa --help)"
            ;;
    esac
done

for tree in "$PKGS" "$BRANDING"; do
    [ -d "$tree" ] || die "Falta $tree. Ejecuta make deps o define ZANKOURIA_PACKAGES_DIR/ZANKOURIA_BRANDING_DIR"
done

# Valida dependencies.lock y exige checkouts en el SHA fijado y limpios.
ZANKOURIA_PACKAGES_DIR="$PKGS" ZANKOURIA_BRANDING_DIR="$BRANDING" \
    bash "$ROOT/scripts/fetch-dependencies.sh" --verify

mapfile -t pkgbuild_dirs < <(find "$PKGS/packages" "$BRANDING/packages/branding" -name PKGBUILD -printf '%h\n' | sort)
[ "${#pkgbuild_dirs[@]}" -gt 0 ] || die "No se encontraron PKGBUILDs"

found=()
for dir in "${pkgbuild_dirs[@]}"; do
    found+=("$(basename "$dir")")
done
mapfile -t found < <(printf '%s\n' "${found[@]}" | sort)
if [ "${found[*]}" != "${EXPECTED_PACKAGES[*]}" ]; then
    die "Conjunto de PKGBUILDs inesperado: ${found[*]} (esperado: ${EXPECTED_PACKAGES[*]})"
fi

if [ -n "$ONLY_PACKAGE" ]; then
    case " ${EXPECTED_PACKAGES[*]} " in
        *" $ONLY_PACKAGE "*) ;;
        *) die "Paquete desconocido: $ONLY_PACKAGE" ;;
    esac
fi

key_needed=0
if [ -z "$ONLY_PACKAGE" ] || [ "$ONLY_PACKAGE" = "zankouria-keyring" ]; then
    key_needed=1
    [ -f "$DEV_KEY" ] || die "Falta la clave pública de desarrollo $DEV_KEY (material dev, no producción)"
fi

DEV_KEY_SHA=""
if [ -f "$DEV_KEY" ]; then
    DEV_KEY_SHA="$(sha256sum "$DEV_KEY" | awk '{print $1}')"
fi

# Modo de repositorio Arch: snapshot fijado o rolling explícitamente experimental.
SNAPSHOT_DIR="${ZANKOURIA_ARCH_SNAPSHOT_DIR:-}"
SNAPSHOT_CONF="${ZANKOURIA_PACMAN_CONF:-${PACMAN_CONF:-}}"
MODE=""

validate_pacman_conf() {
    local conf="$1" mode="$2"
    if grep -vE '^[[:space:]]*#' "$conf" | grep -qiE 'TrustAll|SigLevel[^#]*\bNever\b'; then
        die "pacman.conf no permitido ($conf): contiene TrustAll o SigLevel Never"
    fi
    if [ "$mode" = "snapshot" ] && \
       grep -vE '^[[:space:]]*#' "$conf" | grep -qiE '^[[:space:]]*Include[[:space:]]*=[[:space:]]*/etc/pacman\.d/mirrorlist'; then
        die "El pacman.conf del snapshot no debe incluir /etc/pacman.d/mirrorlist (arch-nspawn lo sobrescribe); usa Server explícitos"
    fi
}

if [ -n "$SNAPSHOT_DIR" ] || [ -n "$SNAPSHOT_CONF" ]; then
    MODE="snapshot"
    if [ -n "$SNAPSHOT_DIR" ]; then
        [ -d "$SNAPSHOT_DIR" ] || die "ZANKOURIA_ARCH_SNAPSHOT_DIR no existe: $SNAPSHOT_DIR"
        SNAPSHOT_DIR="$(cd "$SNAPSHOT_DIR" && pwd -P)"
        if [ -z "$SNAPSHOT_CONF" ]; then
            SNAPSHOT_CONF="$SNAPSHOT_DIR/pacman.conf"
        fi
    fi
    [ -n "$SNAPSHOT_CONF" ] || die "Define ZANKOURIA_ARCH_SNAPSHOT_DIR o ZANKOURIA_PACMAN_CONF"
    [ -f "$SNAPSHOT_CONF" ] || die "Falta pacman.conf de snapshot: $SNAPSHOT_CONF"
    SNAPSHOT_CONF="$(cd "$(dirname "$SNAPSHOT_CONF")" && pwd -P)/$(basename "$SNAPSHOT_CONF")"
    validate_pacman_conf "$SNAPSHOT_CONF" snapshot
    SNAPSHOT_LABEL="${ZANKOURIA_SNAPSHOT_ID:-$(basename "$SNAPSHOT_DIR")}"
elif [ "${ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL:-0}" = "1" ]; then
    MODE="experimental-rolling"
    SNAPSHOT_LABEL=""
else
    die "No hay snapshot Arch definido (ZANKOURIA_ARCH_SNAPSHOT_DIR o ZANKOURIA_PACMAN_CONF). Bloqueo del frente D. Para prueba experimental con repos rolling exporta ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1 (resultado NON-REPRODUCIBLE/experimental)."
fi

command -v docker >/dev/null 2>&1 || die "Docker no está instalado"
docker info >/dev/null 2>&1 || die "Docker no está disponible para el usuario actual"

LOCK_PACKAGES_SHA="$(sed -n 's/^ZANKOURIA_PACKAGES_SHA=//p' "$ROOT/dependencies.lock" | head -n1)"
LOCK_BRANDING_SHA="$(sed -n 's/^ZANKOURIA_BRANDING_SHA=//p' "$ROOT/dependencies.lock" | head -n1)"
LOCK_SHA="$(sha256sum "$ROOT/dependencies.lock" | awk '{print $1}')"
LINUX_BASE="$(git -C "$ROOT" rev-parse HEAD 2>/dev/null || echo unknown)"

if [ -z "${SOURCE_DATE_EPOCH:-}" ]; then
    pkg_epoch="$(git -C "$PKGS" show -s --format=%ct HEAD 2>/dev/null || echo 0)"
    brand_epoch="$(git -C "$BRANDING" show -s --format=%ct HEAD 2>/dev/null || echo 0)"
    if [ "$brand_epoch" -gt "$pkg_epoch" ]; then
        SOURCE_DATE_EPOCH="$brand_epoch"
    else
        SOURCE_DATE_EPOCH="$pkg_epoch"
    fi
fi
[[ "$SOURCE_DATE_EPOCH" =~ ^[0-9]+$ ]] || die "SOURCE_DATE_EPOCH inválido: $SOURCE_DATE_EPOCH"
PACKAGER="${ZANKOURIA_PACKAGER:-Zankouria Development Build <build@zankouria.invalid>}"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
MODE_LABEL="$MODE"
if [ "$MODE" = "experimental-rolling" ]; then
    MODE_LABEL="NON-REPRODUCIBLE-experimental-rolling"
fi
BUILD_ID="${ZANKOURIA_BUILD_ID:-$STAMP}-${MODE_LABEL}"
[[ "$BUILD_ID" =~ ^[A-Za-z0-9._-]+$ ]] || die "ZANKOURIA_BUILD_ID contiene caracteres no permitidos"
BUILD_PATH="$OUT/builds/$BUILD_ID"
[ ! -e "$BUILD_PATH" ] || die "El directorio de build ya existe: $BUILD_PATH"

mkdir -p "$BUILD_PATH/logs" "$OUT"
VOLUME="zk020-${BUILD_ID//[^A-Za-z0-9_.-]/-}-$$"
cleanup_volume() {
    docker volume rm -f "$VOLUME" >/dev/null 2>&1 || true
}
trap cleanup_volume EXIT
docker volume create "$VOLUME" >/dev/null

docker_args=(
    run --rm --privileged --network host
    -v "$OUT:/out"
    -v "$PKGS:/sources/packages:ro"
    -v "$BRANDING:/sources/branding:ro"
    -v "$VOLUME:/var/tmp/zankouria-build"
    -v "$ROOT/scripts/build-packages-inner.sh:/usr/local/bin/zankouria-build-packages-inner.sh:ro"
    -e "BUILD_ID=$BUILD_ID"
    -e "BUILDER_IMAGE=$IMAGE"
    -e "HOST_UID=$(id -u)"
    -e "HOST_GID=$(id -g)"
    -e "BUILD_MODE=$MODE"
    -e "SNAPSHOT_CONF_IN=/arch-pacman.conf"
    -e "SNAPSHOT_LABEL=$SNAPSHOT_LABEL"
    -e "ONLY_PACKAGE=$ONLY_PACKAGE"
    -e "SOURCE_DATE_EPOCH=$SOURCE_DATE_EPOCH"
    -e "PACKAGER=$PACKAGER"
    -e "DEV_KEY_IN="
    -e "DEV_KEY_SHA256=$DEV_KEY_SHA"
    -e "LOCK_PACKAGES_SHA=$LOCK_PACKAGES_SHA"
    -e "LOCK_BRANDING_SHA=$LOCK_BRANDING_SHA"
    -e "LOCK_SHA256=$LOCK_SHA"
    -e "LINUX_BASE=$LINUX_BASE"
)

if [ "$MODE" = "snapshot" ]; then
    docker_args+=(-v "$SNAPSHOT_CONF:/arch-pacman.conf:ro")
    if [ -n "$SNAPSHOT_DIR" ]; then
        docker_args+=(-v "$SNAPSHOT_DIR:/arch-snapshot:ro")
    fi
else
    docker_args+=(-e "SNAPSHOT_CONF_IN=rolling")
fi

if [ -f "$DEV_KEY" ]; then
    docker_args+=(-v "$DEV_KEY:/keys/zankouria-dev-key.gpg:ro" -e "DEV_KEY_IN=/keys/zankouria-dev-key.gpg")
fi

if [ -n "$CACHE_VOLUME" ]; then
    docker_args+=(-v "$CACHE_VOLUME:/var/cache/pacman/pkg")
fi

if [ "$MODE" = "experimental-rolling" ]; then
    echo "AVISO: build NON-REPRODUCIBLE/experimental con repos Arch rolling (ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1)" | tee "$BUILD_PATH/logs/orchestrator-preamble.log"
fi

set +e
docker "${docker_args[@]}" "$IMAGE" bash /usr/local/bin/zankouria-build-packages-inner.sh 2>&1 |
    tee "$BUILD_PATH/logs/orchestrator.log"
rc=${PIPESTATUS[0]}
set -e

( cd "$BUILD_PATH" && sha256sum logs/orchestrator.log > logs/orchestrator.log.sha256 )

if [ "$rc" -ne 0 ]; then
    {
        echo "status=failed"
        echo "return_code=$rc"
        echo "build_id=$BUILD_ID"
        echo "mode=$MODE"
    } > "$BUILD_PATH/FAILED"
    echo "STOP: build fallido (rc=$rc). Logs en $BUILD_PATH/logs" >&2
    exit "$rc"
fi

[ -f "$BUILD_PATH/manifest.json" ] || die "Falta manifest.json en $BUILD_PATH"
[ -f "$BUILD_PATH/SHA256SUMS" ] || die "Falta SHA256SUMS en $BUILD_PATH"
( cd "$BUILD_PATH" && sha256sum -c SHA256SUMS >/dev/null ) || die "Checksums inválidos en $BUILD_PATH"
if [ -f "$BUILD_PATH/manifest.sha256" ]; then
    ( cd "$BUILD_PATH" && sha256sum -c manifest.sha256 >/dev/null ) || die "Hash de manifest inválido"
fi

if [ -n "$ONLY_PACKAGE" ]; then
    echo "Build individual de $ONLY_PACKAGE completado en $BUILD_PATH (no se publica en out/packages)"
    exit 0
fi

shopt -s nullglob
pkg_files=("$BUILD_PATH"/packages/*.pkg.tar.zst)
shopt -u nullglob
[ "${#pkg_files[@]}" -eq "${#EXPECTED_PACKAGES[@]}" ] || \
    die "Se esperaban ${#EXPECTED_PACKAGES[@]} paquetes y hay ${#pkg_files[@]}"

rm -rf "$OUT/packages"
mkdir -p "$OUT/packages"
cp "${pkg_files[@]}" "$OUT/packages/"
cp "$BUILD_PATH/manifest.json" "$OUT/packages/BUILD_MANIFEST.json"
if [ -f "$BUILD_PATH/NON-REPRODUCIBLE-EXPERIMENTAL.txt" ]; then
    cp "$BUILD_PATH/NON-REPRODUCIBLE-EXPERIMENTAL.txt" "$OUT/packages/"
fi
( cd "$OUT/packages" && sha256sum ./*.pkg.tar.zst > SHA256SUMS )

echo "Paquetes publicados en $OUT/packages (build $BUILD_ID, modo $MODE)"
sha256sum "$OUT/packages"/*.pkg.tar.zst
