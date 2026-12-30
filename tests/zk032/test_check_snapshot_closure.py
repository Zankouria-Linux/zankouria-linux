#!/usr/bin/env python3
"""Pruebas del check de clausura de snapshot (sin red, sin gpg, fixture efimero)."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "zk032" / "check-snapshot-closure.py"
FIXED_ROOTS = (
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


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_pkgbuild(path: Path, name: str, depends=(), makedepends=(), provides=()) -> None:
    def fmt(values):
        return " ".join(f"'{value}'" for value in values)

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "pkgname={}\n".format(name)
        + "pkgver=1.0\n"
        + "pkgrel=1\n"
        + "depends=({})\n".format(fmt(depends))
        + "makedepends=({})\n".format(fmt(makedepends))
        + "checkdepends=()\n"
        + "provides=({})\n".format(fmt(provides)),
        encoding="utf-8",
    )


class Fixture:
    def __init__(self, base: Path, records: dict[str, dict], manifest_names: set[str] | None = None):
        self.root = base
        self.snapshot = base / "snapshot"
        self.snapshot.mkdir(parents=True)
        self.control = base / "control"
        self.control.mkdir()
        self.packages_dir = base / "packages"
        self.branding_dir = base / "branding"
        write_pkgbuild(
            self.packages_dir / "packages" / "calamares" / "PKGBUILD",
            "zankouria-calamares",
            depends=("kpmcore", "virtual-dep"),
            makedepends=("ninja",),
        )
        write_pkgbuild(
            self.packages_dir / "packages" / "calamares-config" / "PKGBUILD",
            "zankouria-calamares-config",
            depends=("zankouria-calamares",),
        )
        write_pkgbuild(
            self.branding_dir / "packages" / "branding" / "w" / "PKGBUILD",
            "zankouria-wallpapers",
        )
        self.records = records
        self.core = {name: rec for name, rec in records.items() if rec.get("repo") == "core"}
        self.extra = {name: rec for name, rec in records.items() if rec.get("repo", "extra") == "extra"}
        self.manifest_names = set(records) if manifest_names is None else set(manifest_names)
        self.entry_overrides: dict[str, dict] = {}
        self.write_snapshot()

    def _desc(self, name: str, rec: dict) -> str:
        blocks = [
            "%NAME%\n" + name,
            "%VERSION%\n" + rec["version"],
            "%ARCH%\n" + rec.get("arch", "x86_64"),
            "%FILENAME%\n" + rec["filename"],
            "%SHA256SUM%\n" + rec["sha256"],
            "%CSIZE%\n" + str(rec["size_bytes"]),
            "%PGPSIG%\n" + base64.b64encode(rec["sig_bytes"]).decode(),
        ]
        if rec.get("depends"):
            blocks.append("%DEPENDS%\n" + "\n".join(rec["depends"]))
        if rec.get("provides"):
            blocks.append("%PROVIDES%\n" + "\n".join(rec["provides"]))
        return "\n\n".join(blocks) + "\n"

    def _write_db(self, repo: str, records: dict[str, dict]) -> tuple[str, int]:
        db_dir = self.snapshot / "repos" / repo / "os" / "x86_64"
        db_dir.mkdir(parents=True, exist_ok=True)
        db_file = db_dir / f"{repo}.db"
        with tarfile.open(db_file, "w:gz") as archive:
            for name, rec in sorted(records.items()):
                desc = self._desc(name, rec).encode("utf-8")
                info = tarfile.TarInfo(f"{name}-{rec['version']}/desc")
                info.size = len(desc)
                archive.addfile(info, io.BytesIO(desc))
        raw = db_file.read_bytes()
        return sha256_bytes(raw), len(raw)

    def _write_pkg(self, repo: str, name: str, rec: dict) -> None:
        repo_dir = self.snapshot / "repos" / repo / "os" / "x86_64"
        repo_dir.mkdir(parents=True, exist_ok=True)
        (repo_dir / rec["filename"]).write_bytes(rec["pkg_bytes"])
        (repo_dir / (rec["filename"] + ".sig")).write_bytes(rec["sig_bytes"])

    def write_snapshot(self) -> None:
        self.snapshot.mkdir(parents=True, exist_ok=True)
        for repo, records in (("core", self.core), ("extra", self.extra)):
            db_sha, db_size = self._write_db(repo, records)
            for name, rec in records.items():
                self._write_pkg(repo, name, rec)
            setattr(self, "_db_" + repo, (db_sha, db_size))
        repositories = []
        for repo in ("core", "extra"):
            sha, size = getattr(self, "_db_" + repo)
            repositories.append(
                {
                    "name": repo,
                    "db_filename": f"{repo}.db",
                    "db_sha256": sha,
                    "db_size_bytes": size,
                }
            )
        packages = []
        all_records = {**self.core, **self.extra}
        for name in sorted(self.manifest_names):
            rec = all_records[name]
            repo = rec.get("repo", "extra")
            entry = {
                "repo": repo,
                "name": name,
                "version": rec["version"],
                "arch": rec.get("arch", "x86_64"),
                "filename": rec["filename"],
                "sha256": rec["sha256"],
                "size_bytes": rec["size_bytes"],
                "signature": {
                    "filename": rec["filename"] + ".sig",
                    "sha256": sha256_bytes(rec["sig_bytes"]),
                    "size_bytes": len(rec["sig_bytes"]),
                },
            }
            entry.update(self.entry_overrides.get(name, {}))
            packages.append(entry)
        manifest = {
            "arch_snapshot_id": "arch-x86_64-2026-12-10-" + "0" * 64,
            "repositories": repositories,
            "packages": packages,
        }
        (self.snapshot / "ARCH-SNAPSHOT.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )

    def run(self, *extra_args: str) -> tuple[int, dict | None, str]:
        output = self.control / "report.json"
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--snapshot-dir",
                str(self.snapshot),
                "--packages-dir",
                str(self.packages_dir),
                "--branding-dir",
                str(self.branding_dir),
                "--output",
                str(output),
                *extra_args,
            ],
            text=True,
            capture_output=True,
        )
        report = None
        if proc.stdout.strip():
            report = json.loads(proc.stdout)
        return proc.returncode, report, proc.stderr


def base_records() -> dict[str, dict]:
    names = list(FIXED_ROOTS) + list(REQUIRED_RUNTIME_ROOTS) + ["gtk3", "kpmcore", "smartmontools", "ninja", "provider-a", "leaf"]
    records = {}
    for name in names:
        repo = "core" if name == "archlinux-keyring" else "extra"
        depends = []
        provides = []
        if name == "kpmcore":
            depends = ["libpwquality", "smartmontools"]
            records["libpwquality"] = make_record("libpwquality")
        if name == "provider-a":
            depends = ["leaf"]
            provides = ["virtual-dep=1"]
        if name == "firefox":
            depends = ["gtk3"]
        pkg = f"pkg:{name}".encode()
        sig = f"sig:{name}".encode()
        rec = make_record(name, repo=repo, depends=depends, provides=provides, pkg=pkg, sig=sig)
        records[name] = rec
    return records


def make_record(
    name: str,
    repo: str = "extra",
    depends=(),
    provides=(),
    pkg: bytes | None = None,
    sig: bytes | None = None,
    arch: str = "x86_64",
) -> dict:
    version = "1.0-1"
    pkg_bytes = pkg if pkg is not None else f"pkg:{name}".encode()
    sig_bytes = sig if sig is not None else f"sig:{name}".encode()
    return {
        "repo": repo,
        "version": version,
        "arch": arch,
        "filename": f"{name}-{version}-{arch}.pkg.tar.zst",
        "sha256": sha256_bytes(pkg_bytes),
        "size_bytes": len(pkg_bytes),
        "pkg_bytes": pkg_bytes,
        "sig_bytes": sig_bytes,
        "depends": list(depends),
        "provides": list(provides),
    }


class SnapshotClosureTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="zk032-closure-test-")
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

    def fixture(self, **kwargs) -> Fixture:
        return Fixture(self.base, base_records(), **kwargs)

    def test_positive_closure_with_provider_and_local_package(self):
        fx = self.fixture()
        rc, report, err = fx.run("--forbid-extra")
        self.assertEqual(rc, 0, err)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["missing_from_snapshot"], [])
        self.assertEqual(report["unresolved_dependencies"], [])
        self.assertEqual(report["extra_packages"], [])
        self.assertIn("kpmcore", fx.manifest_names)
        self.assertIn("smartmontools", fx.manifest_names)
        self.assertIn("provider-a", fx.manifest_names)
        self.assertIn("leaf", fx.manifest_names)
        self.assertIn("firefox", fx.manifest_names)
        self.assertIn("gtk3", fx.manifest_names)
        self.assertEqual(report["required_runtime_roots"], ["firefox"])
        self.assertNotIn("zankouria-calamares", fx.manifest_names)

    def test_negative_missing_firefox_from_manifest_and_closure(self):
        fx = self.fixture()
        fx.manifest_names.discard("firefox")
        fx.write_snapshot()
        rc, report, err = fx.run()
        self.assertEqual(rc, 1, err)
        self.assertFalse(report["ok"])
        self.assertIn("firefox", report["missing_from_snapshot"])
        self.assertIn("STOP:", err)

    def test_negative_firefox_package_absent_from_db(self):
        records = base_records()
        del records["firefox"]
        fx = Fixture(self.base / "no-firefox", records)
        rc, report, err = fx.run()
        self.assertEqual(rc, 1, err)
        self.assertFalse(report["ok"])
        self.assertIn(
            {"dependency": "firefox", "required_by": "<root>"},
            report["unresolved_dependencies"],
        )

    def test_virtual_dependency_prefers_provider_already_in_closure(self):
        records = base_records()
        records["provider-b"] = make_record("provider-b", provides=["virtual-dep=1"])
        manifest_names = set(records) - {"provider-a", "leaf"}
        fx = Fixture(self.base / "deferred", records, manifest_names=manifest_names)
        write_pkgbuild(
            fx.packages_dir / "packages" / "extra" / "PKGBUILD",
            "zankouria-extra",
            depends=("provider-b",),
        )
        rc, report, err = fx.run("--forbid-extra")
        self.assertEqual(rc, 0, err)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["closure_count"], len(manifest_names))
        self.assertEqual(report["extra_packages"], [])

    def test_negative_missing_required_package_from_manifest(self):
        fx = self.fixture()
        fx.manifest_names.discard("kpmcore")
        fx.write_snapshot()
        rc, report, err = fx.run()
        self.assertEqual(rc, 1, err)
        self.assertFalse(report["ok"])
        self.assertEqual(report["missing_from_snapshot"], ["kpmcore"])
        self.assertIn("STOP:", err)

    def test_negative_unresolved_dependency_in_db(self):
        records = base_records()
        del records["kpmcore"]
        fx = self.fixture()
        fx.records = records
        fx.core = {k: v for k, v in records.items() if v.get("repo") == "core"}
        fx.extra = {k: v for k, v in records.items() if v.get("repo") == "extra"}
        fx.manifest_names = set(records)
        fx.write_snapshot()
        rc, report, err = fx.run()
        self.assertEqual(rc, 1, err)
        self.assertFalse(report["ok"])
        self.assertIn(
            {"dependency": "kpmcore", "required_by": "<root>"},
            report["unresolved_dependencies"],
        )

    def test_negative_missing_or_corrupted_package_file(self):
        fx = self.fixture()
        rec = fx.records["kpmcore"]
        path = fx.snapshot / "repos" / rec.get("repo", "extra") / "os" / "x86_64" / rec["filename"]
        data = bytearray(path.read_bytes())
        data[0] ^= 0xFF
        path.write_bytes(bytes(data))
        rc, report, err = fx.run()
        self.assertEqual(rc, 1, err)
        self.assertFalse(report["ok"])
        self.assertEqual([item["package"] for item in report["invalid_files"]], ["kpmcore"])
        self.assertIn("sha256 de paquete no coincide con DB", report["invalid_files"][0]["reasons"])

    def test_negative_signature_mismatch(self):
        fx = self.fixture()
        rec = fx.records["kpmcore"]
        sig = fx.snapshot / "repos" / rec.get("repo", "extra") / "os" / "x86_64" / (rec["filename"] + ".sig")
        sig.write_bytes(b"other-sig")
        rc, report, err = fx.run()
        self.assertEqual(rc, 1, err)
        self.assertIn("kpmcore", [item["package"] for item in report["invalid_files"]])
        self.assertTrue(
            any("%PGPSIG%" in reason for reason in report["invalid_files"][0]["reasons"])
        )

    def test_negative_manifest_hash_mismatch(self):
        fx = self.fixture()
        fx.entry_overrides["kpmcore"] = {"sha256": "0" * 64}
        fx.write_snapshot()
        rc, report, err = fx.run()
        self.assertEqual(rc, 1, err)
        self.assertEqual(
            report["entry_mismatches"],
            [{"package": "kpmcore", "fields": ["sha256"]}],
        )

    def test_negative_db_hash_mismatch_fails_closed(self):
        fx = self.fixture()
        db_file = fx.snapshot / "repos" / "core" / "os" / "x86_64" / "core.db"
        db_file.write_bytes(db_file.read_bytes() + b"x")
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--snapshot-dir",
                str(fx.snapshot),
                "--packages-dir",
                str(fx.packages_dir),
                "--branding-dir",
                str(fx.branding_dir),
            ],
            text=True,
            capture_output=True,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("DB core", proc.stderr)

    def test_extra_packages_reported_and_forbidden_flag(self):
        records = base_records()
        records["unused-extra"] = make_record("unused-extra")
        fx2 = Fixture(self.base / "extra-case", records, manifest_names=set(records))
        rc, report, err = fx2.run()
        self.assertEqual(rc, 0, err)
        self.assertEqual(report["extra_packages"], ["unused-extra"])
        rc2, report2, _ = fx2.run("--forbid-extra")
        self.assertEqual(rc2, 1)
        self.assertEqual(report2["extra_packages"], ["unused-extra"])
        self.assertFalse(report2["ok"])


if __name__ == "__main__":
    unittest.main()
