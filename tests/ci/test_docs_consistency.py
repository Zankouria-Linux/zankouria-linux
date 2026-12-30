#!/usr/bin/env python3
"""Pruebas de coherencia documental y detección de términos heredados (M-04).

Auditan TODOS los documentos de producto de `README.md` y `docs/*.md`:
- paleta canónica Zankou y ausencia de la paleta antigua (Obsidiana/plata/oro,
  `gold.detail`, ratios heredados) y de amarillo/dorado como identidad;
- ausencia de la ruta Calamares legada `iso/calamares`, de comandos obsoletos
  (`zankouria apply` sin `profile`) y de comandos/paquetes inexistentes que no
  estén explícitamente marcados como propuesta/futuro o negados;
- comandos, rutas, paquetes e instaladores reales de los mains post-fusión;
- ausencia de etiquetas internas de ciclo/agentes y de afirmaciones obsoletas
  (0.1 finalizada, "12 PRs abiertas"/"ninguna fusionada", mains `4af948d2`,
  QEMU post-fusión presentado como ejecutado, FOSS-only incorrecto);
- estado real post-fusión e integración: mains `e81a1204`/`35fcb1d1`/`a68412ba`,
  PRs Linux #34–#40, packages #32–#36 y branding #10 MERGED y 0 abiertas;
  `dependencies.lock` fija packages `35fcb1d1` y branding `a68412ba` (H-01
  resuelta); Base 16 required con Firefox (catálogo 261), snapshot de perfiles
  135, snapshot Arch `arch-x86_64-2026-12-10-4eaab64d…` (696 paquetes), ISO
  experimental de referencia `8890e149…` (QEMU 4/4 PASS; validación física Live
  inicial con Bluetooth FAIL y Firefox ausente, corregidos en la integración) e
  ISO antigua `0c1f2724…` como rollback; L-14 y M-11 en seguimiento fail-closed.

Los documentos formales/históricos (`DECISIONS.md`, `MILESTONES.md`,
`TASK_BACKLOG.md`) y las secciones marcadas como registro histórico se excluyen
explícitamente de las comprobaciones de términos heredados para no dar falsos
positivos; todo el resto de `docs/*.md` queda cubierto.
"""

from __future__ import annotations

import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"

# Documentos formales/de registro que conservan menciones históricas legítimas
# (ADR, hitos y backlog aprobados). No se editan en M-04 por regla de coordinación.
HISTORICAL_FORMAL_DOCS = {
    DOCS / "DECISIONS.md",
    DOCS / "MILESTONES.md",
    DOCS / "TASK_BACKLOG.md",
}

ALL_DOCS = [ROOT / "README.md", *sorted(DOCS.glob("*.md"))]
ACTIVE_DOCS = [path for path in ALL_DOCS if path not in HISTORICAL_FORMAL_DOCS]

HISTORICAL_MARKERS = (
    "## Registro histórico",
    "### Transferencia histórica",
)

NEGATION = re.compile(
    r"\b(?:no|ni|sin|nunca|ninguno|ninguna|tampoco|prohib\w*|evitar|evita|fuera de|excluye|excluido|excepto|salvo)\b",
    re.IGNORECASE,
)

FUTURE_MARKERS = re.compile(
    r"(?:propuest[oa]s?|diseñ[oa]\s+(?:futuro|propuest)|no\s+implementad[oa]|no\s+existe|"
    r"planificad[oa]|trabajo\s+futuro|futuro|pendiente\s+de\s+implementar|en\s+diseño|"
    r"sin\s+implementar|aún\s+no\s+existe|todavía\s+no\s+existe)",
    re.IGNORECASE,
)

# Documentos que declaran en su cabecera ser diseño propuesto/no implementado.
PROPOSED_DESIGN_DOCS = {
    DOCS / "NVIDIA_DRIVER_ARCHITECTURE.md",
}

