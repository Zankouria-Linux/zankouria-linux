#!/usr/bin/env python3
"""Contratos de aislamiento del builder ISO (sin Docker real).

Usa un doble controlado de `docker` y un fixture temporal de repositorio para
verificar allowlist de capabilities, mounts de solo lectura, salida controlada,
rechazo de salidas no confiables, limpieza y propagación de fallos.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD_ISO = ROOT / "scripts" / "build-iso.sh"
INNER = ROOT / "scripts" / "iso-build-inner.sh"
EXPECTED_CAPS = (
    "CHOWN",
    "DAC_OVERRIDE",
    "FSETID",
    "FOWNER",
    "SETGID",
    "SETUID",
    "SYS_CHROOT",
    "SYS_ADMIN",
)
REMOVED_CAPS = ("KILL", "SETPCAP", "MKNOD", "SETFCAP")
PINNED_IMAGE = "sha256:18ac9b4b33f0adc50eea65e5463bcad46bc09974e45208cae28afeb4433340f1"
ARCH_SNAPSHOT_DATE = "2026/12/10"
CAP_BITS = {
    "CHOWN": 0,
    "DAC_OVERRIDE": 1,
    "DAC_READ_SEARCH": 2,
    "FOWNER": 3,
    "FSETID": 4,
    "KILL": 5,
    "SETGID": 6,
    "SETUID": 7,
    "SETPCAP": 8,
    "SYS_CHROOT": 18,
    "SYS_ADMIN": 21,
    "MKNOD": 27,
    "SETFCAP": 31,
}
FPR = "A" * 40
FAKE_DOCKER = r'''#!/usr/bin/env python3
import hashlib
import json
import os
import sys
import time
from pathlib import Path

args = sys.argv[1:]
log = Path(os.environ["FAKE_DOCKER_LOG"])
with log.open("a", encoding="utf-8") as handle:
    handle.write(json.dumps({"argv": args}) + "\n")

if not args:
    sys.exit(1)
mode = os.environ.get("FAKE_DOCKER_MODE", "ok")
if args[0] == "info":
    sys.exit(0)
if args[0] == "image" and len(args) >= 2 and args[1] == "inspect":
    if "--format" in args:
        index = args.index("--format")
        ref = args[index + 2] if index + 2 < len(args) else ""
        if ref.startswith("sha256:"):
            print(ref)
        else:
            print("sha256:" + "f" * 64)
    sys.exit(0)
if args[0] == "rm":
    sys.exit(0)
if args[0] != "run":
    sys.exit(2)

out_dir = None
for index, value in enumerate(args):
    if value == "-v" and index + 1 < len(args):
        spec = args[index + 1]
        if spec.endswith(":ro"):
            spec = spec[:-3]
        src, _, dst = spec.partition(":")
        if dst == "/out":
            out_dir = Path(src)

if mode == "sleep":
    marker = Path(os.environ["FAKE_DOCKER_MARKER"])
    marker.write_text("started\n", encoding="utf-8")
    time.sleep(30)
    sys.exit(0)
if mode == "fail":
    print("fake docker failure", file=sys.stderr)
    sys.exit(7)
if mode == "missing-output":
    sys.exit(0)
if out_dir is None:
    print("fake docker: no /out mount", file=sys.stderr)
    sys.exit(3)
out_dir.mkdir(parents=True, exist_ok=True)
name = "zankouria-fake-0.0.1-x86_64.iso"
iso = out_dir / name
if mode == "output-symlink":
    iso.symlink_to("/etc/passwd")
    (out_dir / f"{name}.sha256").write_text("0" * 64 + f"  {name}\n", encoding="utf-8")
    sys.exit(0)
payload = b"fake-iso-fixture\n"
iso.write_bytes(payload)
digest = hashlib.sha256(payload).hexdigest()
if mode == "bad-checksum":
    digest = "0" * 64
(out_dir / f"{name}.sha256").write_text(f"{digest}  {name}\n", encoding="utf-8")
sys.exit(0)
'''


class IsoBuilderFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="zk-iso-isolation-")
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.root = self.base / "repo"
        (self.root / "scripts").mkdir(parents=True)
        (self.root / "iso" / "profile").mkdir(parents=True)
        (self.root / "installer" / "archinstall").mkdir(parents=True)
        (self.root / "out" / "repo" / "x86_64").mkdir(parents=True)
        (self.root / "out" / "packages").mkdir(parents=True)
        shutil.copy2(BUILD_ISO, self.root / "scripts" / "build-iso.sh")
        shutil.copy2(INNER, self.root / "scripts" / "iso-build-inner.sh")
        (self.root / "iso" / "profile" / "profiledef.sh").write_text(
            "iso_name='fixture'\n", encoding="utf-8"
        )
        installer = self.root / "installer" / "archinstall"
        (installer / "presets").mkdir(parents=True)
        (installer / "disk-layouts").mkdir(parents=True)
        for name in ("README.md", "validate.py", "credentials.example.json"):
            (installer / name).write_text("fixture\n", encoding="utf-8")
        for name in (
            "zankouria-base-kde-uefi.json",
            "zankouria-base-kde-bios.json",
            "zankouria-minimal-uefi.json",
            "zankouria-minimal-bios.json",
        ):
            (installer / "presets" / name).write_text("{}\n", encoding="utf-8")
        for name in ("uefi-gpt-ext4.json", "bios-mbr-ext4.json"):
            (installer / "disk-layouts" / name).write_text("{}\n", encoding="utf-8")
        (self.root / "out" / "repo" / "x86_64" / "zankouria.db.tar.zst").write_bytes(b"db\n")
        (self.root / "out" / "packages" / "fixture.pkg.tar.zst").write_bytes(b"pkg\n")
        (self.root / "out" / "zankouria-dev-key.gpg").write_bytes(b"dev-key-fixture\n")
        self.write_dev_env(f"ZANKOURIA_DEV_KEY={FPR}\nZANKOURIA_KEYRING_DIR=/home/private/.zankouria-dev-keys\n")
        self.fakebin = self.base / "fakebin"
        self.fakebin.mkdir()
        fake_docker = self.fakebin / "docker"
        fake_docker.write_text(FAKE_DOCKER, encoding="utf-8")
        fake_docker.chmod(fake_docker.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        self.log = self.base / "docker.log"
        self.marker = self.base / "docker.marker"

    def write_dev_env(self, content: str) -> None:
        (self.root / "out" / "zankouria-dev-key.env").write_text(content, encoding="utf-8")

    def env(self, **extra: str) -> dict[str, str]:
        env = os.environ.copy()
        env["PATH"] = f"{self.fakebin}:{env['PATH']}"
        env["FAKE_DOCKER_LOG"] = str(self.log)
        env["FAKE_DOCKER_MARKER"] = str(self.marker)
        env.update(extra)
        return env

    def run_builder(self, **extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(self.root / "scripts" / "build-iso.sh")],
            text=True,
            capture_output=True,
            env=self.env(**extra),
            timeout=20,
        )

    def calls(self) -> list[list[str]]:
        if not self.log.exists():
            return []
        return [
            json.loads(line)["argv"]
            for line in self.log.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def run_call(self) -> list[str]:
        runs = [call for call in self.calls() if call and call[0] == "run"]
        self.assertEqual(len(runs), 1, runs)
        return runs[0]

    def stage_dirs(self) -> list[Path]:
        builds = self.root / "out" / "iso-builds"
        return sorted(builds.iterdir()) if builds.exists() else []

    def leaked_proxy_processes(self) -> list[str]:
        leaked = []
        for proc in Path("/proc").iterdir():
            if not proc.name.isdigit():
                continue
            try:
                cmdline = (proc / "cmdline").read_bytes().replace(b"\0", b" ").decode(
                    "utf-8", "replace"
                )
            except OSError:
                continue
            if str(self.base) in cmdline and "proxy.py" in cmdline:
                leaked.append(cmdline)
        return leaked


class IsoBuilderContractTests(IsoBuilderFixture):
    def test_hardened_docker_profile_and_controlled_mounts(self) -> None:
        result = self.run_builder()
        self.assertEqual(result.returncode, 0, f"stdout={result.stdout}\nstderr={result.stderr}")
        run = self.run_call()
        self.assertNotIn("--privileged", run)
        self.assertNotIn("--device", run)
        self.assertEqual(run[run.index("--cap-drop=ALL")], "--cap-drop=ALL")
        cap_values = []
        for index, value in enumerate(run):
            if value.startswith("--cap-add="):
                cap_values.append(value.split("=", 1)[1])
            elif value == "--cap-add":
                cap_values.append(run[index + 1])
        self.assertEqual(sorted(cap_values), sorted(EXPECTED_CAPS))
        for removed in REMOVED_CAPS:
            self.assertNotIn(removed, cap_values)
        self.assertIn("--security-opt=no-new-privileges=true", run)
        self.assertIn("--cgroupns=private", run)
        self.assertIn("--network", run)
        self.assertNotIn("--userns=private", run)
        image_index = run.index("-w") + 2
        self.assertEqual(run[image_index], PINNED_IMAGE)
        self.assertNotIn(":latest", run[image_index])
        mounts: dict[str, tuple[str, bool]] = {}
        for index, value in enumerate(run[:-1]):
            if value == "-v":
                spec = run[index + 1]
                readonly = spec.endswith(":ro")
                if readonly:
                    spec = spec[:-3]
                src, dst = spec.split(":", 1)
                mounts[dst] = (src, readonly)
        self.assertEqual(set(mounts), {"/staging", "/out"})
        self.assertNotIn("/work", mounts)
        stage_src, stage_ro = mounts["/staging"]
        out_src, out_ro = mounts["/out"]
        self.assertTrue(stage_ro)
        self.assertFalse(out_ro)
        stage_prefix = self.root / "out" / "iso-builds"
        self.assertEqual(Path(stage_src).parent.parent, stage_prefix)
        self.assertEqual(Path(out_src).parent, Path(stage_src).parent)
        self.assertNotEqual(Path(out_src), Path(stage_src))
        for original in (
            self.root / "iso" / "profile",
            self.root / "out" / "repo",
            self.root / "out" / "packages",
            self.root / "out" / "zankouria-dev-key.gpg",
            self.root / "out" / "zankouria-dev-key.env",
            self.root / "scripts" / "iso-build-inner.sh",
        ):
            self.assertNotEqual(Path(stage_src), original)
            self.assertNotEqual(Path(out_src), original)
            self.assertNotIn(str(original), json.dumps(run))
        self.assertFalse(any("zankouria-pacman-cache" in value for value in run))
        self.assertFalse(any("zankouria-dev-key.env" in value for value in run))
        self.assertIn("--network", run)
        self.assertEqual(run[run.index("--network") + 1], "none")
        self.assertNotIn("host", run)
        joined = "\n".join(run)
        self.assertNotIn("/home/private/.zankouria-dev-keys", joined)
        self.assertIn(f"ZANKOURIA_DEV_KEY_FPR={FPR}", run)
        self.assertIn("ZANKOURIA_ISO_MODE=experimental", run)
        self.assertIn("ZANKOURIA_ISO_NETWORK_MODE=proxy", run)
        self.assertIn("ZANKOURIA_ISO_ARCH_SNAPSHOT_DATE=" + ARCH_SNAPSHOT_DATE, run)
        self.assertIn("ZANKOURIA_ISO_PROXY_SOCKET=/staging/egress/proxy.sock", run)
        self.assertIn("HOST_UID=" + "".join(str(os.getuid())), run)
        self.assertIn("HOST_GID=" + "".join(str(os.getgid())), run)
        self.assertEqual(self.leaked_proxy_processes(), [])

    def test_publishes_verified_iso_and_cleans_staging(self) -> None:
        result = self.run_builder()
        self.assertEqual(result.returncode, 0, result.stderr)
        iso = self.root / "out" / "iso" / "zankouria-fake-0.0.1-x86_64.iso"
        self.assertTrue(iso.is_file())
        self.assertEqual(iso.read_bytes(), b"fake-iso-fixture\n")
        digest = hashlib.sha256(iso.read_bytes()).hexdigest()
        self.assertEqual(
            (iso.parent / f"{iso.name}.sha256").read_text(encoding="utf-8").strip(),
            f"{digest}  {iso.name}",
        )
        self.assertEqual(stat.S_IMODE(iso.stat().st_mode) & 0o600, 0o600)
        self.assertEqual(iso.stat().st_uid, os.getuid())
        self.assertEqual(iso.stat().st_gid, os.getgid())
        self.assertEqual(self.stage_dirs(), [])
        self.assertTrue((self.root / "out" / "logs" / "iso-build.log").is_file())
        self.assertTrue(any(call[:2] == ["rm", "-f"] for call in self.calls()))
        self.assertEqual(self.leaked_proxy_processes(), [])

    def test_image_must_be_pinned_by_digest_not_tag(self) -> None:
        lock = json.loads(
            (ROOT / "builder-image" / "builder-image.lock.json").read_text(encoding="utf-8")
        )
        self.assertEqual(PINNED_IMAGE, lock["build_result"]["image_id"])
        self.assertEqual(ARCH_SNAPSHOT_DATE, lock["snapshot"]["snapshot_date_utc"].replace("-", "/"))
        rejected = (
            "archlinux:latest",
            "archlinux",
            "example.test/builder:latest",
            "zankouria-builder:2026-12-16-v1",
            "archlinux:latest@sha256:" + "a" * 64,
        )
        for image in rejected:
            with self.subTest(image=image):
                if self.log.exists():
                    self.log.unlink()
                result = self.run_builder(ZANKOURIA_ISO_IMAGE=image)
                self.assertNotEqual(result.returncode, 0, image)
                self.assertEqual(self.calls(), [], image)
        for image in (
            "archlinux@sha256:7ce4d7b3fadf988721f261c0905557907eaa30f6edc3ada279b0515cdfe567bc",
            "sha256:" + "a" * 64,
        ):
            with self.subTest(image=image):
                if self.log.exists():
                    self.log.unlink()
                result = self.run_builder(ZANKOURIA_ISO_IMAGE=image)
                self.assertEqual(result.returncode, 0, result.stderr)
                run = self.run_call()
                self.assertEqual(run[run.index("-w") + 2], image)

    def test_network_modes_are_explicit_without_silent_fallback(self) -> None:
        for mode in ("none", "host", "bridge", "invalid"):
            with self.subTest(mode=mode):
                if self.log.exists():
                    self.log.unlink()
                result = self.run_builder(ZANKOURIA_ISO_NETWORK=mode)
                self.assertNotEqual(result.returncode, 0, mode)
                self.assertEqual(self.calls(), [], mode)
        if self.log.exists():
            self.log.unlink()
        result = self.run_builder(ZANKOURIA_ISO_NETWORK="host-experimental")
        self.assertEqual(result.returncode, 0, result.stderr)
        run = self.run_call()
        self.assertEqual(run[run.index("--network") + 1], "host")
        self.assertIn("ZANKOURIA_ISO_NETWORK_MODE=host-experimental", run)
        self.assertNotIn("ZANKOURIA_ISO_PROXY_SOCKET=/staging/egress/proxy.sock", run)
        self.assertIn("host-experimental", result.stderr)
        self.assertEqual(self.leaked_proxy_processes(), [])

    def test_release_modes_fail_closed_without_production_key(self) -> None:
        for mode in ("release", "release-candidate", "production-release"):
            with self.subTest(mode=mode):
                if self.log.exists():
                    self.log.unlink()
                result = self.run_builder(ZANKOURIA_ISO_MODE=mode)
                self.assertNotEqual(result.returncode, 0, mode)
                self.assertEqual(self.calls(), [], mode)
                self.assertIn("falla cerrado", result.stderr)
        result = self.run_builder(ZANKOURIA_ISO_MODE="unknown")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls(), [])
        self.assertIn("inválido", result.stderr)

    def test_empty_dev_key_fails_closed(self) -> None:
        (self.root / "out" / "zankouria-dev-key.gpg").write_bytes(b"")
        result = self.run_builder()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_symlink_log_target_is_rejected(self) -> None:
        logs = self.root / "out" / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        sentinel = self.base / "sentinel"
        sentinel.write_text("unchanged\n", encoding="utf-8")
        (logs / "iso-build.log").symlink_to(sentinel)
        result = self.run_builder()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "unchanged\n")

    def test_missing_prerequisites_and_symlink_inputs_fail_closed(self) -> None:
        (self.root / "out" / "repo" / "x86_64" / "zankouria.db.tar.zst").unlink()
        result = self.run_builder()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls(), [])
        # Restaurar y probar symlink en clave pública.
        (self.root / "out" / "repo" / "x86_64" / "zankouria.db.tar.zst").write_bytes(b"db\n")
        key = self.root / "out" / "zankouria-dev-key.gpg"
        key.unlink()
        key.symlink_to("/etc/hostname")
        result = self.run_builder()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_dev_env_is_parsed_without_execution(self) -> None:
        marker = self.base / "pwned"
        self.write_dev_env(f"ZANKOURIA_DEV_KEY=$(touch {marker})\n")
        result = self.run_builder()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(marker.exists())
        self.assertEqual(self.calls(), [])
        self.write_dev_env(f"ZANKOURIA_DEV_KEY={FPR}\nZANKOURIA_DEV_KEY={FPR}\n")
        result = self.run_builder()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_docker_failure_propagates_and_removes_staging(self) -> None:
        result = self.run_builder(FAKE_DOCKER_MODE="fail")
        self.assertEqual(result.returncode, 7)
        self.assertEqual(self.stage_dirs(), [])
        self.assertFalse((self.root / "out" / "iso").exists() and any((self.root / "out" / "iso").iterdir()))
        self.assertTrue((self.root / "out" / "logs" / "iso-build.log").is_file())
        self.assertTrue(any(call[:2] == ["rm", "-f"] for call in self.calls()))
        self.assertEqual(self.leaked_proxy_processes(), [])

    def test_untrusted_container_output_is_rejected(self) -> None:
        for mode in ("output-symlink", "bad-checksum", "missing-output"):
            with self.subTest(mode=mode):
                log_bak = self.log
                if log_bak.exists():
                    log_bak.unlink()
                result = self.run_builder(FAKE_DOCKER_MODE=mode)
                self.assertNotEqual(result.returncode, 0, mode)
                out_dir = self.root / "out" / "iso"
                self.assertFalse(out_dir.exists() and any(out_dir.iterdir()), mode)
                self.assertEqual(self.stage_dirs(), [], mode)
                self.assertEqual(self.leaked_proxy_processes(), [], mode)

    def test_interrupt_cleans_container_and_staging(self) -> None:
        proc = subprocess.Popen(
            ["bash", str(self.root / "scripts" / "build-iso.sh")],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=self.env(FAKE_DOCKER_MODE="sleep"),
            start_new_session=True,
        )
        deadline = time.time() + 10
        while not self.marker.exists() and time.time() < deadline:
            time.sleep(0.05)
        self.assertTrue(self.marker.exists(), "fake docker run no arrancó")
        os.killpg(os.getpgid(proc.pid), 15)
        try:
            proc.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(os.getpgid(proc.pid), 9)
            proc.communicate(timeout=5)
            self.fail("builder no terminó tras SIGTERM")
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue(any(call[:2] == ["rm", "-f"] for call in self.calls()))
        self.assertEqual(self.stage_dirs(), [])
        out_dir = self.root / "out" / "iso"
        self.assertFalse(out_dir.exists() and any(out_dir.iterdir()))
        self.assertEqual(self.leaked_proxy_processes(), [])

    def test_allowlist_mask_matches_build_script(self) -> None:
        build_caps = re.findall(r"--cap-add=([A-Z0-9_]+)", BUILD_ISO.read_text(encoding="utf-8"))
        self.assertEqual(sorted(build_caps), sorted(EXPECTED_CAPS))
        inner_text = INNER.read_text(encoding="utf-8")
        match = re.search(r"expected=\$\(\((.*?)\)\)", inner_text, re.DOTALL)
        self.assertIsNotNone(match, "no se encontró la máscara expected en el inner")
        expr = match.group(1).replace("\\\n", " ")
        value = subprocess.check_output(
            ["bash", "-c", f"echo $(( {expr} ))"], text=True
        ).strip()
        expected = 0
        for cap in EXPECTED_CAPS:
            expected |= 1 << CAP_BITS[cap]
        self.assertEqual(int(value), expected)

    def test_inner_static_contract(self) -> None:
        text = INNER.read_text(encoding="utf-8")
        self.assertNotIn('source "$ROOT/out/zankouria-dev-key.env"', text)
        self.assertNotIn("chown -R", text)
        self.assertIn("verify_container_isolation", text)
        self.assertIn("is_readonly_mount", text)
        self.assertIn("ZANKOURIA_DEV_KEY_FPR", text)
        self.assertIn("NoNewPrivs", text)
        self.assertIn("Seccomp", text)
        self.assertIn("CapPrm", text)
        self.assertIn("CapInh", text)
        self.assertIn("CapAmb", text)
        self.assertIn("/sys/fs/cgroup", text)
        self.assertIn("findmnt -rn -o TARGET", text)
        self.assertIn("tmp_iso", text)
        self.assertIn("verify_network_isolation", text)
        self.assertIn("ZANKOURIA_ISO_NETWORK_MODE", text)
        self.assertIn("archive.archlinux.org/repos/", text)
        self.assertIn("pacman --config /tmp/zankouria-toolchain-pacman.conf -Sy", text)
        self.assertIn("pin_profile_pacman_conf", text)
        self.assertIn("ZK_EGRESS_RELAY_PY", text)
        self.assertNotIn("pacman -Sy --noconfirm --needed archiso", text)
        self.assertNotIn("console=ttyS0", text)
        self.assertNotIn("archisolabel=ZANKOURIA_0_1", text)


if __name__ == "__main__":
    unittest.main()
