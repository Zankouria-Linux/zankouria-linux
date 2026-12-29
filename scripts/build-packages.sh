#!/usr/bin/env bash
# Construye los paquetes Zankouria en un chroot limpio con devtools
# dentro de un contenedor Arch aislado. El chroot vive en un volumen Docker
# POSIX, nunca en el workspace NTFS.
set -euo pipefail
umask 022

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/out"

PKGS="${ZANKOURIA_PACKAGES_DIR:-$ROOT/deps/zankouria-packages}"
BRANDING="${ZANKOURIA_BRANDING_DIR:-$ROOT/deps/zankouria-branding}"
ONLY_PACKAGE="${ZANKOURIA_ONLY_PACKAGE:-}"
DEV_KEY="${ZANKOURIA_DEV_KEY_FILE:-$ROOT/out/zankouria-dev-key.gpg}"
UPSTREAM_PGP_KEY="$ROOT/config/upstream-keys/7FEA3DA6169C77D6.asc"
UPSTREAM_PGP_KEY_SHA256="bfb80be9209582d07ede75dcae05f192d21b5e52539d7131d373fcd849c1264a"
UPSTREAM_PGP_KEY_CONTAINER="/usr/local/share/zankouria/upstream-keys/7FEA3DA6169C77D6.asc"
LOCKED_IMAGE_LOCK="$ROOT/builder-image/builder-image.lock.json"
LOCKED_IMAGE_VERIFIER="$ROOT/builder-image/verify-image.py"
IMAGE=""
CACHE_VOLUME="${ZANKOURIA_PACMAN_CACHE_VOLUME:-zankouria-pacman-cache}"
SOURCE_CACHE="${ZANKOURIA_SOURCE_CACHE:-}"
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
)

die() { echo "STOP: $*" >&2; exit 1; }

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

usage() {
    cat <<'EOF'
Uso: scripts/build-packages.sh [--package NOMBRE]

Modos (ZANKOURIA_BUILD_MODE; si se omite: snapshot-experimental con snapshot
o rolling-experimental con ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1):
  rolling-experimental    Prueba con repos Arch rolling; exige
                          ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1 y se marca
                          NON-REPRODUCIBLE/experimental. No es release.
  snapshot-experimental   Snapshot Arch D local verificado por
                          verify-arch-snapshot con reporte experimental v1,
                          pin versionado del verificador e inputs exactos.
                          No es release (release_ready=false; ZK-030/ZK-007).
  release-candidate       Falla cerrado: cadena de confianza de producción no
                          aprobada (ZK-030/ZK-007).
  production-release      Falla cerrado: cadena de confianza de producción no
                          aprobada (ZK-030/ZK-007).

Variables relevantes (interfaz canónica D/A; todas obligatorias en modo snapshot):
  ZANKOURIA_ARCH_SNAPSHOT_ID       ID inmutable arch-x86_64-YYYY-MM-DD-<64 hex>
                                   (alias ZANKOURIA_SNAPSHOT_ID)
  ZANKOURIA_ARCH_SNAPSHOT_DIR      Directorio POSIX del snapshot montado en /arch-snapshot
  ZANKOURIA_ARCH_SNAPSHOT_LOCK     Ruta al arch-snapshot.lock (esquema cerrado D)
  ZANKOURIA_TRUST_DOMAIN           zankouria-test o zankouria-production; debe
                                   coincidir con lock.trust_domain
  ZANKOURIA_PACMAN_CONF            pacman.conf renderizado del snapshot
                                   (alias PACMAN_CONF; por defecto <snapshot>/pacman.conf)
  ZANKOURIA_VERIFIER_PATH          Ejecutable verify-arch-snapshot a usar
                                   (por defecto tools/zk032/verify-arch-snapshot
                                   del repo, o verify-arch-snapshot en PATH)
  ZANKOURIA_VERIFIER_MAX_AGE_SECONDS
                                   Ventana máxima de frescura de generated_at
                                   del reporte del verificador (defecto 300 s)
  ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1
                                   Solo para rolling-experimental (no combinable
                                   con variables de snapshot ni trust domain)
  ZANKOURIA_PACKAGES_DIR           Checkout fijado de zankouria-packages
  ZANKOURIA_BRANDING_DIR           Checkout fijado de zankouria-branding
  ZANKOURIA_DEV_KEY_FILE           Clave pública dev para zankouria-keyring
  ZANKOURIA_SOURCE_CACHE           Opcional en snapshot-experimental: directorio
                                   con fuentes upstream pre-descargadas (archivos
                                   regulares sin symlinks) que se estagean como
                                   inputs y se copian a SRCDEST; makepkg sigue
                                   verificando sha256sums y firmas PGP pinneadas
  ZANKOURIA_ONLY_PACKAGE           Construye solo un paquete (no publica)
  ZANKOURIA_BUILD_ID               Identificador de build
  ZANKOURIA_BUILDER_IMAGE          En snapshot-experimental: opcional, solo puede
                                   ser el tag o image_id fijados en
                                   builder-image/builder-image.lock.json (no
                                   sustituye la imagen verificada). En
                                   rolling-experimental explícito: imagen local
                                   (defecto archlinux:latest, NON-REPRODUCIBLE)
  ZANKOURIA_BUILDER_OCI_ARCHIVE    Opcional en snapshot-experimental: ruta del
                                   archivo OCI/docker-save local a verificar
                                   contra SHA-256/manifiesto/config/layers del lock
  SOURCE_DATE_EPOCH                Epoch reproducible (defecto: commits fijados)
  ZANKOURIA_PACKAGER               Packager de .PKGINFO (defecto dev)

verify-arch-snapshot debe emitir el contrato experimental común v1; el pin
versionado independiente vive en config/verify-arch-snapshot.sha256. Los modos
release-* fallan cerrado mientras la cadena de confianza de producción
(ZK-030/ZK-007) no esté aprobada. No se declara reproducibilidad ni release.
EOF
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
    found+=("$(read_pkgname "$dir/PKGBUILD")")
done
mapfile -t found < <(printf '%s\n' "${found[@]}" | sort)
mapfile -t expected_sorted < <(printf '%s\n' "${EXPECTED_PACKAGES[@]}" | sort)
if [ "${found[*]}" != "${expected_sorted[*]}" ]; then
    die "Conjunto de PKGBUILDs inesperado: ${found[*]} (esperado: ${expected_sorted[*]})"
fi

if [ -n "$ONLY_PACKAGE" ]; then
    case " ${EXPECTED_PACKAGES[*]} " in
        *" $ONLY_PACKAGE "*) ;;
        *) die "Paquete desconocido: $ONLY_PACKAGE" ;;
    esac
fi

if [ -z "$ONLY_PACKAGE" ] || [ "$ONLY_PACKAGE" = "zankouria-keyring" ]; then
    [ -f "$DEV_KEY" ] && [ ! -L "$DEV_KEY" ] && [ -s "$DEV_KEY" ] || \
        die "Falta la clave pública de desarrollo regular, no vacía y no symlink $DEV_KEY (material dev, no producción)"
fi

DEV_KEY_SHA=""
if [ -e "$DEV_KEY" ]; then
    [ -f "$DEV_KEY" ] && [ ! -L "$DEV_KEY" ] && [ -s "$DEV_KEY" ] || \
        die "ZANKOURIA_DEV_KEY_FILE debe ser un archivo regular no vacío (no symlink): $DEV_KEY"
    DEV_KEY_SHA="$(sha256sum "$DEV_KEY" | awk '{print $1}')"
fi

[ -f "$UPSTREAM_PGP_KEY" ] && [ ! -L "$UPSTREAM_PGP_KEY" ] && [ -s "$UPSTREAM_PGP_KEY" ] || \
    die "Falta clave PGP upstream regular, no vacía y no symlink: $UPSTREAM_PGP_KEY"
[ "$(sha256sum "$UPSTREAM_PGP_KEY" | awk '{print $1}')" = "$UPSTREAM_PGP_KEY_SHA256" ] || \
    die "SHA-256 de clave PGP upstream no coincide con el pin versionado: $UPSTREAM_PGP_KEY"

# Modo de build y variables de snapshot Arch (interfaz canónica D/A).
SNAPSHOT_ID="${ZANKOURIA_ARCH_SNAPSHOT_ID:-${ZANKOURIA_SNAPSHOT_ID:-}}"
if [ -n "${ZANKOURIA_ARCH_SNAPSHOT_ID:-}" ] && [ -n "${ZANKOURIA_SNAPSHOT_ID:-}" ] && \
   [ "$ZANKOURIA_ARCH_SNAPSHOT_ID" != "$ZANKOURIA_SNAPSHOT_ID" ]; then
    die "ZANKOURIA_ARCH_SNAPSHOT_ID y su alias ZANKOURIA_SNAPSHOT_ID difieren"
fi
SNAPSHOT_DIR="${ZANKOURIA_ARCH_SNAPSHOT_DIR:-}"
SNAPSHOT_LOCK="${ZANKOURIA_ARCH_SNAPSHOT_LOCK:-}"
SNAPSHOT_CONF="${ZANKOURIA_PACMAN_CONF:-${PACMAN_CONF:-}}"
TRUST_DOMAIN="${ZANKOURIA_TRUST_DOMAIN:-}"
REQUESTED_MODE="${ZANKOURIA_BUILD_MODE:-}"
ALLOW_ROLLING="${ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL:-0}"
SNAPSHOT_LABEL=""
SNAPSHOT_LOCK_SHA256=""
SNAPSHOT_MANIFEST_SHA256=""
SNAPSHOT_CHECKSUMS_SHA256=""
SNAPSHOT_CONF_SHA256=""
SNAPSHOT_VERIFICATION_STATUS=""
VERIFIER_SHA256=""
VERIFIER_PIN_VALUE=""
VERIFIER_PIN_FILE_SHA256=""
VERIFIER_VERSION=""
VERIFIER_REPORT_SHA256=""
VERIFIER_GENERATED_AT=""
VERIFIER_BLOCKERS_JSON=""
VERIFIER_CHECKS_JSON=""
VERIFIED_AT_UTC=""
SNAPSHOT_KEYRING_VERSION=""
SNAPSHOT_KEYRING_REL_DIR=""
SNAPSHOT_KEYRING_GPG_SHA256=""
SNAPSHOT_KEYRING_TRUSTED_SHA256=""
SNAPSHOT_KEYRING_REVOKED_SHA256=""
MODE=""

snapshot_inputs_present=0
if [ -n "$SNAPSHOT_ID" ] || [ -n "$SNAPSHOT_DIR" ] || [ -n "$SNAPSHOT_LOCK" ] || \
   [ -n "$SNAPSHOT_CONF" ] || [ -n "${ZANKOURIA_SNAPSHOT_ID:-}" ]; then
    snapshot_inputs_present=1
fi

case "$ALLOW_ROLLING" in
    0|1) ;;
    *) die "ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL debe ser 0 o 1 (recibido: $ALLOW_ROLLING)" ;;
esac

if [ -n "$REQUESTED_MODE" ]; then
    case "$REQUESTED_MODE" in
        rolling-experimental|snapshot-experimental|release-candidate|production-release)
            MODE="$REQUESTED_MODE"
            ;;
        snapshot-authenticated)
            echo "AVISO: snapshot-authenticated es alias heredado de snapshot-experimental (no-release)" >&2
            MODE="snapshot-experimental"
            ;;
        release-production)
            echo "AVISO: release-production es alias heredado de production-release (falla cerrado)" >&2
            MODE="production-release"
            ;;
        *)
            die "ZANKOURIA_BUILD_MODE desconocido: $REQUESTED_MODE (permitidos: rolling-experimental, snapshot-experimental, release-candidate, production-release)" ;;
    esac