# Tokens/valores de la paleta antigua (Obsidiana/plata/carmesí/amatista/oro).
OLD_PALETTE_PATTERNS = (
    re.compile(r"gold\.detail", re.IGNORECASE),
    re.compile(r"oro\s+restringido", re.IGNORECASE),
    re.compile(r"Obsidiana\s+y\s+plata", re.IGNORECASE),
    re.compile(r"Silver\s*/\s*Obsidian", re.IGNORECASE),
    re.compile(r"Lavender\s*/\s*Obsidian", re.IGNORECASE),
    re.compile(r"Rose\s*/\s*Obsidian", re.IGNORECASE),
    re.compile(r"Graphite\s*/\s*Ivory", re.IGNORECASE),
    re.compile(r"Crimson\s*/\s*Ivory", re.IGNORECASE),
    re.compile(r"\b12\.93:1\b"),
    re.compile(r"\b8\.33:1\b"),
    re.compile(r"\b5\.64:1\b"),
    re.compile(r"\b6\.51:1\b"),
    re.compile(r"\b2\.85:1\b"),
    re.compile(r"\b4\.03:1\b"),
    re.compile(r"\b11\.84:1\b"),
    re.compile(r"\b5\.61:1\b"),
)

GOLD_TERMS = re.compile(r"\b(?:gold|dorad[oa]s?|amarill[oa]s?|yellow)\b", re.IGNORECASE)

# Comandos que no existen en la CLI actual (solo valen negados o como futuro).
NONEXISTENT_COMMANDS = (
    re.compile(r"\bzankouria\s+report\b"),
    re.compile(r"\bzankouria\s+env\s+(?:create|doctor)\b"),
    re.compile(r"\bzankouria\s+gpu\s+(?:detect|setup)\b"),
    re.compile(r"\bzankouria-inventory\b"),
)

# Paquetes/comandos propuestos no implementados en main: solo permitidos si el
# documento es un diseño propuesto con banner o la mención está marcada futuro/negada.
PROPOSED_PACKAGE_NAMES = (
    re.compile(r"\bzankouria-nvidia-(?:detect|switch|repair|driver-open|driver-580|cuda|container)\b"),
    re.compile(r"\bzankouria-nvidia-driver\b"),
)

# Rutas de diseño futuro que no deben presentarse como existentes en main salvo
# en documentos de diseño propuesto con banner o con contexto futuro/negado.
PROPOSED_ROUTES = (
    re.compile(r"/var/lib/zankouria/consent/"),
    re.compile(r"/etc/modprobe\.d/zankouria-nvidia\.conf"),
)

CANONICAL_DARK = (
    "#14131B",  # Night Ink
    "#201D29",  # Obsidian Plum
    "#2C2638",  # Raised Plum
    "#ECEAF2",  # Pearl
    "#B9B5C6",  # Silver Mist
    "#B6A6D0",  # Lavender Mist
    "#75608F",  # Amethyst
    "#493651",  # Deep Violet
    "#A92D4B",  # Crimson
    "#C44260",  # Scarlet
    "#DCA8C2",  # Blossom
)

CANONICAL_LIGHT = (
    "#F4F1F7",  # Light Canvas
    "#FFFFFF",  # Surface
    "#ECE7F1",  # Surface Secondary
    "#211D29",  # Primary Text
    "#62596E",  # Secondary Text
    "#D7D0E1",  # Border
    "#A92D4B",  # Primary Accent
)

CANONICAL_NAMES = (
    "Night Ink",
    "Obsidian Plum",
    "Raised Plum",
    "Pearl",
    "Silver Mist",
    "Lavender Mist",
    "Amethyst",
    "Deep Violet",
    "Crimson",
    "Scarlet",
    "Blossom",
    "Light Canvas",
    "Surface Secondary",
    "Primary Text",
    "Secondary Text",
    "Primary Accent",
)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def strip_historical_sections(text: str) -> str:
    """Conserva el texto anterior al primer marcador de registro histórico."""
    cuts = [text.index(marker) for marker in HISTORICAL_MARKERS if marker in text]
    return text[: min(cuts)] if cuts else text


def active_texts() -> dict[Path, str]:
    return {path: strip_historical_sections(read(path)) for path in ACTIVE_DOCS}


def context_window(lines: list[str], index: int) -> str:
    return " ".join(lines[max(0, index - 1) : index + 2])


def context_negated(lines: list[str], index: int) -> bool:
    """True si la línea o una adyacente expresa prohibición/negación."""
    return bool(NEGATION.search(context_window(lines, index)))


def context_future(lines: list[str], index: int) -> bool:
    """True si la línea/adyacente o su sección markdown es propuesta/futura."""
    if FUTURE_MARKERS.search(context_window(lines, index)):
        return True
    section = ""
    for line in reversed(lines[: index + 1]):
        if line.startswith("#"):
            section = line
            break
    if not section:
        return False
    start = lines.index(section) if section in lines else 0
    end = len(lines)
    for pos in range(start + 1, len(lines)):
        if lines[pos].startswith("#"):
            end = pos
            break
    return bool(FUTURE_MARKERS.search(" ".join(lines[start:end])))


