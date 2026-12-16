#!/usr/bin/env python3
"""Validador del contrato experimental v1 de informes verify-arch-snapshot.

Usa solo la biblioteca estándar y no emplea claves ni criptografía. El campo
verifier.sha256 es un digest del ejecutable: el consumidor debe calcularlo
independientemente y pasarlo como expected_verifier_sha256 en modo consume.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
DEFAULT_MAX_AGE_SECONDS = 300
EXPECTED_BLOCKERS = ("ZK-030", "ZK-007")
ALLOWED_RESULTS = ("pass", "fail")

TOP_LEVEL_FIELDS = (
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
)
VERIFICATION_FIELDS = ("performed", "verifier", "checks")
VERIFIER_FIELDS = ("name", "version", "sha256")
CHECK_FIELDS = (
    "lock_schema",
    "file_hashes",
    "package_signatures",
    "database_integrity",
)

SHA256_RE = re.compile(r"[0-9a-f]{64}")
UTC_TIMESTAMP_RE = re.compile(
    r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]+))?Z"
)


@dataclass(frozen=True)
class ValidationResult:
    contract_valid: bool
    accepted: bool
    mode: str
    result: str | None
    errors: tuple[str, ...]


class DuplicateJSONKeyError(ValueError):
    """Se lanza cuando el JSON contiene una clave duplicada en cualquier objeto."""


class _DuplicateTrackingDict(dict):
    def __init__(self, pairs: list[tuple[str, Any]]):
        super().__init__()
        self.duplicate_keys: list[str] = []
        seen: set[str] = set()
        for key, value in pairs:
            if key in seen and key not in self.duplicate_keys:
                self.duplicate_keys.append(key)
            seen.add(key)
            self[key] = value


def _reject_json_constant(token: str) -> Any:
    raise ValueError(f"non-standard JSON constant {token!r}")


def _collect_duplicate_keys(
    value: Any, path: str, found: list[tuple[str, str]]
) -> None:
    if isinstance(value, dict):
        if isinstance(value, _DuplicateTrackingDict):
            for key in value.duplicate_keys:
                found.append((path, key))
        for key, item in value.items():
            _collect_duplicate_keys(item, f"{path}.{key}", found)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _collect_duplicate_keys(item, f"{path}[{index}]", found)


def parse_strict_json(text: str) -> Any:
    """Parsea JSON rechazando claves duplicadas en cualquier objeto.

    Debe usarse antes de validate_report en consumidores de API: una vez
    parseado con json.loads normal las claves duplicadas ya se perdieron.
    """
    if not isinstance(text, str):
        raise TypeError("parse_strict_json expects a string")
    parsed = json.loads(
        text,
        parse_constant=_reject_json_constant,
        object_pairs_hook=_DuplicateTrackingDict,
    )
    duplicates: list[tuple[str, str]] = []
    _collect_duplicate_keys(parsed, "$", duplicates)
    if duplicates:
        raise DuplicateJSONKeyError(
            "; ".join(
                f"{path}.{key}: duplicate key {key!r}" for path, key in duplicates
            )
        )
    return parsed


def parse_utc_timestamp(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError("must be an RFC3339 UTC timestamp string")
    match = UTC_TIMESTAMP_RE.fullmatch(value)
    if not match:
        raise ValueError("must be an RFC3339 UTC timestamp ending in Z")
    year, month, day, hour, minute, second = (int(match.group(i)) for i in range(1, 7))
    fraction = match.group(7) or ""
    microsecond = int((fraction + "000000")[:6]) if fraction else 0
    try:
        return datetime(
            year,
            month,
            day,
            hour,
            minute,
            second,
            microsecond,
            tzinfo=timezone.utc,
        )
    except ValueError as exc:
        raise ValueError(f"invalid RFC3339 UTC timestamp: {exc}") from exc


def _is_non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_sha256(value: Any) -> bool:
    return isinstance(value, str) and SHA256_RE.fullmatch(value) is not None


def _check_closed_object(
    value: Any, path: str, fields: tuple[str, ...], errors: list[str]
) -> bool:
    if not isinstance(value, dict):
        errors.append(f"{path}: must be an object")
        return False
    for field in fields:
        if field not in value:
            errors.append(f"{path}.{field}: missing required field")
    for key in value:
        if key not in fields:
            errors.append(f"{path}.{key}: unexpected field")
    return True


def _validate_verifier(verifier: Any, errors: list[str]) -> None:
    if not _check_closed_object(
        verifier, "$.verification.verifier", VERIFIER_FIELDS, errors
    ):
        return
    if "name" in verifier and verifier["name"] != "verify-arch-snapshot":
        errors.append(
            "$.verification.verifier.name: must be constant 'verify-arch-snapshot'"
        )
    if "version" in verifier and not _is_non_empty_string(verifier["version"]):
        errors.append("$.verification.verifier.version: must be a non-empty string")
    if "sha256" in verifier and not _is_sha256(verifier["sha256"]):
        errors.append(
            "$.verification.verifier.sha256: must be 64 lowercase hexadecimal characters"
        )


def _resolve_mode(
    mode: str | None,
    expected_snapshot_id: str | None,
    expected_lock_sha256: str | None,
    expected_verifier_sha256: str | None,
) -> str:
    has_expected = any(
        value is not None
        for value in (
            expected_snapshot_id,
            expected_lock_sha256,
            expected_verifier_sha256,
        )
    )
    resolved = mode if mode is not None else ("consume" if has_expected else "schema")
    if resolved not in ("schema", "consume"):
        raise ValueError("mode must be 'schema' or 'consume'")
    if resolved == "schema" and has_expected:
        raise ValueError("expected_* arguments require consume mode")
    if expected_snapshot_id is not None and not _is_non_empty_string(
        expected_snapshot_id
    ):
        raise ValueError("expected_snapshot_id must be a non-empty string")
    if expected_lock_sha256 is not None and not _is_sha256(expected_lock_sha256):
        raise ValueError("expected_lock_sha256 must be 64 lowercase hexadecimal characters")
    if expected_verifier_sha256 is not None and not _is_sha256(
        expected_verifier_sha256
    ):
        raise ValueError(
            "expected_verifier_sha256 must be 64 lowercase hexadecimal characters"
        )
    return resolved


def _resolve_now(now: str | datetime | None) -> datetime | None:
    if now is None:
        return None
    if isinstance(now, datetime):
        if now.tzinfo is None:
            raise ValueError("now must include timezone information")
        return now.astimezone(timezone.utc)
    if isinstance(now, str):
        try:
            return parse_utc_timestamp(now)
        except ValueError as exc:
            raise ValueError(f"now: {exc}") from exc
    raise ValueError("now must be an RFC3339 UTC string or timezone-aware datetime")


def validate_report(
    report: Any,
    *,
    mode: str | None = None,
    expected_snapshot_id: str | None = None,
    expected_lock_sha256: str | None = None,
    expected_verifier_sha256: str | None = None,
    now: str | datetime | None = None,
    max_age_seconds: int | None = None,
) -> ValidationResult:
    """Valida un informe ya parseado según el contrato experimental v1.

    Modo schema (sin expectativas): solo estructura y semántica del contrato;
    no compara identidades esperadas ni caducidad salvo que se pase now o
    max_age_seconds explícitamente. Modo consume (con cualquier expected_*):
    exige result=pass, expected_verifier_sha256 para pass, compara las
    expectativas proporcionadas y aplica frescura (300 s por defecto).
    """
    resolved_mode = _resolve_mode(
        mode, expected_snapshot_id, expected_lock_sha256, expected_verifier_sha256
    )
    if max_age_seconds is not None and (
        type(max_age_seconds) is not int or max_age_seconds < 0
    ):
        raise ValueError("max_age_seconds must be an integer >= 0")
    now_dt = _resolve_now(now)

    if not isinstance(report, dict):
        return ValidationResult(
            contract_valid=False,
            accepted=False,
            mode=resolved_mode,
            result=None,
            errors=("$: report must be a JSON object",),
        )

    errors: list[str] = []
    _check_closed_object(report, "$", TOP_LEVEL_FIELDS, errors)

    if "schema_version" in report:
        value = report["schema_version"]
        if type(value) is not int or value != SCHEMA_VERSION:
            errors.append(
                f"$.schema_version: must be integer constant {SCHEMA_VERSION}"
            )

    result_value = report.get("result")
    if "result" in report and (
        not isinstance(result_value, str) or result_value not in ALLOWED_RESULTS
    ):
        errors.append("$.result: must be 'pass' or 'fail'")

    if "scope" in report and report["scope"] != "experimental":
        errors.append("$.scope: must be constant 'experimental'")

    if "trust_domain" in report and report["trust_domain"] != "upstream-arch":
        errors.append("$.trust_domain: must be constant 'upstream-arch'")

    if "snapshot_id" in report and not _is_non_empty_string(report["snapshot_id"]):
        errors.append("$.snapshot_id: must be a non-empty string")

    if "lock_sha256" in report and not _is_sha256(report["lock_sha256"]):
        errors.append(
            "$.lock_sha256: must be 64 lowercase hexadecimal characters"
        )

    generated_dt: datetime | None = None
    if "generated_at" in report:
        try:
            generated_dt = parse_utc_timestamp(report["generated_at"])
        except ValueError as exc:
            errors.append(f"$.generated_at: {exc}")

    if "verification" in report:
        verification = report["verification"]
        if _check_closed_object(
            verification, "$.verification", VERIFICATION_FIELDS, errors
        ):
            if "performed" in verification and type(verification["performed"]) is not bool:
                errors.append("$.verification.performed: must be a boolean")
            if "verifier" in verification:
                _validate_verifier(verification["verifier"], errors)
            if "checks" in verification:
                checks = verification["checks"]
                if _check_closed_object(
                    checks, "$.verification.checks", CHECK_FIELDS, errors
                ):
                    for field in CHECK_FIELDS:
                        if field in checks and type(checks[field]) is not bool:
                            errors.append(
                                f"$.verification.checks.{field}: must be a boolean"
                            )

    if "release_ready" in report:
        value = report["release_ready"]
        if type(value) is not bool or value is not False:
            errors.append(
                "$.release_ready: must be boolean false in v1; true requires a future approved contract"
            )

    blockers = report.get("blockers")
    if "blockers" in report:
        if not isinstance(blockers, list):
            errors.append(
                "$.blockers: must be an array of unique non-empty strings"
            )
        else:
            seen: set[str] = set()
            for index, item in enumerate(blockers):
                if not _is_non_empty_string(item):
                    errors.append(
                        f"$.blockers[{index}]: must be a non-empty string"
                    )
                    continue
                if item in seen:
                    errors.append(f"$.blockers[{index}]: duplicate blocker {item!r}")
                seen.add(item)

    if result_value == "pass":
        verification = report.get("verification")
        if isinstance(verification, dict):
            if "performed" in verification:
                performed = verification["performed"]
                if type(performed) is bool and performed is not True:
                    errors.append(
                        "$.verification.performed: must be true when result is 'pass'"
                    )
            checks = verification.get("checks")
            if isinstance(checks, dict):
                for field in CHECK_FIELDS:
                    if (
                        field in checks
                        and type(checks[field]) is bool
                        and checks[field] is not True
                    ):
                        errors.append(
                            f"$.verification.checks.{field}: must be true when result is 'pass'"
                        )
        if isinstance(blockers, list):
            for required_blocker in EXPECTED_BLOCKERS:
                if required_blocker not in blockers:
                    errors.append(
                        f"$.blockers: must include {required_blocker!r} when result is 'pass'"
                    )

    contract_valid = not errors
    other_errors: list[str] = []
    if contract_valid:
        if resolved_mode == "consume":
            if expected_snapshot_id is not None and (
                report["snapshot_id"] != expected_snapshot_id
            ):
                other_errors.append(
                    f"$.snapshot_id: expected {expected_snapshot_id!r}, got {report['snapshot_id']!r}"
                )
            if expected_lock_sha256 is not None and (
                report["lock_sha256"] != expected_lock_sha256
            ):
                other_errors.append(
                    f"$.lock_sha256: expected {expected_lock_sha256!r}, got {report['lock_sha256']!r}"
                )
            if expected_verifier_sha256 is not None:
                actual_verifier_sha = report["verification"]["verifier"]["sha256"]
                if actual_verifier_sha != expected_verifier_sha256:
                    other_errors.append(
                        "$.verification.verifier.sha256: expected "
                        f"{expected_verifier_sha256!r}, got {actual_verifier_sha!r}"
                    )
            if result_value == "pass":
                if expected_verifier_sha256 is None:
                    other_errors.append(
                        "consume mode: expected_verifier_sha256 is required to accept result='pass'"
                    )
            else:
                other_errors.append(
                    "$.result: result is 'fail'; producer reported failure and it is never accepted as success"
                )

        check_freshness = (
            resolved_mode == "consume"
            or now_dt is not None
            or max_age_seconds is not None
        )
        if check_freshness and generated_dt is not None:
            effective_now = now_dt or datetime.now(timezone.utc)
            effective_max_age = (
                DEFAULT_MAX_AGE_SECONDS
                if max_age_seconds is None
                else max_age_seconds
            )
            if generated_dt > effective_now:
                other_errors.append(
                    "$.generated_at: timestamp is in the future relative to now"
                )
            else:
                age = effective_now - generated_dt
                if age > timedelta(seconds=effective_max_age):
                    other_errors.append(
                        "$.generated_at: report is stale "
                        f"(age {age.total_seconds():.3f}s > max {effective_max_age}s)"
                    )

    all_errors = tuple(errors + other_errors)
    accepted = contract_valid and not other_errors
    if resolved_mode == "consume":
        accepted = accepted and result_value == "pass"
    return ValidationResult(
        contract_valid=contract_valid,
        accepted=accepted,
        mode=resolved_mode,
        result=result_value if isinstance(result_value, str) else None,
        errors=all_errors,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Valida un snapshot-report.json experimental v1. Modo schema valida "
            "estructura/semantica; modo consume exige result=pass, expectativas "
            "y frescura."
        )
    )
    parser.add_argument("report", type=Path, help="ruta al informe JSON")
    parser.add_argument(
        "--mode",
        choices=("schema", "consume"),
        default=None,
        help="schema (por defecto sin expected_*) o consume (por defecto con expected_*)",
    )
    parser.add_argument(
        "--expected-snapshot-id",
        "--expected_snapshot_id",
        dest="expected_snapshot_id",
        metavar="ID",
        default=None,
    )
    parser.add_argument(
        "--expected-lock-sha256",
        "--expected_lock_sha256",
        dest="expected_lock_sha256",
        metavar="HEX64",
        default=None,
    )
    parser.add_argument(
        "--expected-verifier-sha256",
        "--expected_verifier_sha256",
        dest="expected_verifier_sha256",
        metavar="HEX64",
        default=None,
        help="SHA-256 real del ejecutable verify-arch-snapshot, calculado aparte",
    )
    parser.add_argument(
        "--now",
        metavar="RFC3339_UTC",
        default=None,
        help="instante actual UTC para frescura (por defecto reloj del sistema)",
    )
    parser.add_argument(
        "--max-age-seconds",
        "--max_age_seconds",
        dest="max_age_seconds",
        type=int,
        metavar="N",
        default=None,
        help=f"ventana de frescura maxima en segundos (por defecto {DEFAULT_MAX_AGE_SECONDS})",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    expected_values = (
        args.expected_snapshot_id,
        args.expected_lock_sha256,
        args.expected_verifier_sha256,
    )
    has_expected = any(value is not None for value in expected_values)
    if args.mode == "schema" and has_expected:
        parser.error("--expected-* requiere modo consume (omita --mode o use --mode consume)")
    if args.max_age_seconds is not None and args.max_age_seconds < 0:
        parser.error("--max-age-seconds debe ser un entero >= 0")

    try:
        raw = args.report.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"ERROR: cannot read report: {exc}", file=sys.stderr)
        return 2
    try:
        report = parse_strict_json(raw)
    except DuplicateJSONKeyError as exc:
        print(f"ERROR: duplicate JSON key: {exc}", file=sys.stderr)
        return 1
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"ERROR: malformed JSON: {exc}", file=sys.stderr)
        return 1

    mode = args.mode or ("consume" if has_expected else "schema")
    try:
        result = validate_report(
            report,
            mode=mode,
            expected_snapshot_id=args.expected_snapshot_id,
            expected_lock_sha256=args.expected_lock_sha256,
            expected_verifier_sha256=args.expected_verifier_sha256,
            now=args.now,
            max_age_seconds=args.max_age_seconds,
        )
    except ValueError as exc:
        print(f"ERROR: invalid argument: {exc}", file=sys.stderr)
        return 2

    if result.accepted:
        message = f"OK: report contract valid (mode={result.mode}, result={result.result})"
        if result.mode == "schema" and result.result == "fail":
            message += (
                "; schema mode only: result=fail is not success and consume mode rejects it"
            )
        print(message)
        return 0

    print(f"ERROR: snapshot report rejected (mode={result.mode})", file=sys.stderr)
    for error in result.errors:
        print(f"ERROR: {error}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