elif [ "$snapshot_inputs_present" -eq 1 ]; then
    if [ "$ALLOW_ROLLING" = "1" ]; then
        die "No se pueden combinar variables de snapshot con ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1"
    fi
    MODE="snapshot-experimental"
elif [ "$ALLOW_ROLLING" = "1" ]; then
    MODE="rolling-experimental"
else
    die "No hay snapshot Arch definido ni modo rolling experimental. Define ZANKOURIA_ARCH_SNAPSHOT_ID/DIR/LOCK y ZANKOURIA_TRUST_DOMAIN, o exporta ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1 (NON-REPRODUCIBLE/experimental)."
fi

case "$MODE" in
    release-candidate|production-release)
        die "El modo $MODE falla cerrado: la cadena de confianza de producción no está aprobada (ZK-030, ZK-007); un reporte experimental con release_ready=false nunca autoriza release ni producción"
        ;;
esac

check_posix_fs "$ROOT" "El árbol de trabajo Linux"

case "$MODE" in
    rolling-experimental)
        [ "$ALLOW_ROLLING" = "1" ] || die "El modo rolling-experimental exige ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1 (resultado NON-REPRODUCIBLE/experimental)"
        [ "$snapshot_inputs_present" -eq 0 ] || die "rolling-experimental no admite variables de snapshot Arch"
        [ -z "$TRUST_DOMAIN" ] || die "ZANKOURIA_TRUST_DOMAIN no aplica en rolling-experimental; no se puede atribuir dominio de confianza a un build rolling"
        SNAPSHOT_LABEL=""
        ;;
    snapshot-experimental)
        [ "$ALLOW_ROLLING" = "1" ] && die "El modo $MODE no admite ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1"
        [ "$snapshot_inputs_present" -eq 1 ] || die "Faltan variables de snapshot Arch para el modo $MODE"
        [ -n "$SNAPSHOT_ID" ] || die "Falta ZANKOURIA_ARCH_SNAPSHOT_ID (o alias ZANKOURIA_SNAPSHOT_ID) en modo $MODE"
        [[ "$SNAPSHOT_ID" =~ ^arch-x86_64-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9a-f]{64}$ ]] || \
            die "ZANKOURIA_ARCH_SNAPSHOT_ID no es un ID inmutable válido: $SNAPSHOT_ID (formato arch-x86_64-YYYY-MM-DD-<64 hex>)"
        [ -n "$SNAPSHOT_DIR" ] || die "Falta ZANKOURIA_ARCH_SNAPSHOT_DIR en modo $MODE"
        [ -d "$SNAPSHOT_DIR" ] || die "ZANKOURIA_ARCH_SNAPSHOT_DIR no existe: $SNAPSHOT_DIR"
        SNAPSHOT_DIR="$(cd "$SNAPSHOT_DIR" && pwd -P)"
        check_posix_fs "$SNAPSHOT_DIR" "El snapshot Arch"
        [ -n "$SNAPSHOT_LOCK" ] || die "Falta ZANKOURIA_ARCH_SNAPSHOT_LOCK (ruta al arch-snapshot.lock) en modo $MODE"
        [ -f "$SNAPSHOT_LOCK" ] && [ ! -L "$SNAPSHOT_LOCK" ] || \
            die "Falta arch-snapshot.lock regular (no symlink): $SNAPSHOT_LOCK"
        SNAPSHOT_LOCK="$(cd "$(dirname "$SNAPSHOT_LOCK")" && pwd -P)/$(basename "$SNAPSHOT_LOCK")"
        if [ -z "$SNAPSHOT_CONF" ]; then
            SNAPSHOT_CONF="$SNAPSHOT_DIR/pacman.conf"
        fi
        [ -f "$SNAPSHOT_CONF" ] && [ ! -L "$SNAPSHOT_CONF" ] || \
            die "Falta pacman.conf de snapshot regular (no symlink): $SNAPSHOT_CONF"
        SNAPSHOT_CONF="$(cd "$(dirname "$SNAPSHOT_CONF")" && pwd -P)/$(basename "$SNAPSHOT_CONF")"
        [ -n "$TRUST_DOMAIN" ] || die "Falta ZANKOURIA_TRUST_DOMAIN en modo $MODE (zankouria-test|zankouria-production)"
        case "$TRUST_DOMAIN" in
            zankouria-test|zankouria-production) ;;
            upstream-arch)
                die "ZANKOURIA_TRUST_DOMAIN='upstream-arch' es incompatible con el perfil de snapshot Zankouria; upstream-arch solo identifica repos/paquetes Arch upstream"
                ;;
            *)
                die "ZANKOURIA_TRUST_DOMAIN desconocido: '$TRUST_DOMAIN' (permitidos: zankouria-test, zankouria-production)"
                ;;
        esac

        python3 - "$SNAPSHOT_LOCK" "$SNAPSHOT_ID" "$TRUST_DOMAIN" "$SNAPSHOT_CONF" "$SNAPSHOT_DIR" "$MODE" <<'PY'
import datetime
import hashlib
import json
import os
import posixpath
import re
import sys

lock_path, expected_id, expected_domain, conf_path, snapshot_dir, mode = sys.argv[1:7]
ALLOWED_DOMAINS = {"zankouria-test", "zankouria-production"}


def fail(message):
    print(f"STOP: {message}", file=sys.stderr)
    raise SystemExit(1)


class DuplicateKeyError(Exception):
    pass


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKeyError(key)
        result[key] = value
    return result


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


