#!/usr/bin/env bash
# Se ejecuta como root dentro del contenedor Arch sin --privileged.
# El workspace está en NTFS: pacman no puede crear rutas con ':' (epochs).
# Por eso todo el chroot y el perfil viven en /tmp del contenedor.
# Los inputs llegan en /staging (solo lectura) y la salida se escribe en /out.
# En modo proxy la red es solo loopback (--network none) y el egress sale por
# un socket Unix montado en /staging/egress/proxy.sock con allowlist fijada.
set -euo pipefail

ROOT=/staging
BUILD=/tmp/zankouria-build
PROFILE="$BUILD/iso-profile"
ISO_OUT=/out
ISO_MODE="${ZANKOURIA_ISO_MODE:-experimental}"
NETWORK_MODE="${ZANKOURIA_ISO_NETWORK_MODE:-}"
ARCH_SNAPSHOT_DATE="${ZANKOURIA_ISO_ARCH_SNAPSHOT_DATE:-}"
PROXY_SOCKET="${ZANKOURIA_ISO_PROXY_SOCKET:-}"
PROXY_PORT=3128
RELAY_PID=""

die() { echo "STOP: $*" >&2; exit 1; }

cleanup_inner() {
    if [ -n "${RELAY_PID:-}" ]; then
        kill "$RELAY_PID" >/dev/null 2>&1 || true
        wait "$RELAY_PID" 2>/dev/null || true
    fi
}
trap cleanup_inner EXIT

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

verify_network_isolation() {
    local ifaces=()
    case "$NETWORK_MODE" in
        proxy)
            mapfile -t ifaces < <(find /sys/class/net -mindepth 1 -maxdepth 1 -printf '%f\n' 2>/dev/null | LC_ALL=C sort)
            [ "${ifaces[*]:-}" = "lo" ] || \
                die "Modo proxy exige solo la interfaz loopback (interfaces: ${ifaces[*]:-ninguna})"
            if awk 'NR > 1 && $2 == "00000000" { found = 1 } END { exit(found ? 0 : 1) }' /proc/net/route; then
                die "Modo proxy no debe tener ruta por defecto"
            fi
            [ -S "$PROXY_SOCKET" ] || die "Socket del proxy ausente o no es socket: $PROXY_SOCKET"
            echo "== Red aislada verificada (modo proxy: solo loopback, egress por socket Unix con allowlist) =="
            ;;
        host-experimental)
            echo "AVISO: red host-experimental comparte el namespace de red del host sin allowlist"
            ;;
        *)
            die "ZANKOURIA_ISO_NETWORK_MODE inválido o ausente: '${NETWORK_MODE}'"
            ;;
    esac
}

start_proxy_relay() {
    local relay=/tmp/zankouria-egress-relay.py
    local ready=0 _
    command -v python3 >/dev/null 2>&1 || \
        die "Modo proxy requiere python3 en la imagen para el relay local (imagen: sin python3; no se hace fallback a red host)"
    cat > "$relay" <<'ZK_EGRESS_RELAY_PY'
import socket
import sys
import threading

unix_path = sys.argv[1]
port = int(sys.argv[2])
server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind(("127.0.0.1", port))
server.listen(64)


def pump(src, dst):
    try:
        while True:
            chunk = src.recv(65536)
            if not chunk:
                return
            dst.sendall(chunk)
    except OSError:
        return


def handle(client):
    try:
        upstream = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        upstream.connect(unix_path)
    except OSError:
        client.close()
        return
    thread = threading.Thread(target=pump, args=(client, upstream), daemon=True)
    thread.start()
    pump(upstream, client)
    client.close()
    upstream.close()


while True:
    connection, _ = server.accept()
    threading.Thread(target=handle, args=(connection,), daemon=True).start()
ZK_EGRESS_RELAY_PY
    python3 -u "$relay" "$PROXY_SOCKET" "$PROXY_PORT" >/tmp/zankouria-egress-relay.log 2>&1 &
    RELAY_PID=$!
    for _ in {1..100}; do
        if (exec 3<>/dev/tcp/127.0.0.1/"$PROXY_PORT") 2>/dev/null; then
            ready=1
            break
        fi
        if ! kill -0 "$RELAY_PID" 2>/dev/null; then
            break
        fi
        sleep 0.05
    done
    if [ "$ready" -ne 1 ]; then
        [ -s /tmp/zankouria-egress-relay.log ] && tail -n 20 /tmp/zankouria-egress-relay.log >&2 || true
        die "No se pudo iniciar el relay local del proxy de egress"
    fi
    local proxy_url="http://127.0.0.1:$PROXY_PORT"
    export http_proxy="$proxy_url" https_proxy="$proxy_url" \
        HTTP_PROXY="$proxy_url" HTTPS_PROXY="$proxy_url" \
        all_proxy="$proxy_url" ALL_PROXY="$proxy_url" \
        no_proxy="127.0.0.1,localhost" NO_PROXY="127.0.0.1,localhost"
}

