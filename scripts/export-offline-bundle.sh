#!/usr/bin/env bash
# Exporta un bundle offline de snapshot Arch Zankouria conforme al contrato
# "zankouria offline snapshot contract v1.0" (handoff Agente 4 -> Agente 5).
set -euo pipefail
umask 022

command -v python3 >/dev/null 2>&1 || {
    echo "STOP: python3 es necesario para export-offline-bundle.sh" >&2
    exit 1
}

exec python3 - "$@" <<'PY'
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import posixpath
import re
import shutil
import stat
import sys
import tempfile
from pathlib import Path

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
SNAPSHOT_ID_RE = re.compile(r"^arch-x86_64-[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9a-f]{64}$")
UTC_Z_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?Z$")
PLACEHOLDER_RE = re.compile(
    r"<[^<>]*>|@[A-Za-z0-9_./:+-]*[A-Za-z0-9_]@|\bPENDIENTE\b", re.IGNORECASE
)
ALLOWED_DOMAINS = {"zankouria-test", "zankouria-production"}
ALLOWED_REPOS = {"core", "extra", "zankouria"}
ANCHOR_DESCRIPTOR_PATH = "release/trust/zankouria-production-root.json"
GENERATOR = "zankouria-linux/scripts/export-offline-bundle.sh"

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
KEYRING_FILES = ("archlinux.gpg", "archlinux-trusted", "archlinux-revoked")
BUNDLE_KEYS = {
    "schema_version",
    "kind",
    "arch_snapshot_id",
    "trust_domain",
    "lock",
    "snapshot",
    "config",
    "provenance",
    "verification_report",
}
REPORT_KEYS = {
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

PACMAN_SECTIONS = ("options", "core", "extra", "zankouria")
PACMAN_REQUIRED_REPOS = ("core", "extra")
PACMAN_REQUIRED_OPTIONS = {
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
PACMAN_DENIED_OPTIONS = {"include", "rootdir", "xfercommand", "cacheserver"}
PACMAN_BENIGN_FLAGS = {
    "checkspace",
    "color",
    "disabledownloadtimeout",
    "ilovecandy",
    "noprogressbar",
    "totaldownload",
    "usesyslog",
    "verbosepkglists",
}
PACMAN_BENIGN_VALUES = {
    "cleanmethod",
    "downloaduser",
    "holdpkg",
    "noextract",
    "paralleldownloads",
}
PACMAN_FORBIDDEN_SIG = {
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
PACMAN_UPSTREAM_SIG = {"required", "databaseoptional"}
PACMAN_ZANKOURIA_SIG = {"required", "databaserequired"}
PACMAN_HOST_PREFIXES = ("/home/", "/mnt/", "/media/", "/root/", "/Users/")
PACMAN_READONLY_PREFIXES = ("/arch-snapshot", "/sources", "/out", "/keys")
PACMAN_NOEXTRACT_ALLOWED = {"etc/pacman.conf", "etc/pacman.d/mirrorlist"}


def fail(message: str) -> None:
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


def reject_constant(token):
    raise ValueError(f"constante JSON no permitida: {token}")


def reject_float(token):
    raise ValueError(f"numero no entero no permitido: {token}")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json(value) -> bytes:
    return (
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")


def parse_json_bytes(raw: bytes, label: str):
    if raw.startswith(b"\xef\xbb\xbf"):
        fail(f"{label}: BOM UTF-8 no permitido")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        fail(f"{label}: UTF-8 invalido: {exc}")
    try:
        value = json.loads(
            text,
            object_pairs_hook=no_duplicates,
            parse_constant=reject_constant,
            parse_float=reject_float,
        )
    except DuplicateKeyError as exc:
        fail(f"{label}: clave duplicada '{exc}'")
    except ValueError as exc:
        fail(f"{label}: JSON invalido: {exc}")
    return value


def load_json_strict(path: Path, label: str):
    try:
        info = path.lstat()
    except OSError as exc:
        fail(f"{label}: no se pudo inspeccionar {path}: {exc}")
    if stat.S_ISLNK(info.st_mode):
        fail(f"{label}: enlace simbolico no permitido: {path}")
    if not stat.S_ISREG(info.st_mode):
        fail(f"{label}: se esperaba archivo regular: {path}")
    try:
        raw = path.read_bytes()
    except OSError as exc:
        fail(f"{label}: no se pudo leer {path}: {exc}")
    return parse_json_bytes(raw, label), raw


def check_placeholders(value, label: str, path: str = "root") -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                fail(f"{label}: clave no textual en {path}")
            if PLACEHOLDER_RE.search(key):
                fail(f"{label}: marcador sin renderizar en clave {path}.{key}")
            check_placeholders(item, label, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            check_placeholders(item, label, f"{path}[{index}]")
    elif isinstance(value, str):
        if PLACEHOLDER_RE.search(value):
            fail(f"{label}: marcador sin renderizar en {path}")
    elif isinstance(value, float):
        fail(f"{label}: numero no entero no permitido en {path}")


def has_placeholder(value: str) -> bool:
    return bool(PLACEHOLDER_RE.search(value))


def require_hex64(value, label: str) -> str:
    if not isinstance(value, str) or not HEX64_RE.fullmatch(value):
        fail(f"{label}: se esperaba SHA-256 hexadecimal minuscula de 64 caracteres")
    return value


def require_nonempty_str(value, label: str, allow_spaces: bool = False) -> str:
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        fail(f"{label}: se esperaba cadena no vacia")
    if any(ord(ch) < 32 for ch in value):
        fail(f"{label}: contiene caracteres de control")
    if not allow_spaces and any(ch.isspace() for ch in value):
        fail(f"{label}: no admite espacios")
    return value


def parse_utc(value, label: str) -> dt.datetime:
    if not isinstance(value, str) or not UTC_Z_RE.fullmatch(value):
        fail(f"{label}: se esperaba timestamp RFC3339 UTC con sufijo Z")
    try:
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        fail(f"{label}: timestamp invalido: {exc}")


def validate_rel_path(value, label: str) -> str:
    if not isinstance(value, str) or not value or value.startswith("/") or "\\" in value:
        fail(f"{label}: ruta relativa POSIX no valida: {value!r}")
    if "\n" in value or "\r" in value or "\x00" in value:
        fail(f"{label}: ruta con caracteres de control")
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        fail(f"{label}: ruta relativa no normalizada/segura: {value!r}")
    if posixpath.normpath(value) != value:
        fail(f"{label}: ruta no normalizada: {value!r}")
    return value


def validate_snapshot_id(value, label: str) -> str:
    if not isinstance(value, str) or not SNAPSHOT_ID_RE.fullmatch(value):
        fail(f"{label}: ID inmutable invalido (arch-x86_64-YYYY-MM-DD-<64 hex>): {value!r}")
    date_text = value[len("arch-x86_64-") : len("arch-x86_64-") + 10]
    try:
        dt.date.fromisoformat(date_text)
    except ValueError as exc:
        fail(f"{label}: fecha invalida en ID: {exc}")
    return value


def check_forbidden_fingerprint_keys(value, label: str, path: str = "root") -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            lowered = str(key).lower()
            normalized = re.sub(r"[^a-z0-9]", "", lowered)
            if (
                "fingerprint" in normalized
                or normalized in {"rootfp", "rootkey", "anchorfp"}
            ):
                fail(f"{label}: campo de huella/ancla prohibido: {path}.{key}")
            check_forbidden_fingerprint_keys(item, label, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            check_forbidden_fingerprint_keys(item, label, f"{path}[{index}]")


def walk_regular_tree(root: Path, label: str) -> set[str]:
    try:
        info = root.lstat()
    except OSError as exc:
        fail(f"{label}: no se pudo inspeccionar {root}: {exc}")
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        fail(f"{label}: no es directorio regular (o es symlink): {root}")
    files: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        current = Path(dirpath)
        for dirname in list(dirnames):
            candidate = current / dirname
            candidate_info = candidate.lstat()
            if stat.S_ISLNK(candidate_info.st_mode):
                fail(f"{label}: enlace simbolico no permitido: {candidate.relative_to(root).as_posix()}")
            if not stat.S_ISDIR(candidate_info.st_mode):
                fail(f"{label}: entrada no directorio: {candidate.relative_to(root).as_posix()}")
        for filename in filenames:
            candidate = current / filename
            rel = candidate.relative_to(root).as_posix()
            candidate_info = candidate.lstat()
            if stat.S_ISLNK(candidate_info.st_mode):
                fail(f"{label}: enlace simbolico no permitido: {rel}")
            if not stat.S_ISREG(candidate_info.st_mode):
                fail(f"{label}: archivo no regular: {rel}")
            files.add(rel)
    return files


def validate_lock_schema(lock, label: str, expected_id: str | None = None, expected_domain: str | None = None) -> dict:
    if not isinstance(lock, dict):
        fail(f"{label}: debe ser objeto JSON")
    check_placeholders(lock, label)
    check_forbidden_fingerprint_keys(lock, label)
    missing = sorted(LOCK_REQUIRED - set(lock))
    if missing:
        fail(f"{label}: faltan campos obligatorios: {', '.join(missing)}")
    unknown = sorted(set(lock) - LOCK_ALLOWED)
    if unknown:
        fail(f"{label}: claves no permitidas por el esquema D: {', '.join(unknown)}")
    if lock["schema_version"] != "1.0":
        fail(f"{label}: schema_version debe ser '1.0'")
    if lock["kind"] != "zankouria.arch-snapshot.lock":
        fail(f"{label}: kind inesperado: {lock['kind']!r}")
    if lock["architecture"] != "x86_64":
        fail(f"{label}: architecture debe ser x86_64")
    if lock["manifest_role"] != "release-manifest":
        fail(f"{label}: manifest_role debe ser release-manifest")
    snapshot_id = validate_snapshot_id(lock["arch_snapshot_id"], f"{label}.arch_snapshot_id")
    if expected_id is not None and snapshot_id != expected_id:
        fail(f"{label}: arch_snapshot_id no coincide con el esperado")
    domain = lock["trust_domain"]
    if not isinstance(domain, str) or domain not in ALLOWED_DOMAINS:
        fail(f"{label}: trust_domain invalido: {domain!r} (solo zankouria-test|zankouria-production)")
    if expected_domain is not None and domain != expected_domain:
        fail(f"{label}: trust_domain={domain!r} != esperado {expected_domain!r}")
    hashes = {}
    for field in ("manifest_sha256", "checksums_sha256"):
        obj = lock[field]
        if not isinstance(obj, dict) or set(obj) != {"algorithm", "value"}:
            fail(f"{label}: {field} debe ser objeto {{algorithm,value}}")
        if obj["algorithm"] != "sha256":
            fail(f"{label}: {field}.algorithm debe ser sha256")
        hashes[field] = require_hex64(obj["value"], f"{label}.{field}.value")
    offline = lock["offline_bundle"]
    if not isinstance(offline, dict) or set(offline) != {
        "available",
        "includes_package_files",
        "bundle_sha256",
    }:
        fail(f"{label}: offline_bundle debe tener exactamente available, includes_package_files y bundle_sha256")
    if not isinstance(offline["available"], bool) or not isinstance(offline["includes_package_files"], bool):
        fail(f"{label}: offline_bundle.available/includes_package_files deben ser booleanos")
    bundle_sha = offline["bundle_sha256"]
    if bundle_sha is not None:
        require_hex64(bundle_sha, f"{label}.offline_bundle.bundle_sha256")
    if offline["available"] and bundle_sha is None:
        fail(f"{label}: offline_bundle.available=true exige bundle_sha256")
    if not offline["available"] and bundle_sha is not None:
        fail(f"{label}: offline_bundle.available=false exige bundle_sha256=null")
    if not offline["available"] and offline["includes_package_files"]:
        fail(f"{label}: offline_bundle.includes_package_files=true es incoherente con available=false")
    anchor = lock.get("anchor_descriptor_path")
    if anchor is not None and anchor != ANCHOR_DESCRIPTOR_PATH:
        fail(f"{label}: anchor_descriptor_path debe ser {ANCHOR_DESCRIPTOR_PATH}")
    base_url = lock.get("snapshot_base_url")
    if base_url is not None:
        if (
            not isinstance(base_url, str)
            or not base_url.strip()
            or any(ch.isspace() or ord(ch) < 32 for ch in base_url)
            or has_placeholder(base_url)
        ):
            fail(f"{label}: snapshot_base_url debe ser cadena no vacia sin espacios/placeholders")
        if not base_url.startswith(("https://", "file://", "/")):
            fail(f"{label}: snapshot_base_url debe comenzar por https://, file:// o /")
    return {
        "arch_snapshot_id": snapshot_id,
        "trust_domain": domain,
        "manifest_sha256": hashes["manifest_sha256"],
        "checksums_sha256": hashes["checksums_sha256"],
        "snapshot_base_url": base_url,
        "offline_bundle": offline,
    }


def parse_checksums(raw: bytes, label: str) -> dict[str, str]:
    if raw.startswith(b"\xef\xbb\xbf"):
        fail(f"{label}: BOM UTF-8 no permitido")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        fail(f"{label}: UTF-8 invalido: {exc}")
    if "\x00" in text:
        fail(f"{label}: NUL no permitido")
    entries: dict[str, str] = {}
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line:
            continue
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not match:
            fail(f"{label}:{lineno}: formato invalido")
        digest, rel = match.groups()
        validate_rel_path(rel, f"{label}:{lineno}")
        if rel in ("checksums.sha256", "checksums.sha256.sig"):
            fail(f"{label}:{lineno}: no debe listarse a si mismo ni su firma")
        if rel in entries:
            fail(f"{label}:{lineno}: ruta duplicada: {rel}")
        entries[rel] = digest
    if not entries:
        fail(f"{label}: vacio")
    return entries


def validate_snapshot(snapshot_dir: Path, lock_info: dict, label: str = "snapshot") -> dict:
    if snapshot_dir.is_symlink() or not snapshot_dir.is_dir():
        fail(f"{label}: no existe o no es directorio regular")
    manifest_path = snapshot_dir / "ARCH-SNAPSHOT.json"
    checksums_path = snapshot_dir / "checksums.sha256"
    for required in (manifest_path, checksums_path):
        try:
            info = required.lstat()
        except OSError as exc:
            fail(f"{label}: falta {required.name} regular: {exc}")
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
            fail(f"{label}: falta {required.name} regular (no symlink)")
    manifest_sha = sha256_file(manifest_path)
    checksums_sha = sha256_file(checksums_path)
    if manifest_sha != lock_info["manifest_sha256"]:
        fail(f"{label}: manifest_sha256 del lock no coincide con ARCH-SNAPSHOT.json")
    if checksums_sha != lock_info["checksums_sha256"]:
        fail(f"{label}: checksums_sha256 del lock no coincide con checksums.sha256")
    manifest, manifest_raw = load_json_strict(manifest_path, f"{label}/ARCH-SNAPSHOT.json")
    if not isinstance(manifest, dict):
        fail(f"{label}: ARCH-SNAPSHOT.json debe ser objeto JSON")
    if manifest.get("schema_version") != "1.0":
        fail(f"{label}: ARCH-SNAPSHOT.json schema_version inesperado")
    if manifest.get("kind") != "zankouria.arch-snapshot":
        fail(f"{label}: ARCH-SNAPSHOT.json kind inesperado")
    if manifest.get("architecture") != "x86_64":
        fail(f"{label}: ARCH-SNAPSHOT.json architecture debe ser x86_64")
    snapshot_id = validate_snapshot_id(manifest.get("arch_snapshot_id"), f"{label}.arch_snapshot_id")
    if snapshot_id != lock_info["arch_snapshot_id"]:
        fail(f"{label}: arch_snapshot_id de ARCH-SNAPSHOT.json no coincide con el lock")
    snapshot_date = manifest.get("snapshot_date_utc")
    if snapshot_date is not None:
        if not isinstance(snapshot_date, str):
            fail(f"{label}: snapshot_date_utc invalido")
        try:
            parsed_date = dt.date.fromisoformat(snapshot_date)
        except ValueError:
            fail(f"{label}: snapshot_date_utc invalido")
        if snapshot_date != snapshot_id[len("arch-x86_64-") : len("arch-x86_64-") + 10]:
            fail(f"{label}: snapshot_date_utc no coincide con la fecha del ID")
        if parsed_date.year < 1970:
            fail(f"{label}: snapshot_date_utc fuera de rango")
    captured_at = manifest.get("captured_at_utc")
    parse_utc(captured_at, f"{label}.captured_at_utc")
    if not isinstance(manifest.get("source"), dict) and manifest.get("source") is not None:
        fail(f"{label}: source de ARCH-SNAPSHOT.json debe ser objeto")
    if isinstance(manifest.get("source"), dict) and "kind" in manifest["source"]:
        require_nonempty_str(manifest["source"]["kind"], f"{label}: source.kind")
    if manifest.get("trust_domain") is not None and manifest.get("trust_domain") != lock_info["trust_domain"]:
        fail(f"{label}: trust_domain de ARCH-SNAPSHOT.json no coincide con el lock")

    raw_repos = manifest.get("repositories")
    if not isinstance(raw_repos, list) or not raw_repos:
        fail(f"{label}: ARCH-SNAPSHOT.json sin repositories")
    repos: dict[str, dict] = {}
    for entry in raw_repos:
        if not isinstance(entry, dict):
            fail(f"{label}: repositorio no es objeto")
        name = entry.get("name")
        if not isinstance(name, str) or name not in ALLOWED_REPOS:
            fail(f"{label}: repositorio no permitido en manifiesto: {name!r}")
        if name in repos:
            fail(f"{label}: repositorio duplicado: {name}")
        if entry.get("db_filename") != f"{name}.db":
            fail(f"{label}: db_filename inesperado en {name}: {entry.get('db_filename')!r}")
        db_sha = require_hex64(entry.get("db_sha256"), f"{label}: {name}.db_sha256")
        db_size = entry.get("db_size_bytes")
        if type(db_size) is not int or db_size <= 0:
            fail(f"{label}: {name}.db_size_bytes invalido")
        if entry.get("source_url") is not None:
            require_nonempty_str(entry.get("source_url"), f"{label}: {name}.source_url")
        repos[name] = {"db_sha256": db_sha, "db_size_bytes": db_size}
    if not {"core", "extra"}.issubset(repos):
        fail(f"{label}: ARCH-SNAPSHOT.json debe declarar core y extra")

    keyring = manifest.get("keyring")
    if not isinstance(keyring, dict):
        fail(f"{label}: ARCH-SNAPSHOT.json sin objeto keyring")
    if keyring.get("package") != "archlinux-keyring":
        fail(f"{label}: keyring.package debe ser archlinux-keyring")
    keyring_version = require_nonempty_str(keyring.get("version"), f"{label}: keyring.version")
    keyring_dir = validate_rel_path(keyring.get("extracted_directory"), f"{label}: keyring.extracted_directory")
    raw_keyring_files = keyring.get("extracted_files")
    if not isinstance(raw_keyring_files, list) or len(raw_keyring_files) != 3:
        fail(f"{label}: keyring.extracted_files debe listar exactamente 3 archivos")
    keyring_files: dict[str, dict] = {}
    for item in raw_keyring_files:
        if not isinstance(item, dict) or set(item) != {"path", "sha256", "size_bytes"}:
            fail(f"{label}: keyring.extracted_files[] debe tener path/sha256/size_bytes exactos")
        name = item.get("path")
        if name not in KEYRING_FILES or name in keyring_files:
            fail(f"{label}: archivo de keyring inesperado/duplicado: {name!r}")
        digest = require_hex64(item.get("sha256"), f"{label}: keyring {name} sha256")
        size = item.get("size_bytes")
        if type(size) is not int or size <= 0:
            fail(f"{label}: keyring {name} size_bytes invalido")
        keyring_files[name] = {
            "sha256": digest,
            "size_bytes": size,
            "rel": f"{keyring_dir}/{name}",
        }
    if set(keyring_files) != set(KEYRING_FILES):
        fail(f"{label}: keyring.extracted_files incompleto")

    packages = manifest.get("packages")
    if not isinstance(packages, list) or not packages:
        fail(f"{label}: ARCH-SNAPSHOT.json debe declarar packages no vacio")
    package_paths: list[tuple[str, str]] = []
    seen_pkg_paths: set[str] = set()
    seen_pkg_names: set[tuple[str, str]] = set()
    for index, pkg in enumerate(packages):
        if not isinstance(pkg, dict):
            fail(f"{label}: packages[{index}] debe ser objeto")
        repo = pkg.get("repo")
        if repo not in repos:
            fail(f"{label}: packages[{index}].repo no declarado: {repo!r}")
        name = require_nonempty_str(pkg.get("name"), f"{label}: packages[{index}].name")
        require_nonempty_str(pkg.get("version"), f"{label}: packages[{index}].version")
        arch = pkg.get("arch")
        if arch not in ("x86_64", "any"):
            fail(f"{label}: packages[{index}].arch invalido: {arch!r}")
        filename = pkg.get("filename")
        if (
            not isinstance(filename, str)
            or not filename
            or "/" in filename
            or "\\" in filename
            or filename in {".", ".."}
            or not filename.endswith(".pkg.tar.zst")
        ):
            fail(f"{label}: packages[{index}].filename invalido: {filename!r}")
        if (repo, name) in seen_pkg_names:
            fail(f"{label}: paquete duplicado en repo: {repo}/{name}")
        seen_pkg_names.add((repo, name))
        pkg_sha = require_hex64(pkg.get("sha256"), f"{label}: packages[{index}].sha256")
        signature = pkg.get("signature")
        if not isinstance(signature, dict):
            fail(f"{label}: packages[{index}].signature requerido")
        if signature.get("filename") != filename + ".sig":
            fail(f"{label}: packages[{index}].signature.filename debe ser {filename}.sig")
        sig_sha = require_hex64(signature.get("sha256"), f"{label}: packages[{index}].signature.sha256")
        base_rel = f"repos/{repo}/os/x86_64/{filename}"
        if base_rel in seen_pkg_paths:
            fail(f"{label}: ruta de paquete duplicada: {base_rel}")
        seen_pkg_paths.add(base_rel)
        package_paths.append((base_rel, pkg_sha))
        package_paths.append((base_rel + ".sig", sig_sha))

    try:
        checksums_raw = checksums_path.read_bytes()
    except OSError as exc:
        fail(f"{label}: checksums.sha256 ilegible: {exc}")
    listed = parse_checksums(checksums_raw, f"{label}/checksums.sha256")
    expected = {"ARCH-SNAPSHOT.json"}
    for name in repos:
        expected.add(f"repos/{name}/os/x86_64/{name}.db")
    for info in keyring_files.values():
        expected.add(info["rel"])
    for rel, _ in package_paths:
        expected.add(rel)
    if "pacman.conf" in listed:
        fail(f"{label}: pacman.conf no puede listarse en checksums.sha256 del snapshot")
    missing_expected = sorted(expected - set(listed))
    if missing_expected:
        fail(f"{label}: checksums.sha256 no declara archivo esperado: {missing_expected[0]}")
    extra_listed = sorted(set(listed) - expected)
    if extra_listed:
        fail(f"{label}: checksums.sha256 declara archivo no derivado del manifiesto: {extra_listed[0]}")
    if listed["ARCH-SNAPSHOT.json"] != manifest_sha:
        fail(f"{label}: checksums.sha256 no fija ARCH-SNAPSHOT.json con su hash real")
    for name, entry in repos.items():
        rel = f"repos/{name}/os/x86_64/{name}.db"
        if listed[rel] != entry["db_sha256"]:
            fail(f"{label}: checksum de DB no coincide con manifiesto: {rel}")
    for name, info in keyring_files.items():
        if listed[info["rel"]] != info["sha256"]:
            fail(f"{label}: checksum de keyring no coincide con manifiesto: {info['rel']}")
    for rel, digest in package_paths:
        if listed[rel] != digest:
            fail(f"{label}: checksum de paquete/.sig no coincide con manifiesto: {rel}")

    actual = walk_regular_tree(snapshot_dir, label)
    if "pacman.conf" in actual:
        fail(f"{label}: pacman.conf no puede estar dentro de snapshot/ (pertenece a config/)")
    allowed = set(listed) | {"checksums.sha256"}
    missing = sorted(set(listed) - actual)
    if missing:
        fail(f"{label}: snapshot incompleto: faltan archivos listados en checksums.sha256: {missing[0]}")
    extra = sorted(actual - allowed)
    if extra:
        fail(f"{label}: snapshot contiene archivo extra no listado en checksums.sha256: {extra[0]}")
    for rel, expected_digest in sorted(listed.items()):
        target = snapshot_dir / rel
        if target.is_symlink() or not target.is_file():
            fail(f"{label}: archivo listado no es regular: {rel}")
        if sha256_file(target) != expected_digest:
            fail(f"{label}: checksum SHA-256 no coincide: {rel}")
    for name, entry in repos.items():
        rel = f"repos/{name}/os/x86_64/{name}.db"
        if (snapshot_dir / rel).stat().st_size != entry["db_size_bytes"]:
            fail(f"{label}: tamano de DB no coincide con manifiesto: {rel}")
    for name, info in keyring_files.items():
        rel = info["rel"]
        if (snapshot_dir / rel).stat().st_size != info["size_bytes"]:
            fail(f"{label}: tamano de keyring no coincide con manifiesto: {rel}")
    return {
        "manifest": manifest,
        "manifest_sha": manifest_sha,
        "checksums_sha": checksums_sha,
        "checksums": listed,
        "repos": repos,
        "keyring": {
            "version": keyring_version,
            "extracted_directory": keyring_dir,
            "files": keyring_files,
        },
        "packages_count": len(packages),
        "actual_files": actual,
        "captured_at_utc": captured_at,
        "source_kind": manifest.get("source", {}).get("kind")
        if isinstance(manifest.get("source"), dict)
        else None,
        "manifest_source_base_url": manifest.get("source", {}).get("base_url_repos")
        if isinstance(manifest.get("source"), dict)
        else None,
    }


def pacman_has_placeholder(value: str) -> bool:
    return has_placeholder(value)


def split_pacman_siglevel(value: str, context: str, repo_name: str | None = None) -> set[str]:
    tokens = [token.lower() for token in value.split()]
    if not tokens:
        fail(f"pacman.conf: SigLevel vacio en {context}")
    if any(token in PACMAN_FORBIDDEN_SIG for token in tokens):
        fail(f"pacman.conf: SigLevel debilitado (Optional/Never/TrustAll) en {context}: {value}")
    if len(set(tokens)) != len(tokens):
        fail(f"pacman.conf: tokens SigLevel duplicados en {context}: {value}")
    token_set = set(tokens)
    if "required" not in token_set and "packagerequired" not in token_set:
        fail(f"pacman.conf: SigLevel debe exigir Required en {context}: {value}")
    if context == "options":
        if token_set not in (PACMAN_UPSTREAM_SIG, PACMAN_ZANKOURIA_SIG):
            fail(f"pacman.conf: SigLevel de [options] solo admite Required DatabaseOptional o Required DatabaseRequired")
    elif repo_name in {"core", "extra"}:
        if token_set != PACMAN_UPSTREAM_SIG:
            fail(f"pacman.conf: [{repo_name}] debe usar exactamente 'SigLevel = Required DatabaseOptional'")
    elif repo_name == "zankouria":
        if token_set != PACMAN_ZANKOURIA_SIG:
            fail(f"pacman.conf: [zankouria] debe usar exactamente 'SigLevel = Required DatabaseRequired'")
    return token_set


def validate_pacman_path(label: str, value: str) -> None:
    if pacman_has_placeholder(value):
        fail(f"pacman.conf: {label} contiene marcador sin renderizar")
    if any(ch.isspace() for ch in value) or any(ord(ch) < 32 for ch in value):
        fail(f"pacman.conf: {label} contiene espacios/control: {value!r}")
    if not value.startswith("/"):
        fail(f"pacman.conf: {label} debe ser ruta absoluta: {value!r}")
    if value == "/":
        fail(f"pacman.conf: {label} no puede ser '/'")
    if ".." in value.split("/"):
        fail(f"pacman.conf: {label} no puede contener '..': {value!r}")
    normalized = posixpath.normpath(value)
    if normalized != value.rstrip("/") and normalized != value:
        fail(f"pacman.conf: {label} no esta normalizado: {value!r}")
    if any(value == prefix.rstrip("/") or value.startswith(prefix) for prefix in PACMAN_HOST_PREFIXES):
        fail(f"pacman.conf: {label} apunta a ruta de host no aislada: {value!r}")
    if any(value == prefix or value.startswith(prefix + "/") for prefix in PACMAN_READONLY_PREFIXES):
        fail(f"pacman.conf: {label} debe ser escribible y aislado, no bajo montaje de solo lectura: {value!r}")


def parse_pacman_conf(text: str) -> dict:
    sections: dict[str, list] = {}
    current = None
    for lineno, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        code = re.split(r"\s+#", line, maxsplit=1)[0].strip()
        if not code:
            continue
        if pacman_has_placeholder(code):
            fail(f"pacman.conf: marcador sin renderizar en linea {lineno}")
        if code.startswith("[") and code.endswith("]"):
            name = code[1:-1].strip()
            if not name:
                fail(f"pacman.conf: seccion vacia en linea {lineno}")
            if name in sections:
                fail(f"pacman.conf: seccion duplicada [{name}]")
            if name not in PACMAN_SECTIONS:
                fail(f"pacman.conf: seccion no permitida [{name}] (solo options, core, extra y zankouria)")
            sections[name] = []
            current = name
            continue
        if current is None:
            fail(f"pacman.conf: directiva fuera de seccion en linea {lineno}")
        if "=" in code:
            key, value = code.split("=", 1)
            key = key.strip()
            value = value.strip()
            if not key:
                fail(f"pacman.conf: clave vacia en linea {lineno}")
            if not value:
                fail(f"pacman.conf: valor vacio para {key} en linea {lineno}")
            sections[current].append((key.lower(), value, lineno, True))
        else:
            if current != "options":
                fail(f"pacman.conf: directiva sin '=' fuera de [options] en linea {lineno}: {code}")
            sections[current].append((code.lower(), None, lineno, False))
    if "options" not in sections:
        fail("pacman.conf: falta seccion [options]")
    for repo in PACMAN_REQUIRED_REPOS:
        if repo not in sections:
            fail(f"pacman.conf: falta seccion obligatoria [{repo}]")
    return sections


def validate_pacman_conf_bytes(raw: bytes, snapshot_dir: Path, checksum_entries: dict) -> dict:
    if raw.startswith(b"\xef\xbb\xbf"):
        fail("pacman.conf: BOM UTF-8 no permitido")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        fail(f"pacman.conf: UTF-8 invalido: {exc}")
    if "\x00" in text:
        fail("pacman.conf contiene NUL")
    sections = parse_pacman_conf(text)
    options: dict[str, str | None] = {}
    for key, value, lineno, has_equals in sections["options"]:
        if key in PACMAN_DENIED_OPTIONS:
            fail(f"pacman.conf: directiva no permitida en [options]: {key}")
        if key in PACMAN_REQUIRED_OPTIONS:
            if key in options:
                fail(f"pacman.conf: directiva duplicada en [options]: {key}")
            if not has_equals:
                fail(f"pacman.conf: {key} requiere valor en linea {lineno}")
            options[key] = value
        elif key in PACMAN_BENIGN_FLAGS:
            if key in options:
                fail(f"pacman.conf: directiva duplicada en [options]: {key}")
            if has_equals:
                fail(f"pacman.conf: {key} es flag sin valor en linea {lineno}")
            options[key] = None
        elif key in PACMAN_BENIGN_VALUES:
            if key in options:
                fail(f"pacman.conf: directiva duplicada en [options]: {key}")
            if not has_equals:
                fail(f"pacman.conf: {key} requiere valor en linea {lineno}")
            options[key] = value
        else:
            fail(f"pacman.conf: directiva desconocida en [options]: {key}")
    missing = sorted(PACMAN_REQUIRED_OPTIONS - set(options))
    if missing:
        fail(f"pacman.conf: faltan opciones obligatorias en [options]: {', '.join(missing)}")
    if options["architecture"] != "x86_64":
        fail(f"pacman.conf: Architecture debe ser x86_64 (recibido: {options['architecture']!r})")
    for key in ("localfilesiglevel", "remotefilesiglevel"):
        if [token.lower() for token in str(options[key]).split()] != ["required"]:
            fail(f"pacman.conf: {key} debe ser Required (recibido: {options[key]!r})")
    split_pacman_siglevel(str(options["siglevel"]), "options")
    for key in ("gpgdir", "dbpath", "cachedir", "logfile", "hookdir"):
        validate_pacman_path(key, str(options[key]))
    if "noextract" in options:
        tokens = str(options["noextract"]).split()
        if not tokens or len(set(tokens)) != len(tokens) or any(token not in PACMAN_NOEXTRACT_ALLOWED for token in tokens):
            fail(f"pacman.conf: NoExtract no permitido (solo etc/pacman.conf y etc/pacman.d/mirrorlist): {options['noextract']!r}")
    if "paralleldownloads" in options:
        if not str(options["paralleldownloads"]).isdigit() or int(str(options["paralleldownloads"])) <= 0:
            fail("pacman.conf: ParallelDownloads debe ser entero positivo")
    if "cleanmethod" in options:
        tokens = [token.lower() for token in str(options["cleanmethod"]).split()]
        if not tokens or any(token not in {"keepinstalled", "keepcurrent"} for token in tokens) or len(set(tokens)) != len(tokens):
            fail("pacman.conf: CleanMethod invalido")

    for repo_name, entries in sections.items():
        if repo_name == "options":
            continue
        repo_keys: dict[str, str] = {}
        for key, value, lineno, has_equals in entries:
            if not has_equals:
                fail(f"pacman.conf: directiva sin '=' en [{repo_name}] linea {lineno}")
            if key in PACMAN_DENIED_OPTIONS:
                fail(f"pacman.conf: directiva no permitida en [{repo_name}]: {key}")
            if key not in {"server", "siglevel"}:
                fail(f"pacman.conf: clave desconocida en [{repo_name}]: {key}")
            if key in repo_keys:
                fail(f"pacman.conf: directiva duplicada en [{repo_name}]: {key}")
            repo_keys[key] = value
        if "siglevel" not in repo_keys:
            fail(f"pacman.conf: falta SigLevel explicito en [{repo_name}]")
        if "server" not in repo_keys:
            fail(f"pacman.conf: falta Server explicito en [{repo_name}]")
        split_pacman_siglevel(repo_keys["siglevel"], f"repo [{repo_name}]", repo_name)
        server = repo_keys["server"]
        expected_template = "file:///arch-snapshot/repos/$repo/os/$arch"
        expected_literal = f"file:///arch-snapshot/repos/{repo_name}/os/x86_64"
        if server not in {expected_template, expected_literal}:
            fail(
                f"pacman.conf: Server no autorizado en [{repo_name}]: {server!r}; "
                f"se exige {expected_template} (snapshot local en /arch-snapshot)"
            )
        repo_dir = snapshot_dir / "repos" / repo_name / "os" / "x86_64"
        if repo_dir.is_symlink() or not repo_dir.is_dir():
            fail(f"pacman.conf/snapshot: falta directorio de repo regular para [{repo_name}]: repos/{repo_name}/os/x86_64")
        db_rel = f"repos/{repo_name}/os/x86_64/{repo_name}.db"
        db_path = snapshot_dir / db_rel
        if db_path.is_symlink() or not db_path.is_file():
            fail(f"pacman.conf/snapshot: falta DB {repo_name}.db para [{repo_name}]")
        if db_rel not in checksum_entries:
            fail(f"pacman.conf/snapshot: DB {db_rel} no esta fijada en checksums.sha256")
    return {"sections": sections, "options": options, "repo_names": [n for n in sections if n != "options"]}


def build_mirrorlist(repo_names: list[str]) -> bytes:
    return "".join(
        f"Server = file:///arch-snapshot/repos/{repo}/os/x86_64\n" for repo in repo_names
    ).encode("utf-8")


def validate_mirrorlist_bytes(raw: bytes, repo_names: list[str], snapshot_dir: Path, checksum_entries: dict) -> None:
    if raw.startswith(b"\xef\xbb\xbf"):
        fail("mirrorlist.conf: BOM UTF-8 no permitido")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        fail(f"mirrorlist.conf: UTF-8 invalido: {exc}")
    if "\x00" in text:
        fail("mirrorlist.conf contiene NUL")
    line_re = re.compile(r"^Server\s*=\s*file:///arch-snapshot/repos/([a-z0-9][a-z0-9._-]*)/os/x86_64$")
    seen: set[str] = set()
    for lineno, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if has_placeholder(line):
            fail(f"mirrorlist.conf: placeholder en linea {lineno}")
        match = line_re.fullmatch(line)
        if not match:
            fail(f"mirrorlist.conf: linea no permitida en {lineno}: {line[:120]}")
        repo = match.group(1)
        if repo in seen:
            fail(f"mirrorlist.conf: servidor duplicado para [{repo}]")
        if repo not in repo_names:
            fail(f"mirrorlist.conf: repo [{repo}] no declarado en pacman.conf")
        db_rel = f"repos/{repo}/os/x86_64/{repo}.db"
        db_path = snapshot_dir / db_rel
        if db_rel not in checksum_entries or db_path.is_symlink() or not db_path.is_file():
            fail(f"mirrorlist.conf: DB de [{repo}] ausente en snapshot/checksums")
        seen.add(repo)
    if not seen:
        fail("mirrorlist.conf debe declarar al menos un Server local del snapshot")
    if seen != set(repo_names):
        fail("mirrorlist.conf no cubre exactamente los repos de pacman.conf")


def build_keyring_config(snapshot_info: dict, gpgdir: str) -> dict:
    keyring = snapshot_info["keyring"]
    return {
        "schema_version": "1.0",
        "kind": "zankouria.offline-keyring-config",
        "package": "archlinux-keyring",
        "version": keyring["version"],
        "extracted_directory": keyring["extracted_directory"],
        "gpgdir": gpgdir,
        "policy": "pinned-snapshot-keyring",
        "files": [
            {
                "name": name,
                "sha256": keyring["files"][name]["sha256"],
                "size_bytes": keyring["files"][name]["size_bytes"],
            }
            for name in KEYRING_FILES
        ],
    }


def validate_keyring_config_obj(cfg, snapshot_info: dict, pacman_gpgdir: str) -> None:
    if not isinstance(cfg, dict):
        fail("keyring.conf: debe ser objeto JSON")
    expected_keys = {
        "schema_version",
        "kind",
        "package",
        "version",
        "extracted_directory",
        "gpgdir",
        "policy",
        "files",
    }
    if set(cfg) != expected_keys:
        fail("keyring.conf: claves exactas requeridas")
    if cfg["schema_version"] != "1.0" or cfg["kind"] != "zankouria.offline-keyring-config":
        fail("keyring.conf: schema_version/kind invalidos")
    if cfg["package"] != "archlinux-keyring" or cfg["policy"] != "pinned-snapshot-keyring":
        fail("keyring.conf: package/policy invalidos")
    keyring = snapshot_info["keyring"]
    if cfg["version"] != keyring["version"] or cfg["extracted_directory"] != keyring["extracted_directory"]:
        fail("keyring.conf: version/extracted_directory no coinciden con ARCH-SNAPSHOT.json")
    if cfg["gpgdir"] != pacman_gpgdir:
        fail("keyring.conf: gpgdir no coincide con GPGDir de pacman.conf")
    validate_pacman_path("keyring.gpgdir", cfg["gpgdir"])
    files = cfg["files"]
    if not isinstance(files, list) or len(files) != 3:
        fail("keyring.conf: files debe listar exactamente 3 archivos")
    configured: dict[str, dict] = {}
    for item in files:
        if not isinstance(item, dict) or set(item) != {"name", "sha256", "size_bytes"}:
            fail("keyring.conf: files[] invalido")
        name = item["name"]
        if name not in KEYRING_FILES or name in configured:
            fail(f"keyring.conf: archivo inesperado/duplicado: {name!r}")
        digest = require_hex64(item["sha256"], f"keyring.conf {name}.sha256")
        size = item["size_bytes"]
        if type(size) is not int or size <= 0:
            fail(f"keyring.conf: {name}.size_bytes invalido")
        configured[name] = {"sha256": digest, "size_bytes": size}
    if set(configured) != set(KEYRING_FILES):
        fail("keyring.conf: files incompleto")
    for name in KEYRING_FILES:
        expected = keyring["files"][name]
        if configured[name]["sha256"] != expected["sha256"] or configured[name]["size_bytes"] != expected["size_bytes"]:
            fail(f"keyring.conf: {name} no coincide con ARCH-SNAPSHOT.json")


def validate_previous_report_obj(report, snapshot_id: str, lock_sha256: str | None) -> None:
    if not isinstance(report, dict):
        fail("verification.json: debe ser objeto JSON")
    check_placeholders(report, "verification.json")
    if set(report) != REPORT_KEYS:
        fail("verification.json: claves exactas requeridas")
    if type(report["schema_version"]) is not int or report["schema_version"] != 1:
        fail("verification.json: schema_version debe ser entero 1")
    if report["result"] != "pass" or report["scope"] != "experimental" or report["trust_domain"] != "upstream-arch":
        fail("verification.json: result/scope/trust_domain invalidos")
    if report["snapshot_id"] != snapshot_id:
        fail("verification.json: snapshot_id no coincide")
    lock_sha = require_hex64(report["lock_sha256"], "verification.json.lock_sha256")
    if lock_sha256 is not None and lock_sha != lock_sha256:
        fail("verification.json: lock_sha256 no coincide con el lock real")
    parse_utc(report["generated_at"], "verification.json.generated_at")
    if report["release_ready"] is not False or report["blockers"] != ["ZK-030", "ZK-007"]:
        fail("verification.json: release_ready/blockers invalidos")
    verification = report["verification"]
    if not isinstance(verification, dict) or set(verification) != {"performed", "verifier", "checks"}:
        fail("verification.json: verification invalido")
    if verification["performed"] is not True:
        fail("verification.json: verification.performed debe ser true")
    verifier = verification["verifier"]
    if not isinstance(verifier, dict) or set(verifier) != {"name", "version", "sha256"}:
        fail("verification.json: verification.verifier invalido")
    if verifier["name"] != "verify-arch-snapshot":
        fail("verification.json: verifier.name invalido")
    require_nonempty_str(verifier["version"], "verification.json.verifier.version", allow_spaces=True)
    require_hex64(verifier["sha256"], "verification.json.verifier.sha256")
    checks = verification["checks"]
    if not isinstance(checks, dict) or set(checks) != {
        "lock_schema",
        "file_hashes",
        "package_signatures",
        "database_integrity",
    }:
        fail("verification.json: checks invalidos")
    if any(checks[name] is not True for name in checks):
        fail("verification.json: todos los checks deben ser true")


def validate_bundle_dir(root: Path, expected_id: str, expected_domain: str) -> dict:
    if root.is_symlink() or not root.is_dir():
        fail("bundle: no existe o no es directorio regular")
    bundle_path = root / "OFFLINE-BUNDLE.json"
    bundle, bundle_raw = load_json_strict(bundle_path, "OFFLINE-BUNDLE.json")
    check_placeholders(bundle, "OFFLINE-BUNDLE.json")
    check_forbidden_fingerprint_keys(bundle, "OFFLINE-BUNDLE.json")
    if not isinstance(bundle, dict) or set(bundle) != BUNDLE_KEYS:
        fail("OFFLINE-BUNDLE.json: claves exactas requeridas")
    if bundle["schema_version"] != "1.0" or bundle["kind"] != "zankouria.offline-snapshot-bundle":
        fail("OFFLINE-BUNDLE.json: schema_version/kind invalidos")
    if validate_snapshot_id(bundle["arch_snapshot_id"], "OFFLINE-BUNDLE.json.arch_snapshot_id") != expected_id:
        fail("OFFLINE-BUNDLE.json: arch_snapshot_id no coincide con el esperado")
    if bundle["trust_domain"] != expected_domain:
        fail("OFFLINE-BUNDLE.json: trust_domain no coincide con el esperado")
    if not isinstance(bundle["lock"], dict) or set(bundle["lock"]) != {"path", "sha256"}:
        fail("OFFLINE-BUNDLE.json: lock debe tener exactamente path y sha256")
    if bundle["lock"]["path"] != "arch-snapshot.lock":
        fail("OFFLINE-BUNDLE.json: lock.path debe ser arch-snapshot.lock")
    lock_sha_expected = require_hex64(
        bundle["lock"]["sha256"], "OFFLINE-BUNDLE.json.lock.sha256"
    )
    snapshot = bundle["snapshot"]
    if not isinstance(snapshot, dict) or set(snapshot) != {"directory", "manifest", "checksums", "repositories"}:
        fail("OFFLINE-BUNDLE.json: snapshot invalido")
    if snapshot["directory"] != "snapshot":
        fail("OFFLINE-BUNDLE.json: snapshot.directory debe ser snapshot")
    if snapshot["manifest"].get("path") != "snapshot/ARCH-SNAPSHOT.json":
        fail("OFFLINE-BUNDLE.json: snapshot.manifest.path invalido")
    if snapshot["checksums"].get("path") != "snapshot/checksums.sha256":
        fail("OFFLINE-BUNDLE.json: snapshot.checksums.path invalido")
    require_hex64(snapshot["manifest"].get("sha256"), "OFFLINE-BUNDLE.json.snapshot.manifest.sha256")
    require_hex64(snapshot["checksums"].get("sha256"), "OFFLINE-BUNDLE.json.snapshot.checksums.sha256")
    bundle_repos: dict[str, dict] = {}
    for item in snapshot["repositories"]:
        if not isinstance(item, dict) or set(item) != {"name", "db_path", "db_sha256"}:
            fail("OFFLINE-BUNDLE.json: snapshot.repositories[] invalido")
        name = item["name"]
        if name not in ALLOWED_REPOS or name in bundle_repos:
            fail("OFFLINE-BUNDLE.json: repositorio invalido/duplicado")
        if item["db_path"] != f"snapshot/repos/{name}/os/x86_64/{name}.db":
            fail("OFFLINE-BUNDLE.json: db_path invalido")
        require_hex64(item["db_sha256"], "OFFLINE-BUNDLE.json: db_sha256 invalido")
        bundle_repos[name] = item
    if not {"core", "extra"}.issubset(bundle_repos):
        fail("OFFLINE-BUNDLE.json: faltan core/extra")
    config = bundle["config"]
    if not isinstance(config, dict) or set(config) != {"directory", "files"}:
        fail("OFFLINE-BUNDLE.json: config invalido")
    if config["directory"] != "config":
        fail("OFFLINE-BUNDLE.json: config.directory debe ser config")
    config_by_role: dict[str, dict] = {}
    expected_roles = {"pacman-conf": "config/pacman.conf", "mirrorlist": "config/mirrorlist.conf", "keyring-config": "config/keyring.conf"}
    for entry in config["files"]:
        if not isinstance(entry, dict) or set(entry) != {"path", "role", "sha256"}:
            fail("OFFLINE-BUNDLE.json: config.files[] invalido")
        role = entry["role"]
        if role in config_by_role:
            fail("OFFLINE-BUNDLE.json: rol de config duplicado")
        if role == "verification-report":
            if entry["path"] != "config/verification.json":
                fail("OFFLINE-BUNDLE.json: ruta de verification-report invalida")
        elif role in expected_roles:
            if entry["path"] != expected_roles[role]:
                fail(f"OFFLINE-BUNDLE.json: ruta invalida para {role}")
        else:
            fail(f"OFFLINE-BUNDLE.json: rol de config no permitido: {role!r}")
        require_hex64(entry["sha256"], f"OFFLINE-BUNDLE.json: config {role} sha256 invalido")
        config_by_role[role] = entry
    for role in expected_roles:
        if role not in config_by_role:
            fail(f"OFFLINE-BUNDLE.json: falta config {role}")
    report = bundle["verification_report"]
    if not isinstance(report, dict) or set(report) != {"used", "path", "sha256"}:
        fail("OFFLINE-BUNDLE.json: verification_report invalido")
    if not isinstance(report["used"], bool):
        fail("OFFLINE-BUNDLE.json: verification_report.used debe ser booleano")
    if report["used"]:
        if report["path"] != "config/verification.json":
            fail("OFFLINE-BUNDLE.json: verification_report.path invalido")
        require_hex64(report["sha256"], "OFFLINE-BUNDLE.json: verification_report.sha256 invalido")
        if "verification-report" not in config_by_role or config_by_role["verification-report"]["sha256"] != report["sha256"]:
            fail("OFFLINE-BUNDLE.json: verification_report no coincide con config.files")
    else:
        if report["path"] is not None or report["sha256"] is not None:
            fail("OFFLINE-BUNDLE.json: used=false exige path/sha256 null")
        if "verification-report" in config_by_role:
            fail("OFFLINE-BUNDLE.json: used=false no admite verification-report")
    provenance = bundle["provenance"]
    if not isinstance(provenance, dict) or set(provenance) != {
        "source_kind",
        "captured_at_utc",
        "snapshot_base_url",
        "generated_at_utc",
        "generator",
    }:
        fail("OFFLINE-BUNDLE.json: provenance invalido")
    require_nonempty_str(provenance["source_kind"], "OFFLINE-BUNDLE.json.provenance.source_kind")
    require_nonempty_str(provenance["generator"], "OFFLINE-BUNDLE.json.provenance.generator", allow_spaces=True)
    parse_utc(provenance["captured_at_utc"], "OFFLINE-BUNDLE.json.provenance.captured_at_utc")
    parse_utc(provenance["generated_at_utc"], "OFFLINE-BUNDLE.json.provenance.generated_at_utc")
    base_url = provenance["snapshot_base_url"]
    if (
        not isinstance(base_url, str)
        or not base_url.strip()
        or any(ch.isspace() or ord(ch) < 32 for ch in base_url)
        or has_placeholder(base_url)
    ):
        fail("OFFLINE-BUNDLE.json: provenance.snapshot_base_url invalido")

    lock_path = root / "arch-snapshot.lock"
    lock, lock_raw = load_json_strict(lock_path, "arch-snapshot.lock")
    lock_sha_actual = sha256_bytes(lock_raw)
    if lock_sha_actual != lock_sha_expected:
        fail("arch-snapshot.lock: sha256 no coincide con OFFLINE-BUNDLE.json.lock.sha256")
    lock_info = validate_lock_schema(lock, "arch-snapshot.lock", expected_id, expected_domain)
    if lock_info["snapshot_base_url"] is not None and lock_info["snapshot_base_url"] != provenance["snapshot_base_url"]:
        fail("OFFLINE-BUNDLE.json: provenance.snapshot_base_url no coincide con el lock")

    snapshot_dir = root / "snapshot"
    snapshot_info = validate_snapshot(snapshot_dir, lock_info, "bundle/snapshot")
    if snapshot_info["manifest_sha"] != snapshot["manifest"]["sha256"]:
        fail("OFFLINE-BUNDLE.json: snapshot.manifest.sha256 no coincide con el archivo")
    if snapshot_info["checksums_sha"] != snapshot["checksums"]["sha256"]:
        fail("OFFLINE-BUNDLE.json: snapshot.checksums.sha256 no coincide con el archivo")
    if set(snapshot_info["repos"]) != set(bundle_repos):
        fail("OFFLINE-BUNDLE.json: repositorios no coinciden con ARCH-SNAPSHOT.json")
    for name, entry in snapshot_info["repos"].items():
        if bundle_repos[name]["db_sha256"] != entry["db_sha256"]:
            fail(f"OFFLINE-BUNDLE.json: db_sha256 de {name} no coincide")
    if snapshot_info["captured_at_utc"] != provenance["captured_at_utc"]:
        fail("OFFLINE-BUNDLE.json: captured_at_utc no coincide con ARCH-SNAPSHOT.json")
    if snapshot_info["source_kind"] is not None and snapshot_info["source_kind"] != provenance["source_kind"]:
        fail("OFFLINE-BUNDLE.json: source_kind no coincide con ARCH-SNAPSHOT.json")
    if lock_info["offline_bundle"]["includes_package_files"] and snapshot_info["packages_count"] == 0:
        fail("arch-snapshot.lock: includes_package_files=true exige packages no vacio")
    if snapshot["manifest"].get("sha256") != snapshot_info["manifest_sha"]:
        fail("OFFLINE-BUNDLE.json: snapshot.manifest.sha256 no coincide con el archivo")
    if snapshot["checksums"].get("sha256") != snapshot_info["checksums_sha"]:
        fail("OFFLINE-BUNDLE.json: snapshot.checksums.sha256 no coincide con el archivo")

    config_dir = root / "config"
    for role, entry in config_by_role.items():
        path = root / entry["path"]
        if path.is_symlink() or not path.is_file():
            fail(f"config: falta archivo regular {entry['path']}")
        if sha256_file(path) != entry["sha256"]:
            fail(f"config: checksum no coincide: {entry['path']}")
    pacman_raw = (root / config_by_role["pacman-conf"]["path"]).read_bytes()
    pacman_info = validate_pacman_conf_bytes(pacman_raw, snapshot_dir, snapshot_info["checksums"])
    mirror_raw = (root / config_by_role["mirrorlist"]["path"]).read_bytes()
    validate_mirrorlist_bytes(mirror_raw, pacman_info["repo_names"], snapshot_dir, snapshot_info["checksums"])
    keyring_obj, _ = load_json_strict(root / config_by_role["keyring-config"]["path"], "config/keyring.conf")
    validate_keyring_config_obj(keyring_obj, snapshot_info, str(pacman_info["options"]["gpgdir"]))
    if report["used"]:
        report_obj, _ = load_json_strict(root / config_by_role["verification-report"]["path"], "config/verification.json")
        validate_previous_report_obj(report_obj, expected_id, lock_sha_actual)
    actual_files = walk_regular_tree(root, "bundle")
    expected_files = {"OFFLINE-BUNDLE.json", "arch-snapshot.lock"}
    expected_files |= {f"snapshot/{rel}" for rel in snapshot_info["actual_files"]}
    expected_files |= {entry["path"] for entry in config_by_role.values()}
    missing = sorted(expected_files - actual_files)
    if missing:
        fail(f"bundle: falta archivo declarado: {missing[0]}")
    extra = sorted(actual_files - expected_files)
    if extra:
        fail(f"bundle: archivo extra no declarado: {extra[0]}")
    return {
        "lock_sha256": sha256_bytes(lock_raw),
        "manifest_sha256": snapshot_info["manifest_sha"],
        "checksums_sha256": snapshot_info["checksums_sha"],
        "bundle_sha256": sha256_bytes(bundle_raw),
        "snapshot_files": len(snapshot_info["actual_files"]),
        "config_files": len(config_by_role),
        "packages": snapshot_info["packages_count"],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Exporta un bundle offline de snapshot Arch Zankouria (contrato offline snapshot v1.0)."
    )
    parser.add_argument("--snapshot-dir", required=True, help="snapshot Arch verificado (sin pacman.conf)")
    parser.add_argument("--lock", required=True, help="arch-snapshot.lock de entrada (esquema D)")
    parser.add_argument("--pacman-conf", required=True, help="pacman.conf renderizado y valido para el snapshot")
    parser.add_argument("--trust-domain", required=True, help="zankouria-test o zankouria-production")
    parser.add_argument("--output", required=True, help="directorio nuevo del bundle offline")
    parser.add_argument(
        "--generated-at-utc",
        help="timestamp RFC3339 UTC Z para provenance.generated_at_utc (por defecto: ahora UTC)",
    )
    parser.add_argument(
        "--verification-report",
        help="reporte experimental v1 previo para config/verification.json (opcional)",
    )
    args = parser.parse_args(argv)

    if args.trust_domain not in ALLOWED_DOMAINS:
        fail(f"--trust-domain invalido: {args.trust_domain!r} (solo zankouria-test|zankouria-production)")

    snapshot_dir = Path(args.snapshot_dir)
    lock_path = Path(args.lock)
    pacman_path = Path(args.pacman_conf)
    output = Path(args.output)
    if snapshot_dir.is_symlink() or not snapshot_dir.is_dir():
        fail(f"--snapshot-dir no es directorio regular: {snapshot_dir}")
    snapshot_dir = snapshot_dir.resolve()
    for path, label in ((lock_path, "--lock"), (pacman_path, "--pacman-conf")):
        try:
            info = path.lstat()
        except OSError as exc:
            fail(f"{label} no existe: {path}: {exc}")
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
            fail(f"{label} debe ser archivo regular no symlink: {path}")
    lock_path = lock_path.resolve()
    pacman_path = pacman_path.resolve()
    output_abs = Path(os.path.abspath(output))
    if output.exists() or output.is_symlink():
        fail(f"--output ya existe; se rechaza sobrescribir: {output}")
    for src, label in ((snapshot_dir, "snapshot"), (lock_path, "lock"), (pacman_path, "pacman.conf")):
        if output_abs == src or str(output_abs).startswith(str(src) + os.sep):
            fail(f"--output no puede estar dentro de {label}: {output}")
    output_parent = output_abs.parent
    if output_parent.exists() and (output_parent.is_symlink() or not output_parent.is_dir()):
        fail(f"el directorio padre de --output no es directorio regular: {output_parent}")

    lock, lock_raw = load_json_strict(lock_path, "arch-snapshot.lock")
    lock_info = validate_lock_schema(lock, "arch-snapshot.lock", expected_domain=args.trust_domain)
    snapshot_info = validate_snapshot(snapshot_dir, lock_info, "snapshot")
    pacman_raw = pacman_path.read_bytes()
    pacman_info = validate_pacman_conf_bytes(pacman_raw, snapshot_dir, snapshot_info["checksums"])

    if args.generated_at_utc is not None:
        generated_at = args.generated_at_utc
        parse_utc(generated_at, "--generated-at-utc")
    else:
        generated_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    now = dt.datetime.now(dt.timezone.utc)
    generated_dt = parse_utc(generated_at, "--generated-at-utc")
    if generated_dt > now + dt.timedelta(seconds=300):
        fail("--generated-at-utc no puede estar en el futuro")

    verification_report_obj = None
    verification_report_raw = None
    verification_used = False
    if args.verification_report is not None:
        report_path = Path(args.verification_report)
        try:
            info = report_path.lstat()
        except OSError as exc:
            fail(f"--verification-report no existe: {report_path}: {exc}")
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
            fail(f"--verification-report debe ser archivo regular no symlink: {report_path}")
        verification_report_obj, verification_report_raw = load_json_strict(
            report_path, "verification-report"
        )
        validate_previous_report_obj(
            verification_report_obj,
            lock_info["arch_snapshot_id"],
            sha256_bytes(lock_raw),
        )
        verification_used = True

    source_kind = snapshot_info["source_kind"] or "unspecified"
    source_base_url = snapshot_info["manifest_source_base_url"]
    snapshot_base_url = lock_info["snapshot_base_url"] or source_base_url or "file:///arch-snapshot"
    require_nonempty_str(snapshot_base_url, "provenance.snapshot_base_url")
    if any(ch.isspace() or ord(ch) < 32 for ch in snapshot_base_url) or has_placeholder(snapshot_base_url):
        fail("provenance.snapshot_base_url no puede contener espacios/placeholders")

    mirrorlist_raw = build_mirrorlist(pacman_info["repo_names"])
    keyring_config_obj = build_keyring_config(snapshot_info, str(pacman_info["options"]["gpgdir"]))
    keyring_config_raw = canonical_json(keyring_config_obj)

    output_parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(
        tempfile.mkdtemp(prefix=f".{output_abs.name}.tmp-", dir=str(output_parent))
    )
    try:
        os.chmod(tmp_dir, 0o755)
        tmp_snapshot = tmp_dir / "snapshot"
        tmp_config = tmp_dir / "config"
        tmp_snapshot.mkdir(mode=0o755)
        tmp_config.mkdir(mode=0o755)
        for rel in sorted(snapshot_info["actual_files"]):
            src = snapshot_dir / rel
            dst = tmp_snapshot / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            os.chmod(dst, 0o644)
        (tmp_config / "pacman.conf").write_bytes(pacman_raw)
        os.chmod(tmp_config / "pacman.conf", 0o644)
        (tmp_config / "mirrorlist.conf").write_bytes(mirrorlist_raw)
        os.chmod(tmp_config / "mirrorlist.conf", 0o644)
        (tmp_config / "keyring.conf").write_bytes(keyring_config_raw)
        os.chmod(tmp_config / "keyring.conf", 0o644)
        config_files = [
            {
                "path": "config/pacman.conf",
                "role": "pacman-conf",
                "sha256": sha256_bytes(pacman_raw),
            },
            {
                "path": "config/mirrorlist.conf",
                "role": "mirrorlist",
                "sha256": sha256_bytes(mirrorlist_raw),
            },
            {
                "path": "config/keyring.conf",
                "role": "keyring-config",
                "sha256": sha256_bytes(keyring_config_raw),
            },
        ]
        verification_report_field = {"used": False, "path": None, "sha256": None}
        if verification_used:
            assert verification_report_raw is not None
            (tmp_config / "verification.json").write_bytes(verification_report_raw)
            os.chmod(tmp_config / "verification.json", 0o644)
            report_sha = sha256_bytes(verification_report_raw)
            config_files.append(
                {
                    "path": "config/verification.json",
                    "role": "verification-report",
                    "sha256": report_sha,
                }
            )
            verification_report_field = {
                "used": True,
                "path": "config/verification.json",
                "sha256": report_sha,
            }
        repositories = [
            {
                "name": name,
                "db_path": f"snapshot/repos/{name}/os/x86_64/{name}.db",
                "db_sha256": snapshot_info["repos"][name]["db_sha256"],
            }
            for name in sorted(snapshot_info["repos"])
        ]
        lock_sha = sha256_bytes(lock_raw)
        bundle_obj = {
            "schema_version": "1.0",
            "kind": "zankouria.offline-snapshot-bundle",
            "arch_snapshot_id": lock_info["arch_snapshot_id"],
            "trust_domain": lock_info["trust_domain"],
            "lock": {"path": "arch-snapshot.lock", "sha256": lock_sha},
            "snapshot": {
                "directory": "snapshot",
                "manifest": {
                    "path": "snapshot/ARCH-SNAPSHOT.json",
                    "sha256": snapshot_info["manifest_sha"],
                },
                "checksums": {
                    "path": "snapshot/checksums.sha256",
                    "sha256": snapshot_info["checksums_sha"],
                },
                "repositories": repositories,
            },
            "config": {"directory": "config", "files": config_files},
            "provenance": {
                "source_kind": source_kind,
                "captured_at_utc": snapshot_info["captured_at_utc"],
                "snapshot_base_url": snapshot_base_url,
                "generated_at_utc": generated_at,
                "generator": GENERATOR,
            },
            "verification_report": verification_report_field,
        }
        bundle_raw = canonical_json(bundle_obj)
        (tmp_dir / "OFFLINE-BUNDLE.json").write_bytes(bundle_raw)
        os.chmod(tmp_dir / "OFFLINE-BUNDLE.json", 0o644)
        # El lock validado ya fija manifest/checksums reales; se conservan sus
        # bytes exactos para no introducir un ciclo con verification_report.
        (tmp_dir / "arch-snapshot.lock").write_bytes(lock_raw)
        os.chmod(tmp_dir / "arch-snapshot.lock", 0o644)

        result = validate_bundle_dir(
            tmp_dir,
            lock_info["arch_snapshot_id"],
            lock_info["trust_domain"],
        )
        if verification_used:
            # El reporte previo debe apuntar al lock real del bundle si se usa;
            # se valida tras escribir el lock definitivo.
            report_obj, _ = load_json_strict(
                tmp_dir / "config" / "verification.json", "config/verification.json"
            )
            validate_previous_report_obj(
                report_obj,
                lock_info["arch_snapshot_id"],
                result["lock_sha256"],
            )
        os.rename(tmp_dir, output_abs)
    except BaseException:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise

    print(
        "OK offline-bundle: "
        f"path={output_abs} snapshot_id={lock_info['arch_snapshot_id']} "
        f"trust_domain={lock_info['trust_domain']} "
        f"bundle_sha256={result['bundle_sha256']} lock_sha256={result['lock_sha256']} "
        f"manifest_sha256={result['manifest_sha256']} "
        f"checksums_sha256={result['checksums_sha256']} "
        f"snapshot_files={result['snapshot_files']} config_files={result['config_files']} "
        f"packages={result['packages']}"
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        sys.exit(1)
PY