placeholder_re = re.compile(r"<[^<>]*>|@[A-Za-z0-9_./:+-]*[A-Za-z0-9_]@")
pending_re = re.compile(r"\bPENDIENTE\b", re.IGNORECASE)
HEX64_RE = re.compile(r"[0-9a-f]{64}")
ID_RE = re.compile(r"^arch-x86_64-([0-9]{4}-[0-9]{2}-[0-9]{2})-([0-9a-f]{64})$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
TS_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def has_placeholder(text):
    return bool(placeholder_re.search(text) or pending_re.search(text))


def load_json_strict(path, label):
    try:
        raw = open(path, "rb").read()
    except OSError as exc:
        fail(f"{label} no se puede leer: {exc}")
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
        fail(f"{label}: debe ser un objeto JSON")
    return value


def is_root_fingerprint_key(key):
    normalized = re.sub(r"[^a-z0-9]+", "_", str(key).lower()).strip("_")
    compact = re.sub(r"[^a-z0-9]+", "", str(key).lower())
    tokens = normalized.split("_")
    return (
        "rootfingerprint" in compact
        or ("root" in compact and "fingerprint" in compact)
        or compact in {"rootfp", "anchorfingerprint"}
        or ("root" in tokens and "fingerprint" in tokens)
    )


def walk_lock(value, path="lock"):
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str):
                if is_root_fingerprint_key(key):
                    fail(
                        f"arch-snapshot.lock contiene '{key}' en {path}; el lock no debe "
                        "duplicar root_fingerprint/huella raíz (fuente única: descriptor de ancla)"
                    )
                if has_placeholder(key):
                    fail(f"arch-snapshot.lock: clave con marcador sin renderizar en {path}")
            walk_lock(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            walk_lock(item, f"{path}[{index}]")
    elif isinstance(value, str):
        if has_placeholder(value):
            fail(f"arch-snapshot.lock: marcador sin renderizar en {path}")


lock = load_json_strict(lock_path, "arch-snapshot.lock")
walk_lock(lock)

LOCK_REQUIRED = {
    "schema_version",
    "kind",
    "architecture",
    "arch_snapshot_id",
    "manifest_sha256",
    "checksums_sha256",
    "manifest_role",
    "trust_domain",
    "offline_bundle",
}
LOCK_ALLOWED = LOCK_REQUIRED | {"snapshot_base_url", "anchor_descriptor_path"}
missing = sorted(LOCK_REQUIRED - set(lock))
if missing:
    fail(f"arch-snapshot.lock: faltan campos obligatorios: {', '.join(missing)}")
unknown = sorted(set(lock) - LOCK_ALLOWED)
if unknown:
    fail(f"arch-snapshot.lock: claves no permitidas por el esquema D: {', '.join(unknown)}")

if lock["schema_version"] != "1.0":
    fail(f"arch-snapshot.lock: schema_version debe ser '1.0' (recibido: {lock['schema_version']!r})")
if lock["kind"] != "zankouria.arch-snapshot.lock":
    fail(f"arch-snapshot.lock: kind inesperado: {lock['kind']!r}")
if lock["architecture"] != "x86_64":
    fail(f"arch-snapshot.lock: architecture debe ser 'x86_64' (recibido: {lock['architecture']!r})")
if lock["manifest_role"] != "release-manifest":
    fail(f"arch-snapshot.lock: manifest_role debe ser 'release-manifest' (recibido: {lock['manifest_role']!r})")

snapshot_id = lock["arch_snapshot_id"]
if not isinstance(snapshot_id, str):
    fail("arch-snapshot.lock: arch_snapshot_id debe ser string")
id_match = ID_RE.fullmatch(snapshot_id)
if not id_match:
    fail(f"arch-snapshot.lock: arch_snapshot_id inválido/no inmutable: {snapshot_id!r}")
try:
    id_date = datetime.date.fromisoformat(id_match.group(1))
except ValueError:
    fail(f"arch-snapshot.lock: fecha inválida en arch_snapshot_id: {snapshot_id!r}")
if snapshot_id != expected_id:
    fail(f"arch-snapshot.lock: arch_snapshot_id '{snapshot_id}' no coincide con ZANKOURIA_ARCH_SNAPSHOT_ID '{expected_id}'")

if expected_domain == "upstream-arch":
    fail("ZANKOURIA_TRUST_DOMAIN='upstream-arch' es incompatible con el snapshot Zankouria")
if expected_domain not in ALLOWED_DOMAINS:
    fail(f"ZANKOURIA_TRUST_DOMAIN desconocido: {expected_domain!r}")
trust_domain = lock["trust_domain"]
if not isinstance(trust_domain, str) or not trust_domain:
    fail("arch-snapshot.lock: trust_domain falta o está vacío")
if trust_domain == "upstream-arch":
    fail("arch-snapshot.lock: trust_domain 'upstream-arch' no es válido para el pin Zankouria (solo zankouria-test|zankouria-production)")
if trust_domain not in ALLOWED_DOMAINS:
    fail(f"arch-snapshot.lock: trust_domain desconocido: {trust_domain!r}")
if trust_domain != expected_domain:
    fail(
        f"Dominio de confianza incoherente: ZANKOURIA_TRUST_DOMAIN='{expected_domain}' "
        f"!= lock.trust_domain='{trust_domain}'"
    )


def check_hash_object(name, value):
    if not isinstance(value, dict):
        fail(f"arch-snapshot.lock: {name} debe ser objeto {{algorithm,value}}")
    if set(value) != {"algorithm", "value"}:
        fail(f"arch-snapshot.lock: {name} debe tener exactamente las claves algorithm y value")
    if value.get("algorithm") != "sha256":
        fail(f"arch-snapshot.lock: {name}.algorithm debe ser 'sha256'")
    digest = value.get("value")
    if not isinstance(digest, str) or not HEX64_RE.fullmatch(digest):
        fail(f"arch-snapshot.lock: {name}.value debe ser un SHA-256 hex de 64 caracteres")
    return digest


manifest_sha = check_hash_object("manifest_sha256", lock["manifest_sha256"])
checksums_sha = check_hash_object("checksums_sha256", lock["checksums_sha256"])

offline = lock["offline_bundle"]
if not isinstance(offline, dict) or set(offline) != {"available", "includes_package_files", "bundle_sha256"}:
    fail("arch-snapshot.lock: offline_bundle debe tener exactamente available, includes_package_files y bundle_sha256")
if not isinstance(offline["available"], bool) or not isinstance(offline["includes_package_files"], bool):
    fail("arch-snapshot.lock: offline_bundle.available/includes_package_files deben ser booleanos")
bundle_sha = offline["bundle_sha256"]
if bundle_sha is not None and (not isinstance(bundle_sha, str) or not HEX64_RE.fullmatch(bundle_sha)):
    fail("arch-snapshot.lock: offline_bundle.bundle_sha256 debe ser null o SHA-256 de 64 hex")
if offline["available"] and bundle_sha is None:
    fail("arch-snapshot.lock: offline_bundle.available=true exige bundle_sha256")
if not offline["available"] and offline["includes_package_files"]:
    fail("arch-snapshot.lock: offline_bundle.includes_package_files=true es incoherente con available=false")

anchor = lock.get("anchor_descriptor_path")
if anchor is not None:
    if not isinstance(anchor, str) or anchor != "release/trust/zankouria-production-root.json":
        fail(
            "arch-snapshot.lock: anchor_descriptor_path debe ser "
            "'release/trust/zankouria-production-root.json' (recibido: %r)" % (anchor,)
        )

base_url = lock.get("snapshot_base_url")
if base_url is not None:
    if not isinstance(base_url, str) or not base_url.strip():
        fail("arch-snapshot.lock: snapshot_base_url debe ser string no vacío")

# Contenido real del snapshot frente al lock (el verificador sigue siendo obligatorio).
if not os.path.isdir(snapshot_dir):
    fail(f"El directorio de snapshot no es válido: {snapshot_dir}")
snapshot_real = os.path.realpath(snapshot_dir)
manifest_path = os.path.join(snapshot_real, "ARCH-SNAPSHOT.json")
checksums_path = os.path.join(snapshot_real, "checksums.sha256")
if not os.path.isfile(manifest_path) or os.path.islink(manifest_path):
    fail("El snapshot no contiene ARCH-SNAPSHOT.json regular")
if not os.path.isfile(checksums_path) or os.path.islink(checksums_path):
    fail("El snapshot no contiene checksums.sha256 regular")
if sha256_file(manifest_path) != manifest_sha:
    fail("manifest_sha256 del lock no coincide con ARCH-SNAPSHOT.json del snapshot")
if sha256_file(checksums_path) != checksums_sha:
    fail("checksums_sha256 del lock no coincide con checksums.sha256 del snapshot")

manifest = load_json_strict(manifest_path, "ARCH-SNAPSHOT.json")
if manifest.get("schema_version") != "1.0":
    fail(f"ARCH-SNAPSHOT.json: schema_version inesperado: {manifest.get('schema_version')!r}")
if manifest.get("kind") != "zankouria.arch-snapshot":
    fail(f"ARCH-SNAPSHOT.json: kind inesperado: {manifest.get('kind')!r}")
if manifest.get("architecture") != "x86_64":
    fail(f"ARCH-SNAPSHOT.json: architecture debe ser x86_64")
if manifest.get("arch_snapshot_id") != snapshot_id:
    fail("ARCH-SNAPSHOT.json: arch_snapshot_id no coincide con el lock")
if manifest.get("trust_domain") is not None and manifest.get("trust_domain") != trust_domain:
    fail("ARCH-SNAPSHOT.json: trust_domain incoherente con el lock")
manifest_date = manifest.get("snapshot_date_utc")
if not isinstance(manifest_date, str) or not DATE_RE.fullmatch(manifest_date):
    fail("ARCH-SNAPSHOT.json: snapshot_date_utc inválido")
try:
    parsed_manifest_date = datetime.date.fromisoformat(manifest_date)
except ValueError:
    fail("ARCH-SNAPSHOT.json: snapshot_date_utc no es una fecha válida")
if parsed_manifest_date != id_date:
    fail("ARCH-SNAPSHOT.json: snapshot_date_utc no coincide con la fecha de arch_snapshot_id")
captured_at = manifest.get("captured_at_utc")
if not isinstance(captured_at, str) or not TS_RE.fullmatch(captured_at):
    fail("ARCH-SNAPSHOT.json: captured_at_utc inválido (esperado YYYY-MM-DDTHH:MM:SSZ)")

raw_repos = manifest.get("repositories")
if not isinstance(raw_repos, list) or not raw_repos:
    fail("ARCH-SNAPSHOT.json: repositories debe ser una lista no vacía")
repo_manifest = {}
for entry in raw_repos:
    if not isinstance(entry, dict):
        fail("ARCH-SNAPSHOT.json: cada repositorio debe ser un objeto")
    name = entry.get("name")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", name):
        fail(f"ARCH-SNAPSHOT.json: nombre de repo inválido: {name!r}")
    if name in repo_manifest:
        fail(f"ARCH-SNAPSHOT.json: repositorio duplicado: {name}")
    repo_manifest[name] = entry
for required_repo in ("core", "extra"):
    if required_repo not in repo_manifest:
        fail(f"ARCH-SNAPSHOT.json: falta repositorio requerido '{required_repo}'")

db_checksums = {}
for name, entry in repo_manifest.items():
    db_filename = entry.get("db_filename")
    db_sha = entry.get("db_sha256")
    db_size = entry.get("db_size_bytes")
    if not isinstance(db_filename, str) or not db_filename or "/" in db_filename or db_filename in {".", ".."}:
        fail(f"ARCH-SNAPSHOT.json: db_filename inválido en {name}")
    if not isinstance(db_sha, str) or not HEX64_RE.fullmatch(db_sha):
        fail(f"ARCH-SNAPSHOT.json: db_sha256 inválido en {name}")
    if not isinstance(db_size, int) or isinstance(db_size, bool) or db_size <= 0:
        fail(f"ARCH-SNAPSHOT.json: db_size_bytes inválido en {name}")
    if not isinstance(entry.get("source_url"), str) or not entry["source_url"].strip():
        fail(f"ARCH-SNAPSHOT.json: source_url inválido en {name}")
    if name not in {"core", "extra"}:
        continue
    db_path = os.path.join(snapshot_real, "repos", name, "os", "x86_64", db_filename)
    db_real = os.path.realpath(db_path)
    if not db_real.startswith(snapshot_real + os.sep):
        fail(f"ARCH-SNAPSHOT.json: ruta de DB fuera del snapshot en {name}")
    if not os.path.isfile(db_real) or os.path.islink(db_path):
        fail(f"Snapshot: falta DB regular {name}/{db_filename} en repos/{name}/os/x86_64")
    if os.path.getsize(db_real) != db_size:
        fail(f"Snapshot: tamaño de {name}/{db_filename} no coincide con el manifiesto")
    if sha256_file(db_real) != db_sha:
        fail(f"Snapshot: sha256 de {name}/{db_filename} no coincide con el manifiesto")
    db_checksums[db_filename] = db_sha

# Keyring fijado del snapshot: identidad, archivos extraídos reales y hashes.
raw_keyring = manifest.get("keyring")
if not isinstance(raw_keyring, dict):
    fail("ARCH-SNAPSHOT.json: falta objeto keyring fijado del snapshot")
if raw_keyring.get("package") != "archlinux-keyring":
    fail("ARCH-SNAPSHOT.json: keyring.package debe ser 'archlinux-keyring'")
keyring_version = raw_keyring.get("version")
if not isinstance(keyring_version, str) or not keyring_version.strip():
    fail("ARCH-SNAPSHOT.json: keyring.version debe ser cadena no vacía")
keyring_dir_rel = raw_keyring.get("extracted_directory")
if not isinstance(keyring_dir_rel, str) or not keyring_dir_rel:
    fail("ARCH-SNAPSHOT.json: keyring.extracted_directory falta")
if keyring_dir_rel.startswith("/") or "\\" in keyring_dir_rel:
    fail("ARCH-SNAPSHOT.json: keyring.extracted_directory no es relativa/segura")
keyring_parts = keyring_dir_rel.split("/")
if any(part in ("", ".", "..") for part in keyring_parts) or posixpath.normpath(keyring_dir_rel) != keyring_dir_rel:
    fail("ARCH-SNAPSHOT.json: keyring.extracted_directory insegura/no normalizada")
raw_keyring_files = raw_keyring.get("extracted_files")
if not isinstance(raw_keyring_files, list) or len(raw_keyring_files) != 3:
    fail("ARCH-SNAPSHOT.json: keyring.extracted_files debe listar exactamente 3 archivos")
keyring_expected = {"archlinux.gpg", "archlinux-trusted", "archlinux-revoked"}
keyring_files = {}
for item in raw_keyring_files:
    if not isinstance(item, dict) or set(item) != {"path", "sha256", "size_bytes"}:
        fail("ARCH-SNAPSHOT.json: keyring.extracted_files[] debe tener path/sha256/size_bytes exactos")
    name = item["path"]
    if name not in keyring_expected or name in keyring_files:
        fail(f"ARCH-SNAPSHOT.json: archivo de keyring inesperado/duplicado: {name!r}")
    digest = item["sha256"]
    size = item["size_bytes"]
    if not isinstance(digest, str) or not HEX64_RE.fullmatch(digest):
        fail(f"ARCH-SNAPSHOT.json: keyring {name} sha256 inválido")
    if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
        fail(f"ARCH-SNAPSHOT.json: keyring {name} size_bytes inválido")
    rel = f"{keyring_dir_rel}/{name}"
    full = os.path.join(snapshot_real, rel)
    real = os.path.realpath(full)
    if not real.startswith(snapshot_real + os.sep):
        fail(f"Snapshot: archivo de keyring fuera del snapshot: {rel}")
    if not os.path.isfile(real) or os.path.islink(full):
        fail(f"Snapshot: falta archivo de keyring regular {rel}")
    if os.path.getsize(real) != size:
        fail(f"Snapshot: tamaño de keyring {rel} no coincide con el manifiesto")
    if sha256_file(real) != digest:
        fail(f"Snapshot: sha256 de keyring {rel} no coincide con el manifiesto")
    keyring_files[name] = {"sha256": digest, "size_bytes": size, "rel": rel}
if set(keyring_files) != keyring_expected:
    fail("ARCH-SNAPSHOT.json: keyring.extracted_files incompleto")

# checksums.sha256: sintaxis estricta y entradas mínimas de identidad.
try:
    checksums_text = open(checksums_path, "r", encoding="utf-8").read()
except Exception as exc:
    fail(f"checksums.sha256 ilegible: {exc}")
if checksums_text.startswith("\ufeff"):
    fail("checksums.sha256: BOM UTF-8 no permitido")
checksum_entries = {}
checksum_line_re = re.compile(r"^([0-9a-f]{64}) [ *](.+)$")
for lineno, line in enumerate(checksums_text.splitlines(), 1):
    if not line.strip():
        continue
    match = checksum_line_re.fullmatch(line)
    if not match:
        fail(f"checksums.sha256: línea {lineno} con formato inválido")
    digest, rel = match.groups()
    if rel.startswith("/") or ".." in rel.split("/"):
        fail(f"checksums.sha256: ruta no relativa/segura en línea {lineno}")
    if rel in checksum_entries:
        fail(f"checksums.sha256: entrada duplicada: {rel}")
    checksum_entries[rel] = digest
if checksum_entries.get("ARCH-SNAPSHOT.json") != manifest_sha:
    fail("checksums.sha256 no fija ARCH-SNAPSHOT.json con el hash del lock")
for repo_name in ("core", "extra"):
    entry = repo_manifest[repo_name]
    rel = f"repos/{repo_name}/os/x86_64/{entry['db_filename']}"
    if checksum_entries.get(rel) != entry["db_sha256"]:
        fail(f"checksums.sha256 no fija la DB {rel} con el hash del manifiesto")
for name, info in keyring_files.items():
    if checksum_entries.get(info["rel"]) != info["sha256"]:
        fail(f"checksums.sha256 no fija el archivo de keyring {info['rel']} con su hash")

# Árbol exacto del snapshot: sin symlinks, faltantes ni extras; hashes completos.
def walk_snapshot_tree(root):
    found = set()
    for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        current = os.path.join(dirpath)
        for dirname in dirnames:
            candidate = os.path.join(current, dirname)
            if os.path.islink(candidate) or not os.path.isdir(candidate):
                fail(f"Snapshot: entrada no regular/symlink no permitido: {os.path.relpath(candidate, root)}")
        for filename in filenames:
            candidate = os.path.join(current, filename)
            rel = os.path.relpath(candidate, root).replace(os.sep, "/")
            if os.path.islink(candidate) or not os.path.isfile(candidate):
                fail(f"Snapshot: archivo no regular/symlink no permitido: {rel}")
            found.add(rel)
    return found


actual_tree = walk_snapshot_tree(snapshot_real)
allowed_tree = set(checksum_entries) | {"checksums.sha256", "checksums.sha256.sig"}
required_tree = set(checksum_entries) | {"checksums.sha256"}
missing_tree = sorted(required_tree - actual_tree)
extra_tree = sorted(actual_tree - allowed_tree)
if missing_tree or extra_tree:
    fail(
        "Snapshot: conjunto de archivos no coincide con checksums.sha256: "
        f"faltan={missing_tree} sobran={extra_tree}"
    )
for rel, expected_digest in checksum_entries.items():
    if sha256_file(os.path.join(snapshot_real, rel)) != expected_digest:
        fail(f"Snapshot: checksum no coincide: {rel}")

# pacman.conf estricto (snapshot D/ZK-032).
try:
    raw_conf = open(conf_path, "rb").read()
except OSError as exc:
    fail(f"pacman.conf ilegible ({conf_path}): {exc}")
if raw_conf.startswith(b"\xef\xbb\xbf"):
    fail("pacman.conf: BOM UTF-8 no permitido")
try:
    conf_text = raw_conf.decode("utf-8")
except UnicodeDecodeError as exc:
    fail(f"pacman.conf no es UTF-8 válido: {exc}")

SENSITIVE_OPTIONS = {
    "architecture",
    "siglevel",
    "localfilesiglevel",
    "remotefilesiglevel",
    "gpgdir",
    "dbpath",
    "cachedir",
    "logfile",
    "hookdir",
}
REQUIRED_OPTIONS = {
    "architecture",
    "siglevel",
    "localfilesiglevel",
    "remotefilesiglevel",
    "gpgdir",
    "dbpath",
    "cachedir",
    "logfile",
    "hookdir",
}
DENIED_OPTIONS = {"include", "rootdir", "xfercommand", "cacheserver"}
FORBIDDEN_SIG_TOKENS = {
    "optional",
    "never",
    "trustall",
    "trustedall",
    "packageoptional",
    "packagenever",
    "packagetrustall",
    "databaseneutral",
    "databasenever",
    "databasetrustall",
}
ALLOWED_REPOS = {"core", "extra", "zankouria"}
HOST_PATH_PREFIXES = ("/home/", "/mnt/", "/media/", "/root/", "/Users/")
CONTAINER_READONLY_PREFIXES = ("/arch-snapshot", "/sources", "/out", "/keys")


def split_siglevel(value, context, repo_name=None):
    tokens = [token.lower() for token in value.split()]
    if not tokens:
        fail(f"pacman.conf: SigLevel vacío en {context}")
    if any(token in FORBIDDEN_SIG_TOKENS for token in tokens):
        fail(f"pacman.conf: SigLevel debilitado (Optional/Never/TrustAll) en {context}: {value}")
    token_set = set(tokens)
    if len(token_set) != len(tokens):
        fail(f"pacman.conf: tokens SigLevel duplicados en {context}: {value}")
    if "required" not in token_set and "packagerequired" not in token_set:
        fail(f"pacman.conf: SigLevel debe exigir Required en {context}: {value}")
    allowed_upstream = {"required", "databaseoptional"}
    allowed_zankouria = {"required", "databaserequired"}
    if context == "options":
        if token_set not in (allowed_upstream, allowed_zankouria):
            fail(f"pacman.conf: SigLevel de [options] solo admite Required DatabaseOptional o Required DatabaseRequired: {value}")
    elif repo_name in {"core", "extra"}:
        if token_set != allowed_upstream:
            fail(f"pacman.conf: [{repo_name}] upstream debe usar exactamente "
                 f"'SigLevel = Required DatabaseOptional' (DBs Arch sin .sig upstream): {value}")
    elif repo_name == "zankouria":
        if token_set != allowed_zankouria:
            fail(f"pacman.conf: [zankouria] debe usar exactamente "
                 f"'SigLevel = Required DatabaseRequired': {value}")
    return token_set


def validate_isolated_path(label, value):
    if any(ch.isspace() for ch in value) or any(ord(ch) < 32 for ch in value):
        fail(f"pacman.conf: {label} contiene espacios/control: {value!r}")
    if not value.startswith("/"):
        fail(f"pacman.conf: {label} debe ser ruta absoluta: {value!r}")
    if ".." in value.split("/"):
        fail(f"pacman.conf: {label} no puede contener '..': {value!r}")
    normalized = posixpath.normpath(value)
    if normalized != value.rstrip("/") and normalized != value:
        fail(f"pacman.conf: {label} no está normalizado: {value!r}")
    if has_placeholder(value):
        fail(f"pacman.conf: {label} contiene marcador sin renderizar: {value!r}")
    if any(value == prefix.rstrip("/") or value.startswith(prefix) for prefix in HOST_PATH_PREFIXES):
        fail(f"pacman.conf: {label} apunta a ruta de host no aislada: {value!r}")
    if any(value == p or value.startswith(p + "/") for p in CONTAINER_READONLY_PREFIXES):
        fail(f"pacman.conf: {label} debe ser escribible y aislado, no bajo montaje de solo lectura: {value!r}")
    if value == "/":
        fail(f"pacman.conf: {label} no puede ser '/'")


sections = {}
current = None
section_order = []
for lineno, raw_line in enumerate(conf_text.splitlines(), 1):
    line = raw_line.strip()
    if not line or line.startswith("#"):
        continue
    code = re.split(r"\s+#", line, maxsplit=1)[0].strip()
    if not code:
        continue
    if has_placeholder(code):
        fail(f"pacman.conf: marcador sin renderizar en línea {lineno}")
    if code.startswith("[") and code.endswith("]"):
        name = code[1:-1].strip()
        if not name:
            fail(f"pacman.conf: sección vacía en línea {lineno}")
        if name in sections:
            fail(f"pacman.conf: sección duplicada [{name}]")
        if name not in {"options"} | ALLOWED_REPOS:
            fail(f"pacman.conf: sección no permitida [{name}] (solo options, core, extra y zankouria)")
        sections[name] = []
        section_order.append(name)
        current = name
        continue
    if current is None:
        fail(f"pacman.conf: directiva fuera de sección en línea {lineno}")
    if "=" in code:
        key, value = code.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            fail(f"pacman.conf: clave vacía en línea {lineno}")
        if not value:
            fail(f"pacman.conf: valor vacío para {key} en línea {lineno}")
        sections[current].append((key, value))
    else:
        if current != "options":
            fail(f"pacman.conf: directiva sin '=' fuera de [options] en línea {lineno}: {code}")
        sections[current].append((code, ""))

if "options" not in sections:
    fail("pacman.conf: falta sección [options]")
for repo in ("core", "extra"):
    if repo not in sections:
        fail(f"pacman.conf: falta sección obligatoria [{repo}]")

options = {}
for key, value in sections["options"]:
    key_lower = key.lower()
    if key_lower in DENIED_OPTIONS:
        fail(f"pacman.conf: directiva no permitida en [options]: {key}")
    if key_lower in SENSITIVE_OPTIONS:
        if key_lower in options:
            fail(f"pacman.conf: directiva duplicada en [options]: {key}")
        options[key_lower] = value
missing_options = sorted(REQUIRED_OPTIONS - set(options))
if missing_options:
    fail(f"pacman.conf: faltan opciones obligatorias: {', '.join(missing_options)}")

if options["architecture"] != "x86_64":
    fail(f"pacman.conf: Architecture debe ser x86_64 (recibido: {options['architecture']!r})")
if [token.lower() for token in options["localfilesiglevel"].split()] != ["required"]:
    fail(f"pacman.conf: LocalFileSigLevel debe ser Required (recibido: {options['localfilesiglevel']!r})")
if [token.lower() for token in options["remotefilesiglevel"].split()] != ["required"]:
    fail(f"pacman.conf: RemoteFileSigLevel debe ser Required (recibido: {options['remotefilesiglevel']!r})")
split_siglevel(options["siglevel"], "options")

for key_lower in ("gpgdir", "dbpath", "cachedir", "logfile", "hookdir"):
    validate_isolated_path(key_lower, options[key_lower])

server_template_re = re.compile(r"^file:///arch-snapshot/repos/\$(repo)/os/\$arch$")
for repo_name, entries in sections.items():
    if repo_name == "options":
        continue
    repo_keys = {}
    for key, value in entries:
        key_lower = key.lower()
        if key_lower in DENIED_OPTIONS:
            fail(f"pacman.conf: directiva no permitida en [{repo_name}]: {key}")
        if key_lower not in {"server", "siglevel"}:
            fail(f"pacman.conf: clave no permitida en [{repo_name}]: {key}")
        if key_lower in repo_keys:
            fail(f"pacman.conf: directiva duplicada en [{repo_name}]: {key}")
        repo_keys[key_lower] = value
    if "siglevel" not in repo_keys:
        fail(f"pacman.conf: falta SigLevel explícito en [{repo_name}]")
    if "server" not in repo_keys:
        fail(f"pacman.conf: falta Server explícito en [{repo_name}]")
    split_siglevel(repo_keys["siglevel"], f"repo [{repo_name}]", repo_name)
    server = repo_keys["server"]
    if has_placeholder(server):
        fail(f"pacman.conf: Server con marcador sin renderizar en [{repo_name}]")
    expected_template = f"file:///arch-snapshot/repos/$repo/os/$arch"
    expected_literal = f"file:///arch-snapshot/repos/{repo_name}/os/x86_64"
    if server not in {expected_template, expected_literal}:
        fail(
            f"pacman.conf: Server no autorizado en [{repo_name}]: {server!r}; "
            f"se exige {expected_template} (snapshot local montado en /arch-snapshot)"
        )
    repo_dir = os.path.join(snapshot_real, "repos", repo_name, "os", "x86_64")
    if not os.path.isdir(repo_dir) or os.path.islink(repo_dir):
        fail(f"Snapshot: falta directorio de repo visible para arch-nspawn: {repo_name}/os/x86_64")
    if repo_name in {"core", "extra"}:
        db_name = repo_manifest[repo_name]["db_filename"]
        if not os.path.isfile(os.path.join(repo_dir, db_name)):
            fail(f"Snapshot: falta DB {db_name} en repos/{repo_name}/os/x86_64")
    else:
        db_name = f"{repo_name}.db"
        if not os.path.isfile(os.path.join(repo_dir, db_name)):
            fail(f"Snapshot: falta DB {db_name} para el repositorio [{repo_name}]")

print(
    f"OK arch-snapshot.lock/pacman.conf (esquema cerrado + contenido D): "
    f"arch_snapshot_id={snapshot_id} trust_domain={trust_domain} mode={mode} "
    f"manifest_sha256={manifest_sha} checksums_sha256={checksums_sha} "
    "verificador verify-arch-snapshot obligatorio"
)
PY

        SNAPSHOT_LOCK_SHA256="$(sha256sum "$SNAPSHOT_LOCK" | awk '{print $1}')"
        SNAPSHOT_MANIFEST_SHA256="$(sha256sum "$SNAPSHOT_DIR/ARCH-SNAPSHOT.json" | awk '{print $1}')"
        SNAPSHOT_CHECKSUMS_SHA256="$(sha256sum "$SNAPSHOT_DIR/checksums.sha256" | awk '{print $1}')"
        SNAPSHOT_CONF_SHA256="$(sha256sum "$SNAPSHOT_CONF" | awk '{print $1}')"
        SNAPSHOT_LABEL="$SNAPSHOT_ID"
        if ! kr_eval="$(python3 - "$SNAPSHOT_DIR/ARCH-SNAPSHOT.json" <<'PY'
import json
import shlex
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    manifest = json.load(handle)
keyring = manifest["keyring"]
files = {item["path"]: item["sha256"] for item in keyring["extracted_files"]}
print(f"SNAPSHOT_KEYRING_VERSION={shlex.quote(keyring['version'])}")
print(f"SNAPSHOT_KEYRING_REL_DIR={shlex.quote(keyring['extracted_directory'])}")
print(f"SNAPSHOT_KEYRING_GPG_SHA256={shlex.quote(files['archlinux.gpg'])}")
print(f"SNAPSHOT_KEYRING_TRUSTED_SHA256={shlex.quote(files['archlinux-trusted'])}")
print(f"SNAPSHOT_KEYRING_REVOKED_SHA256={shlex.quote(files['archlinux-revoked'])}")
PY
)"; then
            die "No se pudo extraer la identidad del keyring fijado del snapshot"
        fi
        eval "$kr_eval"
        ;;
