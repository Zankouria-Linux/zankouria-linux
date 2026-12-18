#!/usr/bin/env python3
"""Pruebas de coherencia documental y detección de términos heredados (M-04).

Cubren documentación de producto en `README.md` y `docs/*.md`:
- paleta canónica Zankou y ausencia de la paleta antigua (Obsidiana/plata/oro,
  `gold.detail`, ratios heredados) y de amarillo/dorado como identidad;
- ausencia de la ruta Calamares legada `iso/calamares` y de comandos obsoletos
  (`zankouria apply` sin `profile`), permitiendo menciones negativas explícitas;
- comandos, rutas, paquetes e instaladores reales de los mains;
- ausencia de etiquetas internas de ciclo y de afirmaciones de 0.1 finalizada.

Los documentos formales/históricos (`DECISIONS.md`, `MILESTONES.md`,
`TASK_BACKLOG.md`) y las secciones marcadas como registro histórico se excluyen
de las comprobaciones de términos heredados para no dar falsos positivos.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"

# Documentos activos de producto revisados en este test.
ACTIVE_DOCS = [
    ROOT / "README.md",
    DOCS / "VISUAL_IDENTITY.md",
    DOCS / "KDE_THEME.md",
    DOCS / "INSTALLATION.md",
    DOCS / "ARCHINSTALL.md",
    DOCS / "LIVE_ISO.md",
    DOCS / "LIVE_SECURITY.md",
    DOCS / "FOSS_POLICY.md",
    DOCS / "BRANDING.md",
    DOCS / "AUDIT.md",
    DOCS / "ARCHITECTURE.md",
    DOCS / "PROJECT_GOALS.md",
    DOCS / "ROADMAP.md",
    DOCS / "IMPLEMENTATION_GUIDE.md",
    DOCS / "PROJECT_STATUS.md",
    DOCS / "IMPLEMENTATION_STATUS.md",
]

# Documentos formales/de registro que conservan menciones históricas legítimas.
HISTORICAL_ONLY = [
    DOCS / "DECISIONS.md",
    DOCS / "MILESTONES.md",
    DOCS / "TASK_BACKLOG.md",
]

HISTORICAL_MARKERS = (
    "## Registro histórico",
    "### Transferencia histórica",
)

NEGATION = re.compile(
    r"\b(?:no|ni|sin|nunca|ninguno|ninguna|tampoco|prohib\w*|evitar|evita|fuera de|excluye|excluido)\b",
    re.IGNORECASE,
)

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


def context_negated(lines: list[str], index: int) -> bool:
    """True si la línea o una adyacente expresa prohibición/negación."""
    window = lines[max(0, index - 1) : index + 2]
    return any(NEGATION.search(item) for item in window)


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

    def test_active_docs_have_no_old_palette_values(self) -> None:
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
        # La línea duplicada de plasma-apply-colorscheme no debe reaparecer.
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
        for path in HISTORICAL_ONLY:
            self.assertTrue(path.is_file(), path)

    def test_no_top_level_zankouria_apply_command(self) -> None:
        pattern = re.compile(r"\bzankouria\s+apply\b")
        for path, text in active_texts().items():
            for line in text.splitlines():
                if pattern.search(line):
                    self.assertRegex(
                        line,
                        NEGATION,
                        f"{path.name}: comando obsoleto zankouria apply: {line}",
                    )

    def test_profile_apply_only_as_temporary_alias(self) -> None:
        alias = re.compile(r"zankouria\s+profile\s+apply\s+<id>|profile apply")
        for path, text in active_texts().items():
            lines = text.splitlines()
            for number, line in enumerate(lines):
                if not alias.search(line):
                    continue
                combined = " ".join(lines[max(0, number - 1) : number + 2]).lower()
                if context_negated(lines, number):
                    continue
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

    def test_installer_status_has_no_contradictory_claims(self) -> None:
        combined = "\n".join(
            read(path)
            for path in (
                ROOT / "README.md",
                DOCS / "INSTALLATION.md",
                DOCS / "ARCHINSTALL.md",
                DOCS / "LIVE_ISO.md",
                DOCS / "ARCHITECTURE.md",
                DOCS / "PROJECT_GOALS.md",
                DOCS / "ROADMAP.md",
                DOCS / "IMPLEMENTATION_GUIDE.md",
            )
        )
        for line in combined.splitlines():
            lower = line.lower()
            if "único instalador" in lower:
                self.assertRegex(line, NEGATION, line)
            if re.search(r"calamares[^.\n]*(?:fuera de 0\.1|sin paquete)", lower):
                self.assertRegex(line, NEGATION, line)
            if "0.1 finalizada" in lower or "0.1 está finalizada" in lower:
                self.assertRegex(line, NEGATION, line)

    def test_no_agent_cycle_labels_in_active_product_docs(self) -> None:
        pattern = re.compile(r"\bAgentes?\s+\d+\b")
        for path, text in active_texts().items():
            for line in text.splitlines():
                self.assertIsNone(
                    pattern.search(line),
                    f"{path.name}: etiqueta interna de ciclo en documentación: {line}",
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
        ):
            self.assertIn(needle, text, needle)
        self.assertNotRegex(text, r"(?m)^\| `foss-only` \|")
        self.assertNotRegex(text, r"(?m)^\| `nvidia-official` \|")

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