write_toolchain_pacman_conf() {
    local conf=/tmp/zankouria-toolchain-pacman.conf
    cat > "$conf" <<EOF
[options]
Architecture = x86_64
HoldPkg = pacman glibc
CheckSpace
NoProgressBar
VerbosePkgLists
SigLevel = Required DatabaseOptional
LocalFileSigLevel = Required
RemoteFileSigLevel = Required
GPGDir = /etc/pacman.d/gnupg
DBPath = /var/lib/pacman
CacheDir = /var/cache/pacman/pkg
LogFile = /var/log/pacman.log
HookDir = /etc/pacman.d/hooks

[core]
Server = https://archive.archlinux.org/repos/$ARCH_SNAPSHOT_DATE/\$repo/os/\$arch

[extra]
Server = https://archive.archlinux.org/repos/$ARCH_SNAPSHOT_DATE/\$repo/os/\$arch
EOF
}

pin_profile_pacman_conf() {
    local conf="$PROFILE/pacman.conf"
    local server="https://archive.archlinux.org/repos/$ARCH_SNAPSHOT_DATE/\$repo/os/\$arch"
    local count
    sed -i "s|@ZANKOURIA_REPO_SERVER@|file:///opt/zankouria/buildrepo/\$arch|" "$conf"
    count="$(grep -cE '^[[:space:]]*Include[[:space:]]*=[[:space:]]*/etc/pacman\.d/mirrorlist[[:space:]]*$' "$conf" || true)"
    [ "$count" -eq 2 ] || \
        die "pacman.conf del perfil debe incluir /etc/pacman.d/mirrorlist exactamente en [core] y [extra] (encontrados: $count); no se permite fallback rolling"
    sed -i -E "s|^[[:space:]]*Include[[:space:]]*=[[:space:]]*/etc/pacman\.d/mirrorlist[[:space:]]*$|Server = $server|" "$conf"
    if grep -qE '^[[:space:]]*Include[[:space:]]*=[[:space:]]*/etc/pacman\.d/mirrorlist[[:space:]]*$' "$conf"; then
        die "No se pudo fijar [core]/[extra] al snapshot $ARCH_SNAPSHOT_DATE"
    fi
    count="$(grep -cF "Server = https://archive.archlinux.org/repos/$ARCH_SNAPSHOT_DATE/" "$conf" || true)"
    [ "$count" -eq 2 ] || \
        die "No se fijaron exactamente dos servidores de snapshot en pacman.conf del perfil (encontrados: $count)"
}

case "$ISO_MODE" in
    experimental) ;;
    release|release-candidate|production-release)
        die "El modo $ISO_MODE falla cerrado: cadena/clave de producción ausente (ZK-030/ZK-007); no se firma ni se presenta como release"
        ;;
    *) die "ZANKOURIA_ISO_MODE inválido: $ISO_MODE" ;;