esac

if [ -n "$SOURCE_CACHE" ]; then
    [ "$MODE" = "snapshot-experimental" ] || \
        die "ZANKOURIA_SOURCE_CACHE solo se admite en snapshot-experimental"
    [ -d "$SOURCE_CACHE" ] && [ ! -L "$SOURCE_CACHE" ] || \
        die "ZANKOURIA_SOURCE_CACHE debe ser un directorio regular no symlink: $SOURCE_CACHE"
    SOURCE_CACHE="$(cd "$SOURCE_CACHE" && pwd -P)"
    check_posix_fs "$SOURCE_CACHE" "La caché de fuentes upstream"
    mapfile -t source_cache_files < <(find "$SOURCE_CACHE" -mindepth 1 -maxdepth 1 | sort)
    [ "${#source_cache_files[@]}" -gt 0 ] || \
        die "ZANKOURIA_SOURCE_CACHE está vacío: $SOURCE_CACHE"
    for source_cache_file in "${source_cache_files[@]}"; do
        rel="${source_cache_file#"$SOURCE_CACHE"/}"
        [ -f "$source_cache_file" ] && [ ! -L "$source_cache_file" ] && [ -s "$source_cache_file" ] || \
            die "Entrada inválida en ZANKOURIA_SOURCE_CACHE (solo archivos regulares no vacíos): $rel"
        [[ "$rel" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || \
            die "Nombre de fuente no permitido en ZANKOURIA_SOURCE_CACHE: $rel"
    done
fi

# Fail-closed: sin verificador y pin versionado no se admite snapshot experimental.
VERIFY_BIN=""
VERIFIER_PIN="$ROOT/config/verify-arch-snapshot.sha256"
if [ "$MODE" = "snapshot-experimental" ]; then
    if [ -n "${ZANKOURIA_VERIFIER_PATH:-}" ]; then
        VERIFY_BIN="$ZANKOURIA_VERIFIER_PATH"
    elif [ -f "$ROOT/tools/zk032/verify-arch-snapshot" ]; then
        VERIFY_BIN="$ROOT/tools/zk032/verify-arch-snapshot"
    else
        VERIFY_BIN="$(command -v verify-arch-snapshot 2>/dev/null || true)"
    fi
    [ -n "$VERIFY_BIN" ] || \
        die "El modo $MODE falla cerrado: falta el verificador 'verify-arch-snapshot' (tools/zk032/verify-arch-snapshot o ZANKOURIA_VERIFIER_PATH)"
    [ -f "$VERIFY_BIN" ] && [ ! -L "$VERIFY_BIN" ] && [ ! -d "$VERIFY_BIN" ] || \
        die "El verificador no es un archivo regular (no symlink): $VERIFY_BIN"
    [ -x "$VERIFY_BIN" ] || die "El verificador no es ejecutable: $VERIFY_BIN"
    VERIFY_BIN="$(cd "$(dirname "$VERIFY_BIN")" && pwd -P)/$(basename "$VERIFY_BIN")"
    VERIFIER_SHA256="$(sha256sum "$VERIFY_BIN" | awk '{print $1}')"
    [ -f "$VERIFIER_PIN" ] && [ ! -L "$VERIFIER_PIN" ] || \
        die "Falta pin versionado del verificador: $VERIFIER_PIN (fallo cerrado)"
    if ! VERIFIER_PIN_VALUE="$(python3 - "$VERIFIER_PIN" <<'PY'
import re
import sys

path = sys.argv[1]
try:
    raw = open(path, "rb").read()
except OSError as exc:
    raise SystemExit(f"STOP: pin del verificador ilegible: {exc}")
if raw.startswith(b"\xef\xbb\xbf"):
    raise SystemExit("STOP: pin del verificador: BOM UTF-8 no permitido")
try:
    text = raw.decode("utf-8")
except UnicodeDecodeError as exc:
    raise SystemExit(f"STOP: pin del verificador no es UTF-8 válido: {exc}")
if text.endswith("\n"):
    text = text[:-1]
if not text or text.strip() != text or not re.fullmatch(r"[0-9a-f]{64}", text):
    raise SystemExit(
        "STOP: pin del verificador vacío, placeholder o con formato inválido "
        "(se espera una línea con SHA-256 hex de 64 caracteres)"
    )
print(text)
PY
)"; then
        die "Pin versionado del verificador inválido: $VERIFIER_PIN (fallo cerrado)"
    fi
    if [ "$VERIFIER_PIN_VALUE" != "$VERIFIER_SHA256" ]; then
        die "El SHA-256 del verificador ($VERIFIER_SHA256) no coincide con el pin versionado ($VERIFIER_PIN_VALUE): $VERIFY_BIN"
    fi
    VERIFIER_PIN_FILE_SHA256="$(sha256sum "$VERIFIER_PIN" | awk '{print $1}')"
fi

command -v docker >/dev/null 2>&1 || die "Docker no está instalado"
docker info >/dev/null 2>&1 || die "Docker no está disponible para el usuario actual"

# La imagen builder se selecciona antes de crear el build y nunca por fallback
# silencioso a archlinux:latest. En snapshot-experimental se exige el lock y se
# verifica la imagen real (ID/config/layers/plataforma/toolchain); el modo
# rolling solo puede elegirse explícitamente.
IMAGE_VERIFY_OUT=""
BUILDER_IMAGE_REF=""
BUILDER_IMAGE_DIGEST=""
BUILDER_IMAGE_LOCK_SHA256=""
if [ "$MODE" = "rolling-experimental" ]; then
    IMAGE="${ZANKOURIA_BUILDER_IMAGE:-archlinux:latest}"
    # Precondición: no se permite pull implícito de la imagen rolling explícita.
    docker image inspect "$IMAGE" >/dev/null 2>&1 || \
        die "La imagen builder no está presente localmente: $IMAGE (rolling-experimental explícito; se rechaza pull implícito; cárgala antes del build)"
    BUILDER_IMAGE_REF="$IMAGE"
    BUILDER_IMAGE_DIGEST="$(docker image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' "$IMAGE" 2>/dev/null | head -n1 || true)"
else
    [ -f "$LOCKED_IMAGE_LOCK" ] && [ ! -L "$LOCKED_IMAGE_LOCK" ] || \
        die "Falta el lock versionado de la imagen builder (archivo regular no symlink): $LOCKED_IMAGE_LOCK"
    [ -f "$LOCKED_IMAGE_VERIFIER" ] && [ ! -L "$LOCKED_IMAGE_VERIFIER" ] || \
        die "Falta el verificador de la imagen builder (archivo regular no symlink): $LOCKED_IMAGE_VERIFIER"
    BUILDER_IMAGE_LOCK_SHA256="$(sha256sum "$LOCKED_IMAGE_LOCK" | awk '{print $1}')"
    locked_verify_args=(--locked-local-image)
    if [ -n "${ZANKOURIA_BUILDER_IMAGE:-}" ]; then
        locked_verify_args+=(--image-ref "$ZANKOURIA_BUILDER_IMAGE")
    fi
    if [ -n "${ZANKOURIA_BUILDER_OCI_ARCHIVE:-}" ]; then
        locked_verify_args+=(--oci-archive "$ZANKOURIA_BUILDER_OCI_ARCHIVE")
    fi
    if ! IMAGE_VERIFY_OUT="$(python3 "$LOCKED_IMAGE_VERIFIER" "${locked_verify_args[@]}" 2>&1)"; then
        printf '%s\n' "$IMAGE_VERIFY_OUT" >&2
        die "La imagen builder fijada por el lock no supera la verificación; se rechaza el build (sin fallback silencioso a rolling/archlinux:latest)"
    fi
    if ! locked_meta="$(python3 - "$LOCKED_IMAGE_LOCK" <<'PY'
import json
import shlex
import sys

try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        lock = json.load(handle)
    tag = lock["image"]["tag"]
    image_id = lock["build_result"]["image_id"]
except Exception as exc:
    print(f"STOP: lock de imagen builder ilegible/incoherente: {exc}", file=sys.stderr)
    raise SystemExit(1)
print(f"IMAGE_LOCK_TAG={shlex.quote(tag)}")
print(f"IMAGE_LOCK_ID={shlex.quote(image_id)}")
PY
)"; then
        die "No se pudo leer la identidad de la imagen fijada desde $LOCKED_IMAGE_LOCK"
    fi
    eval "$locked_meta"
    # Se ejecuta el contenedor por image_id inmutable, no solo por tag.
    IMAGE="$IMAGE_LOCK_ID"
    BUILDER_IMAGE_REF="$IMAGE_LOCK_TAG"
    BUILDER_IMAGE_DIGEST="$IMAGE_LOCK_ID"
