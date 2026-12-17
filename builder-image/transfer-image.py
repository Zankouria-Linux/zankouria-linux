#!/usr/bin/env python3
"""Local, verifiable transfer helper for the locked Zankouria builder image.

The lock committed in Git is the authority. This helper:
  - verifies an OCI/docker-save archive against the lock (SHA-256, OCI manifest,
    config, layers, platform, base/definition labels and builder lock);
  - stages the archive atomically to a destination directory with a sha256sum
    sidecar, without overwriting an existing versioned artifact;
  - verifies an imported local Docker image by immutable config digest (never
    by tag as identity) and runs the locked runtime toolchain probe.

It never uses the network, pushes to a registry, creates releases or touches
keys. A local tag is only an advisory binding and a conflicting tag fails
closed.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERIFY_PATH = HERE / "verify-image.py"


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "zankouria_builder_verify_image", VERIFY_PATH
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"no se pudo cargar {VERIFY_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


V = _load_verifier()


def fail(message: str) -> None:
    V.fail(message)


def require_lock_file() -> None:
    if not V.LOCK_PATH.is_file() or V.LOCK_PATH.is_symlink():
        fail(f"lock ausente o no es archivo regular (no symlink): {V.LOCK_PATH}")


def lock_sha256() -> str:
    return V.sha256_file(V.LOCK_PATH)


def verify_archive_core(archive_path: str | Path) -> dict:
    require_lock_file()
    lock = V.load_lock()
    static = V.verify_static(lock)
    archive = Path(archive_path)
    oci_summary = V.verify_oci_archive(lock, static["definition_sha256"], archive)
    return {"lock": lock, "static": static, "oci": oci_summary}


def archive_report(core: dict, archive_path: Path, mode: str) -> dict:
    lock = core["lock"]
    static = core["static"]
    oci = core["oci"]
    return {
        "schema_version": "1.0",
        "kind": "zankouria.builder-image.transfer-verification",
        "ok": True,
        "mode": mode,
        "published": False,
        "distribution": "local-oci-archive",
        "lock": {
            "path": str(V.LOCK_PATH),
            "sha256": lock_sha256(),
            "definition_sha256": static["definition_sha256"],
            "base_digest": lock["base_image"]["digest"],
        },
        "image": {
            "name": lock["image"]["name"],
            "version": lock["image"]["version"],
            "tag": lock["image"]["tag"],
            "platform": lock["image"]["platform"],
            "image_id": lock["build_result"]["image_id"],
            "config_digest": lock["build_result"]["oci_export"]["config_digest"],
            "manifest_digest": lock["build_result"]["oci_export"]["manifest_digest"],
            "layers": lock["build_result"]["layers"],
        },
        "oci_archive": oci,
    }


def verify_archive(archive_path: str | Path) -> dict:
    core = verify_archive_core(archive_path)
    return archive_report(core, Path(archive_path), "archive-only")


def inspect_local_ref_optional(ref: str) -> dict | None:
    try:
        res = subprocess.run(
            ["docker", "image", "inspect", ref],
            capture_output=True,
            text=True,
            timeout=60,
        )
    except FileNotFoundError:
        fail("docker no está instalado")
    except subprocess.TimeoutExpired:
        fail(f"docker image inspect agotó el tiempo para {ref}")
    if res.returncode != 0:
        return None
    try:
        data = json.loads(res.stdout)
    except Exception as exc:
        fail(f"docker image inspect devolvió JSON inválido para {ref}: {exc}")
    if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], dict):
        fail(f"docker image inspect devolvió un JSON inesperado para {ref}")
    return data[0]


def check_tag_binding(lock: dict, image_id: str) -> dict:
    tag = lock["image"]["tag"]
    inspected = inspect_local_ref_optional(tag)
    if inspected is None:
        return {
            "tag": tag,
            "present": False,
            "bound_to_locked_digest": False,
            "used_as_identity": False,
            "ok": True,
        }
    tag_id = inspected.get("Id")
    if tag_id != image_id:
        fail(
            f"tag local conflictivo {tag!r}: apunta a {tag_id!r} en lugar de "
            f"{image_id!r}; la identidad se resuelve por config digest y no por tag"
        )
    return {
        "tag": tag,
        "present": True,
        "bound_to_locked_digest": True,
        "used_as_identity": False,
        "ok": True,
    }


def verify_transferred_image(archive_path: str | Path) -> dict:
    core = verify_archive_core(archive_path)
    lock = core["lock"]
    definition_sha = core["static"]["definition_sha256"]
    image_id = lock["build_result"]["image_id"]
    oci = lock["build_result"]["oci_export"]
    if oci["config_digest"] != image_id:
        fail("lock alterado: config_digest != image_id")

    # Digest/ID is the identity: always inspect and run by image_id, never by tag.
    locked = V.verify_locked_local_image(
        lock,
        definition_sha,
        image_ref=image_id,
        oci_archive=None,
    )
    if locked.get("image_ref") != image_id or locked.get("image_id") != image_id:
        fail("la verificación local no usó la identidad inmutable por digest")
    if locked.get("config_digest") != oci["config_digest"]:
        fail("config digest de la imagen local no coincide con el archivo OCI")
    if locked.get("manifest_digest") != oci["manifest_digest"]:
        fail("manifest digest de la imagen local no coincide con el lock")
    tag_binding = check_tag_binding(lock, image_id)

    report = archive_report(core, Path(archive_path), "transferred-image")
    report.update(
        {
            "identity_priority": "config-digest",
            "tag_policy": "advisory-never-identity",
            "tag_binding": tag_binding,
            "locked_local_image": locked,
            "toolchain_runtime_verified": True,
        }
    )
    return report


def stage_archive(source: str | Path, dest_dir: str | Path) -> dict:
    core = verify_archive_core(source)
    lock = core["lock"]
    definition_sha = core["static"]["definition_sha256"]
    oci_lock = lock["build_result"]["oci_export"]
    source_path = Path(source)
    if source_path.is_symlink() or not source_path.is_file():
        fail(f"archivo OCI no es archivo regular (no symlink): {source_path}")

    target_name = Path(oci_lock["path"]).name
    if not target_name or target_name in (".", "..") or not V.SAFE_NAME.fullmatch(target_name):
        fail(f"nombre de archivo OCI inseguro en el lock: {target_name!r}")
    dest = Path(dest_dir)
    if dest.exists() and (dest.is_symlink() or not dest.is_dir()):
        fail(f"destino de transferencia inválido (debe ser directorio no symlink): {dest}")
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / target_name
    sidecar = dest / (target_name + ".sha256")
    if target.exists() or target.is_symlink() or sidecar.exists() or sidecar.is_symlink():
        fail(
            f"el artefacto versionado ya existe en {dest} (no se sobrescribe): {target_name}"
        )

    fd, tmp_name = tempfile.mkstemp(prefix=f".{target_name}.tmp.", dir=dest)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as out_handle, source_path.open("rb") as in_handle:
            while True:
                chunk = in_handle.read(1 << 20)
                if not chunk:
                    break
                out_handle.write(chunk)
            out_handle.flush()
            os.fsync(out_handle.fileno())
        staged_oci = V.verify_oci_archive(lock, definition_sha, tmp_path)
        if staged_oci["sha256"] != core["oci"]["sha256"]:
            fail("el archivo copiado no conserva el SHA-256 verificado del origen")
        side_tmp = dest / f".{target_name}.sha256.tmp.{os.getpid()}"
        side_tmp.write_text(f"{staged_oci['sha256']}  {target_name}\n", encoding="utf-8")
        os.replace(tmp_path, target)
        os.replace(side_tmp, sidecar)
    except Exception:
        for path in (tmp_path, dest / f".{target_name}.sha256.tmp.{os.getpid()}"):
            try:
                path.unlink()
            except FileNotFoundError:
                pass
        raise

    report = archive_report(core, target, "stage")
    report.update(
        {
            "source_archive": str(source_path.resolve()),
            "staged_archive": str(target.resolve()),
            "sidecar": str(sidecar.resolve()),
            "sidecar_sha256_line": f"{staged_oci['sha256']}  {target_name}",
        }
    )
    return report


def write_report(report: dict, report_path: str | None) -> None:
    if report_path:
        Path(report_path).write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_stage = sub.add_parser("stage", help="verify and stage an OCI archive locally")
    p_stage.add_argument("--archive", required=True, help="source OCI/docker-save archive")
    p_stage.add_argument("--dest", required=True, help="destination directory (new artifact)")
    p_stage.add_argument("--report", help="write JSON report to this path")

    p_verify_archive = sub.add_parser(
        "verify-archive", help="verify an OCI archive against the lock (offline, no Docker)"
    )
    p_verify_archive.add_argument("--archive", required=True, help="OCI/docker-save archive")
    p_verify_archive.add_argument("--report", help="write JSON report to this path")

    p_verify = sub.add_parser(
        "verify",
        help="verify archive and imported Docker image by config digest (runtime toolchain probe)",
    )
    p_verify.add_argument("--archive", required=True, help="OCI/docker-save archive")
    p_verify.add_argument("--report", help="write JSON report to this path")

    args = parser.parse_args(argv)
    try:
        if args.command == "stage":
            report = stage_archive(args.archive, args.dest)
        elif args.command == "verify-archive":
            report = verify_archive(args.archive)
        else:
            report = verify_transferred_image(args.archive)
        write_report(report, args.report)
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    except V.VerifyError as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