esac
[[ "$ARCH_SNAPSHOT_DATE" =~ ^[0-9]{4}/[0-9]{2}/[0-9]{2}$ ]] || \
    die "ZANKOURIA_ISO_ARCH_SNAPSHOT_DATE inválida: $ARCH_SNAPSHOT_DATE"
case "$NETWORK_MODE" in
    proxy)
        [ "$PROXY_SOCKET" = "/staging/egress/proxy.sock" ] || \
            die "ZANKOURIA_ISO_PROXY_SOCKET inválido en modo proxy: ${PROXY_SOCKET:-ausente}"
        ;;
    host-experimental)
        [ -z "$PROXY_SOCKET" ] || die "Modo host-experimental no admite ZANKOURIA_ISO_PROXY_SOCKET"
        ;;
    *) die "ZANKOURIA_ISO_NETWORK_MODE inválido o ausente: '${NETWORK_MODE}'" ;;
esac

[ "$(id -u)" -eq 0 ] || die "El inner debe ejecutarse como root dentro del contenedor"
verify_container_isolation
verify_network_isolation

[[ "${HOST_UID:-}" =~ ^[0-9]+$ ]] || die "HOST_UID inválido"
[[ "${HOST_GID:-}" =~ ^[0-9]+$ ]] || die "HOST_GID inválido"
DEV_KEY_FPR="${ZANKOURIA_DEV_KEY_FPR:-}"
[[ "$DEV_KEY_FPR" =~ ^([0-9A-Fa-f]{40}|[0-9A-Fa-f]{64})$ ]] || \
    die "ZANKOURIA_DEV_KEY_FPR inválida (se esperan 40 o 64 hex)"

for path in "$ROOT/iso/profile" "$ROOT/installer/archinstall" \
        "$ROOT/out/repo" "$ROOT/out/repo/x86_64" \
        "$ROOT/out/packages" "$ROOT/out/zankouria-dev-key.gpg" \
        "$ROOT/scripts/iso-build-inner.sh"; do
    [ ! -L "$path" ] || die "Input de staging rechazado por ser symlink: $path"
done
[ -d "$ROOT/iso/profile" ] || die "Falta /staging/iso/profile"
[ -f "$ROOT/iso/profile/profiledef.sh" ] || die "Falta /staging/iso/profile/profiledef.sh"
[ -d "$ROOT/installer/archinstall" ] || die "Falta /staging/installer/archinstall"
[ -f "$ROOT/installer/archinstall/README.md" ] || die "Falta README.md en installer/archinstall"
[ -f "$ROOT/installer/archinstall/validate.py" ] || die "Falta validate.py en installer/archinstall"
for preset in zankouria-base-kde-uefi.json zankouria-base-kde-bios.json; do
    [ -f "$ROOT/installer/archinstall/presets/$preset" ] || \
        die "Falta preset de Archinstall en staging: presets/$preset"
done
if find "$ROOT/installer/archinstall" -type l -print -quit | grep -q .; then
    die "installer/archinstall contiene symlinks; copia fail-closed rechazada"
fi
[ -d "$ROOT/out/repo/x86_64" ] || die "Falta /staging/out/repo/x86_64"
[ -f "$ROOT/out/repo/x86_64/zankouria.db.tar.zst" ] || die "Falta zankouria.db.tar.zst en staging"
[ -d "$ROOT/out/packages" ] || die "Falta /staging/out/packages"
compgen -G "$ROOT/out/packages/*.pkg.tar.zst" >/dev/null || die "No hay paquetes en /staging/out/packages"
[ -f "$ROOT/out/zankouria-dev-key.gpg" ] && [ ! -L "$ROOT/out/zankouria-dev-key.gpg" ] || \
    die "Falta /staging/out/zankouria-dev-key.gpg regular"
