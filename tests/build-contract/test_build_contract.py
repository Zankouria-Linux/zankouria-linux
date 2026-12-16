#!/usr/bin/env python3
"""Contract tests for the clean-chroot package builder hardening.

The suite uses controlled doubles for docker, verify-arch-snapshot and stat.
It never runs a real container, chroot, network build, signature check, or
modifies dependencies.lock.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import stat
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
DEPS_PKGS = ROOT / "deps" / "zankouria-packages"
DEPS_BRANDING = ROOT / "deps" / "zankouria-branding"
TMP_BASE = "/tmp/opencode" if Path("/tmp/opencode").is_dir() else None
SNAPSHOT_ID = "arch-x86_64-2026-12-10-" + "a" * 64
BUNDLE_SHA = "b" * 64
IMAGE_DIGEST = "archlinux@sha256:" + "d" * 64


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Harness:
    def __init__(self, *, verifier=True, verifier_rc=0, verifier_report=True):
        self._tmp = tempfile.TemporaryDirectory(prefix="zk03-", dir=TMP_BASE)
        self.root = Path(self._tmp.name)
        (self.root / "scripts").mkdir()
        (self.root / "out").mkdir()
        for name in ("build-packages.sh", "build-packages-inner.sh", "fetch-dependencies.sh"):
            shutil.copy2(SCRIPTS / name, self.root / "scripts" / name)
        shutil.copy2(ROOT / "dependencies.lock", self.root / "dependencies.lock")
        (self.root / "out" / "zankouria-dev-key.gpg").write_bytes(b"dev-public-key-fixture")

        self.fakebin = self.root / "fakebin"
        self.fakebin.mkdir()
        self.docker_log = self.root / "docker.log"
        self.verifier_log = self.root / "verifier.log"
        self.stat_bin = self.root / "statbin"
        self.stat_bin.mkdir()

        self._write_executable(
            self.fakebin / "docker",
            f"""#!/usr/bin/env bash
log="${{FAKE_DOCKER_LOG:?}}"
printf 'ARGV:' >> "$log"; printf ' %s' "$@" >> "$log"; printf '\\n' >> "$log"
for a in "$@"; do printf 'ARG:%s\\n' "$a" >> "$log"; done
case "${{1:-}}" in
    info) exit 0 ;;
    image) printf '%s\\n' "${{FAKE_DOCKER_DIGEST:-{IMAGE_DIGEST}}}"; exit 0 ;;
    volume) exit 0 ;;
    rm) exit 0 ;;
    run)
        printf 'RUN_STARTED\\n' >> "$log"
        if [ -n "${{FAKE_DOCKER_TOUCH:-}}" ]; then
            printf 'mutated\\n' >> "$FAKE_DOCKER_TOUCH"
        fi
        if [ -n "${{FAKE_DOCKER_SLEEP:-}}" ]; then
            sleep "$FAKE_DOCKER_SLEEP"
        fi
        exit "${{FAKE_DOCKER_RUN_RC:-1}}"
        ;;
    *) exit 0 ;;
esac
""",
        )

        if verifier:
            self._write_executable(
                self.fakebin / "verify-arch-snapshot",
                f"""#!/usr/bin/env bash
log="${{FAKE_VERIFIER_LOG:?}}"
printf 'ARGV:' >> "$log"; printf ' %s' "$@" >> "$log"; printf '\\n' >> "$log"
for a in "$@"; do printf 'ARG:%s\\n' "$a" >> "$log"; done
if [ "${{FAKE_VERIFIER_RC:-{verifier_rc}}}" != "0" ]; then
    echo "verificador doble: fallo controlado" >&2
    exit "${{FAKE_VERIFIER_RC:-{verifier_rc}}}"
fi
if [ "${{FAKE_VERIFIER_WRITE_REPORT:-{1 if verifier_report else 0}}}" = "1" ]; then
    report=""
    previous=""
    for a in "$@"; do
        if [ "$previous" = "--report" ]; then report="$a"; fi
        previous="$a"
    done
    if [ -n "$report" ]; then
        printf '{{"verifier":"fake-controlled-double","result":"pass"}}\\n' > "$report"
    fi
