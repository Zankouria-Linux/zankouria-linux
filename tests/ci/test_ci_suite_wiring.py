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
SUITES = ("build-contract", "snapshot-contract", "zk032", "ci")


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
            "test-zk032",
            "test-ci",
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
            "test-zk032",
            "test-ci",
        ):
            self.assertIn(target, test_closure, target)
        self.assertTrue(
            {
                "verify-deps",
                "test-build-contract",
                "test-snapshot-contract",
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
        suite = (ROOT / "tests" / "zk032" / "test_verify_arch_snapshot.py").read_text(
            encoding="utf-8"
        )
        fixture = ROOT / "tests" / "zk032" / "synthetic_fixture.py"
        self.assertTrue(fixture.is_file())
        self.assertNotIn("ZK032_DEMO_SNAPSHOT", suite)
        self.assertNotIn("/tmp/opencode", suite)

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


if __name__ == "__main__":
    unittest.main()
