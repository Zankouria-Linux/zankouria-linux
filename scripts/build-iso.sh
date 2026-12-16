#!/usr/bin/env bash
# Construye la ISO en un contenedor Arch rootful sin --privileged.
# Builder experimental (no release): imagen base fijada por digest, allowlist
# mínima de 8 capabilities (CHOWN, DAC_OVERRIDE, FSETID, FOWNER, SETGID,
# SETUID, SYS_CHROOT, SYS_ADMIN), seccomp por defecto, no-new-privileges,
# cgroupns privado, inputs en solo lectura montados desde un staging dedicado y
# salida controlada. La red host sigue siendo necesaria para mirrors/pacstrap
# Arch rolling en el flujo online; no se declara reproducible ni frontera de
# seguridad de release. Ver docs/ISO_BUILDER_SECURITY.md.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

die() { echo "ERROR: $*" >&2; exit 1; }

# Imagen base fijada por digest inmutable (archlinux:latest local verificado el
# 2026-12-16: tag 20261206.0.635019, ID local también en builder-image.lock).
# Se admite override explícito solo si no es mutable (:latest prohibido).
DEFAULT_IMAGE="archlinux@sha256:7ce4d7b3fadf988721f261c0905557907eaa30f6edc3ada279b0515cdfe567bc"
IMAGE="${ZANKOURIA_ISO_IMAGE:-$DEFAULT_IMAGE}"
if [[ "$IMAGE" == *:latest ]]; then
    die "Imagen ISO mutable rechazada: $IMAGE (no se permite :latest)"
fi
if [[ ! "$IMAGE" =~ @sha256:[0-9a-f]{64}$ ]] && \
   [[ ! "$IMAGE" =~ ^[a-z0-9][a-z0-9._/-]*:[A-Za-z0-9][A-Za-z0-9._-]*$ ]]; then
    die "Imagen ISO inválida o sin fijar: $IMAGE (usa @sha256:<64hex> o tag versionado explícito)"
fi

OUT_REPO="$ROOT/out/repo"
OUT_PACKAGES="$ROOT/out/packages"
DEV_KEY_GPG="$ROOT/out/zankouria-dev-key.gpg"
DEV_KEY_ENV="$ROOT/out/zankouria-dev-key.env"
PROFILE_DIR="$ROOT/iso/profile"
INNER_SCRIPT="$ROOT/scripts/iso-build-inner.sh"
OUT_ISO="$ROOT/out/iso"
LOG_FILE="$ROOT/out/logs/iso-build.log"

[ -f "$OUT_REPO/x86_64/zankouria.db.tar.zst" ] || \
    die "Falta el repositorio. Ejecuta make build-packages && make build-repository"
[ -d "$OUT_PACKAGES" ] && [ ! -L "$OUT_PACKAGES" ] || \
    die "Falta out/packages como directorio regular. Ejecuta make build-packages"
compgen -G "$OUT_PACKAGES/*.pkg.tar.zst" >/dev/null || \
    die "No hay paquetes *.pkg.tar.zst en out/packages. Ejecuta make build-packages"
[ -d "$OUT_REPO" ] && [ ! -L "$OUT_REPO" ] || \
    die "out/repo debe ser un directorio regular, no un symlink"
[ -d "$OUT_REPO/x86_64" ] && [ ! -L "$OUT_REPO/x86_64" ] || \
    die "out/repo/x86_64 debe ser un directorio regular, no un symlink"
[ -d "$PROFILE_DIR" ] && [ ! -L "$PROFILE_DIR" ] || \
    die "iso/profile debe ser un directorio regular, no un symlink"
for input in "$DEV_KEY_GPG" "$DEV_KEY_ENV" "$INNER_SCRIPT" "$PROFILE_DIR/profiledef.sh"; do
    [ -f "$input" ] || die "Falta $input"
    [ ! -L "$input" ] || die "Input rechazado por ser symlink: $input"
done
[ -s "$DEV_KEY_GPG" ] || die "out/zankouria-dev-key.gpg está vacío o no es legible"

