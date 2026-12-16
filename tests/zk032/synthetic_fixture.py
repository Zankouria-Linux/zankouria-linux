#!/usr/bin/env python3
"""Fixture sintetica y efimera para las pruebas de integracion ZK-032.

Genera un snapshot de prueba con claves OpenPGP efimeras dentro de un
GNUPGHOME temporal que se elimina antes de devolver el fixture. El snapshot
resultante solo contiene clave publica, paquetes/DBs sinteticos y manifiesto;
no usa claves de produccion ni escribe claves privadas en disco persistente.
"""

from __future__ import annotations

import base64
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

GPG = shutil.which("gpg") or "gpg"
FIXED_GPG_TIME = "20261212T000000!"
SNAPSHOT_DATE = "2026-12-10"
CAPTURED_AT = "2026-12-15T21:55:26Z"
BUILD_DATE = "2026-12-01T00:00:00Z"
VERIFIED_AT = "2026-12-15T21:57:00Z"
PACKAGER_UID = "Zankouria Test Signer (zk032-fixture)"
MASTER_ONE_UID = "Zankouria Fixture Master One (zk032-test)"
MASTER_TWO_UID = "Zankouria Fixture Master Two (zk032-test)"
KEYRING_ID = "archlinux-keyring-20261204-1"
REVOKED_ID = "FEDCBA9876543210FEDCBA9876543210FEDCBA98"
PACKAGES = (
    {
        "repo": "core",
        "name": "archlinux-keyring",
        "version": "20261204-1",
        "arch": "any",
        "filename": "archlinux-keyring-20261204-1-any.pkg.tar.zst",
    },
    {
        "repo": "core",
        "name": "pacman",
        "version": "7.1.0.r9.g54d9411-4",
        "arch": "x86_64",
        "filename": "pacman-7.1.0.r9.g54d9411-4-x86_64.pkg.tar.zst",
    },
    {
        "repo": "extra",
        "name": "sddm",
        "version": "0.21.0-7",
        "arch": "x86_64",
        "filename": "sddm-0.21.0-7-x86_64.pkg.tar.zst",
    },
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _epoch(utc_value: str) -> int:
    return int(
        dt.datetime.strptime(utc_value, "%Y-%m-%dT%H:%M:%SZ")
        .replace(tzinfo=dt.timezone.utc)
        .timestamp()
    )


def _gpg_env(home: Path) -> dict[str, str]:
    env = dict(os.environ)
    env.update(
        {
            "GNUPGHOME": str(home),
            "HOME": str(home),
            "LC_ALL": "C",
            "LANGUAGE": "C",
            "TZ": "UTC",
        }
    )
    env.pop("GPG_AGENT_INFO", None)
    env.pop("GPG_TTY", None)
    return env


def _gpg_base(home: Path) -> list[str]:
    return [
        GPG,
        "--homedir",
        str(home),
        "--no-options",
        "--batch",
        "--no-tty",
        "--no-auto-key-retrieve",
        "--disable-dirmngr",
        "--faked-system-time",
        FIXED_GPG_TIME,
        "--pinentry-mode",
        "loopback",
        "--passphrase",
        "",
    ]


def _run_gpg(home: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(
        [*_gpg_base(home), *args],
        env=_gpg_env(home),
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if check and result.returncode != 0:
        raise RuntimeError(f"gpg fallo ({args[0]}): {result.stderr.strip()}")
    return result


def _run_gpg_bytes(home: Path, *args: str) -> bytes:
    result = subprocess.run(
        [*_gpg_base(home), *args],
        env=_gpg_env(home),
        capture_output=True,
        timeout=120,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"gpg fallo ({args[0]}): {result.stderr.decode('utf-8', 'replace').strip()}"
        )
    return result.stdout


def _key_fingerprints(home: Path, pattern: str, secret: bool = False) -> tuple[str, str | None]:
    mode = "--list-secret-keys" if secret else "--list-keys"
    output = _run_gpg(home, "--with-colons", mode, pattern).stdout
    primary = None
    subkey = None
    expected = None
    for line in output.splitlines():
        fields = line.split(":")
        if fields[0] in ("pub", "sec"):
            expected = "primary"
        elif fields[0] in ("sub", "ssb"):
            expected = "subkey"
        elif fields[0] == "fpr":
            value = fields[9].upper()
            if expected == "primary" and primary is None:
                primary = value
            elif expected == "subkey" and subkey is None:
                subkey = value
    if primary is None:
        raise RuntimeError(f"gpg: no se encontro huella primaria para {pattern}")
    return primary, subkey


def _generate_ephemeral_keys(home: Path) -> dict:
    os.chmod(home, 0o700)
    _run_gpg(home, "--quick-generate-key", MASTER_ONE_UID, "rsa3072", "cert", "0")
    master_one, _ = _key_fingerprints(home, "Master One")
    _run_gpg(home, "--quick-generate-key", MASTER_TWO_UID, "rsa3072", "cert", "0")
    master_two, _ = _key_fingerprints(home, "Master Two")
    _run_gpg(home, "--quick-generate-key", PACKAGER_UID, "rsa3072", "cert,sign", "0")
    packager_primary, _ = _key_fingerprints(home, "Test Signer")
    _run_gpg(home, "--quick-add-key", packager_primary, "rsa3072", "sign", "0")
    packager_primary, packager_subkey = _key_fingerprints(home, "Test Signer", secret=True)
    if packager_subkey is None:
        raise RuntimeError("gpg: no se genero subclave firmante para el fixture")
    for master in (master_one, master_two):
        _run_gpg(home, "--yes", "--local-user", f"{master}!", "--quick-sign-key", packager_primary)
    public_keyring = _run_gpg_bytes(
        home, "--export", master_one, master_two, packager_primary
    )
    if not public_keyring:
        raise RuntimeError("gpg: exportacion de clave publica vacia")
    return {
        "masters": [master_one, master_two],
        "primary": packager_primary,
        "subkey": packager_subkey,
        "public_keyring": public_keyring,
    }


def _package_bytes(spec: dict) -> bytes:
    header = (
        "SYNTHETIC TEST FIXTURE ZK-032 - NOT AN ARCH PACKAGE\n"
        f"{spec['repo']}/{spec['name']}/{spec['version']}/{spec['arch']}\n"
    ).encode("utf-8")
    return header + (b"fixture payload line for hash tests\n" * 16)


def _desc_text(spec: dict, pkg_bytes: bytes, sig_bytes: bytes, build_epoch: int) -> bytes:
    blocks = [
        "%NAME%",
        spec["name"],
        "",
        "%VERSION%",
        spec["version"],
        "",
        "%ARCH%",
        spec["arch"],
        "",
        "%FILENAME%",
        spec["filename"],
        "",
        "%SHA256SUM%",
        sha256_bytes(pkg_bytes),
        "",
        "%PACKAGER%",
        PACKAGER_UID,
        "",
        "%CSIZE%",
        str(len(pkg_bytes)),
        "",
        "%BUILDDATE%",
        str(build_epoch),
        "",
        "%PGPSIG%",
        base64.b64encode(sig_bytes).decode("ascii"),
    ]
    return ("\n".join(blocks) + "\n").encode("utf-8")


def _build_db(db_path: Path, specs: list[dict], pkg_data: dict, build_epoch: int) -> None:
    tar_buffer = io.BytesIO()
    with tarfile.open(fileobj=tar_buffer, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for spec in sorted(specs, key=lambda item: item["name"]):
            payload = _desc_text(
                spec, pkg_data[spec["name"]]["bytes"], pkg_data[spec["name"]]["sig_bytes"], build_epoch
            )
            info = tarfile.TarInfo(name=f"{spec['name']}-{spec['version']}/desc")
            info.size = len(payload)
            info.mtime = build_epoch
            info.mode = 0o644
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            archive.addfile(info, io.BytesIO(payload))
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db_path.write_bytes(gzip.compress(tar_buffer.getvalue(), compresslevel=9, mtime=0))


def build_synthetic_snapshot(template_root: Path, verifier) -> dict:
    """Construye el fixture completo y devuelve metadatos no sensibles."""
    template_root = Path(template_root)
    if template_root.exists():
        shutil.rmtree(template_root)
    template_root.mkdir(parents=True)

    build_epoch = _epoch(BUILD_DATE)
    keyring_dir = template_root / "keyring" / KEYRING_ID
    keyring_dir.mkdir(parents=True)
    pkg_data: dict[str, dict] = {}

    with tempfile.TemporaryDirectory(prefix="zk032-gnupg-") as gpg_tmp:
        gpg_home = Path(gpg_tmp)
        keys = _generate_ephemeral_keys(gpg_home)

        for spec in PACKAGES:
            pkg_path = (
                template_root / "repos" / spec["repo"] / "os" / "x86_64" / spec["filename"]
            )
            pkg_path.parent.mkdir(parents=True, exist_ok=True)
            pkg_bytes = _package_bytes(spec)
            pkg_path.write_bytes(pkg_bytes)
            sig_path = Path(str(pkg_path) + ".sig")
            _run_gpg(
                gpg_home,
                "--local-user",
                f"{keys['subkey']}!",
                "--digest-algo",
                "SHA256",
                "--detach-sign",
                "--yes",
                "--output",
                str(sig_path),
                str(pkg_path),
            )
            sig_bytes = sig_path.read_bytes()
            pkg_data[spec["name"]] = {
                "spec": spec,
                "path": pkg_path,
                "bytes": pkg_bytes,
                "sig_path": sig_path,
                "sig_bytes": sig_bytes,
            }

    (keyring_dir / "archlinux.gpg").write_bytes(keys["public_keyring"])
    (keyring_dir / "archlinux-trusted").write_text(
        "".join(f"{fpr}:4:\n" for fpr in keys["masters"]), encoding="utf-8"
    )
    (keyring_dir / "archlinux-revoked").write_text(REVOKED_ID + "\n", encoding="utf-8")

    db_paths = {}
    for repo_name in ("core", "extra"):
        specs = [spec for spec in PACKAGES if spec["repo"] == repo_name]
        db_path = template_root / "repos" / repo_name / "os" / "x86_64" / f"{repo_name}.db"
        _build_db(db_path, specs, pkg_data, build_epoch)
        db_paths[repo_name] = db_path

    def package_entry(spec: dict) -> dict:
        data = pkg_data[spec["name"]]
        return {
            "repo": spec["repo"],
            "name": spec["name"],
            "version": spec["version"],
            "arch": spec["arch"],
            "filename": spec["filename"],
            "sha256": sha256_bytes(data["bytes"]),
            "size_bytes": len(data["bytes"]),
            "signature": {
                "filename": spec["filename"] + ".sig",
                "sha256": sha256_bytes(data["sig_bytes"]),
                "size_bytes": len(data["sig_bytes"]),
                "signer_uid": PACKAGER_UID,
                "signer_primary_fingerprint": keys["primary"],
                "signer_subkey_fingerprint": keys["subkey"],
                "trust_domain": "upstream-arch",
                "verification_keyring": KEYRING_ID,
                "verified_at_utc": VERIFIED_AT,
                "verified_by": "gpg (clave efimera de fixture zk032; sin red)",
            },
            "source_url": (
                "https://fixture.invalid/zk032-test/packages/"
                f"{spec['name']}/{spec['filename']}"
            ),
            "provenance": {
                "packager": PACKAGER_UID,
                "builddate_utc": BUILD_DATE,
                "db_sha256_matches_file": True,
                "db_pgpsig_matches_detached_sig": True,
            },
        }

    packages = [package_entry(spec) for spec in PACKAGES]
    keyring_pkg = packages[0]
    keyring_signature = {
        "filename": keyring_pkg["signature"]["filename"],
        "sha256": keyring_pkg["signature"]["sha256"],
        "size_bytes": keyring_pkg["signature"]["size_bytes"],
        "signer_uid": PACKAGER_UID,
        "signer_primary_fingerprint": keys["primary"],
        "signer_subkey_fingerprint": keys["subkey"],
        "trust_domain": "upstream-arch",
        "verified_against": "fixture sintetica zk032 con clave efimera; no es archlinux real",
    }
    keyring_files = []
    for name in ("archlinux.gpg", "archlinux-trusted", "archlinux-revoked"):
        path = keyring_dir / name
        keyring_files.append(
            {"path": name, "sha256": sha256_file(path), "size_bytes": path.stat().st_size}
        )

    repositories = []
    for repo_name, modified_at, etag in (
        ("core", "2026-12-10T07:18:13Z", "zk032-fixture-core"),
        ("extra", "2026-12-10T10:32:07Z", "zk032-fixture-extra"),
    ):
        db_path = db_paths[repo_name]
        repositories.append(
            {
                "name": repo_name,
                "db_filename": f"{repo_name}.db",
                "db_sha256": sha256_file(db_path),
                "db_size_bytes": db_path.stat().st_size,
                "catalog_package_count": sum(
                    1 for spec in PACKAGES if spec["repo"] == repo_name
                ),
                "source_url": (
                    f"https://fixture.invalid/zk032-test/repos/{repo_name}/os/x86_64/"
                    f"{repo_name}.db"
                ),
                "fallback_urls": [],
                "http_last_modified_utc": modified_at,
                "http_etag": etag,
                "upstream_signature": {
                    "status": "unavailable-unsigned",
                    "expected_filename": f"{repo_name}.db.sig",
                    "checked_at_utc": "2026-12-15T21:49:00Z",
                    "checked_urls": [
                        f"https://fixture.invalid/zk032-test/repos/{repo_name}/os/x86_64/"
                        f"{repo_name}.db.sig"
                    ],
                    "http_status": 404,
                    "note": "Fixture sintetica de pruebas; sin firma upstream de DB.",
                },
            }
        )

    manifest = {
        "schema_version": "1.0",
        "kind": "zankouria.arch-snapshot",
        "canonicalization": "RFC8785",
        "arch_snapshot_id": f"arch-x86_64-{SNAPSHOT_DATE}-{'0' * 64}",
        "id_formula": {
            "algorithm": "sha256",
            "input": "RFC8785-JCS(identity_payload)",
            "identity_payload": {},
            "identity_sha256": "0" * 64,
        },
        "snapshot_date_utc": SNAPSHOT_DATE,
        "captured_at_utc": CAPTURED_AT,
        "architecture": "x86_64",
        "scope": {
            "mode": "selected",
            "description": (
                "Fixture sintetica ZK-032 de pruebas con 3 paquetes representativos; "
                "no es snapshot real ni de produccion."
            ),
            "package_count": len(packages),
            "closure_sha256": "0" * 64,
            "closure_definition": (
                "sha256(RFC8785-JCS(sorted array of "
                "{repo,name,version,arch,filename,sha256,size_bytes,signature_sha256}))"
            ),
        },
        "source": {
            "kind": "arch-linux-archive",
            "base_url_repos": "https://fixture.invalid/zk032-test/repos/$repo/os/$arch",
            "base_url_packages": "https://fixture.invalid/zk032-test/packages/$name/$filename",
            "access_date_utc": "2026-12-15",
            "fallback_policy": (
                "Fixture local de pruebas sin red; no se descargan paquetes ni claves."
            ),
        },
        "repositories": repositories,
        "archive_metadata": {
            "lastsync_epoch": _epoch("2026-12-10T12:42:01Z"),
            "lastsync_utc": "2026-12-10T12:42:01Z",
            "lastupdate_epoch": _epoch("2026-12-10T12:07:03Z"),
            "lastupdate_utc": "2026-12-10T12:07:03Z",
        },
        "keyring": {
            "package": "archlinux-keyring",
            "version": "20261204-1",
            "filename": "archlinux-keyring-20261204-1-any.pkg.tar.zst",
            "sha256": keyring_pkg["sha256"],
            "size_bytes": keyring_pkg["size_bytes"],
            "signature": keyring_signature,
            "source_url": (
                "https://fixture.invalid/zk032-test/packages/archlinux-keyring/"
                "archlinux-keyring-20261204-1-any.pkg.tar.zst"
            ),
            "extracted_directory": f"keyring/{KEYRING_ID}",
            "extracted_files": keyring_files,
            "trusted_master_fingerprints": keys["masters"],
            "revoked_entries_count": 1,
            "policy": (
                "Fixture de pruebas con claves efimeras; no usa el keyring del host "
                "ni refresca claves por red."
            ),
        },
        "packages": packages,
        "checksums": {
            "algorithm": "sha256",
            "filename": "checksums.sha256",
            "signature_filename": "checksums.sha256.sig",
            "signature_role": "release-manifest",
            "signature_status": "fixture-sintetica-unsigned (sin sello Zankouria; ZK-030 pendiente)",
        },
        "verification": {
            "demo_scope": (
                "Fixture sintetica ZK-032 con claves OpenPGP efimeras para pruebas; "
                "no es snapshot real ni release."
            ),
            "gpg_results": [
                {
                    "package": pkg["name"],
                    "status": "GOODSIG VALIDSIG TRUST_FULLY",
                    "signer_fingerprint": keys["primary"],
                }
                for pkg in packages
            ],
            "pacman_tests": {
                "nota": "Fixture sintetica de pruebas; no ejecuta pacman real."
            },
            "limitations": [
                "Fixture sintetica de pruebas; no demuestra release ni reproducibilidad.",
                "Claves OpenPGP efimeras generadas en GNUPGHOME temporal y eliminadas al terminar.",
            ],
        },
    }

    closure = verifier.compute_closure_sha256(manifest)
    manifest["scope"]["closure_sha256"] = closure
    identity = verifier.reconstruct_identity(manifest, closure)
    identity_sha = verifier.jcs_sha256(identity)
    manifest["id_formula"]["identity_payload"] = identity
    manifest["id_formula"]["identity_sha256"] = identity_sha
    snapshot_id = f"arch-x86_64-{SNAPSHOT_DATE}-{identity_sha}"
    manifest["arch_snapshot_id"] = snapshot_id
    verifier.validate_manifest(manifest)

    manifest_bytes = (
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    ).encode("utf-8")
    (template_root / "ARCH-SNAPSHOT.json").write_bytes(manifest_bytes)
    expected_files = sorted(verifier.compute_expected_files(manifest))
    checksums_lines = [
        f"{sha256_file(template_root / rel)}  {rel}" for rel in expected_files
    ]
    (template_root / "checksums.sha256").write_text(
        "\n".join(checksums_lines) + "\n", encoding="utf-8"
    )
    return {
        "root": template_root,
        "snapshot_id": snapshot_id,
        "primary_fingerprint": keys["primary"],
        "subkey_fingerprint": keys["subkey"],
        "trusted_masters": list(keys["masters"]),
    }