def has_proposed_banner(text: str) -> bool:
    head = "\n".join(text.splitlines()[:15]).lower()
    return "diseño propuesto" in head and "no implementado" in head


class CoverageTests(unittest.TestCase):
    def test_all_docs_are_audited_explicitly(self) -> None:
        all_docs = [ROOT / "README.md", *sorted(DOCS.glob("*.md"))]
        self.assertEqual(all_docs, ALL_DOCS)
        self.assertGreaterEqual(len(ALL_DOCS), 35)
        self.assertEqual(set(ACTIVE_DOCS) | set(HISTORICAL_FORMAL_DOCS), set(ALL_DOCS))
        self.assertEqual(set(ACTIVE_DOCS) & set(HISTORICAL_FORMAL_DOCS), set())
        # No debe quedar ningún doc de producto sin cubrir (eran 16 de 35).
        self.assertGreaterEqual(len(ACTIVE_DOCS), 32)
        for path in ACTIVE_DOCS:
            self.assertTrue(path.is_file(), path)
            self.assertTrue(read(path).strip(), path)

    def test_gpu_support_describes_real_current_cli(self) -> None:
        text = read(DOCS / "GPU_SUPPORT.md")
        lines = text.splitlines()
        for phrase in (
            "compara el gfx de",
            "torch.cuda.get_arch_list",
            "rocminfo",
            "backends disponibles",
            "reporta IOMMU y grupos",
        ):
            self.assertNotIn(phrase, text, phrase)
        for number, line in enumerate(lines):
            if "zankouria report" in line:
                self.assertTrue(
                    context_negated(lines, number),
                    f"GPU_SUPPORT promete comando inexistente: {line}",
                )
        for needle in (
            "zankouria gpu info",
            "zankouria doctor",
            "lspci -nnk",
            "detección de GPU/driver",
            "no existe un comando",
        ):
            self.assertIn(needle, text, needle)

    def test_proposed_design_docs_have_explicit_banner(self) -> None:
        for path in PROPOSED_DESIGN_DOCS:
            self.assertTrue(has_proposed_banner(read(path)), path)


class PaletteConsistencyTests(unittest.TestCase):
    def test_visual_identity_uses_canonical_palette(self) -> None:
        text = read(DOCS / "VISUAL_IDENTITY.md")
        for hex_value in CANONICAL_DARK + CANONICAL_LIGHT:
            self.assertIn(hex_value.upper(), text.upper(), hex_value)
        for name in CANONICAL_NAMES:
            self.assertIn(name, text, name)
        lines = text.splitlines()
        for number, line in enumerate(lines):
            for pattern in OLD_PALETTE_PATTERNS:
                if pattern.search(line) and not context_negated(lines, number):
                    self.fail(f"término de paleta antigua en VISUAL_IDENTITY.md: {line}")
        self.assertRegex(text, r"branding/palette\.md")
        self.assertRegex(text, r"ZANKOU_DESIGN_SYSTEM\.md")

    def test_all_active_docs_have_no_old_palette_values(self) -> None:
        for path, text in active_texts().items():
            lines = text.splitlines()
            for number, line in enumerate(lines):
                for pattern in OLD_PALETTE_PATTERNS:
                    if pattern.search(line) and not context_negated(lines, number):
                        self.fail(f"{path.name}: término de paleta antigua: {line}")

    def test_gold_or_yellow_only_as_explicit_negative_policy(self) -> None:
        for path, text in active_texts().items():
            lines = text.splitlines()
            for number, line in enumerate(lines):
                if GOLD_TERMS.search(line) and not context_negated(lines, number):
                    self.fail(
                        f"{path.name}: amarillo/dorado sin contexto de prohibición: {line}"
                    )

    def test_branding_and_kde_theme_reference_canonical_source(self) -> None:
        branding = read(DOCS / "BRANDING.md")
        kde = read(DOCS / "KDE_THEME.md")
        self.assertRegex(branding, r"palette\.md")
        self.assertRegex(branding, r"ZANKOU_DESIGN_SYSTEM\.md")
        self.assertRegex(kde, r"palette\.md")
        self.assertIn("#14131B", kde.upper())
        self.assertIn("#A92D4B", kde.upper())
        adjacent = [
            (prev, curr)
            for prev, curr in zip(kde.splitlines(), kde.splitlines()[1:])
            if prev.strip() and prev.strip() == curr.strip()
        ]
        self.assertEqual(adjacent, [])
        self.assertEqual(kde.count("plasma-apply-colorscheme ZankouriaDark"), 2)