fi
BUILD_CONTEXT="${ZANKOURIA_BUILD_CONTEXT:-local}"
if [ -n "${CI:-}" ] && [ "$BUILD_CONTEXT" = "local" ]; then
    BUILD_CONTEXT="ci"
fi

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
if [ "$MODE" = "rolling-experimental" ]; then
    MODE_LABEL="NON-REPRODUCIBLE-experimental-rolling"
fi
BUILD_ID="${ZANKOURIA_BUILD_ID:-$STAMP}-${MODE_LABEL}"
[[ "$BUILD_ID" =~ ^[A-Za-z0-9._-]+$ ]] || die "ZANKOURIA_BUILD_ID contiene caracteres no permitidos"
BUILD_PATH="$OUT/builds/$BUILD_ID"
[ ! -e "$BUILD_PATH" ] || die "El directorio de build ya existe: $BUILD_PATH"

mkdir -p "$BUILD_PATH/logs" "$OUT"
if [ -n "$IMAGE_VERIFY_OUT" ]; then
    printf '%s\n' "$IMAGE_VERIFY_OUT" > "$BUILD_PATH/logs/builder-image-verification.log"
fi
VOLUME="zk020-${BUILD_ID//[^A-Za-z0-9_.-]/-}-$$"
CONTAINER_NAME="zk020-${BUILD_ID//[^A-Za-z0-9_.-]/-}-$$"
cleanup_runtime() {
    docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true
    docker volume rm -f "$VOLUME" >/dev/null 2>&1 || true
}
mark_failed() {
    local rc="$1" reason="${2:-}"
    {
        echo "status=failed"
        echo "return_code=$rc"
        echo "build_id=$BUILD_ID"
        echo "mode=$MODE"
        if [ -n "$reason" ]; then
            echo "reason=$reason"
        fi
    } > "$BUILD_PATH/FAILED" 2>/dev/null || true
}
trap cleanup_runtime EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

