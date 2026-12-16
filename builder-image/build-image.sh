#!/usr/bin/env bash
# Build and verify the versioned Zankouria builder image locally.
#
# Sources are the sha256-pinned package/signature URLs in builder-image.lock.json
# (archive.archlinux.org, snapshot 2026-12-10). With --snapshot-dir DIR, the same
# files are served from a temporary read-only HTTP mirror backed by symlinks to
# DIR (no rolling repository and no registry push). Nothing is published.
set -euo pipefail
umask 022

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCK="$DIR/builder-image.lock.json"
TAG=""
PLATFORM=""
SNAPSHOT_DIR=""
REPORT=""
OCI_OUT=""
MIRROR_PORT="${ZANKOURIA_BUILDER_MIRROR_PORT:-38765}"
MIRROR_PID=""
MIRROR_ROOT=""

die() { echo "STOP: $*" >&2; exit 1; }

usage() {
    cat <<'EOF'
Uso: builder-image/build-image.sh [opciones]

  --snapshot-dir DIR   Sirve paquetes/firmas verificados desde un snapshot local
                       (p. ej. snapshot-extended) vía mirror HTTP 127.0.0.1 temporal.
                       Sin esta opción se descargan las URLs fijadas de ALA 2026-12-10
                       con verificación sha256 dentro del build.
  --tag TAG            Tag local (defecto: el de builder-image.lock.json).
  --platform ARCH      Plataforma Docker (defecto: la del lock).
  --report PATH        Guarda el reporte JSON de verify-image.py.
  --oci-out PATH       Exporta la imagen con `docker save` a PATH (+ .sha256).
  --mirror-port PORT   Puerto local para --snapshot-dir (defecto: 38765).
  -h, --help           Muestra esta ayuda.

Nunca hace push, no usa claves privadas, no crea claves de producción y usa
docker build --no-cache --network host (sin caché de build ni pull implícito).
EOF
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --snapshot-dir) [ "$#" -ge 2 ] || die "--snapshot-dir requiere ruta"; SNAPSHOT_DIR="$2"; shift 2 ;;
        --tag) [ "$#" -ge 2 ] || die "--tag requiere valor"; TAG="$2"; shift 2 ;;
        --platform) [ "$#" -ge 2 ] || die "--platform requiere valor"; PLATFORM="$2"; shift 2 ;;
        --report) [ "$#" -ge 2 ] || die "--report requiere ruta"; REPORT="$2"; shift 2 ;;
        --oci-out) [ "$#" -ge 2 ] || die "--oci-out requiere ruta"; OCI_OUT="$2"; shift 2 ;;
        --mirror-port) [ "$#" -ge 2 ] || die "--mirror-port requiere puerto"; MIRROR_PORT="$2"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) die "argumento no reconocido: $1" ;;
    esac
done

command -v docker >/dev/null 2>&1 || die "docker no está instalado"
command -v python3 >/dev/null 2>&1 || die "python3 no está instalado en el host"
[ -f "$LOCK" ] || die "falta $LOCK"

read_lock() {
    python3 - "$LOCK" "$1" <<'PY'
import json, sys
lock = json.load(open(sys.argv[1], encoding="utf-8"))
value = lock
for key in sys.argv[2].split("."):
    value = value[key]
print(value)
PY
}

[ -n "$TAG" ] || TAG="$(read_lock image.tag)"
[ -n "$PLATFORM" ] || PLATFORM="$(read_lock image.platform)"
BASE_REF="$(read_lock base_image.ref)"
EPOCH="$(read_lock build_args.SOURCE_DATE_EPOCH)"
DEF_HASH="$(read_lock definition.definition_sha256)"
[ "$(read_lock definition.containerfile_sha256)" = "$(sha256sum "$DIR/Containerfile" | awk '{print $1}')" ] || \
    die "Containerfile no coincide con lock.definition.containerfile_sha256"
docker image inspect "$BASE_REF" >/dev/null 2>&1 || \
    die "la imagen base fijada $BASE_REF no está presente localmente (se rechaza pull implícito)"

cleanup() {
    if [ -n "$MIRROR_PID" ]; then
        kill "$MIRROR_PID" >/dev/null 2>&1 || true
        wait "$MIRROR_PID" >/dev/null 2>&1 || true
    fi
    if [ -n "$MIRROR_ROOT" ] && [ -d "$MIRROR_ROOT" ]; then
        rm -rf "$MIRROR_ROOT"
    fi
}
trap cleanup EXIT INT TERM HUP

