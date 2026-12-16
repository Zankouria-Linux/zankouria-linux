#!/usr/bin/env python3
"""Pruebas ZK-032 del prototipo verify-arch-snapshot.

Unitarias: JCS, fechas/ID, JSON estricto, lock/schema.
Integracion: copia temporal del snapshot demo controlado (nunca se muta el
original). Positivo con gpg + keyring fijado; negativos de lock, manifiesto,
checksums, DBs, keyring, paquetes, firmas y archivos extra/faltantes.
"""

from __future__ import annotations

import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "zk032" / "verify-arch-snapshot"
DEMO_SNAPSHOT = Path(os.environ.get("ZK032_DEMO_SNAPSHOT", "/tmp/opencode/d-snapshot-demo/snapshot"))
DEMO_AVAILABLE = (DEMO_SNAPSHOT / "ARCH-SNAPSHOT.json").is_file()
GPG_AVAILABLE = shutil.which("gpg") is not None
DEMO_SID = "arch-x86_64-2026-12-10-71672e526504f37d96c1bc570eea0202179096e9a21cfa3a260416706d53705d"


def load_verifier_module():
    loader = importlib.machinery.SourceFileLoader("zk032_verify_arch_snapshot", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


MODULE = load_verifier_module()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def base_lock(manifest_bytes: bytes, checksums_bytes: bytes, snapshot_id: str) -> dict:
    return {
        "schema_version": "1.0",
        "kind": "zankouria.arch-snapshot.lock",
        "architecture": "x86_64",
        "arch_snapshot_id": snapshot_id,
        "manifest_sha256": {"algorithm": "sha256", "value": sha256_bytes(manifest_bytes)},
        "checksums_sha256": {"algorithm": "sha256", "value": sha256_bytes(checksums_bytes)},
        "manifest_role": "release-manifest",
        "trust_domain": "zankouria-production",
        "anchor_descriptor_path": "release/trust/zankouria-production-root.json",
        "snapshot_base_url": "https://artifacts.zankouria.org/arch-snapshots",
        "offline_bundle": {
            "available": False,
            "includes_package_files": False,
            "bundle_sha256": None,
        },
    }


class UnitTests(unittest.TestCase):
    def test_jcs_sorted_and_restricted(self):
        value = {"b": [True, None, 3], "a": "x"}
        self.assertEqual(MODULE.jcs_bytes(value), b'{"a":"x","b":[true,null,3]}')
        self.assertEqual(MODULE.jcs_bytes({"k": "\u00e1"}), b'{"k":"\xc3\xa1"}')
        with self.assertRaises(MODULE.VerificationError):
            MODULE.jcs_bytes({"n": 1.5})
        with self.assertRaises(MODULE.VerificationError):
            MODULE.jcs_bytes({"n": 9007199254740992})

    def test_id_pattern_and_real_date(self):
        good = f"arch-x86_64-2026-12-10-{'a' * 64}"
        self.assertEqual(str(MODULE.parse_snapshot_id(good, "id")), "2026-12-10")
        for bad in (
            "arch-x86_64-2026-02-30-" + "a" * 64,
            "arch-x86_64-2026-13-01-" + "a" * 64,
            "arch-x86_64-2026-12-10-" + "A" * 64,
            "arch-x86_64-2026-12-10-" + "a" * 63,
            "latest",
        ):
            with self.assertRaises(MODULE.VerificationError):
                MODULE.parse_snapshot_id(bad, "id")

    def test_strict_json_rejects_duplicates_bom_float_and_nan(self):
        with self.assertRaises(MODULE.VerificationError):
            MODULE.parse_json_bytes(b'{"a":1,"a":2}', "x")
        with self.assertRaises(MODULE.VerificationError):
            MODULE.parse_json_bytes(b"\xef\xbb\xbf{}", "x")
        with self.assertRaises(MODULE.VerificationError):
            MODULE.parse_json_bytes(b'{"a":1.5}', "x")
        with self.assertRaises(MODULE.VerificationError):
            MODULE.parse_json_bytes(b'{"a":NaN}', "x")

    def test_lock_rejects_root_fingerprint_and_unknown_fields(self):
        lock = base_lock(b"{}", b"{}", f"arch-x86_64-2026-12-10-{'a' * 64}")
        MODULE.validate_lock(dict(lock), "zankouria-production")
        bad = dict(lock)
        bad["root_fingerprint"] = "a" * 64
        with self.assertRaisesRegex(MODULE.VerificationError, "prohibido"):
            MODULE.validate_lock(bad, "zankouria-production")
        unknown = dict(lock)
        unknown["extra"] = True
        with self.assertRaisesRegex(MODULE.VerificationError, "no permitidos"):
            MODULE.validate_lock(unknown, "zankouria-production")
        placeholder = dict(lock)
        placeholder["snapshot_base_url"] = "<URL_INMUTABLE_APROBADA_O_RUTA_LOCAL>"
        with self.assertRaisesRegex(MODULE.VerificationError, "placeholder|URL"):
            MODULE.validate_lock(placeholder, "zankouria-production")
        impossible = dict(lock)
        impossible["arch_snapshot_id"] = f"arch-x86_64-2026-02-30-{'a' * 64}"
        with self.assertRaisesRegex(MODULE.VerificationError, "fecha imposible"):
            MODULE.validate_lock(impossible, "zankouria-production")

    def test_db_parser_rejects_path_traversal(self):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            info = tarfile.TarInfo("../desc")
            data = b"%NAME%\nx\n"
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
        with tempfile.TemporaryDirectory(prefix="zk032-db-") as tmp:
            path = Path(tmp) / "bad.db"
            path.write_bytes(buffer.getvalue())
            with self.assertRaisesRegex(MODULE.VerificationError, "ruta insegura"):
                MODULE.read_db_catalog(path, "bad.db")


@unittest.skipUnless(DEMO_AVAILABLE, f"snapshot demo no disponible en {DEMO_SNAPSHOT}")
class DemoIntegrationTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="zk032-test-")
        self.tmp = Path(self._tmp.name)
        self.root = self.tmp / "snapshot"
        shutil.copytree(DEMO_SNAPSHOT, self.root)
        self.lock_path = self.tmp / "arch-snapshot.lock"
        self.report_path = self.tmp / "report.json"
        self.write_lock(self.load_lock_default())
        manifest = json.loads((self.root / "ARCH-SNAPSHOT.json").read_text(encoding="utf-8"))
        self.snapshot_id = manifest["arch_snapshot_id"]

    def tearDown(self):
        self._tmp.cleanup()

    def load_lock_default(self) -> dict:
        manifest_bytes = (self.root / "ARCH-SNAPSHOT.json").read_bytes()
        checksums_bytes = (self.root / "checksums.sha256").read_bytes()
        return base_lock(manifest_bytes, checksums_bytes, DEMO_SID)

    def write_lock(self, lock: dict) -> None:
        self.lock_path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")

    def read_lock(self) -> dict:
        return json.loads(self.lock_path.read_text(encoding="utf-8"))

    def run_cli(self, allow_pending: bool = True, extra_args=None, snapshot_id=None, trust_domain="zankouria-production"):
        command = [
            sys.executable,
            str(SCRIPT),
            "--snapshot-dir",
            str(self.root),
            "--snapshot-id",
            snapshot_id or self.snapshot_id,
            "--lock",
            str(self.lock_path),
            "--trust-domain",
            trust_domain,
            "--report",
            str(self.report_path),
        ]
        if allow_pending:
            command.append("--allow-pending-zk-030")
        if extra_args:
            command.extend(extra_args)
        result = subprocess.run(command, text=True, capture_output=True, timeout=120, check=False)
        report = None
        if self.report_path.exists():
            report = json.loads(self.report_path.read_text(encoding="utf-8"))
        return result, report

    def refresh_manifest_pin(self, mutate):
        manifest_path = self.root / "ARCH-SNAPSHOT.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        mutate(manifest)
        manifest_bytes = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        manifest_path.write_bytes(manifest_bytes)
        checksums_path = self.root / "checksums.sha256"
        lines = []
        for line in checksums_path.read_text(encoding="utf-8").splitlines():
            digest, rel = line.split("  ", 1)
            if rel == "ARCH-SNAPSHOT.json":
                digest = sha256_bytes(manifest_bytes)
            lines.append(f"{digest}  {rel}")
        checksums_bytes = ("\n".join(lines) + "\n").encode("utf-8")
        checksums_path.write_bytes(checksums_bytes)
        lock = self.read_lock()
        lock["manifest_sha256"]["value"] = sha256_bytes(manifest_bytes)
        lock["checksums_sha256"]["value"] = sha256_bytes(checksums_bytes)
        self.write_lock(lock)
        return manifest

    def refresh_checksums_and_lock_for_file(self, rel: str) -> None:
        target = self.root / rel
        checksums_path = self.root / "checksums.sha256"
        lines = []
        for line in checksums_path.read_text(encoding="utf-8").splitlines():
            digest, listed_rel = line.split("  ", 1)
            if listed_rel == rel:
                digest = sha256_file(target)
            lines.append(f"{digest}  {listed_rel}")
        checksums_bytes = ("\n".join(lines) + "\n").encode("utf-8")
        checksums_path.write_bytes(checksums_bytes)
        lock = self.read_lock()
        lock["checksums_sha256"]["value"] = sha256_bytes(checksums_bytes)
        self.write_lock(lock)

    def flip_byte(self, rel: str, offset: int = 100) -> None:
        path = self.root / rel
        data = bytearray(path.read_bytes())
        data[offset % len(data)] ^= 0x01
        path.write_bytes(bytes(data))

    def assert_fail(self, result, report, pattern: str):
        self.assertNotEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        self.assertIsNotNone(report)
        self.assertEqual(report["result"], "fail")
        self.assertFalse(report["release_ready"])
        self.assertRegex(report["error"], pattern)

    @unittest.skipUnless(GPG_AVAILABLE, "gpg no disponible")
    def test_positive_full_validation_pending_zk030(self):
        before = {
            path.relative_to(self.root).as_posix(): sha256_file(path)
            for path in self.root.rglob("*")
            if path.is_file()
        }
        result, report = self.run_cli(allow_pending=True)
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        self.assertIn("PASS experimental", result.stdout)
        self.assertEqual(report["result"], "pass-experimental-pending-zk-030")
        self.assertEqual(report["verification_status"], "pending-zk-030")
        self.assertFalse(report["release_ready"])
        self.assertEqual(report["seal"]["status"], "pending-zk-030")
        self.assertFalse(report["seal"]["manifest_signature"]["present"])
        self.assertEqual(report["snapshot"]["arch_snapshot_id"], DEMO_SID)
        self.assertEqual(
            report["snapshot"]["manifest_sha256"],
            "d9bd27983addf29ca7efdcc43323d32027d8facc2a0560886d68692eb10467a9",
        )
        self.assertEqual(
            report["snapshot"]["checksums_sha256"],
            "135758eed3562beac177ff00d9e2eef5737c95f7fe8604379697cf895bd9794f",
        )
        self.assertEqual(
            report["snapshot"]["closure_sha256"],
            "0c7be2158b8f656b1a0f48647130e7e49c42ab478fda8ae694bb6ad424b3fbe0",
        )
        self.assertEqual(report["upstream"]["status"], "verified")
        self.assertEqual(len(report["upstream"]["signatures"]), 3)
        self.assertTrue(
            all(sig["status"] == "GOODSIG VALIDSIG TRUST_FULLY" for sig in report["upstream"]["signatures"])
        )
        self.assertEqual(
            [db["upstream_signature_status"] for db in report["upstream"]["databases"]],
            ["unavailable-unsigned", "unavailable-unsigned"],
        )
        self.assertTrue(all(db["signed_upstream"] is False for db in report["upstream"]["databases"]))
        after = {
            path.relative_to(self.root).as_posix(): sha256_file(path)
            for path in self.root.rglob("*")
            if path.is_file()
        }
        self.assertEqual(before, after)

    def test_fail_closed_without_allow_pending(self):
        result, report = self.run_cli(allow_pending=False)
        self.assert_fail(result, report, "pending-zk-030")

    @unittest.skipUnless(GPG_AVAILABLE, "gpg no disponible")
    def test_positive_with_explicit_evaluation_time(self):
        result, report = self.run_cli(
            allow_pending=True,
            extra_args=["--evaluation-time", "2026-12-15T22:00:00Z"],
        )
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        self.assertEqual(report["evaluation_time_utc"], "2026-12-15T22:00:00Z")
        self.assertEqual(report["upstream"]["status"], "verified")

    def test_lock_with_root_fingerprint_rejected(self):
        lock = self.read_lock()
        lock["root_fingerprint"] = "0" * 64
        self.write_lock(lock)
        result, report = self.run_cli()
        self.assert_fail(result, report, "root_fingerprint")

    def test_lock_with_unknown_field_rejected(self):
        lock = self.read_lock()
        lock["unexpected"] = 1
        self.write_lock(lock)
        result, report = self.run_cli()
        self.assert_fail(result, report, "campos no permitidos")

    def test_lock_manifest_hash_mismatch_rejected(self):
        lock = self.read_lock()
        lock["manifest_sha256"]["value"] = "0" * 64
        self.write_lock(lock)
        result, report = self.run_cli()
        self.assert_fail(result, report, "manifest_sha256")

    def test_lock_checksums_hash_mismatch_rejected(self):
        lock = self.read_lock()
        lock["checksums_sha256"]["value"] = "0" * 64
        self.write_lock(lock)
        result, report = self.run_cli()
        self.assert_fail(result, report, "checksums_sha256")

    def test_lock_placeholder_rejected(self):
        lock = self.read_lock()
        lock["snapshot_base_url"] = "<URL_INMUTABLE_APROBADA_O_RUTA_LOCAL>"
        self.write_lock(lock)
        result, report = self.run_cli()
        self.assert_fail(result, report, "placeholder|URL")

    def test_lock_impossible_date_rejected(self):
        bad_id = f"arch-x86_64-2026-02-30-{'a' * 64}"
        lock = self.read_lock()
        lock["arch_snapshot_id"] = bad_id
        self.write_lock(lock)
        result, report = self.run_cli(snapshot_id=bad_id)
        self.assert_fail(result, report, "fecha imposible")

    def test_lock_trust_domain_mismatch_rejected(self):
        result, report = self.run_cli(trust_domain="zankouria-test")
        self.assert_fail(result, report, "trust-domain|trust_domain")

    def test_lock_snapshot_id_mismatch_rejected(self):
        lock = self.read_lock()
        lock["arch_snapshot_id"] = f"arch-x86_64-2026-12-10-{'0' * 64}"
        self.write_lock(lock)
        result, report = self.run_cli(snapshot_id=self.snapshot_id)
        self.assert_fail(result, report, "snapshot-id|arch_snapshot_id")

    def test_manifest_tampered_lock_mismatch_rejected(self):
        with (self.root / "ARCH-SNAPSHOT.json").open("ab") as handle:
            handle.write(b"\n")
        result, report = self.run_cli()
        self.assert_fail(result, report, "manifest_sha256")

    def test_checksums_tampered_lock_mismatch_rejected(self):
        with (self.root / "checksums.sha256").open("ab") as handle:
            handle.write(b"\n")
        result, report = self.run_cli()
        self.assert_fail(result, report, "checksums_sha256")

    def test_manifest_id_formula_mismatch_rejected(self):
        bad_id = f"arch-x86_64-2026-12-10-{'0' * 64}"
        self.refresh_manifest_pin(lambda manifest: manifest.__setitem__("arch_snapshot_id", bad_id))
        lock = self.read_lock()
        lock["arch_snapshot_id"] = bad_id
        self.write_lock(lock)
        result, report = self.run_cli(snapshot_id=bad_id)
        self.assert_fail(result, report, "formula de identidad")

    def test_manifest_closure_tampered_rejected(self):
        self.refresh_manifest_pin(lambda manifest: manifest["scope"].__setitem__("closure_sha256", "0" * 64))
        result, report = self.run_cli()
        self.assert_fail(result, report, "closure_sha256")

    def test_manifest_identity_payload_tampered_rejected(self):
        def mutate(manifest):
            manifest["id_formula"]["identity_payload"]["closure"]["sha256"] = "0" * 64

        self.refresh_manifest_pin(mutate)
        result, report = self.run_cli()
        self.assert_fail(result, report, "identity_payload")

    def test_manifest_claims_signed_db_rejected(self):
        def mutate(manifest):
            manifest["repositories"][0]["upstream_signature"]["status"] = "signed-verified"

        self.refresh_manifest_pin(mutate)
        result, report = self.run_cli()
        self.assert_fail(result, report, "unavailable-unsigned")

    def test_manifest_placeholder_rejected(self):
        self.refresh_manifest_pin(lambda manifest: manifest.__setitem__("notes", "TODO completar"))
        result, report = self.run_cli()
        self.assert_fail(result, report, "placeholder")

    def test_manifest_claims_zankouria_signature_rejected(self):
        self.refresh_manifest_pin(
            lambda manifest: manifest["checksums"].__setitem__("signature_status", "signed-release")
        )
        result, report = self.run_cli()
        self.assert_fail(result, report, "signature_status declara firma")

    def test_manifest_package_incomplete_rejected(self):
        def mutate(manifest):
            del manifest["packages"][0]["sha256"]

        self.refresh_manifest_pin(mutate)
        result, report = self.run_cli()
        self.assert_fail(result, report, "sha256|campos")

    def test_manifest_keyring_trusted_mismatch_rejected(self):
        def mutate(manifest):
            manifest["keyring"]["trusted_master_fingerprints"].pop()

        self.refresh_manifest_pin(mutate)
        result, report = self.run_cli()
        self.assert_fail(result, report, "trusted_master_fingerprints")

    def test_zankouria_signature_file_fails_closed(self):
        (self.root / "checksums.sha256.sig").write_bytes(b"dummy")
        result, report = self.run_cli(allow_pending=True)
        self.assert_fail(result, report, "Zankouria")

    def test_db_tampered_rejected(self):
        self.flip_byte("repos/core/os/x86_64/core.db")
        result, report = self.run_cli()
        self.assert_fail(result, report, "checksum no coincide")

    def test_db_tampered_with_recomputed_checksums_rejected(self):
        self.flip_byte("repos/core/os/x86_64/core.db")
        self.refresh_checksums_and_lock_for_file("repos/core/os/x86_64/core.db")
        result, report = self.run_cli()
        self.assert_fail(result, report, "DB core: sha256 no coincide")

    def test_package_tampered_rejected(self):
        self.flip_byte("repos/core/os/x86_64/pacman-7.1.0.r9.g54d9411-4-x86_64.pkg.tar.zst")
        result, report = self.run_cli()
        self.assert_fail(result, report, "checksum no coincide")

    def test_package_tampered_with_recomputed_checksums_rejected(self):
        self.flip_byte("repos/extra/os/x86_64/sddm-0.21.0-7-x86_64.pkg.tar.zst")
        self.refresh_checksums_and_lock_for_file("repos/extra/os/x86_64/sddm-0.21.0-7-x86_64.pkg.tar.zst")
        result, report = self.run_cli()
        self.assert_fail(result, report, "sha256 de archivo")

    def test_signature_tampered_rejected(self):
        self.flip_byte("repos/extra/os/x86_64/sddm-0.21.0-7-x86_64.pkg.tar.zst.sig", offset=10)
        result, report = self.run_cli()
        self.assert_fail(result, report, "checksum no coincide")

    def test_missing_signature_file_rejected(self):
        (self.root / "repos/extra/os/x86_64/sddm-0.21.0-7-x86_64.pkg.tar.zst.sig").unlink()
        result, report = self.run_cli()
        self.assert_fail(result, report, "faltan")

    def test_missing_keyring_file_rejected(self):
        (self.root / "keyring/archlinux-keyring-20261204-1/archlinux.gpg").unlink()
        result, report = self.run_cli()
        self.assert_fail(result, report, "faltan")

    def test_extra_file_rejected(self):
        (self.root / "extra.txt").write_text("sobra", encoding="utf-8")
        result, report = self.run_cli()
        self.assert_fail(result, report, "sobran")

    def test_keyring_altered_rejected(self):
        self.flip_byte("keyring/archlinux-keyring-20261204-1/archlinux.gpg", offset=1000)
        result, report = self.run_cli()
        self.assert_fail(result, report, "checksum no coincide")

    def test_keyring_altered_with_recomputed_checksums_rejected(self):
        manifest = json.loads((self.root / "ARCH-SNAPSHOT.json").read_text(encoding="utf-8"))
        rel = "keyring/archlinux-keyring-20261204-1/archlinux-trusted"
        original_size = next(
            item["size_bytes"]
            for item in manifest["keyring"]["extracted_files"]
            if item["path"] == "archlinux-trusted"
        )
        (self.root / rel).write_text(("0" * 40 + ":4:\n").ljust(original_size, "\n"), encoding="utf-8")
        self.refresh_checksums_and_lock_for_file(rel)
        result, report = self.run_cli()
        self.assert_fail(result, report, "keyring archlinux-trusted: sha256 no coincide")

    @unittest.skipUnless(GPG_AVAILABLE, "gpg no disponible")
    def test_gpg_rejects_altered_package_and_signature_and_bad_keyring(self):
        manifest = json.loads((self.root / "ARCH-SNAPSHOT.json").read_text(encoding="utf-8"))
        gpg_file = self.root / "keyring/archlinux-keyring-20261204-1/archlinux.gpg"
        trusted = manifest["keyring"]["trusted_master_fingerprints"]
        revoked_path = self.root / "keyring/archlinux-keyring-20261204-1/archlinux-revoked"
        revoked = {
            line.strip().upper()
            for line in revoked_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")
        }
        revoked16 = {item[-16:] for item in revoked}
        pkg = manifest["packages"][1]
        self.assertEqual(pkg["name"], "pacman")
        pkg_path = self.root / "repos/core/os/x86_64" / pkg["filename"]
        sig_path = Path(str(pkg_path) + ".sig")
        sig = pkg["signature"]

        with MODULE.PinnedGpgKeyring("gpg", gpg_file, trusted) as keyring:
            good = keyring.verify_detached(
                sig_path,
                pkg_path,
                sig["signer_primary_fingerprint"],
                sig["signer_subkey_fingerprint"],
                sig["signer_uid"],
                revoked,
                revoked16,
            )
            self.assertEqual(good["status"], "GOODSIG VALIDSIG TRUST_FULLY")

            with self.assertRaisesRegex(MODULE.VerificationError, "revocada"):
                keyring.verify_detached(
                    sig_path,
                    pkg_path,
                    sig["signer_primary_fingerprint"],
                    sig["signer_subkey_fingerprint"],
                    sig["signer_uid"],
                    {sig["signer_primary_fingerprint"]},
                    revoked16,
                )

            tampered_pkg = self.tmp / "tampered.pkg.tar.zst"
            data = bytearray(pkg_path.read_bytes())
            data[100] ^= 0x01
            tampered_pkg.write_bytes(bytes(data))
            with self.assertRaises(MODULE.VerificationError):
                keyring.verify_detached(
                    sig_path,
                    tampered_pkg,
                    sig["signer_primary_fingerprint"],
                    sig["signer_subkey_fingerprint"],
                    sig["signer_uid"],
                    revoked,
                    revoked16,
                )

            tampered_sig = self.tmp / "tampered.sig"
            sig_data = bytearray(sig_path.read_bytes())
            sig_data[-1] ^= 0x01
            tampered_sig.write_bytes(bytes(sig_data))
            with self.assertRaises(MODULE.VerificationError):
                keyring.verify_detached(
                    tampered_sig,
                    pkg_path,
                    sig["signer_primary_fingerprint"],
                    sig["signer_subkey_fingerprint"],
                    sig["signer_uid"],
                    revoked,
                    revoked16,
                )

        wrong_keyring = self.tmp / "empty.gpg"
        wrong_keyring.write_bytes(b"not a keyring")
        with self.assertRaises(MODULE.VerificationError):
            MODULE.PinnedGpgKeyring("gpg", wrong_keyring, trusted)


if __name__ == "__main__":
    unittest.main()
