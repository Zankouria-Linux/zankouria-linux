#!/usr/bin/env python3
"""Executable examples for dependencies.lock semantics and lock layers.

Self-contained: builds synthetic local Git repositories under a temporary
directory, uses only Python stdlib + git, does not touch the real repository,
dependencies.lock, scripts, workflows, network or containers. It codifies the
canonical input-set fingerprint (`zankouria.input-set/1`) and the administrative
vs build-relevant classification documented in docs/DEPENDENCIES_LOCK_SEMANTICS.md.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

TMP_BASE = "/tmp/opencode" if Path("/tmp/opencode").is_dir() else None
TMP_PREFIX = "zk03-lock-examples-"
GIT = shutil.which("git")


class UnsupportedEntryError(ValueError):
    """Raised fail-closed for symlinks or submodules in a build input scope."""


def canonical_fingerprint(entries: list[dict]) -> dict:
    payload = json.dumps(
        entries,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return {
        "sha256": hashlib.sha256(payload).hexdigest(),
        "entry_count": len(entries),
    }


class SyntheticRepo:
    def __init__(self) -> None:
        if not GIT:
            raise unittest.SkipTest("git no disponible")
        self._tmp = tempfile.TemporaryDirectory(prefix="zk03-repo-", dir=TMP_BASE)
        self.path = Path(self._tmp.name)
        self._run("init", "-q", "-b", "main")
        self._run("config", "user.name", "Example Author")
        self._run("config", "user.email", "example@zankouria.invalid")
        self._run("config", "commit.gpgsign", "false")

    def cleanup(self) -> None:
        self._tmp.cleanup()

    def _run(self, *args: str, env: dict | None = None) -> str:
        full_env = os.environ.copy()
        full_env.pop("GIT_DIR", None)
        full_env.pop("GIT_WORK_TREE", None)
        if env:
            full_env.update(env)
        return subprocess.check_output(
            [GIT, "-C", str(self.path), *args],
            env=full_env,
            text=True,
        ).strip()

    def write(self, rel: str, content: str | bytes, mode: int = 0o644) -> None:
        target = self.path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, str):
            content = content.encode("utf-8")
        target.write_bytes(content)
        target.chmod(mode)

    def symlink(self, rel: str, target: str) -> None:
        link = self.path / rel
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target)

    def commit(self, message: str, timestamp: int) -> str:
        self._run("add", "-A")
        env = {
            "GIT_AUTHOR_DATE": f"{timestamp} +0000",
            "GIT_COMMITTER_DATE": f"{timestamp} +0000",
        }
        self._run("commit", "-q", "-m", message, env=env)
        return self._run("rev-parse", "HEAD")

    def commit_timestamp(self, commit: str) -> int:
        return int(self._run("show", "-s", "--format=%ct", commit))

    def tree_oid(self, commit: str) -> str:
        return self._run("rev-parse", f"{commit}^{{tree}}")

    def entries(self, commit: str, predicate) -> list[dict]:
        raw = subprocess.check_output(
            [GIT, "-C", str(self.path), "ls-tree", "-r", "-z", commit],
            env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
        )
        result: list[dict] = []
        for record in raw.split(b"\0"):
            if not record:
                continue
            meta, path_b = record.split(b"\t", 1)
            mode, kind, oid = meta.decode("ascii").split(" ")
            path = path_b.decode("utf-8")
            if not predicate(path):
                continue
            if kind != "blob" or mode not in ("100644", "100755"):
                raise UnsupportedEntryError(f"{mode} {kind} {path}")
            content = subprocess.check_output(
                [GIT, "-C", str(self.path), "cat-file", "blob", oid],
                env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
            )
            result.append(
                {
                    "mode": mode,
                    "path": path,
                    "sha256": hashlib.sha256(content).hexdigest(),
                    "size_bytes": len(content),
                }
            )
        result.sort(key=lambda item: item["path"].encode("utf-8"))
        return result

    def fingerprint(self, commit: str, predicate) -> dict:
        return canonical_fingerprint(self.entries(commit, predicate))


def repo_fingerprints(repo: SyntheticRepo, commit: str, repo_kind: str) -> dict:
    if repo_kind == "packages":
        scopes = {
            "full_tree": lambda p: True,
            "pkgbuilds": lambda p: p.startswith("packages/") and p.rsplit("/", 1)[-1] == "PKGBUILD",
            "package_inputs": lambda p: p.startswith("packages/"),
            "license_inputs": lambda p: p.startswith("packages/")
            and p.rsplit("/", 1)[-1] in {"LICENSE", "NOTICE", "COPYING"},
        }
    elif repo_kind == "branding":
        scopes = {
            "full_tree": lambda p: True,
            "pkgbuilds": lambda p: p.startswith("packages/branding/")
            and p.rsplit("/", 1)[-1] == "PKGBUILD",
            "package_inputs": lambda p: p.startswith("packages/branding/"),
            "branding_assets": lambda p: p.startswith("branding/"),
            "license_inputs": lambda p: (
                p.startswith("packages/branding/") or p.startswith("branding/")
            )
            and p.rsplit("/", 1)[-1] in {"LICENSE", "NOTICE", "COPYING"},
        }
    else:
        raise AssertionError(repo_kind)
    return {name: repo.fingerprint(commit, predicate) for name, predicate in scopes.items()}


def classify_changed_scopes(old_fp: dict, new_fp: dict, repo_kind: str) -> list[str]:
    build_keys = ["pkgbuilds", "package_inputs", "license_inputs"]
    if repo_kind == "branding":
        build_keys.insert(2, "branding_assets")
    return sorted(key for key in build_keys if old_fp[key]["sha256"] != new_fp[key]["sha256"])


def package_outputs_changed(old_fp: dict, new_fp: dict) -> bool:
    return any(
        old_fp[key]["sha256"] != new_fp[key]["sha256"]
        for key in ("pkgbuilds", "package_inputs")
    )


def dependency_set(pkgbuild: str) -> list[str]:
    match = re.search(r"(?m)^depends=\((.*?)\)\s*$", pkgbuild, re.S)
    if not match:
        raise AssertionError("PKGBUILD sin depends=()")
    return sorted(re.findall(r"'([^']*)'", match.group(1)))


def default_source_date_epoch(
    pkg_repo: SyntheticRepo,
    pkg_commit: str,
    brand_repo: SyntheticRepo,
    brand_commit: str,
) -> int:
    return max(
        pkg_repo.commit_timestamp(pkg_commit),
        brand_repo.commit_timestamp(brand_commit),
    )


class DependenciesLockSemanticsExamples(unittest.TestCase):
    def setUp(self) -> None:
        if not GIT:
            self.fail("git es necesario para los ejemplos de semántica de lock")

    def make_packages_repo(self) -> tuple[SyntheticRepo, str]:
        repo = SyntheticRepo()
        self.addCleanup(repo.cleanup)
        repo.write(".github/workflows/ci.yml", "name: ci\non: push\n")
        repo.write("README.md", "# packages\n")
        repo.write("docs/policy.md", "Politica de ejemplo\n")
        repo.write("tests/unit/test_cli.py", "assert True\n")
        repo.write("tests/ci/test_existing.py", "pass\n")
        repo.write("Makefile", "test:\n\tpython3 -m unittest\n")
        repo.write(
            "packages/core/demo/PKGBUILD",
            "pkgname=demo\npkgver=0.1.0\npkgrel=1\n"
            "license=('GPL-3.0-or-later')\ndepends=()\n"
            "source=('source.txt' 'NOTICE')\n"
            "sha256sums=('aaa' 'bbb')\n",
        )
        repo.write("packages/core/demo/source.txt", "demo source\n")
        repo.write(
            "packages/core/demo/helper.sh",
            "#!/bin/sh\nexit 0\n",
            mode=0o755,
        )
        repo.write("packages/core/demo/NOTICE", "GPL-3.0-or-later\n")
        return repo, repo.commit("initial packages", 1797000000)

    def make_branding_repo(self) -> tuple[SyntheticRepo, str]:
        repo = SyntheticRepo()
        self.addCleanup(repo.cleanup)
        repo.write(".github/workflows/ci.yml", "name: ci\non: push\n")
        repo.write("README.md", "# branding\n")
        repo.write("docs/policy.md", "Politica visual\n")
        repo.write("packages/branding/theme/PKGBUILD", "sha256sums=('old')\n")
        repo.write("packages/branding/theme/theme-0.1.0.tar.gz", b"tarball-v1")
        repo.write("branding/LICENSE", "CC-BY-SA-4.0\n")
        repo.write("branding/logo.svg", "<svg>v1</svg>\n")
        repo.write("branding/export.sh", "#!/bin/sh\nexit 0\n", mode=0o755)
        return repo, repo.commit("initial branding", 1797000000)

    def test_ci_only_commit_is_administrative_but_changes_full_tree(self) -> None:
        repo, old = self.make_packages_repo()
        repo.write(".github/workflows/ci.yml", "name: ci\non: push\nconcurrency: yes\n")
        repo.write("tests/ci/test_ci_governance.py", "def test_ok(): assert True\n")
        new = repo.commit("ci: governance tests", 1797000100)
        old_fp = repo_fingerprints(repo, old, "packages")
        new_fp = repo_fingerprints(repo, new, "packages")
        self.assertNotEqual(repo.tree_oid(old), repo.tree_oid(new))
        self.assertNotEqual(old_fp["full_tree"]["sha256"], new_fp["full_tree"]["sha256"])
        self.assertEqual(classify_changed_scopes(old_fp, new_fp, "packages"), [])
        self.assertFalse(package_outputs_changed(old_fp, new_fp))

    def test_pkgbuild_change_requires_rebuild(self) -> None:
        repo, old = self.make_packages_repo()
        text = (repo.path / "packages/core/demo/PKGBUILD").read_text(encoding="utf-8")
        repo.write("packages/core/demo/PKGBUILD", text.replace("pkgrel=1", "pkgrel=2"))
        new = repo.commit("pkgrel bump", 1797000200)
        old_fp = repo_fingerprints(repo, old, "packages")
        new_fp = repo_fingerprints(repo, new, "packages")
        self.assertEqual(
            classify_changed_scopes(old_fp, new_fp, "packages"),
            ["package_inputs", "pkgbuilds"],
        )
        self.assertTrue(package_outputs_changed(old_fp, new_fp))

    def test_branding_asset_change_with_regenerated_tarball_requires_rebuild(self) -> None:
        repo, old = self.make_branding_repo()
        repo.write("branding/logo.svg", "<svg>v2</svg>\n")
        repo.write("packages/branding/theme/theme-0.1.0.tar.gz", b"tarball-v2")
        repo.write("packages/branding/theme/PKGBUILD", "sha256sums=('new')\n")
        new = repo.commit("branding asset", 1797000300)
        old_fp = repo_fingerprints(repo, old, "branding")
        new_fp = repo_fingerprints(repo, new, "branding")
        self.assertEqual(
            classify_changed_scopes(old_fp, new_fp, "branding"),
            ["branding_assets", "package_inputs", "pkgbuilds"],
        )
        self.assertTrue(package_outputs_changed(old_fp, new_fp))

    def test_packaged_license_change_vs_documentation_only(self) -> None:
        repo, old = self.make_packages_repo()
        repo.write("packages/core/demo/NOTICE", "GPL-3.0-or-later\nUpdated notice\n")
        new = repo.commit("NOTICE", 1797000400)
        old_fp = repo_fingerprints(repo, old, "packages")
        new_fp = repo_fingerprints(repo, new, "packages")
        self.assertIn("license_inputs", classify_changed_scopes(old_fp, new_fp, "packages"))
        self.assertTrue(package_outputs_changed(old_fp, new_fp))

        doc_old = new
        repo.write("README.md", "# packages\nLicencia documentada\n")
        doc_new = repo.commit("docs license mention", 1797000500)
        old_fp = repo_fingerprints(repo, doc_old, "packages")
        new_fp = repo_fingerprints(repo, doc_new, "packages")
        self.assertEqual(classify_changed_scopes(old_fp, new_fp, "packages"), [])
        self.assertFalse(package_outputs_changed(old_fp, new_fp))

    def test_branding_license_change_packaged_requires_rebuild(self) -> None:
        repo, old = self.make_branding_repo()
        repo.write("branding/LICENSE", "CC-BY-SA-4.0\nUpdated\n")
        repo.write("packages/branding/theme/theme-0.1.0.tar.gz", b"tarball-license")
        repo.write("packages/branding/theme/PKGBUILD", "sha256sums=('license')\n")
        new = repo.commit("branding license", 1797000600)
        old_fp = repo_fingerprints(repo, old, "branding")
        new_fp = repo_fingerprints(repo, new, "branding")
        self.assertIn("license_inputs", classify_changed_scopes(old_fp, new_fp, "branding"))
        self.assertTrue(package_outputs_changed(old_fp, new_fp))

    def test_dependency_change_requires_rebuild_and_dependency_review(self) -> None:
        repo, old = self.make_packages_repo()
        old_text = (repo.path / "packages/core/demo/PKGBUILD").read_text(encoding="utf-8")
        new_text = old_text.replace("depends=()", "depends=('bash')")
        repo.write("packages/core/demo/PKGBUILD", new_text)
        new = repo.commit("add bash dependency", 1797000700)
        old_fp = repo_fingerprints(repo, old, "packages")
        new_fp = repo_fingerprints(repo, new, "packages")
        self.assertIn("pkgbuilds", classify_changed_scopes(old_fp, new_fp, "packages"))
        self.assertTrue(package_outputs_changed(old_fp, new_fp))
        self.assertNotEqual(dependency_set(old_text), dependency_set(new_text))
        self.assertEqual(dependency_set(new_text), ["bash"])

    def test_script_change_classified_by_packaged_scope(self) -> None:
        repo, old = self.make_packages_repo()
        repo.write(
            "packages/core/demo/helper.sh",
            "#!/bin/sh\nexit 1\n",
            mode=0o755,
        )
        new = repo.commit("packaged script", 1797000800)
        old_fp = repo_fingerprints(repo, old, "packages")
        new_fp = repo_fingerprints(repo, new, "packages")
        self.assertIn("package_inputs", classify_changed_scopes(old_fp, new_fp, "packages"))
        self.assertTrue(package_outputs_changed(old_fp, new_fp))

        brand_repo, brand_old = self.make_branding_repo()
        brand_repo.write("branding/export.sh", "#!/bin/sh\nexit 1\n", mode=0o755)
        brand_new = brand_repo.commit("export tooling", 1797000900)
        old_fp = repo_fingerprints(brand_repo, brand_old, "branding")
        new_fp = repo_fingerprints(brand_repo, brand_new, "branding")
        self.assertEqual(
            classify_changed_scopes(old_fp, new_fp, "branding"), ["branding_assets"]
        )
        self.assertFalse(package_outputs_changed(old_fp, new_fp))

    def test_documentation_change_is_administrative(self) -> None:
        repo, old = self.make_packages_repo()
        repo.write("docs/policy.md", "Politica actualizada\n")
        new = repo.commit("docs", 1797001000)
        old_fp = repo_fingerprints(repo, old, "packages")
        new_fp = repo_fingerprints(repo, new, "packages")
        self.assertEqual(classify_changed_scopes(old_fp, new_fp, "packages"), [])
        self.assertFalse(package_outputs_changed(old_fp, new_fp))

    def test_multiple_admin_merges_update_both_locks_and_can_change_default_epoch(self) -> None:
        pkg_repo, pkg_old = self.make_packages_repo()
        brand_repo, brand_old = self.make_branding_repo()
        pkg_repo.write(".github/workflows/ci.yml", "name: ci\non: push\nconcurrency: yes\n")
        pkg_repo.write("tests/ci/test_ci_governance.py", "def test_ok(): assert True\n")
        pkg_new = pkg_repo.commit("packages admin merge", 1797001100)
        brand_repo.write(".github/workflows/ci.yml", "name: ci\non: push\nconcurrency: yes\n")
        brand_repo.write("tests/ci/test_ci_governance.py", "def test_ok(): assert True\n")
        brand_new = brand_repo.commit("branding admin merge", 1797001200)
        pkg_fp_old = repo_fingerprints(pkg_repo, pkg_old, "packages")
        pkg_fp_new = repo_fingerprints(pkg_repo, pkg_new, "packages")
        brand_fp_old = repo_fingerprints(brand_repo, brand_old, "branding")
        brand_fp_new = repo_fingerprints(brand_repo, brand_new, "branding")
        self.assertEqual(classify_changed_scopes(pkg_fp_old, pkg_fp_new, "packages"), [])
        self.assertEqual(classify_changed_scopes(brand_fp_old, brand_fp_new, "branding"), [])
        self.assertEqual(
            pkg_fp_old["package_inputs"]["sha256"],
            pkg_fp_new["package_inputs"]["sha256"],
        )
        self.assertEqual(
            brand_fp_old["package_inputs"]["sha256"],
            brand_fp_new["package_inputs"]["sha256"],
        )
        self.assertEqual(
            default_source_date_epoch(pkg_repo, pkg_old, brand_repo, brand_old),
            1797000000,
        )
        self.assertEqual(
            default_source_date_epoch(pkg_repo, pkg_new, brand_repo, brand_new),
            1797001200,
        )

    def test_fingerprint_detects_mode_and_rejects_symlinks(self) -> None:
        repo = SyntheticRepo()
        self.addCleanup(repo.cleanup)
        repo.write("packages/core/demo/PKGBUILD", "pkgname=demo\n")
        first = repo.commit("mode 644", 1797001300)
        repo.write("packages/core/demo/PKGBUILD", "pkgname=demo\n", mode=0o755)
        second = repo.commit("mode 755", 1797001400)
        old_fp = repo_fingerprints(repo, first, "packages")
        new_fp = repo_fingerprints(repo, second, "packages")
        self.assertNotEqual(old_fp["pkgbuilds"]["sha256"], new_fp["pkgbuilds"]["sha256"])
        with self.assertRaises(UnsupportedEntryError):
            repo.symlink("packages/core/demo/link", "PKGBUILD")
            repo.commit("symlink", 1797001500)
            repo_fingerprints(repo, "HEAD", "packages")


if __name__ == "__main__":
    unittest.main()
