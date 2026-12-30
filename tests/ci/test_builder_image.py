#!/usr/bin/env python3
"""Static checks for the versioned builder-image recipe and lock.

These tests never build images, run containers, use the network or touch any
keys. They validate the committed recipe through verify-image.py's static mode
and assert the pinned base, package manifest, controlled environment and
non-root builder user declarations.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILDER = ROOT / "builder-image"
LOCK = BUILDER / "builder-image.lock.json"
CONTAINERFILE = BUILDER / "Containerfile"
PACMAN_CONF = BUILDER / "pacman.conf"
PACKAGES_SHA = BUILDER / "packages.sha256"
VERIFY = BUILDER / "verify-image.py"


def canonical_json(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


class BuilderImageRecipeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lock = json.loads(LOCK.read_text(encoding="utf-8"))
        cls.containerfile = CONTAINERFILE.read_text(encoding="utf-8")
        cls.raw_lock = LOCK.read_bytes()

    def test_static_verifier_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(VERIFY)],
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        summary = json.loads(result.stdout)
        self.assertTrue(summary["ok"])
        self.assertEqual(
            summary["definition_sha256"],
            self.lock["definition"]["definition_sha256"],
        )

    def test_from_is_pinned_by_digest_and_no_mobile_tag(self) -> None:
        base_digest = self.lock["base_image"]["digest"]
        self.assertRegex(base_digest, r"^sha256:[0-9a-f]{64}$")
        active = [
            line.strip()
            for line in self.containerfile.splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        froms = [line for line in active if line.startswith("FROM ")]
        self.assertEqual(froms, [f"FROM archlinux@{base_digest}"])
        self.assertNotIn(":latest", "\n".join(active))

    def test_definition_hash_matches_dockerfile_and_lock(self) -> None:
        definition = self.lock["definition"]
        self.assertEqual(
            definition["containerfile_sha256"],
            hashlib.sha256(CONTAINERFILE.read_bytes()).hexdigest(),
        )
        core = json.loads(json.dumps(self.lock))
        core.pop("build_result", None)
        core["definition"].pop("definition_sha256", None)
        expected = hashlib.sha256(
            CONTAINERFILE.read_bytes() + b"\n" + canonical_json(core)
        ).hexdigest()
        self.assertEqual(definition["definition_sha256"], expected)

    def test_package_manifest_pins_exact_versions_sources_and_hashes(self) -> None:
        entries = self.lock["packages"]
        by_name = {entry["name"]: entry for entry in entries}
        self.assertEqual(len(entries), len(by_name))
        self.assertNotIn("sudo", by_name)
        expected = {
            "python": "3.14.10-1",
            "pacman": "7.1.0.r9.g54d9411-4",
            "devtools": "1:1.5.3-1",
            "base-devel": "1-2",
            "dbus": "1.16.6-1",
            "namcap": "3.6.0-3",
            "btrfs-progs": "7.3-1",
            "libarchive": "3.8.11-2",
            "git": "2.56.1-1",
            "gnupg": "2.4.9-4",
            "archlinux-keyring": "20261204-1",
        }
        for name, version in expected.items():
            self.assertIn(name, by_name, name)
            self.assertEqual(by_name[name]["version"], version, name)
            self.assertRegex(by_name[name]["sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(
                by_name[name]["source_url"].startswith(
                    "https://archive.archlinux.org/packages/"
                )
            )
            self.assertRegex(by_name[name]["signature_sha256"], r"^[0-9a-f]{64}$")
        sha_lines = [
            line
            for line in PACKAGES_SHA.read_text(encoding="utf-8").splitlines()
            if line
        ]
        self.assertEqual(len(sha_lines), 2 * len(entries))
        self.assertEqual(
            self.lock["packages_sha256"]["sha256"],
            hashlib.sha256(PACKAGES_SHA.read_bytes()).hexdigest(),
        )
        self.assertRegex(
            self.lock["pacman_conf"]["sha256"],
            r"^[0-9a-f]{64}$",
        )
        self.assertEqual(
            self.lock["pacman_conf"]["sha256"],
            hashlib.sha256(PACMAN_CONF.read_bytes()).hexdigest(),
        )

    def test_controlled_environment_user_and_no_secret_material(self) -> None:
        env = self.lock["environment"]
        self.assertEqual(env["LC_ALL"], "C.UTF-8")
        self.assertEqual(env["TZ"], "UTC")
        self.assertIsInstance(env["SOURCE_DATE_EPOCH"], int)
        builder = self.lock["builder_user"]
        self.assertEqual(builder["name"], "builder")
        self.assertGreater(builder["uid"], 0)
        self.assertGreater(builder["gid"], 0)
        self.assertTrue(builder["password_locked"])
        self.assertFalse(builder["sudo_package_present"])
        for token in (
            "ENV LC_ALL=C.UTF-8",
            "TZ=UTC",
            'USER root',
            "groupadd --gid 65532 builder",
            "useradd --uid 65532",
            "passwd -l builder",
            "pacman -U --noconfirm --noprogressbar --assume-installed sudo=1.9.17.p2-7",
        ):
            self.assertIn(token, self.containerfile)
        self.assertNotIn("PRIVATE KEY", self.containerfile)
        self.assertNotIn("PRIVATE KEY", self.raw_lock.decode("utf-8"))

    def test_build_packages_requires_locked_builder_image_in_both_modes(self) -> None:
        script = (ROOT / "scripts" / "build-packages.sh").read_text(encoding="utf-8")
        self.assertNotIn("archlinux:latest", script)
        self.assertNotIn(":-archlinux", script)
        self.assertIn("--locked-local-image", script)
        self.assertIn("IMAGE_LOCK_ID", script)

    def test_private_key_detector_source_has_no_scannable_literal(self) -> None:
        marker = "BEGIN " + "PGP " + "PRIVATE KEY"
        for path in (
            CONTAINERFILE,
            LOCK,
            PACKAGES_SHA,
            PACMAN_CONF,
            VERIFY,
            BUILDER / "README.md",
            BUILDER / "build-image.sh",
        ):
            self.assertNotIn(marker, path.read_text(encoding="utf-8"), str(path))
        verify_text = VERIFY.read_text(encoding="utf-8")
        self.assertIn('b"BEGIN " + label + b" PRIVATE KEY"', verify_text)
        self.assertIn('for label in (b"PGP", b"OPENSSH", b"RSA", b"EC")', verify_text)

    def test_pacman_conf_fixed_to_archive_date(self) -> None:
        active = [
            line.strip()
            for line in PACMAN_CONF.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        text = "\n".join(active)
        self.assertIn("LocalFileSigLevel = Required", text)
        self.assertIn("RemoteFileSigLevel = Required", text)
        server = "Server = https://archive.archlinux.org/repos/2026/12/10/$repo/os/$arch"
        self.assertEqual(text.count(server), 2)
        self.assertNotRegex(text, r"\b(TrustAll|Never|Optional)\b")
        self.assertNotIn("Include", text)
        self.assertNotIn("mirrorlist", text.replace("NoExtract = etc/pacman.conf etc/pacman.d/mirrorlist", ""))


if __name__ == "__main__":
    unittest.main()