class LegacyTermsAndCommandsTests(unittest.TestCase):
    def test_no_legacy_iso_calamares_path_in_active_docs(self) -> None:
        for path, text in active_texts().items():
            for line in text.splitlines():
                if "iso/calamares" in line:
                    self.fail(f"{path.name}: referencia a Calamares legado: {line}")
        for path in HISTORICAL_FORMAL_DOCS:
            self.assertTrue(path.is_file(), path)

    def test_no_top_level_zankouria_apply_command(self) -> None:
        pattern = re.compile(r"\bzankouria\s+apply\b")
        for path, text in active_texts().items():
            lines = text.splitlines()
            for number, line in enumerate(lines):
                if pattern.search(line) and not context_negated(lines, number):
                    self.fail(f"{path.name}: comando obsoleto zankouria apply: {line}")

    def test_profile_apply_only_as_temporary_alias(self) -> None:
        alias = re.compile(r"zankouria\s+profile\s+apply\s+<id>|profile apply")
        for path, text in active_texts().items():
            lines = text.splitlines()
            for number, line in enumerate(lines):
                if not alias.search(line):
                    continue
                if context_negated(lines, number):
                    continue
                combined = context_window(lines, number).lower()
                self.assertTrue(
                    any(
                        token in combined
                        for token in (
                            "alias",
                            "temporal",
                            "obsolet",
                            "deprecad",
                            "sin `profile`",
                        )
                    ),
                    f"{path.name}: profile apply sin contexto de alias temporal: {line}",
                )

    def test_no_nonexistent_commands_or_proposed_packages_as_current(self) -> None:
        patterns = (*NONEXISTENT_COMMANDS, *PROPOSED_PACKAGE_NAMES, *PROPOSED_ROUTES)
        for path, text in active_texts().items():
            lines = text.splitlines()
            proposed_doc = path in PROPOSED_DESIGN_DOCS and has_proposed_banner(read(path))
            for number, line in enumerate(lines):
                for pattern in patterns:
                    if not pattern.search(line):
                        continue
                    if proposed_doc or context_negated(lines, number) or context_future(lines, number):
                        continue
                    self.fail(
                        f"{path.name}: comando/paquete inexistente presentado como actual: {line}"
                    )

    def test_installer_status_has_no_contradictory_claims(self) -> None:
        for path, text in active_texts().items():
            lines = text.splitlines()
            for number, line in enumerate(lines):
                lower = line.lower()
                if "único instalador" in lower and not context_negated(lines, number):
                    self.fail(f"{path.name}: 'único instalador' sin negación: {line}")
                if re.search(r"calamares[^.\n]*(?:fuera de 0\.1|sin paquete|no empaqueta)", lower):
                    if not context_negated(lines, number):
                        self.fail(f"{path.name}: contradicción de Calamares: {line}")
                if ("0.1 finalizada" in lower or "0.1 está finalizada" in lower) and not context_negated(lines, number):
                    self.fail(f"{path.name}: 0.1 finalizada sin negación: {line}")
                if "foss-only" in lower and not context_negated(lines, number):
                    # FOSS_POLICY define el término condicionalmente; el resto no debe
                    # etiquetar la base/producto como FOSS-only de forma positiva.
                    self.assertIn("solo puede indicarse", lower, f"{path.name}: FOSS-only positivo: {line}")

    def test_no_stale_state_claims_in_active_docs(self) -> None:
        stale = (
            re.compile(r"no hay\s+PRs?\s+abiertas", re.IGNORECASE),
            re.compile(r"12 PRs nuevas abiertas", re.IGNORECASE),
            re.compile(r"12 PRs abiertas del ciclo", re.IGNORECASE),
            re.compile(r"ninguna fusionada", re.IGNORECASE),
            re.compile(r"pendientes de revisi[oó]n/aprobaci[oó]n", re.IGNORECASE),
            re.compile(r"\b4af948d2\b"),
            re.compile(r"instalaci[oó]n\s+sin\s+probar", re.IGNORECASE),
            re.compile(r"la\s+instalaci[oó]n\s+a\s+disco\s+no\s+se\s+prob[oó]", re.IGNORECASE),
            re.compile(r"QEMU\s+end-to-end\s+pendiente", re.IGNORECASE),
            re.compile(r"la\s+instalaci[oó]n\s+real\s+en\s+QEMU\s+sigue\s+pendiente", re.IGNORECASE),
            re.compile(r"QEMU\s+4/4\s+del\s+ciclo\b", re.IGNORECASE),
            re.compile(r"QEMU\s+post-fusi[oó]n\s+(?:validado|completado|PASS)\b", re.IGNORECASE),
            re.compile(r"QEMU\s+post-fusi[oó]n\s+BLOCKED", re.IGNORECASE),
            re.compile(r"no se gener[oó] ISO nueva", re.IGNORECASE),
            re.compile(r"INC-04-01(?:\.\.04)?", re.IGNORECASE),
            re.compile(r"14f822a61aa301d198d58f95066ddbd00c6fd7c2", re.IGNORECASE),
            re.compile(r"deec668d19775bfd3280bd5792daf405415279e2", re.IGNORECASE),
            re.compile(r"5ea69455d2b12e06dc7cd2cdbc0d6fbdeb517785", re.IGNORECASE),
            re.compile(r"cdc6cde316c9371fb8bc1df8c8d1be3fed9524e6", re.IGNORECASE),
            re.compile(r"\bnueve paquetes\b|\b9 paquetes del build\b", re.IGNORECASE),
            re.compile(r"H-06\s*\(High", re.IGNORECASE),
        )
        for path, text in active_texts().items():
            lines = text.splitlines()
            for number, line in enumerate(lines):
                for pattern in stale:
                    if pattern.search(line) and not context_negated(lines, number):
                        self.fail(f"{path.name}: afirmación obsoleta: {line}")

    def test_project_status_reflects_cycle_state(self) -> None:
        text = strip_historical_sections(read(DOCS / "PROJECT_STATUS.md"))
        for needle in (
            "e81a1204c10a0c500b4505d226d17034164ff97f",
            "35fcb1d1fb957dd1196ea45a163f58e02e43f601",
            "a68412bae52b511acaac2afe493018ce8da1a3df",
            "MERGED",
            "0 PRs abiertas",
            "H-01 resuelta",
            "L-14",
            "M-11",
            "Firefox",
            "261 paquetes",
            "16 required",
            "8890e14938c0807777c22fceb3feccd46e4072fa9aba457d5d16bf98fad23c05",
            "arch-x86_64-2026-12-10-4eaab64d8457111e5bb1fad0d798d206453ef137d6ed548a4930b2c6398fb010",
            "0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122",
            "Bluetooth",
            "NO-GO por C-01",
            "0.1 no está finalizada",
        ):
            self.assertIn(needle, text, needle)
        for forbidden in (
            "12 PRs nuevas abiertas",
            "ninguna fusionada",
            "No hay PRs abiertas",
            "4af948d2",
            "instalación sin probar",
            "la instalación\na disco no se probó",
            "14f822a61aa301d198d58f95066ddbd00c6fd7c2",
            "deec668d19775bfd3280bd5792daf405415279e2",
            "5ea69455d2b12e06dc7cd2cdbc0d6fbdeb517785",
            "INC-04-01",
            "no se generó ISO nueva",
            "BLOCKED",
        ):
            self.assertNotIn(forbidden, text, forbidden)
        self.assertRegex(text, r"Archinstall 4\.5")
        self.assertRegex(text, r"Calamares 3\.4\.3")
        self.assertRegex(text, r"rollback")

    def test_dependencies_lock_and_main_state_match_docs(self) -> None:
        lock = read(ROOT / "dependencies.lock")
        packages_pin = re.search(r"^ZANKOURIA_PACKAGES_SHA=([0-9a-f]{40})$", lock, re.M)
        branding_pin = re.search(r"^ZANKOURIA_BRANDING_SHA=([0-9a-f]{40})$", lock, re.M)
        self.assertIsNotNone(packages_pin)
        self.assertIsNotNone(branding_pin)
        pin = packages_pin.group(1)
        self.assertEqual(branding_pin.group(1), "a68412bae52b511acaac2afe493018ce8da1a3df")
        # Integración post-fusión: el lock fija los mains congelados finales.
        self.assertEqual(pin, "35fcb1d1fb957dd1196ea45a163f58e02e43f601")
        for name in (
            "README.md",
            "docs/PROJECT_STATUS.md",
            "docs/IMPLEMENTATION_STATUS.md",
            "docs/IMPLEMENTATION_GUIDE.md",
            "docs/ROADMAP.md",
            "docs/DEPENDENCY_GRAPH.md",
            "docs/CLEAN_CHROOT_BUILD.md",
            "docs/DEPENDENCIES_LOCK_SEMANTICS.md",
        ):
            raw = read(ROOT / name) if name == "README.md" else read(DOCS / Path(name).name)
            text = " ".join(re.sub(r"(?m)^>\s?", "", raw).split())
            for needle in (
                "H-01 resuelta",
                pin,
                "a68412bae52b511acaac2afe493018ce8da1a3df",
                "e81a1204c10a0c500b4505d226d17034164ff97f",
            ):
                self.assertIn(needle, text, f"{name}: falta {needle!r}")
            for old in (
                "14f822a61aa301d198d58f95066ddbd00c6fd7c2",
                "deec668d19775bfd3280bd5792daf405415279e2",
                "5ea69455d2b12e06dc7cd2cdbc0d6fbdeb517785",
                "167c087b5b4d6f2676de90c86ac2d8d962c4ed51",
                "cdc6cde316c9371fb8bc1df8c8d1be3fed9524e6",
            ):
                self.assertNotIn(old, text, f"{name}: main/pin viejo {old}")

    def test_post_merge_iso_and_qemu_state_is_honest(self) -> None:
        for name in (
            "docs/PROJECT_STATUS.md",
            "docs/IMPLEMENTATION_STATUS.md",
            "docs/IMPLEMENTATION_GUIDE.md",
            "docs/LIVE_ISO.md",
            "docs/INSTALLATION.md",
            "docs/ARCHINSTALL.md",
            "docs/CLEAN_CHROOT_BUILD.md",
            "docs/DEPENDENCY_GRAPH.md",
            "docs/ROADMAP.md",
        ):
            text = strip_historical_sections(read(DOCS / Path(name).name))
            lower = text.lower()
            self.assertIn("c-01", lower, name)
            self.assertIn("no-go", lower, name)
            self.assertIn("0.1", lower, name)
            self.assertNotIn("inc-04-01", lower, name)
            self.assertNotIn("no se generó iso nueva", lower, name)
            self.assertNotIn("no se genero iso nueva", lower, name)
        for name in ("docs/PROJECT_STATUS.md", "docs/LIVE_ISO.md"):
            text = read(DOCS / Path(name).name)
            self.assertIn("8890e149", text, name)
            self.assertIn("0c1f2724", text, name)
            self.assertRegex(text, r"experimental|rollback", name)
        for name in ("docs/CLEAN_CHROOT_BUILD.md", "docs/DEPENDENCY_GRAPH.md"):
            text = read(DOCS / Path(name).name)
            self.assertIn("arch-x86_64-2026-12-10-4eaab64d", text, name)

    def test_post_fusion_firefox_bluetooth_packages_documented(self) -> None:
        for name in ("README.md", "docs/PROJECT_STATUS.md", "docs/IMPLEMENTATION_STATUS.md"):
            raw = read(ROOT / name) if name == "README.md" else read(DOCS / Path(name).name)
            text = " ".join(raw.split())
            self.assertIn("firefox", text.lower(), name)
            self.assertIn("diez paquetes", text, name)
            self.assertNotIn("nueve paquetes", text.lower(), name)
            self.assertNotIn("9 paquetes del build", text.lower(), name)
        for name in ("docs/LIVE_ISO.md", "docs/INSTALLATION.md", "docs/ARCHINSTALL.md"):
            self.assertIn("firefox", read(DOCS / Path(name).name).lower(), name)
        live = read(DOCS / "LIVE_ISO.md").lower()
        self.assertIn("zankouria-diagnose-bluetooth", live)
        sec = read(DOCS / "LIVE_SECURITY.md").lower()
        self.assertIn("bluetooth.service", sec)
        self.assertIn("servicios habilitados explícitamente", sec)

    def test_no_agent_cycle_labels_in_active_product_docs(self) -> None:
        agent = re.compile(r"\bAgentes?\s+\d+\b")
        evidence = re.compile(r"agent-\d+-evidence")
        external = re.compile(r"\.local/share/zankouria|informe de Agent\b")
        for path, text in active_texts().items():
            for line in text.splitlines():
                self.assertIsNone(
                    agent.search(line),
                    f"{path.name}: etiqueta interna de ciclo en documentación: {line}",
                )
                self.assertIsNone(
                    evidence.search(line),
                    f"{path.name}: referencia a evidencia externa no instalada: {line}",
                )
                self.assertIsNone(
                    external.search(line),
                    f"{path.name}: referencia externa/ruta local no instalada: {line}",
                )


