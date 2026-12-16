#!/usr/bin/env python3
"""Pruebas ZK-032 del prototipo verify-arch-snapshot.

Unitarias: JCS, fechas/ID, JSON estricto, lock/schema.
Integracion: copia temporal de un fixture sintetico efimero generado por la
propia suite (claves OpenPGP de prueba en GNUPGHOME temporal eliminado al
terminar; nunca se usa el keyring del host ni claves de produccion). Positivo
con gpg + keyring fijado; negativos de lock, manifiesto, checksums, DBs,
keyring, paquetes, firmas y archivos extra/faltantes.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "zk032" / "verify-arch-snapshot"
FIXTURE_PATH = Path(__file__).resolve().parent / "synthetic_fixture.py"
GPG_AVAILABLE = shutil.which("gpg") is not None
CONTRACT_TOP_KEYS = [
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
]
CONTRACT_CHECKS = ["lock_schema", "file_hashes", "package_signatures", "database_integrity"]


def load_verifier_module():
    loader = importlib.machinery.SourceFileLoader("zk032_verify_arch_snapshot", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


MODULE = load_verifier_module()
VALIDATOR_PATH = ROOT / "tools" / "snapshot-contract" / "validate_snapshot_report.py"


def load_validator_module():
    loader = importlib.machinery.SourceFileLoader(
        "zk032_snapshot_contract_validator", str(VALIDATOR_PATH)
    )
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[loader.name] = module
    loader.exec_module(module)
    return module


VALIDATOR = load_validator_module()


def load_fixture_module():
    loader = importlib.machinery.SourceFileLoader("zk032_synthetic_fixture", str(FIXTURE_PATH))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[loader.name] = module
    loader.exec_module(module)
    return module


SYNTHETIC_FIXTURE = load_fixture_module()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def shift_utc(timestamp: str, seconds: int) -> str:
    value = dt.datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=dt.timezone.utc
    )
    return (value + dt.timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")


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
        missing = dict(lock)
        del missing["manifest_role"]
        with self.assertRaisesRegex(MODULE.VerificationError, "faltan campos obligatorios"):
            MODULE.validate_lock(missing, "zankouria-production")
        impossible = dict(lock)
        impossible["arch_snapshot_id"] = f"arch-x86_64-2026-02-30-{'a' * 64}"
        with self.assertRaisesRegex(MODULE.VerificationError, "fecha imposible"):
            MODULE.validate_lock(impossible, "zankouria-production")

    def test_contract_report_base_shape(self):
        report = MODULE.build_report_base()
        self.assertEqual(list(report.keys()), CONTRACT_TOP_KEYS)
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["result"], "fail")
        self.assertEqual(report["scope"], "experimental")
        self.assertEqual(report["trust_domain"], "upstream-arch")
        self.assertEqual(report["snapshot_id"], "unavailable")
        self.assertEqual(report["lock_sha256"], "0" * 64)
        self.assertRegex(report["generated_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        verification = report["verification"]
        self.assertEqual(list(verification.keys()), ["performed", "verifier", "checks"])
        self.assertFalse(verification["performed"])
        verifier = verification["verifier"]
        self.assertEqual(list(verifier.keys()), ["name", "version", "sha256"])
        self.assertEqual(verifier["name"], "verify-arch-snapshot")
        self.assertTrue(verifier["version"])
        self.assertEqual(verifier["sha256"], sha256_file(SCRIPT))
        self.assertEqual(list(verification["checks"].keys()), CONTRACT_CHECKS)
        self.assertTrue(all(value is False for value in verification["checks"].values()))
        self.assertIs(report["release_ready"], False)
        self.assertEqual(report["blockers"], ["ZK-030", "ZK-007"])

    def test_cli_version_is_nonempty(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--version"],
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        fields = result.stdout.strip().split()
        self.assertEqual(fields[0], "verify-arch-snapshot")
        self.assertTrue(fields[1])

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
    def test_best_effort_snapshot_id_requires_strict_real_id(self):
        good_id = f"arch-x86_64-2026-12-10-{'b' * 64}"
        with tempfile.TemporaryDirectory(prefix="zk032-id-") as tmp:
            tmp_path = Path(tmp)
            args = types.SimpleNamespace(
                snapshot_id="   ",
                lock=str(tmp_path / "missing.lock"),
                snapshot_dir=str(tmp_path / "missing-snapshot"),
            )
            self.assertIsNone(MODULE.best_effort_snapshot_id(args))
            args.snapshot_id = "latest"
            self.assertIsNone(MODULE.best_effort_snapshot_id(args))
            lock_path = tmp_path / "arch-snapshot.lock"
            args.lock = str(lock_path)
            lock_path.write_text(json.dumps({"arch_snapshot_id": good_id}) + "\n", encoding="utf-8")
            self.assertEqual(MODULE.best_effort_snapshot_id(args), good_id)
            lock_path.write_text(
                '{"arch_snapshot_id": "' + good_id + '", "arch_snapshot_id": "' + good_id + '"}\n',
                encoding="utf-8",
            )
            self.assertIsNone(MODULE.best_effort_snapshot_id(args))
            lock_path.write_text('{"arch_snapshot_id": "   "}\n', encoding="utf-8")
            self.assertIsNone(MODULE.best_effort_snapshot_id(args))
            args.snapshot_id = good_id
            self.assertEqual(MODULE.best_effort_snapshot_id(args), good_id)

    def test_validate_report_path_rejects_lock_collision_and_inside_snapshot(self):
        with tempfile.TemporaryDirectory(prefix="zk032-report-") as tmp:
            tmp_path = Path(tmp)
            snapshot = tmp_path / "snapshot"
            snapshot.mkdir()
            lock = tmp_path / "arch-snapshot.lock"
            lock.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(MODULE.VerificationError, "lock"):
                MODULE.validate_report_path(str(lock), snapshot, str(lock))
            with self.assertRaisesRegex(MODULE.VerificationError, "dentro del snapshot"):
                MODULE.validate_report_path(str(snapshot / "report.json"), snapshot, str(lock))
            self.assertEqual(
                MODULE.validate_report_path(str(tmp_path / "report.json"), snapshot, str(lock)).name,
                "report.json",
            )


class SnapshotContractStrictUnitTests(unittest.TestCase):
    def _write_temp_report(self, raw: str):
        tmp = tempfile.TemporaryDirectory(prefix="zk032-contract-")
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "report.json"
        path.write_text(raw, encoding="utf-8")
        return path

    def test_strict_parser_and_cli_reject_duplicate_report_keys(self):
        report = MODULE.build_report_base()
        raw = json.dumps(report, indent=2) + "\n"
        root_dup = raw.replace(
            '"schema_version": 1',
            '"schema_version": 1, "schema_version": 1',
            1,
        )
        self.assertNotEqual(root_dup, raw)
        with self.assertRaises(VALIDATOR.DuplicateJSONKeyError) as raised:
            VALIDATOR.parse_strict_json(root_dup)
        self.assertIn("$.schema_version", str(raised.exception))
        path = self._write_temp_report(root_dup)
        proc = subprocess.run(
            [sys.executable, str(VALIDATOR_PATH), str(path)],
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("duplicate JSON key", proc.stderr)
        self.assertNotIn("OK:", proc.stdout)

        nested_dup = raw.replace(
            '"performed": false',
            '"performed": false, "performed": false',
            1,
        )
        self.assertNotEqual(nested_dup, raw)
        with self.assertRaises(VALIDATOR.DuplicateJSONKeyError) as raised:
            VALIDATOR.parse_strict_json(nested_dup)
        self.assertIn("$.verification.performed", str(raised.exception))
        path = self._write_temp_report(nested_dup)
        proc = subprocess.run(
            [sys.executable, str(VALIDATOR_PATH), str(path)],
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("duplicate JSON key", proc.stderr)

    def test_preflight_failure_is_contract_valid_and_never_pass(self):
        with tempfile.TemporaryDirectory(prefix="zk032-fail-") as tmp:
            report_path = Path(tmp) / "report.json"
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--report", str(report_path)],
                text=True,
                capture_output=True,
                timeout=30,
                check=False,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("FAIL:", proc.stderr)
            report = VALIDATOR.parse_strict_json(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["result"], "fail")
            self.assertNotEqual(report["result"], "pass")
            schema_result = VALIDATOR.validate_report(report)
            self.assertTrue(schema_result.contract_valid, schema_result.errors)
            self.assertEqual(schema_result.result, "fail")
            consume_result = VALIDATOR.validate_report(
                report,
                mode="consume",
                expected_verifier_sha256=sha256_file(SCRIPT),
                now=report["generated_at"],
            )
            self.assertTrue(consume_result.contract_valid, consume_result.errors)
            self.assertFalse(consume_result.accepted)
            self.assertTrue(
                any("never accepted as success" in error for error in consume_result.errors)
            )
            cli = subprocess.run(
                [
                    sys.executable,
                    str(VALIDATOR_PATH),
                    str(report_path),
                    "--expected-verifier-sha256",
                    sha256_file(SCRIPT),
                    "--now",
                    report["generated_at"],
                ],
                text=True,
                capture_output=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(cli.returncode, 1, cli.stdout)
            self.assertIn("never accepted as success", cli.stderr)

    def test_whitespace_snapshot_id_failure_report_stays_contract_valid(self):
        with tempfile.TemporaryDirectory(prefix="zk032-fail-ws-") as tmp:
            tmp_path = Path(tmp)
            report_path = tmp_path / "report.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--snapshot-dir",
                    str(tmp_path / "missing-snapshot"),
                    "--snapshot-id",
                    "   ",
                    "--lock",
                    str(tmp_path / "missing.lock"),
                    "--trust-domain",
                    "zankouria-production",
                    "--report",
                    str(report_path),
                ],
                text=True,
                capture_output=True,
                timeout=30,
                check=False,
            )
            self.assertNotEqual(proc.returncode, 0)
            report = VALIDATOR.parse_strict_json(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["result"], "fail")
            self.assertEqual(report["snapshot_id"], "unavailable")
            result = VALIDATOR.validate_report(report)
            self.assertTrue(result.contract_valid, result.errors)

    def test_strict_validator_consume_rejects_tampered_report_hash_and_staleness(self):
        generated_at = "2026-12-16T04:00:00Z"
        now = "2026-12-16T04:01:00Z"
        report = {
            "schema_version": 1,
            "result": "pass",
            "scope": "experimental",
            "trust_domain": "upstream-arch",
            "snapshot_id": f"arch-x86_64-2026-12-10-{'c' * 64}",
            "lock_sha256": "1" * 64,
            "generated_at": generated_at,
            "verification": {
                "performed": True,
                "verifier": {
                    "name": "verify-arch-snapshot",
                    "version": "0.2.0-prototype",
                    "sha256": sha256_file(SCRIPT),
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
        path = self._write_temp_report(json.dumps(report, indent=2) + "\n")
        base_args = [
            sys.executable,
            str(VALIDATOR_PATH),
            str(path),
            "--expected-snapshot-id",
            report["snapshot_id"],
            "--expected-lock-sha256",
            report["lock_sha256"],
            "--expected-verifier-sha256",
            report["verification"]["verifier"]["sha256"],
        ]
        ok = subprocess.run(
            [*base_args, "--now", now],
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("mode=consume", ok.stdout)

        wrong_verifier = subprocess.run(
            [
                *base_args[:-1],
                "0" * 64,
                "--now",
                now,
            ],
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(wrong_verifier.returncode, 1)
        self.assertIn(
            "$.verification.verifier.sha256: expected",
            wrong_verifier.stderr + wrong_verifier.stdout,
        )
        stale = subprocess.run(
            [*base_args, "--now", shift_utc(generated_at, 301)],
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(stale.returncode, 1)
        self.assertIn("stale", stale.stderr)
        boundary = subprocess.run(
            [*base_args, "--now", shift_utc(generated_at, 300)],
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(boundary.returncode, 0, boundary.stderr)
        future = subprocess.run(
            [*base_args, "--now", shift_utc(generated_at, -1)],
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(future.returncode, 1)
        self.assertIn("future", future.stderr)

        tampered = json.loads(json.dumps(report))
        tampered["verification"]["verifier"]["sha256"] = "0" * 64
        path.write_text(json.dumps(tampered, indent=2) + "\n", encoding="utf-8")
        proc = subprocess.run(
            [*base_args, "--now", now],
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn(
            "$.verification.verifier.sha256: expected",
            proc.stderr + proc.stdout,
        )

        for field_path, value in (
            (("verification", "performed"), False),
            (("verification", "checks", "package_signatures"), False),
            (("release_ready",), True),
            (("blockers",), ["ZK-030"]),
        ):
            mutated = json.loads(json.dumps(report))
            node = mutated
            for key in field_path[:-1]:
                node = node[key]
            node[field_path[-1]] = value
            result = VALIDATOR.validate_report(mutated, now=now)
            self.assertFalse(result.contract_valid, (field_path, result.errors))


@unittest.skipUnless(GPG_AVAILABLE, "gpg no disponible")
class DemoIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._fixture_tmp = tempfile.TemporaryDirectory(prefix="zk032-fixture-")
        cls.fixture = SYNTHETIC_FIXTURE.build_synthetic_snapshot(
            Path(cls._fixture_tmp.name) / "snapshot", MODULE
        )

    @classmethod
    def tearDownClass(cls):
        cls._fixture_tmp.cleanup()

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="zk032-test-")
        self.tmp = Path(self._tmp.name)
        self.root = self.tmp / "snapshot"
        shutil.copytree(self.fixture["root"], self.root)
        self.lock_path = self.tmp / "arch-snapshot.lock"
        self.report_path = self.tmp / "report.json"
        manifest = json.loads((self.root / "ARCH-SNAPSHOT.json").read_text(encoding="utf-8"))
        self.snapshot_id = manifest["arch_snapshot_id"]
        self.write_lock(self.load_lock_default())

    def tearDown(self):
        self._tmp.cleanup()

    def load_lock_default(self) -> dict:
        manifest_bytes = (self.root / "ARCH-SNAPSHOT.json").read_bytes()
        checksums_bytes = (self.root / "checksums.sha256").read_bytes()
        return base_lock(manifest_bytes, checksums_bytes, self.snapshot_id)

    def write_lock(self, lock: dict) -> None:
        self.lock_path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")

    def read_lock(self) -> dict:
        return json.loads(self.lock_path.read_text(encoding="utf-8"))

    def run_cli(self, allow_pending: bool = False, extra_args=None, snapshot_id=None, trust_domain="zankouria-production"):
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
            report = VALIDATOR.parse_strict_json(self.report_path.read_text(encoding="utf-8"))
        return result, report

    def assert_contract(self, report: dict):
        self.assertEqual(list(report.keys()), CONTRACT_TOP_KEYS)
        self.assertEqual(report["schema_version"], 1)
        self.assertIn(report["result"], ("pass", "fail"))
        self.assertEqual(report["scope"], "experimental")
        self.assertEqual(report["trust_domain"], "upstream-arch")
        self.assertIsInstance(report["snapshot_id"], str)
        self.assertTrue(report["snapshot_id"])
        self.assertRegex(report["lock_sha256"], r"^[0-9a-f]{64}$")
        if report["result"] == "pass":
            self.assertRegex(report["snapshot_id"], r"^arch-x86_64-\d{4}-\d{2}-\d{2}-[0-9a-f]{64}$")
        self.assertRegex(report["generated_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        dt.datetime.strptime(report["generated_at"], "%Y-%m-%dT%H:%M:%SZ")
        verification = report["verification"]
        self.assertEqual(list(verification.keys()), ["performed", "verifier", "checks"])
        self.assertIsInstance(verification["performed"], bool)
        verifier = verification["verifier"]
        self.assertEqual(list(verifier.keys()), ["name", "version", "sha256"])
        self.assertEqual(verifier["name"], "verify-arch-snapshot")
        self.assertIsInstance(verifier["version"], str)
        self.assertTrue(verifier["version"])
        self.assertEqual(verifier["sha256"], sha256_file(SCRIPT))
        checks = verification["checks"]
        self.assertEqual(list(checks.keys()), CONTRACT_CHECKS)
        self.assertTrue(all(isinstance(value, bool) for value in checks.values()))
        self.assertIs(report["release_ready"], False)
        self.assertIsInstance(report["blockers"], list)
        self.assertIn("ZK-030", report["blockers"])
        self.assertIn("ZK-007", report["blockers"])
        strict = VALIDATOR.validate_report(report, now=report["generated_at"])
        self.assertTrue(strict.contract_valid, strict.errors)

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

    def write_consistent_snapshot(self, manifest, changed_files=()) -> str:
        closure = MODULE.compute_closure_sha256(manifest)
        manifest["scope"]["closure_sha256"] = closure
        identity = MODULE.reconstruct_identity(manifest, closure)
        manifest["id_formula"]["identity_payload"] = json.loads(json.dumps(identity))
        identity_sha = MODULE.jcs_sha256(identity)
        manifest["id_formula"]["identity_sha256"] = identity_sha
        new_id = f"arch-{manifest['architecture']}-{manifest['snapshot_date_utc']}-{identity_sha}"
        manifest["arch_snapshot_id"] = new_id
        manifest_bytes = (
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
        ).encode("utf-8")
        (self.root / "ARCH-SNAPSHOT.json").write_bytes(manifest_bytes)
        checksums_path = self.root / "checksums.sha256"
        lines = []
        for line in checksums_path.read_text(encoding="utf-8").splitlines():
            digest, rel = line.split("  ", 1)
            if rel == "ARCH-SNAPSHOT.json":
                digest = sha256_bytes(manifest_bytes)
            elif rel in changed_files:
                digest = sha256_file(self.root / rel)
            lines.append(f"{digest}  {rel}")
        checksums_bytes = ("\n".join(lines) + "\n").encode("utf-8")
        checksums_path.write_bytes(checksums_bytes)
        lock = self.read_lock()
        lock["arch_snapshot_id"] = new_id
        lock["manifest_sha256"]["value"] = sha256_bytes(manifest_bytes)
        lock["checksums_sha256"]["value"] = sha256_bytes(checksums_bytes)
        self.write_lock(lock)
        self.snapshot_id = new_id
        return new_id

    def rewrite_db_fields(self, db_rel: str, pkg_name: str, updates: dict[str, str]) -> None:
        db_path = self.root / db_rel
        new_path = self.tmp / f"{db_path.name}.rewritten"
        with tarfile.open(db_path, "r:gz") as source, tarfile.open(new_path, "w:gz") as target:
            for member in source:
                if not member.isfile():
                    target.addfile(member)
                    continue
                handle = source.extractfile(member)
                data = handle.read() if handle is not None else b""
                if member.name.endswith("/desc"):
                    text = data.decode("utf-8")
                    if f"%NAME%\n{pkg_name}\n" in text:
                        for field, value in updates.items():
                            pattern = re.compile(rf"(?m)^{re.escape(field)}\n[^\n]*")
                            text, count = pattern.subn(
                                lambda _match, field=field, value=value: f"{field}\n{value}",
                                text,
                                count=1,
                            )
                            self.assertEqual(count, 1, (member.name, field))
                        data = text.encode("utf-8")
                        member.size = len(data)
                target.addfile(member, io.BytesIO(data))
        os.replace(new_path, db_path)

    def run_validator(self, *args):
        return subprocess.run(
            [sys.executable, str(VALIDATOR_PATH), str(self.report_path), *map(str, args)],
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )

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
        self.assert_contract(report)
        self.assertEqual(report["result"], "fail")
        self.assertFalse(report["release_ready"])
        self.assertGreater(len(report["blockers"]), 2)
        reason = " | ".join(str(item) for item in report["blockers"])
        self.assertRegex(reason, pattern)

    @unittest.skipUnless(GPG_AVAILABLE, "gpg no disponible")
    def test_positive_contract_v1_demo(self):
        self.report_path.write_text('{"generated_at":"2000-01-01T00:00:00Z"}', encoding="utf-8")
        before = {
            path.relative_to(self.root).as_posix(): sha256_file(path)
            for path in self.root.rglob("*")
            if path.is_file()
        }
        started = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        result, report = self.run_cli()
        ended = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        self.assertIn("PASS experimental", result.stdout)
        self.assert_contract(report)
        self.assertEqual(report["result"], "pass")
        self.assertEqual(report["snapshot_id"], self.snapshot_id)
        self.assertEqual(report["lock_sha256"], sha256_file(self.lock_path))
        generated = dt.datetime.strptime(
            report["generated_at"], "%Y-%m-%dT%H:%M:%SZ"
        ).replace(tzinfo=dt.timezone.utc)
        self.assertGreaterEqual(generated, started)
        self.assertLessEqual(generated, ended)
        self.assertNotEqual(report["generated_at"], "2000-01-01T00:00:00Z")
        self.assertTrue(report["verification"]["performed"])
        self.assertEqual(
            report["verification"]["checks"],
            {name: True for name in CONTRACT_CHECKS},
        )
        self.assertEqual(report["blockers"], ["ZK-030", "ZK-007"])
        self.assertEqual(report["verification"]["verifier"]["sha256"], sha256_file(SCRIPT))
        self.assertIn(
            "checks=lock_schema:true,file_hashes:true,package_signatures:true,database_integrity:true",
            result.stdout,
        )
        after = {
            path.relative_to(self.root).as_posix(): sha256_file(path)
            for path in self.root.rglob("*")
            if path.is_file()
        }
        self.assertEqual(before, after)

    @unittest.skipUnless(GPG_AVAILABLE, "gpg no disponible")
    def test_legacy_allow_pending_flag_still_accepted(self):
        result, report = self.run_cli(allow_pending=True)
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        self.assert_contract(report)
        self.assertEqual(report["result"], "pass")
        self.assertTrue(all(report["verification"]["checks"].values()))

    @unittest.skipUnless(GPG_AVAILABLE, "gpg no disponible")
    def test_positive_with_explicit_evaluation_time(self):
        result, report = self.run_cli(
            extra_args=["--evaluation-time", "2026-12-15T22:00:00Z"],
        )
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        self.assert_contract(report)
        self.assertEqual(report["result"], "pass")
        self.assertTrue(all(report["verification"]["checks"].values()))

    def test_lock_with_root_fingerprint_rejected(self):
        lock = self.read_lock()
        lock["root_fingerprint"] = "0" * 64
        self.write_lock(lock)
        result, report = self.run_cli()
        self.assert_fail(result, report, "lock_schema.*root_fingerprint")
        self.assertTrue(report["verification"]["performed"])
        self.assertEqual(
            report["verification"]["checks"],
            {name: False for name in CONTRACT_CHECKS},
        )

    def test_lock_missing_required_field_rejected(self):
        lock = self.read_lock()
        del lock["manifest_role"]
        self.write_lock(lock)
        result, report = self.run_cli()
        self.assert_fail(result, report, "lock_schema.*manifest_role")
        self.assertTrue(report["verification"]["performed"])
        self.assertFalse(report["verification"]["checks"]["lock_schema"])

    def test_lock_invalid_json_reports_partial_contract(self):
        self.lock_path.write_text("{not json", encoding="utf-8")
        result, report = self.run_cli()
        self.assert_fail(result, report, "lock_schema.*JSON invalido")
        self.assertTrue(report["verification"]["performed"])
        self.assertEqual(report["snapshot_id"], self.snapshot_id)
        self.assertEqual(report["lock_sha256"], sha256_file(self.lock_path))
        self.assertEqual(
            report["verification"]["checks"],
            {name: False for name in CONTRACT_CHECKS},
        )

    def test_missing_lock_file_reports_partial_contract(self):
        self.lock_path.unlink()
        result, report = self.run_cli()
        self.assert_fail(result, report, "lock_schema.*no existe|lock_schema.*no se pudo")
        self.assertTrue(report["verification"]["performed"])
        self.assertEqual(report["lock_sha256"], "0" * 64)
        self.assertFalse(report["verification"]["checks"]["lock_schema"])

    def test_invalid_snapshot_id_preflight_performed_false(self):
        result, report = self.run_cli(snapshot_id="latest")
        self.assert_fail(result, report, "preflight.*snapshot-id|preflight.*ID")
        self.assertFalse(report["verification"]["performed"])
        self.assertEqual(report["snapshot_id"], self.snapshot_id)
        self.assertEqual(report["lock_sha256"], sha256_file(self.lock_path))
        self.assertEqual(
            report["verification"]["checks"],
            {name: False for name in CONTRACT_CHECKS},
        )

    def test_missing_arguments_preflight_writes_contract_json(self):
        command = [
            sys.executable,
            str(SCRIPT),
            "--report",
            str(self.report_path),
        ]
        result = subprocess.run(command, text=True, capture_output=True, timeout=30, check=False)
        report = json.loads(self.report_path.read_text(encoding="utf-8"))
        self.assert_fail(result, report, "preflight.*falta argumento")
        self.assertFalse(report["verification"]["performed"])
        self.assertEqual(report["snapshot_id"], "unavailable")
        self.assertEqual(report["lock_sha256"], "0" * 64)
        self.assertEqual(
            report["verification"]["checks"],
            {name: False for name in CONTRACT_CHECKS},
        )

    def test_failure_report_generated_at_is_fresh(self):
        self.report_path.write_text(
            json.dumps({"generated_at": "2000-01-01T00:00:00Z", "result": "pass"}),
            encoding="utf-8",
        )
        self.lock_path.write_text("{bad", encoding="utf-8")
        started = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        result, report = self.run_cli()
        ended = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        self.assert_fail(result, report, "lock_schema")
        generated = dt.datetime.strptime(
            report["generated_at"], "%Y-%m-%dT%H:%M:%SZ"
        ).replace(tzinfo=dt.timezone.utc)
        self.assertGreaterEqual(generated, started)
        self.assertLessEqual(generated, ended)
        self.assertNotEqual(report["generated_at"], "2000-01-01T00:00:00Z")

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
        self.assert_fail(result, report, "database_integrity.*DB core: sha256 no coincide")
        self.assertTrue(report["verification"]["performed"])
        self.assertEqual(
            report["verification"]["checks"],
            {
                "lock_schema": True,
                "file_hashes": True,
                "package_signatures": False,
                "database_integrity": False,
            },
        )

    def test_missing_gpg_binary_fails_at_signatures_with_partial_checks(self):
        result, report = self.run_cli(extra_args=["--gpg-bin", "/nonexistent/gpg-zk032"])
        self.assert_fail(result, report, "package_signatures.*gpg no disponible")
        self.assertTrue(report["verification"]["performed"])
        self.assertEqual(
            report["verification"]["checks"],
            {
                "lock_schema": True,
                "file_hashes": True,
                "package_signatures": False,
                "database_integrity": True,
            },
        )

    def test_package_tampered_rejected(self):
        self.flip_byte("repos/core/os/x86_64/pacman-7.1.0.r9.g54d9411-4-x86_64.pkg.tar.zst")
        result, report = self.run_cli()
        self.assert_fail(result, report, "checksum no coincide")

    def test_package_tampered_with_recomputed_checksums_rejected(self):
        self.flip_byte("repos/extra/os/x86_64/sddm-0.21.0-7-x86_64.pkg.tar.zst")
        self.refresh_checksums_and_lock_for_file("repos/extra/os/x86_64/sddm-0.21.0-7-x86_64.pkg.tar.zst")
        result, report = self.run_cli()
        self.assert_fail(result, report, "database_integrity.*sha256 de archivo")
        self.assertTrue(report["verification"]["performed"])
        self.assertEqual(
            report["verification"]["checks"],
            {
                "lock_schema": True,
                "file_hashes": True,
                "package_signatures": False,
                "database_integrity": False,
            },
        )

    def test_signature_tampered_rejected(self):
        self.flip_byte("repos/extra/os/x86_64/sddm-0.21.0-7-x86_64.pkg.tar.zst.sig", offset=10)
        result, report = self.run_cli()
        self.assert_fail(result, report, "file_hashes.*checksum no coincide")
        self.assertTrue(report["verification"]["checks"]["lock_schema"])
        self.assertFalse(report["verification"]["checks"]["file_hashes"])
        self.assertFalse(report["verification"]["checks"]["database_integrity"])
        self.assertFalse(report["verification"]["checks"]["package_signatures"])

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

    def test_report_path_inside_snapshot_and_lock_collision_rejected(self):
        original_report = self.report_path
        inside = self.root / "report.json"
        self.report_path = inside
        result, _ = self.run_cli()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--report", result.stderr)
        self.assertFalse(inside.exists())

        original_lock = self.lock_path.read_bytes()
        self.report_path = self.lock_path
        result, _ = self.run_cli()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--report", result.stderr)
        self.assertEqual(self.lock_path.read_bytes(), original_lock)
        self.report_path = original_report

    def test_stale_report_overwritten_on_preflight_failure(self):
        self.report_path.write_text(
            json.dumps({"result": "pass", "generated_at": "2000-01-01T00:00:00Z"}),
            encoding="utf-8",
        )
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--report", str(self.report_path)],
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        report = VALIDATOR.parse_strict_json(self.report_path.read_text(encoding="utf-8"))
        self.assert_fail(proc, report, "preflight.*falta argumento")
        self.assertNotEqual(report["generated_at"], "2000-01-01T00:00:00Z")
        self.assertFalse(report["verification"]["performed"])
        self.assertEqual(
            report["verification"]["checks"],
            {name: False for name in CONTRACT_CHECKS},
        )
        cli = self.run_validator(
            "--expected-verifier-sha256",
            sha256_file(SCRIPT),
            "--now",
            report["generated_at"],
        )
        self.assertEqual(cli.returncode, 1, cli.stdout)
        self.assertIn("never accepted as success", cli.stderr)

    def test_duplicate_json_keys_in_lock_and_manifest_rejected(self):
        lock_text = self.lock_path.read_text(encoding="utf-8")
        duplicate_lock = lock_text.replace(
            '"schema_version": "1.0",',
            '"schema_version": "1.0",\n  "schema_version": "1.0",',
            1,
        )
        self.assertNotEqual(duplicate_lock, lock_text)
        self.lock_path.write_text(duplicate_lock, encoding="utf-8")
        result, report = self.run_cli()
        self.assert_fail(result, report, "lock_schema.*clave duplicada")
        self.assertEqual(report["snapshot_id"], self.snapshot_id)
        self.assertTrue(report["verification"]["performed"])
        self.assertEqual(
            report["verification"]["checks"],
            {name: False for name in CONTRACT_CHECKS},
        )

        self.write_lock(self.load_lock_default())
        manifest_path = self.root / "ARCH-SNAPSHOT.json"
        manifest_text = manifest_path.read_text(encoding="utf-8")
        duplicate_manifest = manifest_text.replace(
            '"schema_version": "1.0",',
            '"schema_version": "1.0",\n  "schema_version": "1.0",',
            1,
        )
        self.assertNotEqual(duplicate_manifest, manifest_text)
        manifest_bytes = duplicate_manifest.encode("utf-8")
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
        result, report = self.run_cli()
        self.assert_fail(result, report, "ARCH-SNAPSHOT.json.*clave duplicada")
        self.assertEqual(report["snapshot_id"], self.snapshot_id)
        self.assertFalse(report["verification"]["checks"]["lock_schema"])
        self.assertFalse(report["verification"]["checks"]["file_hashes"])

    def test_missing_manifest_or_checksums_rejected(self):
        for rel in ("ARCH-SNAPSHOT.json", "checksums.sha256"):
            with self.subTest(missing=rel):
                if self.root.exists():
                    shutil.rmtree(self.root)
                shutil.copytree(self.fixture["root"], self.root)
                self.write_lock(self.load_lock_default())
                self.report_path.unlink(missing_ok=True)
                (self.root / rel).unlink()
                result, report = self.run_cli()
                self.assert_fail(
                    result, report, rf"{re.escape(rel)}.*(no existe|no se pudo)"
                )
                self.assertTrue(report["verification"]["performed"])
                self.assertFalse(report["verification"]["checks"]["lock_schema"])

    def test_missing_package_file_rejected(self):
        target = self.root / "repos/extra/os/x86_64/sddm-0.21.0-7-x86_64.pkg.tar.zst"
        target.unlink()
        result, report = self.run_cli()
        self.assert_fail(result, report, "faltan=.*sddm")
        self.assertTrue(report["verification"]["checks"]["lock_schema"])
        self.assertFalse(report["verification"]["checks"]["file_hashes"])

    def test_snapshot_incomplete_scope_count_rejected(self):
        self.refresh_manifest_pin(
            lambda manifest: manifest["scope"].__setitem__("package_count", 2)
        )
        result, report = self.run_cli()
        self.assert_fail(result, report, "package_count")

    def test_manifest_signature_wrong_trust_domain_rejected(self):
        self.refresh_manifest_pin(
            lambda manifest: manifest["packages"][0]["signature"].__setitem__(
                "trust_domain", "zankouria-production"
            )
        )
        result, report = self.run_cli()
        self.assert_fail(result, report, "trust_domain")

    @unittest.skipUnless(GPG_AVAILABLE, "gpg no disponible")
    def test_wrong_keyring_rejected_at_signature_stage_with_partial_checks(self):
        manifest = json.loads(
            (self.root / "ARCH-SNAPSHOT.json").read_text(encoding="utf-8")
        )
        rel = "keyring/archlinux-keyring-20261204-1/archlinux.gpg"
        bad_keyring = b"not an openpgp keyring\n"
        (self.root / rel).write_bytes(bad_keyring)
        for item in manifest["keyring"]["extracted_files"]:
            if item["path"] == "archlinux.gpg":
                item["sha256"] = sha256_bytes(bad_keyring)
                item["size_bytes"] = len(bad_keyring)
        self.write_consistent_snapshot(manifest, changed_files=(rel,))
        result, report = self.run_cli()
        self.assert_fail(result, report, "package_signatures.*gpg")
        self.assertEqual(
            report["verification"]["checks"],
            {
                "lock_schema": True,
                "file_hashes": True,
                "package_signatures": False,
                "database_integrity": True,
            },
        )

    @unittest.skipUnless(GPG_AVAILABLE, "gpg no disponible")
    def test_invalid_package_signature_rejected_by_gpg_with_partial_checks(self):
        manifest = json.loads(
            (self.root / "ARCH-SNAPSHOT.json").read_text(encoding="utf-8")
        )
        pkg = next(item for item in manifest["packages"] if item["name"] == "pacman")
        pkg_rel = f"repos/core/os/x86_64/{pkg['filename']}"
        pkg_path = self.root / pkg_rel
        data = bytearray(pkg_path.read_bytes())
        data[100] ^= 0x01
        pkg_path.write_bytes(bytes(data))
        new_sha = sha256_bytes(bytes(data))
        db_rel = "repos/core/os/x86_64/core.db"
        self.rewrite_db_fields(db_rel, "pacman", {"%SHA256SUM%": new_sha})
        db_path = self.root / db_rel
        pkg["sha256"] = new_sha
        repo = next(item for item in manifest["repositories"] if item["name"] == "core")
        repo["db_sha256"] = sha256_file(db_path)
        repo["db_size_bytes"] = db_path.stat().st_size
        self.write_consistent_snapshot(manifest, changed_files=(pkg_rel, db_rel))
        result, report = self.run_cli()
        self.assert_fail(result, report, "package_signatures.*(firma invalida|firma valida|gpg)")
        self.assertEqual(
            report["verification"]["checks"],
            {
                "lock_schema": True,
                "file_hashes": True,
                "package_signatures": False,
                "database_integrity": True,
            },
        )

    @unittest.skipUnless(GPG_AVAILABLE, "gpg no disponible")
    def test_invalid_signature_file_rejected_by_gpg_with_partial_checks(self):
        import base64

        manifest = json.loads(
            (self.root / "ARCH-SNAPSHOT.json").read_text(encoding="utf-8")
        )
        pkg = next(item for item in manifest["packages"] if item["name"] == "pacman")
        pkg_rel = f"repos/core/os/x86_64/{pkg['filename']}"
        sig_rel = pkg_rel + ".sig"
        sig_path = self.root / sig_rel
        sig_data = bytearray(sig_path.read_bytes())
        sig_data[-1] ^= 0x01
        new_sig = bytes(sig_data)
        sig_path.write_bytes(new_sig)
        pkg["signature"]["sha256"] = sha256_bytes(new_sig)
        pkg["signature"]["size_bytes"] = len(new_sig)
        db_rel = "repos/core/os/x86_64/core.db"
        self.rewrite_db_fields(
            db_rel,
            "pacman",
            {"%PGPSIG%": base64.b64encode(new_sig).decode("ascii")},
        )
        db_path = self.root / db_rel
        repo = next(item for item in manifest["repositories"] if item["name"] == "core")
        repo["db_sha256"] = sha256_file(db_path)
        repo["db_size_bytes"] = db_path.stat().st_size
        self.write_consistent_snapshot(manifest, changed_files=(sig_rel, db_rel))
        result, report = self.run_cli()
        self.assert_fail(result, report, "package_signatures.*(firma invalida|firma valida|gpg)")
        self.assertEqual(
            report["verification"]["checks"],
            {
                "lock_schema": True,
                "file_hashes": True,
                "package_signatures": False,
                "database_integrity": True,
            },
        )

    @unittest.skipUnless(GPG_AVAILABLE, "gpg no disponible")
    def test_emitted_pass_report_strict_validator_consume_and_freshness(self):
        result, report = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(report["result"], "pass")
        verifier_sha = sha256_file(SCRIPT)
        lock_sha = sha256_file(self.lock_path)
        self.assertEqual(report["verification"]["verifier"]["sha256"], verifier_sha)
        consume = VALIDATOR.validate_report(
            report,
            expected_snapshot_id=self.snapshot_id,
            expected_lock_sha256=lock_sha,
            expected_verifier_sha256=verifier_sha,
            now=report["generated_at"],
        )
        self.assertTrue(consume.contract_valid, consume.errors)
        self.assertTrue(consume.accepted, consume.errors)

        cli_args = [
            "--expected-snapshot-id",
            self.snapshot_id,
            "--expected-lock-sha256",
            lock_sha,
            "--expected-verifier-sha256",
            verifier_sha,
        ]
        ok = self.run_validator(*cli_args, "--now", report["generated_at"])
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("mode=consume", ok.stdout)
        boundary = self.run_validator(
            *cli_args, "--now", shift_utc(report["generated_at"], 300)
        )
        self.assertEqual(boundary.returncode, 0, boundary.stderr)
        stale = self.run_validator(
            *cli_args, "--now", shift_utc(report["generated_at"], 301)
        )
        self.assertEqual(stale.returncode, 1, stale.stdout)
        self.assertIn("stale", stale.stderr)

        wrong_verifier = self.run_validator(
            "--expected-snapshot-id",
            self.snapshot_id,
            "--expected-lock-sha256",
            lock_sha,
            "--expected-verifier-sha256",
            "0" * 64,
            "--now",
            report["generated_at"],
        )
        self.assertEqual(wrong_verifier.returncode, 1, wrong_verifier.stdout)
        self.assertIn(
            "expected", (wrong_verifier.stderr + wrong_verifier.stdout).lower()
        )
        wrong_snapshot = self.run_validator(
            "--expected-snapshot-id",
            f"arch-x86_64-2026-12-10-{'0' * 64}",
            "--expected-lock-sha256",
            lock_sha,
            "--expected-verifier-sha256",
            verifier_sha,
            "--now",
            report["generated_at"],
        )
        self.assertEqual(wrong_snapshot.returncode, 1, wrong_snapshot.stdout)
        wrong_lock = self.run_validator(
            "--expected-snapshot-id",
            self.snapshot_id,
            "--expected-lock-sha256",
            "0" * 64,
            "--expected-verifier-sha256",
            verifier_sha,
            "--now",
            report["generated_at"],
        )
        self.assertEqual(wrong_lock.returncode, 1, wrong_lock.stdout)
        schema = self.run_validator("--now", report["generated_at"])
        self.assertEqual(schema.returncode, 0, schema.stderr)
        self.assertIn("mode=schema", schema.stdout)


if __name__ == "__main__":
    unittest.main()
