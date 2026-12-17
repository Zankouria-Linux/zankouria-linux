#!/usr/bin/env python3
"""Static/hosted-safe tests for local builder-image distribution and verification.

These tests use small synthetic OCI archives and temporary copies of the
builder-image directory. They never run Docker, build images, use the network,
touch keys or modify the repository lock.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILDER = ROOT / "builder-image"
TMP_BASE = "/tmp/opencode" if Path("/tmp/opencode").is_dir() else None


def sha256_bytes(data: bytes) -> str:
    import hashlib

    return hashlib.sha256(data).hexdigest()


def canonical_json(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")




class SyntheticBuilder:
    def __init__(self, root: Path):
        self.root = root
        self.builder = root / "builder-image"
        shutil.copytree(
            BUILDER,
            self.builder,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        self.lock_path = self.builder / "builder-image.lock.json"
        self.lock = json.loads(self.lock_path.read_text(encoding="utf-8"))
        self.archive = root / "synthetic-oci.tar"
        self.write_oci()

    def write_oci(
        self,
        *,
        arch: str = "amd64",
        tamper_layer: bool = False,
        base_label: str | None = None,
        definition_label: str | None = None,
    ) -> None:
        import io
        import tarfile

        lock = self.lock
        definition = lock["definition"]["definition_sha256"]
        layer = (
            b"synthetic layer bytes\n"
            if not tamper_layer
            else b"synthetic layer bytez\n"
        )
        layer_hex = sha256_bytes(layer)
        labels = {
            "org.zankouria.builder-image.name": lock["image"]["name"],
            "org.zankouria.builder-image.version": lock["image"]["version"],
            "org.zankouria.builder-image.experimental": "true",
            "org.zankouria.builder-image.release-ready": "false",
            "org.zankouria.builder-image.base-digest": (
                base_label if base_label is not None else lock["base_image"]["digest"]
            ),
            "org.zankouria.builder-image.snapshot-id": lock["snapshot"][
                "arch_snapshot_id"
            ],
            "org.zankouria.builder-image.definition-sha256": (
                definition_label if definition_label is not None else definition
            ),
        }
        config = {
            "architecture": arch,
            "os": "linux",
            "created": lock["build_result"]["created"],
            "config": {
                "User": "root",
                "Labels": labels,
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
        config_raw = canonical_json(config)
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
        manifest_raw = canonical_json(manifest)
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
            "index.json": canonical_json(index),
            "manifest.json": canonical_json(docker_manifest),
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
        br["oci_export"].update(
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
        self.lock_path.write_text(
            json.dumps(lock, indent=2) + "\n", encoding="utf-8"
        )

    def write_lock(self) -> None:
        self.lock_path.write_text(
            json.dumps(self.lock, indent=2) + "\n", encoding="utf-8"
        )

    def read_members(self) -> dict[str, bytes]:
        import tarfile

        with tarfile.open(self.archive, "r:") as tar:
            members: dict[str, bytes] = {}
            for member in tar.getmembers():
                if member.isfile():
                    handle = tar.extractfile(member)
                    assert handle is not None
                    members[member.name] = handle.read()
            return members

    def lock_current_archive(self) -> None:
        archive_bytes = self.archive.read_bytes()
        oci = self.lock["build_result"]["oci_export"]
        oci["sha256"] = sha256_bytes(archive_bytes)
        oci["size_bytes"] = len(archive_bytes)
        self.write_lock()

    def write_members(self, files: dict[str, bytes]) -> None:
        import tarfile

        with tarfile.open(self.archive, "w") as tar:
            for name, data in sorted(files.items()):
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        self.lock_current_archive()

    def set_archive_bytes(self, data: bytes) -> None:
        self.archive.write_bytes(data)
        self.lock_current_archive()

    def rewrite_members(self, mutate) -> None:
        files = self.read_members()
        mutate(files)
        self.write_members(files)

    def run(self, *args: str):
        return subprocess.run(
            [sys.executable, str(self.builder / "transfer-image.py"), *args],
            text=True,
            capture_output=True,
        )

    def load_module(self):
        spec = importlib.util.spec_from_file_location(
            "zankouria_transfer_image_test", self.builder / "transfer-image.py"
        )
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


class TransferImageCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="zkdist-", dir=TMP_BASE)
        self.root = Path(self._tmp.name)
        self.s = SyntheticBuilder(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_stage_copies_immutable_archive_and_writes_sidecar(self) -> None:
        dest = self.root / "inbound"
        report_path = self.root / "stage-report.json"
        result = self.s.run(
            "stage", "--archive", str(self.s.archive), "--dest", str(dest),
            "--report", str(report_path),
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        report = json.loads(result.stdout)
        self.assertTrue(report["ok"])
        self.assertEqual(report["mode"], "stage")
        self.assertFalse(report["published"])
        target = Path(report["staged_archive"])
        self.assertEqual(target.name, "zankouria-builder-2026-12-16-v1.docker-archive.tar")
        self.assertEqual(target.read_bytes(), self.s.archive.read_bytes())
        sidecar = Path(report["sidecar"])
        expected_line = f"{report['oci_archive']['sha256']}  {target.name}\n"
        self.assertEqual(sidecar.read_text(encoding="utf-8"), expected_line)
        self.assertEqual(
            report["lock"]["definition_sha256"],
            self.s.lock["definition"]["definition_sha256"],
        )
        self.assertEqual(
            report["lock"]["base_digest"],
            self.s.lock["base_image"]["digest"],
        )
        self.assertEqual(json.loads(report_path.read_text(encoding="utf-8")), report)

        # Versioned artifacts are immutable: a second stage must fail closed.
        again = self.s.run("stage", "--archive", str(self.s.archive), "--dest", str(dest))
        self.assertNotEqual(again.returncode, 0)
        self.assertIn("no se sobrescribe", again.stderr)

    def test_stage_and_verify_archive_fail_closed_on_bad_inputs(self) -> None:
        missing = self.s.run(
            "verify-archive", "--archive", str(self.root / "missing.tar")
        )
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("OCI inexistente", missing.stderr)

        tampered = self.root / "tampered.tar"
        tampered.write_bytes(self.s.archive.read_bytes() + b"x")
        bad = self.s.run("verify-archive", "--archive", str(tampered))
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("OCI no coincide", bad.stderr)

        bad_dest = self.root / "dest-tampered"
        bad = self.s.run("stage", "--archive", str(tampered), "--dest", str(bad_dest))
        self.assertNotEqual(bad.returncode, 0)
        self.assertFalse(
            (bad_dest / "zankouria-builder-2026-12-16-v1.docker-archive.tar").exists()
        )

        symlink = self.root / "link.tar"
        symlink.symlink_to(self.s.archive)
        dest = self.root / "dest-symlink"
        bad = self.s.run("stage", "--archive", str(symlink), "--dest", str(dest))
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("no symlink", bad.stderr)
        self.assertFalse((dest / "zankouria-builder-2026-12-16-v1.docker-archive.tar").exists())

        bad_lock = json.loads(self.s.lock_path.read_text(encoding="utf-8"))
        bad_lock["build_result"]["definition_artifacts"]["verify_image_py_sha256"] = "0" * 64
        self.s.lock_path.write_text(
            json.dumps(bad_lock, indent=2) + "\n", encoding="utf-8"
        )
        altered = self.s.run("verify-archive", "--archive", str(self.s.archive))
        self.assertNotEqual(altered.returncode, 0)
        self.assertIn("lock alterado", altered.stderr)

    def reset(self) -> None:
        self._tmp.cleanup()
        self._tmp = tempfile.TemporaryDirectory(prefix="zkdist-", dir=TMP_BASE)
        self.root = Path(self._tmp.name)
        self.s = SyntheticBuilder(self.root)

    def test_verify_archive_reports_lock_digests_layers_and_platform(self) -> None:
        report_path = self.root / "verify-archive-report.json"
        result = self.s.run(
            "verify-archive",
            "--archive",
            str(self.s.archive),
            "--report",
            str(report_path),
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(json.loads(report_path.read_text(encoding="utf-8")), report)
        self.assertTrue(report["ok"])
        self.assertEqual(report["mode"], "archive-only")
        self.assertFalse(report["published"])
        self.assertEqual(report["distribution"], "local-oci-archive")
        lock = self.s.lock
        lock_oci = lock["build_result"]["oci_export"]
        oci = report["oci_archive"]
        self.assertTrue(oci["ok"])
        self.assertEqual(oci["sha256"], lock_oci["sha256"])
        self.assertEqual(oci["size_bytes"], lock_oci["size_bytes"])
        self.assertEqual(oci["layout_version"], "1.0.0")
        self.assertEqual(oci["platform"], "linux/amd64")
        self.assertEqual(oci["manifest_digest"], lock_oci["manifest_digest"])
        self.assertEqual(oci["manifest_size"], lock_oci["manifest_size"])
        self.assertEqual(oci["config_digest"], lock_oci["config_digest"])
        self.assertEqual(oci["config_digest"], lock["build_result"]["image_id"])
        self.assertEqual(oci["config_size"], lock_oci["config_size"])
        self.assertEqual(oci["layers"], lock["build_result"]["layers"])
        self.assertTrue(oci["local_only"])
        self.assertFalse(oci["published"])
        self.assertEqual(report["image"]["image_id"], oci["config_digest"])
        self.assertEqual(report["image"]["manifest_digest"], oci["manifest_digest"])
        self.assertEqual(report["image"]["layers"], oci["layers"])
        self.assertEqual(
            report["lock"]["definition_sha256"],
            lock["definition"]["definition_sha256"],
        )
        self.assertEqual(report["lock"]["base_digest"], lock["base_image"]["digest"])
        self.assertEqual(report["lock"]["sha256"], sha256_bytes(self.s.lock_path.read_bytes()))

    def test_truncated_corrupt_and_invalid_layout_archives_rejected(self) -> None:
        def invalid_layout(files):
            files["oci-layout"] = b'{"imageLayoutVersion":"0.9.0"}'

        cases = (
            (
                "truncated",
                lambda: self.s.archive.write_bytes(self.s.archive.read_bytes()[:100]),
                "tamaño del archivo OCI no coincide",
            ),
            (
                "corrupt-not-tar",
                lambda: self.s.set_archive_bytes(b"not-a-tar-archive-bytes" * 8),
                "archivo OCI inválido/no tar",
            ),
            (
                "invalid-layout",
                lambda: self.s.rewrite_members(invalid_layout),
                "oci-layout inesperado",
            ),
            (
                "missing-index",
                lambda: self.s.rewrite_members(lambda files: files.pop("index.json")),
                "falta miembro obligatorio index.json",
            ),
        )
        for name, mutate, needle in cases:
            with self.subTest(case=name):
                self.reset()
                mutate()
                result = self.s.run("verify-archive", "--archive", str(self.s.archive))
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn(needle, result.stderr)

    def test_altered_manifest_config_layer_and_docker_manifest_rejected(self) -> None:
        lock_oci = self.s.lock["build_result"]["oci_export"]

        def mutate_blob(files, digest: str, suffix: bytes = b" ") -> None:
            name = "blobs/sha256/" + digest.split(":", 1)[1]
            files[name] = files[name] + suffix

        def alter_index_manifest(files) -> None:
            index = json.loads(files["index.json"].decode("utf-8"))
            index["manifests"][0]["digest"] = "sha256:" + "0" * 64
            files["index.json"] = canonical_json(index)

        def alter_docker_repo_tag(files) -> None:
            manifest = json.loads(files["manifest.json"].decode("utf-8"))
            manifest[0]["RepoTags"] = ["zankouria-builder:foreign"]
            files["manifest.json"] = canonical_json(manifest)

        def alter_layer_same_size(files) -> None:
            name = "blobs/sha256/" + lock_oci["layer_descriptors"][0]["digest"].split(":", 1)[1]
            data = files[name]
            replacement = b"X" if data[-1:] != b"X" else b"Y"
            files[name] = data[:-1] + replacement

        cases = (
            (
                "manifest-blob-digest",
                lambda: self.s.rewrite_members(
                    lambda files: mutate_blob(files, lock_oci["manifest_digest"])
                ),
                "blob de manifiesto",
            ),
            (
                "index-manifest-digest",
                lambda: self.s.rewrite_members(alter_index_manifest),
                "index.json manifest[digest]",
            ),
            (
                "config-blob-digest",
                lambda: self.s.rewrite_members(
                    lambda files: mutate_blob(files, lock_oci["config_digest"])
                ),
                "blob de config",
            ),
            (
                "layer-blob-digest",
                lambda: self.s.rewrite_members(alter_layer_same_size),
                "SHA-256 de capa",
            ),
            (
                "docker-manifest-repo-tag",
                lambda: self.s.rewrite_members(alter_docker_repo_tag),
                "manifest.json RepoTags",
            ),
        )
        for name, mutate, needle in cases:
            with self.subTest(case=name):
                self.reset()
                mutate()
                result = self.s.run("verify-archive", "--archive", str(self.s.archive))
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn(needle, result.stderr)

    def test_lock_builder_tampering_rejected(self) -> None:
        cases = (
            (
                "config-digest-mismatch",
                lambda lock: lock["build_result"]["oci_export"].__setitem__(
                    "config_digest", "sha256:" + "0" * 64
                ),
            ),
            (
                "invalid-manifest-digest",
                lambda lock: lock["build_result"]["oci_export"].__setitem__(
                    "manifest_digest", "sha256:not-a-digest"
                ),
            ),
            (
                "empty-layers",
                lambda lock: lock["build_result"].__setitem__("layers", []),
            ),
            (
                "tampered-verifier-artifact",
                lambda lock: lock["build_result"]["definition_artifacts"].__setitem__(
                    "verify_image_py_sha256", "0" * 64
                ),
            ),
        )
        for name, mutate in cases:
            with self.subTest(case=name):
                self.reset()
                mutate(self.s.lock)
                self.s.write_lock()
                result = self.s.run("verify-archive", "--archive", str(self.s.archive))
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn("lock alterado", result.stderr)

    def test_wrong_platform_or_base_or_definition_label_rejected(self) -> None:
        cases = (
            ({"arch": "arm64"}, "plataforma"),
            ({"base_label": "sha256:" + "0" * 64}, "base-digest"),
            ({"definition_label": "0" * 64}, "definition-sha256"),
        )
        for kwargs, needle in cases:
            with self.subTest(needle=needle):
                self._tmp.cleanup()
                self._tmp = tempfile.TemporaryDirectory(prefix="zkdist-", dir=TMP_BASE)
                self.root = Path(self._tmp.name)
                self.s = SyntheticBuilder(self.root)
                self.s.write_oci(**kwargs)
                result = self.s.run("verify-archive", "--archive", str(self.s.archive))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(needle, result.stderr)


class TransferImageDigestIdentityTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="zkdist-id-", dir=TMP_BASE)
        self.root = Path(self._tmp.name)
        self.s = SyntheticBuilder(self.root)
        self.mod = self.s.load_module()
        self.image_id = self.s.lock["build_result"]["image_id"]
        self.calls: list[str] = []

        def fake_locked(lock, definition_sha, image_ref=None, oci_archive=None):
            self.calls.append(image_ref)
            return {
                "ok": True,
                "mode": "locked-local-image",
                "image_ref": image_ref,
                "image_id": lock["build_result"]["image_id"],
                "config_digest": lock["build_result"]["oci_export"]["config_digest"],
                "manifest_digest": lock["build_result"]["oci_export"]["manifest_digest"],
                "definition_sha256": definition_sha,
                "platform": lock["image"]["platform"],
                "layers": lock["build_result"]["layers"],
                "runtime_probe": {"ok": True},
            }

        self.fake_locked = fake_locked
        self.mod.V.verify_locked_local_image = fake_locked

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_verification_uses_config_digest_and_allows_absent_tag(self) -> None:
        self.mod.inspect_local_ref_optional = lambda ref: None
        report = self.mod.verify_transferred_image(self.s.archive)
        self.assertTrue(report["ok"])
        self.assertEqual(report["mode"], "transferred-image")
        self.assertEqual(report["identity_priority"], "config-digest")
        self.assertEqual(self.calls, [self.image_id])
        self.assertFalse(report["tag_binding"]["present"])
        self.assertFalse(report["tag_binding"]["used_as_identity"])
        self.assertTrue(report["tag_binding"]["ok"])

    def test_matching_tag_is_advisory_not_identity(self) -> None:
        self.mod.inspect_local_ref_optional = lambda ref: {"Id": self.image_id}
        report = self.mod.verify_transferred_image(self.s.archive)
        self.assertTrue(report["tag_binding"]["bound_to_locked_digest"])
        self.assertFalse(report["tag_binding"]["used_as_identity"])
        self.assertEqual(self.calls, [self.image_id])

    def test_conflicting_tag_fails_closed(self) -> None:
        self.mod.inspect_local_ref_optional = lambda ref: {"Id": "sha256:" + "f" * 64}
        with self.assertRaises(self.mod.V.VerifyError) as ctx:
            self.mod.verify_transferred_image(self.s.archive)
        self.assertIn("tag local conflictivo", str(ctx.exception))
        self.assertEqual(self.calls, [self.image_id])

    def test_cli_verify_fails_closed_when_locked_image_missing(self) -> None:
        self.mod.inspect_local_ref_optional = lambda ref: None

        def no_image(lock, definition_sha, image_ref=None, oci_archive=None):
            raise self.mod.V.VerifyError(
                "La imagen builder fijada no está presente localmente: "
                + str(image_ref)
            )

        self.mod.V.verify_locked_local_image = no_image
        report_path = self.root / "should-not-exist.json"
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = self.mod.main(
                ["verify", "--archive", str(self.s.archive), "--report", str(report_path)]
            )
        self.assertEqual(rc, 1)
        self.assertIn("no está presente localmente", err.getvalue())
        self.assertFalse(report_path.exists())


if __name__ == "__main__":
    unittest.main()
