#!/usr/bin/env python3
"""Comprueba de forma cerrada que un snapshot experimental contiene la clausura
de dependencias runtime/build de los paquetes Zankouria actuales, las
herramientas del builder y Firefox como navegador predeterminado Base.

Lee el manifiesto y las DBs core/extra del snapshot, resuelve dependecias de
los PKGBUILD (depends/makedepends/checkdepends; no optdepends) y el cierre de
Firefox contra las DBs y exige que cada paquete de la clausura este declarado en el manifiesto con
fichero y firma coherentes con la DB. No usa red, no ejecuta gpg y no escribe
en el snapshot. No sustituye a verify-arch-snapshot (hashes/firmas/DBs): es un
check de completitud complementario y experimental, no un gate de release.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tarfile
from pathlib import Path

FIXED_BUILDER_ROOTS = (
    "base",
    "base-devel",
    "devtools",
    "dbus",
    "namcap",
    "btrfs-progs",
    "libarchive",
    "python",
    "archlinux-keyring",
)
REQUIRED_RUNTIME_ROOTS = ("firefox",)
REQUIRED_REPOS = ("core", "extra")
SAFE_COMPONENT = re.compile(r"^[A-Za-z0-9@._+-]+$")
SAFE_FILENAME = re.compile(r"^[A-Za-z0-9@._+:-]+$")
DEP_NAME = re.compile(r"^([A-Za-z0-9][A-Za-z0-9@._+-]*)")


class ClosureError(Exception):
    pass


def fail(message: str) -> None:
    raise ClosureError(message)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require_regular_file(path: Path, label: str) -> None:
    try:
        info = path.lstat()
    except OSError as exc:
        fail(f"{label}: no se puede leer {path}: {exc}")
    if stat.S_ISLNK(info.st_mode):
        fail(f"{label}: enlace simbolico no permitido: {path}")
    if not stat.S_ISREG(info.st_mode):
        fail(f"{label}: no es archivo regular: {path}")


def load_manifest(path: Path) -> dict:
    require_regular_file(path, "ARCH-SNAPSHOT.json")
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        fail("ARCH-SNAPSHOT.json: BOM UTF-8 no permitido")
    try:
        manifest = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        fail(f"ARCH-SNAPSHOT.json invalido: {exc}")
    if not isinstance(manifest, dict):
        fail("ARCH-SNAPSHOT.json: se esperaba objeto JSON")
    if not isinstance(manifest.get("packages"), list):
        fail("ARCH-SNAPSHOT.json: falta lista packages")
    if not isinstance(manifest.get("repositories"), list):
        fail("ARCH-SNAPSHOT.json: falta lista repositories")
    return manifest


def db_paths(manifest: dict, snapshot: Path) -> dict[str, Path]:
    by_name = {}
    for entry in manifest["repositories"]:
        if not isinstance(entry, dict):
            fail("ARCH-SNAPSHOT.json: repositories[] invalido")
        name = entry.get("name")
        if name in REQUIRED_REPOS:
            if name in by_name:
                fail(f"ARCH-SNAPSHOT.json: repositorio duplicado {name}")
            by_name[name] = entry
    for name in REQUIRED_REPOS:
        if name not in by_name:
            fail(f"ARCH-SNAPSHOT.json: falta repositorio {name}")
    result = {}
    for name in REQUIRED_REPOS:
        entry = by_name[name]
        filename = entry.get("db_filename")
        if not isinstance(filename, str) or filename != f"{name}.db":
            fail(f"ARCH-SNAPSHOT.json: db_filename invalido para {name}")
        db_file = snapshot / "repos" / name / "os" / "x86_64" / filename
        require_regular_file(db_file, f"DB {name}")
        expected_size = entry.get("db_size_bytes")
        expected_sha = entry.get("db_sha256")
        if not isinstance(expected_size, int) or isinstance(expected_size, bool):
            fail(f"ARCH-SNAPSHOT.json: db_size_bytes invalido para {name}")
        if not isinstance(expected_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha):
            fail(f"ARCH-SNAPSHOT.json: db_sha256 invalido para {name}")
        if db_file.stat().st_size != expected_size:
            fail(f"DB {name}: tamano no coincide con el manifiesto")
        if sha256_file(db_file) != expected_sha:
            fail(f"DB {name}: sha256 no coincide con el manifiesto")
        result[name] = db_file
    return result


def parse_db(db_file: Path, repo: str) -> list[dict]:
    records = []
    try:
        with tarfile.open(db_file, "r:gz") as archive:
            for member in archive:
                if not member.isfile() or not member.name.endswith("/desc"):
                    continue
                handle = archive.extractfile(member)
                if handle is None:
                    fail(f"DB {repo}: entrada desc ilegible: {member.name}")
                text = handle.read().decode("utf-8")
                parts: dict[str, list[str]] = {}
                for block in re.split(r"\n\s*\n", text.strip()):
                    lines = block.splitlines()
                    if len(lines) >= 2:
                        parts[lines[0]] = lines[1:]
                for field in (
                    "%NAME%",
                    "%VERSION%",
                    "%ARCH%",
                    "%FILENAME%",
                    "%SHA256SUM%",
                    "%CSIZE%",
                    "%PGPSIG%",
                ):
                    if field not in parts:
                        fail(f"DB {repo}: registro sin {field} en {member.name}")
                try:
                    name = parts["%NAME%"][0]
                    size_bytes = int(parts["%CSIZE%"][0])
                    pgpsig = base64.b64decode(parts["%PGPSIG%"][0].strip(), validate=True)
                except (IndexError, ValueError) as exc:
                    fail(f"DB {repo}: registro invalido en {member.name}: {exc}")
                if not SAFE_COMPONENT.fullmatch(name):
                    fail(f"DB {repo}: nombre de paquete invalido: {name!r}")
                filename = parts["%FILENAME%"][0]
                if not SAFE_FILENAME.fullmatch(filename) or not filename.endswith(".pkg.tar.zst"):
                    fail(f"DB {repo}: filename invalido para {name}: {filename!r}")
                records.append(
                    {
                        "repo": repo,
                        "name": name,
                        "version": parts["%VERSION%"][0],
                        "arch": parts["%ARCH%"][0],
                        "filename": filename,
                        "sha256": parts["%SHA256SUM%"][0],
                        "size_bytes": size_bytes,
                        "pgpsig": pgpsig,
                        "depends": [line.split()[0] for line in parts.get("%DEPENDS%", []) if line.split()],
                        "provides": [line.split()[0] for line in parts.get("%PROVIDES%", []) if line.split()],
                    }
                )
    except (tarfile.TarError, OSError, UnicodeDecodeError) as exc:
        fail(f"DB {repo}: no se pudo leer {db_file}: {exc}")
    return records


def pkgbuild_fields(path: Path) -> dict[str, list[str]]:
    script = r'''
set -e
source "$1"
printf 'pkgname\t%s\n' "$pkgname"
printf 'provides\t%s\n' "${provides[*]:-}"
printf 'depends\t%s\n' "${depends[*]:-}"
printf 'makedepends\t%s\n' "${makedepends[*]:-}"
printf 'checkdepends\t%s\n' "${checkdepends[*]:-}"
'''
    env = dict(os.environ)
    env["LC_ALL"] = "C"
    env["CARCH"] = "x86_64"
    proc = subprocess.run(
        ["bash", "--noprofile", "--norc", "-c", script, "_", str(path)],
        text=True,
        capture_output=True,
        env=env,
    )
    if proc.returncode != 0:
        fail(f"no se pudo leer PKGBUILD {path}: {proc.stderr.strip()}")
    fields: dict[str, list[str]] = {}
    for line in proc.stdout.splitlines():
        key, sep, value = line.partition("\t")
        if not sep:
            continue
        fields.setdefault(key, [])
        if value.strip():
            fields[key].extend(value.split())
    if len(fields.get("pkgname", [])) != 1:
        fail(f"PKGBUILD sin pkgname unico: {path}")
    return fields


def collect_local_packages(packages_dir: Path, branding_dir: Path) -> tuple[set[str], set[str], set[str], list[str]]:
    pkgbuilds = []
    for root in (packages_dir, branding_dir):
        base = root / "packages"
        if not base.is_dir():
            fail(f"falta directorio de PKGBUILDs: {base}")
        pkgbuilds.extend(sorted(base.rglob("PKGBUILD")))
    if not pkgbuilds:
        fail("no se encontraron PKGBUILDs")
    local_names: set[str] = set()
    local_provides: set[str] = set()
    roots: set[str] = set(FIXED_BUILDER_ROOTS)
    checked = []
    for path in pkgbuilds:
        fields = pkgbuild_fields(path)
        name = fields["pkgname"][0]
        if name in local_names:
            fail(f"pkgname duplicado entre PKGBUILDs: {name}")
        local_names.add(name)
        local_provides.add(name)
        for prov in fields.get("provides", []):
            match = DEP_NAME.match(prov)
            if match:
                local_provides.add(match.group(1))
        for kind in ("depends", "makedepends", "checkdepends"):
            for dep in fields.get(kind, []):
                match = DEP_NAME.match(dep)
                if not match:
                    fail(f"dependencia invalida en {path}: {dep!r}")
                roots.add(match.group(1))
        checked.append(str(path))
    external_roots = {root for root in roots if root not in local_provides}
    return local_names, local_provides, external_roots, checked


def build_index(records: list[dict]) -> tuple[dict[str, dict], dict[str, list[str]]]:
    by_name: dict[str, dict] = {}
    provides: dict[str, list[str]] = {}
    for rec in records:
        if rec["name"] in by_name:
            fail(f"DB: paquete duplicado {rec['name']}")
        by_name[rec["name"]] = rec
        for prov in rec["provides"]:
            match = DEP_NAME.match(prov)
            if match:
                provides.setdefault(match.group(1), []).append(rec["name"])
    return by_name, provides


def dep_name(dep: str) -> str | None:
    match = DEP_NAME.match(dep)
    return match.group(1) if match else None


def resolve_dep(name: str, records: dict[str, dict], provides: dict[str, list[str]]) -> str | None:
    if name in records:
        return name
    candidates = provides.get(name, [])
    return candidates[0] if candidates else None


def compute_closure(
    roots: set[str], records: dict[str, dict], provides: dict[str, list[str]]
) -> tuple[list[str], list[dict[str, str]]]:
    seen: set[str] = set()
    unresolved: set[tuple[str, str]] = set()
    pending_virtual: list[tuple[str, str]] = []
    stack = [root for root in sorted(roots, reverse=True) if root in records]
    pending_virtual.extend(
        (root, "<root>") for root in sorted(roots) if root not in records
    )

    def drain_exact() -> None:
        while stack:
            name = stack.pop()
            if name in seen:
                continue
            if name not in records:
                pending_virtual.append((name, "<root>"))
                continue
            seen.add(name)
            for dep in records[name]["depends"]:
                parent_name = dep_name(dep)
                if parent_name is None:
                    unresolved.add((dep, name))
                elif parent_name in records:
                    if parent_name not in seen:
                        stack.append(parent_name)
                else:
                    pending_virtual.append((parent_name, name))

    while True:
        drain_exact()
        remaining: list[tuple[str, str]] = []
        chosen_provider = None
        for dep, parent in pending_virtual:
            providers = provides.get(dep, [])
            if not providers:
                unresolved.add((dep, parent))
                continue
            if any(provider in seen for provider in providers):
                continue
            if chosen_provider is None:
                # Prefer providers already required by exact dependencies; if
                # none exists, choose the first provider in DB order.
                chosen_provider = providers[0]
                continue
            remaining.append((dep, parent))
        if chosen_provider is not None:
            stack.append(chosen_provider)
            pending_virtual = remaining
            continue
        if stack:
            continue
        if remaining:
            pending_virtual = remaining
            continue
        break

    return sorted(seen), [
        {"dependency": dep, "required_by": parent}
        for dep, parent in sorted(unresolved)
    ]


def manifest_packages(manifest: dict) -> dict[str, dict]:
    result = {}
    for entry in manifest["packages"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
            fail("ARCH-SNAPSHOT.json: packages[] invalido")
        name = entry["name"]
        if name in result:
            fail(f"ARCH-SNAPSHOT.json: paquete duplicado {name}")
        result[name] = entry
    return result


def check_snapshot(
    snapshot: Path,
    packages_dir: Path,
    branding_dir: Path,
    forbid_extra: bool,
) -> dict:
    snapshot = snapshot.resolve()
    if not snapshot.is_dir():
        fail(f"snapshot-dir no existe: {snapshot}")
    manifest = load_manifest(snapshot / "ARCH-SNAPSHOT.json")
    dbs = db_paths(manifest, snapshot)
    records: dict[str, dict] = {}
    for repo in REQUIRED_REPOS:
        for rec in parse_db(dbs[repo], repo):
            if rec["name"] in records:
                fail(f"DB: paquete duplicado {rec['name']} entre repos")
            records[rec["name"]] = rec
    provides: dict[str, list[str]] = {}
    for rec in records.values():
        for prov in rec["provides"]:
            name = dep_name(prov)
            if name:
                provides.setdefault(name, []).append(rec["name"])

    local_names, local_provides, roots, pkgbuilds = collect_local_packages(packages_dir, branding_dir)
    del local_names
    roots = (set(roots) | set(REQUIRED_RUNTIME_ROOTS)) - set(local_provides)
    closure, unresolved = compute_closure(roots, records, provides)
    declared = manifest_packages(manifest)

    missing_from_snapshot = []
    entry_mismatches = []
    invalid_files = []
    for name in closure:
        rec = records[name]
        pkg = declared.get(name)
        if pkg is None:
            missing_from_snapshot.append(name)
            continue
        expected_fields = {
            "repo": rec["repo"],
            "version": rec["version"],
            "arch": rec["arch"],
            "filename": rec["filename"],
            "sha256": rec["sha256"],
            "size_bytes": rec["size_bytes"],
        }
        mismatches = [
            field for field, expected in expected_fields.items() if pkg.get(field) != expected
        ]
        base_rel = f"repos/{rec['repo']}/os/x86_64/{rec['filename']}"
        pkg_path = snapshot / base_rel
        sig_path = snapshot / (base_rel + ".sig")
        reasons = []
        for label, path in (("paquete", pkg_path), ("firma", sig_path)):
            try:
                info = path.lstat()
            except OSError:
                reasons.append(f"{label} faltante")
                continue
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
                reasons.append(f"{label} no es archivo regular")
        if not reasons:
            if pkg_path.stat().st_size != rec["size_bytes"]:
                reasons.append("tamano de paquete no coincide con DB")
            elif sha256_file(pkg_path) != rec["sha256"]:
                reasons.append("sha256 de paquete no coincide con DB")
            sig_bytes = sig_path.read_bytes()
            if sig_bytes != rec["pgpsig"]:
                reasons.append("%PGPSIG% de DB no coincide con .sig")
            signature = pkg.get("signature")
            if not isinstance(signature, dict):
                reasons.append("firma ausente en manifiesto")
            else:
                if signature.get("sha256") != hashlib.sha256(sig_bytes).hexdigest():
                    reasons.append("sha256 de firma no coincide con manifiesto")
                if signature.get("size_bytes") != len(sig_bytes):
                    reasons.append("tamano de firma no coincide con manifiesto")
        if mismatches:
            entry_mismatches.append({"package": name, "fields": sorted(mismatches)})
        if reasons:
            invalid_files.append({"package": name, "reasons": sorted(set(reasons))})

    extras = sorted(set(declared) - set(closure))
    ok = (
        not unresolved
        and not missing_from_snapshot
        and not entry_mismatches
        and not invalid_files
        and (not forbid_extra or not extras)
    )
    return {
        "schema": "zankouria.snapshot-closure-check/1",
        "snapshot_id": manifest.get("arch_snapshot_id", "unknown"),
        "snapshot_dir": str(snapshot),
        "pkgbuilds_checked": pkgbuilds,
        "fixed_roots": list(FIXED_BUILDER_ROOTS),
        "required_runtime_roots": list(REQUIRED_RUNTIME_ROOTS),
        "roots_count": len(roots),
        "closure_count": len(closure),
        "snapshot_package_count": len(declared),
        "forbid_extra": forbid_extra,
        "missing_from_snapshot": sorted(missing_from_snapshot),
        "unresolved_dependencies": unresolved,
        "entry_mismatches": sorted(entry_mismatches, key=lambda item: item["package"]),
        "invalid_files": sorted(invalid_files, key=lambda item: item["package"]),
        "extra_packages": extras,
        "ok": ok,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot-dir", required=True, type=Path)
    parser.add_argument("--packages-dir", required=True, type=Path)
    parser.add_argument("--branding-dir", required=True, type=Path)
    parser.add_argument(
        "--forbid-extra",
        action="store_true",
        help="falla si el snapshot contiene paquetes fuera de la clausura requerida",
    )
    parser.add_argument("--output", type=Path, help="escribe el reporte JSON en esta ruta")
    args = parser.parse_args(argv)
    try:
        report = check_snapshot(
            args.snapshot_dir, args.packages_dir, args.branding_dir, args.forbid_extra
        )
    except ClosureError as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 1
    payload = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output is not None:
        if args.output.resolve().is_relative_to(args.snapshot_dir.resolve()):
            print("STOP: --output no puede escribir dentro del snapshot", file=sys.stderr)
            return 1
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    sys.stdout.write(payload)
    if not report["ok"]:
        print(
            "STOP: clausura incompleta o incoherente; revisa missing_from_snapshot/"
            "unresolved_dependencies/entry_mismatches/invalid_files/extra_packages",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
