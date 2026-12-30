#!/usr/bin/env python3
"""Contract tests for the clean-chroot package builder hardening.

The suite uses controlled doubles for docker, verify-arch-snapshot and stat.
It never runs a real container, chroot, network build, signature check, or
modifies dependencies.lock.
"""

from __future__ import annotations

import datetime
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
KEYRING_DIR = "keyring/archlinux-keyring-20261204-1"
KEYRING_FILES = {
    "archlinux.gpg": b"archlinux-gpg-fixture",
    "archlinux-trusted": b"0123456789ABCDEF0123456789ABCDEF01234567:4:\n",
    "archlinux-revoked": b"0123456789ABCDEF\n",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Harness:
    def __init__(self, *, verifier=True, verifier_rc=0, verifier_report=True):
        self._tmp = tempfile.TemporaryDirectory(prefix="zk03-", dir=TMP_BASE)
        self.root = Path(self._tmp.name)
        (self.root / "scripts").mkdir()
        shutil.copytree(ROOT / "config", self.root / "config")
        (self.root / "tools" / "zk032").mkdir(parents=True)
        (self.root / "out").mkdir()
        for name in (
            "build-packages.sh",
            "build-packages-inner.sh",
            "fetch-dependencies.sh",
            "build-inputs.py",
            "check-effective-pacman.py",
        ):
            shutil.copy2(SCRIPTS / name, self.root / "scripts" / name)
        shutil.copytree(
            ROOT / "builder-image",
            self.root / "builder-image",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        shutil.copy2(ROOT / "dependencies.lock", self.root / "dependencies.lock")
        (self.root / "out" / "zankouria-dev-key.gpg").write_bytes(b"dev-public-key-fixture")

        self.fakebin = self.root / "fakebin"
        self.fakebin.mkdir()
        self.docker_log = self.root / "docker.log"
        self.verifier_log = self.root / "verifier.log"
        self.stat_bin = self.root / "statbin"
        self.stat_bin.mkdir()
        self.success_script = self.root / "simulate_inner_success.py"
        self.success_script.write_text(self._simulator_source(), encoding="utf-8")
        self.success_script.chmod(0o755)
        self.builder_lock = json.loads(
            (ROOT / "builder-image" / "builder-image.lock.json").read_text(encoding="utf-8")
        )
        self.default_inspect_json = self.root / "default-docker-inspect.json"
        self.default_inspect_json.write_text(
            json.dumps([self._inspect_fixture()]) + "\n", encoding="utf-8"
        )
        self.default_probe_json = self.root / "default-docker-probe.json"
        self.default_probe_json.write_text(
            json.dumps(self._probe_fixture(), sort_keys=True) + "\n", encoding="utf-8"
        )

        self._write_executable(
            self.fakebin / "docker",
            f"""#!/usr/bin/env bash
log="${{FAKE_DOCKER_LOG:?}}"
printf 'ARGV:' >> "$log"; printf ' %s' "$@" >> "$log"; printf '\\n' >> "$log"
for a in "$@"; do printf 'ARG:%s\\n' "$a" >> "$log"; done
case "${{1:-}}" in
    info) exit 0 ;;
    image)
        if [ "${{FAKE_DOCKER_IMAGE_FAIL:-0}}" = "1" ]; then exit 1; fi
        fmt=""
        prev=""
        for a in "$@"; do
            if [ "$prev" = "--format" ]; then fmt="$a"; fi
            prev="$a"
        done
        if [[ "$fmt" == *RepoDigests* ]]; then
            printf '%s\\n' "${{FAKE_DOCKER_DIGEST:-{IMAGE_DIGEST}}}"; exit 0
        fi
        if [ -n "$fmt" ]; then
            printf '%s\\n' "${{FAKE_DOCKER_IMAGE_ID:-$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[0]["Id"])' "${{FAKE_DOCKER_INSPECT_JSON:?}}")}}"; exit 0
        fi
        cat "${{FAKE_DOCKER_INSPECT_JSON:?}}"; exit 0 ;;
    volume) exit 0 ;;
    rm) exit 0 ;;
    run)
        is_inner=0
        for a in "$@"; do
            if [ "$a" = "/usr/local/bin/zankouria-build-packages-inner.sh" ]; then is_inner=1; fi
        done
        if [ "$is_inner" = "0" ]; then
            if [ "${{FAKE_DOCKER_PROBE_FAIL:-0}}" = "1" ]; then
                echo "probe falló (doble controlado)" >&2
                exit 1
            fi
            cat "${{FAKE_DOCKER_PROBE_JSON:?}}"
            exit 0
        fi
        printf 'RUN_STARTED\\n' >> "$log"
        if [ "${{FAKE_DOCKER_SIMULATE_SUCCESS:-0}}" = "1" ]; then
            exec python3 "${{FAKE_DOCKER_SUCCESS_SCRIPT:?}}" "$@"
        fi
        if [ -n "${{FAKE_DOCKER_TOUCH:-}}" ]; then
            printf 'mutated\\n' >> "$FAKE_DOCKER_TOUCH"
        fi
        if [ -n "${{FAKE_DOCKER_TOUCH_INPUT:-}}" ]; then
            printf 'mutated\\n' >> "$FAKE_DOCKER_TOUCH_INPUT"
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

        self.verifier_path = self.root / "tools" / "zk032" / "verify-arch-snapshot"
        self.pin_path = self.root / "config" / "verify-arch-snapshot.sha256"
        if verifier:
            self._write_verifier(verifier_rc=verifier_rc, verifier_report=verifier_report)
        self.snapshot = self.root / "snapshot"
        self.lock = self.root / "arch-snapshot.lock"
        self.conf = self.root / "pacman.conf"
        self.report_fixture = self.root / "report-fixture.json"

    def _write_verifier(self, *, verifier_rc=0, verifier_report=True):
        content = f"""#!/usr/bin/env bash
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
        if [ -n "${{FAKE_VERIFIER_REPORT_FIXTURE:-}}" ]; then
            cp "$FAKE_VERIFIER_REPORT_FIXTURE" "$report"
        else
            printf '{{}}\\n' > "$report"
        fi
    fi
fi
echo "verificador doble: pass controlado"
exit 0
"""
        for path in (self.fakebin / "verify-arch-snapshot", self.verifier_path):
            self._write_executable(path, content)
        self.pin_path.write_text(sha256_bytes(content.encode()) + "\n", encoding="utf-8")

    def _inspect_fixture(self) -> dict:
        lock = self.builder_lock
        result = lock["build_result"]
        return {
            "Id": result["image_id"],
            "RepoTags": [lock["image"]["tag"]],
            "RepoDigests": result["repo_digests"],
            "Created": result["created"],
            "Architecture": "amd64",
            "Os": "linux",
            "Size": result["size_bytes"],
            "RootFS": {"Type": "layers", "Layers": list(result["layers"])},
            "Config": {
                "User": result["config_user"],
                "Labels": {
                    "org.zankouria.builder-image.name": lock["image"]["name"],
                    "org.zankouria.builder-image.version": lock["image"]["version"],
                    "org.zankouria.builder-image.experimental": "true",
                    "org.zankouria.builder-image.release-ready": "false",
                    "org.zankouria.builder-image.base-digest": lock["base_image"]["digest"],
                    "org.zankouria.builder-image.snapshot-id": lock["snapshot"]["arch_snapshot_id"],
                    "org.zankouria.builder-image.definition-sha256": lock["definition"]["definition_sha256"],
                },
                "Env": [
                    "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
                    f"LANG={lock['environment']['LANG']}",
                    f"LC_ALL={lock['environment']['LC_ALL']}",
                    f"TZ={lock['environment']['TZ']}",
                    f"SOURCE_DATE_EPOCH={lock['environment']['SOURCE_DATE_EPOCH']}",
                    f"HOME={lock['environment']['HOME']}",
                ],
            },
        }

    def _probe_fixture(self) -> dict:
        lock = self.builder_lock
        return {
            "machine": "x86_64",
            "env": {
                "LC_ALL": lock["environment"]["LC_ALL"],
                "LANG": lock["environment"]["LANG"],
                "TZ": lock["environment"]["TZ"],
                "SOURCE_DATE_EPOCH": str(lock["environment"]["SOURCE_DATE_EPOCH"]),
                "HOME": lock["environment"]["HOME"],
            },
            "python_version": "Python " + lock["toolchain"]["python"]["binary_version"],
            "makepkg_version": lock["toolchain"]["makepkg"]["version_line"],
            "pacman_q_rc": 0,
            "packages": {entry["name"]: entry["version"] for entry in lock["packages"]},
            "hashes": {
                "pacman_conf": lock["pacman_conf"]["sha256"],
                "packages_sha256": lock["packages_sha256"]["sha256"],
                "makepkg_conf": lock["toolchain"]["makepkg_conf_sha256"],
            },
            "missing_tools": [],
            "builder_user": {
                "exists": True,
                "uid": lock["builder_user"]["uid"],
                "gid": lock["builder_user"]["gid"],
                "home": lock["builder_user"]["home"],
                "shell": lock["builder_user"]["shell"],
                "password_field": "!!",
            },
            "sudo_present": False,
        }

    def write_inspect_variant(self, name: str, mutate) -> Path:
        data = self._inspect_fixture()
        mutate(data)
        path = self.root / name
        path.write_text(json.dumps([data]) + "\n", encoding="utf-8")
        return path

    def write_probe_variant(self, name: str, mutate) -> Path:
        data = self._probe_fixture()
        mutate(data)
        path = self.root / name
        path.write_text(json.dumps(data, sort_keys=True) + "\n", encoding="utf-8")
        return path

    @staticmethod
    def _simulator_source() -> str:
        return r'''#!/usr/bin/env python3
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

args = sys.argv[1:]
env_map = {}
mounts = {}
index = 0
while index < len(args):
    if args[index] == "-e" and index + 1 < len(args) and "=" in args[index + 1]:
        key, value = args[index + 1].split("=", 1)
        env_map[key] = value
        index += 2
        continue
    if args[index] == "-v" and index + 1 < len(args):
        spec = args[index + 1]
        parts = spec.split(":")
        host = parts[0]
        dest = parts[1] if len(parts) > 1 else ""
        mounts[dest] = host
        index += 2
        continue
    index += 1

out_dir = pathlib.Path(mounts["/out"])
helper = pathlib.Path(mounts["/usr/local/bin/zankouria-build-inputs.py"])
host_manifest = out_dir / "build-inputs.host.json"
host_sha = env_map["BUILD_INPUTS_HOST_SHA256"]
mode = env_map.get("BUILD_MODE", "")
build_id = env_map.get("BUILD_ID", "")
trust_domain = env_map.get("TRUST_DOMAIN", "")
verifier_sha = env_map.get("VERIFIER_SHA256", "")
tmp_base = "/tmp/opencode" if pathlib.Path("/tmp/opencode").is_dir() else None
stage = pathlib.Path(tempfile.mkdtemp(prefix="sim-stage-", dir=tmp_base))
try:
    container = {
        "toolchain": {
            "pacman_version": "7.1.0-sim",
            "devtools_version": "1.5.3-1-sim",
            "makepkg_version": "makepkg (pacman) 7.1.0",
            "gpg_version": "2.4.9-sim",
            "chroot_pacman_version": "7.1.0-sim",
            "chroot_makepkg_version": "makepkg (pacman) 7.1.0",
        },
        "makepkg_conf_sha256": "a" * 64,
        "chroot_makepkg_conf_sha256": "b" * 64,
        "build_makepkg_conf_sha256": "c" * 64,
        "pacman_conf_sha256": "d" * 64,
        "effective_pacman_conf_sha256": "e" * 64,
        "effective_chroot_pacman_conf_sha256": "f" * 64,
        "container_pacman_conf_sha256": "1" * 64,
        "keyring_source": "snapshot-pinned",
        "builder_uid": "65532",
        "builder_gid": "65532",
        "builder_uid_differs_host": "1",
        "builder_sudoers": "none",
        "builder_sudo_binary": "removed-in-chroot",
        "chroot_no_new_privileges": "yes",
        "dependency_installation": "preinstalled-root-before-builder",
        "chroot_build_method": "sim",
        "source_verification": "makepkg-verifysource-non-root",
        "full_build_integrity": "makepkg-non-root-sin-flags-de-omision",
    }
    container_path = stage / "container-inputs.json"
    container_path.write_text(
        json.dumps(container, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
        encoding="utf-8",
    )
    final_path = stage / "build-inputs.json"
    finalize = subprocess.run(
        [
            "python3",
            str(helper),
            "finalize",
            "--manifest",
            str(host_manifest),
            "--container-json",
            str(container_path),
            "--output",
            str(final_path),
            "--expected-host-sha256",
            host_sha,
        ],
        capture_output=True,
        text=True,
    )
    if finalize.returncode != 0:
        sys.stderr.write(finalize.stderr)
        sys.exit(finalize.returncode)
    final_sha = finalize.stdout.strip()
    (stage / "build-inputs.sha256").write_text(
        f"{final_sha}  build-inputs.json\n", encoding="utf-8"
    )
    (stage / "logs").mkdir()
    (stage / "logs" / "sim-inner.log").write_text(
        "simulated inner success\n", encoding="utf-8"
    )
    packages_dir = stage / "packages"
    packages_dir.mkdir()
    expected = [
        "zankouria-base",
        "zankouria-branding",
        "zankouria-calamares",
        "zankouria-calamares-config",
        "zankouria-cli",
        "zankouria-kde-theme",
        "zankouria-keyring",
        "zankouria-profiles",
        "zankouria-wallpapers",
        "hardware-probe",
    ]
    for package_name in expected:
        (packages_dir / f"{package_name}-0.1.0-1-any.pkg.tar.zst").write_bytes(
            f"fake-package-{package_name}\n".encode()
        )
    arch_ref = {
        "schema_version": "1.0",
        "build_inputs_sha256": final_sha,
        "build_inputs_host_sha256": host_sha,
    }
    (stage / "arch-build-reference.json").write_text(
        json.dumps(arch_ref, indent=2) + "\n", encoding="utf-8"
    )
    manifest = {
        "schema": "zankouria-build-manifest/0.1",
        "build_id": build_id,
        "classification": mode,
        "mode": mode,
        "release_ready": False,
        "blockers": ["ZK-030", "ZK-007"],
        "build_inputs_sha256": final_sha,
        "build_inputs_host_sha256": host_sha,
        "build_inputs_file": "build-inputs.json",
        "build_inputs_host_file": "build-inputs.host.json",
        "arch_snapshot": {
            "trust_domain": trust_domain if mode != "rolling-experimental" else None,
            "verification_status": "experimental-pass",
            "release_ready": False,
            "verifier_result": "pass",
            "verifier_scope": "experimental",
            "verifier_sha256": verifier_sha or None,
        },
        "arch_build_reference": arch_ref,
        "packages": [
            {"name": n, "filename": f"{n}-0.1.0-1-any.pkg.tar.zst"}
            for n in expected
        ],
    }
    (stage / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    checksum_paths = []
    for sub in ("packages", "logs"):
        for path in sorted((stage / sub).rglob("*")):
            if path.is_file():
                checksum_paths.append(path.relative_to(stage).as_posix())
    for name in ("build-inputs.json", "build-inputs.sha256", "arch-build-reference.json"):
        checksum_paths.append(name)
    lines = []
    for rel in sorted(checksum_paths):
        digest = hashlib.sha256((stage / rel).read_bytes()).hexdigest()
        lines.append(f"{digest}  {rel}")
    (stage / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
    manifest_digest = hashlib.sha256((stage / "manifest.json").read_bytes()).hexdigest()
    (stage / "manifest.sha256").write_text(
        f"{manifest_digest}  manifest.json\n", encoding="utf-8"
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "packages").mkdir(exist_ok=True)
    (out_dir / "logs").mkdir(exist_ok=True)
    for path in sorted((stage / "packages").rglob("*")):
        if path.is_file():
            shutil.copy2(path, out_dir / "packages" / path.name)
    for path in sorted((stage / "logs").rglob("*")):
        if path.is_file():
            shutil.copy2(path, out_dir / "logs" / path.relative_to(stage / "logs"))
    for name in (
        "build-inputs.json",
        "build-inputs.sha256",
        "arch-build-reference.json",
        "manifest.json",
        "SHA256SUMS",
        "manifest.sha256",
    ):
        shutil.copy2(stage / name, out_dir / name)
    tamper = os.environ.get("FAKE_DOCKER_TAMPER_MODE", "")
    if tamper == "final":
        with open(out_dir / "build-inputs.json", "ab") as handle:
            handle.write(b" ")
    elif tamper == "host":
        with open(out_dir / "build-inputs.host.json", "ab") as handle:
            handle.write(b" ")
    print("simulated inner success with valid final manifest")
finally:
    shutil.rmtree(stage, ignore_errors=True)
sys.exit(0)
'''

    @staticmethod
    def _write_executable(path: Path, content: str) -> None:
        path.write_text(content, encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    def close(self):
        self._tmp.cleanup()

    def valid_report(self, **overrides):
        lock_sha = sha256_bytes(self.lock.read_bytes()) if self.lock.exists() else "0" * 64
        verifier_sha = sha256_bytes(self.verifier_path.read_bytes()) if self.verifier_path.exists() else "0" * 64
        report = {
            "schema_version": 1,
            "result": "pass",
            "scope": "experimental",
            "trust_domain": "upstream-arch",
            "snapshot_id": SNAPSHOT_ID,
            "lock_sha256": lock_sha,
            "generated_at": utc_now(),
            "verification": {
                "performed": True,
                "verifier": {
                    "name": "verify-arch-snapshot",
                    "version": "0.2.0-test",
                    "sha256": verifier_sha,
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
        for key, value in overrides.items():
            if key == "verification":
                report["verification"].update(value)
            else:
                report[key] = value
        return report

    def write_report_fixture(self, mutator=None, raw_bytes=None, name="report-fixture.json"):
        path = self.root / name
        if raw_bytes is not None:
            path.write_bytes(raw_bytes)
        else:
            report = self.valid_report()
            if mutator is not None:
                mutator(report)
            path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return path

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
        zankouria_db = b"zankouria-db-fixture"
        if include_zankouria:
            zdir = snap / "repos" / "zankouria" / "os" / "x86_64"
            zdir.mkdir(parents=True, exist_ok=True)
            (zdir / "zankouria.db").write_bytes(zankouria_db)
        keyring_dir = snap / KEYRING_DIR
        keyring_dir.mkdir(parents=True, exist_ok=True)
        keyring_entries = []
        for name, data in KEYRING_FILES.items():
            (keyring_dir / name).write_bytes(data)
            keyring_entries.append(
                {"path": name, "sha256": sha256_bytes(data), "size_bytes": len(data)}
            )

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
                "extracted_directory": KEYRING_DIR,
                "extracted_files": keyring_entries,
            },
            "scope": {"mode": "selected", "package_count": 0, "closure_sha256": "4" * 64},
        }
        manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode()
        (snap / "ARCH-SNAPSHOT.json").write_bytes(manifest_bytes)
        checksum_lines = [
            f"{sha256_bytes(manifest_bytes)}  ARCH-SNAPSHOT.json",
            f"{sha256_bytes(core_db)}  repos/core/os/x86_64/core.db",
            f"{sha256_bytes(extra_db)}  repos/extra/os/x86_64/extra.db",
        ]
        for name, data in KEYRING_FILES.items():
            checksum_lines.append(
                f"{sha256_bytes(data)}  {KEYRING_DIR}/{name}"
            )
        if include_zankouria:
            checksum_lines.append(
                f"{sha256_bytes(zankouria_db)}  repos/zankouria/os/x86_64/zankouria.db"
            )
        checksums = ("\n".join(checksum_lines) + "\n").encode()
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
            if key.startswith("ZANKOURIA_") or key in {
                "CI",
                "PACMAN_CONF",
                "FAKE_VERIFIER_REPORT_FIXTURE",
            }:
                env.pop(key, None)
        # Default fresh contract report fixture for each invocation.
        default_fixture = self.write_report_fixture(name="report-fixture-default.json")
        env["FAKE_VERIFIER_REPORT_FIXTURE"] = str(default_fixture)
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
        env["FAKE_DOCKER_SUCCESS_SCRIPT"] = str(self.success_script)
        env["FAKE_DOCKER_INSPECT_JSON"] = str(self.default_inspect_json)
        env["FAKE_DOCKER_PROBE_JSON"] = str(self.default_probe_json)
        env["FAKE_VERIFIER_LOG"] = str(self.verifier_log)
        if not include_verifier:
            env["ZANKOURIA_VERIFIER_PATH"] = str(self.root / "missing-verifier")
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
        result = self.h.run(use_snapshot=False, mode="snapshot-experimental")
        self._assert_negative(result, "faltan variables de snapshot", "sin inputs")

    def test_snapshot_experimental_positive_mounts_isolated_and_cleans_up(self):
        self.h.make_snapshot(offline_available=False, offline_packages=False)
        result = self.h.run(extra={"FAKE_DOCKER_RUN_RC": "1"})
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.h.assert_docker_started(result, "snapshot-experimental")
        docker_text = self.h.docker_text
        self.assertIn("--network none", docker_text)
        self.assertNotIn("--network host", docker_text)
        self.assertNotIn("zankouria-pacman-cache", docker_text)
        self.assertIn(f"{self.h.snapshot}:/arch-snapshot:ro", docker_text)
        self.assertIn(f"{self.h.conf}:/arch-pacman.conf:ro", docker_text)
        self.assertIn(f"{self.h.lock}:/arch-snapshot.lock:ro", docker_text)
        self.assertIn(":/inputs:ro", docker_text)
        self.assertIn(":/build-inputs.host.json:ro", docker_text)
        self.assertNotIn(":/sources/", docker_text)
        build_dirs = sorted((self.h.root / "out" / "builds").iterdir())
        self.assertEqual(len(build_dirs), 1)
        self.assertIn(f"{build_dirs[0]}:/out", docker_text)
        self.assertNotIn(f"{self.h.root / 'out'}:/out", docker_text)
        self.assertIn("ZANKOURIA_TRUST_DOMAIN=zankouria-test", docker_text)
        self.assertIn("SNAPSHOT_VERIFICATION_STATUS=experimental-pass", docker_text)
        self.assertIn("VERIFIER_VERSION=0.2.0-test", docker_text)
        self.assertIn("VERIFIER_BLOCKERS_JSON=[\"ZK-030\",\"ZK-007\"]", docker_text)
        self.assertIn("BUILD_MODE=snapshot-experimental", docker_text)
        verifier_text = self.h.verifier_text
        self.assertIn(f"--snapshot-dir {self.h.snapshot}", verifier_text)
        self.assertIn(f"--snapshot-id {SNAPSHOT_ID}", verifier_text)
        self.assertIn(f"--lock {self.h.lock}", verifier_text)
        self.assertIn("--trust-domain zankouria-test", verifier_text)
        self.assertIn("--allow-pending-zk-030", verifier_text)
        self.assertIn("--report", verifier_text)
        self.assertIn("ARGV: rm -f", docker_text)
        self.assertIn("ARGV: volume rm -f", docker_text)
        builds = list((self.h.root / "out" / "builds").glob("*/inputs"))
        self.assertEqual(len(builds), 1)
        self.assertTrue((builds[0].parent / "build-inputs.host.json").is_file())
        self.assertFalse((builds[0].parent / "build-inputs.json").exists())
        manifest = json.loads((builds[0].parent / "build-inputs.host.json").read_text())
        kinds = {entry["kind"] for entry in manifest["inputs"]}
        self.assertIn("pkgbuild", kinds)
        self.assertIn("dependencies_lock", kinds)
        self.assertIn("snapshot_lock", kinds)
        self.assertIn("pacman_conf", kinds)
        self.assertIn("verifier", kinds)
        self.assertIn("verifier_pin", kinds)

    def test_container_isolation_profile_replaces_privileged(self):
        self.h.make_snapshot()
        result = self.h.run(extra={"FAKE_DOCKER_RUN_RC": "1"})
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.h.assert_docker_started(result, "perfil de aislamiento")
        text = self.h.docker_text
        self.assertNotIn("--privileged", text)
        self.assertNotIn("--device", text)
        self.assertIn("--cap-drop=ALL", text)
        for cap in (
            "CHOWN", "DAC_OVERRIDE", "FSETID", "FOWNER", "KILL", "SETGID",
            "SETUID", "SETPCAP", "SYS_CHROOT", "SYS_ADMIN", "MKNOD", "SETFCAP",
        ):
            self.assertIn(f"--cap-add={cap}", text)
        self.assertIn("--security-opt=no-new-privileges=true", text)
        self.assertIn("--cgroupns=private", text)
        build_dir = next((self.h.root / "out" / "builds").iterdir())
        self.assertIn(f"{build_dir / 'inputs'}:/out/inputs:ro", text)
        self.assertIn(
            f"{build_dir / 'build-inputs.host.json'}:/out/build-inputs.host.json:ro",
            text,
        )
        self.assertIn(
            f"{build_dir / 'arch-snapshot-verification.json'}:/out/arch-snapshot-verification.json:ro",
            text,
        )

    def test_missing_local_builder_image_rejected_no_implicit_pull(self):
        self.h.make_snapshot()
        result = self.h.run(extra={"FAKE_DOCKER_IMAGE_FAIL": "1"})
        self._assert_negative(result, "no está presente localmente", "imagen ausente")

    def test_dependencies_lock_rejects_non_official_repository_urls(self):
        self.h.make_snapshot()
        lock_path = self.h.root / "dependencies.lock"
        text = lock_path.read_text(encoding="utf-8")
        lock_path.write_text(
            text.replace(
                "https://github.com/Zankouria-Linux/zankouria-packages.git",
                "https://github.com/attacker/zankouria-packages.git",
            ),
            encoding="utf-8",
        )
        result = self.h.run()
        self._assert_negative(result, "URL no permitida", "url no confiable")

    def test_dev_key_symlink_rejected(self):
        self.h.make_snapshot()
        key = self.h.root / "out" / "zankouria-dev-key.gpg"
        real = self.h.root / "real-dev-key.gpg"
        real.write_bytes(b"real-key")
        key.unlink()
        key.symlink_to(real)
        result = self.h.run()
        self._assert_negative(result, "symlink", "dev key symlink")

    def test_snapshot_lock_symlink_rejected(self):
        self.h.make_snapshot()
        real = self.h.root / "real-arch-snapshot.lock"
        real.write_bytes(self.h.lock.read_bytes())
        self.h.lock.unlink()
        self.h.lock.symlink_to(real)
        result = self.h.run()
        self._assert_negative(result, "symlink", "snapshot lock symlink")

    def test_snapshot_authenticated_legacy_alias_maps_to_experimental(self):
        self.h.make_snapshot()
        result = self.h.run(mode="snapshot-authenticated", extra={"FAKE_DOCKER_RUN_RC": "1"})
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.h.assert_docker_started(result, "alias snapshot-authenticated")
        self.assertIn("BUILD_MODE=snapshot-experimental", self.h.docker_text)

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

    # --- Contrato experimental v1 del reporte del verificador ---

    def _report_negative(self, mutate=None, *, needle="contrato experimental v1", raw=None, extra=None):
        self.h.make_snapshot()
        fixture = self.h.write_report_fixture(mutator=mutate, raw_bytes=raw)
        run_extra = {"FAKE_VERIFIER_REPORT_FIXTURE": str(fixture)}
        if extra:
            run_extra.update(extra)
        result = self.h.run(extra=run_extra)
        self._assert_negative(result, needle, "reporte contrato v1")
        failed = list((self.h.root / "out" / "builds").glob("*/FAILED"))
        if failed and needle == "contrato experimental v1":
            self.assertIn("reason=snapshot-verifier-report-invalid", failed[0].read_text())

    def test_report_rejects_rc0_with_malformed_or_duplicate_json(self):
        self._report_negative(raw=b"{not-json")
        self.h.close(); self.h = Harness()
        self._report_negative(
            raw=b'{"schema_version":1,"schema_version":1,"result":"pass"}\n'
        )

    def test_report_rejects_extra_or_missing_keys(self):
        cases = [
            lambda r: r.update({"extra_key": "x"}),
            lambda r: r.pop("generated_at"),
            lambda r: r["verification"].update({"extra": True}),
            lambda r: r["verification"]["verifier"].update({"extra": "x"}),
            lambda r: r["verification"]["checks"].update({"extra_check": True}),
        ]
        for mutate in cases:
            with self.subTest(mutate=mutate):
                self.h.close(); self.h = Harness()
                self._report_negative(mutate)

    def test_report_rejects_bad_scalar_fields_and_checks(self):
        cases = [
            lambda r: r.update({"schema_version": "1"}),
            lambda r: r.update({"result": "fail"}),
            lambda r: r.update({"scope": "release"}),
            lambda r: r.update({"trust_domain": "zankouria-production"}),
            lambda r: r["verification"].update({"performed": False}),
            lambda r: r["verification"]["checks"].update({"lock_schema": False}),
            lambda r: r["verification"]["checks"].update({"file_hashes": False}),
            lambda r: r["verification"]["checks"].update({"package_signatures": False}),
            lambda r: r["verification"]["checks"].update({"database_integrity": False}),
            lambda r: r.update({"release_ready": True}),
            lambda r: r.update({"blockers": ["ZK-030"]}),
            lambda r: r.update({"blockers": ["ZK-007"]}),
            lambda r: r.update({"snapshot_id": SNAPSHOT_ID.replace("a" * 64, "f" * 64)}),
            lambda r: r.update({"lock_sha256": "0" * 64}),
        ]
        for mutate in cases:
            with self.subTest(mutate=mutate):
                self.h.close(); self.h = Harness()
                self._report_negative(mutate)

    def test_report_rejects_nonfresh_and_future_generated_at(self):
        old = (
            datetime.datetime.now(datetime.timezone.utc)
            - datetime.timedelta(seconds=600)
        ).strftime("%Y-%m-%dT%H:%M:%SZ")
        self._report_negative(lambda r: r.update({"generated_at": old}))
        self.h.close(); self.h = Harness()
        future = (
            datetime.datetime.now(datetime.timezone.utc)
            + datetime.timedelta(seconds=60)
        ).strftime("%Y-%m-%dT%H:%M:%SZ")
        self._report_negative(lambda r: r.update({"generated_at": future}))
        self.h.close(); self.h = Harness()
        self._report_negative(lambda r: r.update({"generated_at": "2026-12-15 00:00:00"}))
        self.h.close(); self.h = Harness()
        recent = (
            datetime.datetime.now(datetime.timezone.utc)
            - datetime.timedelta(seconds=20)
        ).strftime("%Y-%m-%dT%H:%M:%SZ")
        self._report_negative(
            lambda r: r.update({"generated_at": recent}),
            extra={"ZANKOURIA_VERIFIER_MAX_AGE_SECONDS": "10"},
        )

    def test_report_accepts_rfc3339_fractional_generated_at(self):
        self.h.make_snapshot()
        fractional = datetime.datetime.now(datetime.timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%S.%fZ"
        )
        fixture = self.h.write_report_fixture(
            mutator=lambda r: r.update({"generated_at": fractional})
        )
        result = self.h.run(
            extra={
                "FAKE_VERIFIER_REPORT_FIXTURE": str(fixture),
                "FAKE_DOCKER_RUN_RC": "1",
            }
        )
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.h.assert_docker_started(result, "fractional generated_at")

    def test_report_rejects_bad_verifier_identity(self):
        cases = [
            lambda r: r["verification"]["verifier"].update({"name": "otro"}),
            lambda r: r["verification"]["verifier"].update({"version": ""}),
            lambda r: r["verification"]["verifier"].update({"version": "   "}),
            lambda r: r["verification"]["verifier"].update({"sha256": "0" * 64}),
            lambda r: r["verification"]["verifier"].update({"sha256": "abc"}),
        ]
        for mutate in cases:
            with self.subTest(mutate=mutate):
                self.h.close(); self.h = Harness()
                self._report_negative(mutate)

    def test_verifier_pin_fail_closed_cases(self):
        mutations = [
            ("missing", lambda p: p.unlink()),
            ("empty", lambda p: p.write_text("", encoding="utf-8")),
            ("placeholder", lambda p: p.write_text("<PENDIENTE>\n", encoding="utf-8")),
            ("mismatch", lambda p: p.write_text("0" * 64 + "\n", encoding="utf-8")),
            ("multiple", lambda p: p.write_text(("a" * 64) + "\n" + ("b" * 64) + "\n", encoding="utf-8")),
        ]
        for label, mutate in mutations:
            with self.subTest(pin=label):
                self.h.close(); self.h = Harness()
                self.h.make_snapshot()
                mutate(self.h.pin_path)
                result = self.h.run()
                self._assert_negative(result, "pin", f"pin {label}")
                self.assertEqual(self.h.verifier_text, "", "pin inválido no debe ejecutar verificador")

    # --- Inputs de build / staging ---

    def test_build_inputs_staging_exact_and_canonical(self):
        self.h.make_snapshot()
        result = self.h.run(extra={"FAKE_DOCKER_RUN_RC": "1", "ZANKOURIA_BUILD_ID": "bi-test"})
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        build_dir = self.h.root / "out" / "builds" / "bi-test-snapshot-experimental"
        manifest_path = build_dir / "build-inputs.host.json"
        self.assertTrue(manifest_path.is_file())
        self.assertFalse((build_dir / "build-inputs.json").exists())
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema_version"], 1)
        entries = {entry["path"]: entry for entry in manifest["inputs"]}
        inputs_dir = build_dir / "inputs"
        actual = sorted(
            p.relative_to(inputs_dir).as_posix()
            for p in inputs_dir.rglob("*")
            if p.is_file()
        )
        self.assertEqual(sorted(entries), actual)
        self.assertFalse(
            any("__pycache__" in path or path.endswith(".pyc") for path in entries),
            "el staging no debe incluir artefactos ignorados/__pycache__",
        )
        self.assertFalse(
            any("/.git/" in path or path.startswith(".git/") for path in entries),
            "el staging no debe incluir metadatos .git",
        )
        self.assertEqual(manifest["external_inputs"]["snapshot"]["arch_snapshot_id"], SNAPSHOT_ID)
        self.assertEqual(
            manifest["external_inputs"]["snapshot"]["lock_sha256"],
            sha256_bytes(self.h.lock.read_bytes()),
        )
        self.assertEqual(
            manifest["external_inputs"]["verifier"]["sha256"],
            sha256_bytes(self.h.verifier_path.read_bytes()),
        )
        kinds = {entry["kind"] for entry in entries.values()}
        for expected_kind in (
            "pkgbuild",
            "source_file",
            "dependencies_lock",
            "snapshot_lock",
            "pacman_conf",
            "verifier",
            "verifier_pin",
            "dev_public_key",
        ):
            self.assertIn(expected_kind, kinds)
        verify = subprocess.run(
            [
                "python3",
                str(SCRIPTS / "build-inputs.py"),
                "verify",
                "--inputs",
                str(inputs_dir),
                "--manifest",
                str(manifest_path),
                "--expected-sha256",
                sha256_bytes(manifest_path.read_bytes()),
            ],
            text=True,
            capture_output=True,
        )
        self.assertEqual(verify.returncode, 0, verify.stderr + verify.stdout)

    def test_build_inputs_tamper_during_build_fails_closed(self):
        self.h.make_snapshot()
        build_id = "bi-tamper-snapshot-experimental"
        target = self.h.root / "out" / "builds" / build_id / "inputs" / "config" / "dependencies.lock"
        result = self.h.run(
            extra={
                "ZANKOURIA_BUILD_ID": "bi-tamper",
                "FAKE_DOCKER_RUN_RC": "0",
                "FAKE_DOCKER_TOUCH_INPUT": str(target),
            }
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("inputs de build", result.stdout + result.stderr)
        failed = list((self.h.root / "out" / "builds").glob("*/FAILED"))
        self.assertTrue(failed)
        self.assertIn("reason=build-inputs-changed", failed[0].read_text())

    def test_successful_build_path_simulated_inner_finalize_and_postcheck(self):
        self.h.make_snapshot()
        result = self.h.run(extra={"FAKE_DOCKER_SIMULATE_SUCCESS": "1"})
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.h.assert_docker_started(result, "simulated successful inner")
        build_dirs = sorted((self.h.root / "out" / "builds").iterdir())
        self.assertEqual(len(build_dirs), 1)
        build_dir = build_dirs[0]
        host_manifest = build_dir / "build-inputs.host.json"
        final_manifest = build_dir / "build-inputs.json"
        self.assertTrue(host_manifest.is_file())
        self.assertTrue(final_manifest.is_file())
        self.assertNotEqual(host_manifest.read_bytes(), final_manifest.read_bytes())
        final_sha = sha256_bytes(final_manifest.read_bytes())
        host_sha = sha256_bytes(host_manifest.read_bytes())
        self.assertIn(f"{final_sha}  build-inputs.json", (build_dir / "build-inputs.sha256").read_text())
        manifest = json.loads((build_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["build_inputs_sha256"], final_sha)
        self.assertEqual(manifest["build_inputs_host_sha256"], host_sha)
        self.assertFalse(manifest["release_ready"])
        self.assertIn("ZK-030", manifest["blockers"])
        self.assertIn("ZK-007", manifest["blockers"])
        postcheck = (build_dir / "logs" / "inputs-final-postcheck.log").read_text(encoding="utf-8")
        self.assertIn("OK build-inputs verify-final", postcheck)
        packages = sorted((self.h.root / "out" / "packages").glob("*.pkg.tar.zst"))
        self.assertEqual(len(packages), 10)
        self.assertTrue((self.h.root / "out" / "packages" / "BUILD_MANIFEST.json").is_file())

    def test_successful_path_rejects_tampered_final_or_host_manifest(self):
        expected = {
            "final": ("build-inputs-final-changed", "build-inputs.json final"),
            "host": ("build-inputs-changed", "cambi"),
        }
        for tamper, (reason, needle) in expected.items():
            with self.subTest(tamper=tamper):
                self.h.close()
                self.h = Harness()
                self.h.make_snapshot()
                result = self.h.run(
                    extra={
                        "FAKE_DOCKER_SIMULATE_SUCCESS": "1",
                        "FAKE_DOCKER_TAMPER_MODE": tamper,
                    }
                )
                self.assertNotEqual(result.returncode, 0)
                combined = (result.stdout + result.stderr).lower()
                self.assertIn(needle.lower(), combined)
                failed = list((self.h.root / "out" / "builds").glob("*/FAILED"))
                self.assertTrue(failed, f"sin FAILED para tamper {tamper}")
                self.assertIn(f"reason={reason}", failed[0].read_text())

    def _real_agent3_report_fixture(self):
        fixture = ROOT / "tests" / "build-contract" / "fixtures" / "agent3-positive-report.json"
        return json.loads(fixture.read_text(encoding="utf-8"))

    def test_real_agent3_report_shape_positive_and_negative(self):
        base = self._real_agent3_report_fixture()
        self.assertEqual(base["schema_version"], 1)
        self.assertEqual(base["result"], "pass")
        self.assertEqual(base["scope"], "experimental")
        self.assertEqual(base["verification"]["verifier"]["version"], "0.2.0-prototype")

        def write_fixture(harness, mutate=None, old_seconds=None):
            harness.make_snapshot()
            report = json.loads(json.dumps(base))
            report["generated_at"] = utc_now()
            report["snapshot_id"] = SNAPSHOT_ID
            report["lock_sha256"] = sha256_bytes(harness.lock.read_bytes())
            report["verification"]["verifier"]["sha256"] = sha256_bytes(
                harness.verifier_path.read_bytes()
            )
            if old_seconds is not None:
                report["generated_at"] = (
                    datetime.datetime.now(datetime.timezone.utc)
                    - datetime.timedelta(seconds=old_seconds)
                ).strftime("%Y-%m-%dT%H:%M:%SZ")
            if mutate is not None:
                mutate(report)
            path = harness.root / "agent3-real-report.json"
            path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            return path

        fixture = write_fixture(self.h)
        result = self.h.run(
            extra={
                "FAKE_VERIFIER_REPORT_FIXTURE": str(fixture),
                "FAKE_DOCKER_RUN_RC": "1",
            }
        )
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.h.assert_docker_started(result, "reporte real Agente 3 adaptado")
        self.assertIn("SNAPSHOT_VERIFICATION_STATUS=experimental-pass", self.h.docker_text)
        self.assertIn("VERIFIER_VERSION=0.2.0-prototype", self.h.docker_text)

        negative_cases = [
            ("result_fail", lambda r: r.update({"result": "fail"}), None),
            ("checks_false", lambda r: r["verification"]["checks"].update({"package_signatures": False}), None),
            ("release_ready_true", lambda r: r.update({"release_ready": True}), None),
            ("bad_verifier_hash", lambda r: r["verification"]["verifier"].update({"sha256": "0" * 64}), None),
            ("bad_lock_hash", lambda r: r.update({"lock_sha256": "0" * 64}), None),
            ("bad_snapshot_id", lambda r: r.update({"snapshot_id": SNAPSHOT_ID.replace("a" * 64, "f" * 64)}), None),
            ("bad_blockers", lambda r: r.update({"blockers": ["ZK-030"]}), None),
            ("old_generated_at", None, 600),
        ]
        for label, mutate, old in negative_cases:
            with self.subTest(case=label):
                self.h.close()
                self.h = Harness()
                fixture = write_fixture(self.h, mutate=mutate, old_seconds=old)
                result = self.h.run(extra={"FAKE_VERIFIER_REPORT_FIXTURE": str(fixture)})
                self._assert_negative(result, "contrato experimental v1", label)

    def test_snapshot_rejects_keyring_or_tree_tamper(self):
        self.h.make_snapshot()
        key = self.h.snapshot / KEYRING_DIR / "archlinux.gpg"
        key.write_bytes(b"tampered-keyring")
        result = self.h.run()
        self._assert_negative(result, "keyring", "keyring tamper")
        self.h.close(); self.h = Harness()
        self.h.make_snapshot()
        (self.h.snapshot / "extra-unlisted.txt").write_text("extra\n", encoding="utf-8")
        result = self.h.run()
        self._assert_negative(result, "no coincide", "snapshot extra file")
        self.h.close(); self.h = Harness()
        self.h.make_snapshot()
        (self.h.snapshot / KEYRING_DIR / "archlinux-trusted").unlink()
        result = self.h.run()
        self._assert_negative(result, "keyring", "keyring missing")

    def test_trust_domain_missing_fails(self):
        self.h.make_snapshot()
        result = self.h.run(extra={"ZANKOURIA_TRUST_DOMAIN": ""})
        self._assert_negative(result, "ZANKOURIA_TRUST_DOMAIN", "dominio ausente")

    def test_snapshot_eval_block_imports_os_and_uses_original_conf_hash(self):
        inner = (SCRIPTS / "build-packages-inner.sh").read_text(encoding="utf-8")
        call_start = inner.index('if ! snapshot_eval="$(python3 - \\')
        block_start = inner.index("<<'PY'\n", call_start) + len("<<'PY'\n")
        block_end = inner.index("\nPY\n)", block_start)
        block = inner[block_start:block_end] + "\n"
        harness = Harness()
        try:
            harness.make_snapshot()
            conf = harness.conf
            self.assertNotIn("NoExtract", conf.read_text(encoding="utf-8"))
            lock_sha = sha256_bytes(harness.lock.read_bytes())
            conf_sha = sha256_bytes(conf.read_bytes())
            manifest_sha = sha256_bytes(
                (harness.snapshot / "ARCH-SNAPSHOT.json").read_bytes()
            )
            checksums_sha = sha256_bytes(
                (harness.snapshot / "checksums.sha256").read_bytes()
            )
            args = [
                str(harness.lock),
                str(harness.lock),
                str(conf),
                str(conf),
                str(harness.snapshot),
                str(harness.snapshot),
                str(harness.snapshot / "ARCH-SNAPSHOT.json"),
                str(harness.snapshot / "checksums.sha256"),
                SNAPSHOT_ID,
                "zankouria-test",
                lock_sha,
                conf_sha,
                manifest_sha,
                checksums_sha,
            ]

            def run_block():
                return subprocess.run(
                    ["python3", "-", *args],
                    input=block,
                    text=True,
                    capture_output=True,
                )

            result = run_block()
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertIn("LOCK_TRUST_DOMAIN=zankouria-test", result.stdout)
            conf.write_text(
                conf.read_text(encoding="utf-8")
                + "\nNoExtract = etc/pacman.conf etc/pacman.d/mirrorlist\n",
                encoding="utf-8",
            )
            result = run_block()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(
                "pacman.conf cambió entre la validación del host y el contenedor",
                result.stderr,
            )
        finally:
            harness.close()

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

    def test_release_modes_fail_closed_pending_zk030_zk007(self):
        for mode in ("release-candidate", "production-release", "release-production"):
            with self.subTest(mode=mode):
                self.h.close()
                self.h = Harness()
                self.h.make_snapshot(
                    domain="zankouria-production",
                    offline_available=True,
                    offline_packages=True,
                    anchor=True,
                )
                result = self.h.run(
                    mode=mode,
                    trust_domain="zankouria-production",
                    extra={"ZANKOURIA_BUILDER_IMAGE": IMAGE_DIGEST},
                )
                self._assert_negative(result, "ZK-030", f"{mode} cadena confianza")
                combined = result.stdout + result.stderr
                self.assertIn("ZK-007", combined)
                self.assertIn("release_ready=false", combined)
                self.assertEqual(self.h.verifier_text, "", "no debe invocar verificador en release modo bloqueado")

    def test_release_mode_ignores_release_ready_false_authorization(self):
        self.h.make_snapshot()
        result = self.h.run(
            mode="production-release",
            extra={"ZANKOURIA_BUILDER_IMAGE": IMAGE_DIGEST},
        )
        self._assert_negative(result, "cadena de confianza", "release no autorizado")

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
            "release-candidate|production-release",
            "SNAPSHOT_CONF_SHA256",
            "makepkg --noconfirm --verifysource",
            "runuser -u builder",
            "chmod -R a-w",
            "SNAPSHOT_KEYRING_REL_DIR",
            "archlinux-trusted",
            "chroot_makepkg_version",
            "effective-pacman-conf.txt",
            "zankouria-check-effective-pacman.py",
            "BUILD_INPUTS_HOST_SHA256",
            "verify-tree",
            "build-inputs.sha256",
            "prepare_chroot_copy",
            "remove_chroot_copy",
            "arch-nspawn \"$copydir\"",
            "--no-new-privileges=yes",
            "--bind-ro=\"$pkg_dir:/startdir\"",
            "/chrootbuild",
            "/chrootdeps",
            "install_chroot_dependencies",
            "makepkg --syncdeps --noconfirm --log --holdver",
            "builder-pacman",
            "rm -f \"$copydir/usr/bin/sudo\"",
            "BUILDER_UID=\"${ZANKOURIA_INNER_BUILDER_UID:-65532}\"",
            "BUILDER_GID=\"${ZANKOURIA_INNER_BUILDER_GID:-65532}\"",
            "builder_uid_differs_host=1",
            "builder_sudoers=none",
            "builder_sudo_binary=removed-in-chroot",
            "chroot_no_new_privileges=yes",
            "dependency_installation=preinstalled-root-before-builder",
            "install -d -o \"$build_uid\" -g \"$build_gid\" -m 755",
            "chown -R \"$BUILDER_UID:$BUILDER_GID\" \"$pkg_out\"",
            "build_makepkg_conf_sha256",
            "arch-nspawn-makepkg-nonroot-sin-flags-de-omision",
            "BUILD_OUT=\"/out\"",
            "BUILD_INPUTS_MANIFEST=\"/build-inputs.host.json\"",
            "verify_container_isolation",
            "CapEff",
            "CapBnd",
            "NoNewPrivs",
            "Seccomp",
            "Dispositivo de carácter no permitido en /dev",
            "dispositivos de bloque del host",
            "set_cgroup_rw",
            "cgroup2-rw-private",
            "PACMAN_AUTH=(/bin/false)",
            "binario de elevación en chroot",
            "/usr/bin/doas",
            "/usr/bin/systemd-run",
            "runuser -u builder -- env -i",
            "container_isolation_profile=cap-drop-all-explicit-caps-default-seccomp-no-new-privileges",
            "command -v python3",
            "no incluye python3",
            "MAKEPKG_HELP_OUTPUT",
            "grep -F -- '--verifysource'",
            "\"$PACMAN_CONF_SRC\" \"$INPUTS_DIR/config/pacman.conf\"",
            "effective_pacman_conf_sha256=$PACMAN_CONF_EFFECTIVE_SHA",
            "No se pudo fijar NoExtract",
            "sanitize_chroot_elevation",
            "finalize_build_output_permissions",
            "$BUILD_OUT/manifest.json",
            "$BUILD_OUT/build-inputs.json",
            "$BUILD_OUT/arch-build-reference.json",
        ):
            self.assertIn(needle, inner, needle)
        self.assertGreaterEqual(inner.count('sanitize_chroot_elevation "$copydir"'), 2)
        self.assertNotIn('chown -R "$HOST_UID:$HOST_GID" "$BUILD_OUT"', inner)
        self.assertNotIn('chmod -R go-w "$BUILD_OUT"', inner)
        prepare_idx = inner.index('prepare_chroot_copy "$copydir"')
        deps_idx = inner.index('install_chroot_dependencies "$copydir" "$pkg_dir" "$name"')
        sanitize_after_deps = inner.index('sanitize_chroot_elevation "$copydir"', deps_idx)
        build_idx = inner.index('arch-nspawn "$copydir" --no-new-privileges=yes', deps_idx)
        self.assertLess(prepare_idx, deps_idx)
        self.assertLess(deps_idx, sanitize_after_deps)
        self.assertLess(sanitize_after_deps, build_idx)
        self.assertNotIn("makepkg --help 2>/dev/null | grep -q", inner)
        self.assertNotIn("bash -c 'source ./PKGBUILD", inner)
        self.assertNotIn("NOPASSWD", inner)
        # The old inconsistent mode names must not remain accepted.
        self.assertNotIn("snapshot-lock-shape-validated", inner)
        self.assertNotIn("experimental-rolling", inner)
        self.assertNotIn("not-verified-by-a", inner)
        # No se usa makechrootpkg (hardcodea --skipinteg) ni flags inseguros.
        self.assertNotIn("makechrootpkg", inner)
        for script_name in ("build-packages.sh", "build-packages-inner.sh"):
            script_text = (SCRIPTS / script_name).read_text(encoding="utf-8")
            for forbidden in ("--skipinteg", "--skippgpcheck", "--skipchecksums"):
                self.assertNotIn(forbidden, script_text, f"{forbidden} en {script_name}")
        host = (SCRIPTS / "build-packages.sh").read_text(encoding="utf-8")
        self.assertIn("-v \"$BUILD_PATH:/out\"", host)
        self.assertNotIn("-v \"$OUT:/out\"", host)
        self.assertIn("build-inputs.host.json", host)
        self.assertIn("verify-final", host)
        self.assertNotIn(" --privileged", host)
        self.assertIn("git -C \"$PKGS\" archive --format=tar HEAD", host)
        self.assertIn("https://github.com/Zankouria-Linux/zankouria-packages.git", (SCRIPTS / "fetch-dependencies.sh").read_text(encoding="utf-8"))
        result = subprocess.run(["bash", "-n", str(SCRIPTS / "build-packages-inner.sh")], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


@unittest.skipUnless((DEPS_PKGS / ".git").exists() and (DEPS_BRANDING / ".git").exists(), "deps no descargadas; ejecuta make deps")
class BuilderImageOperationalLockTests(unittest.TestCase):
    def setUp(self):
        self.h = Harness()

    def tearDown(self):
        self.h.close()

    def _negative(self, result, needle, msg=""):
        self.assertNotEqual(result.returncode, 0, msg)
        combined = result.stdout + result.stderr
        self.assertIn(needle.lower(), combined.lower(), f"{msg}\n{combined}")
        self.h.assert_docker_not_started(result, msg)

    def test_locked_builder_image_positive_uses_immutable_id_and_records_lock(self):
        self.h.make_snapshot()
        lock = json.loads(
            (self.h.root / "builder-image" / "builder-image.lock.json").read_text(encoding="utf-8")
        )
        image_id = lock["build_result"]["image_id"]
        tag = lock["image"]["tag"]
        result = self.h.run(
            extra={"FAKE_DOCKER_RUN_RC": "1", "ZANKOURIA_BUILD_ID": "bi-locked"}
        )
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.h.assert_docker_started(result, "imagen builder fijada")
        text = self.h.docker_text
        self.assertIn(f"ARGV: image inspect {tag}", text)
        inner_lines = [
            line
            for line in text.splitlines()
            if line.startswith("ARGV: run ") and "zankouria-build-packages-inner.sh" in line
        ]
        self.assertEqual(len(inner_lines), 1, text)
        self.assertIn(image_id, inner_lines[0])
        self.assertNotIn("archlinux:latest", inner_lines[0])
        build_dir = self.h.root / "out" / "builds" / "bi-locked-snapshot-experimental"
        verify_log = (build_dir / "logs" / "builder-image-verification.log").read_text(encoding="utf-8")
        self.assertIn('"mode": "locked-local-image"', verify_log)
        self.assertIn(image_id, verify_log)
        manifest = json.loads((build_dir / "build-inputs.host.json").read_text(encoding="utf-8"))
        builder_image = manifest["external_inputs"]["builder_image"]
        self.assertEqual(builder_image["ref"], tag)
        self.assertEqual(builder_image["digest"], image_id)
        preamble = (build_dir / "logs" / "orchestrator-preamble.log").read_text(encoding="utf-8")
        self.assertIn(f"builder_image_ref={tag} image_id={image_id}", preamble)

    def test_locked_builder_image_missing_rejected_without_fallback(self):
        self.h.make_snapshot()
        result = self.h.run(extra={"FAKE_DOCKER_IMAGE_FAIL": "1"})
        self._negative(result, "no está presente localmente", "imagen fijada ausente")
        self.assertNotIn("--network host", self.h.docker_text)

    def test_locked_builder_image_missing_oci_archive_rejected(self):
        self.h.make_snapshot()
        missing = self.h.root / "missing-oci-archive.tar"
        result = self.h.run(extra={"ZANKOURIA_BUILDER_OCI_ARCHIVE": str(missing)})
        self._negative(result, "OCI inexistente", "archivo OCI ausente")

    def test_locked_builder_image_wrong_digest_rejected(self):
        self.h.make_snapshot()
        variant = self.h.write_inspect_variant(
            "inspect-wrong-id.json",
            lambda data: data.update({"Id": "sha256:" + "0" * 64}),
        )
        result = self.h.run(extra={"FAKE_DOCKER_INSPECT_JSON": str(variant)})
        self._negative(result, "ID/digest", "digest de imagen incorrecto")

    def test_locked_builder_image_wrong_platform_or_arch_rejected(self):
        for field, value in (("Architecture", "arm64"), ("Os", "windows")):
            with self.subTest(field=field):
                self.h.close()
                self.h = Harness()
                self.h.make_snapshot()
                variant = self.h.write_inspect_variant(
                    f"inspect-wrong-{field.lower()}.json",
                    lambda data, field=field, value=value: data.update({field: value}),
                )
                result = self.h.run(extra={"FAKE_DOCKER_INSPECT_JSON": str(variant)})
                self._negative(result, "plataforma/arquitectura", field)

    def test_locked_builder_image_tampered_lock_rejected(self):
        cases = [
            ("core", lambda lock: lock["toolchain"]["python"].update({"version": "3.13.9-1"}), "definition"),
            (
                "artifact",
                lambda lock: lock["build_result"]["definition_artifacts"].update(
                    {"build_image_sh_sha256": "0" * 64}
                ),
                "lock alterado",
            ),
            (
                "image_id",
                lambda lock: lock["build_result"].update({"image_id": "sha256:" + "1" * 64}),
                "lock alterado",
            ),
        ]
        for case, mutate, needle in cases:
            with self.subTest(case=case):
                self.h.close()
                self.h = Harness()
                self.h.make_snapshot()
                lock_path = self.h.root / "builder-image" / "builder-image.lock.json"
                lock = json.loads(lock_path.read_text(encoding="utf-8"))
                mutate(lock)
                lock_path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
                result = self.h.run()
                self._negative(result, needle, f"lock alterado {case}")

    def test_locked_builder_image_wrong_python_version_rejected(self):
        self.h.make_snapshot()
        variant = self.h.write_probe_variant(
            "probe-wrong-python.json",
            lambda data: data.update({"python_version": "Python 3.13.9"}),
        )
        result = self.h.run(extra={"FAKE_DOCKER_PROBE_JSON": str(variant)})
        self._negative(result, "python3 --version", "python distinto")

    def test_locked_builder_image_altered_toolchain_rejected(self):
        cases = [
            ("devtools", lambda data: data["packages"].update({"devtools": "1:1.5.4-1"}), "devtools"),
            ("makepkg", lambda data: data.update({"makepkg_version": "makepkg (pacman) 7.0.0"}), "makepkg --version"),
            ("package_set", lambda data: data["packages"].update({"attacker-tool": "1-1"}), "conjunto de paquetes"),
            ("hash", lambda data: data["hashes"].update({"pacman_conf": "0" * 64}), "hash en imagen"),
        ]
        for name, mutate, needle in cases:
            with self.subTest(case=name):
                self.h.close()
                self.h = Harness()
                self.h.make_snapshot()
                variant = self.h.write_probe_variant(f"probe-{name}.json", mutate)
                result = self.h.run(extra={"FAKE_DOCKER_PROBE_JSON": str(variant)})
                self._negative(result, needle, name)

    def test_snapshot_mode_rejects_override_and_does_not_fallback_to_rolling(self):
        self.h.make_snapshot()
        result = self.h.run(extra={"ZANKOURIA_BUILDER_IMAGE": "archlinux:latest"})
        self._negative(result, "no se permite sustituirla", "override archlinux:latest")
        self.assertNotIn("--network host", self.h.docker_text)
        with self.subTest("missing image does not auto-select rolling"):
            self.h.close()
            self.h = Harness()
            self.h.make_snapshot()
            result = self.h.run(extra={"FAKE_DOCKER_IMAGE_FAIL": "1"})
            self._negative(result, "no está presente localmente", "sin fallback rolling")
            self.assertNotIn("--network host", self.h.docker_text)
            self.assertNotIn("NON-REPRODUCIBLE/experimental", result.stdout + result.stderr)

    def test_rolling_explicit_uses_locked_image_and_remains_nonrelease(self):
        result = self.h.run(
            use_snapshot=False,
            extra={
                "ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL": "1",
                "FAKE_DOCKER_RUN_RC": "1",
                "ZANKOURIA_BUILD_ID": "bi-rolling-explicit",
            },
        )
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
        self.h.assert_docker_started(result, "rolling explícito")
        lock = self.h.builder_lock
        image_id = lock["build_result"]["image_id"]
        tag = lock["image"]["tag"]
        inner_lines = [
            line
            for line in self.h.docker_text.splitlines()
            if line.startswith("ARGV: run ") and "zankouria-build-packages-inner.sh" in line
        ]
        self.assertEqual(len(inner_lines), 1)
        self.assertIn(image_id, inner_lines[0])
        self.assertNotIn("archlinux:latest", inner_lines[0])
        build_dir = self.h.root / "out" / "builds" / "bi-rolling-explicit-NON-REPRODUCIBLE-experimental-rolling"
        verify_log = (build_dir / "logs" / "builder-image-verification.log").read_text(encoding="utf-8")
        self.assertIn('"mode": "locked-local-image"', verify_log)
        self.assertIn(image_id, verify_log)
        manifest = json.loads((build_dir / "build-inputs.host.json").read_text(encoding="utf-8"))
        builder_image = manifest["external_inputs"]["builder_image"]
        self.assertEqual(builder_image["ref"], tag)
        self.assertEqual(builder_image["digest"], image_id)
        preamble = (build_dir / "logs" / "orchestrator-preamble.log").read_text(encoding="utf-8")
        self.assertIn("NON-REPRODUCIBLE/experimental", preamble)

    def test_rolling_mode_rejects_unlocked_override_and_missing_locked_image(self):
        result = self.h.run(
            use_snapshot=False,
            extra={
                "ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL": "1",
                "ZANKOURIA_BUILDER_IMAGE": "archlinux:latest",
            },
        )
        self._negative(result, "no se permite sustituirla", "override rolling archlinux:latest")
        with self.subTest("missing locked image does not fall back"):
            self.h.close()
            self.h = Harness()
            result = self.h.run(
                use_snapshot=False,
                extra={
                    "ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL": "1",
                    "FAKE_DOCKER_IMAGE_FAIL": "1",
                },
            )
            self._negative(result, "no está presente localmente", "rolling sin imagen fijada")
            self.assertNotIn("NON-REPRODUCIBLE/experimental", result.stdout + result.stderr)


class BuilderImageOciArchiveTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="zkoci-", dir=TMP_BASE)
        self.root = Path(self._tmp.name)
        self.builder = self.root / "builder-image"
        shutil.copytree(
            ROOT / "builder-image",
            self.builder,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        self.lock_path = self.builder / "builder-image.lock.json"
        self.lock = json.loads(self.lock_path.read_text(encoding="utf-8"))
        self.archive = self.root / "synthetic-oci.tar"
        self._write_synthetic_oci()

    def tearDown(self):
        self._tmp.cleanup()

    def _write_synthetic_oci(self, *, arch="amd64", tamper_layer=False):
        import io
        import tarfile

        lock = self.lock
        definition = lock["definition"]["definition_sha256"]
        layer = b"synthetic layer bytes\n" if not tamper_layer else b"synthetic layer bytez\n"
        layer_hex = sha256_bytes(layer)
        config = {
            "architecture": arch,
            "os": "linux",
            "created": lock["build_result"]["created"],
            "config": {
                "User": "root",
                "Labels": {
                    "org.zankouria.builder-image.name": lock["image"]["name"],
                    "org.zankouria.builder-image.version": lock["image"]["version"],
                    "org.zankouria.builder-image.experimental": "true",
                    "org.zankouria.builder-image.release-ready": "false",
                    "org.zankouria.builder-image.base-digest": lock["base_image"]["digest"],
                    "org.zankouria.builder-image.snapshot-id": lock["snapshot"]["arch_snapshot_id"],
                    "org.zankouria.builder-image.definition-sha256": definition,
                },
                "Env": [
                    f"LANG={lock['environment']['LANG']}",
                    f"LC_ALL={lock['environment']['LC_ALL']}",
                    f"TZ={lock['environment']['TZ']}",
                    f"SOURCE_DATE_EPOCH={lock['environment']['SOURCE_DATE_EPOCH']}",
                    f"HOME={lock['environment']['HOME']}",
                ],
            },
            "rootfs": {"type": "layers", "diff_ids": ["sha256:" + layer_hex]},
        }
        config_raw = json.dumps(config, sort_keys=True, separators=(",", ":")).encode("utf-8")
        config_hex = sha256_bytes(config_raw)
        manifest = {
            "schemaVersion": 2,
            "mediaType": "application/vnd.oci.image.manifest.v1+json",
            "config": {
                "mediaType": "application/vnd.oci.image.config.v1+json",
                "digest": "sha256:" + config_hex,
                "size": len(config_raw),
            },
            "layers": [
                {
                    "mediaType": "application/vnd.oci.image.layer.v1.tar",
                    "digest": "sha256:" + layer_hex,
                    "size": len(layer),
                }
            ],
        }
        manifest_raw = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
        manifest_hex = sha256_bytes(manifest_raw)
        annotations = {
            "io.containerd.image.name": "docker.io/library/zankouria-builder:2026-12-16-v1",
            "org.opencontainers.image.ref.name": "2026-12-16-v1",
        }
        index = {
            "schemaVersion": 2,
            "mediaType": "application/vnd.oci.image.index.v1+json",
            "manifests": [
                {
                    "mediaType": "application/vnd.oci.image.manifest.v1+json",
                    "digest": "sha256:" + manifest_hex,
                    "size": len(manifest_raw),
                    "annotations": annotations,
                }
            ],
        }
        docker_manifest = [
            {
                "Config": "blobs/sha256/" + config_hex,
                "RepoTags": [lock["image"]["tag"]],
                "Layers": ["blobs/sha256/" + layer_hex],
            }
        ]
        files = {
            "oci-layout": b'{"imageLayoutVersion":"1.0.0"}',
            "index.json": json.dumps(index, sort_keys=True, separators=(",", ":")).encode("utf-8"),
            "manifest.json": json.dumps(docker_manifest, sort_keys=True, separators=(",", ":")).encode("utf-8"),
            "blobs/sha256/" + manifest_hex: manifest_raw,
            "blobs/sha256/" + config_hex: config_raw,
            "blobs/sha256/" + layer_hex: layer,
        }
        with tarfile.open(self.archive, "w") as tar:
            for name, data in sorted(files.items()):
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        archive_bytes = self.archive.read_bytes()
        br = lock["build_result"]
        br["image_id"] = "sha256:" + config_hex
        br["layers"] = ["sha256:" + layer_hex]
        br["size_bytes"] = 123
        oci = br["oci_export"]
        oci.update(
            {
                "sha256": sha256_bytes(archive_bytes),
                "size_bytes": len(archive_bytes),
                "manifest_digest": "sha256:" + manifest_hex,
                "manifest_size": len(manifest_raw),
                "index_annotations": annotations,
                "config_digest": "sha256:" + config_hex,
                "config_size": len(config_raw),
                "layer_descriptors": [
                    {
                        "media_type": "application/vnd.oci.image.layer.v1.tar",
                        "digest": "sha256:" + layer_hex,
                        "size_bytes": len(layer),
                    }
                ],
                "docker_archive_manifest": {
                    "config_path": "blobs/sha256/" + config_hex,
                    "repo_tags": [lock["image"]["tag"]],
                    "layer_paths": ["blobs/sha256/" + layer_hex],
                },
            }
        )
        self.lock_path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")

    def _run(self, *args):
        return subprocess.run(
            ["python3", str(self.builder / "verify-image.py"), *args],
            text=True,
            capture_output=True,
        )

    def test_valid_synthetic_oci_archive_passes(self):
        result = self._run("--oci-archive", str(self.archive))
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        summary = json.loads(result.stdout)
        self.assertTrue(summary["oci_archive"]["ok"])
        self.assertEqual(summary["oci_archive"]["platform"], "linux/amd64")
        self.assertEqual(summary["oci_archive"]["sha256"], self.lock["build_result"]["oci_export"]["sha256"])

    def test_missing_and_tampered_oci_archive_rejected(self):
        missing = self._run("--oci-archive", str(self.root / "no-existe.tar"))
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("OCI inexistente", missing.stderr)
        self.archive.write_bytes(self.archive.read_bytes() + b"x")
        tampered = self._run("--oci-archive", str(self.archive))
        self.assertNotEqual(tampered.returncode, 0)
        self.assertIn("OCI no coincide", tampered.stderr)

    def test_wrong_oci_platform_rejected(self):
        self._write_synthetic_oci(arch="arm64")
        result = self._run("--oci-archive", str(self.archive))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("plataforma", result.stderr)


class BuildInputsHelperTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="zkbi-", dir=TMP_BASE)
        self.root = Path(self._tmp.name)
        self.inputs = self.root / "inputs"
        (self.inputs / "sources" / "zankouria-packages" / "pkg").mkdir(parents=True)
        (self.inputs / "config").mkdir(parents=True)
        (self.inputs / "sources" / "zankouria-packages" / "pkg" / "PKGBUILD").write_text("pkgname=x\n", encoding="utf-8")
        (self.inputs / "sources" / "zankouria-packages" / "pkg" / "foo.tar.gz").write_bytes(b"tarball")
        (self.inputs / "sources" / "zankouria-packages" / "pkg" / "fix.patch").write_text("---\n", encoding="utf-8")
        (self.inputs / "config" / "dependencies.lock").write_text("A=1\n", encoding="utf-8")
        snapshot_configs = {
            "config/arch-snapshot.lock": "{}\n",
            "config/pacman.conf": "[options]\n",
            "config/verify-arch-snapshot.sha256": "a" * 64 + "\n",
            "verifier/verify-arch-snapshot": "#!/usr/bin/env bash\nexit 0\n",
        }
        for rel, data in snapshot_configs.items():
            path = self.inputs / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data, encoding="utf-8")
        self.manifest = self.root / "build-inputs.json"
        self.env = os.environ.copy()
        self.env.update(
            {
                "ZK_BI_MODE": "snapshot-experimental",
                "ZK_BI_DEPS_LOCK_SHA": "a" * 64,
                "ZK_BI_PACKAGES_COMMIT": "b" * 40,
                "ZK_BI_BRANDING_COMMIT": "c" * 40,
                "ZK_BI_BUILDER_IMAGE_REF": "archlinux:latest",
                "ZK_BI_BUILDER_IMAGE_DIGEST": "",
                "ZK_BI_BUILDER_SCRIPTS": json.dumps(
                    {"scripts/build-inputs.py": "d" * 64}, separators=(",", ":")
                ),
                "ZK_BI_SNAPSHOT_ID": SNAPSHOT_ID,
                "ZK_BI_SNAPSHOT_LOCK_SHA256": "e" * 64,
                "ZK_BI_SNAPSHOT_MANIFEST_SHA256": "f" * 64,
                "ZK_BI_SNAPSHOT_CHECKSUMS_SHA256": "1" * 64,
                "ZK_BI_SNAPSHOT_PACMAN_CONF_SHA256": "2" * 64,
                "ZK_BI_SNAPSHOT_KEYRING_VERSION": "20261204-1",
                "ZK_BI_SNAPSHOT_KEYRING_DIRECTORY": KEYRING_DIR,
                "ZK_BI_SNAPSHOT_KEYRING_GPG_SHA256": "3" * 64,
                "ZK_BI_SNAPSHOT_KEYRING_TRUSTED_SHA256": "4" * 64,
                "ZK_BI_SNAPSHOT_KEYRING_REVOKED_SHA256": "5" * 64,
                "ZK_BI_VERIFIER_SHA256": "6" * 64,
                "ZK_BI_VERIFIER_PIN_VALUE": "6" * 64,
                "ZK_BI_VERIFIER_PIN_FILE_SHA256": "7" * 64,
            }
        )
        result = subprocess.run(
            [
                "python3",
                str(SCRIPTS / "build-inputs.py"),
                "create",
                "--inputs",
                str(self.inputs),
                "--output",
                str(self.manifest),
            ],
            env=self.env,
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.host_sha = sha256_bytes(self.manifest.read_bytes())

    def tearDown(self):
        self._tmp.cleanup()

    def _verify(self, inputs=None):
        return subprocess.run(
            [
                "python3",
                str(SCRIPTS / "build-inputs.py"),
                "verify",
                "--inputs",
                str(inputs or self.inputs),
                "--manifest",
                str(self.manifest),
                "--expected-sha256",
                self.host_sha,
            ],
            text=True,
            capture_output=True,
        )

    def test_missing_extra_altered_and_symlink_inputs_rejected(self):
        manifest = json.loads(self.manifest.read_text(encoding="utf-8"))
        kinds = {entry["kind"] for entry in manifest["inputs"]}
        self.assertIn("pkgbuild", kinds)
        self.assertIn("source_archive", kinds)
        self.assertIn("patch", kinds)
        self.assertEqual(self._verify().returncode, 0)
        target = self.inputs / "sources" / "zankouria-packages" / "pkg" / "foo.tar.gz"
        original = target.read_bytes()
        target.unlink()
        result = self._verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("input faltante", result.stderr)
        target.write_bytes(original)
        extra = self.inputs / "sources" / "zankouria-packages" / "pkg" / "extra.txt"
        extra.write_text("extra", encoding="utf-8")
        result = self._verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("input extra", result.stderr)
        extra.unlink()
        target.write_bytes(b"altered")
        result = self._verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("input alterado", result.stderr)
        target.write_bytes(original)
        symlink = self.inputs / "sources" / "zankouria-packages" / "pkg" / "link"
        symlink.symlink_to("PKGBUILD")
        result = self._verify()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("enlace simbólico", result.stderr)

    def test_verify_tree_staging_and_manifest_hash(self):
        tree = self.root / "staged-tree"
        shutil.copytree(self.inputs / "sources" / "zankouria-packages" / "pkg", tree)
        base = [
            "python3",
            str(SCRIPTS / "build-inputs.py"),
            "verify-tree",
            "--manifest",
            str(self.manifest),
            "--prefix",
            "sources/zankouria-packages/pkg",
            "--dir",
            str(tree),
        ]
        result = subprocess.run(base, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        (tree / "fix.patch").write_text("changed\n", encoding="utf-8")
        result = subprocess.run(base, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("input alterado", result.stderr)
        bad_sha = subprocess.run(
            [
                "python3",
                str(SCRIPTS / "build-inputs.py"),
                "verify",
                "--inputs",
                str(self.inputs),
                "--manifest",
                str(self.manifest),
                "--expected-sha256",
                "0" * 64,
            ],
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(bad_sha.returncode, 0)
        self.assertIn("alterado", bad_sha.stderr)

    def test_finalize_is_stable_and_non_circular(self):
        container = self.root / "container.json"
        container.write_text(
            json.dumps(
                {
                    "toolchain": {"makepkg_version": "makepkg (pacman) 7.1.0"},
                    "makepkg_conf_sha256": "9" * 64,
                },
                sort_keys=True,
                separators=(",", ":"),
            ),
            encoding="utf-8",
        )
        output = self.root / "final-build-inputs.json"
        result = subprocess.run(
            [
                "python3",
                str(SCRIPTS / "build-inputs.py"),
                "finalize",
                "--manifest",
                str(self.manifest),
                "--container-json",
                str(container),
                "--output",
                str(output),
                "--expected-host-sha256",
                self.host_sha,
            ],
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        digest = result.stdout.strip()
        self.assertEqual(digest, sha256_bytes(output.read_bytes()))
        final = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(final["inputs"], json.loads(self.manifest.read_text())["inputs"])
        self.assertEqual(final["container_inputs"]["makepkg_conf_sha256"], "9" * 64)
        verify_final = [
            "python3",
            str(SCRIPTS / "build-inputs.py"),
            "verify-final",
            "--host-manifest",
            str(self.manifest),
            "--final-manifest",
            str(output),
            "--expected-host-sha256",
            self.host_sha,
            "--expected-final-sha256",
            digest,
        ]
        ok = subprocess.run(verify_final, text=True, capture_output=True)
        self.assertEqual(ok.returncode, 0, ok.stderr + ok.stdout)
        self.assertIn("OK build-inputs verify-final", ok.stdout)
        original_final = output.read_bytes()
        output.write_bytes(original_final + b" ")
        bad_final = subprocess.run(verify_final, text=True, capture_output=True)
        self.assertNotEqual(bad_final.returncode, 0)
        output.write_bytes(original_final)
        original_host = self.manifest.read_bytes()
        self.manifest.write_bytes(original_host + b" ")
        bad_host = subprocess.run(verify_final, text=True, capture_output=True)
        self.assertNotEqual(bad_host.returncode, 0)
        self.manifest.write_bytes(original_host)
        # finalize no puede sobrescribir el manifiesto host verificado
        no_overwrite = subprocess.run(
            [
                "python3",
                str(SCRIPTS / "build-inputs.py"),
                "finalize",
                "--manifest",
                str(self.manifest),
                "--container-json",
                str(container),
                "--output",
                str(self.manifest),
                "--expected-host-sha256",
                self.host_sha,
            ],
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(no_overwrite.returncode, 0)
        self.assertIn("sobrescribir", no_overwrite.stderr)

    def test_unknown_input_path_and_kind_rejected(self):
        extra = self.inputs / "evil.txt"
        extra.write_text("evil\n", encoding="utf-8")
        out = self.root / "evil.json"
        result = subprocess.run(
            [
                "python3",
                str(SCRIPTS / "build-inputs.py"),
                "create",
                "--inputs",
                str(self.inputs),
                "--output",
                str(out),
            ],
            env=self.env,
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("input no declarado", result.stderr)
        extra.unlink()
        manifest = json.loads(self.manifest.read_text(encoding="utf-8"))
        for entry in manifest["inputs"]:
            if entry["path"].endswith("/PKGBUILD"):
                entry["kind"] = "source_file"
        tampered = self.root / "tampered-manifest.json"
        tampered.write_text(
            json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
            encoding="utf-8",
        )
        digest = sha256_bytes(tampered.read_bytes())
        result = subprocess.run(
            [
                "python3",
                str(SCRIPTS / "build-inputs.py"),
                "verify",
                "--inputs",
                str(self.inputs),
                "--manifest",
                str(tampered),
                "--expected-sha256",
                digest,
            ],
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("kind", result.stderr)

    def test_snapshot_and_rolling_input_sets_enforced(self):
        missing_tree = self.root / "missing-snapshot-inputs"
        shutil.copytree(self.inputs, missing_tree)
        (missing_tree / "config" / "pacman.conf").unlink()
        out = self.root / "missing.json"
        result = subprocess.run(
            [
                "python3",
                str(SCRIPTS / "build-inputs.py"),
                "create",
                "--inputs",
                str(missing_tree),
                "--output",
                str(out),
            ],
            env=self.env,
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("faltan inputs de snapshot", result.stderr)

        rolling_env = {
            key: value
            for key, value in self.env.items()
            if not key.startswith("ZK_BI_SNAPSHOT") and not key.startswith("ZK_BI_VERIFIER")
        }
        rolling_env["ZK_BI_MODE"] = "rolling-experimental"
        result = subprocess.run(
            [
                "python3",
                str(SCRIPTS / "build-inputs.py"),
                "create",
                "--inputs",
                str(self.inputs),
                "--output",
                str(out),
            ],
            env=rolling_env,
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no admite inputs de snapshot", result.stderr)


class EffectivePacmanCheckerTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="zkpc-", dir=TMP_BASE)
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    @staticmethod
    def source_conf(*, include_zankouria=False, gpgdir="/etc/pacman.d/gnupg", repo_server=None):
        lines = [
            "[options]",
            "Architecture = x86_64",
            "SigLevel = Required DatabaseOptional",
            "LocalFileSigLevel = Required",
            "RemoteFileSigLevel = Required",
            f"GPGDir = {gpgdir}",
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
            lines.extend(
                [
                    "[zankouria]",
                    "SigLevel = Required DatabaseRequired",
                    "Server = file:///arch-snapshot/repos/$repo/os/$arch",
                    "",
                ]
            )
        if repo_server:
            lines = [line.replace("Server = file:///arch-snapshot/repos/$repo/os/$arch", repo_server) for line in lines]
        return "\n".join(lines)

    @staticmethod
    def effective_output(
        *,
        options_sig=("PackageRequired", "PackageTrustedOnly", "DatabaseOptional", "DatabaseTrustedOnly"),
        local_sig=("PackageRequired", "PackageTrustedOnly"),
        remote_sig=("PackageRequired", "PackageTrustedOnly"),
        gpgdir="/etc/pacman.d/gnupg",
        cachedirs=("/var/cache/pacman/pkg",),
        core_sig=("PackageRequired", "PackageTrustedOnly", "DatabaseOptional", "DatabaseTrustedOnly"),
        zankouria_sig=None,
        core_server="file:///arch-snapshot/repos/core/os/x86_64",
        extra_server="file:///arch-snapshot/repos/extra/os/x86_64",
        extra_repo=True,
        include_zankouria=False,
    ):
        lines = [
            "[options]",
            "RootDir = /",
            "DBPath = /var/lib/pacman",
            "HookDir = /etc/pacman.d/hooks",
            f"GPGDir = {gpgdir}",
            "LogFile = /var/log/pacman.log",
            "HoldPkg = pacman",
            "Architecture = x86_64",
            "CheckSpace",
        ]
        for token in options_sig:
            lines.append(f"SigLevel = {token}")
        for token in local_sig:
            lines.append(f"LocalFileSigLevel = {token}")
        for token in remote_sig:
            lines.append(f"RemoteFileSigLevel = {token}")
        for cache in cachedirs:
            lines.append(f"CacheDir = {cache}")
        lines.extend(["[core]", "Usage = All"])
        for token in core_sig:
            lines.append(f"SigLevel = {token}")
        lines.append(f"Server = {core_server}")
        if extra_repo:
            lines.extend(
                [
                    "[extra]",
                    "Usage = All",
                    "SigLevel = PackageRequired",
                    "SigLevel = PackageTrustedOnly",
                    "SigLevel = DatabaseOptional",
                    "SigLevel = DatabaseTrustedOnly",
                    f"Server = {extra_server}",
                ]
            )
        if include_zankouria:
            sig = zankouria_sig or (
                "PackageRequired",
                "PackageTrustedOnly",
                "DatabaseRequired",
                "DatabaseTrustedOnly",
            )
            lines.extend(["[zankouria]", "Usage = All"])
            for token in sig:
                lines.append(f"SigLevel = {token}")
            lines.append("Server = file:///arch-snapshot/repos/zankouria/os/x86_64")
        return "\n".join(lines) + "\n"

    def _run(self, effective_text, source_text=None, mode="snapshot-experimental"):
        eff = self.root / "effective.txt"
        eff.write_text(effective_text, encoding="utf-8")
        args = [
            "python3",
            str(SCRIPTS / "check-effective-pacman.py"),
            "--mode",
            mode,
            "--input",
            str(eff),
        ]
        if source_text is not None:
            src = self.root / "source.conf"
            src.write_text(source_text, encoding="utf-8")
            args += ["--source-conf", str(src)]
        return subprocess.run(args, text=True, capture_output=True)

    def test_valid_snapshot_and_rolling_outputs(self):
        result = self._run(self.effective_output(), self.source_conf())
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        result = self._run(
            self.effective_output(
                cachedirs=(
                    "/var/cache/pacman/pkg",
                    "/arch-snapshot/repos",
                    "/arch-snapshot/repos/core",
                    "/arch-snapshot/repos/extra",
                ),
                include_zankouria=True,
            ),
            self.source_conf(include_zankouria=True),
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        result = self._run(
            self.effective_output(
                cachedirs=("/var/cache/pacman/pkg", "/arch-snapshot/repos/")
            ),
            self.source_conf(),
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        rolling_source = self.source_conf().replace(
            "Server = file:///arch-snapshot/repos/$repo/os/$arch",
            "Include = /etc/pacman.d/mirrorlist",
        )
        result = self._run(
            self.effective_output(
                core_server="https://geo.mirror.pkgbuild.com/core/os/x86_64",
                extra_server="https://geo.mirror.pkgbuild.com/extra/os/x86_64",
            ),
            rolling_source,
            mode="rolling-experimental",
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def test_negative_effective_policy_cases(self):
        cases = [
            (
                self.effective_output(
                    options_sig=("PackageRequired", "PackageTrustedOnly", "DatabaseOptional", "DatabaseTrustedOnly"),
                    core_sig=("PackageOptional", "PackageTrustedOnly", "DatabaseOptional", "DatabaseTrustedOnly"),
                ),
                "Debilitado",
            ),
            (
                self.effective_output(
                    include_zankouria=True,
                    zankouria_sig=("PackageRequired", "PackageTrustedOnly", "DatabaseOptional", "DatabaseTrustedOnly"),
                ),
                "DatabaseRequired",
            ),
            (
                self.effective_output(core_server="https://geo.mirror.pkgbuild.com/core/os/x86_64"),
                "Server no autorizado",
            ),
            (
                self.effective_output(gpgdir="/home/carlos/gnupg"),
                "host no aislada",
            ),
            (
                self.effective_output(cachedirs=("/var/cache/pacman/pkg", "/tmp/evil-cache")),
                "CacheDir adicional",
            ),
            (
                self.effective_output(cachedirs=("/var/cache/pacman/pkg", "/arch-snapshot")),
                "CacheDir adicional",
            ),
            (
                self.effective_output(
                    cachedirs=("/var/cache/pacman/pkg", "/arch-snapshot/repos/../escape")
                ),
                "CacheDir adicional",
            ),
            (
                self.effective_output(extra_repo=False),
                "falta repositorio requerido [extra]",
            ),
            (
                self.effective_output(local_sig=("PackageOptional", "PackageTrustedOnly")),
                "LocalFileSigLevel",
            ),
        ]
        for text, needle in cases:
            with self.subTest(needle=needle):
                result = self._run(text, self.source_conf(include_zankouria="zankouria" in text))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(needle.lower(), (result.stderr + result.stdout).lower())

    def test_source_mismatch_and_include_rejected(self):
        source = self.source_conf(gpgdir="/etc/pacman.d/gnupg")
        result = self._run(self.effective_output(gpgdir="/var/lib/other-gnupg"), source)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no coincide con la fuente", result.stderr)
        bad_source = self.source_conf().replace(
            "Server = file:///arch-snapshot/repos/$repo/os/$arch",
            "Include = /etc/pacman.d/mirrorlist",
            1,
        )
        result = self._run(self.effective_output(), bad_source)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Include", result.stderr)


class BuilderShellRegressionTests(unittest.TestCase):
    @staticmethod
    def _extract_function(inner: str, name: str) -> str:
        start = inner.index(f"{name}() {{")
        end = inner.index("\n}\n", start) + 3
        return inner[start:end]

    def test_makepkg_help_check_is_pipefail_sigpipe_safe(self):
        inner = (SCRIPTS / "build-packages-inner.sh").read_text(encoding="utf-8")
        self.assertNotIn("makepkg --help 2>/dev/null | grep -q", inner)
        script = r"""
set -euo pipefail
makepkg() {
    printf '%s\n' 'Usage: makepkg [options]'
    printf '%s\n' '  --verifysource  Verify sources'
    i=0
    while [ "$i" -lt 20000 ]; do
        printf 'filler line %s\n' "$i"
        i=$((i + 1))
    done
}
if ! MAKEPKG_HELP_OUTPUT="$(makepkg --help 2>/dev/null)"; then exit 2; fi
grep -F -- '--verifysource' <<< "$MAKEPKG_HELP_OUTPUT" >/dev/null || exit 3
exit 0
"""
        result = subprocess.run(["bash", "-c", script], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        missing = script.replace("--verifysource  Verify sources", "--other-flag")
        result = subprocess.run(["bash", "-c", missing], text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)

    def test_sanitize_chroot_elevation_removes_reinstalled_binaries_and_fails_closed(self):
        inner = (SCRIPTS / "build-packages-inner.sh").read_text(encoding="utf-8")
        func = self._extract_function(inner, "sanitize_chroot_elevation")
        with tempfile.TemporaryDirectory(prefix="zk-elev-", dir=TMP_BASE) as tmp:
            copydir = Path(tmp) / "copydir"
            script = f"""
set -euo pipefail
die() {{ echo "STOP: $*" >&2; exit 1; }}
{func}
copydir={str(copydir)!r}
mkdir -p "$copydir/usr/bin" "$copydir/etc/sudoers.d" "$copydir/build"
for f in sudo sudoedit su doas pkexec run0 systemd-run; do
    printf bin > "$copydir/usr/bin/$f"
done
printf cfg > "$copydir/etc/sudoers.d/builder-pacman"
printf keep > "$copydir/usr/bin/runuser"
sanitize_chroot_elevation "$copydir"
for f in sudo sudoedit su doas pkexec run0 systemd-run; do
    [ ! -e "$copydir/usr/bin/$f" ] || exit 11
done
[ ! -e "$copydir/etc/sudoers.d/builder-pacman" ] || exit 12
[ -x "$copydir/usr/bin/runuser" ] || [ -e "$copydir/usr/bin/runuser" ] || exit 13
# Simula que install_chroot_dependencies reinstala pkexec (polkit).
printf bin > "$copydir/usr/bin/pkexec"
printf cfg > "$copydir/etc/sudoers.d/builder-pacman"
sanitize_chroot_elevation "$copydir"
[ ! -e "$copydir/usr/bin/pkexec" ] || exit 14
[ ! -e "$copydir/etc/sudoers.d/builder-pacman" ] || exit 15
# Si un binario prohibido no se puede eliminar, debe fallar cerrado.
mkdir "$copydir/usr/bin/pkexec"
if ( sanitize_chroot_elevation "$copydir" ) 2>/dev/null; then
    echo UNEXPECTED_SUCCESS
    exit 16
fi
echo SANITIZE_OK
"""
            result = subprocess.run(
                ["bash", "-c", script], text=True, capture_output=True
            )
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertIn("SANITIZE_OK", result.stdout)

    def test_finalize_output_permissions_uses_explicit_paths_and_fails_closed(self):
        inner = (SCRIPTS / "build-packages-inner.sh").read_text(encoding="utf-8")
        func = self._extract_function(inner, "finalize_build_output_permissions")
        self.assertNotIn("|| true", func)
        with tempfile.TemporaryDirectory(prefix="zk-out-", dir=TMP_BASE) as tmp:
            out = Path(tmp) / "out"
            for sub in ("packages", "logs", "pkgmeta", "inputs"):
                (out / sub).mkdir(parents=True)
            (out / "inputs" / "config").write_text("ro\n", encoding="utf-8")
            (out / "build-inputs.host.json").write_text("ro\n", encoding="utf-8")
            (out / "arch-snapshot-verification.json").write_text("ro\n", encoding="utf-8")
            root_files = [
                "manifest.json",
                "SHA256SUMS",
                "manifest.sha256",
                "build-inputs.json",
                "build-inputs.sha256",
                "arch-build-reference.json",
                "NON-REPRODUCIBLE-EXPERIMENTAL.txt",
            ]
            for name in root_files:
                (out / name).write_text("ok\n", encoding="utf-8")
            log = Path(tmp) / "calls.log"
            script = f"""
set -euo pipefail
die() {{ echo "STOP: $*" >&2; exit 1; }}
chown() {{ printf 'chown %s\\n' "$*" >> {str(log)!r}; }}
chmod() {{ printf 'chmod %s\\n' "$*" >> {str(log)!r}; }}
{func}
BUILD_OUT={str(out)!r}
HOST_UID=1234
HOST_GID=5678
finalize_build_output_permissions
"""
            result = subprocess.run(["bash", "-c", script], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            calls = log.read_text(encoding="utf-8")
            for expected in ("packages", "logs", "pkgmeta", *root_files):
                self.assertIn(f"{out}/{expected}", calls)
            self.assertNotIn(f"{out}/inputs", calls)
            self.assertNotIn(f"{out}/build-inputs.host.json", calls)
            self.assertNotIn(f"{out}/arch-snapshot-verification.json", calls)
            self.assertNotIn(f"chown -R 1234:5678 {out}\n", calls)
            failing = f"""
set -euo pipefail
die() {{ echo "STOP: $*" >&2; exit 1; }}
chown() {{ return 1; }}
chmod() {{ return 1; }}
{func}
BUILD_OUT={str(out)!r}
HOST_UID=1234
HOST_GID=5678
finalize_build_output_permissions
"""
            result = subprocess.run(
                ["bash", "-c", failing], text=True, capture_output=True
            )
            self.assertNotEqual(result.returncode, 0)



class RepoPinTests(unittest.TestCase):
    def test_repo_verifier_pin_is_final_agent3_hash(self):
        pin = (ROOT / "config" / "verify-arch-snapshot.sha256").read_text(encoding="utf-8")
        self.assertEqual(
            pin,
            "206686d15444bce416463b32263523fdd60d87f74958f64fda5db898ba1f2ee8\n",
        )


if __name__ == "__main__":
    unittest.main()