fi
echo "verificador doble: pass controlado"
exit 0
""",
            )
        self.snapshot = self.root / "snapshot"
        self.lock = self.snapshot / "lock.json"
        self.conf = self.snapshot / "pacman.conf"

    @staticmethod
    def _write_executable(path: Path, content: str) -> None:
        path.write_text(content, encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    def close(self):
        self._tmp.cleanup()

    def make_snapshot(
        self,
        *,
        domain="zankouria-test",
        offline_available=False,
        offline_packages=False,
        anchor=False,
        include_zankouria=False,
        pacman_extra="",
    ):
        snap = self.snapshot
        for repo in ("core", "extra"):
            (snap / "repos" / repo / "os" / "x86_64").mkdir(parents=True, exist_ok=True)
        core_db = b"core-db-fixture"
        extra_db = b"extra-db-fixture"
        core_path = snap / "repos" / "core" / "os" / "x86_64" / "core.db"
        extra_path = snap / "repos" / "extra" / "os" / "x86_64" / "extra.db"
        core_path.write_bytes(core_db)
        extra_path.write_bytes(extra_db)
        if include_zankouria:
            zdir = snap / "repos" / "zankouria" / "os" / "x86_64"
            zdir.mkdir(parents=True, exist_ok=True)
            (zdir / "zankouria.db").write_bytes(b"zankouria-db-fixture")

        manifest = {
            "schema_version": "1.0",
            "kind": "zankouria.arch-snapshot",
            "arch_snapshot_id": SNAPSHOT_ID,
            "snapshot_date_utc": "2026-12-10",
            "captured_at_utc": "2026-12-15T21:55:26Z",
            "architecture": "x86_64",
            "repositories": [
                {
                    "name": "core",
                    "db_filename": "core.db",
                    "db_sha256": sha256_bytes(core_db),
                    "db_size_bytes": len(core_db),
                    "source_url": "https://archive.archlinux.org/repos/2026/12/10/core/os/x86_64/core.db",
                },
                {
                    "name": "extra",
                    "db_filename": "extra.db",
                    "db_sha256": sha256_bytes(extra_db),
                    "db_size_bytes": len(extra_db),
                    "source_url": "https://archive.archlinux.org/repos/2026/12/10/extra/os/x86_64/extra.db",
                },
            ],
            "keyring": {
                "package": "archlinux-keyring",
                "version": "20261204-1",
                "sha256": "c" * 64,
                "signature": {"sha256": "e" * 64},
                "extracted_files": [
                    {"path": "archlinux.gpg", "sha256": "1" * 64},
                    {"path": "archlinux-trusted", "sha256": "2" * 64},
                    {"path": "archlinux-revoked", "sha256": "3" * 64},
                ],
            },
            "scope": {"mode": "selected", "package_count": 0, "closure_sha256": "4" * 64},
        }
        manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode()
        (snap / "ARCH-SNAPSHOT.json").write_bytes(manifest_bytes)
        checksums = (
            f"{sha256_bytes(manifest_bytes)}  ARCH-SNAPSHOT.json\n"
            f"{sha256_bytes(core_db)}  repos/core/os/x86_64/core.db\n"
            f"{sha256_bytes(extra_db)}  repos/extra/os/x86_64/extra.db\n"
        ).encode()
        (snap / "checksums.sha256").write_bytes(checksums)

        lock = {
            "schema_version": "1.0",
            "kind": "zankouria.arch-snapshot.lock",
            "architecture": "x86_64",
            "arch_snapshot_id": SNAPSHOT_ID,
            "manifest_sha256": {"algorithm": "sha256", "value": sha256_bytes(manifest_bytes)},
            "checksums_sha256": {"algorithm": "sha256", "value": sha256_bytes(checksums)},
            "manifest_role": "release-manifest",
            "trust_domain": domain,
            "snapshot_base_url": "file:///arch-snapshot",
            "offline_bundle": {
                "available": offline_available,
                "includes_package_files": offline_packages,
                "bundle_sha256": BUNDLE_SHA if offline_available else None,
            },
        }
        if anchor:
            lock["anchor_descriptor_path"] = "release/trust/zankouria-production-root.json"
        self.write_lock(lock)

        conf_lines = [
            "[options]",
            "Architecture = x86_64",
            "HoldPkg = pacman glibc",
            "CheckSpace",
            "SigLevel = Required DatabaseOptional",
            "LocalFileSigLevel = Required",
            "RemoteFileSigLevel = Required",
            "GPGDir = /etc/pacman.d/gnupg",
            "DBPath = /var/lib/pacman",
            "CacheDir = /var/cache/pacman/pkg",
            "LogFile = /var/log/pacman.log",
            "HookDir = /etc/pacman.d/hooks",
            "",
            "[core]",
            "SigLevel = Required DatabaseOptional",
            "Server = file:///arch-snapshot/repos/$repo/os/$arch",
            "",
            "[extra]",
            "SigLevel = Required DatabaseOptional",
            "Server = file:///arch-snapshot/repos/$repo/os/$arch",
            "",
        ]
        if include_zankouria:
            conf_lines.extend(
                [
                    "[zankouria]",
                    "SigLevel = Required DatabaseRequired",
                    "Server = file:///arch-snapshot/repos/$repo/os/$arch",
                    "",
                ]
            )
        conf_text = "\n".join(conf_lines) + pacman_extra
        self.set_conf(conf_text)

    def write_lock(self, lock):
        self.lock.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")

    def read_lock(self):
        return json.loads(self.lock.read_text(encoding="utf-8"))

    def set_conf(self, text):
        self.conf.write_text(text, encoding="utf-8")

    def current_conf(self):
        return self.conf.read_text(encoding="utf-8")

    def env(
        self,
        *,
        extra=None,
        include_verifier=True,
        fake_stat=None,
        use_snapshot=True,
        mode=None,
        trust_domain="zankouria-test",
    ):
        env = os.environ.copy()
        for key in list(env):
            if key.startswith("ZANKOURIA_") or key in {"CI", "PACMAN_CONF"}:
                env.pop(key, None)
        path_parts = []
        if fake_stat:
            stat_dir = self.stat_bin / fake_stat
            stat_dir.mkdir(parents=True, exist_ok=True)
            self._write_executable(
                stat_dir / "stat",
                "#!/usr/bin/env bash\n"
                'if [ "${1:-}" = "-f" ]; then echo "$FAKE_FS_TYPE"; exit 0; fi\n'
                'exec /usr/bin/stat "$@"\n',
            )
            path_parts.append(str(stat_dir))
        if include_verifier:
            path_parts.append(str(self.fakebin))
        else:
            # Hide the verifier even if a system binary exists, while keeping docker.
            nobin = self.root / "nobin"
            nobin.mkdir(exist_ok=True)
            shutil.copy2(self.fakebin / "docker", nobin / "docker")
            path_parts.append(str(nobin))
        path_parts.append(env.get("PATH", ""))
        env["PATH"] = ":".join(path_parts)
        env["ZANKOURIA_PACKAGES_DIR"] = str(DEPS_PKGS)
        env["ZANKOURIA_BRANDING_DIR"] = str(DEPS_BRANDING)
        env["ZANKOURIA_DEV_KEY_FILE"] = str(self.root / "out" / "zankouria-dev-key.gpg")
        env["FAKE_DOCKER_LOG"] = str(self.docker_log)
        env["FAKE_VERIFIER_LOG"] = str(self.verifier_log)
        if use_snapshot:
            env.update(
                {
                    "ZANKOURIA_ARCH_SNAPSHOT_ID": SNAPSHOT_ID,
                    "ZANKOURIA_ARCH_SNAPSHOT_DIR": str(self.snapshot),
                    "ZANKOURIA_ARCH_SNAPSHOT_LOCK": str(self.lock),
                    "ZANKOURIA_PACMAN_CONF": str(self.conf),
                    "ZANKOURIA_TRUST_DOMAIN": trust_domain,
                }
            )
        if mode is not None:
            env["ZANKOURIA_BUILD_MODE"] = mode
        if extra:
            env.update(extra)
        return env

    def run(
        self,
        *,
        extra=None,
        include_verifier=True,
        fake_stat=None,
        use_snapshot=True,
        mode=None,
        trust_domain="zankouria-test",
        args=(),
    ):
        env = self.env(
            extra=extra,
            include_verifier=include_verifier,
            fake_stat=fake_stat,
            use_snapshot=use_snapshot,
            mode=mode,
            trust_domain=trust_domain,
        )
        return subprocess.run(
            ["bash", str(self.root / "scripts" / "build-packages.sh"), *args],
            env=env,
            text=True,
            capture_output=True,
            timeout=30,
        )

    @property
    def docker_text(self):
        return self.docker_log.read_text(encoding="utf-8") if self.docker_log.exists() else ""

    @property
    def verifier_text(self):
        return self.verifier_log.read_text(encoding="utf-8") if self.verifier_log.exists() else ""

    def assert_docker_started(self, result, msg=""):
        if "RUN_STARTED" not in self.docker_text:
            raise AssertionError(
                f"Docker no fue invocado ({msg}). rc={result.returncode}\n"
                f"stdout={result.stdout}\nstderr={result.stderr}\nlog={self.docker_text}"
            )

    def assert_docker_not_started(self, result, msg=""):
        if "RUN_STARTED" in self.docker_text:
            raise AssertionError(
                f"Docker fue invocado y debía fallar antes ({msg}). rc={result.returncode}\n"
                f"stdout={result.stdout}\nstderr={result.stderr}\nlog={self.docker_text}"
            )


@unittest.skipUnless((DEPS_PKGS / ".git").exists() and (DEPS_BRANDING / ".git").exists(), "deps no descargadas; ejecuta make deps")
class BuildContractTests(unittest.TestCase):
    def setUp(self):
        self.h = Harness()

    def tearDown(self):
        self.h.close()

    def _assert_negative(self, result, needle, msg=""):
        self.assertNotEqual(result.returncode, 0, msg)
        combined = result.stdout + result.stderr
        lower = combined.lower()
        self.assertIn(needle.lower(), lower, f"{msg}\n{combined}")
        self.h.assert_docker_not_started(result, msg)

    # --- Modos y dominio de confianza ---

    def test_rolling_experimental_positive_marks_nonreproducible(self):
        self.h.make_snapshot()
        result = self.h.run(
            use_snapshot=False,
            extra={
                "ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL": "1",
                "FAKE_DOCKER_RUN_RC": "1",
            },
        )
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.h.assert_docker_started(result, "rolling")
        text = self.h.docker_text
        self.assertIn("--network host", text)
        self.assertIn("zankouria-pacman-cache:/var/cache/pacman/pkg", text)
        self.assertIn("BUILD_MODE=rolling-experimental", text)
        self.assertIn("NON-REPRODUCIBLE/experimental", (self.h.root / "out").joinpath("builds").glob("*/logs/orchestrator-preamble.log").__next__().read_text())

    def test_rolling_requires_explicit_flag(self):
        result = self.h.run(use_snapshot=False, mode="rolling-experimental")
        self._assert_negative(result, "ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1", "sin flag")

    def test_rolling_rejects_snapshot_variables(self):
        self.h.make_snapshot()
        result = self.h.run(
            extra={
                "ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL": "1",
                "ZANKOURIA_BUILD_MODE": "rolling-experimental",
            }
        )
        self._assert_negative(result, "no admite variables de snapshot", "rolling+snapshot")

    def test_rolling_rejects_trust_domain(self):
        result = self.h.run(
            use_snapshot=False,
            extra={
                "ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL": "1",
                "ZANKOURIA_TRUST_DOMAIN": "zankouria-production",
            },
        )
        self._assert_negative(result, "no aplica en rolling-experimental", "rolling domain")

    def test_unknown_mode_rejected(self):
        self.h.make_snapshot()
        result = self.h.run(mode="release-magic")
        self._assert_negative(result, "ZANKOURIA_BUILD_MODE desconocido", "modo desconocido")

    def test_snapshot_mode_without_inputs_fails(self):
        result = self.h.run(use_snapshot=False, mode="snapshot-authenticated")
        self._assert_negative(result, "faltan variables de snapshot", "sin inputs")

    def test_snapshot_authenticated_positive_mounts_isolated_and_cleans_up(self):
        self.h.make_snapshot(offline_available=False, offline_packages=False)
        result = self.h.run(extra={"FAKE_DOCKER_RUN_RC": "1"})
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.h.assert_docker_started(result, "snapshot-authenticated")
        docker_text = self.h.docker_text
        self.assertIn("--network none", docker_text)
        self.assertNotIn("zankouria-pacman-cache", docker_text)
        self.assertIn(f"{self.h.snapshot}:/arch-snapshot:ro", docker_text)
        self.assertIn(f"{self.h.conf}:/arch-pacman.conf:ro", docker_text)
        self.assertIn(f"{self.h.lock}:/arch-snapshot.lock:ro", docker_text)
        self.assertIn("ZANKOURIA_TRUST_DOMAIN=zankouria-test", docker_text)
        self.assertIn("SNAPSHOT_VERIFICATION_STATUS=pass", docker_text)
        self.assertIn("BUILD_MODE=snapshot-authenticated", docker_text)
        verifier_text = self.h.verifier_text
        self.assertIn(f"--snapshot-dir {self.h.snapshot}", verifier_text)
        self.assertIn(f"--snapshot-id {SNAPSHOT_ID}", verifier_text)
        self.assertIn(f"--lock {self.h.lock}", verifier_text)
        self.assertIn("--trust-domain zankouria-test", verifier_text)
        self.assertIn("--report", verifier_text)
        self.assertIn("ARGV: rm -f", docker_text)
        self.assertIn("ARGV: volume rm -f", docker_text)

    def test_snapshot_with_zankouria_repo_required_database_required_positive(self):
        self.h.make_snapshot(include_zankouria=True)
        result = self.h.run(extra={"FAKE_DOCKER_RUN_RC": "1"})
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.h.assert_docker_started(result, "zankouria repo strict")

    def test_snapshot_missing_verifier_fails_closed(self):
        self.h.make_snapshot()
        result = self.h.run(include_verifier=False)
        self._assert_negative(result, "verify-arch-snapshot", "verifier ausente")

    def test_snapshot_verifier_nonzero_fails_closed(self):
        self.h.make_snapshot()
        result = self.h.run(include_verifier=True)
        # Controlled double fails when FAKE_VERIFIER_RC is set.
        self.h.close()
        self.h = Harness(verifier=True, verifier_rc=7)
        self.h.make_snapshot()
        result = self.h.run(extra={"FAKE_VERIFIER_RC": "7"})
        self._assert_negative(result, "verify-arch-snapshot falló", "verifier rc")
        failed = list((self.h.root / "out" / "builds").glob("*/FAILED"))
        self.assertTrue(failed, "debe registrar FAILED")
        self.assertIn("reason=snapshot-verifier-failed", failed[0].read_text())

    def test_snapshot_verifier_without_report_fails_closed(self):
        self.h.make_snapshot()
        result = self.h.run(extra={"FAKE_VERIFIER_WRITE_REPORT": "0"})
        self._assert_negative(result, "no generó el reporte", "reporte ausente")

    def test_snapshot_immutability_change_fails_closed(self):
        self.h.make_snapshot()
        manifest = self.h.snapshot / "ARCH-SNAPSHOT.json"
        result = self.h.run(
            extra={
                "FAKE_DOCKER_RUN_RC": "0",
                "FAKE_DOCKER_TOUCH": str(manifest),
            }
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("cambió durante el build", result.stdout + result.stderr)
        failed = list((self.h.root / "out" / "builds").glob("*/FAILED"))
        self.assertTrue(failed)
        self.assertIn("reason=snapshot-immutability-changed", failed[0].read_text())

    def test_snapshot_cleanup_on_interruption(self):
        self.h.make_snapshot()
        env = self.h.env(extra={"FAKE_DOCKER_RUN_RC": "0", "FAKE_DOCKER_SLEEP": "30"})
        proc = subprocess.Popen(
            ["bash", str(self.h.root / "scripts" / "build-packages.sh")],
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
        try:
            deadline = time.time() + 10
            while time.time() < deadline and "RUN_STARTED" not in self.h.docker_text:
                time.sleep(0.05)
            self.assertIn("RUN_STARTED", self.h.docker_text)
            os.killpg(proc.pid, signal.SIGTERM)
            proc.communicate(timeout=10)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait(timeout=5)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("ARGV: rm -f", self.h.docker_text)
        self.assertIn("ARGV: volume rm -f", self.h.docker_text)

    def test_trust_domain_missing_fails(self):
        self.h.make_snapshot()
        result = self.h.run(extra={"ZANKOURIA_TRUST_DOMAIN": ""})
        self._assert_negative(result, "ZANKOURIA_TRUST_DOMAIN", "dominio ausente")

    def test_trust_domain_unknown_fails(self):
        self.h.make_snapshot()
        result = self.h.run(trust_domain="dominio-inventado")
        self._assert_negative(result, "desconocido", "dominio desconocido")

    def test_trust_domain_upstream_arch_rejected_for_snapshot(self):
        self.h.make_snapshot()
        result = self.h.run(trust_domain="upstream-arch")
        self._assert_negative(result, "incompatible", "upstream-arch snapshot")

    def test_trust_domain_mismatch_lock_fails(self):
        self.h.make_snapshot(domain="zankouria-test")
        result = self.h.run(trust_domain="zankouria-production")
        self._assert_negative(result, "incoherente", "dominio vs lock")

    def test_lock_domain_unknown_fails(self):
        self.h.make_snapshot()
        lock = self.h.read_lock()
        lock["trust_domain"] = "otro-dominio"
        self.h.write_lock(lock)
        result = self.h.run()
        self._assert_negative(result, "trust_domain desconocido", "lock unknown domain")

    def test_lock_domain_upstream_arch_fails(self):
        self.h.make_snapshot(domain="upstream-arch")
        result = self.h.run(trust_domain="zankouria-test")
        self._assert_negative(result, "upstream-arch", "lock upstream-arch mismatch")
        result = self.h.run(trust_domain="upstream-arch")
        self._assert_negative(result, "upstream-arch", "lock upstream-arch")

    def test_test_domain_never_release_candidate(self):
        self.h.make_snapshot(
            domain="zankouria-test",
            offline_available=True,
            offline_packages=True,
            anchor=True,
        )
        result = self.h.run(
            mode="release-candidate",
            extra={"ZANKOURIA_BUILDER_IMAGE": IMAGE_DIGEST},
        )
        self._assert_negative(result, "nunca se acepta", "test domain release-candidate")

    def test_test_domain_never_release_production(self):
        self.h.make_snapshot(
            domain="zankouria-test",
            offline_available=True,
            offline_packages=True,
            anchor=True,
        )
        result = self.h.run(
            mode="release-production",
            extra={"ZANKOURIA_BUILDER_IMAGE": IMAGE_DIGEST},
        )
        self._assert_negative(result, "nunca se acepta", "test domain release-production")

    def test_release_candidate_requires_digest_image(self):
        self.h.make_snapshot(
            domain="zankouria-production",
            offline_available=True,
            offline_packages=True,
            anchor=True,
        )
        result = self.h.run(mode="release-candidate", trust_domain="zankouria-production")
        self._assert_negative(result, "digest", "imagen mutable")

    def test_release_candidate_requires_offline_bundle(self):
        self.h.make_snapshot(
            domain="zankouria-production",
            offline_available=False,
            offline_packages=False,
            anchor=True,
        )
        result = self.h.run(
            mode="release-candidate",
            trust_domain="zankouria-production",
            extra={"ZANKOURIA_BUILDER_IMAGE": IMAGE_DIGEST},
        )
        self._assert_negative(result, "offline_bundle", "sin bundle offline")

    def test_release_candidate_positive_reaches_docker(self):
        self.h.make_snapshot(
            domain="zankouria-production",
            offline_available=True,
            offline_packages=True,
            anchor=True,
        )
        result = self.h.run(
            mode="release-candidate",
            trust_domain="zankouria-production",
            extra={"ZANKOURIA_BUILDER_IMAGE": IMAGE_DIGEST, "FAKE_DOCKER_RUN_RC": "1"},
        )
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.h.assert_docker_started(result, "release-candidate")
        self.assertIn("BUILD_MODE=release-candidate", self.h.docker_text)
        self.assertIn("ZANKOURIA_TRUST_DOMAIN=zankouria-production", self.h.docker_text)
        self.assertIn("--network none", self.h.docker_text)

    def test_release_production_fails_closed_without_anchor(self):
        self.h.make_snapshot(
            domain="zankouria-production",
            offline_available=True,
            offline_packages=True,
            anchor=True,
        )
        result = self.h.run(
            mode="release-production",
            trust_domain="zankouria-production",
            extra={"ZANKOURIA_BUILDER_IMAGE": IMAGE_DIGEST},
        )
        self._assert_negative(result, "release-production falla cerrado", "release-production sin ancla")

    def test_snapshot_id_invalid_and_alias_mismatch(self):
        self.h.make_snapshot()
        result = self.h.run(extra={"ZANKOURIA_ARCH_SNAPSHOT_ID": "latest"})
        self._assert_negative(result, "ID inmutable válido", "id latest")
        result = self.h.run(extra={"ZANKOURIA_SNAPSHOT_ID": SNAPSHOT_ID.replace("a" * 64, "f" * 64)})
        self._assert_negative(result, "alias", "alias mismatch")

    # --- pacman.conf estricto ---

    def _conf_case(self, old, new, needle="pacman.conf"):
        self.h.make_snapshot()
        text = self.h.current_conf()
        self.assertIn(old, text)
        self.h.set_conf(text.replace(old, new, 1))
        result = self.h.run()
        self._assert_negative(result, needle, f"pacman caso {old!r}->{new!r}")

    def test_pacman_rejects_weak_and_unsafe_configs(self):
        cases = [
            ("SigLevel = Required DatabaseOptional", "SigLevel = Required Optional", "SigLevel debilitado"),
            ("SigLevel = Required DatabaseOptional", "SigLevel = Required Never", "SigLevel debilitado"),
            ("SigLevel = Required DatabaseOptional", "SigLevel = Required TrustAll", "SigLevel debilitado"),
            ("LocalFileSigLevel = Required", "LocalFileSigLevel = Optional", "LocalFileSigLevel"),
            ("RemoteFileSigLevel = Required", "RemoteFileSigLevel = Optional", "RemoteFileSigLevel"),
            ("Architecture = x86_64", "Architecture = auto", "Architecture"),
            ("GPGDir = /etc/pacman.d/gnupg", "GPGDir = /home/carlos/gnupg", "host no aislada"),
            ("CacheDir = /var/cache/pacman/pkg", "CacheDir = /arch-snapshot/cache", "solo lectura"),
            ("DBPath = /var/lib/pacman", "DBPath = relative/db", "ruta absoluta"),
            ("HookDir = /etc/pacman.d/hooks\n", "", "faltan opciones obligatorias"),
            ("SigLevel = Required DatabaseOptional", "SigLevel = Required DatabaseOptional\nInclude = /etc/pacman.d/mirrorlist", "no permitida"),
            ("Server = file:///arch-snapshot/repos/$repo/os/$arch", "Server = https://geo.mirror.pkgbuild.com/$repo/os/$arch", "Server no autorizado"),
            ("Server = file:///arch-snapshot/repos/$repo/os/$arch", "Server = file:///arch-snapshot/repos/extra/os/x86_64", "Server no autorizado"),
            ("[options]", "[options]\n@PINNED@", "marcador"),
            ("[options]", "[options]\n# PENDIENTE", None),  # comment valid, skip
        ]
        for old, new, needle in cases:
            if needle is None:
                continue
            with self.subTest(old=old, new=new):
                self.h.close()
                self.h = Harness()
                self._conf_case(old, new, needle)

    def test_pacman_rejects_zankouria_database_optional(self):
        self.h.make_snapshot()
        self.h.set_conf(self.h.current_conf() + "[zankouria]\nSigLevel = Required DatabaseOptional\nServer = file:///arch-snapshot/repos/$repo/os/$arch\n")
        result = self.h.run()
        self._assert_negative(result, "[zankouria]", "zankouria db optional")

    def test_pacman_rejects_unknown_section_and_cacheserver(self):
        self.h.make_snapshot()
        self.h.set_conf(self.h.current_conf() + "[custom]\nSigLevel = Required DatabaseOptional\nServer = file:///arch-snapshot/repos/core/os/x86_64\n")
        result = self.h.run()
        self._assert_negative(result, "sección no permitida", "custom repo")
        self.h.close()
        self.h = Harness()
        self.h.make_snapshot(pacman_extra="\nCacheServer = https://example.invalid\n")
        result = self.h.run()
        self._assert_negative(result, "no permitida", "CacheServer")

    # --- Lock y contenido del snapshot ---

    def _lock_case(self, mutate, needle):
        self.h.make_snapshot()
        lock = self.h.read_lock()
        mutate(lock)
        self.h.write_lock(lock)
        result = self.h.run()
        self._assert_negative(result, needle, "lock caso")

    def test_lock_rejects_unknown_keys_missing_fields_and_placeholders(self):
        self._lock_case(lambda l: l.update({"extra": "x"}), "claves no permitidas")
        self.h.close(); self.h = Harness()
        self._lock_case(lambda l: l.pop("schema_version"), "faltan campos obligatorios")
        self.h.close(); self.h = Harness()
        self._lock_case(lambda l: l.update({"snapshot_base_url": "<URL_INMUTABLE_APROBADA_O_RUTA_LOCAL>"}), "marcador")
        self.h.close(); self.h = Harness()
        self._lock_case(lambda l: l.update({"root_fingerprint": "a" * 64}), "root_fingerprint")

    def test_lock_rejects_arbitrary_id_and_bad_hash_types(self):
        self._lock_case(lambda l: l.update({"arch_snapshot_id": "arbitrary-id-not-immutable-pattern"}), "no inmutable")
        self.h.close(); self.h = Harness()
        self._lock_case(lambda l: l.update({"manifest_sha256": "a" * 64}), "objeto {algorithm,value}")
        self.h.close(); self.h = Harness()
        self._lock_case(lambda l: l.update({"offline_bundle": {"available": True, "includes_package_files": False, "bundle_sha256": None}}), "offline_bundle")

    def test_lock_vs_actual_snapshot_content(self):
        self.h.make_snapshot()
        manifest = self.h.snapshot / "ARCH-SNAPSHOT.json"
        original = manifest.read_bytes()
        manifest.write_bytes(original + b"\n")
        result = self.h.run()
        self._assert_negative(result, "manifest_sha256 del lock no coincide", "manifest tamper")
        self.h.close(); self.h = Harness()
        self.h.make_snapshot()
        checksums = self.h.snapshot / "checksums.sha256"
        checksums.write_bytes(checksums.read_bytes() + b"\n")
        result = self.h.run()
        self._assert_negative(result, "checksums_sha256 del lock no coincide", "checksums tamper")
        self.h.close(); self.h = Harness()
        self.h.make_snapshot()
        (self.h.snapshot / "ARCH-SNAPSHOT.json").write_text("{corrupt", encoding="utf-8")
        result = self.h.run()
        self._assert_negative(result, "no coincide con ARCH-SNAPSHOT.json", "manifest corrupto vs lock")
        self.h.close(); self.h = Harness()
        self.h.make_snapshot()
        (self.h.snapshot / "ARCH-SNAPSHOT.json").unlink()
        result = self.h.run()
        self._assert_negative(result, "ARCH-SNAPSHOT.json", "manifest ausente")

    def test_manifest_db_tamper_and_id_mismatch(self):
        self.h.make_snapshot()
        db = self.h.snapshot / "repos" / "core" / "os" / "x86_64" / "core.db"
        db.write_bytes(b"tampered-db")
        result = self.h.run()
        self._assert_negative(result, "no coincide con el manifiesto", "db tamper")
        self.h.close(); self.h = Harness()
        self.h.make_snapshot()
        manifest_path = self.h.snapshot / "ARCH-SNAPSHOT.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["arch_snapshot_id"] = SNAPSHOT_ID.replace("a" * 64, "f" * 64)
        manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode()
        manifest_path.write_bytes(manifest_bytes)
        checksums_path = self.h.snapshot / "checksums.sha256"
        lines = checksums_path.read_text().splitlines()
        lines = [f"{sha256_bytes(manifest_bytes)}  ARCH-SNAPSHOT.json" if l.endswith("ARCH-SNAPSHOT.json") else l for l in lines]
        checksums_path.write_text("\n".join(lines) + "\n")
        lock = self.h.read_lock()
        lock["manifest_sha256"]["value"] = sha256_bytes(manifest_bytes)
        lock["checksums_sha256"]["value"] = sha256_bytes(checksums_path.read_bytes())
        self.h.write_lock(lock)
        result = self.h.run()
        self._assert_negative(result, "arch_snapshot_id no coincide", "manifest id mismatch")

    def test_snapshot_missing_db_and_manifest_structure(self):
        self.h.make_snapshot()
        (self.h.snapshot / "repos" / "extra" / "os" / "x86_64" / "extra.db").unlink()
        result = self.h.run()
        self._assert_negative(result, "falta DB", "db ausente")
        self.h.close(); self.h = Harness()
        self.h.make_snapshot()
        manifest_path = self.h.snapshot / "ARCH-SNAPSHOT.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["filenames"] = None
        manifest["repositories"] = [manifest["repositories"][0]]
        manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode()
        manifest_path.write_bytes(manifest_bytes)
        checksums_path = self.h.snapshot / "checksums.sha256"
        lines = checksums_path.read_text().splitlines()
        lines = [f"{sha256_bytes(manifest_bytes)}  ARCH-SNAPSHOT.json" if l.endswith("ARCH-SNAPSHOT.json") else l for l in lines]
        checksums_path.write_text("\n".join(lines) + "\n")
        lock = self.h.read_lock()
        lock["manifest_sha256"]["value"] = sha256_bytes(manifest_bytes)
        lock["checksums_sha256"]["value"] = sha256_bytes(checksums_path.read_bytes())
        self.h.write_lock(lock)
        result = self.h.run()
        self._assert_negative(result, "falta repositorio requerido", "extra ausente manifest")

    # --- Filesystem POSIX ---

    def test_non_posix_filesystems_rejected(self):
        variants = [
            "ntfs3",
            "fuseblk",
            "fuse.sshfs",
            "cifs",
            "smb3",
            "exfat",
            "vfat",
            "UNKNOWN (0x7366746e)",
            "UNKNOWN (0x65735546)",
        ]
        for variant in variants:
            with self.subTest(fs=variant):
                self.h.close()
                self.h = Harness()
                self.h.make_snapshot()
                result = self.h.run(fake_stat="fs", extra={"FAKE_FS_TYPE": variant})
                self._assert_negative(result, "filesystem no POSIX", f"fs {variant}")

    # --- dependencies.lock ---

    def test_duplicate_or_unknown_dependencies_lock_keys_rejected(self):
        self.h.make_snapshot()
        lock_path = self.h.root / "dependencies.lock"
        text = lock_path.read_text()
        lock_path.write_text(text + "ZANKOURIA_PACKAGES_SHA=" + "a" * 40 + "\n")
        result = self.h.run()
        self._assert_negative(result, "clave duplicada", "lock duplicado")
        self.h.close(); self.h = Harness()
        self.h.make_snapshot()
        lock_path = self.h.root / "dependencies.lock"
        lock_path.write_text(lock_path.read_text() + "ZANKOURIA_EXTRA=1\n")
        result = self.h.run()
        self._assert_negative(result, "clave no permitida", "lock extra")

    # --- Inner hardening estático ---

    def test_inner_cleanup_unmounts_and_removes_chroot(self):
        inner = (SCRIPTS / "build-packages-inner.sh").read_text(encoding="utf-8")
        start = inner.index("unmount_chroot_mounts() {")
        end = inner.index("on_exit() {")
        snippet = inner[start:end]
        base = self.h.root / "cleanup-test"
        chroot_stage = base / "chroot"
        log_stage = base / "logs"
        mount_target = chroot_stage / "root" / "arch-snapshot" / "repos"
        mount_target.mkdir(parents=True)
        log_stage.mkdir(parents=True)
        umount_log = base / "umount.log"
        cleanup_bin = base / "bin"
        cleanup_bin.mkdir()
        self.h._write_executable(
            cleanup_bin / "findmnt",
            "#!/usr/bin/env bash\necho \"$FAKE_MOUNT_TARGET\"\n",
        )
        self.h._write_executable(
            cleanup_bin / "umount",
            f"#!/usr/bin/env bash\necho \"$*\" >> \"{umount_log}\"\nexit 0\n",
        )
        script = (
            "set -euo pipefail\n"
            "cleaned=0\n"
            f"CHROOT_STAGE='{chroot_stage}'\n"
            f"LOG_STAGE='{log_stage}'\n"
            f"BUILD_OUT='{base / 'out'}'\n"
            + snippet
            + "cleanup_chroot_safe\n"
        )
        env = os.environ.copy()
        env["PATH"] = f"{cleanup_bin}:{env.get('PATH', '')}"
        env["FAKE_MOUNT_TARGET"] = str(mount_target)
        result = subprocess.run(["bash", "-c", script], env=env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn(str(mount_target), umount_log.read_text(encoding="utf-8"))
        self.assertFalse((chroot_stage / "root").exists())
        cleanup_log = (log_stage / "chroot-cleanup.log").read_text(encoding="utf-8")
        self.assertIn("umount:", cleanup_log)
        self.assertIn("OK: chroot eliminado", cleanup_log)

    def test_inner_contract_mount_cleanup_fs_and_modes(self):
        inner = (SCRIPTS / "build-packages-inner.sh").read_text(encoding="utf-8")
        for needle in (
            "unmount_chroot_mounts",
            "/proc/self/mountinfo",
            "*fuse*",
            "*0x7366746e*",
            "SNAPSHOT_MANIFEST_SHA256",
            "checksums.sha256",
            "El snapshot montado",
            "trap 'exit 143' TERM",
            "SNAPSHOT_VERIFICATION_STATUS",
            "release-candidate",
            "release-production",
            "SNAPSHOT_CONF_SHA256",
        ):
            self.assertIn(needle, inner, needle)
        # The old inconsistent mode names must not remain accepted.
        self.assertNotIn("snapshot-lock-shape-validated", inner)
        self.assertNotIn("experimental-rolling", inner)
        self.assertNotIn("not-verified-by-a", inner)
        result = subprocess.run(["bash", "-n", str(SCRIPTS / "build-packages-inner.sh")], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
