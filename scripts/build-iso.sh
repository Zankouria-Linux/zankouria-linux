#!/usr/bin/env bash
# Construye la ISO en un contenedor Arch rootful sin --privileged.
# Builder experimental (no release): imagen fijada por ID/digest local
# (zankouria-builder 2026-12-16-v1), allowlist mínima de 8 capabilities,
# seccomp por defecto, no-new-privileges, cgroupns privado, inputs en solo
# lectura montados desde un staging dedicado y salida controlada. Por defecto
# la red del contenedor es --network none y las descargas pasan por un proxy
# local sobre socket Unix con allowlist archive.archlinux.org:443 hacia el
# snapshot fijado 2026/12/10; --network host solo existe con opt-in explícito
# ZANKOURIA_ISO_NETWORK=host-experimental, sin fallback automático. No se
# declara reproducible ni frontera de seguridad de release.
# Ver docs/ISO_BUILDER_SECURITY.md.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

die() { echo "ERROR: $*" >&2; exit 1; }

# Imagen fijada por ID/digest local (coincide con build_result.image_id de
# builder-image/builder-image.lock.json). Debe existir localmente; no hay pull.
DEFAULT_IMAGE="sha256:18ac9b4b33f0adc50eea65e5463bcad46bc09974e45208cae28afeb4433340f1"
IMAGE="${ZANKOURIA_ISO_IMAGE:-$DEFAULT_IMAGE}"
if [[ "$IMAGE" == *:latest* ]]; then
    die "Imagen ISO mutable rechazada: $IMAGE (no se permite :latest)"
fi
if [[ ! "$IMAGE" =~ ^sha256:[0-9a-f]{64}$ ]] && \
   [[ ! "$IMAGE" =~ ^[a-z0-9][a-z0-9._/-]*(:[A-Za-z0-9][A-Za-z0-9._-]*)?@sha256:[0-9a-f]{64}$ ]]; then
    die "Imagen ISO sin fijar por digest: $IMAGE (usa repo@sha256:<64hex> o sha256:<64hex>; tags prohibidos)"
fi

# Snapshot Arch fijado para archiso/herramientas y para [core]/[extra] del
# perfil de build. Debe coincidir con builder-image.lock.json.
ARCH_SNAPSHOT_DATE="${ZANKOURIA_ISO_ARCH_SNAPSHOT_DATE:-2026/12/10}"
[[ "$ARCH_SNAPSHOT_DATE" =~ ^[0-9]{4}/[0-9]{2}/[0-9]{2}$ ]] || \
    die "ZANKOURIA_ISO_ARCH_SNAPSHOT_DATE inválida: $ARCH_SNAPSHOT_DATE (esperado YYYY/MM/DD)"

# Red: proxy controlado por defecto (--network none + socket Unix allowlist);
# host solo con opt-in explícito y etiquetado experimental. Sin fallback.
NETWORK_MODE="${ZANKOURIA_ISO_NETWORK:-proxy}"
case "$NETWORK_MODE" in
    proxy)
        NETWORK_LABEL="proxy-local (--network none; socket Unix; allowlist archive.archlinux.org:443)"
        ;;
    host-experimental)
        NETWORK_LABEL="host (EXPERIMENTAL: namespace de red del host, sin allowlist; riesgo residual alto)"
        ;;
    *)
        die "ZANKOURIA_ISO_NETWORK inválido: $NETWORK_MODE (permitidos: proxy, host-experimental)"
        ;;
esac

# Cadena de firma de producción ausente: cualquier modo release falla cerrado.
# El flujo solo usa clave pública dev y no firma la ISO.
ISO_MODE="${ZANKOURIA_ISO_MODE:-experimental}"
case "$ISO_MODE" in
    experimental) ;;
    release|release-candidate|production-release)
        die "El modo $ISO_MODE falla cerrado: la cadena/clave de producción está ausente (ZK-030/ZK-007); el builder ISO solo usa material dev y no firma releases"
        ;;
    *)
        die "ZANKOURIA_ISO_MODE inválido: $ISO_MODE (solo experimental)"
        ;;
