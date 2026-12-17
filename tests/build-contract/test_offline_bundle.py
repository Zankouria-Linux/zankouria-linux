#!/usr/bin/env python3
"""Contract tests for scripts/export-offline-bundle.sh (offline snapshot v1.0).

Los tests usan un snapshot sintetico local sin red ni claves reales; no
sustituyen la prueba cruzada contra el validador de zankouria-packages.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "export-offline-bundle.sh"
TMP_BASE = "/tmp/opencode" if Path("/tmp/opencode").is_dir() else None
SNAPSHOT_ID = "arch-x86_64-2026-12-10-" + "b" * 64
TRUST_DOMAIN = "zankouria-test"

PACMAN_CONF = """[options]
Architecture = x86_64
HoldPkg = pacman glibc
CheckSpace
NoProgressBar
VerbosePkgLists
SigLevel = Required DatabaseOptional
LocalFileSigLevel = Required
RemoteFileSigLevel = Required
NoExtract = etc/pacman.conf etc/pacman.d/mirrorlist
GPGDir = /etc/pacman.d/gnupg
DBPath = /var/lib/pacman
CacheDir = /var/cache/pacman/pkg
LogFile = /var/log/pacman.log
HookDir = /etc/pacman.d/hooks

[core]
SigLevel = Required DatabaseOptional
Server = file:///arch-snapshot/repos/$repo/os/$arch

