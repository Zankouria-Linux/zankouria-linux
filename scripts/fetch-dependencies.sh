#!/usr/bin/env bash
# Descarga los repositorios fijados en dependencies.lock.
# Nunca borra, resetea ni limpia cambios locales: si deps/ está sucio, se detiene.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCK="$ROOT/dependencies.lock"
DEPS="$ROOT/deps"
MODE="${1:-fetch}"

die() { echo "STOP: $*" >&2; exit 1; }

[ -f "$LOCK" ] || die "falta $LOCK"

validate_lock_file() {
    local line key value
    local -A seen=()
    while IFS= read -r line || [ -n "$line" ]; do
        line="${line%$'\r'}"
        [[ -z "$line" || "$line" =~ ^[[:space:]]*# ]] && continue
        [[ "$line" =~ ^([A-Z0-9_]+)=(.+)$ ]] || die "línea inválida en dependencies.lock: $line"
        key="${BASH_REMATCH[1]}"
        value="${BASH_REMATCH[2]}"
        case "$key" in
            ZANKOURIA_PACKAGES_URL|ZANKOURIA_PACKAGES_SHA|ZANKOURIA_BRANDING_URL|ZANKOURIA_BRANDING_SHA) ;;
            *) die "clave no permitida en dependencies.lock: $key" ;;
        esac
        [ -z "${seen[$key]:-}" ] || die "clave duplicada en dependencies.lock: $key"
        seen["$key"]="$value"
    done < "$LOCK"
    for key in ZANKOURIA_PACKAGES_URL ZANKOURIA_PACKAGES_SHA ZANKOURIA_BRANDING_URL ZANKOURIA_BRANDING_SHA; do
        [ -n "${seen[$key]:-}" ] || die "falta $key en dependencies.lock"
    done
}

validate_lock_file

get() {
    local key="$1" value
    value="$(sed -n "s/^${key}=//p" "$LOCK" | head -n1)"
    [ -n "$value" ] || die "falta $key en dependencies.lock"
    printf '%s\n' "$value"
}

validate_url() {
    local name="$1" url="$2"
    case "$name:$url" in
        zankouria-packages:https://github.com/Zankouria-Linux/zankouria-packages.git) ;;
        zankouria-branding:https://github.com/Zankouria-Linux/zankouria-branding.git) ;;
        *) die "URL no permitida para $name: $url (solo repositorios oficiales Zankouria-Linux)" ;;
    esac
}

validate_sha() {
    [[ "$1" =~ ^[0-9a-f]{40}$ ]] || die "SHA inválido: $1"
}

repo_dir() {
    case "$1" in
        packages) printf '%s\n' "${ZANKOURIA_PACKAGES_DIR:-$DEPS/zankouria-packages}" ;;
        branding) printf '%s\n' "${ZANKOURIA_BRANDING_DIR:-$DEPS/zankouria-branding}" ;;
    esac
}

check_repo() {
    local name="$1" url="$2" sha="$3" dest="$4"
    validate_url "$name" "$url"
    validate_sha "$sha"

    if [ "$MODE" = "--verify" ] && [ ! -e "$dest/.git" ]; then
        die "$dest no existe o no es un repositorio git; ejecuta make deps o revisa ZANKOURIA_*_DIR"
    fi

    if [ -e "$dest" ]; then
        [ -e "$dest/.git" ] || die "$dest existe y no es un repositorio git"
        local origin
        origin="$(git -C "$dest" remote get-url origin 2>/dev/null || true)"
        [ "$origin" = "$url" ] || die "$dest tiene origin '$origin'; se esperaba '$url'"
        [ -z "$(git -C "$dest" status --porcelain)" ] || \
            die "$dest tiene cambios locales sin confirmar; commitéalos o guárdalos manualmente"
    fi

    if [ "$MODE" = "--check" ]; then
        if [ -e "$dest/.git" ]; then
            [ "$(git -C "$dest" rev-parse HEAD)" = "$sha" ] || die "$dest no está en el SHA fijado"
            echo "OK check $name $sha"
        else
            echo "OK check $name (pendiente de descarga)"
        fi
        return 0
    fi

    if [ "$MODE" = "--verify" ]; then
        [ "$(git -C "$dest" rev-parse HEAD)" = "$sha" ] || die "$dest no está en el SHA fijado"
        echo "OK verify $name $sha"
        return 0
    fi

    if [ ! -e "$dest/.git" ]; then
        mkdir -p "$(dirname "$dest")"
        git -c credential.helper= clone --quiet "$url" "$dest"
    else
        git -c credential.helper= -C "$dest" fetch --quiet origin
    fi
    git -C "$dest" checkout --detach --quiet "$sha"
    [ "$(git -C "$dest" rev-parse HEAD)" = "$sha" ] || die "$dest no quedó en el SHA fijado"
    [ -z "$(git -C "$dest" status --porcelain)" ] || die "$dest quedó con cambios tras el checkout"
    echo "OK fetch $name $sha"
}

fetch_repo() {
    local key="$1" name="zankouria-$1" url sha dest
    url="$(get "ZANKOURIA_${key^^}_URL")"
    sha="$(get "ZANKOURIA_${key^^}_SHA")"
    dest="$(repo_dir "$key")"
    check_repo "$name" "$url" "$sha" "$dest"
}

case "$MODE" in
    fetch|--check|--verify) ;;
    *) die "uso: $0 [--check|--verify]" ;;
esac

fetch_repo packages
fetch_repo branding