# Staging exacto de inputs declarados: solo lo inventariado llega al contenedor.
# git archive usa el árbol rastreado del commit fijado y excluye archivos
# ignorados/no versionados (p. ej. __pycache__) que no forman parte de la fuente.
INPUTS_DIR="$BUILD_PATH/inputs"
mkdir -p "$INPUTS_DIR/sources/zankouria-packages" \
    "$INPUTS_DIR/sources/zankouria-branding" "$INPUTS_DIR/config"
git -C "$PKGS" archive --format=tar HEAD | \
    tar -xf - -C "$INPUTS_DIR/sources/zankouria-packages"
git -C "$BRANDING" archive --format=tar HEAD | \
    tar -xf - -C "$INPUTS_DIR/sources/zankouria-branding"
if [ -n "$SOURCE_CACHE" ]; then
    mkdir -p "$INPUTS_DIR/sources/upstream-cache"
    for source_cache_file in "${source_cache_files[@]}"; do
        install -m 0644 -- "$source_cache_file" \
            "$INPUTS_DIR/sources/upstream-cache/$(basename "$source_cache_file")"
    done
fi
install -m 0644 "$ROOT/dependencies.lock" "$INPUTS_DIR/config/dependencies.lock"
if [ -f "$DEV_KEY" ]; then
    keyring_pkg_dir="$INPUTS_DIR/sources/zankouria-packages/packages/keyring/zankouria-keyring"
    if [ -e "$keyring_pkg_dir/zankouria-dev.gpg" ] && \
       ! cmp -s "$DEV_KEY" "$keyring_pkg_dir/zankouria-dev.gpg"; then
        die "El checkout ya contiene zankouria-dev.gpg distinto de ZANKOURIA_DEV_KEY_FILE"
    fi
    mkdir -p "$keyring_pkg_dir"
    install -m 0644 "$DEV_KEY" "$keyring_pkg_dir/zankouria-dev.gpg"
fi
if [ "$MODE" = "snapshot-experimental" ]; then
    install -m 0644 "$SNAPSHOT_LOCK" "$INPUTS_DIR/config/arch-snapshot.lock"
    install -m 0644 "$SNAPSHOT_CONF" "$INPUTS_DIR/config/pacman.conf"
    mkdir -p "$INPUTS_DIR/verifier"
    install -m 0755 "$VERIFY_BIN" "$INPUTS_DIR/verifier/verify-arch-snapshot"
    install -m 0644 "$VERIFIER_PIN" "$INPUTS_DIR/config/verify-arch-snapshot.sha256"
fi
BUILDER_SCRIPTS_JSON="$(python3 - "$ROOT" <<'PY'
import hashlib
import json
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
names = [
    "scripts/build-packages.sh",
    "scripts/build-packages-inner.sh",
    "scripts/build-inputs.py",
    "scripts/check-effective-pacman.py",
    "scripts/fetch-dependencies.sh",
]
result = {}
for rel in names:
    path = root / rel
    if not path.is_file():
        raise SystemExit(f"STOP: falta script del builder: {rel}")
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    result[rel] = digest.hexdigest()
print(json.dumps(result, sort_keys=True, separators=(",", ":")))
PY
)"
if [ "$MODE" = "snapshot-experimental" ]; then
    env \
        ZK_BI_MODE="$MODE" \
        ZK_BI_DEPS_LOCK_SHA="$LOCK_SHA" \
        ZK_BI_PACKAGES_COMMIT="$LOCK_PACKAGES_SHA" \
        ZK_BI_BRANDING_COMMIT="$LOCK_BRANDING_SHA" \
        ZK_BI_BUILDER_IMAGE_REF="$BUILDER_IMAGE_REF" \
        ZK_BI_BUILDER_IMAGE_DIGEST="${BUILDER_IMAGE_DIGEST:-}" \
        ZK_BI_BUILDER_SCRIPTS="$BUILDER_SCRIPTS_JSON" \
        ZK_BI_SNAPSHOT_ID="$SNAPSHOT_ID" \
        ZK_BI_SNAPSHOT_LOCK_SHA256="$SNAPSHOT_LOCK_SHA256" \
        ZK_BI_SNAPSHOT_MANIFEST_SHA256="$SNAPSHOT_MANIFEST_SHA256" \
        ZK_BI_SNAPSHOT_CHECKSUMS_SHA256="$SNAPSHOT_CHECKSUMS_SHA256" \
        ZK_BI_SNAPSHOT_PACMAN_CONF_SHA256="$SNAPSHOT_CONF_SHA256" \
        ZK_BI_SNAPSHOT_KEYRING_VERSION="$SNAPSHOT_KEYRING_VERSION" \
        ZK_BI_SNAPSHOT_KEYRING_DIRECTORY="$SNAPSHOT_KEYRING_REL_DIR" \
        ZK_BI_SNAPSHOT_KEYRING_GPG_SHA256="$SNAPSHOT_KEYRING_GPG_SHA256" \
        ZK_BI_SNAPSHOT_KEYRING_TRUSTED_SHA256="$SNAPSHOT_KEYRING_TRUSTED_SHA256" \
        ZK_BI_SNAPSHOT_KEYRING_REVOKED_SHA256="$SNAPSHOT_KEYRING_REVOKED_SHA256" \
        ZK_BI_VERIFIER_SHA256="$VERIFIER_SHA256" \
        ZK_BI_VERIFIER_PIN_VALUE="$VERIFIER_PIN_VALUE" \
        ZK_BI_VERIFIER_PIN_FILE_SHA256="$VERIFIER_PIN_FILE_SHA256" \
        python3 "$ROOT/scripts/build-inputs.py" create \
            --inputs "$INPUTS_DIR" --output "$BUILD_PATH/build-inputs.host.json" >/dev/null
else
    env \
        ZK_BI_MODE="$MODE" \
        ZK_BI_DEPS_LOCK_SHA="$LOCK_SHA" \
        ZK_BI_PACKAGES_COMMIT="$LOCK_PACKAGES_SHA" \
        ZK_BI_BRANDING_COMMIT="$LOCK_BRANDING_SHA" \
        ZK_BI_BUILDER_IMAGE_REF="$BUILDER_IMAGE_REF" \
        ZK_BI_BUILDER_IMAGE_DIGEST="${BUILDER_IMAGE_DIGEST:-}" \
        ZK_BI_BUILDER_SCRIPTS="$BUILDER_SCRIPTS_JSON" \
        python3 "$ROOT/scripts/build-inputs.py" create \
            --inputs "$INPUTS_DIR" --output "$BUILD_PATH/build-inputs.host.json" >/dev/null
fi
HOST_INPUTS_MANIFEST="$BUILD_PATH/build-inputs.host.json"
HOST_INPUTS_SHA256="$(sha256sum "$HOST_INPUTS_MANIFEST" | awk '{print $1}')"
chmod 0755 "$BUILD_PATH"
chmod -R go-w "$INPUTS_DIR"
python3 "$ROOT/scripts/build-inputs.py" verify \
    --inputs "$INPUTS_DIR" \
    --manifest "$HOST_INPUTS_MANIFEST" \
    --expected-sha256 "$HOST_INPUTS_SHA256" >/dev/null

if [ "$MODE" = "snapshot-experimental" ]; then
    VERIFIER_REPORT="$BUILD_PATH/arch-snapshot-verification.json"
    if [ -e "$VERIFIER_REPORT" ] || [ -L "$VERIFIER_REPORT" ]; then
        die "El reporte del verificador ya existe y no se reutiliza: $VERIFIER_REPORT"
    fi
    set +e
    "$VERIFY_BIN" \
        --snapshot-dir "$SNAPSHOT_DIR" \
        --snapshot-id "$SNAPSHOT_ID" \
        --lock "$SNAPSHOT_LOCK" \
        --trust-domain "$TRUST_DOMAIN" \
        --allow-pending-zk-030 \
        --report "$VERIFIER_REPORT" 2>&1 | tee "$BUILD_PATH/logs/verifier.log"
    vrc=${PIPESTATUS[0]}
    set -e
    if [ "$vrc" -ne 0 ]; then
        mark_failed "$vrc" "snapshot-verifier-failed"
        die "verify-arch-snapshot falló (rc=$vrc) para $SNAPSHOT_ID; el modo $MODE no continúa sin verificación"
    fi
    if [ ! -s "$VERIFIER_REPORT" ] || [ -L "$VERIFIER_REPORT" ]; then
        mark_failed 1 "snapshot-verifier-report-missing"
        die "verify-arch-snapshot terminó 0 pero no generó el reporte regular $VERIFIER_REPORT"
    fi
    if ! verifier_meta="$(VERIFIER_MAX_AGE="${ZANKOURIA_VERIFIER_MAX_AGE_SECONDS:-300}" python3 - \
        "$VERIFIER_REPORT" "$SNAPSHOT_ID" "$SNAPSHOT_LOCK_SHA256" \
        "$VERIFIER_SHA256" "$VERIFIER_PIN_VALUE" <<'PY'
import datetime
import hashlib
import json
import re
import shlex
import sys

report_path, expected_snapshot_id, expected_lock_sha, verifier_file_sha, pin_value = sys.argv[1:6]
max_age_raw = __import__("os").environ.get("VERIFIER_MAX_AGE", "300")
if not re.fullmatch(r"[0-9]+", max_age_raw or ""):
    raise SystemExit("STOP: ZANKOURIA_VERIFIER_MAX_AGE_SECONDS debe ser entero >= 0")
max_age = int(max_age_raw)
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
RFC3339Z_RE = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?Z$"
)


def fail(message):
    raise SystemExit(f"STOP: reporte verify-arch-snapshot: {message}")


class DuplicateKeyError(Exception):
    pass


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKeyError(key)
        result[key] = value
    return result


def reject_constant(token):
    raise ValueError(f"constante JSON no permitida: {token}")


def reject_float(token):
    raise ValueError(f"número no entero no permitido: {token}")


raw = open(report_path, "rb").read()
if raw.startswith(b"\xef\xbb\xbf"):
    fail("BOM UTF-8 no permitido")
try:
    text = raw.decode("utf-8")
except UnicodeDecodeError as exc:
    fail(f"UTF-8 inválido: {exc}")
try:
    report = json.loads(
        text,
        object_pairs_hook=no_duplicates,
        parse_constant=reject_constant,
        parse_float=reject_float,
    )
except DuplicateKeyError as exc:
    fail(f"clave duplicada: {exc}")
except Exception as exc:
    fail(f"JSON inválido: {exc}")
if not isinstance(report, dict):
    fail("debe ser un objeto JSON")

TOP_KEYS = {
    "schema_version",
    "result",
    "scope",
    "trust_domain",
    "snapshot_id",
    "lock_sha256",
    "generated_at",
    "verification",
    "release_ready",
    "blockers",
}
if set(report) != TOP_KEYS:
    missing = sorted(TOP_KEYS - set(report))
    extra = sorted(set(report) - TOP_KEYS)
    fail(f"claves de nivel superior inválidas (faltan={missing}, extra={extra})")
