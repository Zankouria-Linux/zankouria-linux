#!/usr/bin/env python3
"""Contract tests for the versioned upstream PGP key used by the package builder."""

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
KEY_FILE = ROOT / "config" / "upstream-keys" / "7FEA3DA6169C77D6.asc"
KEY_SHA256 = "bfb80be9209582d07ede75dcae05f192d21b5e52539d7131d373fcd849c1264a"
PRIMARY_FPR = "00ACD15E25A79FEE028B0EE57FEA3DA6169C77D6"
SIGNING_SUBKEY = "6D0837841C068A233F24127B14B6CC381BC256D6"


class UpstreamPgpKeyContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inner = (SCRIPTS / "build-packages-inner.sh").read_text(encoding="utf-8")
        cls.host = (SCRIPTS / "build-packages.sh").read_text(encoding="utf-8")

    def test_key_file_is_versioned_pinned_public_key(self):
        self.assertTrue(KEY_FILE.is_file(), f"falta {KEY_FILE}")
        self.assertFalse(KEY_FILE.is_symlink(), "la clave no puede ser symlink")
        data = KEY_FILE.read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), KEY_SHA256)
        self.assertIn(b"-----BEGIN PGP PUBLIC KEY BLOCK-----", data)
        self.assertNotIn(b"PRIVATE KEY", data)
        for script in (self.inner, self.host):
            self.assertIn(KEY_SHA256, script)

    def test_scripts_validate_and_import_key_in_builder_and_chroot(self):
        self.assertIn("verify_upstream_pgp_key", self.inner)
        self.assertIn('UPSTREAM_PGP_KEY_FILE="/usr/local/share/zankouria/upstream-keys/7FEA3DA6169C77D6.asc"', self.inner)
        self.assertIn(PRIMARY_FPR, self.inner)
        self.assertIn(SIGNING_SUBKEY, self.inner)
        self.assertIn('import_upstream_pgp_key "/home/builder/.gnupg" "/home/builder"', self.inner)
        self.assertIn('import_upstream_pgp_key "$copydir/build/.gnupg" "$copydir/build"', self.inner)
        self.assertIn('-v "$UPSTREAM_PGP_KEY:$UPSTREAM_PGP_KEY_CONTAINER:ro"', self.host)
        self.assertIn('UPSTREAM_PGP_KEY_SHA256="' + KEY_SHA256 + '"', self.host)
        for flag in ("--skipinteg", "SKIPPGPCHECK", "SigLevel=Never", "SigLevel = Never"):
            self.assertNotIn(flag, self.inner)
            self.assertNotIn(flag, self.host)
        for script in ("build-packages.sh", "build-packages-inner.sh"):
            proc = subprocess.run(
                ["bash", "-n", str(SCRIPTS / script)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_source_cache_is_staged_and_still_verified_by_makepkg(self):
        self.assertIn("ZANKOURIA_SOURCE_CACHE", self.host)
        self.assertIn("sources/upstream-cache", self.host)
        self.assertIn("SOURCE_CACHE", self.host)
        self.assertIn("sources/upstream-cache/", (SCRIPTS / "build-inputs.py").read_text(encoding="utf-8"))
        self.assertIn('"$SRC_STAGE/upstream-cache"', self.inner)
        self.assertIn("SRCDEST", self.inner)
        self.assertNotIn("--skipinteg", self.host)

    @unittest.skipUnless(shutil.which("gpg"), "gpg no disponible")
    def test_key_contains_expected_primary_and_signing_subkey(self):
        with tempfile.TemporaryDirectory(prefix="gpg-key-") as home:
            env = os.environ.copy()
            env["GNUPGHOME"] = home
            proc = subprocess.run(
                ["gpg", "--batch", "--with-colons", "--fingerprint", "--show-keys", str(KEY_FILE)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            fprs = re.findall(r"^fpr:+([0-9A-F]{40}):$", proc.stdout, re.MULTILINE)
            self.assertIn(PRIMARY_FPR, fprs)
            self.assertIn(SIGNING_SUBKEY, fprs)


if __name__ == "__main__":
    unittest.main()
