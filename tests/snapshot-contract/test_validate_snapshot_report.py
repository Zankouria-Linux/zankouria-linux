#!/usr/bin/env python3
"""Conformance tests for the experimental verify-arch-snapshot report v1 contract.

Uses only the Python standard library and never uses real signing keys.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools" / "snapshot-contract"
VALIDATOR = TOOLS / "validate_snapshot_report.py"
SCHEMA_PATH = TOOLS / "snapshot-report.schema.json"

sys.path.insert(0, str(TOOLS))
import validate_snapshot_report as vsr  # noqa: E402

SNAPSHOT_ID = "arch-2026.12.16"
LOCK_SHA = "1" * 64
VERIFIER_SHA = "2" * 64
OTHER_SHA = "3" * 64
GENERATED_AT = "2026-12-16T04:00:00Z"
NOW = "2026-12-16T04:01:00Z"


def valid_pass() -> dict:
    return {
        "schema_version": 1,
        "result": "pass",
        "scope": "experimental",
        "trust_domain": "upstream-arch",
        "snapshot_id": SNAPSHOT_ID,
        "lock_sha256": LOCK_SHA,
        "generated_at": GENERATED_AT,
        "verification": {
            "performed": True,
            "verifier": {
                "name": "verify-arch-snapshot",
                "version": "0.1.0-experimental",
                "sha256": VERIFIER_SHA,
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


def valid_fail() -> dict:
    report = valid_pass()
    report["result"] = "fail"
    report["verification"]["performed"] = False
    report["verification"]["checks"] = {
        "lock_schema": False,
        "file_hashes": False,
        "package_signatures": False,
        "database_integrity": False,
    }
    report["blockers"] = ["ZK-032"]
    return report


def consume_args(
    *,
    snapshot_id: str = SNAPSHOT_ID,
    lock_sha: str = LOCK_SHA,
    verifier_sha: str = VERIFIER_SHA,
    now: str = NOW,
    max_age: int | None = None,
) -> list[str]:
    args = [
        "--expected-snapshot-id",
        snapshot_id,
        "--expected-lock-sha256",
        lock_sha,
        "--expected-verifier-sha256",
        verifier_sha,
        "--now",
        now,
    ]
    if max_age is not None:
        args += ["--max-age-seconds", str(max_age)]
    return args


def run_cli(report: dict | None = None, args: list[str] | None = None, raw: str | None = None):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "snapshot-report.json"
        if raw is not None:
            path.write_text(raw, encoding="utf-8")
        else:
            path.write_text(json.dumps(report), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(VALIDATOR), str(path), *(args or [])],
            capture_output=True,
            text=True,
            check=False,
        )


def without_path(path: tuple[str, ...]) -> dict:
    report = valid_pass()
    node = report
    for key in path[:-1]:
        node = node[key]
    del node[path[-1]]
    return report


class SchemaFileTests(unittest.TestCase):
    def test_schema_is_strict_draft_2020_12(self) -> None:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")

        object_nodes: list[str] = []

        def walk(node: object, path: str = "$") -> None:
            if isinstance(node, dict):
                if node.get("type") == "object":
                    object_nodes.append(path)
                    self.assertIs(node.get("additionalProperties"), False, path)
                    self.assertEqual(
                        set(node.get("required", [])),
                        set(node.get("properties", {})),
                        f"{path}: required must match properties",
                    )
                for key, value in node.items():
                    walk(value, f"{path}.{key}")
            elif isinstance(node, list):
                for index, value in enumerate(node):
                    walk(value, f"{path}[{index}]")

        walk(schema)
        self.assertGreaterEqual(len(object_nodes), 5)

        properties = schema["properties"]
        self.assertEqual(properties["schema_version"]["const"], 1)
        self.assertEqual(properties["result"]["enum"], ["pass", "fail"])
        self.assertEqual(properties["scope"]["const"], "experimental")
        self.assertEqual(properties["trust_domain"]["const"], "upstream-arch")
        self.assertEqual(properties["release_ready"]["const"], False)
        self.assertTrue(properties["blockers"]["uniqueItems"])
        self.assertEqual(schema["$defs"]["sha256Lower"]["pattern"], "^[0-9a-f]{64}$")
        self.assertEqual(
            schema["$defs"]["verifier"]["properties"]["name"]["const"],
            "verify-arch-snapshot",
        )
        self.assertIn("Z$", properties["generated_at"]["pattern"])
        serialized = json.dumps(schema)
        self.assertIn("ZK-030", serialized)
        self.assertIn("ZK-007", serialized)


class ContractSemanticsTests(unittest.TestCase):
    def assert_contract_invalid(self, report: object, fragment: str | None = None):
        result = vsr.validate_report(report, now=NOW)
        self.assertFalse(result.contract_valid, result)
        self.assertFalse(result.accepted, result)
        if fragment is not None:
            self.assertTrue(
                any(fragment in error for error in result.errors),
                f"{fragment!r} not in {result.errors}",
            )
        return result

    def test_valid_pass_experimental_schema_and_consume(self) -> None:
        report = valid_pass()
        schema_result = vsr.validate_report(report)
        self.assertTrue(schema_result.contract_valid)
        self.assertTrue(schema_result.accepted)
        self.assertEqual(schema_result.mode, "schema")
        self.assertEqual(schema_result.result, "pass")

        fresh_schema = vsr.validate_report(report, now=NOW)
        self.assertTrue(fresh_schema.contract_valid)
        self.assertTrue(fresh_schema.accepted)

        consume_result = vsr.validate_report(
            report,
            expected_snapshot_id=SNAPSHOT_ID,
            expected_lock_sha256=LOCK_SHA,
            expected_verifier_sha256=VERIFIER_SHA,
            now=NOW,
        )
        self.assertTrue(consume_result.contract_valid)
        self.assertTrue(consume_result.accepted)
        self.assertEqual(consume_result.mode, "consume")
        self.assertEqual(consume_result.errors, ())

    def test_valid_pass_fractional_seconds_timestamp(self) -> None:
        report = valid_pass()
        report["generated_at"] = "2026-12-16T04:00:00.123456Z"
        result = vsr.validate_report(report, now="2026-12-16T04:01:00Z")
        self.assertTrue(result.contract_valid, result.errors)
        self.assertTrue(result.accepted, result.errors)

    def test_valid_fail_well_formed_schema_mode(self) -> None:
        report = valid_fail()
        result = vsr.validate_report(report)
        self.assertTrue(result.contract_valid, result.errors)
        self.assertTrue(result.accepted)
        self.assertEqual(result.result, "fail")

        fresh = vsr.validate_report(report, now=NOW)
        self.assertTrue(fresh.contract_valid, fresh.errors)
        self.assertTrue(fresh.accepted)

        consume = vsr.validate_report(
            report,
            expected_snapshot_id=SNAPSHOT_ID,
            expected_lock_sha256=LOCK_SHA,
            expected_verifier_sha256=VERIFIER_SHA,
            now=NOW,
        )
        self.assertTrue(consume.contract_valid)
        self.assertFalse(consume.accepted)
        self.assertTrue(any("never accepted as success" in e for e in consume.errors))

    def test_fail_allows_any_check_values_and_blockers_schema(self) -> None:
        report = valid_fail()
        report["verification"]["performed"] = True
        report["verification"]["checks"]["lock_schema"] = True
        report["blockers"] = []
        result = vsr.validate_report(report)
        self.assertTrue(result.contract_valid, result.errors)
        self.assertTrue(result.accepted)

    def test_missing_required_field_all_levels(self) -> None:
        paths = [
            ("schema_version",),
            ("result",),
            ("scope",),
            ("trust_domain",),
            ("snapshot_id",),
            ("lock_sha256",),
            ("generated_at",),
            ("verification",),
            ("release_ready",),
            ("blockers",),
            ("verification", "performed"),
            ("verification", "verifier"),
            ("verification", "checks"),
            ("verification", "verifier", "name"),
            ("verification", "verifier", "version"),
            ("verification", "verifier", "sha256"),
            ("verification", "checks", "lock_schema"),
            ("verification", "checks", "file_hashes"),
            ("verification", "checks", "package_signatures"),
            ("verification", "checks", "database_integrity"),
        ]
        for path in paths:
            with self.subTest(path=".".join(path)):
                self.assert_contract_invalid(without_path(path), "missing required field")

    def test_pass_requires_performed_true(self) -> None:
        report = valid_pass()
        report["verification"]["performed"] = False
        result = self.assert_contract_invalid(report, "must be true when result is 'pass'")
        self.assertTrue(any("performed" in error for error in result.errors))

    def test_pass_requires_all_checks_true(self) -> None:
        for check in (
            "lock_schema",
            "file_hashes",
            "package_signatures",
            "database_integrity",
        ):
            with self.subTest(check=check):
                report = valid_pass()
                report["verification"]["checks"][check] = False
                self.assert_contract_invalid(
                    report,
                    f"$.verification.checks.{check}: must be true when result is 'pass'",
                )

    def test_pass_requires_both_blockers(self) -> None:
        for blockers in (
            [],
            ["ZK-030"],
            ["ZK-007"],
            ["ZK-032"],
        ):
            with self.subTest(blockers=blockers):
                report = valid_pass()
                report["blockers"] = blockers
                result = self.assert_contract_invalid(report)
                errors = "\n".join(result.errors)
                if "ZK-030" not in blockers:
                    self.assertIn("ZK-030", errors)
                if "ZK-007" not in blockers:
                    self.assertIn("ZK-007", errors)

    def test_blockers_must_be_unique(self) -> None:
        for result_value in ("pass", "fail"):
            with self.subTest(result=result_value):
                report = valid_pass()
                report["result"] = result_value
                report["blockers"] = ["ZK-030", "ZK-007", "ZK-030"]
                self.assert_contract_invalid(report, "duplicate blocker")

    def test_release_ready_true_invalid_for_pass_and_fail(self) -> None:
        for report in (valid_pass(), valid_fail()):
            with self.subTest(result=report["result"]):
                report = copy.deepcopy(report)
                report["release_ready"] = True
                self.assert_contract_invalid(report, "release_ready")

    def test_wrong_scope_trust_domain_and_schema_version(self) -> None:
        cases = [
            ("trust_domain", "upstream", "trust_domain"),
            ("scope", "production", "scope"),
            ("schema_version", 2, "schema_version"),
            ("schema_version", "1", "schema_version"),
            ("schema_version", True, "schema_version"),
            ("schema_version", 1.0, "schema_version"),
        ]
        for field, value, fragment in cases:
            with self.subTest(field=field, value=value):
                report = valid_pass()
                report[field] = value
                self.assert_contract_invalid(report, fragment)

    def test_verifier_identity_name_and_version(self) -> None:
        cases = [
            ("name", "other-verifier", "name"),
            ("name", "", "name"),
            ("name", None, "name"),
            ("version", "", "version"),
            ("version", "   ", "version"),
            ("version", 1, "version"),
            ("sha256", "2" * 63, "sha256"),
            ("sha256", "A" * 64, "sha256"),
            ("sha256", "g" * 64, "sha256"),
            ("sha256", 22, "sha256"),
        ]
        for field, value, fragment in cases:
            with self.subTest(field=field, value=value):
                report = valid_pass()
                report["verification"]["verifier"][field] = value
                self.assert_contract_invalid(report, fragment)

    def test_snapshot_and_lock_well_formed(self) -> None:
        for value in ("", "   ", 1, None, [], {}):
            with self.subTest(field="snapshot_id", value=value):
                report = valid_pass()
                report["snapshot_id"] = value
                self.assert_contract_invalid(report, "snapshot_id")
        for value in ("1" * 63, "1" * 65, "A" * 64, "g" * 64, "", 123, None):
            with self.subTest(field="lock_sha256", value=value):
                report = valid_pass()
                report["lock_sha256"] = value
                self.assert_contract_invalid(report, "lock_sha256")

    def test_generated_at_strict_rfc3339_utc(self) -> None:
        bad_values = [
            "2026-12-16T04:00:00+00:00",
            "2026-12-16T04:00:00",
            "2026-12-16t04:00:00Z",
            "2026-12-16T04:00:00z",
            "2026-13-16T04:00:00Z",
            "2026-02-30T04:00:00Z",
            "2026-12-16 04:00:00Z",
            1765857600,
            None,
            ["2026-12-16T04:00:00Z"],
        ]
        for value in bad_values:
            with self.subTest(value=value):
                report = valid_pass()
                report["generated_at"] = value
                self.assert_contract_invalid(report, "generated_at")

    def test_unexpected_fields_top_level_and_nested(self) -> None:
        paths = [
            ("extra",),
            ("verification", "extra"),
            ("verification", "verifier", "extra"),
            ("verification", "checks", "extra"),
        ]
        for path in paths:
            with self.subTest(path=path):
                report = valid_pass()
                node = report
                for key in path[:-1]:
                    node = node[key]
                node[path[-1]] = "unexpected"
                result = self.assert_contract_invalid(report, "unexpected field")
                self.assertTrue(any("." in e for e in result.errors))

    def test_unexpected_types(self) -> None:
        cases = [
            ("result", 1),
            ("result", "maybe"),
            ("result", None),
            ("blockers", "ZK-030"),
            ("blockers", {"ZK-030": True}),
            ("blockers", [1]),
            ("blockers", [""]),
            ("blockers", ["   "]),
            ("verification", []),
            ("verification", None),
            ("release_ready", 0),
            ("release_ready", 1),
        ]
        for field, value in cases:
            with self.subTest(field=field, value=value):
                report = valid_pass()
                report[field] = value
                self.assert_contract_invalid(report, field)

        nested_cases = [
            (("verification", "performed"), "true"),
            (("verification", "performed"), 1),
            (("verification", "verifier"), []),
            (("verification", "verifier"), None),
            (("verification", "checks"), []),
            (("verification", "checks"), None),
            (("verification", "checks", "lock_schema"), 1),
            (("verification", "checks", "file_hashes"), "true"),
        ]
        for path, value in nested_cases:
            with self.subTest(path=".".join(path), value=value):
                report = valid_pass()
                node = report
                for key in path[:-1]:
                    node = node[key]
                node[path[-1]] = value
                self.assert_contract_invalid(report, path[-1])

    def test_top_level_must_be_json_object(self) -> None:
        for report in ([], {}, None, "pass", 1):
            with self.subTest(report=report):
                result = vsr.validate_report(report)
                self.assertFalse(result.contract_valid)
                self.assertFalse(result.accepted)


class ConsumptionAndFreshnessTests(unittest.TestCase):
    def test_expected_identity_mismatches_fail_consume(self) -> None:
        cases = [
            ("snapshot_id", {"expected_snapshot_id": "arch-other"}),
            ("lock_sha256", {"expected_lock_sha256": OTHER_SHA}),
            ("verifier", {"expected_verifier_sha256": OTHER_SHA}),
        ]
        for name, overrides in cases:
            with self.subTest(case=name):
                kwargs = {
                    "expected_snapshot_id": SNAPSHOT_ID,
                    "expected_lock_sha256": LOCK_SHA,
                    "expected_verifier_sha256": VERIFIER_SHA,
                    "now": NOW,
                }
                kwargs.update(overrides)
                result = vsr.validate_report(valid_pass(), **kwargs)
                self.assertTrue(result.contract_valid)
                self.assertFalse(result.accepted)
                self.assertTrue(
                    any(name.split("_")[0] in error for error in result.errors),
                    result.errors,
                )

    def test_schema_mode_accepts_pass_without_expected_hash(self) -> None:
        result = vsr.validate_report(valid_pass(), mode="schema")
        self.assertTrue(result.accepted)
        self.assertEqual(result.mode, "schema")

    def test_consume_requires_expected_verifier_sha_for_pass(self) -> None:
        result = vsr.validate_report(
            valid_pass(),
            mode="consume",
            expected_snapshot_id=SNAPSHOT_ID,
            expected_lock_sha256=LOCK_SHA,
            now=NOW,
        )
        self.assertTrue(result.contract_valid)
        self.assertFalse(result.accepted)
        self.assertTrue(
            any("expected_verifier_sha256 is required" in e for e in result.errors)
        )

    def test_consume_partial_expected_verifier_only_is_bound(self) -> None:
        result = vsr.validate_report(
            valid_pass(),
            expected_verifier_sha256=VERIFIER_SHA,
            now=NOW,
        )
        self.assertTrue(result.contract_valid)
        self.assertTrue(result.accepted)
        self.assertEqual(result.mode, "consume")

    def test_expected_arguments_require_consume_mode(self) -> None:
        with self.assertRaises(ValueError):
            vsr.validate_report(
                valid_pass(), mode="schema", expected_verifier_sha256=VERIFIER_SHA
            )

    def test_invalid_arguments_raise_value_error(self) -> None:
        invalid_calls = [
            {"max_age_seconds": -1},
            {"max_age_seconds": True},
            {"max_age_seconds": "300"},
            {"now": "2026-12-16T04:00:00+00:00"},
            {"now": "not-a-time"},
            {"expected_snapshot_id": ""},
            {"expected_lock_sha256": "A" * 64},
            {"expected_verifier_sha256": "2" * 63},
        ]
        for kwargs in invalid_calls:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    vsr.validate_report(valid_pass(), **kwargs)

    def test_staleness_default_window_and_override(self) -> None:
        report = valid_pass()
        report["generated_at"] = "2026-12-16T04:00:00Z"

        stale = vsr.validate_report(
            report,
            expected_snapshot_id=SNAPSHOT_ID,
            expected_lock_sha256=LOCK_SHA,
            expected_verifier_sha256=VERIFIER_SHA,
            now="2026-12-16T04:06:00Z",
        )
        self.assertTrue(stale.contract_valid)
        self.assertFalse(stale.accepted)
        self.assertTrue(any("stale" in error for error in stale.errors))

        within = vsr.validate_report(
            report,
            expected_snapshot_id=SNAPSHOT_ID,
            expected_lock_sha256=LOCK_SHA,
            expected_verifier_sha256=VERIFIER_SHA,
            now="2026-12-16T04:05:00Z",
        )
        self.assertTrue(within.accepted, within.errors)

        extended = vsr.validate_report(
            report,
            expected_snapshot_id=SNAPSHOT_ID,
            expected_lock_sha256=LOCK_SHA,
            expected_verifier_sha256=VERIFIER_SHA,
            now="2026-12-16T04:06:00Z",
            max_age_seconds=400,
        )
        self.assertTrue(extended.accepted, extended.errors)

        shortened = vsr.validate_report(
            report,
            expected_snapshot_id=SNAPSHOT_ID,
            expected_lock_sha256=LOCK_SHA,
            expected_verifier_sha256=VERIFIER_SHA,
            now="2026-12-16T04:01:00Z",
            max_age_seconds=30,
        )
        self.assertFalse(shortened.accepted)
        self.assertTrue(any("stale" in error for error in shortened.errors))

    def test_schema_mode_freshness_only_when_requested(self) -> None:
        report = valid_pass()
        old = vsr.validate_report(report)
        self.assertTrue(old.accepted)

        stale_explicit = vsr.validate_report(
            report, now="2026-12-16T05:00:00Z"
        )
        self.assertTrue(stale_explicit.contract_valid)
        self.assertFalse(stale_explicit.accepted)
        self.assertTrue(any("stale" in error for error in stale_explicit.errors))

    def test_future_generated_at_rejected(self) -> None:
        result = vsr.validate_report(
            valid_pass(),
            expected_snapshot_id=SNAPSHOT_ID,
            expected_lock_sha256=LOCK_SHA,
            expected_verifier_sha256=VERIFIER_SHA,
            now="2026-12-16T03:59:59Z",
        )
        self.assertTrue(result.contract_valid)
        self.assertFalse(result.accepted)
        self.assertTrue(any("future" in error for error in result.errors))


class StrictJsonParserTests(unittest.TestCase):
    def test_parse_strict_json_accepts_valid_json_without_duplicates(self) -> None:
        report = valid_pass()
        parsed = vsr.parse_strict_json(json.dumps(report))
        self.assertEqual(parsed, report)

    def test_parse_strict_json_rejects_duplicates_all_levels(self) -> None:
        cases = [
            (
                "root_result",
                '"result": "pass"',
                '"result": "fail", "result": "pass"',
                "$.result",
            ),
            (
                "verification_performed",
                '"performed": true',
                '"performed": true, "performed": false',
                "$.verification.performed",
            ),
            (
                "verifier_name",
                '"name": "verify-arch-snapshot"',
                '"name": "verify-arch-snapshot", "name": "other"',
                "$.verification.verifier.name",
            ),
            (
                "checks_lock_schema",
                '"lock_schema": true',
                '"lock_schema": true, "lock_schema": false',
                "$.verification.checks.lock_schema",
            ),
        ]
        for name, old, new, expected_path in cases:
            with self.subTest(name=name):
                raw = json.dumps(valid_pass()).replace(old, new, 1)
                self.assertNotEqual(raw, json.dumps(valid_pass()))
                with self.assertRaises(vsr.DuplicateJSONKeyError) as raised:
                    vsr.parse_strict_json(raw)
                message = str(raised.exception)
                self.assertIn(expected_path, message)
                self.assertIn("duplicate key", message)
                self.assertIsInstance(raised.exception, ValueError)

    def test_parse_strict_json_reports_multiple_duplicates(self) -> None:
        raw = json.dumps(valid_pass())
        raw = raw.replace(
            '"result": "pass"', '"result": "fail", "result": "pass"', 1
        )
        raw = raw.replace(
            '"performed": true',
            '"performed": true, "performed": false',
            1,
        )
        with self.assertRaises(vsr.DuplicateJSONKeyError) as raised:
            vsr.parse_strict_json(raw)
        message = str(raised.exception)
        self.assertIn("$.result", message)
        self.assertIn("$.verification.performed", message)

    def test_parse_strict_json_still_rejects_nonstandard_constants(self) -> None:
        with self.assertRaises(ValueError):
            vsr.parse_strict_json('{"result": NaN}')

    def test_cli_root_duplicate_fail_then_pass_consume_exit_1(self) -> None:
        raw = json.dumps(valid_pass()).replace(
            '"result": "pass"', '"result": "fail", "result": "pass"', 1
        )
        # Without strict duplicate detection the last value would win as pass.
        self.assertEqual(json.loads(raw), valid_pass())
        proc = run_cli(raw=raw, args=consume_args())
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("duplicate JSON key", proc.stderr)
        self.assertIn("$.result", proc.stderr)
        self.assertNotIn("OK:", proc.stdout)

        schema_proc = run_cli(raw=raw)
        self.assertEqual(schema_proc.returncode, 1, schema_proc.stdout)
        self.assertIn("duplicate JSON key", schema_proc.stderr)

    def test_cli_nested_duplicates_rejected(self) -> None:
        cases = [
            (
                '"performed": true',
                '"performed": true, "performed": false',
                "$.verification.performed",
            ),
            (
                '"name": "verify-arch-snapshot"',
                '"name": "verify-arch-snapshot", "name": "other"',
                "$.verification.verifier.name",
            ),
            (
                '"lock_schema": true',
                '"lock_schema": true, "lock_schema": false',
                "$.verification.checks.lock_schema",
            ),
        ]
        for old, new, expected_path in cases:
            with self.subTest(path=expected_path):
                raw = json.dumps(valid_pass()).replace(old, new, 1)
                proc = run_cli(raw=raw, args=consume_args())
                self.assertEqual(proc.returncode, 1, proc.stdout)
                self.assertIn("duplicate JSON key", proc.stderr)
                self.assertIn(expected_path, proc.stderr)

    def test_cli_duplicate_rejected_before_contract_validation(self) -> None:
        raw = json.dumps(valid_pass())
        raw = raw.replace(
            '"result": "pass"', '"result": "fail", "result": "pass"', 1
        )
        raw = raw.replace(
            '"trust_domain": "upstream-arch"', '"trust_domain": "wrong"', 1
        )
        proc = run_cli(raw=raw, args=consume_args())
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("duplicate JSON key", proc.stderr)
        self.assertNotIn("trust_domain", proc.stderr)


class CliConformanceTests(unittest.TestCase):
    def test_cli_valid_pass_schema_exit_0(self) -> None:
        proc = run_cli(valid_pass())
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("OK:", proc.stdout)
        self.assertIn("mode=schema", proc.stdout)

        proc_fresh = run_cli(valid_pass(), ["--now", NOW])
        self.assertEqual(proc_fresh.returncode, 0, proc_fresh.stderr)

    def test_cli_valid_pass_consume_exit_0(self) -> None:
        proc = run_cli(valid_pass(), consume_args())
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("mode=consume", proc.stdout)

    def test_cli_underscore_flags_alias(self) -> None:
        args = [
            "--expected_snapshot_id",
            SNAPSHOT_ID,
            "--expected_lock_sha256",
            LOCK_SHA,
            "--expected_verifier_sha256",
            VERIFIER_SHA,
            "--max_age_seconds",
            "300",
            "--now",
            NOW,
        ]
        proc = run_cli(valid_pass(), args)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_cli_valid_fail_schema_exit_0_consume_exit_1(self) -> None:
        schema_proc = run_cli(valid_fail())
        self.assertEqual(schema_proc.returncode, 0, schema_proc.stderr)
        self.assertIn("not success", schema_proc.stdout)

        consume_proc = run_cli(valid_fail(), consume_args())
        self.assertEqual(consume_proc.returncode, 1, consume_proc.stdout)
        self.assertIn("never accepted as success", consume_proc.stderr)

    def test_cli_malformed_json_exit_1(self) -> None:
        for raw in ('{"schema_version": 1,', "[]", '"pass"', '{"x": NaN}'):
            with self.subTest(raw=raw):
                proc = run_cli(raw=raw)
                self.assertEqual(proc.returncode, 1, proc.stdout)
                self.assertTrue(
                    "malformed JSON" in proc.stderr or "JSON object" in proc.stderr,
                    proc.stderr,
                )

    def test_cli_missing_report_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.json"
            proc = subprocess.run(
                [sys.executable, str(VALIDATOR), str(missing)],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("cannot read report", proc.stderr)

    def test_cli_usage_errors_exit_2(self) -> None:
        cases = [
            ["--mode", "schema", "--expected-verifier-sha256", VERIFIER_SHA],
            ["--max-age-seconds", "-1"],
            ["--now", "2026-12-16T04:00:00+00:00"],
            ["--expected-lock-sha256", "nothex"],
        ]
        for args in cases:
            with self.subTest(args=args):
                proc = run_cli(valid_pass(), args)
                self.assertEqual(proc.returncode, 2, proc.stderr)
                self.assertIn("error", proc.stderr.lower())

    def test_cli_expected_mismatch_exit_1(self) -> None:
        cases = [
            consume_args(snapshot_id="arch-other"),
            consume_args(lock_sha=OTHER_SHA),
            consume_args(verifier_sha=OTHER_SHA),
        ]
        for args in cases:
            with self.subTest(args=args):
                proc = run_cli(valid_pass(), args)
                self.assertEqual(proc.returncode, 1, proc.stdout)
                self.assertIn("expected", proc.stderr)

    def test_cli_missing_expected_verifier_exit_1(self) -> None:
        args = [
            "--expected-snapshot-id",
            SNAPSHOT_ID,
            "--expected-lock-sha256",
            LOCK_SHA,
            "--now",
            NOW,
        ]
        proc = run_cli(valid_pass(), args)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("expected_verifier_sha256 is required", proc.stderr)

    def test_cli_release_ready_true_and_stale_exit_1(self) -> None:
        report = valid_pass()
        report["release_ready"] = True
        proc = run_cli(report)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("release_ready", proc.stderr)

        stale_args = consume_args(now="2026-12-16T04:10:00Z")
        stale_proc = run_cli(valid_pass(), stale_args)
        self.assertEqual(stale_proc.returncode, 1)
        self.assertIn("stale", stale_proc.stderr)

        extended_proc = run_cli(
            valid_pass(), consume_args(now="2026-12-16T04:10:00Z", max_age=3600)
        )
        self.assertEqual(extended_proc.returncode, 0, extended_proc.stderr)

    def test_cli_pass_performed_false_and_check_false_exit_1(self) -> None:
        report = valid_pass()
        report["verification"]["performed"] = False
        proc = run_cli(report, consume_args())
        self.assertEqual(proc.returncode, 1)
        self.assertIn("performed", proc.stderr)

        report = valid_pass()
        report["verification"]["checks"]["file_hashes"] = False
        proc = run_cli(report, consume_args())
        self.assertEqual(proc.returncode, 1)
        self.assertIn("file_hashes", proc.stderr)

if __name__ == "__main__":
    unittest.main()