for staged in "$ROOT/iso/profile" "$ROOT/installer/archinstall" \
        "$ROOT/out/repo" "$ROOT/out/packages" \
        "$ROOT/out/zankouria-dev-key.gpg" "$ROOT/scripts/iso-build-inner.sh"; do
    is_readonly_mount "$staged" || die "Input de staging no está montado read-only: $staged"
done
[ -d "$ISO_OUT" ] && [ ! -L "$ISO_OUT" ] || die "/out debe ser un directorio regular"

if [ "$NETWORK_MODE" = "proxy" ]; then
    start_proxy_relay
else
    unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY all_proxy ALL_PROXY
fi

echo "== Toolchain Arch fijada (snapshot $ARCH_SNAPSHOT_DATE, red $NETWORK_MODE) =="
write_toolchain_pacman_conf
pacman --config /tmp/zankouria-toolchain-pacman.conf -Sy --noconfirm --needed archiso base-devel python >/dev/null
pacman -Q archiso base-devel python

echo "== Perfil base releng + overlay Zankouria =="
rm -rf "$BUILD"
mkdir -p "$PROFILE"
cp -a /usr/share/archiso/configs/releng/. "$PROFILE/"
cp -a "$ROOT/iso/profile/." "$PROFILE/"

echo "== Entradas de arranque Zankouria (placeholders Archiso) =="
find "$PROFILE/syslinux" "$PROFILE/efiboot/loader/entries" -type f \( -name '*.cfg' -o -name '*.conf' \) \
    -exec sed -i -e 's/Arch Linux/Zankouria Linux/g' {} +

echo "== Assets Archinstall dentro de la ISO =="
ARCHINSTALL_DEST="$PROFILE/airootfs/usr/share/zankouria/archinstall"
rm -rf "$ARCHINSTALL_DEST"
mkdir -p "$(dirname "$ARCHINSTALL_DEST")"
cp -a "$ROOT/installer/archinstall" "$ARCHINSTALL_DEST"
if find "$ARCHINSTALL_DEST" -type l -print -quit | grep -q .; then
    die "La copia de installer/archinstall en la ISO contiene symlinks"
fi
for required in README.md validate.py credentials.example.json \
        presets/zankouria-base-kde-uefi.json presets/zankouria-base-kde-bios.json \
        presets/zankouria-minimal-uefi.json presets/zankouria-minimal-bios.json \
        disk-layouts/uefi-gpt-ext4.json disk-layouts/bios-mbr-ext4.json; do
    [ -f "$ARCHINSTALL_DEST/$required" ] || \
        die "Falta asset Archinstall en la ISO: $required"
done
chmod -R u=rwX,go=rX "$ARCHINSTALL_DEST"

echo "== Repositorio firmado dentro de la ISO (para el sistema live) =="
mkdir -p "$PROFILE/airootfs/opt/zankouria/repo/x86_64"
shopt -s nullglob
repo_pkgs=()
for pkg in "$ROOT"/out/repo/x86_64/*.pkg.tar.zst; do
    [ -f "$pkg" ] || die "Entrada inválida en repo staging: $pkg"
    case "${pkg##*/}" in
        zankouria-keyring-*.pkg.tar.zst)
            echo "Omitido de la ISO (paquete solo dev): ${pkg##*/}" >&2
            continue
            ;;
    esac
    repo_pkgs+=("$pkg")
done
if [ "${#repo_pkgs[@]}" -eq 0 ]; then
    die "El repositorio firmado de staging no contiene paquetes"
fi
for pkg in "${repo_pkgs[@]}"; do
    [ -f "$pkg.sig" ] || die "Falta firma de paquete en repo staging: ${pkg##*/}.sig"
done
[ -f "$ROOT/out/repo/x86_64/zankouria.db.tar.zst.sig" ] || \
    die "Falta firma de la base de datos del repo staging (zankouria.db.tar.zst.sig)"
if bsdtar -tf "$ROOT/out/repo/x86_64/zankouria.db.tar.zst" 2>/dev/null | grep -q '^zankouria-keyring-'; then
    die "La DB del repo staging incluye zankouria-keyring (solo dev); regenera el repo sin keyring dev"
