#!/usr/bin/env python3
"""Inventario canónico y verificación exacta de los inputs de build.

Representación canónica: JSON UTF-8 sin BOM, claves ordenadas, separadores
compactos (',', ':'), sin whitespace extra, enteros/cadenas/listas/objetos.
El SHA-256 se calcula sobre los bytes exactos de esa representación.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path

HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
ARCHIVE_RE = re.compile(
    r"\.(tar(?:\.[A-Za-z0-9]+)?|tgz|tbz2?|txz|zip|7z|gz|xz|zst|bz2)$"
)


class InputsError(Exception):
    pass


def fail(message: str) -> None:
    print(f"STOP: {message}", file=sys.stderr)
    raise SystemExit(1)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_bytes(value) -> bytes:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        fail(f"no se pudo serializar JSON canónico: {exc}")
    raise AssertionError("unreachable")


def reject_constant(token: str):
    raise ValueError(f"constante JSON no permitida: {token}")


def reject_float(token: str):
    raise ValueError(f"número no entero no permitido: {token}")


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"clave duplicada: {key}")
        result[key] = value
    return result


def load_json_strict_bytes(raw: bytes, label: str):
    if raw.startswith(b"\xef\xbb\xbf"):
        fail(f"{label}: BOM UTF-8 no permitido")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        fail(f"{label}: UTF-8 inválido: {exc}")
    try:
        return json.loads(
            text,
            object_pairs_hook=no_duplicates,
            parse_constant=reject_constant,
            parse_float=reject_float,
        )
    except ValueError as exc:
        fail(f"{label}: JSON inválido: {exc}")
    raise AssertionError("unreachable")


def load_json_strict_file(path: Path, label: str):
    try:
        raw = path.read_bytes()
    except OSError as exc:
        fail(f"{label}: no se puede leer {path}: {exc}")
    return load_json_strict_bytes(raw, label)


def walk_regular_files(root: Path, label: str) -> dict[str, Path]:
    if not root.is_dir():
        fail(f"{label}: no es directorio: {root}")
    if root.is_symlink():
        fail(f"{label}: el directorio no puede ser symlink: {root}")
    files: dict[str, Path] = {}
    for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        current = Path(dirpath)
        for dirname in dirnames:
            candidate = current / dirname
            info = candidate.lstat()
            if stat.S_ISLNK(info.st_mode):
                fail(f"{label}: enlace simbólico no permitido: {candidate.relative_to(root)}")
            if not stat.S_ISDIR(info.st_mode):
                fail(f"{label}: entrada no regular: {candidate.relative_to(root)}")
        for filename in filenames:
            candidate = current / filename
            rel = candidate.relative_to(root).as_posix()
            info = candidate.lstat()
            if stat.S_ISLNK(info.st_mode):
                fail(f"{label}: enlace simbólico no permitido: {rel}")
            if not stat.S_ISREG(info.st_mode):
                fail(f"{label}: archivo no regular: {rel}")
            files[rel] = candidate
    return files


def validate_rel_path(value: str, label: str) -> str:
    if not isinstance(value, str) or not value:
        fail(f"{label}: ruta vacía o no textual")
    if "\\" in value or value.startswith("/") or value.endswith("/"):
        fail(f"{label}: ruta no relativa/segura: {value!r}")
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        fail(f"{label}: componente de ruta no seguro: {value!r}")
    return value


SOURCE_PREFIXES = (
    "sources/zankouria-packages/",
    "sources/zankouria-branding/",
    "sources/upstream-cache/",
)
CONFIG_KINDS = {
    "config/dependencies.lock": "dependencies_lock",
    "config/arch-snapshot.lock": "snapshot_lock",
    "config/pacman.conf": "pacman_conf",
    "config/verify-arch-snapshot.sha256": "verifier_pin",
    "verifier/verify-arch-snapshot": "verifier",
}
SNAPSHOT_CONFIG_PATHS = {
    "config/arch-snapshot.lock",
    "config/pacman.conf",
    "config/verify-arch-snapshot.sha256",
    "verifier/verify-arch-snapshot",
}
DEV_PUBLIC_KEY_REL = (
    "sources/zankouria-packages/packages/keyring/zankouria-keyring/zankouria-dev.gpg"
)


def classify_path(rel: str, mode: str) -> str:
    if rel in CONFIG_KINDS:
        if mode != "snapshot-experimental" and rel in SNAPSHOT_CONFIG_PATHS:
            fail(f"{mode} no admite inputs de snapshot: {rel}")
        return CONFIG_KINDS[rel]
    if rel.startswith(SOURCE_PREFIXES):
        name = rel.rsplit("/", 1)[-1]
        if name == "zankouria-dev.gpg":
            if rel != DEV_PUBLIC_KEY_REL:
                fail(f"clave dev fuera de la ruta declarada: {rel}")
            return "dev_public_key"
        if name == "PKGBUILD":
            return "pkgbuild"
        if name.endswith((".patch", ".diff")):
            return "patch"
        if ARCHIVE_RE.search(name):
            return "source_archive"
        return "source_file"
    fail(f"input no declarado o no permitido: {rel}")
    raise AssertionError("unreachable")


def require_hex64(value: str | None, label: str) -> str:
    if not isinstance(value, str) or not HEX64_RE.fullmatch(value):
        fail(f"{label}: se esperaba SHA-256 hex de 64 caracteres")
    return value


def require_sha40(value: str | None, label: str) -> str:
    if not isinstance(value, str) or not SHA40_RE.fullmatch(value):
        fail(f"{label}: se esperaba commit SHA de 40 hex")
    return value


def env_value(name: str, required: bool = True) -> str | None:
    value = os.environ.get(name)
    if required and (value is None or value == ""):
        fail(f"falta variable de entorno {name}")
    return value


def cmd_create(args) -> None:
    inputs_dir = Path(args.inputs)
    output = Path(args.output)
    mode = env_value("ZK_BI_MODE")
    if mode not in {"rolling-experimental", "snapshot-experimental"}:
        fail(f"modo no soportado en build-inputs: {mode!r}")

    files = walk_regular_files(inputs_dir, "inputs de build")
    if not files:
        fail("inputs de build vacío")
    entries = []
    for rel in sorted(files):
        validate_rel_path(rel, "inputs de build")
        path = files[rel]
        entries.append(
            {
                "path": rel,
                "kind": classify_path(rel, mode),
                "sha256": sha256_file(path),
                "size_bytes": path.stat().st_size,
            }
        )
    entries_by_path = {entry["path"]: entry for entry in entries}
    if "config/dependencies.lock" not in entries_by_path:
        fail("inputs de build: falta config/dependencies.lock")
    if mode == "snapshot-experimental":
        missing_config = sorted(SNAPSHOT_CONFIG_PATHS - set(entries_by_path))
        if missing_config:
            fail(
                "inputs de build: faltan inputs de snapshot obligatorios: "
                + ", ".join(missing_config)
            )
    else:
        unexpected_config = sorted(
            p for p in SNAPSHOT_CONFIG_PATHS if p in entries_by_path
        )
        if unexpected_config:
            fail(
                "inputs de build: rolling-experimental no admite inputs de snapshot: "
                + ", ".join(unexpected_config)
            )

    external = {
        "dependencies_lock_sha256": require_hex64(
            env_value("ZK_BI_DEPS_LOCK_SHA"), "dependencies_lock_sha256"
        ),
        "zankouria_packages_commit": require_sha40(
            env_value("ZK_BI_PACKAGES_COMMIT"), "zankouria_packages_commit"
        ),
        "zankouria_branding_commit": require_sha40(
            env_value("ZK_BI_BRANDING_COMMIT"), "zankouria_branding_commit"
        ),
        "builder_image": {
            "ref": env_value("ZK_BI_BUILDER_IMAGE_REF"),
            "digest": env_value("ZK_BI_BUILDER_IMAGE_DIGEST", required=False) or None,
        },
        "builder_scripts": load_json_strict_bytes(
            env_value("ZK_BI_BUILDER_SCRIPTS").encode("utf-8"),
            "builder_scripts",
        ),
        "snapshot": None,
        "verifier": None,
    }
    if not isinstance(external["builder_scripts"], dict) or not external["builder_scripts"]:
        fail("builder_scripts debe ser objeto JSON no vacío")
    for key, value in external["builder_scripts"].items():
        require_hex64(value, f"builder_scripts.{key}")

    if mode == "snapshot-experimental":
        external["snapshot"] = {
            "arch_snapshot_id": env_value("ZK_BI_SNAPSHOT_ID"),
            "lock_sha256": require_hex64(
                env_value("ZK_BI_SNAPSHOT_LOCK_SHA256"), "snapshot.lock_sha256"
            ),
            "manifest_sha256": require_hex64(
                env_value("ZK_BI_SNAPSHOT_MANIFEST_SHA256"), "snapshot.manifest_sha256"
            ),
            "checksums_sha256": require_hex64(
                env_value("ZK_BI_SNAPSHOT_CHECKSUMS_SHA256"), "snapshot.checksums_sha256"
            ),
            "pacman_conf_sha256": require_hex64(
                env_value("ZK_BI_SNAPSHOT_PACMAN_CONF_SHA256"),
                "snapshot.pacman_conf_sha256",
            ),
            "keyring": {
                "package": "archlinux-keyring",
                "version": env_value("ZK_BI_SNAPSHOT_KEYRING_VERSION"),
                "extracted_directory": env_value(
                    "ZK_BI_SNAPSHOT_KEYRING_DIRECTORY"
                ),
                "archlinux_gpg_sha256": require_hex64(
                    env_value("ZK_BI_SNAPSHOT_KEYRING_GPG_SHA256"),
                    "snapshot.keyring.archlinux_gpg_sha256",
                ),
                "archlinux_trusted_sha256": require_hex64(
                    env_value("ZK_BI_SNAPSHOT_KEYRING_TRUSTED_SHA256"),
                    "snapshot.keyring.archlinux_trusted_sha256",
                ),
                "archlinux_revoked_sha256": require_hex64(
                    env_value("ZK_BI_SNAPSHOT_KEYRING_REVOKED_SHA256"),
                    "snapshot.keyring.archlinux_revoked_sha256",
                ),
            },
        }
        external["verifier"] = {
            "name": "verify-arch-snapshot",
            "sha256": require_hex64(
                env_value("ZK_BI_VERIFIER_SHA256"), "verifier.sha256"
            ),
            "pin_expected_sha256": require_hex64(
                env_value("ZK_BI_VERIFIER_PIN_VALUE"), "verifier.pin_expected_sha256"
            ),
            "pin_file_sha256": require_hex64(
                env_value("ZK_BI_VERIFIER_PIN_FILE_SHA256"),
                "verifier.pin_file_sha256",
            ),
        }
    else:
        for key in (
            "ZK_BI_SNAPSHOT_ID",
            "ZK_BI_VERIFIER_SHA256",
            "ZK_BI_VERIFIER_PIN_VALUE",
        ):
            if os.environ.get(key):
                fail(f"rolling-experimental no admite {key}")

    manifest = {
        "schema_version": 1,
        "mode": mode,
        "inputs": entries,
        "external_inputs": external,
    }
    payload = canonical_bytes(manifest)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(payload)
    print(
        f"OK build-inputs: {len(entries)} archivos, "
        f"sha256={hashlib.sha256(payload).hexdigest()}"
    )


def load_manifest(path: Path) -> tuple[dict, bytes]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        fail(f"build-inputs.json ilegible: {exc}")
    manifest = load_json_strict_bytes(raw, "build-inputs.json")
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        fail("build-inputs.json: schema_version debe ser 1")
    mode = manifest.get("mode")
    if mode not in {"rolling-experimental", "snapshot-experimental"}:
        fail(f"build-inputs.json: mode inválido: {mode!r}")
    entries = manifest.get("inputs")
    if not isinstance(entries, list) or not entries:
        fail("build-inputs.json: inputs debe ser lista no vacía")
    seen = set()
    previous = None
    for index, entry in enumerate(entries):
        label = f"build-inputs.json inputs[{index}]"
        if not isinstance(entry, dict) or set(entry) != {
            "path",
            "kind",
            "sha256",
            "size_bytes",
        }:
            fail(f"{label}: claves exactas path/kind/sha256/size_bytes")
        rel = validate_rel_path(entry["path"], label)
        if rel in seen:
            fail(f"{label}: ruta duplicada: {rel}")
        if previous is not None and rel < previous:
            fail("build-inputs.json: inputs no está ordenado por path")
        previous = rel
        seen.add(rel)
        require_hex64(entry["sha256"], f"{label}.sha256")
        if isinstance(entry["size_bytes"], bool) or not isinstance(
            entry["size_bytes"], int
        ) or entry["size_bytes"] < 0:
            fail(f"{label}.size_bytes inválido")
        if not isinstance(entry["kind"], str) or not entry["kind"]:
            fail(f"{label}.kind inválido")
        expected_kind = classify_path(rel, mode)
        if entry["kind"] != expected_kind:
            fail(
                f"{label}.kind={entry['kind']!r} no coincide con el input declarado "
                f"({expected_kind})"
            )
    if "config/dependencies.lock" not in seen:
        fail("build-inputs.json: falta config/dependencies.lock")
    if mode == "snapshot-experimental":
        missing_config = sorted(SNAPSHOT_CONFIG_PATHS - seen)
        if missing_config:
            fail(
                "build-inputs.json: faltan inputs de snapshot obligatorios: "
                + ", ".join(missing_config)
            )
    else:
        unexpected_config = sorted(p for p in SNAPSHOT_CONFIG_PATHS if p in seen)
        if unexpected_config:
            fail(
                "build-inputs.json: rolling-experimental no admite inputs de snapshot: "
                + ", ".join(unexpected_config)
            )
    return manifest, raw


def compare_files(
    declared: dict[str, dict], actual: dict[str, Path], prefix_label: str
) -> None:
    missing = sorted(set(declared) - set(actual))
    extra = sorted(set(actual) - set(declared))
    altered = []
    for rel in sorted(set(declared) & set(actual)):
        entry = declared[rel]
        path = actual[rel]
        size = path.stat().st_size
        digest = sha256_file(path)
        if size != entry["size_bytes"] or digest != entry["sha256"]:
            altered.append(rel)
    if missing:
        fail(f"{prefix_label}: input faltante: {missing[0]}")
    if extra:
        fail(f"{prefix_label}: input extra: {extra[0]}")
    if altered:
        fail(f"{prefix_label}: input alterado: {altered[0]}")


def cmd_verify(args) -> None:
    manifest_path = Path(args.manifest)
    manifest, raw = load_manifest(manifest_path)
    if args.expected_sha256:
        require_hex64(args.expected_sha256, "--expected-sha256")
        actual = hashlib.sha256(raw).hexdigest()
        if actual != args.expected_sha256:
            fail(
                f"build-inputs.json alterado: sha256={actual} != {args.expected_sha256}"
            )
    declared = {entry["path"]: entry for entry in manifest["inputs"]}
    actual = walk_regular_files(Path(args.inputs), "inputs de build")
    compare_files(declared, actual, "inputs de build")
    print(f"OK build-inputs verify: {len(declared)} archivos exactos")


def cmd_verify_tree(args) -> None:
    manifest, _ = load_manifest(Path(args.manifest))
    prefix = validate_rel_path(args.prefix.rstrip("/"), "--prefix")
    declared = {}
    for entry in manifest["inputs"]:
        path = entry["path"]
        if path.startswith(prefix + "/"):
            rel = path[len(prefix) + 1 :]
            declared[rel] = entry
    if not declared:
        fail(f"build-inputs.json: no hay inputs declarados bajo {prefix}")
    actual = walk_regular_files(Path(args.dir), f"staging {prefix}")
    compare_files(declared, actual, f"staging {prefix}")
    print(f"OK build-inputs verify-tree: {prefix} ({len(declared)} archivos)")


def cmd_finalize(args) -> None:
    manifest_path = Path(args.manifest)
    manifest, raw = load_manifest(manifest_path)
    expected = args.expected_host_sha256
    if expected:
        require_hex64(expected, "--expected-host-sha256")
        actual = hashlib.sha256(raw).hexdigest()
        if actual != expected:
            fail(
                f"build-inputs.json host alterado: sha256={actual} != {expected}"
            )
    container = load_json_strict_file(Path(args.container_json), "container-inputs.json")
    if not isinstance(container, dict):
        fail("container-inputs.json debe ser objeto JSON")
    if "container_inputs" in manifest:
        fail("build-inputs.json ya contiene container_inputs")
    output = Path(args.output)
    if output.resolve() == manifest_path.resolve():
        fail("no se puede sobrescribir el manifiesto host verificado")
    final_manifest = dict(manifest)
    final_manifest["container_inputs"] = container
    payload = canonical_bytes(final_manifest)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(payload)
    print(hashlib.sha256(payload).hexdigest())


def cmd_verify_final(args) -> None:
    host_path = Path(args.host_manifest)
    final_path = Path(args.final_manifest)
    host_manifest, host_raw = load_manifest(host_path)
    require_hex64(args.expected_host_sha256, "--expected-host-sha256")
    host_actual = hashlib.sha256(host_raw).hexdigest()
    if host_actual != args.expected_host_sha256:
        fail(
            f"build-inputs host alterado: sha256={host_actual} != {args.expected_host_sha256}"
        )
    try:
        final_raw = final_path.read_bytes()
    except OSError as exc:
        fail(f"build-inputs.json final ilegible: {exc}")
    final_manifest = load_json_strict_bytes(final_raw, "build-inputs.json final")
    if not isinstance(final_manifest, dict):
        fail("build-inputs.json final debe ser objeto JSON")
    require_hex64(args.expected_final_sha256, "--expected-final-sha256")
    final_actual = hashlib.sha256(final_raw).hexdigest()
    if final_actual != args.expected_final_sha256:
        fail(
            f"build-inputs.json final alterado: sha256={final_actual} != {args.expected_final_sha256}"
        )
    if final_raw != canonical_bytes(final_manifest):
        fail("build-inputs.json final no está en representación canónica")
    if set(final_manifest) != set(host_manifest) | {"container_inputs"}:
        fail("build-inputs.json final no es host + container_inputs exactos")
    for key, value in host_manifest.items():
        if final_manifest.get(key) != value:
            fail(f"build-inputs.json final diverge del manifiesto host en {key}")
    container = final_manifest.get("container_inputs")
    if not isinstance(container, dict) or not container:
        fail("build-inputs.json final sin container_inputs válido")
    print(
        f"OK build-inputs verify-final: host={host_actual} final={final_actual} "
        f"container_keys={len(container)}"
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_create = sub.add_parser("create")
    p_create.add_argument("--inputs", required=True)
    p_create.add_argument("--output", required=True)
    p_create.set_defaults(func=cmd_create)

    p_verify = sub.add_parser("verify")
    p_verify.add_argument("--inputs", required=True)
    p_verify.add_argument("--manifest", required=True)
    p_verify.add_argument("--expected-sha256")
    p_verify.set_defaults(func=cmd_verify)

    p_tree = sub.add_parser("verify-tree")
    p_tree.add_argument("--manifest", required=True)
    p_tree.add_argument("--prefix", required=True)
    p_tree.add_argument("--dir", required=True)
    p_tree.set_defaults(func=cmd_verify_tree)

    p_fin = sub.add_parser("finalize")
    p_fin.add_argument("--manifest", required=True)
    p_fin.add_argument("--container-json", required=True)
    p_fin.add_argument("--output", required=True)
    p_fin.add_argument("--expected-host-sha256")
    p_fin.set_defaults(func=cmd_finalize)

    p_vfin = sub.add_parser("verify-final")
    p_vfin.add_argument("--host-manifest", required=True)
    p_vfin.add_argument("--final-manifest", required=True)
    p_vfin.add_argument("--expected-host-sha256", required=True)
    p_vfin.add_argument("--expected-final-sha256", required=True)
    p_vfin.set_defaults(func=cmd_verify_final)

    args = parser.parse_args(argv)
    try:
        args.func(args)
    except InputsError as exc:
        fail(str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