# La fingerprint se extrae sin sourcear el .env; el contenedor no recibe el
# resto del archivo (ni rutas del keyring privado del host).
DEV_KEY_FPR="$(LC_ALL=C awk -F= '$1 == "ZANKOURIA_DEV_KEY" { print $2 }' "$DEV_KEY_ENV")"
[ "$(LC_ALL=C grep -c '^ZANKOURIA_DEV_KEY=' "$DEV_KEY_ENV" || true)" -eq 1 ] || \
    die "out/zankouria-dev-key.env debe contener exactamente una línea ZANKOURIA_DEV_KEY"
[[ "$DEV_KEY_FPR" =~ ^([0-9A-Fa-f]{40}|[0-9A-Fa-f]{64})$ ]] || \
    die "Fingerprint de clave dev inválida en out/zankouria-dev-key.env (se esperan 40 o 64 hex)"

if ! command -v docker >/dev/null 2>&1; then
    die "Docker no está instalado"
fi
if ! docker info >/dev/null 2>&1; then
    echo "Docker no disponible. Es un bloqueo de entorno, no de código." >&2
    exit 1
fi
if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
    die "Imagen $IMAGE no presente localmente; no se hace pull implícito de imagen mutable"
fi
IMAGE_ID="$(docker image inspect --format '{{.Id}}' "$IMAGE" 2>/dev/null || true)"

[ -d "$ROOT/out" ] && [ ! -L "$ROOT/out" ] || \
    die "out debe ser un directorio regular, no un symlink"
mkdir -p "$OUT_ISO" "$ROOT/out/logs" "$ROOT/out/iso-builds"
for dir in "$OUT_ISO" "$ROOT/out/logs" "$ROOT/out/iso-builds"; do
    [ -d "$dir" ] && [ ! -L "$dir" ] || die "$dir debe ser un directorio regular, no un symlink"
done
if [ -e "$LOG_FILE" ] && [ ! -f "$LOG_FILE" ]; then
    die "Log rechazado (debe ser archivo regular): $LOG_FILE"
fi
[ ! -L "$LOG_FILE" ] || die "Log rechazado por ser symlink: $LOG_FILE"

STAGE="$(mktemp -d "$ROOT/out/iso-builds/build.XXXXXX")"
OUT_STAGE="$STAGE/out"
STAGE_INPUTS="$STAGE/inputs"
install -d -m 0700 "$OUT_STAGE" "$STAGE_INPUTS"
CONTAINER_NAME="zankouria-iso-build-$$"
DOCKER_PID=""
PUBLISH_TMP=""