fi
for item in "${repo_pkgs[@]}" "${repo_pkgs[@]/%/.sig}" \
        "$ROOT"/out/repo/x86_64/zankouria.db* "$ROOT"/out/repo/x86_64/zankouria.files*; do
    case "${item##*/}" in
        zankouria-keyring-*.pkg.tar.zst.sig) continue ;;
        zankouria-keyring-*.pkg.tar.zst) continue ;;
    esac
    [ -f "$item" ] || die "Entrada inválida en repo staging: $item"
    if [ -L "$item" ]; then
        target="$(readlink -f "$item")"
        case "$target" in
            "$ROOT/out/repo/x86_64/"*) ;;
            *) die "Symlink de repo staging apunta fuera del repo: $item -> $target" ;;
        esac
    fi
    cp -f "$item" "$PROFILE/airootfs/opt/zankouria/repo/x86_64/"
done
shopt -u nullglob

echo "== Repositorio de build sin firmas (solo para pacstrap) =="
BUILD_REPO="$PROFILE/airootfs/opt/zankouria/buildrepo/x86_64"
rm -rf "$PROFILE/airootfs/opt/zankouria/buildrepo"
mkdir -p "$BUILD_REPO"
shopt -s nullglob
build_pkgs=()
for pkg in "$ROOT"/out/packages/*.pkg.tar.zst; do
    [ -f "$pkg" ] || die "Entrada inválida en out/packages de staging: $pkg"
    case "${pkg##*/}" in
        zankouria-keyring-*.pkg.tar.zst)
            echo "Omitido de buildrepo (paquete solo dev): ${pkg##*/}" >&2
            continue
            ;;
    esac
    cp -f "$pkg" "$BUILD_REPO/"
    build_pkgs+=("$BUILD_REPO/${pkg##*/}")
done
[ "${#build_pkgs[@]}" -gt 0 ] || die "No hay paquetes para el buildrepo tras excluir keyring dev"
repo-add "$BUILD_REPO/zankouria.db.tar.zst" "${build_pkgs[@]}" >/dev/null
shopt -u nullglob
mkdir -p /opt/zankouria/buildrepo/x86_64
cp -f "$BUILD_REPO"/* /opt/zankouria/buildrepo/x86_64/

echo "== Clave de desarrollo dentro de la ISO =="
mkdir -p "$PROFILE/airootfs/usr/share/zankouria/keys"
cp -f "$ROOT/out/zankouria-dev-key.gpg" "$PROFILE/airootfs/usr/share/zankouria/keys/zankouria-dev.gpg"

echo "== Configuración de build contra repos fijados =="
pin_profile_pacman_conf

sed "s|@ZANKOURIA_DEV_FPR@|$DEV_KEY_FPR|" \
    "$PROFILE/airootfs/root/customize_airootfs.sh.in" \
    > "$PROFILE/airootfs/root/customize_airootfs.sh"
chmod 700 "$PROFILE/airootfs/root/customize_airootfs.sh"
rm -f "$PROFILE/airootfs/root/customize_airootfs.sh.in"

# Compatibilidad transitoria: Agente 10 elimina el servicio dev-key y su
# render; si el perfil aún trae el .in (rama base sin ese commit) se renderiza
# para que el live antiguo no falle al habilitar la unidad.
LEGACY_DEV_KEY_UNIT="$PROFILE/airootfs/etc/systemd/system/zankouria-dev-key.service.in"
if [ -f "$LEGACY_DEV_KEY_UNIT" ]; then
    sed "s|@ZANKOURIA_DEV_FPR@|$DEV_KEY_FPR|" "$LEGACY_DEV_KEY_UNIT" \
        > "$PROFILE/airootfs/etc/systemd/system/zankouria-dev-key.service"
    rm -f "$LEGACY_DEV_KEY_UNIT"
fi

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
