#!/usr/bin/env python3
"""Static checks for critical suite wiring and hosted CI safety limits.

These tests read Makefile and .github/workflows/ci.yml only. They do not run
builds, containers, network commands, or privileged operations.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAKEFILE_PATH = ROOT / "Makefile"
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "ci.yml"
SUITES = ("build-contract", "snapshot-contract", "static", "zk032", "ci")


def active_lines(text: str) -> list[str]:
    return [
        line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")
    ]


def yaml_lines_without_comments(text: str) -> list[str]:
    lines = []
    for line in active_lines(text):
        lines.append(re.sub(r"\s+#.*$", "", line).rstrip())
    return lines


def parse_make_rules(text: str) -> dict[str, list[str]]:
    rules: dict[str, list[str]] = {}
    for line in text.splitlines():
        if line.startswith("\t") or line.lstrip().startswith("#") or ":=" in line:
            continue
        match = re.match(r"^([A-Za-z0-9_.-]+(?:\s+[A-Za-z0-9_.-]+)*)\s*:\s*(.*)$", line)
        if not match:
            continue
        targets = match.group(1).split()
        raw_prereqs = match.group(2).split("#", 1)[0].strip()
        if raw_prereqs.startswith("=") or any(t.startswith(".") for t in targets):
            continue
        prereqs = raw_prereqs.split()
        for target in targets:
            rules[target] = prereqs
    return rules


def make_recipe(text: str, target: str) -> str:
    lines = text.splitlines()
    collecting = False
    recipe: list[str] = []
    for line in lines:
        if re.match(rf"^{re.escape(target)}\s*:", line):
            collecting = True
            continue
        if collecting:
            if line.startswith("\t"):
                recipe.append(line.lstrip("\t"))
            elif line.strip() and not line.lstrip().startswith("#"):
                break
    return "\n".join(recipe)


def transitive_prereqs(rules: dict[str, list[str]], target: str) -> set[str]:
    seen: set[str] = set()
    pending = list(rules.get(target, []))
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        pending.extend(rules.get(current, []))
    return seen


def run_blocks(text: str) -> list[tuple[int, str]]:
    lines = text.splitlines()
    blocks: list[tuple[int, str]] = []
    index = 0
    while index < len(lines):
        match = re.match(r"^(\s*)run:\s*(.*)$", lines[index])
        if not match:
            index += 1
            continue
        indent = len(match.group(1))
        value = match.group(2).strip()
        if value in ("|", ">", "|-", ">-"):
            body: list[str] = []
            index += 1
            while index < len(lines):
                line = lines[index]
                if line.strip() and len(line) - len(line.lstrip()) <= indent:
                    break
                body.append(line)
                index += 1
            blocks.append((index, "\n".join(body)))
            continue
        blocks.append((index + 1, value))
        index += 1
    return blocks


class MakefileWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = MAKEFILE_PATH.read_text(encoding="utf-8")
        cls.rules = parse_make_rules(cls.text)

    def test_critical_targets_are_phony_and_defined(self) -> None:
        phony_line = next(
            line for line in self.text.splitlines() if line.startswith(".PHONY:")
        )
        phony = set(phony_line.split()[1:])
        for target in (
            "test",
            "test-unit",
            "test-contracts",
            "test-build-contract",
            "test-snapshot-contract",
            "test-static",
            "test-zk032",
            "test-ci",
            "test-image",
            "test-coverage",
            "test-integration",
            "validate",
            "verify-deps",
        ):
            self.assertIn(target, phony)
            self.assertIn(target, self.rules, target)

    def test_test_aggregate_runs_unit_and_all_contract_suites(self) -> None:
        test_closure = transitive_prereqs(self.rules, "test")
        for target in (
            "verify-deps",
            "test-unit",
            "test-contracts",
            "test-build-contract",
            "test-snapshot-contract",
            "test-static",
            "test-zk032",
            "test-ci",
        ):
            self.assertIn(target, test_closure, target)
        self.assertTrue(
            {
                "verify-deps",
                "test-build-contract",
                "test-snapshot-contract",
                "test-static",
                "test-zk032",
                "test-ci",
            }
            <= set(self.rules["test-contracts"])
        )

    def test_unit_target_requires_verified_locked_dependencies(self) -> None:
        self.assertIn("verify-deps", self.rules["test-unit"])
        recipe = make_recipe(self.text, "test-unit")
        self.assertIn('$(MAKE) -C "$(PKGS)" test', recipe)

    def test_each_contract_target_runs_only_its_python_suite(self) -> None:
        for suite in SUITES:
            target = f"test-{suite}"
            recipe = make_recipe(self.text, target)
            self.assertIn(f"python3 -m unittest discover -s tests/{suite}", recipe)
            self.assertIn("-p 'test_*.py'", recipe)
            self.assertIn("-v", recipe)
            self.assertEqual(recipe.count("unittest discover"), 1, target)

    def test_hosted_ci_uses_make_test_without_duplicate_direct_suites(self) -> None:
        workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
        body = "\n".join(run for _, run in run_blocks(workflow))
        self.assertRegex(body, r"\bmake\s+test(?!-)")
        for suite in SUITES:
            self.assertNotIn(f"tests/{suite}", body)


class WorkflowSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.raw = WORKFLOW_PATH.read_text(encoding="utf-8")
        cls.lines = yaml_lines_without_comments(cls.raw)
        cls.active = "\n".join(cls.lines)
        cls.lower = cls.active.lower()

    def test_only_unprivileged_pr_and_push_triggers(self) -> None:
        triggers: list[str] = []
        in_on = False
        for line in self.lines:
            if line == "on:":
                in_on = True
                continue
            if in_on:
                if not line.startswith(" "):
                    break
                match = re.match(r"^  ([A-Za-z_]+):", line)
                if match:
                    triggers.append(match.group(1))
        self.assertEqual(triggers, ["push", "pull_request"])
        self.assertNotIn("pull_request_target", self.lower)

    def test_hosted_ubuntu_runner_only(self) -> None:
        runners = re.findall(r"(?m)^\s*runs-on:\s*(\S+)\s*$", self.active)
        self.assertTrue(runners)
        self.assertEqual(set(runners), {"ubuntu-latest"})
        self.assertNotIn("self-hosted", self.lower)

    def test_minimal_read_permissions_and_no_secrets(self) -> None:
        self.assertRegex(self.active, r"(?m)^permissions: \{\}$")
        self.assertRegex(self.active, r"(?m)^\s+contents: read$")
        self.assertNotRegex(self.lower, r"\bpermissions:\s*write\b")
        self.assertNotIn("secrets.", self.lower)
        self.assertNotIn("${{ secrets", self.lower)
        self.assertNotRegex(self.lower, r"\b(gh_token|github_token|token)\s*:")

    def test_checkout_and_container_are_pinned(self) -> None:
        self.assertRegex(self.active, r"(?m)^\s*persist-credentials:\s*false\s*$")
        uses = re.findall(r"(?m)^\s*uses:\s*(\S+)\s*$", self.active)
        self.assertTrue(uses)
        for entry in uses:
            self.assertRegex(entry, r"^[^@\s]+@[0-9a-f]{40}$", entry)
        images = re.findall(r"(?m)^\s*image:\s*(\S+)\s*$", self.active)
        self.assertTrue(images)
        for image in images:
            self.assertRegex(image, r"^[^:\s]+@sha256:[0-9a-f]{64}$", image)
        self.assertNotIn(":latest", self.active)

    def test_no_publication_artifacts_or_privileged_build_in_ci(self) -> None:
        forbidden = (
            "upload-artifact",
            "download-artifact",
            "actions/create-release",
            "softprops/action-gh-release",
            "gh release",
            "docker push",
            "git push",
            "git tag",
            "--privileged",
            "arch-nspawn",
            "mkarchroot",
            "makechrootpkg",
            "makepkg",
            "make build-packages",
            "make build-repository",
            "make build-iso",
        )
        for token in forbidden:
            self.assertNotIn(token, self.lower, token)

    def test_zk032_hosted_fixture_requires_gpg_and_no_external_demo(self) -> None:
        install_blocks = [
            body for _, body in run_blocks(self.raw) if "pacman -Syu" in body
        ]
        self.assertEqual(len(install_blocks), 1)
        self.assertRegex(
            install_blocks[0],
            r"(?m)^\s*pacman -Syu --noconfirm\b.*\bgnupg\b",
        )
        self.assertRegex(
            install_blocks[0],
            r"(?m)^\s*pacman -Syu --noconfirm\b.*\barchiso\b",
        )
        suite = (ROOT / "tests" / "zk032" / "test_verify_arch_snapshot.py").read_text(
            encoding="utf-8"
        )
        fixture = ROOT / "tests" / "zk032" / "synthetic_fixture.py"
        self.assertTrue(fixture.is_file())
        self.assertNotIn("ZK032_DEMO_SNAPSHOT", suite)
        self.assertNotIn("/tmp/opencode", suite)

    def test_hosted_ci_has_concurrency_timeout_and_no_path_filters(self) -> None:
        self.assertIn("concurrency:", self.active)
        self.assertIn("group: linux-ci-${{ github.ref }}", self.active)
        self.assertIn("cancel-in-progress: true", self.active)
        self.assertRegex(self.active, r"(?m)^\s+timeout-minutes:\s*15\s*$")
        self.assertNotRegex(self.active, r"(?m)^\s+paths(?:-ignore)?:\s*")
        self.assertNotRegex(self.active, r"(?m)^\s+if:\s*")
        self.assertNotIn("continue-on-error", self.lower)

    def test_run_blocks_have_no_expressions_and_use_hosted_commands(self) -> None:
        blocks = run_blocks(self.raw)
        self.assertTrue(blocks)
        joined = "\n".join(body for _, body in blocks)
        self.assertNotIn("${{", joined)
        for command in (
            "make check-deps deps",
            "make validate",
            "make test",
            "make test-coverage",
        ):
            if command == "make test":
                self.assertRegex(joined, r"\bmake\s+test(?!-)")
            else:
                self.assertIn(command, joined)


class GateContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.makefile = MAKEFILE_PATH.read_text(encoding="utf-8")
        cls.rules = parse_make_rules(cls.makefile)
        cls.workflow = WORKFLOW_PATH.read_text(encoding="utf-8")

    def test_hosted_required_suites_are_in_make_test_closure(self) -> None:
        closure = transitive_prereqs(self.rules, "test")
        required = {
            "verify-deps",
            "test-unit",
            "test-contracts",
            "test-build-contract",
            "test-snapshot-contract",
            "test-static",
            "test-zk032",
            "test-ci",
        }
        self.assertTrue(required <= closure, required - closure)
        for excluded in (
            "test-integration",
            "build-packages",
            "build-repository",
            "build-iso",
        ):
            self.assertNotIn(excluded, closure, excluded)

    def test_contract_aggregate_declares_every_hosted_suite_explicitly(self) -> None:
        prereqs = set(self.rules["test-contracts"])
        for target in (
            "verify-deps",
            "test-build-contract",
            "test-snapshot-contract",
            "test-static",
            "test-zk032",
            "test-ci",
        ):
            self.assertIn(target, prereqs, target)

    def test_static_and_zk032_targets_fail_closed_without_required_tools(self) -> None:
        static_recipe = make_recipe(self.makefile, "test-static")
        self.assertIn("test -d", static_recipe)
        self.assertIn("ARCHISO_RELENG", static_recipe)
        self.assertIn("/usr/share/archiso/configs/releng", static_recipe)
        zk032_recipe = make_recipe(self.makefile, "test-zk032")
        self.assertIn("command -v gpg", zk032_recipe)

    def test_image_target_runs_builder_image_and_oci_suites_also_covered_by_ci_suite(self) -> None:
        recipe = make_recipe(self.makefile, "test-image")
        self.assertEqual(recipe.count("unittest discover"), 2)
        self.assertIn(
            "python3 -m unittest discover -s tests/ci -p 'test_builder_image*.py' -v",
            recipe,
        )
        self.assertIn(
            "python3 -m unittest discover -s tests/ci -p 'test_oci_*.py' -v",
            recipe,
        )
        ci_recipe = make_recipe(self.makefile, "test-ci")
        self.assertIn(
            "python3 -m unittest discover -s tests/ci -p 'test_*.py' -v",
            ci_recipe,
        )
        for relative in (
            "tests/ci/test_builder_image.py",
            "tests/ci/test_builder_image_distribution.py",
            "tests/ci/test_oci_transfer_docker.py",
            "tests/ci/oci-isolated-dockerd.sh",
            "tests/ci/test_iso_isolation.py",
            "tests/ci/test_ci_suite_wiring.py",
            "tests/static/test_iso_boot_entries.py",
            "tests/zk032/synthetic_fixture.py",
        ):
            self.assertTrue((ROOT / relative).is_file(), relative)

    def test_integration_is_separate_and_explicitly_requires_docker_and_artifacts(self) -> None:
        recipe = make_recipe(self.makefile, "test-integration")
        self.assertIn("bash tests/integration/run.sh", recipe)
        self.assertIn("Docker", recipe)
        self.assertIn("out/zankouria-dev-key.env", recipe)
        self.assertIn("out/packages", recipe)
        help_recipe = make_recipe(self.makefile, "help")
        self.assertIn("make test-integration", help_recipe)
        self.assertIn("Docker", help_recipe)
        self.assertNotIn("test-integration", transitive_prereqs(self.rules, "test"))

    def test_hosted_workflow_runs_validate_test_coverage_and_not_integration(self) -> None:
        body = "\n".join(run for _, run in run_blocks(self.workflow))
        self.assertIn("make check-deps deps", body)
        self.assertIn("make validate", body)
        self.assertRegex(body, r"\bmake\s+test(?!-)")
        self.assertIn("make test-coverage", body)
        self.assertNotIn("test-integration", body)
        self.assertNotIn("tests/integration", body)
        self.assertNotRegex(body, r"\bmake\s+build-")


if __name__ == "__main__":
    unittest.main()