cleanup() {
    local rc=$?
    trap - EXIT INT TERM HUP
    # Remove container first; killing the client alone can leave it running
    # because attached `docker run` may not exit on SIGTERM.
    docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true
    if [ -n "${DOCKER_PID:-}" ]; then
        kill -KILL "$DOCKER_PID" >/dev/null 2>&1 || true
        wait "$DOCKER_PID" 2>/dev/null || true
    fi
    if [ -n "${PUBLISH_TMP:-}" ]; then
        rm -f -- "$PUBLISH_TMP" || true
    fi
    if [ -n "${STAGE:-}" ]; then
        rm -rf -- "$STAGE" || true
    fi
    exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

# Copia de inputs a un staging privado por build: el repo original no se monta
# en el contenedor (CAP_SYS_ADMIN en Docker rootful puede remontar un bind :ro
# a rw; un mount :ro sobre el repo no sería frontera de escritura).
mkdir -p "$STAGE_INPUTS/iso" "$STAGE_INPUTS/out/repo" \
    "$STAGE_INPUTS/out/packages" "$STAGE_INPUTS/scripts"
cp -a --reflink=auto -- "$PROFILE_DIR" "$STAGE_INPUTS/iso/profile"
cp -a --reflink=auto -- "$OUT_REPO/." "$STAGE_INPUTS/out/repo/"
cp -a --reflink=auto -- "$DEV_KEY_GPG" "$STAGE_INPUTS/out/zankouria-dev-key.gpg"
cp -a --reflink=auto -- "$INNER_SCRIPT" "$STAGE_INPUTS/scripts/iso-build-inner.sh"
shopt -s nullglob
copied_packages=0
for package in "$OUT_PACKAGES"/*.pkg.tar.zst; do
    [ -f "$package" ] && [ ! -L "$package" ] || \
        die "Paquete inválido o symlink en out/packages: $package"
    cp -a --reflink=auto -- "$package" "$STAGE_INPUTS/out/packages/"
    copied_packages=$((copied_packages + 1))
done
shopt -u nullglob
[ "$copied_packages" -gt 0 ] || die "No hay paquetes *.pkg.tar.zst regulares en out/packages"

cat <<EOF
== Builder ISO experimental (sin --privileged) ==
imagen=$IMAGE id=${IMAGE_ID:-desconocido}
red=host (requerida por pacman/pacstrap contra mirrors Arch rolling; riesgo residual documentado)
capabilities=8 (CHOWN,DAC_OVERRIDE,FSETID,FOWNER,SETGID,SETUID,SYS_CHROOT,SYS_ADMIN)
clave=dev-publica (no release; ISO sin firma)
EOF

docker_args=(
    run --rm --name "$CONTAINER_NAME"
    --cap-drop=ALL
    --cap-add=CHOWN
    --cap-add=DAC_OVERRIDE
    --cap-add=FSETID
    --cap-add=FOWNER
    --cap-add=SETGID
    --cap-add=SETUID
    --cap-add=SYS_CHROOT
    --cap-add=SYS_ADMIN
    --security-opt=no-new-privileges=true
    --cgroupns=private
    # Red host: pacman -Sy y pacstrap requieren DNS/salida a mirrors Arch
    # rolling en este host; --network none y bridge dedicada se probaron y no
    # tienen ruta. Ver docs/ISO_BUILDER_SECURITY.md.
    --network host
    -v "$STAGE_INPUTS:/staging:ro"
    -v "$OUT_STAGE:/out"
    -e "HOST_UID=$(id -u)"
    -e "HOST_GID=$(id -g)"
    -e "ZANKOURIA_DEV_KEY_FPR=$DEV_KEY_FPR"
    -w /staging
    "$IMAGE"
    bash /staging/scripts/iso-build-inner.sh
)

set +e
docker "${docker_args[@]}" > >(tee "$LOG_FILE") 2>&1 &
DOCKER_PID=$!
wait "$DOCKER_PID"
rc=$?
set -e
DOCKER_PID=""
if [ "$rc" -ne 0 ]; then
    echo "ERROR: build ISO falló (rc=$rc). Log en out/logs/iso-build.log" >&2
    exit "$rc"
fi

shopt -s nullglob
staged_isos=("$OUT_STAGE"/*.iso)
[ "${#staged_isos[@]}" -gt 0 ] || die "El contenedor no generó ninguna ISO en el staging de salida"
for iso in "${staged_isos[@]}"; do
    base="${iso##*/}"
    [ -f "$iso" ] && [ ! -L "$iso" ] || die "Salida ISO inválida (no regular o symlink): $base"
    [[ "$base" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*\.iso$ ]] || die "Nombre de ISO no permitido: $base"
    chk="$OUT_STAGE/$base.sha256"
    [ -f "$chk" ] && [ ! -L "$chk" ] || die "Falta checksum regular del contenedor: $base.sha256"
    expected="$(LC_ALL=C awk 'NF >= 2 { print $1; exit }' "$chk")"
    [[ "$expected" =~ ^[0-9a-f]{64}$ ]] || die "Checksum del contenedor inválido para $base"
    actual="$(sha256sum "$iso" | awk '{print $1}')"
    [ "$expected" = "$actual" ] || die "Checksum del contenedor no coincide para $base"
    tmp="$OUT_ISO/.$base.tmp.$$"
    PUBLISH_TMP="$tmp"
    if ! cp -- "$iso" "$tmp"; then
        die "No se pudo copiar la ISO al destino: $base"
    fi
    mv -fT -- "$tmp" "$OUT_ISO/$base"
    PUBLISH_TMP=""
done

for iso in "$OUT_ISO"/*.iso; do
    base="${iso##*/}"
    ( cd "$OUT_ISO" && sha256sum -- "$base" > "$base.sha256" )
done

echo "ISO en out/iso"
ls -la out/iso
