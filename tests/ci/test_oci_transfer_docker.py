#!/usr/bin/env python3
"""Real local Docker/OCI transfer test using two isolated temporary daemons.

This suite is intentionally separate from the pure synthetic OCI tests in
test_builder_image_distribution.py. It requires a local docker CLI + dockerd,
rootless namespaces (unshare/newuidmap/newgidmap) and a real OCI archive that
matches the committed lock via ZANKOURIA_OCI_TRANSFER_ARCHIVE. When those are
absent (for example on a GitHub hosted runner without a Docker daemon or the
1.5 GB local archive) it skips with an explicit reason; it never simulates
success.

Isolation scope: two independent ephemeral dockerd instances on the SAME host,
each with its own private data-root, exec-root, Unix socket and user/mount/net/
pid namespaces. That is two daemons and two isolated execution environments on
one physical host, not two hosts or virtual machines. No host Docker socket,
no network, no registry push/pull and no key material are used.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILDER = ROOT / "builder-image"
LOCK_PATH = BUILDER / "builder-image.lock.json"
VERIFY = BUILDER / "verify-image.py"
TRANSFER = BUILDER / "transfer-image.py"
HARNESS = Path(__file__).resolve().parent / "oci-isolated-dockerd.sh"
ARCHIVE_ENV = "ZANKOURIA_OCI_TRANSFER_ARCHIVE"
EVIDENCE_ENV = "ZANKOURIA_OCI_TRANSFER_EVIDENCE_DIR"
TMP_BASE = "/tmp/opencode" if Path("/tmp/opencode").is_dir() else None


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def json_load(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def json_write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"STOP: {message}")


class PhaseWorker:
    def __init__(self, out_dir: Path, phase: str):
        self.out = Path(out_dir)
        self.out.mkdir(parents=True, exist_ok=True)
        self.phase = phase
        self.steps: list[dict[str, object]] = []

    def run(
        self,
        name: str,
        argv: list[str],
        *,
        expect_fail: bool = False,
        cwd: Path | None = None,
    ) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            [str(part) for part in argv],
            text=True,
            capture_output=True,
            cwd=str(cwd) if cwd else None,
        )
        (self.out / f"{name}.stdout.log").write_text(result.stdout, encoding="utf-8")
        (self.out / f"{name}.stderr.log").write_text(result.stderr, encoding="utf-8")
        (self.out / f"{name}.rc").write_text(f"{result.returncode}\n", encoding="utf-8")
        event = {
            "step": name,
            "argv": [str(part) for part in argv],
            "rc": result.returncode,
            "expect_fail": expect_fail,
        }
        self.steps.append(event)
        if expect_fail:
            require(result.returncode != 0, f"{name} debía fallar con rc!=0")
        else:
            require(
                result.returncode == 0,
                f"{name} rc={result.returncode}: {result.stderr[-2000:]}",
            )
        return result

    def require_in(self, text: str, needle: str, label: str) -> None:
        require(needle in text, f"{label}: no contiene {needle!r}: {text[-1200:]}")

    def require_absent(self, path: Path, label: str) -> None:
        require(not path.exists(), f"{label}: no debió escribir {path}")

    def finish(self, result: dict) -> None:
        result = dict(result)
        result["phase"] = self.phase
        result["steps"] = self.steps
        json_write(self.out / "phase-result.json", result)
        json_write(self.out / "steps.json", self.steps)


def check_isolated_info(worker: PhaseWorker) -> str:
    info = worker.run(
        "docker-info",
        [
            "docker",
            "info",
            "--format",
            "server={{.ServerVersion}} driver={{.Driver}} root={{.DockerRootDir}}",
        ],
    )
    base = Path(os.environ["TRANSFER_BASE"])
    expected = f"driver=vfs root={base}/data"
    worker.require_in(info.stdout, expected, "docker-info")
    return info.stdout.strip()


def check_identity(worker: PhaseWorker, inspected: dict, lock: dict) -> dict:
    br = lock["build_result"]
    oci = br["oci_export"]
    image_id = br["image_id"]
    tag = lock["image"]["tag"]
    require(inspected.get("Id") == image_id, f"Id {inspected.get('Id')!r} != {image_id!r}")
    require(inspected.get("RepoTags") == [tag], f"RepoTags inesperado: {inspected.get('RepoTags')!r}")
    require(inspected.get("RepoDigests") == [], f"RepoDigests inesperado: {inspected.get('RepoDigests')!r}")
    require(inspected.get("Architecture") == "amd64", f"Architecture inesperada: {inspected.get('Architecture')!r}")
    require(inspected.get("Os") == "linux", f"Os inesperado: {inspected.get('Os')!r}")
    require(inspected.get("Created") == br["created"], f"Created inesperado: {inspected.get('Created')!r}")
    rootfs = inspected.get("RootFS")
    require(isinstance(rootfs, dict) and rootfs.get("Layers") == br["layers"], "RootFS.Layers no coincide con lock")
    config = inspected.get("Config")
    require(isinstance(config, dict), "Config ausente")
    labels = config.get("Labels") or {}
    expected_labels = {
        "org.zankouria.builder-image.name": lock["image"]["name"],
        "org.zankouria.builder-image.version": lock["image"]["version"],
        "org.zankouria.builder-image.experimental": "true",
        "org.zankouria.builder-image.release-ready": "false",
        "org.zankouria.builder-image.base-digest": lock["base_image"]["digest"],
        "org.zankouria.builder-image.snapshot-id": lock["snapshot"]["arch_snapshot_id"],
        "org.zankouria.builder-image.definition-sha256": lock["definition"]["definition_sha256"],
    }
    for key, value in expected_labels.items():
        require(labels.get(key) == value, f"label {key}: {labels.get(key)!r} != {value!r}")
    require(config.get("User", "") == br.get("config_user", ""), "Config.User no coincide")
    env = {}
    for item in config.get("Env", []) or []:
        if isinstance(item, str) and "=" in item:
            key, value = item.split("=", 1)
            env[key] = value
    for key in ("LC_ALL", "LANG", "TZ", "SOURCE_DATE_EPOCH", "HOME"):
        require(env.get(key) == str(lock["environment"][key]), f"Env {key} no coincide: {env.get(key)!r}")
    return {
        "id": inspected.get("Id"),
        "created": inspected.get("Created"),
        "architecture": inspected.get("Architecture"),
        "os": inspected.get("Os"),
        "repo_tags": inspected.get("RepoTags"),
        "repo_digests": inspected.get("RepoDigests"),
        "rootfs_layers": rootfs.get("Layers"),
        "config_digest_equal_id": inspected.get("Id") == oci["config_digest"],
        "labels_verified": sorted(expected_labels),
        "env_verified": sorted(env),
    }


def check_reports(worker: PhaseWorker, lock: dict, prefix: str, tar: Path) -> dict:
    br = lock["build_result"]
    oci = br["oci_export"]
    image_id = br["image_id"]
    tag = lock["image"]["tag"]
    verify_report_path = worker.out / f"{prefix}-verify-image-report.json"
    transfer_report_path = worker.out / f"{prefix}-transfer-verify-report.json"
    worker.run(
        "verify-image-locked",
        [
            sys.executable,
            str(VERIFY),
            "--locked-local-image",
            "--oci-archive",
            str(tar),
            "--report",
            str(verify_report_path),
        ],
    )
    worker.run(
        "transfer-verify",
        [
            sys.executable,
            str(TRANSFER),
            "verify",
            "--archive",
            str(tar),
            "--report",
            str(transfer_report_path),
        ],
    )
    verify_report = json_load(verify_report_path)
    require(isinstance(verify_report, dict) and verify_report.get("ok") is True, "verify-image report no ok")
    locked = verify_report["locked_local_image"]
    require(locked.get("ok") is True, "locked_local_image no ok")
    require(locked.get("mode") == "locked-local-image", "modo locked-local-image inesperado")
    require(locked.get("image_id") == image_id, "verify-image image_id no coincide")
    require(locked.get("config_digest") == oci["config_digest"], "verify-image config_digest no coincide")
    require(locked.get("manifest_digest") == oci["manifest_digest"], "verify-image manifest_digest no coincide")
    require(locked.get("layers") == br["layers"], "verify-image layers no coinciden")
    require(locked.get("platform") == lock["image"]["platform"], "verify-image platform no coincide")
    require(locked.get("local_only") is True and locked.get("published") is False, "origen local/published inesperado")
    require(locked.get("repo_digests") == [], "verify-image repo_digests no vacío")
    oci_archive = locked.get("oci_archive")
    require(isinstance(oci_archive, dict) and oci_archive.get("ok") is True, "verify-image oci_archive no ok")
    require(oci_archive.get("sha256") == oci["sha256"], "verify-image archive sha256 no coincide")
    require(oci_archive.get("platform") == oci["platform"], "verify-image archive platform no coincide")
    require(oci_archive.get("config_digest") == oci["config_digest"], "verify-image archive config no coincide")
    require(oci_archive.get("manifest_digest") == oci["manifest_digest"], "verify-image archive manifest no coincide")
    require(oci_archive.get("layers") == br["layers"], "verify-image archive layers no coinciden")
    runtime = locked.get("runtime_probe")
    require(isinstance(runtime, dict), "verify-image runtime_probe ausente")
    require(runtime.get("installed_packages") == len(lock["packages"]), "runtime packages no coincide")
    expected_python = "Python " + lock["toolchain"]["python"]["binary_version"]
    require(runtime.get("python_version") == expected_python, "runtime python no coincide")
    require(runtime.get("builder_uid") == lock["builder_user"]["uid"], "runtime builder uid no coincide")

    transfer_report = json_load(transfer_report_path)
    require(isinstance(transfer_report, dict) and transfer_report.get("ok") is True, "transfer report no ok")
    require(transfer_report.get("mode") == "transferred-image", "transfer mode inesperado")
    require(transfer_report.get("identity_priority") == "config-digest", "identity_priority inesperado")
    require(transfer_report.get("tag_policy") == "advisory-never-identity", "tag_policy inesperado")
    require(transfer_report.get("published") is False, "transfer report published inesperado")
    require(transfer_report.get("distribution") == "local-oci-archive", "distribution inesperada")
    require(transfer_report.get("toolchain_runtime_verified") is True, "runtime toolchain no verificado")
    binding = transfer_report.get("tag_binding")
    require(isinstance(binding, dict), "tag_binding ausente")
    require(binding.get("tag") == tag and binding.get("present") is True, "tag binding inesperado")
    require(binding.get("bound_to_locked_digest") is True, "tag no vinculado al digest fijado")
    require(binding.get("used_as_identity") is False, "tag usado como identidad")
    require(binding.get("ok") is True, "tag binding no ok")
    t_locked = transfer_report.get("locked_local_image")
    require(isinstance(t_locked, dict) and t_locked.get("ok") is True, "transfer locked_local_image no ok")
    require(t_locked.get("image_ref") == image_id, "transfer no inspeccionó por image_id")
    require(t_locked.get("image_id") == image_id, "transfer image_id no coincide")
    require(t_locked.get("config_digest") == oci["config_digest"], "transfer config_digest no coincide")
    require(t_locked.get("manifest_digest") == oci["manifest_digest"], "transfer manifest_digest no coincide")
    require(t_locked.get("layers") == br["layers"], "transfer layers no coinciden")
    require(t_locked.get("platform") == lock["image"]["platform"], "transfer platform no coincide")
    require(t_locked.get("runtime_probe") == runtime, "runtime probe difiere entre verificadores")
    t_oci = transfer_report.get("oci_archive")
    require(isinstance(t_oci, dict) and t_oci.get("ok") is True, "transfer oci_archive no ok")
    require(t_oci.get("sha256") == oci["sha256"], "transfer archive sha256 no coincide")
    require(t_oci.get("config_digest") == oci["config_digest"], "transfer archive config no coincide")
    require(t_oci.get("manifest_digest") == oci["manifest_digest"], "transfer archive manifest no coincide")
    require(t_oci.get("layers") == br["layers"], "transfer archive layers no coinciden")
    require(t_oci.get("platform") == oci["platform"], "transfer archive platform no coincide")
    return {
        "verify_image_report": str(verify_report_path),
        "transfer_verify_report": str(transfer_report_path),
        "identity_priority": transfer_report["identity_priority"],
        "tag_binding": binding,
        "locked_by": t_locked["image_ref"],
        "runtime_probe": runtime,
        "oci_archive": t_oci,
    }


def worker_origin(out_dir: Path, archive: Path, tar: Path) -> int:
    lock = json_load(LOCK_PATH)
    br = lock["build_result"]
    oci = br["oci_export"]
    image_id = br["image_id"]
    tag = lock["image"]["tag"]
    worker = PhaseWorker(out_dir, "origin")
    require(archive.is_file(), f"archivo ausente: {archive}")
    require(tar.is_file(), f"tar staged ausente: {tar}")
    require(sha256_file(archive) == oci["sha256"], "sha256 del archivo original no coincide con lock")
    require(sha256_file(tar) == oci["sha256"], "sha256 del tar staged no coincide con lock")

    info_line = check_isolated_info(worker)
    before_tag = worker.run("inspect-tag-before-load", ["docker", "image", "inspect", tag], expect_fail=True)
    before_id = worker.run("inspect-id-before-load", ["docker", "image", "inspect", image_id], expect_fail=True)
    load = worker.run("docker-load", ["docker", "load", "-i", str(tar)])
    worker.require_in(load.stdout, f"Loaded image: {tag}", "docker-load")
    inspect_tag = worker.run("inspect-by-tag", ["docker", "image", "inspect", tag])
    inspect_id = worker.run("inspect-by-id", ["docker", "image", "inspect", image_id])
    tag_obj = json.loads(inspect_tag.stdout)[0]
    id_obj = json.loads(inspect_id.stdout)[0]
    json_write(worker.out / "inspect-by-tag.json", tag_obj)
    json_write(worker.out / "inspect-by-id.json", id_obj)
    require(tag_obj == id_obj, "inspect por tag difiere de inspect por ID")
    identity = check_identity(worker, id_obj, lock)
    json_write(worker.out / "identity.json", identity)
    reports = check_reports(worker, lock, "origin", tar)
    worker.finish(
        {
            "ok": True,
            "daemon_info": info_line,
            "docker_base": os.environ["TRANSFER_BASE"],
            "load_stdout": load.stdout.strip(),
            "before_load_tag_rc": before_tag.returncode,
            "before_load_id_rc": before_id.returncode,
            "identity": identity,
            "reports": reports,
            "archive": str(archive),
            "tar": str(tar),
            "tar_sha256": sha256_file(tar),
            "tar_size_bytes": tar.stat().st_size,
        }
    )
    return 0


def worker_consumer(out_dir: Path, archive: Path, tar: Path) -> int:
    del archive
    lock = json_load(LOCK_PATH)
    br = lock["build_result"]
    oci = br["oci_export"]
    image_id = br["image_id"]
    tag = lock["image"]["tag"]
    worker = PhaseWorker(out_dir, "consumer")
    require(tar.is_file(), f"tar transferido ausente: {tar}")
    require(sha256_file(tar) == oci["sha256"], "sha256 del tar transferido no coincide con lock")

    info_line = check_isolated_info(worker)
    before_tag = worker.run("inspect-tag-before-load", ["docker", "image", "inspect", tag], expect_fail=True)
    before_id = worker.run("inspect-id-before-load", ["docker", "image", "inspect", image_id], expect_fail=True)
    load = worker.run("docker-load", ["docker", "load", "-i", str(tar)])
    worker.require_in(load.stdout, f"Loaded image: {tag}", "docker-load")
    inspect_tag = worker.run("inspect-by-tag", ["docker", "image", "inspect", tag])
    inspect_id = worker.run("inspect-by-id", ["docker", "image", "inspect", image_id])
    tag_obj = json.loads(inspect_tag.stdout)[0]
    id_obj = json.loads(inspect_id.stdout)[0]
    json_write(worker.out / "inspect-by-tag.json", tag_obj)
    json_write(worker.out / "inspect-by-id.json", id_obj)
    require(tag_obj == id_obj, "inspect por tag difiere de inspect por ID")
    identity = check_identity(worker, id_obj, lock)
    json_write(worker.out / "identity.json", identity)
    reports = check_reports(worker, lock, "consumer", tar)

    # Positive proof that the local tag is not the identity: remove the locked
    # tag (keeping the image referenced by a non-locked local tag), then verify
    # by config digest/image_id while the locked tag is absent.
    worker.run("docker-tag-keep-id", ["docker", "tag", image_id, "zankouria-builder:keep-id"])
    worker.run("docker-rmi-locked-tag", ["docker", "rmi", tag])
    worker.run("inspect-tag-after-untag", ["docker", "image", "inspect", tag], expect_fail=True)
    worker.run("inspect-id-after-untag", ["docker", "image", "inspect", image_id])
    absent_report_path = worker.out / "tag-absent-transfer-report.json"
    worker.run(
        "transfer-verify-tag-absent",
        [
            sys.executable,
            str(TRANSFER),
            "verify",
            "--archive",
            str(tar),
            "--report",
            str(absent_report_path),
        ],
    )
    absent_report = json_load(absent_report_path)
    absent_binding = absent_report.get("tag_binding")
    require(isinstance(absent_binding, dict), "tag_binding ausente en tag-absent")
    require(absent_binding.get("present") is False, "tag ausente debía reportarse present=false")
    require(absent_binding.get("used_as_identity") is False, "tag ausente usado como identidad")
    require(absent_binding.get("ok") is True and absent_binding.get("bound_to_locked_digest") is False, "tag-absent binding inesperado")
    require(absent_report.get("ok") is True and absent_report.get("identity_priority") == "config-digest", "verify sin tag no concluyó por digest")
    require(absent_report["locked_local_image"]["image_ref"] == image_id, "verify sin tag no usó image_id")
    require(absent_report["locked_local_image"]["image_id"] == image_id, "verify sin tag image_id inesperado")
    worker.run(
        "verify-image-by-id-tag-absent",
        [
            sys.executable,
            str(VERIFY),
            "--locked-local-image",
            "--image-ref",
            image_id,
            "--oci-archive",
            str(tar),
            "--report",
            str(worker.out / "verify-image-tag-absent-report.json"),
        ],
    )
    absent_verify = json_load(worker.out / "verify-image-tag-absent-report.json")
    require(absent_verify["locked_local_image"]["image_ref"] == image_id, "verify-image no usó image_id con tag ausente")

    # Conflicting local tag pointing to a foreign image must fail closed.
    foreign_tar = worker.out / "foreign-rootfs.tar"
    with tarfile.open(foreign_tar, "w") as foreign:
        data = b"foreign image, not the locked builder\n"
        info = tarfile.TarInfo("foreign.txt")
        info.size = len(data)
        foreign.addfile(info, io.BytesIO(data))
    worker.run("docker-import-foreign", ["docker", "import", str(foreign_tar), "zankouria-builder:foreign"])
    foreign_inspect = worker.run("inspect-foreign", ["docker", "image", "inspect", "zankouria-builder:foreign"])
    foreign_obj = json.loads(foreign_inspect.stdout)[0]
    foreign_id = foreign_obj["Id"]
    require(foreign_id != image_id, "imagen extranjera no debe coincidir con el ID fijado")
    json_write(worker.out / "inspect-foreign.json", foreign_obj)
    worker.run("docker-tag-conflict", ["docker", "tag", "zankouria-builder:foreign", tag])
    conflict_inspect = worker.run("inspect-conflicting-tag", ["docker", "image", "inspect", tag])
    conflict_obj = json.loads(conflict_inspect.stdout)[0]
    require(conflict_obj["Id"] == foreign_id, "tag conflictivo no apunta a la imagen extranjera")
    json_write(worker.out / "inspect-conflicting-tag.json", conflict_obj)
    conflict_report_path = worker.out / "tag-conflict-transfer-report.json"
    conflict = worker.run(
        "transfer-verify-tag-conflict",
        [
            sys.executable,
            str(TRANSFER),
            "verify",
            "--archive",
            str(tar),
            "--report",
            str(conflict_report_path),
        ],
        expect_fail=True,
    )
    worker.require_in(conflict.stderr, "tag local conflictivo", "transfer-verify-tag-conflict")
    worker.require_absent(conflict_report_path, "transfer-verify-tag-conflict")
    existing_conflict = worker.run(
        "verify-image-tag-conflict",
        [sys.executable, str(VERIFY), "--locked-local-image"],
        expect_fail=True,
    )
    worker.require_in(existing_conflict.stderr, "ID/digest de imagen no coincide", "verify-image-tag-conflict")
    # By explicit digest/image_id the independent verifier still verifies the
    # real locked image even when the advisory tag points elsewhere.
    worker.run(
        "verify-image-by-id-tag-conflict",
        [
            sys.executable,
            str(VERIFY),
            "--locked-local-image",
            "--image-ref",
            image_id,
            "--oci-archive",
            str(tar),
            "--report",
            str(worker.out / "verify-image-tag-conflict-by-id-report.json"),
        ],
    )
    by_id_conflict = json_load(worker.out / "verify-image-tag-conflict-by-id-report.json")
    require(by_id_conflict["locked_local_image"]["image_ref"] == image_id, "verify-image por ID no usó el digest")

    # Altered archive must be rejected by both verifiers (offline integrity).
    tampered_size_before = tar.stat().st_size
    with tar.open("ab") as handle:
        handle.write(b"x")
    tampered_sha = sha256_file(tar)
    tampered_size = tar.stat().st_size
    tampered_transfer_report = worker.out / "tampered-transfer-report.json"
    tampered_transfer = worker.run(
        "transfer-verify-archive-tampered",
        [
            sys.executable,
            str(TRANSFER),
            "verify-archive",
            "--archive",
            str(tar),
            "--report",
            str(tampered_transfer_report),
        ],
        expect_fail=True,
    )
    worker.require_in(tampered_transfer.stderr, "tamaño del archivo OCI no coincide", "transfer-archive-tampered")
    worker.require_absent(tampered_transfer_report, "transfer-archive-tampered")
    tampered_existing = worker.run(
        "verify-image-oci-tampered",
        [
            sys.executable,
            str(VERIFY),
            "--locked-local-image",
            "--image-ref",
            image_id,
            "--oci-archive",
            str(tar),
        ],
        expect_fail=True,
    )
    worker.require_in(tampered_existing.stderr, "tamaño del archivo OCI no coincide", "verify-image-oci-tampered")
    tampered_verify = worker.run(
        "transfer-verify-tampered",
        [sys.executable, str(TRANSFER), "verify", "--archive", str(tar)],
        expect_fail=True,
    )
    worker.require_in(tampered_verify.stderr, "tamaño del archivo OCI no coincide", "transfer-verify-tampered")

    worker.finish(
        {
            "ok": True,
            "daemon_info": info_line,
            "docker_base": os.environ["TRANSFER_BASE"],
            "load_stdout": load.stdout.strip(),
            "before_load_tag_rc": before_tag.returncode,
            "before_load_id_rc": before_id.returncode,
            "identity": identity,
            "reports": reports,
            "tag_absent": {
                "report": str(absent_report_path),
                "binding": absent_binding,
                "locked_image_ref": absent_report["locked_local_image"]["image_ref"],
                "verify_image_ref": absent_verify["locked_local_image"]["image_ref"],
            },
            "tag_conflict": {
                "foreign_id": foreign_id,
                "tag_points_to_foreign": conflict_obj["Id"] == foreign_id,
                "transfer_rc": conflict.returncode,
                "transfer_stderr": conflict.stderr.strip(),
                "existing_verify_rc": existing_conflict.returncode,
                "existing_verify_stderr": existing_conflict.stderr.strip(),
                "verify_by_id_ok": by_id_conflict["locked_local_image"]["image_ref"] == image_id,
            },
            "tampered": {
                "size_before": tampered_size_before,
                "size_after": tampered_size,
                "sha256": tampered_sha,
                "transfer_archive_rc": tampered_transfer.returncode,
                "transfer_archive_stderr": tampered_transfer.stderr.strip(),
                "existing_verify_rc": tampered_existing.returncode,
                "existing_verify_stderr": tampered_existing.stderr.strip(),
                "transfer_verify_rc": tampered_verify.returncode,
                "transfer_verify_stderr": tampered_verify.stderr.strip(),
            },
            "tar": str(tar),
            "tar_sha256_original": oci["sha256"],
        }
    )
    return 0


def worker_main(argv: list[str]) -> int:
    if len(argv) != 5 or argv[1] not in ("--worker-origin", "--worker-consumer"):
        print(
            "uso: test_oci_transfer_docker.py --worker-origin|--worker-consumer OUT ARCHIVE TAR",
            file=sys.stderr,
        )
        return 2
    phase = argv[1]
    out_dir = Path(argv[2])
    archive = Path(argv[3])
    tar = Path(argv[4])
    try:
        if phase == "--worker-origin":
            return worker_origin(out_dir, archive, tar)
        return worker_consumer(out_dir, archive, tar)
    except SystemExit as exc:
        out_dir.mkdir(parents=True, exist_ok=True)
        json_write(
            out_dir / "phase-result.json",
            {"phase": phase.removeprefix("--worker-"), "ok": False, "error": str(exc)},
        )
        print(str(exc), file=sys.stderr)
        if isinstance(exc.code, int):
            return exc.code or 1
        return 1


class IsolatedDockerTransferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        for tool in ("docker", "dockerd", "unshare", "newuidmap", "newgidmap"):
            if shutil.which(tool) is None:
                raise unittest.SkipTest(
                    f"prueba Docker real omitida: falta {tool} en este entorno "
                    "(CI hosted sin daemon Docker/namespaces)"
                )
        if not HARNESS.is_file():
            raise unittest.SkipTest(f"prueba Docker real omitida: falta {HARNESS}")
        archive = os.environ.get(ARCHIVE_ENV)
        if not archive:
            raise unittest.SkipTest(
                "prueba Docker real omitida: define ZANKOURIA_OCI_TRANSFER_ARCHIVE "
                "con un archivo OCI real que coincida con el lock; el runner hosted "
                "no tiene daemon Docker ni este archivo de 1,5 GB"
            )
        path = Path(archive)
        if path.is_symlink() or not path.is_file():
            raise unittest.SkipTest(
                f"prueba Docker real omitida: archivo OCI inexistente/no regular: {path}"
            )
        cls.archive = path.resolve()
        cls.lock = json_load(LOCK_PATH)
        cls.evidence = Path(os.environ[EVIDENCE_ENV]) if os.environ.get(EVIDENCE_ENV) else None

    def _phase_script(self, root: Path, phase: str, out_dir: Path, tar: Path) -> Path:
        script = root / f"{phase}-phase.sh"
        command = " ".join(
            shlex.quote(str(part))
            for part in (
                sys.executable,
                Path(__file__).resolve(),
                f"--worker-{phase}",
                out_dir,
                self.archive,
                tar,
            )
        )
        script.write_text(
            "#!/usr/bin/env bash\nset -euo pipefail\nexec " + command + "\n",
            encoding="utf-8",
        )
        script.chmod(0o755)
        return script

    def _save_evidence(self, source: Path, target: str) -> None:
        if self.evidence is None or not source.exists():
            return
        destination = self.evidence / target
        if source.is_dir():
            shutil.copytree(source, destination, dirs_exist_ok=True, symlinks=False)
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)

    def _write_evidence_json(self, name: str, value: object) -> None:
        if self.evidence is None:
            return
        self.evidence.mkdir(parents=True, exist_ok=True)
        json_write(self.evidence / name, value)

    def test_two_isolated_daemons_transfer_verify_and_fail_closed(self) -> None:
        br = self.lock["build_result"]
        oci = br["oci_export"]
        image_id = br["image_id"]
        target_name = Path(oci["path"]).name
        tmp_root = Path(
            tempfile.mkdtemp(prefix="agent06-oci-transfer-", dir=TMP_BASE)
        )
        summary: dict[str, object] = {
            "schema_version": "1.0",
            "kind": "zankouria.builder-image.docker-transfer-test",
            "scope": {
                "daemons": 2,
                "isolated_execution_environments": 2,
                "physical_hosts": 1,
                "virtual_machines": 0,
                "isolation": (
                    "dos instancias dockerd efímeras secuenciales en el mismo host, "
                    "con data-root/exec-root/socket Unix y namespaces user/mount/net/pid "
                    "propios; no es transferencia entre máquinas ni VMs"
                ),
            },
            "started_archive": str(self.archive),
            "started_archive_sha256": sha256_file(self.archive),
            "lock": {
                "path": str(LOCK_PATH),
                "image_id": image_id,
                "config_digest": oci["config_digest"],
                "manifest_digest": oci["manifest_digest"],
                "layers": br["layers"],
                "platform": self.lock["image"]["platform"],
                "published": br["published"],
                "local_only": br["local_only"],
            },
            "steps": {},
        }
        try:
            # Protocol stage at origin before any daemon starts.
            origin_inbound = tmp_root / "origin-inbound"
            stage_report_path = tmp_root / "stage-origin-report.json"
            stage = subprocess.run(
                [
                    sys.executable,
                    str(TRANSFER),
                    "stage",
                    "--archive",
                    str(self.archive),
                    "--dest",
                    str(origin_inbound),
                    "--report",
                    str(stage_report_path),
                ],
                text=True,
                capture_output=True,
            )
            (tmp_root / "stage-origin.stderr.log").write_text(stage.stderr, encoding="utf-8")
            self.assertEqual(stage.returncode, 0, stage.stderr[-2000:])
            stage_report = json_load(stage_report_path)
            staged_tar = Path(stage_report["staged_archive"])
            sidecar = Path(stage_report["sidecar"])
            self.assertEqual(staged_tar.name, target_name)
            self.assertEqual(sha256_file(staged_tar), oci["sha256"])
            self.assertEqual(sidecar.read_text(encoding="utf-8"), f"{oci['sha256']}  {target_name}\n")
            self.assertFalse(stage_report["published"])
            summary["steps"]["stage_origin"] = {
                "rc": 0,
                "report": str(stage_report_path),
                "staged_archive": str(staged_tar),
                "sidecar": str(sidecar),
                "sha256": sha256_file(staged_tar),
                "sidecar_sha256": sha256_file(sidecar),
            }
            self._write_evidence_json("stage-origin-report.json", stage_report)
            self._save_evidence(tmp_root / "stage-origin.stderr.log", "stage-origin.stderr.log")

            # Phase 1: origin isolated daemon.
            origin_out = tmp_root / "origin-out"
            origin_base = tmp_root / "origin-base"
            origin_script = self._phase_script(tmp_root, "origin", origin_out, staged_tar)
            origin_run = subprocess.run(
                ["bash", str(HARNESS), str(origin_base), str(origin_script)],
                text=True,
                capture_output=True,
            )
            for name, text in (("stdout", origin_run.stdout), ("stderr", origin_run.stderr)):
                (tmp_root / f"origin-harness.{name}.log").write_text(text, encoding="utf-8")
                self._save_evidence(
                    tmp_root / f"origin-harness.{name}.log", f"origin-harness.{name}.log"
                )
            if (origin_base / "run" / "dockerd.log").is_file():
                self._save_evidence(origin_base / "run" / "dockerd.log", "origin-dockerd.log")
            self._save_evidence(origin_out, "origin")
            summary["steps"]["origin"] = {
                "rc": origin_run.returncode,
                "phase_result": str(origin_out / "phase-result.json"),
            }
            if origin_run.returncode != 0:
                self.fail(
                    "fase origin aislada falló: "
                    + origin_run.stderr[-3000:]
                    + "\nstdout: "
                    + origin_run.stdout[-1000:]
                )
            origin_result = json_load(origin_out / "phase-result.json")
            self.assertTrue(origin_result["ok"])
            self.assertNotEqual(origin_result["daemon_info"], "")
            self.assertTrue(origin_result["daemon_info"].endswith(f"root={origin_base}/data"))
            self.assertEqual(origin_result["tar_sha256"], oci["sha256"])

            # Normal transport copy (cp) of archive + sidecar to consumer inbound,
            # checked with the sidecar via sha256sum -c.
            consumer_inbound = tmp_root / "consumer-inbound"
            consumer_inbound.mkdir(parents=True, exist_ok=True)
            consumer_tar = consumer_inbound / target_name
            consumer_sidecar = consumer_inbound / (target_name + ".sha256")
            cp_tar = subprocess.run(
                ["cp", "--", str(staged_tar), str(consumer_tar)],
                text=True,
                capture_output=True,
            )
            cp_sidecar = subprocess.run(
                ["cp", "--", str(sidecar), str(consumer_sidecar)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(cp_tar.returncode, 0, cp_tar.stderr)
            self.assertEqual(cp_sidecar.returncode, 0, cp_sidecar.stderr)
            check = subprocess.run(
                ["sha256sum", "-c", consumer_sidecar.name],
                cwd=str(consumer_inbound),
                text=True,
                capture_output=True,
            )
            transport_log = (
                f"cp_tar_rc={cp_tar.returncode}\n"
                f"cp_sidecar_rc={cp_sidecar.returncode}\n"
                f"sha256sum_check_rc={check.returncode}\n"
                f"{check.stdout}{check.stderr}"
            )
            (tmp_root / "transport-check.log").write_text(transport_log, encoding="utf-8")
            self._save_evidence(tmp_root / "transport-check.log", "transport-check.log")
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
            self.assertEqual(sha256_file(consumer_tar), oci["sha256"])
            self.assertEqual(sha256_file(consumer_tar), sha256_file(staged_tar))
            summary["steps"]["transport_copy"] = {
                "cp_tar_rc": cp_tar.returncode,
                "cp_sidecar_rc": cp_sidecar.returncode,
                "sha256sum_check_rc": check.returncode,
                "sha256sum_check_stdout": check.stdout.strip(),
                "consumer_tar_sha256": sha256_file(consumer_tar),
                "size_bytes": consumer_tar.stat().st_size,
            }
            self._write_evidence_json("transport-check.json", summary["steps"]["transport_copy"])

            # Free origin daemon data-root and staged copy before the consumer
            # daemon starts (same host, sequential independent daemons).
            shutil.rmtree(origin_base, ignore_errors=True)
            staged_tar.unlink()
            sidecar.unlink()
            origin_inbound.rmdir()

            # Phase 2: consumer isolated daemon (fresh data-root/socket/namespaces).
            consumer_out = tmp_root / "consumer-out"
            consumer_base = tmp_root / "consumer-base"
            consumer_script = self._phase_script(
                tmp_root, "consumer", consumer_out, consumer_tar
            )
            consumer_run = subprocess.run(
                ["bash", str(HARNESS), str(consumer_base), str(consumer_script)],
                text=True,
                capture_output=True,
            )
            for name, text in (("stdout", consumer_run.stdout), ("stderr", consumer_run.stderr)):
                (tmp_root / f"consumer-harness.{name}.log").write_text(text, encoding="utf-8")
                self._save_evidence(
                    tmp_root / f"consumer-harness.{name}.log", f"consumer-harness.{name}.log"
                )
            if (consumer_base / "run" / "dockerd.log").is_file():
                self._save_evidence(consumer_base / "run" / "dockerd.log", "consumer-dockerd.log")
            self._save_evidence(consumer_out, "consumer")
            summary["steps"]["consumer"] = {
                "rc": consumer_run.returncode,
                "phase_result": str(consumer_out / "phase-result.json"),
            }
            if consumer_run.returncode != 0:
                self.fail(
                    "fase consumer aislada falló: "
                    + consumer_run.stderr[-3000:]
                    + "\nstdout: "
                    + consumer_run.stdout[-1000:]
                )
            consumer_result = json_load(consumer_out / "phase-result.json")
            self.assertTrue(consumer_result["ok"])
            self.assertNotEqual(consumer_result["daemon_info"], "")
            self.assertTrue(consumer_result["daemon_info"].endswith(f"root={consumer_base}/data"))
            self.assertNotEqual(consumer_result["daemon_info"], origin_result["daemon_info"])

            # Independent assertions across the two isolated daemons.
            self.assertEqual(origin_result["identity"], consumer_result["identity"])
            self.assertEqual(origin_result["identity"]["id"], image_id)
            self.assertEqual(consumer_result["identity"]["id"], image_id)
            self.assertEqual(
                origin_result["reports"]["runtime_probe"],
                consumer_result["reports"]["runtime_probe"],
            )
            self.assertEqual(
                origin_result["reports"]["locked_by"], image_id
            )
            self.assertEqual(
                consumer_result["reports"]["locked_by"], image_id
            )
            self.assertEqual(
                origin_result["reports"]["oci_archive"]["sha256"], oci["sha256"]
            )
            self.assertEqual(
                consumer_result["reports"]["oci_archive"]["sha256"], oci["sha256"]
            )
            self.assertEqual(
                origin_result["reports"]["oci_archive"]["layers"], br["layers"]
            )
            self.assertEqual(
                consumer_result["reports"]["oci_archive"]["config_digest"],
                oci["config_digest"],
            )
            self.assertFalse(consumer_result["tag_absent"]["binding"]["present"])
            self.assertFalse(
                consumer_result["tag_absent"]["binding"]["used_as_identity"]
            )
            self.assertEqual(
                consumer_result["tag_absent"]["locked_image_ref"], image_id
            )
            self.assertEqual(
                consumer_result["tag_conflict"]["foreign_id"] != image_id, True
            )
            self.assertNotEqual(consumer_result["tag_conflict"]["transfer_rc"], 0)
            self.assertIn(
                "tag local conflictivo",
                consumer_result["tag_conflict"]["transfer_stderr"],
            )
            self.assertNotEqual(consumer_result["tag_conflict"]["existing_verify_rc"], 0)
            self.assertTrue(consumer_result["tag_conflict"]["verify_by_id_ok"])
            self.assertNotEqual(consumer_result["tampered"]["transfer_archive_rc"], 0)
            self.assertNotEqual(consumer_result["tampered"]["existing_verify_rc"], 0)
            self.assertNotEqual(consumer_result["tampered"]["transfer_verify_rc"], 0)
            self.assertIn(
                "tamaño del archivo OCI no coincide",
                consumer_result["tampered"]["transfer_archive_stderr"],
            )

            summary["ok"] = True
            summary["results"] = {
                "origin_identity": origin_result["identity"],
                "consumer_identity": consumer_result["identity"],
                "runtime_probe_equal_origin_consumer": True,
                "origin_oci": origin_result["reports"]["oci_archive"],
                "consumer_oci": consumer_result["reports"]["oci_archive"],
                "tag_absent": consumer_result["tag_absent"],
                "tag_conflict": consumer_result["tag_conflict"],
                "tampered_archive": consumer_result["tampered"],
                "verify_image_reports_present": True,
                "transfer_verify_reports_present": True,
            }
            self._write_evidence_json("transfer-test-summary.json", summary)
        except BaseException as exc:
            summary["ok"] = False
            summary["error"] = f"{type(exc).__name__}: {exc}"
            self._write_evidence_json("transfer-test-summary.json", summary)
            raise
        finally:
            shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(worker_main(sys.argv))
