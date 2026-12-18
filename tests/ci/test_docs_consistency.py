#!/usr/bin/env python3
"""Pruebas de coherencia documental y detección de términos heredados (M-04).

Auditan TODOS los documentos de producto de `README.md` y `docs/*.md`:
- paleta canónica Zankou y ausencia de la paleta antigua (Obsidiana/plata/oro,
  `gold.detail`, ratios heredados) y de amarillo/dorado como identidad;
- ausencia de la ruta Calamares legada `iso/calamares`, de comandos obsoletos
  (`zankouria apply` sin `profile`) y de comandos/paquetes inexistentes que no
  estén explícitamente marcados como propuesta/futuro o negados;
- comandos, rutas, paquetes e instaladores reales de los mains/ciclo;
- ausencia de etiquetas internas de ciclo/agentes y de afirmaciones obsoletas
  (0.1 finalizada, "no hay PRs abiertas", instalación "sin probar", FOSS-only
  incorrecto).

Los documentos formales/históricos (`DECISIONS.md`, `MILESTONES.md`,
`TASK_BACKLOG.md`) y las secciones marcadas como registro histórico se excluyen
explícitamente de las comprobaciones de términos heredados para no dar falsos
positivos; todo el resto de `docs/*.md` queda cubierto.
"""

from __future__ import annotations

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
            re.compile(r"instalaci[oó]n\s+sin\s+probar", re.IGNORECASE),
            re.compile(r"la\s+instalaci[oó]n\s+a\s+disco\s+no\s+se\s+prob[oó]", re.IGNORECASE),
            re.compile(r"QEMU\s+end-to-end\s+pendiente", re.IGNORECASE),
            re.compile(r"la\s+instalaci[oó]n\s+real\s+en\s+QEMU\s+sigue\s+pendiente", re.IGNORECASE),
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
            "12 PRs nuevas abiertas",
            "QEMU 4/4",
            "NO-GO por C-01",
            "0.1 no está finalizada",
            "ninguna fusionada",
        ):
            self.assertIn(needle, text, needle)
        for forbidden in (
            "No hay PRs abiertas",
            "instalación sin probar",
            "la instalación\na disco no se probó",
        ):
            self.assertNotIn(forbidden, text, forbidden)
        self.assertRegex(text, r"Archinstall 4\.5")
        self.assertRegex(text, r"Calamares 3\.4\.3")

    def test_no_agent_cycle_labels_in_active_product_docs(self) -> None:
        agent = re.compile(r"\bAgentes?\s+\d+\b")
        evidence = re.compile(r"agent-\d+-evidence")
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