class ProductFactsDocsTests(unittest.TestCase):
    def test_required_commands_paths_packages_and_installers(self) -> None:
        combined = "\n".join(text for text in active_texts().values())
        required = (
            "zankouria-calamares",
            "3.4.3-1",
            "provides=('calamares')",
            "zankouria-calamares-config",
            "zankouria-profiles",
            "zankouria-cli",
            "kdialog",
            "plasma-welcomerc",
            "zankouria welcome",
            "profile list",
            "profile show",
            "profile check",
            "profile plan",
            "profile install",
            "profile installed",
            "profile apply",
            "zankouria doctor",
            "zankouria gpu info",
            "/etc/zankouria/profile-selection.json",
            "/var/lib/zankouria/profiles/state.json",
            "/usr/share/zankouria/profiles/",
            "Archinstall 4.5",
            "Calamares",
            "no se declara 0.1",
        )
        for needle in required:
            if needle.islower():
                self.assertIn(needle, combined.lower(), needle)
            else:
                self.assertIn(needle, combined, needle)

    def test_install_docs_keep_archinstall_and_calamares_paths(self) -> None:
        installation = read(DOCS / "INSTALLATION.md")
        live = read(DOCS / "LIVE_ISO.md")
        self.assertIn("Archinstall 4.5", installation)
        self.assertIn("Calamares", installation)
        self.assertIn("ruta gráfica alternativa", installation.lower())
        self.assertIn("zankouria-calamares-config", installation)
        self.assertIn("/etc/zankouria/profile-selection.json", installation)
        self.assertIn("/var/lib/zankouria/profiles/state.json", installation)
        self.assertIn("Archinstall 4.5", live)
        self.assertIn("Calamares", live)
        self.assertIn("/usr/local/bin/zankouria-install-calamares", live)
        self.assertIn("/usr/local/bin/zankouria-archinstall", live)
        self.assertIn("/etc/calamares/settings.conf", live)
        self.assertIn("zankouria-sanitize-installed-pacman", live)

    def test_foss_policy_reflects_profile_contract(self) -> None:
        text = read(DOCS / "FOSS_POLICY.md")
        for needle in (
            "profiles/catalog/verified-packages.yaml",
            "default_enabled: false",
            "driver_auto_install: false",
            "nvidia-gpu-compute",
            "Mixed",
            "Proprietary",
            "Unknown",
            "consentimiento",
            "AUR",
            "zankouria-profiles",
            "linux-firmware",
            "intel-ucode",
            "amd-ucode",
            "M-11",
        ):
            self.assertIn(needle, text, needle)
        self.assertNotRegex(text, r"(?m)^\| `foss-only` \|")
        self.assertNotRegex(text, r"(?m)^\| `nvidia-official` \|")

    def test_foss_policy_base_exception_matches_present_profiles(self) -> None:
        policy = " ".join(read(DOCS / "FOSS_POLICY.md").split())
        # La política debe describir ambos estados sin presentar Base como FOSS-only.
        for needle in (
            "261 paquetes",
            "firefox",
            "MPL-2.0",
            "linux-firmware",
            "Mixed",
            "required",
            "16 required",
            "intel-ucode",
            "amd-ucode",
            "Proprietary",
            "opcionales condicionados por CPU",
            "excepción de firmware",
        ):
            self.assertIn(needle, policy, f"FOSS_POLICY: falta {needle!r}")
        packages_dir = os.environ.get("ZANKOURIA_PACKAGES_DIR")
        candidates = [Path(packages_dir)] if packages_dir else []
        candidates.append(ROOT / "deps" / "zankouria-packages")
        profiles_dir = None
        for candidate in candidates:
            if (candidate / "profiles" / "base" / "profile.yaml").is_file() and (
                candidate / "profiles" / "catalog" / "verified-packages.yaml"
            ).is_file():
                profiles_dir = candidate
                break
        if profiles_dir is None:
            # Sin checkout de packages (p. ej. test aislado sobre main): la
            # política ya declara el contrato condicional de ambos estados.
            return
        import yaml

        base = yaml.safe_load((profiles_dir / "profiles/base/profile.yaml").read_text(encoding="utf-8"))
        catalog = yaml.safe_load(
            (profiles_dir / "profiles/catalog/verified-packages.yaml").read_text(encoding="utf-8")
        )
        packages = base.get("packages", [])
        classes = {p["name"]: p.get("license_class") for p in catalog.get("packages", [])}
        by_name = {p["name"]: p for p in packages}
        catalog_count = len(catalog.get("packages", []))
        if "firefox" in by_name:
            # Árbol M-11 + Firefox (261 paquetes): Base 16 required (15 FOSS +
            # linux-firmware Mixed), microcódigos Proprietary opcionales y firefox FOSS.
            self.assertEqual(catalog_count, 261)
            required = [p for p in packages if p.get("role") == "required"]
            self.assertEqual(len(required), 16)
            self.assertEqual(
                sum(1 for p in required if p.get("license_class") == "FOSS"), 15
            )
            self.assertEqual(by_name["linux-firmware"].get("license_class"), "Mixed")
            self.assertEqual(by_name["linux-firmware"].get("role"), "required")
            self.assertEqual(classes.get("linux-firmware"), "Mixed")
            self.assertEqual(by_name["firefox"].get("license_class"), "FOSS")
            self.assertEqual(by_name["firefox"].get("role"), "required")
            self.assertEqual(classes.get("firefox"), "FOSS")
            for ucode in ("intel-ucode", "amd-ucode"):
                self.assertIn(ucode, by_name, ucode)
                self.assertEqual(by_name[ucode].get("license_class"), "Proprietary")
                self.assertEqual(by_name[ucode].get("role"), "optional")
                self.assertEqual(classes.get(ucode), "Proprietary")
            self.assertIn("261 paquetes", policy)
            self.assertIn("16 required", policy)
            self.assertRegex(policy, r"linux-firmware.*Mixed.*required")
            self.assertRegex(policy, r"intel-ucode.*amd-ucode|amd-ucode.*intel-ucode")
        elif "linux-firmware" in by_name:
            # Árbol M-11 (260 paquetes, lock previo al alta de Firefox).
            self.assertEqual(catalog_count, 260)
            self.assertEqual(by_name["linux-firmware"].get("license_class"), "Mixed")
            self.assertEqual(by_name["linux-firmware"].get("role"), "required")
            self.assertEqual(classes.get("linux-firmware"), "Mixed")
            for ucode in ("intel-ucode", "amd-ucode"):
                self.assertIn(ucode, by_name, ucode)
                self.assertEqual(by_name[ucode].get("license_class"), "Proprietary")
                self.assertEqual(by_name[ucode].get("role"), "optional")
                self.assertEqual(classes.get(ucode), "Proprietary")
            self.assertIn("260 paquetes", policy)
            self.assertIn("261 paquetes", policy)
            self.assertRegex(policy, r"linux-firmware.*Mixed.*required")
            self.assertRegex(policy, r"intel-ucode.*amd-ucode|amd-ucode.*intel-ucode")
        else:
            # Baseline main (254 paquetes): Base no incluye Mixed/Proprietary en
            # el manifiesto; la política mantiene la excepción documentada y el
            # contrato condicional M-11 para el árbol combinado.
            self.assertEqual(catalog_count, 254)
            mixed_in_base = [
                p["name"]
                for p in packages
                if p.get("license_class") in {"Mixed", "Proprietary", "Unknown"}
            ]
            self.assertEqual(mixed_in_base, [])
            self.assertIn("254 paquetes", policy)
            self.assertIn("excepción de firmware", policy)
            self.assertIn("260 paquetes", policy)

    def test_kde_theme_documents_welcome_and_light_scheme(self) -> None:
        text = read(DOCS / "KDE_THEME.md")
        for needle in (
            "ZankouriaLight",
            "zankouria-welcome-autostart",
            "/etc/xdg/plasma-welcomerc",
            "kdialog",
            "zankouria welcome",
        ):
            self.assertIn(needle, text, needle)

    def test_live_security_keeps_required_controls_and_no_agent_labels(self) -> None:
        text = read(DOCS / "LIVE_SECURITY.md")
        for needle in (
            "M-05",
            "sudoers",
            "sshd",
            "pacman-key",
            "private-keys-v1.d",
            "Required DatabaseRequired",
            "zankouria-dev-key",
            "limitaciones",
            "Archinstall",
            "Calamares",
        ):
            self.assertIn(needle.lower(), text.lower(), needle)
        self.assertNotRegex(text, r"\bAgentes?\s+\d+\b")


if __name__ == "__main__":
    unittest.main()