[extra]
SigLevel = Required DatabaseOptional
Server = file:///arch-snapshot/repos/$repo/os/$arch
"""

ZANKOURIA_SECTION = """
[zankouria]
SigLevel = Required DatabaseRequired
Server = file:///arch-snapshot/repos/$repo/os/$arch
"""

KEYRING_DIR = "keyring/archlinux-keyring-20261204-1"
KEYRING_FILES = {
    "archlinux.gpg": b"SYNTHETIC-TEST-KEYRING-NOT-A-REAL-KEY\n",
    "archlinux-trusted": b"0000000000000000000000000000000000000000:1:\n",
    "archlinux-revoked": b"0000000000000000\n",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def write_json(path: Path, value) -> None:
    write_bytes(path, (json.dumps(value, indent=2, sort_keys=True) + "\n").encode())


def snapshot_tree_hashes(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): sha256_file(path)
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def make_fixture(root: Path, *, include_zankouria: bool = False, trust_domain: str = TRUST_DOMAIN):
    root.mkdir(parents=True, exist_ok=True)
    snapshot = root / "source-snapshot"
    snapshot.mkdir()
    dbs = {
        "core": b"SYNTHETIC-CORE-DB-TEST\n",
        "extra": b"SYNTHETIC-EXTRA-DB-TEST\n",
    }
    repo_names = ["core", "extra"]
    if include_zankouria:
        dbs["zankouria"] = b"SYNTHETIC-ZANKOURIA-DB-TEST\n"
        repo_names.append("zankouria")
    for name, data in dbs.items():
        write_bytes(snapshot / f"repos/{name}/os/x86_64/{name}.db", data)
    for name, data in KEYRING_FILES.items():
        write_bytes(snapshot / KEYRING_DIR / name, data)
    pkg_name = "zankouria-fixture-1.0-1-x86_64.pkg.tar.zst"
    pkg_rel = f"repos/core/os/x86_64/{pkg_name}"
    pkg_data = b"SYNTHETIC-FIXTURE-PACKAGE-TEST\n"
    sig_data = b"SYNTHETIC-FIXTURE-SIGNATURE-TEST\n"
    write_bytes(snapshot / pkg_rel, pkg_data)
    write_bytes(snapshot / (pkg_rel + ".sig"), sig_data)
    manifest = {
        "schema_version": "1.0",
        "kind": "zankouria.arch-snapshot",
        "architecture": "x86_64",
        "arch_snapshot_id": SNAPSHOT_ID,
        "snapshot_date_utc": "2026-12-10",
        "captured_at_utc": "2026-12-15T21:55:26Z",
        "source": {"kind": "arch-linux-archive", "base_url_repos": "https://fixture.invalid/repos/2026/12/10/$repo/os/$arch"},
        "repositories": [
            {
                "name": name,
                "db_filename": f"{name}.db",
                "db_sha256": sha256_bytes(dbs[name]),
                "db_size_bytes": len(dbs[name]),
            }
            for name in repo_names
        ],
        "keyring": {
            "package": "archlinux-keyring",
            "version": "20261204-1",
            "extracted_directory": KEYRING_DIR,
            "extracted_files": [
                {"path": name, "sha256": sha256_bytes(data), "size_bytes": len(data)}
                for name, data in sorted(KEYRING_FILES.items())
            ],
        },
        "packages": [
            {
                "repo": "core",
                "name": "zankouria-fixture",
                "version": "1.0-1",
                "arch": "x86_64",
                "filename": pkg_name,
                "sha256": sha256_bytes(pkg_data),
                "signature": {"filename": pkg_name + ".sig", "sha256": sha256_bytes(sig_data)},
            }
        ],
    }
    write_json(snapshot / "ARCH-SNAPSHOT.json", manifest)
    checksum_lines = [f"{sha256_file(snapshot / 'ARCH-SNAPSHOT.json')}  ARCH-SNAPSHOT.json"]
    for name, data in dbs.items():
        checksum_lines.append(f"{sha256_bytes(data)}  repos/{name}/os/x86_64/{name}.db")
    for name, data in sorted(KEYRING_FILES.items()):
        checksum_lines.append(f"{sha256_bytes(data)}  {KEYRING_DIR}/{name}")
    checksum_lines.append(f"{sha256_bytes(pkg_data)}  {pkg_rel}")
    checksum_lines.append(f"{sha256_bytes(sig_data)}  {pkg_rel}.sig")
    write_bytes(snapshot / "checksums.sha256", ("\n".join(sorted(checksum_lines)) + "\n").encode())
    pacman = root / "pacman.conf"
    write_bytes(pacman, (PACMAN_CONF + (ZANKOURIA_SECTION if include_zankouria else "")).encode())
    lock = {
        "schema_version": "1.0",
        "kind": "zankouria.arch-snapshot.lock",
        "architecture": "x86_64",
        "arch_snapshot_id": SNAPSHOT_ID,
        "manifest_sha256": {"algorithm": "sha256", "value": sha256_file(snapshot / "ARCH-SNAPSHOT.json")},
        "checksums_sha256": {"algorithm": "sha256", "value": sha256_file(snapshot / "checksums.sha256")},
        "manifest_role": "release-manifest",
        "trust_domain": trust_domain,
        "snapshot_base_url": "https://archive.archlinux.org/repos/2026/12/10/",
        "offline_bundle": {
            "available": False,
            "includes_package_files": False,
            "bundle_sha256": None,
        },
    }
    lock_path = root / "arch-snapshot.lock"
    write_json(lock_path, lock)
    return {
        "root": root,
        "snapshot": snapshot,
        "lock": lock_path,
        "pacman": pacman,
        "lock_obj": lock,
        "manifest": manifest,
    }


def fixed_timestamp() -> str:
    value = dt.datetime.now(dt.timezone.utc).replace(microsecond=0) - dt.timedelta(minutes=2)
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


class OfflineBundleProducerTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="zk-offline-producer-", dir=TMP_BASE)
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.fixture = make_fixture(self.root / "fixture")
        self.stamp = fixed_timestamp()

    def run_producer(self, fixture=None, output=None, extra=(), stamp=None):
        fixture = fixture or self.fixture
        output = output or (self.root / f"bundle-{len(list(self.root.glob('bundle-*')))}")
        args = [
            "bash",
            str(SCRIPT),
            "--snapshot-dir",
            str(fixture["snapshot"]),
            "--lock",
            str(fixture["lock"]),
            "--pacman-conf",
            str(fixture["pacman"]),
            "--trust-domain",
            TRUST_DOMAIN,
            "--output",
            str(output),
            "--generated-at-utc",
            stamp or self.stamp,
            *extra,
        ]
        return subprocess.run(args, text=True, capture_output=True, timeout=30), output

    def assert_fail_no_output(self, fixture=None, extra=(), needle="STOP"):
        result, output = self.run_producer(fixture=fixture, extra=extra)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(needle, result.stdout + result.stderr)
        self.assertFalse(output.exists(), "no debe dejar bundle parcial")
        leftovers = list(output.parent.glob(f".{output.name}.tmp-*"))
        self.assertEqual(leftovers, [], f"temporales sin limpiar: {leftovers}")
        return result

    def test_positive_bundle_layout_hashes_and_immutability(self):
        before_snapshot = snapshot_tree_hashes(self.fixture["snapshot"])
        before_lock = sha256_file(self.fixture["lock"])
        before_pacman = sha256_file(self.fixture["pacman"])
        result, output = self.run_producer()
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("OK offline-bundle:", result.stdout)
        self.assertEqual(snapshot_tree_hashes(self.fixture["snapshot"]), before_snapshot)
        self.assertEqual(sha256_file(self.fixture["lock"]), before_lock)
        self.assertEqual(sha256_file(self.fixture["pacman"]), before_pacman)
        expected_files = {
            "OFFLINE-BUNDLE.json",
            "arch-snapshot.lock",
            "config/pacman.conf",
            "config/mirrorlist.conf",
            "config/keyring.conf",
            "snapshot/ARCH-SNAPSHOT.json",
            "snapshot/checksums.sha256",
            "snapshot/keyring/archlinux-keyring-20261204-1/archlinux.gpg",
            "snapshot/keyring/archlinux-keyring-20261204-1/archlinux-trusted",
            "snapshot/keyring/archlinux-keyring-20261204-1/archlinux-revoked",
            "snapshot/repos/core/os/x86_64/core.db",
            "snapshot/repos/core/os/x86_64/zankouria-fixture-1.0-1-x86_64.pkg.tar.zst",
            "snapshot/repos/core/os/x86_64/zankouria-fixture-1.0-1-x86_64.pkg.tar.zst.sig",
            "snapshot/repos/extra/os/x86_64/extra.db",
        }
        actual_files = {
            path.relative_to(output).as_posix()
            for path in output.rglob("*")
            if path.is_file()
        }
        self.assertEqual(actual_files, expected_files)
        for path in output.rglob("*"):
            self.assertFalse(path.is_symlink())
        bundle = json.loads((output / "OFFLINE-BUNDLE.json").read_text(encoding="utf-8"))
        lock_sha = sha256_file(output / "arch-snapshot.lock")
        self.assertEqual(bundle["lock"], {"path": "arch-snapshot.lock", "sha256": lock_sha})
        self.assertEqual(bundle["lock"]["sha256"], before_lock)
        self.assertEqual(bundle["arch_snapshot_id"], SNAPSHOT_ID)
        self.assertEqual(bundle["trust_domain"], TRUST_DOMAIN)
        self.assertEqual(bundle["verification_report"], {"used": False, "path": None, "sha256": None})
        self.assertEqual(bundle["provenance"]["generated_at_utc"], self.stamp)
        self.assertEqual(bundle["provenance"]["generator"], "zankouria-linux/scripts/export-offline-bundle.sh")
        self.assertEqual(bundle["provenance"]["captured_at_utc"], "2026-12-15T21:55:26Z")
        self.assertEqual(bundle["provenance"]["source_kind"], "arch-linux-archive")
        self.assertEqual(bundle["provenance"]["snapshot_base_url"], "https://archive.archlinux.org/repos/2026/12/10/")
        self.assertEqual(
            bundle["snapshot"]["manifest"]["sha256"],
            sha256_file(output / "snapshot/ARCH-SNAPSHOT.json"),
        )
        self.assertEqual(
            bundle["snapshot"]["checksums"]["sha256"],
            sha256_file(output / "snapshot/checksums.sha256"),
        )
        self.assertEqual(
            [repo["name"] for repo in bundle["snapshot"]["repositories"]],
            ["core", "extra"],
        )
        for entry in bundle["config"]["files"]:
            self.assertEqual(entry["sha256"], sha256_file(output / entry["path"]))
        self.assertEqual(
            (output / "config/pacman.conf").read_bytes(),
            self.fixture["pacman"].read_bytes(),
        )
        self.assertEqual(
            (output / "config/mirrorlist.conf").read_text(encoding="utf-8"),
            "Server = file:///arch-snapshot/repos/core/os/x86_64\n"
            "Server = file:///arch-snapshot/repos/extra/os/x86_64\n",
        )
        keyring = json.loads((output / "config/keyring.conf").read_text(encoding="utf-8"))
        self.assertEqual(keyring["gpgdir"], "/etc/pacman.d/gnupg")
        self.assertEqual(keyring["policy"], "pinned-snapshot-keyring")
        self.assertEqual([item["name"] for item in keyring["files"]], list(KEYRING_FILES))
        self.assertEqual(snapshot_tree_hashes(output / "snapshot"), before_snapshot)

    def test_positive_with_zankouria_repo_and_mirrorlist(self):
        fixture = make_fixture(self.root / "zankouria", include_zankouria=True)
        result, output = self.run_producer(fixture=fixture)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        bundle = json.loads((output / "OFFLINE-BUNDLE.json").read_text(encoding="utf-8"))
        self.assertEqual([repo["name"] for repo in bundle["snapshot"]["repositories"]], ["core", "extra", "zankouria"])
        self.assertIn(
            "Server = file:///arch-snapshot/repos/zankouria/os/x86_64\n",
            (output / "config/mirrorlist.conf").read_text(encoding="utf-8"),
        )

    def test_reproducibility_two_independent_bundles(self):
        result1, output1 = self.run_producer()
        result2, output2 = self.run_producer()
        self.assertEqual(result1.returncode, 0, result1.stderr)
        self.assertEqual(result2.returncode, 0, result2.stderr)
        files1 = sorted(p.relative_to(output1).as_posix() for p in output1.rglob("*") if p.is_file())
        files2 = sorted(p.relative_to(output2).as_posix() for p in output2.rglob("*") if p.is_file())
        self.assertEqual(files1, files2)
        for rel in files1:
            self.assertEqual(
                (output1 / rel).read_bytes(),
                (output2 / rel).read_bytes(),
                f"diferencia inesperada en {rel}",
            )
        # Con generated_at_utc distinto, solo cambia OFFLINE-BUNDLE.json; el
        # snapshot, lock y configuracion permanecen identicos.
        other_stamp = "2026-12-17T00:00:00Z"
        result3, output3 = self.run_producer(stamp=other_stamp)
        self.assertEqual(result3.returncode, 0, result3.stderr)
        for rel in files1:
            if rel == "OFFLINE-BUNDLE.json":
                self.assertNotEqual((output1 / rel).read_bytes(), (output3 / rel).read_bytes())
            else:
                self.assertEqual((output1 / rel).read_bytes(), (output3 / rel).read_bytes())
        bundle3 = json.loads((output3 / "OFFLINE-BUNDLE.json").read_text(encoding="utf-8"))
        self.assertEqual(bundle3["provenance"]["generated_at_utc"], other_stamp)

    def test_verification_report_used_true_and_invalid_report(self):
        lock_sha = sha256_file(self.fixture["lock"])
        report = {
            "schema_version": 1,
            "result": "pass",
            "scope": "experimental",
            "trust_domain": "upstream-arch",
            "snapshot_id": SNAPSHOT_ID,
            "lock_sha256": lock_sha,
            "generated_at": self.stamp,
            "verification": {
                "performed": True,
                "verifier": {
                    "name": "verify-arch-snapshot",
                    "version": "0.2.0-prototype",
                    "sha256": "a" * 64,
                },
                "checks": {
                    "lock_schema": True,
                    "file_hashes": True,
                    "package_signatures": True,
                    "database_integrity": True,
                },
            },
            "release_ready": False,
            "blockers": ["ZK-030", "ZK-007"],
        }
        report_path = self.root / "verification.json"
        write_json(report_path, report)
        result, output = self.run_producer(extra=("--verification-report", str(report_path)))
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        bundle = json.loads((output / "OFFLINE-BUNDLE.json").read_text(encoding="utf-8"))
        self.assertTrue(bundle["verification_report"]["used"])
        self.assertEqual(bundle["verification_report"]["path"], "config/verification.json")
        self.assertEqual(
            bundle["verification_report"]["sha256"],
            sha256_file(output / "config/verification.json"),
        )
        roles = {entry["role"] for entry in bundle["config"]["files"]}
        self.assertIn("verification-report", roles)
        bad_report = dict(report)
        bad_report["lock_sha256"] = "f" * 64
        bad_path = self.root / "bad-verification.json"
        write_json(bad_path, bad_report)
        self.assert_fail_no_output(extra=("--verification-report", str(bad_path)), needle="lock_sha256")

    def test_rejects_existing_output_and_keeps_it_intact(self):
        output = self.root / "existing"
        output.mkdir()
        (output / "keep.txt").write_text("keep\n", encoding="utf-8")
        result, _ = self.run_producer(output=output)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ya existe", result.stderr)
        self.assertEqual((output / "keep.txt").read_text(encoding="utf-8"), "keep\n")

    def test_rejects_unsafe_pacman_conf(self):
        bad_configs = [
            PACMAN_CONF.replace("SigLevel = Required DatabaseOptional", "SigLevel = Required TrustAll", 1),
            PACMAN_CONF.replace("file:///arch-snapshot/repos/$repo/os/$arch", "https://geo.mirror.pkgbuild.com/$repo/os/$arch", 1),
            PACMAN_CONF.replace("GPGDir = /etc/pacman.d/gnupg", "GPGDir = /home/carlos/gnupg", 1),
            PACMAN_CONF + "\n[core]\nSigLevel = Required DatabaseOptional\nServer = file:///arch-snapshot/repos/$repo/os/$arch\n",
            PACMAN_CONF + "\nInclude = /etc/pacman.d/mirrorlist\n",
            PACMAN_CONF + "\n[zankouria]\nSigLevel = Required DatabaseOptional\nServer = file:///arch-snapshot/repos/$repo/os/$arch\n",
            PACMAN_CONF.replace("Architecture = x86_64", "Architecture = auto"),
            PACMAN_CONF + "\nX-Placeholder = @PLACEHOLDER@\n",
        ]
        for index, text in enumerate(bad_configs):
            with self.subTest(case=index):
                fixture = make_fixture(self.root / f"bad-conf-{index}")
                fixture["pacman"].write_text(text, encoding="utf-8")
                self.assert_fail_no_output(fixture=fixture)

    def test_rejects_snapshot_extra_missing_pacman_conf_and_symlink(self):
        fixture = make_fixture(self.root / "extra")
        (fixture["snapshot"] / "extra.txt").write_text("extra\n", encoding="utf-8")
        self.assert_fail_no_output(fixture=fixture, needle="extra")

        fixture = make_fixture(self.root / "missing")
        (fixture["snapshot"] / "repos/core/os/x86_64/core.db").unlink()
        self.assert_fail_no_output(fixture=fixture, needle="checksums")

        fixture = make_fixture(self.root / "pacman-inside")
        shutil.copy2(fixture["pacman"], fixture["snapshot"] / "pacman.conf")
        self.assert_fail_no_output(fixture=fixture)

        fixture = make_fixture(self.root / "symlink")
        (fixture["snapshot"] / "link").symlink_to("ARCH-SNAPSHOT.json")
        self.assert_fail_no_output(fixture=fixture, needle="enlace simbolico")

        fixture = make_fixture(self.root / "lock-symlink")
        real = fixture["root"] / "real.lock"
        shutil.copy2(fixture["lock"], real)
        fixture["lock"].unlink()
        fixture["lock"].symlink_to(real)
        self.assert_fail_no_output(fixture=fixture, needle="symlink")

    def test_rejects_lock_schema_identity_and_domain_errors(self):
        cases = [
            ("unknown", lambda lock: lock.update({"campo_arbitrario": "x"}), "claves no permitidas"),
            ("fingerprint", lambda lock: lock.update({"root_fingerprint": "a" * 64}), "huella"),
            ("placeholder", lambda lock: lock.update({"snapshot_base_url": "@URL@"}), "marcador"),
            ("id", lambda lock: lock.update({"arch_snapshot_id": "arch-x86_64-2026-12-10-" + "c" * 64}), "no coincide"),
            ("hash", lambda lock: lock["manifest_sha256"].update({"value": "d" * 64}), "manifest_sha256"),
            ("domain", lambda lock: lock.update({"trust_domain": "upstream-arch"}), "trust_domain"),
            ("offline", lambda lock: lock.update({"offline_bundle": {"available": False, "includes_package_files": True, "bundle_sha256": None}}), "offline_bundle"),
        ]
        for label, mutate, needle in cases:
            with self.subTest(case=label):
                fixture = make_fixture(self.root / f"lock-{label}")
                lock = json.loads(fixture["lock"].read_text(encoding="utf-8"))
                mutate(lock)
                write_json(fixture["lock"], lock)
                self.assert_fail_no_output(fixture=fixture, needle=needle)

    def test_rejects_tampered_manifest_and_checksums(self):
        fixture = make_fixture(self.root / "manifest-tamper")
        manifest = json.loads((fixture["snapshot"] / "ARCH-SNAPSHOT.json").read_text(encoding="utf-8"))
        manifest["arch_snapshot_id"] = SNAPSHOT_ID.replace("b" * 64, "e" * 64)
        write_json(fixture["snapshot"] / "ARCH-SNAPSHOT.json", manifest)
        self.assert_fail_no_output(fixture=fixture)

        fixture = make_fixture(self.root / "checksums-tamper")
        checksums = fixture["snapshot"] / "checksums.sha256"
        checksums.write_text(checksums.read_text(encoding="utf-8") + "0" * 64 + "  bogus\n", encoding="utf-8")
        self.assert_fail_no_output(fixture=fixture)

        fixture = make_fixture(self.root / "content-tamper")
        (fixture["snapshot"] / "repos/core/os/x86_64/core.db").write_bytes(b"tampered\n")
        self.assert_fail_no_output(fixture=fixture, needle="checksum")


if __name__ == "__main__":
    unittest.main()
