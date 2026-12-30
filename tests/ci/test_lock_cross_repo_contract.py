#!/usr/bin/env python3
"""Cross-repo contract tests for dependencies.lock and PKGBUILD discovery.

Self-contained: builds synthetic local Git repositories under a temporary
directory and copies the real scripts there. It does not modify the repository,
dependencies.lock, deps/, network, Docker or containers.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FETCH = ROOT / "scripts" / "fetch-dependencies.sh"
BUILD = ROOT / "scripts" / "build-packages.sh"
LOCK = ROOT / "dependencies.lock"
TMP_BASE = "/tmp/opencode" if Path("/tmp/opencode").is_dir() else None
GIT = shutil.which("git")
BASH = shutil.which("bash")

PKG_URL = "https://github.com/Zankouria-Linux/zankouria-packages.git"
BRAND_URL = "https://github.com/Zankouria-Linux/zankouria-branding.git"
BRANDING_PACKAGES = {
    "zankouria-wallpapers",
    "zankouria-branding",
    "zankouria-kde-theme",
}


def expected_packages() -> list[str]:
    text = BUILD.read_text(encoding="utf-8")
    match = re.search(r"^EXPECTED_PACKAGES=\(\s*(.*?)\s*\)", text, re.MULTILINE | re.DOTALL)
    if not match:
        raise AssertionError("no se encontró EXPECTED_PACKAGES en build-packages.sh")
    names: list[str] = []
    for line in match.group(1).splitlines():
        active = line.split("#", 1)[0]
        for token in active.split():
            names.append(token.strip("'\""))
    if not names:
        raise AssertionError("EXPECTED_PACKAGES está vacío")
    return names


class SyntheticRepo:
    def __init__(self, path: Path, origin_url: str) -> None:
        self.path = path
        self.path.mkdir(parents=True)
        self._git("init", "-q", "-b", "main")
        self._git("config", "user.name", "Contract Test")
        self._git("config", "user.email", "contract@zankouria.invalid")
        self._git("config", "commit.gpgsign", "false")
        self._git("remote", "add", "origin", origin_url)

    def _env(self) -> dict[str, str]:
        env = os.environ.copy()
        for key in list(env):
            if key.startswith("GIT_"):
                env.pop(key, None)
        return env

    def _git(self, *args: str) -> str:
        result = subprocess.run(
            [GIT, "-C", str(self.path), *args],
            env=self._env(),
            text=True,
            capture_output=True,
            check=True,
        )
        return result.stdout.strip()

    def write(self, rel: str, content: str) -> None:
        target = self.path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    def write_pkgbuild(self, rel_dir: str, name: str) -> None:
        self.write(
            f"{rel_dir}/{name}/PKGBUILD",
            f"pkgname={name}\npkgver=0.1.0\npkgrel=1\narch=('any')\n",
        )

    def remove(self, rel: str) -> None:
        (self.path / rel).unlink()

    def commit(self, message: str) -> str:
        self._git("add", "-A")
        self._git("commit", "-q", "-m", message)
        return self.head()

    def head(self) -> str:
        return self._git("rev-parse", "HEAD")


class CrossRepoContractTests(unittest.TestCase):
    def setUp(self) -> None:
        if not GIT or not BASH:
            self.skipTest("git y bash son necesarios para el contrato de lock")
        self._tmp = tempfile.TemporaryDirectory(prefix="zk07-lock-", dir=TMP_BASE)
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.root = self.tmp / "linux"
        (self.root / "scripts").mkdir(parents=True)
        shutil.copy2(FETCH, self.root / "scripts" / "fetch-dependencies.sh")
        shutil.copy2(BUILD, self.root / "scripts" / "build-packages.sh")
        self.pkgs = SyntheticRepo(self.tmp / "packages", PKG_URL)
        self.brand = SyntheticRepo(self.tmp / "branding", BRAND_URL)

    def _write_lock(
        self,
        pkg_sha: str,
        brand_sha: str,
        *,
        omit: str | None = None,
    ) -> None:
        lines = [
            "# lock sintetico de contrato",
            f"ZANKOURIA_PACKAGES_URL={PKG_URL}",
            f"ZANKOURIA_PACKAGES_SHA={pkg_sha}",
            f"ZANKOURIA_BRANDING_URL={BRAND_URL}",
            f"ZANKOURIA_BRANDING_SHA={brand_sha}",
        ]
        if omit:
            lines = [line for line in lines if not line.startswith(f"{omit}=")]
        (self.root / "dependencies.lock").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _clean_env(self) -> dict[str, str]:
        env = os.environ.copy()
        for key in list(env):
            if key.startswith("ZANKOURIA_") or key.startswith("GIT_"):
                env.pop(key, None)
        env["ZANKOURIA_PACKAGES_DIR"] = str(self.pkgs.path)
        env["ZANKOURIA_BRANDING_DIR"] = str(self.brand.path)
        env["ZANKOURIA_DEV_KEY_FILE"] = str(self.tmp / "missing-dev-key.gpg")
        return env

    def _run_fetch(self, mode: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [BASH, str(self.root / "scripts" / "fetch-dependencies.sh"), mode],
            env=self._clean_env(),
            text=True,
            capture_output=True,
        )

    def _run_build(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [BASH, str(self.root / "scripts" / "build-packages.sh")],
            env=self._clean_env(),
            text=True,
            capture_output=True,
        )

    def _seed_repos(self, names: list[str]) -> tuple[str, str]:
        brand_names = [n for n in names if n in BRANDING_PACKAGES]
        if not brand_names:
            brand_names = [names[0]]
        pkg_names = [n for n in names if n not in brand_names]
        for name in brand_names:
            self.brand.write_pkgbuild("packages/branding", name)
        for name in pkg_names:
            self.pkgs.write_pkgbuild("packages/tools", name)
        return self.pkgs.commit("seed packages"), self.brand.commit("seed branding")

    # --- dependencies.lock semantics ---

    def test_repository_lock_is_well_formed(self) -> None:
        lines = [
            line.strip()
            for line in LOCK.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        entries = dict(line.split("=", 1) for line in lines)
        self.assertEqual(
            set(entries),
            {
                "ZANKOURIA_PACKAGES_URL",
                "ZANKOURIA_PACKAGES_SHA",
                "ZANKOURIA_BRANDING_URL",
                "ZANKOURIA_BRANDING_SHA",
            },
        )
        self.assertEqual(entries["ZANKOURIA_PACKAGES_URL"], PKG_URL)
        self.assertEqual(entries["ZANKOURIA_BRANDING_URL"], BRAND_URL)
        for key in ("ZANKOURIA_PACKAGES_SHA", "ZANKOURIA_BRANDING_SHA"):
            self.assertRegex(entries[key], r"^[0-9a-f]{40}$", key)

    def test_repository_lock_passes_check_without_downloads(self) -> None:
        env = self._clean_env()
        env["ZANKOURIA_PACKAGES_DIR"] = str(self.tmp / "absent-packages")
        env["ZANKOURIA_BRANDING_DIR"] = str(self.tmp / "absent-branding")
        result = subprocess.run(
            [BASH, str(FETCH), "--check"],
            env=env,
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("OK check zankouria-packages (pendiente de descarga)", result.stdout)
        self.assertIn("OK check zankouria-branding (pendiente de descarga)", result.stdout)

    def test_exact_pinned_commits_pass_verify_and_check(self) -> None:
        pkg_sha, brand_sha = self._seed_repos(expected_packages())
        self._write_lock(pkg_sha, brand_sha)
        for mode in ("--verify", "--check"):
            with self.subTest(mode=mode):
                result = self._run_fetch(mode)
                self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
                self.assertIn(f"OK {mode[2:]} zankouria-packages {pkg_sha}", result.stdout)
                self.assertIn(f"OK {mode[2:]} zankouria-branding {brand_sha}", result.stdout)

    def test_stale_lock_rejected_when_package_repo_advances(self) -> None:
        pkg_sha, brand_sha = self._seed_repos(expected_packages())
        self._write_lock(pkg_sha, brand_sha)
        self.pkgs.write("README.md", "post-lock change\n")
        new_pkg_sha = self.pkgs.commit("advance packages after lock")
        self.assertNotEqual(new_pkg_sha, pkg_sha)
        for mode in ("--verify", "--check"):
            with self.subTest(mode=mode):
                result = self._run_fetch(mode)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("no está en el SHA fijado", result.stderr)

    def test_wrong_locked_commit_rejected(self) -> None:
        pkg_sha, brand_sha = self._seed_repos(expected_packages())
        old = pkg_sha
        self.pkgs.write("README.md", "second commit\n")
        newer = self.pkgs.commit("second packages commit")
        self._write_lock(newer, brand_sha)
        self.pkgs._git("checkout", "-q", old)
        result = self._run_fetch("--verify")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no está en el SHA fijado", result.stderr)

    def test_missing_lock_key_rejected(self) -> None:
        pkg_sha, brand_sha = self._seed_repos(expected_packages())
        self._write_lock(pkg_sha, brand_sha, omit="ZANKOURIA_BRANDING_SHA")
        result = self._run_fetch("--check")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("falta ZANKOURIA_BRANDING_SHA en dependencies.lock", result.stderr)

    def test_missing_pinned_repository_rejected_by_verify(self) -> None:
        pkg_sha, brand_sha = self._seed_repos(expected_packages())
        self._write_lock(pkg_sha, brand_sha)
        shutil.rmtree(self.brand.path)
        result = self._run_fetch("--verify")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no existe o no es un repositorio git", result.stderr)

    def test_branch_name_in_lock_sha_rejected(self) -> None:
        pkg_sha, brand_sha = self._seed_repos(expected_packages())
        self._write_lock("main", brand_sha)
        result = self._run_fetch("--check")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SHA inválido: main", result.stderr)

    # --- build-packages PKGBUILD discovery ---

    def test_build_packages_accepts_exact_expected_package_set(self) -> None:
        pkg_sha, brand_sha = self._seed_repos(expected_packages())
        self._write_lock(pkg_sha, brand_sha)
        result = self._run_build()
        output = result.stderr + result.stdout
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Conjunto de PKGBUILDs inesperado", output)
        self.assertNotIn("no está en el SHA fijado", output)
        self.assertIn("Falta la clave pública de desarrollo", output)

    def test_build_packages_rejects_extra_pkgbuild(self) -> None:
        names = expected_packages()
        pkg_sha, brand_sha = self._seed_repos(names)
        self.pkgs.write_pkgbuild("packages/tools", "extra-package")
        pkg_sha = self.pkgs.commit("add extra package")
        self._write_lock(pkg_sha, brand_sha)
        result = self._run_build()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Conjunto de PKGBUILDs inesperado", result.stderr)
        self.assertIn("extra-package", result.stderr)

    def test_build_packages_rejects_missing_pkgbuild(self) -> None:
        names = expected_packages()
        pkg_sha, brand_sha = self._seed_repos(names)
        brand_names = [n for n in names if n in BRANDING_PACKAGES]
        if brand_names:
            missing = brand_names[0]
            self.brand.remove(f"packages/branding/{missing}/PKGBUILD")
            brand_sha = self.brand.commit(f"remove {missing}")
        else:
            missing = names[0]
            self.pkgs.remove(f"packages/tools/{missing}/PKGBUILD")
            pkg_sha = self.pkgs.commit(f"remove {missing}")
        self._write_lock(pkg_sha, brand_sha)
        result = self._run_build()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Conjunto de PKGBUILDs inesperado", result.stderr)
        self.assertIn(missing, result.stderr)

    def test_build_packages_rejects_stale_lock_before_discovery(self) -> None:
        pkg_sha, brand_sha = self._seed_repos(expected_packages())
        self._write_lock(pkg_sha, brand_sha)
        self.pkgs.write("README.md", "advance\n")
        self.pkgs.commit("advance after lock")
        result = self._run_build()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no está en el SHA fijado", result.stderr)
        self.assertNotIn("Conjunto de PKGBUILDs inesperado", result.stderr)


if __name__ == "__main__":
    unittest.main()