# Static verification first (optionally verifies every package/signature hash in
# the local snapshot directory).
STATIC_CMD=(python3 "$DIR/verify-image.py")
if [ -n "$SNAPSHOT_DIR" ]; then
    [ -d "$SNAPSHOT_DIR" ] || die "snapshot-dir no existe: $SNAPSHOT_DIR"
    SNAPSHOT_DIR="$(cd "$SNAPSHOT_DIR" && pwd -P)"
    STATIC_CMD+=(--snapshot-dir "$SNAPSHOT_DIR")
fi
"${STATIC_CMD[@]}"

MIRROR_URL="$(read_lock build_args.PACKAGE_MIRROR)"
if [ -n "$SNAPSHOT_DIR" ]; then
    TMP_BASE="/tmp/opencode"
    [ -d "$TMP_BASE" ] || TMP_BASE="${TMPDIR:-/tmp}"
    MIRROR_ROOT="$(mktemp -d "$TMP_BASE/agent04-builder-mirror-XXXXXX")"
    python3 - "$LOCK" "$SNAPSHOT_DIR" "$MIRROR_ROOT" <<'PY'
import json, os, pathlib, sys
lock = json.load(open(sys.argv[1], encoding="utf-8"))
snap = pathlib.Path(sys.argv[2])
root = pathlib.Path(sys.argv[3])
for entry in lock["packages"]:
    repo_dir = snap / "repos" / entry["repo"] / "os" / "x86_64"
    for rel_key, file_key in (("archive_path", "filename"), ("signature_archive_path", "signature_filename")):
        dest = root / entry[rel_key]
        dest.parent.mkdir(parents=True, exist_ok=True)
        src = (repo_dir / entry[file_key]).resolve()
        if not src.is_file():
            raise SystemExit(f"STOP: falta {src}")
        os.symlink(src, dest)
PY
    python3 -m http.server "$MIRROR_PORT" --bind 127.0.0.1 --directory "$MIRROR_ROOT" \
        >/dev/null 2>&1 &
    MIRROR_PID=$!
    ready=0
    for _ in $(seq 1 100); do
        if curl -fsS "http://127.0.0.1:$MIRROR_PORT/" -o /dev/null 2>/dev/null; then
            ready=1
            break
        fi
        sleep 0.1
    done
    [ "$ready" -eq 1 ] || die "mirror local HTTP no respondió en 127.0.0.1:$MIRROR_PORT"
    MIRROR_URL="http://127.0.0.1:$MIRROR_PORT"
fi

echo "== docker build (no-cache, network host, base fijada, sin push) =="
docker build --no-cache --network host --platform "$PLATFORM" \
    --build-arg "SOURCE_DATE_EPOCH=$EPOCH" \
    --build-arg "DEFINITION_SHA256=$DEF_HASH" \
    --build-arg "PACKAGE_MIRROR=$MIRROR_URL" \
    -f "$DIR/Containerfile" -t "$TAG" "$DIR"

REPORT_ARGS=()
if [ -n "$REPORT" ]; then
    REPORT_ARGS+=(--report "$REPORT")
fi
# Snapshot read-only runtime checks only apply when a local snapshot is provided;
# verify-image.py still performs all non-snapshot runtime checks without one.
if [ -z "$SNAPSHOT_DIR" ]; then
    echo "== verificando imagen (sin snapshot local montado) =="
    python3 "$DIR/verify-image.py" --image "$TAG" "${REPORT_ARGS[@]}"
else
    echo "== verificando imagen con snapshot read-only =="
    python3 "$DIR/verify-image.py" --snapshot-dir "$SNAPSHOT_DIR" --image "$TAG" "${REPORT_ARGS[@]}"
fi

if [ -n "$OCI_OUT" ]; then
    mkdir -p "$(dirname "$OCI_OUT")"
    docker save -o "$OCI_OUT" "$TAG"
    ( cd "$(dirname "$OCI_OUT")" && sha256sum "$(basename "$OCI_OUT")" > "$(basename "$OCI_OUT").sha256" )
    echo "OCI/docker-archive exportado: $OCI_OUT"
    echo "sha256=$(sha256sum "$OCI_OUT" | awk '{print $1}') size_bytes=$(stat -c %s "$OCI_OUT")"
fi

echo "OK builder image local: $TAG id=$(docker image inspect --format '{{.Id}}' "$TAG")"