if type(report["schema_version"]) is not int or report["schema_version"] != 1:
    fail("schema_version debe ser entero 1")
if report["result"] != "pass":
    fail(f"result debe ser 'pass' (recibido: {report['result']!r})")
if report["scope"] != "experimental":
    fail(f"scope debe ser 'experimental' (recibido: {report['scope']!r})")
if report["trust_domain"] != "upstream-arch":
    fail(f"trust_domain debe ser 'upstream-arch' (recibido: {report['trust_domain']!r})")
if report["snapshot_id"] != expected_snapshot_id:
    fail("snapshot_id no coincide con el snapshot actual")
if not isinstance(report["lock_sha256"], str) or not HEX64_RE.fullmatch(report["lock_sha256"]):
    fail("lock_sha256 debe ser SHA-256 hex de 64 caracteres")
if report["lock_sha256"] != expected_lock_sha:
    fail("lock_sha256 no coincide con arch-snapshot.lock actual")

verification = report["verification"]
if not isinstance(verification, dict) or set(verification) != {"performed", "verifier", "checks"}:
    fail("verification debe tener exactamente performed/verifier/checks")
if verification["performed"] is not True:
    fail("verification.performed debe ser true booleano")
verifier = verification["verifier"]
if not isinstance(verifier, dict) or set(verifier) != {"name", "version", "sha256"}:
    fail("verification.verifier debe tener exactamente name/version/sha256")
if verifier["name"] != "verify-arch-snapshot":
    fail(f"verifier.name debe ser 'verify-arch-snapshot' (recibido: {verifier['name']!r})")
if not isinstance(verifier["version"], str) or not verifier["version"].strip():
    fail("verifier.version debe ser cadena no vacía")
if any(ord(ch) < 32 for ch in verifier["version"]):
    fail("verifier.version contiene caracteres de control")
if not isinstance(verifier["sha256"], str) or not HEX64_RE.fullmatch(verifier["sha256"]):
    fail("verifier.sha256 debe ser SHA-256 hex de 64 caracteres")
if verifier["sha256"] != verifier_file_sha:
    fail("verifier.sha256 no coincide con el SHA-256 calculado del ejecutable del verificador")
if verifier["sha256"] != pin_value:
    fail("verifier.sha256 no coincide con el pin versionado del verificador")
checks = verification["checks"]
check_keys = {"lock_schema", "file_hashes", "package_signatures", "database_integrity"}
if not isinstance(checks, dict) or set(checks) != check_keys:
    fail(f"verification.checks debe tener exactamente {sorted(check_keys)}")
for check_name in sorted(check_keys):
    if checks[check_name] is not True:
        fail(f"verification.checks.{check_name} debe ser true booleano")
if report["release_ready"] is not False:
    fail("release_ready debe ser false booleano; release_ready=true se rechaza")
blockers = report["blockers"]
if not isinstance(blockers, list) or not all(isinstance(item, str) and item for item in blockers):
    fail("blockers debe ser lista de cadenas no vacías")
if len(set(blockers)) != len(blockers):
    fail("blockers contiene duplicados")
for required_blocker in ("ZK-030", "ZK-007"):
    if required_blocker not in blockers:
        fail(f"blockers debe contener {required_blocker}")
generated_at = report["generated_at"]
if not isinstance(generated_at, str) or not RFC3339Z_RE.fullmatch(generated_at):
    fail("generated_at debe ser RFC3339 UTC con sufijo Z")
try:
    generated_dt = datetime.datetime.fromisoformat(
        generated_at[:-1] + "+00:00"
    )
except ValueError as exc:
    fail(f"generated_at inválido: {exc}")
now = datetime.datetime.now(datetime.timezone.utc)
if generated_dt > now:
    fail("generated_at está en el futuro; no se acepta informe futuro")
age = now - generated_dt
if age > datetime.timedelta(seconds=max_age):
    fail(
        f"generated_at antiguo ({int(age.total_seconds())} s > ventana máxima {max_age} s); "
        "no se reutiliza reportes viejos"
    )

print(f"VERIFIER_VERSION={shlex.quote(verifier['version'])}")
print(f"VERIFIER_REPORT_SHA256={shlex.quote(hashlib.sha256(raw).hexdigest())}")
print(f"VERIFIER_GENERATED_AT={shlex.quote(generated_at)}")
print(f"VERIFIER_BLOCKERS_JSON={shlex.quote(json.dumps(blockers, ensure_ascii=False, separators=(',', ':')))}")
print(f"VERIFIER_CHECKS_JSON={shlex.quote(json.dumps(checks, sort_keys=True, separators=(',', ':')))}")
PY
)"; then
        mark_failed 1 "snapshot-verifier-report-invalid"
        die "reporte de verify-arch-snapshot no cumple el contrato experimental v1: $VERIFIER_REPORT"
    fi
    eval "$verifier_meta"
    VERIFIED_AT_UTC="$VERIFIER_GENERATED_AT"
    SNAPSHOT_VERIFICATION_STATUS="experimental-pass"
fi

docker volume create "$VOLUME" >/dev/null

SNAPSHOT_CONF_IN_VALUE="/arch-pacman.conf"
SNAPSHOT_LOCK_IN_VALUE=""
if [ "$MODE" = "rolling-experimental" ]; then
    SNAPSHOT_CONF_IN_VALUE="rolling"
else
    SNAPSHOT_LOCK_IN_VALUE="/arch-snapshot.lock"
fi

# Contención del modo privilegiado: sin modo privilegiado ni dispositivos del host.
# Allowlist explícita de capacidades necesarias para mkarchroot/arch-nspawn/
# systemd-nspawn/btrfs; seccomp por defecto y no-new-privileges en el contenedor.
docker_args=(
    run --rm --name "$CONTAINER_NAME"
    --cap-drop=ALL
    --cap-add=CHOWN
    --cap-add=DAC_OVERRIDE
    --cap-add=FSETID
    --cap-add=FOWNER
    --cap-add=KILL
    --cap-add=SETGID
    --cap-add=SETUID
    --cap-add=SETPCAP
    --cap-add=SYS_CHROOT
    --cap-add=SYS_ADMIN
    --cap-add=MKNOD
    --cap-add=SETFCAP
    --security-opt=no-new-privileges=true
    --cgroupns=private
)
if [ "$MODE" = "rolling-experimental" ]; then
    docker_args+=(--network host)
else
    docker_args+=(--network none)
fi
docker_args+=(
    -v "$BUILD_PATH:/out"
    -v "$INPUTS_DIR:/out/inputs:ro"
    -v "$INPUTS_DIR:/inputs:ro"
    -v "$HOST_INPUTS_MANIFEST:/build-inputs.host.json:ro"
    -v "$HOST_INPUTS_MANIFEST:/out/build-inputs.host.json:ro"
    -v "$VOLUME:/var/tmp/zankouria-build"
    -v "$ROOT/scripts/build-packages-inner.sh:/usr/local/bin/zankouria-build-packages-inner.sh:ro"
    -v "$ROOT/scripts/build-inputs.py:/usr/local/bin/zankouria-build-inputs.py:ro"
    -v "$ROOT/scripts/check-effective-pacman.py:/usr/local/bin/zankouria-check-effective-pacman.py:ro"
    -v "$UPSTREAM_PGP_KEY:$UPSTREAM_PGP_KEY_CONTAINER:ro"
    -e "BUILD_ID=$BUILD_ID"
    -e "BUILDER_IMAGE=$BUILDER_IMAGE_REF"
    -e "BUILDER_IMAGE_DIGEST=$BUILDER_IMAGE_DIGEST"
    -e "BUILDER_IMAGE_ID=$IMAGE"
    -e "BUILD_CONTEXT=$BUILD_CONTEXT"
    -e "HOST_UID=$(id -u)"
    -e "HOST_GID=$(id -g)"
    -e "BUILD_MODE=$MODE"
    -e "BUILD_INPUTS_HOST_SHA256=$HOST_INPUTS_SHA256"
    -e "TRUST_DOMAIN=$TRUST_DOMAIN"
    -e "ZANKOURIA_TRUST_DOMAIN=$TRUST_DOMAIN"
    -e "SNAPSHOT_CONF_IN=$SNAPSHOT_CONF_IN_VALUE"
    -e "SNAPSHOT_CONF_SHA256=$SNAPSHOT_CONF_SHA256"
    -e "SNAPSHOT_LOCK_IN=$SNAPSHOT_LOCK_IN_VALUE"
    -e "SNAPSHOT_LOCK_SHA256=$SNAPSHOT_LOCK_SHA256"
    -e "SNAPSHOT_MANIFEST_SHA256=$SNAPSHOT_MANIFEST_SHA256"
    -e "SNAPSHOT_CHECKSUMS_SHA256=$SNAPSHOT_CHECKSUMS_SHA256"
    -e "SNAPSHOT_VERIFICATION_STATUS=$SNAPSHOT_VERIFICATION_STATUS"
    -e "VERIFIER_SHA256=$VERIFIER_SHA256"
    -e "VERIFIER_VERSION=$VERIFIER_VERSION"
    -e "VERIFIER_REPORT_SHA256=$VERIFIER_REPORT_SHA256"
    -e "VERIFIER_GENERATED_AT=$VERIFIER_GENERATED_AT"
    -e "VERIFIER_BLOCKERS_JSON=$VERIFIER_BLOCKERS_JSON"
    -e "VERIFIER_CHECKS_JSON=$VERIFIER_CHECKS_JSON"
    -e "VERIFIED_AT_UTC=$VERIFIED_AT_UTC"
    -e "SNAPSHOT_DIR_HOST=$SNAPSHOT_DIR"
    -e "ARCH_SNAPSHOT_ID=$SNAPSHOT_ID"
    -e "SNAPSHOT_LABEL=$SNAPSHOT_LABEL"
    -e "ONLY_PACKAGE=$ONLY_PACKAGE"
    -e "SOURCE_DATE_EPOCH=$SOURCE_DATE_EPOCH"
    -e "PACKAGER=$PACKAGER"
    -e "DEV_KEY_SHA256=$DEV_KEY_SHA"
    -e "LOCK_PACKAGES_SHA=$LOCK_PACKAGES_SHA"
    -e "LOCK_BRANDING_SHA=$LOCK_BRANDING_SHA"
    -e "LOCK_SHA256=$LOCK_SHA"
    -e "LINUX_BASE=$LINUX_BASE"
)

if [ "$MODE" != "rolling-experimental" ]; then
    docker_args+=(-v "$SNAPSHOT_CONF:/arch-pacman.conf:ro")
    docker_args+=(-v "$SNAPSHOT_LOCK:/arch-snapshot.lock:ro")
    docker_args+=(-v "$SNAPSHOT_DIR:/arch-snapshot:ro")
    docker_args+=(-v "$VERIFIER_REPORT:/out/arch-snapshot-verification.json:ro")
fi

# La caché compartida solo se permite en rolling experimental; snapshot-experimental
# usa caché efímera del contenedor aislado (sin fuga de caché host ni red).
if [ "$MODE" = "rolling-experimental" ] && [ -n "$CACHE_VOLUME" ]; then
    docker_args+=(-v "$CACHE_VOLUME:/var/cache/pacman/pkg")
fi

if [ "$MODE" = "rolling-experimental" ]; then
    echo "AVISO: build NON-REPRODUCIBLE/experimental con repos Arch rolling (ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1)" | tee "$BUILD_PATH/logs/orchestrator-preamble.log"