esac

OUT_REPO="$ROOT/out/repo"
OUT_PACKAGES="$ROOT/out/packages"
DEV_KEY_GPG="$ROOT/out/zankouria-dev-key.gpg"
DEV_KEY_ENV="$ROOT/out/zankouria-dev-key.env"
PROFILE_DIR="$ROOT/iso/profile"
INSTALLER_ASSETS="$ROOT/installer/archinstall"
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
[ -d "$INSTALLER_ASSETS" ] && [ ! -L "$INSTALLER_ASSETS" ] || \
    die "installer/archinstall debe ser un directorio regular, no un symlink"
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
if [ "$NETWORK_MODE" = "proxy" ] && ! command -v python3 >/dev/null 2>&1; then
    die "El modo proxy requiere python3 en el host para el proxy de egress controlado"
fi
if ! docker info >/dev/null 2>&1; then
    echo "Docker no disponible. Es un bloqueo de entorno, no de código." >&2
    exit 1
fi
if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
    die "Imagen $IMAGE no presente localmente; no se hace pull implícito de imagen mutable"
fi
IMAGE_ID="$(docker image inspect --format '{{.Id}}' "$IMAGE" 2>/dev/null || true)"
[[ "$IMAGE_ID" =~ ^sha256:[0-9a-f]{64}$ ]] || \
    die "No se pudo verificar el ID local de la imagen $IMAGE"
if [[ "$IMAGE" =~ ^sha256:[0-9a-f]{64}$ ]] && [ "$IMAGE_ID" != "$IMAGE" ]; then
    die "El ID local de la imagen ($IMAGE_ID) no coincide con el digest fijado ($IMAGE)"
fi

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
PROXY_PID=""
PROXY_SOCKET=""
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
    if [ -n "${PROXY_PID:-}" ]; then
        kill "$PROXY_PID" >/dev/null 2>&1 || true
        wait "$PROXY_PID" 2>/dev/null || true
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
    "$STAGE_INPUTS/out/packages" "$STAGE_INPUTS/scripts" "$STAGE_INPUTS/installer"
cp -a --reflink=auto -- "$PROFILE_DIR" "$STAGE_INPUTS/iso/profile"
cp -a --reflink=auto -- "$INSTALLER_ASSETS" "$STAGE_INPUTS/installer/archinstall"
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

if [ "$NETWORK_MODE" = "proxy" ]; then
    PROXY_DIR="$STAGE/egress"
    PROXY_PY="$PROXY_DIR/proxy.py"
    PROXY_LOG="$PROXY_DIR/proxy.log"
    PROXY_SOCKET="$STAGE_INPUTS/egress/proxy.sock"
    install -d -m 0700 "$PROXY_DIR" "$STAGE_INPUTS/egress"
    cat > "$PROXY_PY" <<'ZK_EGRESS_PROXY_PY'
import os
import select
import socket
import socketserver
import sys

ALLOWED = {("archive.archlinux.org", 443)}


def deny(conn, status="403 Forbidden"):
    try:
        conn.sendall(("HTTP/1.1 " + status + "\r\nConnection: close\r\n\r\n").encode("ascii"))
    except OSError:
        pass


def parse_connect(line):
    parts = line.split()
    if len(parts) != 3 or parts[0].upper() != "CONNECT" or not parts[2].startswith("HTTP/"):
        return None
    target = parts[1]
    if "@" in target or target.startswith("[") or ":" not in target:
        return None
    host, port = target.rsplit(":", 1)
    if not port.isdigit():
        return None
    return host.lower(), int(port)


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        conn = self.request
        conn.settimeout(30)
        data = b""
        while b"\r\n\r\n" not in data:
            if len(data) > 65536:
                deny(conn, "431 Request Header Fields Too Large")
                return
            try:
                chunk = conn.recv(4096)
            except OSError:
                return
            if not chunk:
                return
            data += chunk
        head, _, extra = data.partition(b"\r\n\r\n")
        line = head.split(b"\r\n", 1)[0].decode("ascii", "replace")
        dest = parse_connect(line)
        if dest is None or dest not in ALLOWED:
            print("DENY " + line, file=sys.stderr, flush=True)
            deny(conn)
            return
        try:
            upstream = socket.create_connection(dest, timeout=20)
        except OSError:
            print("UPSTREAM_ERROR " + dest[0], file=sys.stderr, flush=True)
            deny(conn, "502 Bad Gateway")
            return
        print("ALLOW " + f"{dest[0]}:{dest[1]}", file=sys.stderr, flush=True)
        try:
            conn.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            if extra:
                upstream.sendall(extra)
            conn.settimeout(None)
            upstream.settimeout(None)
            while True:
                readable, _, _ = select.select([conn, upstream], [], [], 60)
                if not readable:
                    break
                for sock in readable:
                    chunk = sock.recv(65536)
                    if not chunk:
                        return
                    (upstream if sock is conn else conn).sendall(chunk)
        except OSError:
            pass
        finally:
            upstream.close()


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


if __name__ == "__main__":
    path = sys.argv[1]
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass
    server = Server(path, Handler)
    os.chmod(path, 0o666)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass
ZK_EGRESS_PROXY_PY
    python3 -u "$PROXY_PY" "$PROXY_SOCKET" >"$PROXY_LOG" 2>&1 &
    PROXY_PID=$!
    proxy_ready=0
    for _ in {1..100}; do
        if [ -S "$PROXY_SOCKET" ]; then
            proxy_ready=1
            break
        fi
        if ! kill -0 "$PROXY_PID" 2>/dev/null; then
            break
        fi
        sleep 0.05
    done
    if [ "$proxy_ready" -ne 1 ]; then
        [ -s "$PROXY_LOG" ] && tail -n 20 "$PROXY_LOG" >&2 || true
        die "No se pudo iniciar el proxy de egress controlado; no se usa fallback a red host"
    fi
fi

cat <<EOF
== Builder ISO experimental (sin --privileged) ==
imagen=$IMAGE id=${IMAGE_ID:-desconocido}
red=$NETWORK_MODE ($NETWORK_LABEL)
toolchain=archiso/base-devel/python desde snapshot Arch $ARCH_SNAPSHOT_DATE (archive.archlinux.org; no rolling)
capabilities=8 (CHOWN,DAC_OVERRIDE,FSETID,FOWNER,SETGID,SETUID,SYS_CHROOT,SYS_ADMIN)
clave=dev-publica (no release; ISO sin firma)
modo=$ISO_MODE
EOF
if [ "$NETWORK_MODE" = "host-experimental" ]; then
    echo "AVISO: ZANKOURIA_ISO_NETWORK=host-experimental comparte la red del host sin allowlist; no es el modo por defecto ni una frontera de seguridad" >&2
fi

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
)
if [ "$NETWORK_MODE" = "host-experimental" ]; then
    docker_args+=(--network host)
else
    docker_args+=(--network none)
fi
docker_args+=(
    -v "$STAGE_INPUTS:/staging:ro"
    -v "$OUT_STAGE:/out"
    -e "HOST_UID=$(id -u)"
    -e "HOST_GID=$(id -g)"
    -e "ZANKOURIA_DEV_KEY_FPR=$DEV_KEY_FPR"
    -e "ZANKOURIA_ISO_MODE=$ISO_MODE"
    -e "ZANKOURIA_ISO_NETWORK_MODE=$NETWORK_MODE"
    -e "ZANKOURIA_ISO_ARCH_SNAPSHOT_DATE=$ARCH_SNAPSHOT_DATE"
)
if [ "$NETWORK_MODE" = "proxy" ]; then
    docker_args+=(-e "ZANKOURIA_ISO_PROXY_SOCKET=/staging/egress/proxy.sock")
fi
docker_args+=(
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