else
    {
        echo "modo=$MODE"
        echo "Snapshot Arch D: $SNAPSHOT_ID"
        echo "trust_domain=$TRUST_DOMAIN"
        echo "lock_sha256=$SNAPSHOT_LOCK_SHA256"
        echo "manifest_sha256=$SNAPSHOT_MANIFEST_SHA256"
        echo "checksums_sha256=$SNAPSHOT_CHECKSUMS_SHA256"
        echo "pacman_conf_sha256=$SNAPSHOT_CONF_SHA256"
        echo "builder_image_ref=$BUILDER_IMAGE_REF image_id=$BUILDER_IMAGE_DIGEST lock_sha256=$BUILDER_IMAGE_LOCK_SHA256"
        echo "snapshot_dir=$SNAPSHOT_DIR"
        echo "build_inputs_sha256=$HOST_INPUTS_SHA256 (host)"
        echo "verificador=verify-arch-snapshot sha256=$VERIFIER_SHA256 pin=$VERIFIER_PIN_VALUE scope=experimental result=pass release_ready=false blockers=ZK-030,ZK-007"
        echo "Este build no es release firmado ni declara reproducibilidad binaria; ZK-020 sigue PARTIAL."
    } | tee "$BUILD_PATH/logs/orchestrator-preamble.log" >/dev/null
fi

set +e
docker "${docker_args[@]}" "$IMAGE" bash /usr/local/bin/zankouria-build-packages-inner.sh 2>&1 |
    tee "$BUILD_PATH/logs/orchestrator.log"
rc=${PIPESTATUS[0]}
set -e

( cd "$BUILD_PATH" && sha256sum logs/orchestrator.log > logs/orchestrator.log.sha256 )

snapshot_hashes_unchanged() {
    local now
    now="$(sha256sum "$SNAPSHOT_LOCK" | awk '{print $1}')"
    [ "$now" = "$SNAPSHOT_LOCK_SHA256" ] || return 1
    now="$(sha256sum "$SNAPSHOT_DIR/ARCH-SNAPSHOT.json" | awk '{print $1}')"
    [ "$now" = "$SNAPSHOT_MANIFEST_SHA256" ] || return 1
    now="$(sha256sum "$SNAPSHOT_DIR/checksums.sha256" | awk '{print $1}')"
    [ "$now" = "$SNAPSHOT_CHECKSUMS_SHA256" ] || return 1
    now="$(sha256sum "$SNAPSHOT_CONF" | awk '{print $1}')"
    [ "$now" = "$SNAPSHOT_CONF_SHA256" ] || return 1
    if [ -n "$VERIFIER_REPORT_SHA256" ]; then
        now="$(sha256sum "$VERIFIER_REPORT" | awk '{print $1}')"
        [ "$now" = "$VERIFIER_REPORT_SHA256" ] || return 1
    fi
    return 0
}

immutable_ok=1
if [ "$MODE" != "rolling-experimental" ]; then
    if ! snapshot_hashes_unchanged; then
        immutable_ok=0
    fi
fi

if [ "$rc" -ne 0 ]; then
    mark_failed "$rc" "container-build-failed"
    echo "STOP: build fallido (rc=$rc). Logs en $BUILD_PATH/logs" >&2
    exit "$rc"
fi
if [ "$immutable_ok" -ne 1 ]; then
    mark_failed 1 "snapshot-immutability-changed"
    die "El snapshot, lock, manifiesto, checksums, pacman.conf o reporte del verificador cambió durante el build; se rechaza publicar"
fi

if ! python3 "$ROOT/scripts/build-inputs.py" verify \
        --inputs "$INPUTS_DIR" \
        --manifest "$HOST_INPUTS_MANIFEST" \
        --expected-sha256 "$HOST_INPUTS_SHA256" > "$BUILD_PATH/logs/inputs-postcheck.log" 2>&1; then
    mark_failed 1 "build-inputs-changed"
    die "Los inputs de build (staging o build-inputs.host.json) cambiaron durante el build; se rechaza publicar"
fi
[ "$(sha256sum "$HOST_INPUTS_MANIFEST" | awk '{print $1}')" = "$HOST_INPUTS_SHA256" ] || {
    mark_failed 1 "build-inputs-changed"
    die "El manifiesto host build-inputs.host.json cambió durante el build; se rechaza publicar"
}

[ -f "$BUILD_PATH/build-inputs.json" ] || {
    mark_failed 1 "build-inputs-final-missing"
    die "Falta build-inputs.json final en $BUILD_PATH"
}
[ -f "$BUILD_PATH/build-inputs.sha256" ] || {
    mark_failed 1 "build-inputs-final-missing"
    die "Falta build-inputs.sha256 final en $BUILD_PATH"
}
( cd "$BUILD_PATH" && sha256sum -c build-inputs.sha256 >/dev/null ) || {
    mark_failed 1 "build-inputs-final-changed"
    die "Hash de build-inputs.json final inválido"
}
FINAL_INPUTS_SHA256="$(sha256sum "$BUILD_PATH/build-inputs.json" | awk '{print $1}')"
[ "$(awk '{print $1}' "$BUILD_PATH/build-inputs.sha256")" = "$FINAL_INPUTS_SHA256" ] || {
    mark_failed 1 "build-inputs-final-changed"
    die "build-inputs.sha256 no coincide con build-inputs.json final"
}
[[ "$FINAL_INPUTS_SHA256" =~ ^[0-9a-f]{64}$ ]] || die "build_inputs_sha256 final inválido"
if ! python3 "$ROOT/scripts/build-inputs.py" verify-final \
        --host-manifest "$HOST_INPUTS_MANIFEST" \
        --final-manifest "$BUILD_PATH/build-inputs.json" \
        --expected-host-sha256 "$HOST_INPUTS_SHA256" \
        --expected-final-sha256 "$FINAL_INPUTS_SHA256" > "$BUILD_PATH/logs/inputs-final-postcheck.log" 2>&1; then
    mark_failed 1 "build-inputs-final-changed"
    die "build-inputs.json final no es host+container_inputs canónico o fue alterado; se rechaza publicar"
fi

[ -f "$BUILD_PATH/manifest.json" ] || die "Falta manifest.json en $BUILD_PATH"
[ -f "$BUILD_PATH/SHA256SUMS" ] || die "Falta SHA256SUMS en $BUILD_PATH"
( cd "$BUILD_PATH" && sha256sum -c SHA256SUMS >/dev/null ) || die "Checksums inválidos en $BUILD_PATH"
if [ -f "$BUILD_PATH/manifest.sha256" ]; then
    ( cd "$BUILD_PATH" && sha256sum -c manifest.sha256 >/dev/null ) || die "Hash de manifest inválido"
else
    die "Falta manifest.sha256 en $BUILD_PATH"
fi

if ! python3 - "$BUILD_PATH/manifest.json" "$MODE" "${TRUST_DOMAIN:-}" \
        "$FINAL_INPUTS_SHA256" "$HOST_INPUTS_SHA256" "${VERIFIER_SHA256:-}" <<'PY'
import json
import re
import sys

manifest_path, mode, trust_domain, final_inputs_sha, host_inputs_sha, verifier_sha = sys.argv[1:7]
try:
    with open(manifest_path, encoding="utf-8") as handle:
        manifest = json.load(handle)
except Exception as exc:
    print(f"STOP: manifest.json ilegible: {exc}", file=sys.stderr)
    raise SystemExit(1)
if not isinstance(manifest, dict):
    print("STOP: manifest.json no es un objeto", file=sys.stderr)
    raise SystemExit(1)
if manifest.get("mode") != mode:
    print(f"STOP: manifest.mode={manifest.get('mode')!r} != {mode!r}", file=sys.stderr)
    raise SystemExit(1)
if not re.fullmatch(r"[0-9a-f]{64}", final_inputs_sha or ""):
    print("STOP: build_inputs_sha256 final inválido", file=sys.stderr)
    raise SystemExit(1)
if manifest.get("build_inputs_sha256") != final_inputs_sha:
    print("STOP: manifest.build_inputs_sha256 no coincide con build-inputs.json final", file=sys.stderr)
    raise SystemExit(1)
if manifest.get("build_inputs_host_sha256") != host_inputs_sha:
    print("STOP: manifest.build_inputs_host_sha256 no coincide con build-inputs.host.json", file=sys.stderr)
    raise SystemExit(1)
arch_snapshot = manifest.get("arch_snapshot")
if not isinstance(arch_snapshot, dict):
    print("STOP: manifest sin arch_snapshot", file=sys.stderr)
    raise SystemExit(1)
if mode == "rolling-experimental":
    if manifest.get("classification") != "NON-REPRODUCIBLE/experimental":
        print("STOP: rolling-experimental debe clasificarse NON-REPRODUCIBLE/experimental", file=sys.stderr)
        raise SystemExit(1)
    if arch_snapshot.get("trust_domain") is not None:
        print("STOP: rolling-experimental no puede registrar trust_domain", file=sys.stderr)
        raise SystemExit(1)
else:
    if manifest.get("classification") != mode:
        print(f"STOP: manifest.classification={manifest.get('classification')!r} != {mode!r}", file=sys.stderr)
        raise SystemExit(1)
    if arch_snapshot.get("trust_domain") != trust_domain:
        print(
            f"STOP: manifest trust_domain={arch_snapshot.get('trust_domain')!r} != {trust_domain!r}",
            file=sys.stderr,
        )
        raise SystemExit(1)
    if arch_snapshot.get("verification_status") != "experimental-pass":
        print("STOP: manifest snapshot sin verification_status=experimental-pass", file=sys.stderr)
        raise SystemExit(1)
    if manifest.get("release_ready") is not False or arch_snapshot.get("release_ready") is not False:
        print("STOP: manifest experimental debe declarar release_ready=false", file=sys.stderr)
        raise SystemExit(1)
    blockers = manifest.get("blockers")
    if not isinstance(blockers, list) or "ZK-030" not in blockers or "ZK-007" not in blockers:
        print("STOP: manifest experimental debe incluir blockers ZK-030 y ZK-007", file=sys.stderr)
        raise SystemExit(1)
    if arch_snapshot.get("verifier_result") != "pass" or arch_snapshot.get("verifier_scope") != "experimental":
        print("STOP: manifest sin verifier result=pass/scope=experimental", file=sys.stderr)
        raise SystemExit(1)
    if arch_snapshot.get("verifier_sha256") != verifier_sha:
        print("STOP: manifest verifier_sha256 no coincide con el verificador validado", file=sys.stderr)
        raise SystemExit(1)
PY
then
    mark_failed 1 "manifest-contract-mismatch"
    die "manifest.json no cumple el contrato del modo $MODE"
fi

if [ "$MODE" = "rolling-experimental" ]; then
    [ -f "$BUILD_PATH/NON-REPRODUCIBLE-EXPERIMENTAL.txt" ] || \
        die "Falta marcador NON-REPRODUCIBLE-EXPERIMENTAL.txt en build rolling"
else
    [ -f "$BUILD_PATH/arch-build-reference.json" ] || \
        die "Falta arch-build-reference.json en build $MODE"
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
if [ -f "$BUILD_PATH/arch-build-reference.json" ]; then
    cp "$BUILD_PATH/arch-build-reference.json" "$OUT/packages/ARCH_BUILD_REFERENCE.json"
fi
if [ -f "$BUILD_PATH/NON-REPRODUCIBLE-EXPERIMENTAL.txt" ]; then
    cp "$BUILD_PATH/NON-REPRODUCIBLE-EXPERIMENTAL.txt" "$OUT/packages/"
fi
( cd "$OUT/packages" && sha256sum ./*.pkg.tar.zst > SHA256SUMS )

echo "Paquetes publicados en $OUT/packages (build $BUILD_ID, modo $MODE)"
sha256sum "$OUT/packages"/*.pkg.tar.zst
