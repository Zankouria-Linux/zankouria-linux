#!/usr/bin/env python3
"""Pruebas estáticas de composición de la ISO live con ambos instaladores.

No construyen la ISO ni ejecutan instaladores/root. Verifican lista de
paquetes, launchers .desktop y scripts, integración de assets Archinstall,
ausencia de iso/calamares legado, ausencia de secretos/claves privadas,
saneo del pacman.conf del sistema instalado y orden de build de paquetes.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROFILE = ROOT / "iso" / "profile"
AIROOT = PROFILE / "airootfs"
PACKAGES_FILE = PROFILE / "packages.x86_64"
PROFILEDEF = PROFILE / "profiledef.sh"
BUILD_ISO = ROOT / "scripts" / "build-iso.sh"
INNER_ISO = ROOT / "scripts" / "iso-build-inner.sh"
BUILD_PACKAGES = ROOT / "scripts" / "build-packages.sh"
INNER_PACKAGES = ROOT / "scripts" / "build-packages-inner.sh"
LIVE_PACMAN = AIROOT / "etc" / "pacman.conf"
LAUNCHER_CALAMARES = AIROOT / "usr" / "local" / "bin" / "zankouria-install-calamares"
LAUNCHER_ARCHINSTALL = AIROOT / "usr" / "local" / "bin" / "zankouria-archinstall"
SANITIZER = AIROOT / "usr" / "local" / "bin" / "zankouria-sanitize-installed-pacman"
DESKTOP_DIR = AIROOT / "usr" / "share" / "applications"
SKEL_DESKTOP = AIROOT / "etc" / "skel" / "Desktop"
ARCHINSTALL_REPO = ROOT / "installer" / "archinstall"
ARCHINSTALL_ISO_PATH = "/usr/share/zankouria/archinstall"

EXPECTED_PACKAGES = (
    "zankouria-base",
    "zankouria-wallpapers",
    "zankouria-branding",
    "zankouria-kde-theme",
    "zankouria-profiles",
    "zankouria-cli",
    "zankouria-keyring",
    "zankouria-calamares",
    "zankouria-calamares-config",
    "hardware-probe",
)


def parse_desktop(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    section = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            continue
        if section != "Desktop Entry" or "=" not in line:
            continue
        key, value = line.split("=", 1)
        data[key.strip()] = value.strip()
    return data


def parse_shell_array(text: str, name: str) -> list[str]:
    match = re.search(
        rf"^{re.escape(name)}=\(\s*(.*?)\s*\)", text, re.MULTILINE | re.DOTALL
    )
    if not match:
        raise AssertionError(f"no se encontró el array {name}")
    return [
        token
        for token in re.findall(r"[^\s#]+", match.group(1))
        if token
    ]


class LivePackageCompositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.packages = [
            line.strip()
            for line in PACKAGES_FILE.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        cls.package_set = set(cls.packages)

    def test_package_list_syntax_and_uniqueness(self) -> None:
        for package in self.packages:
            self.assertRegex(package, r"^[a-z0-9][a-z0-9@._+-]*$", package)
        self.assertEqual(len(self.packages), len(self.package_set), "paquetes duplicados")

    def test_required_installers_base_and_hardware(self) -> None:
        required = {
            "base",
            "linux",
            "linux-firmware",
            "intel-ucode",
            "amd-ucode",
            "mkinitcpio",
            "mkinitcpio-archiso",
            "systemd",
            "pacman",
            "pacman-mirrorlist",
            "sudo",
            "networkmanager",
            "wpa_supplicant",
            "plasma-nm",
            "bluez",
            "bluez-utils",
            "bluedevil",
            "pipewire",
            "plasma-desktop",
            "plasma-workspace",
            "sddm",
            "konsole",
            "kdialog",
            "polkit-kde-agent",
            "pciutils",
            "usbutils",
            "mesa",
            "xf86-video-amdgpu",
            "xf86-video-ati",
            "xf86-video-nouveau",
            "libva-intel-driver",
            "intel-media-driver",
            "vpl-gpu-rt",
            "libvpl",
            "vulkan-radeon",
            "vulkan-intel",
            "vulkan-nouveau",
            "squashfs-tools",
            "rsync",
            "archinstall",
            "zankouria-calamares",
            "zankouria-calamares-config",
            "zankouria-profiles",
            "zankouria-cli",
            "zankouria-base",
            "zankouria-branding",
            "zankouria-wallpapers",
            "zankouria-kde-theme",
            "firefox",
        }
        missing = sorted(required - self.package_set)
        self.assertEqual(missing, [], f"faltan paquetes en ISO: {missing}")

    def test_firefox_and_default_browser_associations_in_live(self) -> None:
        self.assertIn("firefox", self.package_set)
        mimeapps_expected = {
            "text/html": "firefox.desktop",
            "application/xhtml+xml": "firefox.desktop",
            "x-scheme-handler/http": "firefox.desktop",
            "x-scheme-handler/https": "firefox.desktop",
        }
        paths = (
            AIROOT / "etc" / "xdg" / "mimeapps.list",
            AIROOT / "etc" / "skel" / ".config" / "mimeapps.list",
        )
        for path in paths:
            self.assertTrue(path.is_file(), path)
            self.assertFalse(path.is_symlink(), path)
            section = None
            defaults: dict[str, str] = {}
            for raw in path.read_text(encoding="utf-8").splitlines():
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("[") and line.endswith("]"):
                    section = line[1:-1]
                    continue
                if section == "Default Applications" and "=" in line:
                    key, value = line.split("=", 1)
                    defaults[key.strip()] = value.strip()
            for entry, desktop in mimeapps_expected.items():
                self.assertEqual(defaults.get(entry), desktop, f"{path}: {entry}")
        kdeglobals = AIROOT / "etc" / "xdg" / "kdeglobals"
        self.assertTrue(kdeglobals.is_file(), kdeglobals)
        self.assertFalse(kdeglobals.is_symlink(), kdeglobals)
        active = [
            line.strip()
            for line in kdeglobals.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        self.assertIn("BrowserApplication=firefox.desktop", active)
        customize = (AIROOT / "root" / "customize_airootfs.sh.in").read_text(encoding="utf-8")
        for line in customize.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            self.assertNotRegex(stripped, r"\brm\b.*(?:firefox|mimeapps\.list|kdeglobals)")
            self.assertNotRegex(stripped, r"\bfirefox\b")

    def test_foss_gpu_stack_matches_archinstall_all_open_source(self) -> None:
        # Brecha L-05: el destino Calamares hereda el live; el live debe
        # incluir el stack GPU FOSS que Archinstall "All open-source" instala.
        expected = {
            "mesa",
            "xf86-video-amdgpu",
            "xf86-video-ati",
            "xf86-video-nouveau",
            "libva-intel-driver",
            "intel-media-driver",
            "vpl-gpu-rt",
            "libvpl",
            "vulkan-radeon",
            "vulkan-intel",
            "vulkan-nouveau",
        }
        self.assertEqual(sorted(expected - self.package_set), [])
        for proprietary in ("nvidia", "nvidia-utils", "nvidia-open", "libva-nvidia-driver"):
            self.assertNotIn(proprietary, self.package_set)

    def test_prohibited_packages_profiles_and_dev_keyring_absent(self) -> None:
        prohibited = {
            "zankouria-keyring",
            "linux-firmware-intel",
            "nvidia",
            "nvidia-utils",
            "nvidia-open",
            "nvidia-open-dkms",
            "cuda",
            "cuda-tools",
            "rocm-hip-sdk",
            "python-pytorch",
            "python-pytorch-cuda",
            "python-tensorflow",
            "python-jax",
            "ollama",
            "ollama-cuda",
            "llama.cpp",
            "steam",
            "wine",
            "wine-staging",
            "gamescope",
            "mangohud",
            "docker",
            "docker-compose",
            "kubernetes",
            "vllm",
        }
        found = sorted(prohibited & self.package_set)
        self.assertEqual(found, [], f"paquetes prohibidos en ISO live: {found}")

    def test_profiledef_permissions_for_launchers(self) -> None:
        text = PROFILEDEF.read_text(encoding="utf-8")
        for path in (
            "/usr/local/bin/zankouria-install-calamares",
            "/usr/local/bin/zankouria-archinstall",
            "/usr/local/bin/zankouria-sanitize-installed-pacman",
            "/etc/skel/Desktop/zankouria-install-calamares.desktop",
            "/etc/skel/Desktop/zankouria-archinstall.desktop",
        ):
            self.assertIn(f'["{path}"]="0:0:755"', text, path)


class LauncherCompositionTests(unittest.TestCase):
    def test_calamares_desktop_entry_is_visible_and_manual(self) -> None:
        desktop = DESKTOP_DIR / "zankouria-install-calamares.desktop"
        self.assertTrue(desktop.is_file(), desktop)
        data = parse_desktop(desktop)
        self.assertEqual(data.get("Type"), "Application")
        self.assertEqual(data.get("Name"), "Install Zankouria")
        self.assertEqual(data.get("Exec"), "/usr/local/bin/zankouria-install-calamares")
        self.assertEqual(data.get("Terminal"), "false")
        self.assertEqual(data.get("Icon"), "zankouria")
        self.assertNotEqual(data.get("NoDisplay"), "true")
        self.assertNotEqual(data.get("Hidden"), "true")
        exec_value = data.get("Exec", "")
        for forbidden in ("--automated", "--silent", "--yes", "sudo", "pkexec", "disk"):
            self.assertNotIn(forbidden, exec_value.lower())

    def test_archinstall_desktop_entry_is_identified_as_advanced(self) -> None:
        desktop = DESKTOP_DIR / "zankouria-archinstall.desktop"
        self.assertTrue(desktop.is_file(), desktop)
        data = parse_desktop(desktop)
        self.assertEqual(data.get("Type"), "Application")
        name = data.get("Name", "")
        self.assertIn("Archinstall", name)
        self.assertRegex(name.lower(), r"advanced|avanzado")
        self.assertEqual(data.get("Exec"), "/usr/local/bin/zankouria-archinstall")
        self.assertEqual(data.get("Terminal"), "true")
        self.assertNotEqual(data.get("NoDisplay"), "true")
        self.assertNotEqual(data.get("Hidden"), "true")
        self.assertNotIn("--silent", data.get("Exec", ""))

    def test_desktop_launchers_are_copied_to_skel_desktop(self) -> None:
        for name in (
            "zankouria-install-calamares.desktop",
            "zankouria-archinstall.desktop",
        ):
            source = DESKTOP_DIR / name
            copy = SKEL_DESKTOP / name
            self.assertTrue(copy.is_file(), copy)
            self.assertEqual(source.read_bytes(), copy.read_bytes(), name)
            self.assertTrue(copy.stat().st_mode & stat.S_IXUSR, f"{copy} no ejecutable")

    def test_no_installer_autostart_entries_or_units(self) -> None:
        self.assertFalse((AIROOT / "etc" / "xdg" / "autostart").exists())
        for path in AIROOT.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(AIROOT).as_posix()
            self.assertNotIn("autostart", rel.split("/"), rel)
            if rel.startswith(("usr/share/applications/", "etc/skel/Desktop/")):
                continue
            if path.suffix in (".service", ".timer", ".desktop", ".sh", ".in"):
                text = path.read_text(encoding="utf-8", errors="replace")
                for line in text.splitlines():
                    stripped = line.strip()
                    if stripped.startswith("#"):
                        continue
                    self.assertNotRegex(
                        stripped,
                        r"(?i)^\s*Exec(Start)?\s*=.*(calamares|zankouria-install-calamares|zankouria-archinstall|archinstall)",
                        f"autostart/ejecución automática de instalador en {rel}",
                    )
        customize = (AIROOT / "root" / "customize_airootfs.sh.in").read_text(
            encoding="utf-8"
        )
        for forbidden in (
            "calamares",
            "archinstall",
            "zankouria-install-calamares",
            "zankouria-archinstall",
            "--automated",
            "--silent",
        ):
            self.assertNotIn(forbidden, customize.lower(), forbidden)

    def _assert_tracked_executable(self, path: Path) -> None:
        """Ejecutable real y registrado 100755 en Git sin depender del umask.

        El checkout de GitHub Actions con umask 002 deja los archivos 0775
        (el modo Git sigue siendo 100755). Se exige archivo regular, no
        symlink, bit de ejecución del propietario y modo 100755 en el índice
        Git cuando .git y git están disponibles; nunca una máscara exacta del
        checkout.
        """
        self.assertTrue(path.is_file(), path)
        self.assertFalse(path.is_symlink(), path)
        self.assertTrue(
            path.stat().st_mode & stat.S_IXUSR,
            f"{path} sin bit de ejecución del propietario",
        )
        if (ROOT / ".git").exists() and shutil.which("git") is not None:
            rel = path.relative_to(ROOT).as_posix()
            listing = subprocess.run(
                ["git", "-C", str(ROOT), "ls-files", "-s", "--", rel],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(listing.returncode, 0, f"git ls-files falló para {rel}: {listing.stderr}")
            entries = [line for line in listing.stdout.splitlines() if line.strip()]
            self.assertEqual(len(entries), 1, f"entrada Git única esperada para {rel}: {entries}")
            git_mode = entries[0].split(None, 1)[0]
            self.assertEqual(git_mode, "100755", f"modo Git esperado 100755 para {rel}: {git_mode}")

    def test_launcher_scripts_are_valid_shell_and_interactive(self) -> None:
        for script in (LAUNCHER_CALAMARES, LAUNCHER_ARCHINSTALL, SANITIZER):
            self._assert_tracked_executable(script)
            result = subprocess.run(
                ["/bin/sh", "-n", str(script)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, f"{script}: {result.stderr}")

        calamares = LAUNCHER_CALAMARES.read_text(encoding="utf-8")
        self.assertIn("CALAMARES=/usr/bin/calamares", calamares)
        self.assertIn("SETTINGS=/etc/calamares/settings.conf", calamares)
        self.assertIn('exec sudo -n "$CALAMARES"', calamares)
        self.assertNotIn("pkexec", calamares)
        self.assertNotIn("--automated", calamares)
        self.assertNotIn("--silent", calamares)
        self.assertNotRegex(calamares, r"sudo\s+-n\s+.*[$]@")
        self.assertNotIn("NOPASSWD", calamares)

        archinstall = LAUNCHER_ARCHINSTALL.read_text(encoding="utf-8")
        self.assertIn("ARCHINSTALL=/usr/bin/archinstall", archinstall)
        self.assertIn("ASSETS=/usr/share/zankouria/archinstall", archinstall)
        self.assertIn("/sys/firmware/efi", archinstall)
        self.assertIn("zankouria-base-kde-$firmware.json", archinstall)
        self.assertIn('exec "$ARCHINSTALL" --config "$PRESET"', archinstall)
        self.assertIn('exec sudo -n "$ARCHINSTALL" --config "$PRESET"', archinstall)
        self.assertNotIn('"$@"', archinstall)
        code = "\n".join(
            line for line in archinstall.splitlines() if not line.lstrip().startswith("#")
        )
        for forbidden in ("--silent", "--creds", "disk_config", "NOPASSWD"):
            self.assertNotIn(forbidden, code)


class ArchinstallAssetsIntegrationTests(unittest.TestCase):
    def test_presets_install_firefox_for_both_installers(self) -> None:
        import json

        for path in sorted((ARCHINSTALL_REPO / "presets").glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertIn("firefox", data["packages"], path.name)
            self.assertIn("BrowserApplication=firefox.desktop", data["custom_commands"][0], path.name)
            self.assertIn("mimeapps.list", data["custom_commands"][0], path.name)

    def test_repo_assets_complete_without_symlinks(self) -> None:
        required = (
            "README.md",
            "validate.py",
            "credentials.example.json",
            "presets/zankouria-base-kde-uefi.json",
            "presets/zankouria-base-kde-bios.json",
            "presets/zankouria-minimal-uefi.json",
            "presets/zankouria-minimal-bios.json",
            "disk-layouts/uefi-gpt-ext4.json",
            "disk-layouts/bios-mbr-ext4.json",
        )
        for rel in required:
            self.assertTrue((ARCHINSTALL_REPO / rel).is_file(), rel)
        for path in ARCHINSTALL_REPO.rglob("*"):
            self.assertFalse(path.is_symlink(), path)

    def test_iso_profile_does_not_duplicate_installer_assets(self) -> None:
        self.assertFalse((AIROOT / "usr" / "share" / "zankouria" / "archinstall").exists())

    def test_build_iso_stages_installer_assets_fail_closed(self) -> None:
        text = BUILD_ISO.read_text(encoding="utf-8")
        self.assertIn('INSTALLER_ASSETS="$ROOT/installer/archinstall"', text)
        self.assertIn('die "installer/archinstall debe ser un directorio regular, no un symlink"', text)
        self.assertIn('"$STAGE_INPUTS/installer"', text)
        self.assertIn('cp -a --reflink=auto -- "$INSTALLER_ASSETS" "$STAGE_INPUTS/installer/archinstall"', text)

    def test_inner_copies_assets_to_stable_live_path(self) -> None:
        text = INNER_ISO.read_text(encoding="utf-8")
        self.assertIn('"$ROOT/installer/archinstall"', text)
        self.assertIn("installer/archinstall contiene symlinks", text)
        self.assertIn('ARCHINSTALL_DEST="$PROFILE/airootfs/usr/share/zankouria/archinstall"', text)
        self.assertIn('cp -a "$ROOT/installer/archinstall" "$ARCHINSTALL_DEST"', text)
        for rel in (
            "presets/zankouria-base-kde-uefi.json",
            "presets/zankouria-base-kde-bios.json",
            "disk-layouts/uefi-gpt-ext4.json",
        ):
            self.assertIn(rel, text)
        self.assertIn("ASSETS=/usr/share/zankouria/archinstall", LAUNCHER_ARCHINSTALL.read_text(encoding="utf-8"))

    def test_launcher_and_docs_use_stable_path(self) -> None:
        docs = (ROOT / "docs" / "LIVE_ISO.md").read_text(encoding="utf-8")
        for needle in (
            "/usr/share/zankouria/archinstall/",
            "zankouria-base-kde-uefi.json",
            "/usr/local/bin/zankouria-archinstall",
            "/usr/local/bin/zankouria-install-calamares",
            "/etc/calamares/settings.conf",
            "zankouria-sanitize-installed-pacman",
            "Install Zankouria",
        ):
            self.assertIn(needle, docs, needle)


class NoLegacyNoSecretsTests(unittest.TestCase):
    def test_legacy_iso_calamares_removed_and_not_referenced(self) -> None:
        self.assertFalse((ROOT / "iso" / "calamares").exists())
        self.assertFalse((AIROOT / "etc" / "calamares").exists())
        for script in (BUILD_ISO, INNER_ISO, ROOT / "iso" / "build.sh"):
            text = script.read_text(encoding="utf-8")
            self.assertNotIn("iso/calamares", text, script)

    def test_motd_foss_first_with_firmware_exception_not_foss_only(self) -> None:
        # Residual L-07: la ISO/Base incluye firmware y microcódigo como
        # excepción documentada; no debe afirmar que es solo FOSS.
        motd = (AIROOT / "etc" / "motd").read_text(encoding="utf-8")
        lowered = motd.lower()
        forbidden = "foss" + "-only"
        self.assertNotIn(forbidden, lowered)
        self.assertNotIn("foss only", lowered)
        self.assertIn("foss-first", lowered)
        self.assertIn("firmware", lowered)
        self.assertIn("microcódigo", motd)
        self.assertIn("docs/foss_policy.md", lowered)
        self.assertNotIn("0.1 finalizada", lowered)
        self.assertIn("no incluye drivers nvidia propietarios", lowered)
        self.assertIn("ni cuda", lowered)

    def test_no_private_keys_or_dev_keyring_in_iso_profile(self) -> None:
        # Concatenación deliberada: evita que el literal completo aparezca en
        # el fuente y scripts/validate-packages.sh lo confunda con una clave.
        forbidden_markers = (
            "BEGIN " + "PGP PRIVATE KEY",
            "BEGIN RSA PRIVATE KEY",
            "BEGIN EC PRIVATE KEY",
            "BEGIN OPENSSH PRIVATE KEY",
            "BEGIN ENCRYPTED PRIVATE KEY",
            "BEGIN PRIVATE KEY",
            "AGE-SECRET-KEY-",
            "PuTTY-User-Key-File",
        )
        forbidden_names = ("zankouria-dev.gpg", "id_rsa", "id_ed25519")
        for path in PROFILE.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(PROFILE).as_posix()
            name = path.name.lower()
            self.assertFalse(path.is_symlink(), f"symlink inesperado en perfil: {rel}")
            self.assertNotIn(name, forbidden_names, rel)
            self.assertFalse(name.endswith((".key", ".pem", ".p12", ".pfx")), rel)
            self.assertNotIn("private", name, rel)
            raw = path.read_bytes()
            self.assertNotIn(b"\x00", raw[:2048] if path.suffix == "" else b"", rel)
            text = raw.decode("utf-8", errors="ignore")
            for marker in forbidden_markers:
                self.assertNotIn(marker, text, f"clave privada en {rel}")
        for path in AIROOT.rglob("*"):
            if path.is_file():
                self.assertNotIn(
                    "zankouria-keyring",
                    path.read_text(encoding="utf-8", errors="ignore"),
                    path,
                )

    def test_live_pacman_signature_policy_fail_closed(self) -> None:
        text = LIVE_PACMAN.read_text(encoding="utf-8")
        match = re.search(r"(?ms)^\[zankouria\]\s*\n(.*)$", text)
        self.assertIsNotNone(match)
        block = match.group(1)
        self.assertIn("Server = file:///opt/zankouria/repo/$arch", block)
        self.assertRegex(
            block,
            r"(?m)^SigLevel\s*=\s*Required(?:\s+Database(?:Optional|Required))?$",
        )
        self.assertNotRegex(block.lower(), r"\b(trustall|never|optional)\b|\boptional\b")
        self.assertRegex(
            text,
            r"(?m)^SigLevel\s*=\s*Required(?:\s+Database(?:Optional|Required))?$",
        )
        lowered = "\n".join(
            line for line in text.splitlines() if not line.lstrip().startswith("#")
        ).lower()
        self.assertNotIn("trustall", lowered)
        self.assertNotRegex(lowered, r"(?m)^\s*siglevel\s*=.*\bnever\b")
        self.assertNotIn("skipinteg", lowered)
        for path in (BUILD_ISO, INNER_ISO, LAUNCHER_CALAMARES, LAUNCHER_ARCHINSTALL, SANITIZER):
            body = path.read_text(encoding="utf-8")
            self.assertNotIn("--skipinteg", body, path)

    def test_iso_build_scripts_copy_signed_repo_fail_closed(self) -> None:
        inner = INNER_ISO.read_text(encoding="utf-8")
        self.assertNotIn('repo/x86_64/" 2>/dev/null || true', inner)
        self.assertIn("El repositorio firmado de staging no contiene paquetes", inner)
        self.assertIn("Falta firma de paquete en repo staging", inner)
        self.assertIn("Falta firma de la base de datos del repo staging", inner)
        self.assertIn("zankouria.db.tar.zst", inner)
        self.assertIn("zankouria-keyring-*.pkg.tar.zst)", inner)
        self.assertIn("Omitido de la ISO (paquete solo dev)", inner)
        self.assertIn("La DB del repo staging incluye zankouria-keyring", inner)
        self.assertIn("zankouria-dev-key.gpg", inner)
        self.assertNotIn("PRIVATE KEY", inner)
        self.assertIn("LEGACY_DEV_KEY_UNIT=", inner)
        self.assertIn('if [ -f "$LEGACY_DEV_KEY_UNIT" ]; then', inner)
        build = BUILD_ISO.read_text(encoding="utf-8")
        self.assertIn("release|release-candidate|production-release", build)
        self.assertNotIn("PRIVATE KEY", build)

    def test_qemu_test_script_reflects_hardened_live(self) -> None:
        text = (ROOT / "scripts" / "test-iso.py").read_text(encoding="utf-8")
        self.assertNotIn('serial.wait_for("root@zankouria"', text)
        self.assertNotIn('serial.send("echo Zankouria_TEST_START")', text)
        self.assertIn("root_prompt = \"root@zankouria\" in serial.text", text)
        self.assertIn("screendump", text)
        self.assertIn("Blocked", text)
        self.assertNotIn("sudo -S", text)
        self.assertNotIn("password", text.lower().replace("contraseñas", ""))
        script = (ROOT / "scripts" / "test-iso.sh").read_text(encoding="utf-8")
        self.assertIn("test-iso.py", script)

    def test_build_pacman_profile_is_build_only_and_no_trustall(self) -> None:
        text = (PROFILE / "pacman.conf").read_text(encoding="utf-8")
        self.assertIn("solo mkarchiso/pacstrap", text)
        self.assertIn("SigLevel    = Required DatabaseOptional", text)
        self.assertIn("[zankouria]", text)
        self.assertIn("Server = @ZANKOURIA_REPO_SERVER@", text)
        lowered = "\n".join(
            line for line in text.splitlines() if not line.lstrip().startswith("#")
        ).lower()
        self.assertNotIn("trustall", lowered)
        self.assertNotRegex(lowered, r"\bnever\b")
        self.assertNotIn("skipinteg", lowered)

    def test_build_repository_signs_each_package_and_db(self) -> None:
        script = (ROOT / "scripts" / "build-repository.sh").read_text(encoding="utf-8")
        self.assertIn("--detach-sign", script)
        self.assertIn("--local-user \"$ZANKOURIA_DEV_KEY\"", script)
        self.assertIn("gpg --batch --verify \"$REPO/$base.sig\" \"$REPO/$base\"", script)
        self.assertIn("repo-add --sign --key \"$ZANKOURIA_DEV_KEY\"", script)
        self.assertIn("zankouria.db.tar.zst.sig", script)
        self.assertIn("gpg --batch --verify \"$REPO/zankouria.db.tar.zst.sig\"", script)
        self.assertIn("zankouria-keyring-*.pkg.tar.zst)", script)
        self.assertIn("Omitido del repositorio (solo dev, no va en ISO)", script)
        self.assertNotIn("PRIVATE KEY", script)


class InstalledRepoSanitizerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="zk-repo-sanitize-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "target"
        (self.root / "etc").mkdir(parents=True)
        self.conf = self.root / "etc" / "pacman.conf"

    def run_tool(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["/bin/sh", str(SANITIZER), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_removes_live_file_repo_preserves_rest_and_is_idempotent(self) -> None:
        original = LIVE_PACMAN.read_text(encoding="utf-8")
        self.conf.write_text(original, encoding="utf-8")
        expected = re.sub(
            r"(?ms)^\[zankouria\]\s*\n(?:[^\[].*\n?)*", "", original
        )
        result = self.run_tool(str(self.root))
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        after = self.conf.read_text(encoding="utf-8")
        # Comprobar líneas activas (no comentarios): el comentario del live de
        # Agente 10 menciona literalmente [zankouria] y file:///opt/zankouria y
        # el saneador debe conservarlo.
        active_after = [
            line
            for line in after.splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        self.assertFalse(
            any(re.match(r"^\s*\[zankouria\]\s*$", line) for line in active_after),
            "queda una sección activa [zankouria]",
        )
        self.assertFalse(
            any("file:///opt/zankouria" in line for line in active_after),
            "queda un Server file:///opt/zankouria activo",
        )
        self.assertEqual(after, expected)
        original_comments = [
            line for line in original.splitlines() if line.lstrip().startswith("#")
        ]
        for comment in original_comments:
            self.assertIn(comment, after.splitlines(), comment)
        self.assertEqual(after.count("Include = /etc/pacman.d/mirrorlist"), 2)
        notice = self.root / "etc" / "zankouria" / "repo-status.txt"
        self.assertTrue(notice.is_file())
        self.assertIn("ZK-030", notice.read_text(encoding="utf-8"))
        self.assertEqual(stat.S_IMODE(notice.stat().st_mode), 0o644)
        digest = self.conf.read_bytes()
        result2 = self.run_tool(str(self.root))
        self.assertEqual(result2.returncode, 0, result2.stderr)
        self.assertEqual(self.conf.read_bytes(), digest)
        self.assertIn("sin cambios", result2.stdout)

    def test_remote_or_unknown_zankouria_repo_fails_closed_unchanged(self) -> None:
        original = (
            "[options]\nSigLevel = Required DatabaseOptional\n\n"
            "[core]\nInclude = /etc/pacman.d/mirrorlist\n\n"
            "[extra]\nInclude = /etc/pacman.d/mirrorlist\n\n"
            "[zankouria]\nServer = https://repo.invalid/$arch\n"
            "SigLevel = Required DatabaseOptional\n"
        )
        self.conf.write_text(original, encoding="utf-8")
        result = self.run_tool(str(self.root))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no se modifica", result.stderr)
        self.assertEqual(self.conf.read_text(encoding="utf-8"), original)
        self.assertFalse((self.root / "etc" / "zankouria" / "repo-status.txt").exists())

    def test_missing_required_section_or_conf_fails_closed(self) -> None:
        self.conf.write_text(
            "[options]\n[zankouria]\nServer = file:///opt/zankouria/repo/$arch\n",
            encoding="utf-8",
        )
        result = self.run_tool(str(self.root))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("falta la sección [core]", result.stderr)
        missing = self.run_tool(str(Path(self.tmp.name) / "missing"))
        self.assertNotEqual(missing.returncode, 0)

    def test_sanitizer_has_no_network_or_fictitious_urls(self) -> None:
        text = SANITIZER.read_text(encoding="utf-8")
        for forbidden in (
            "curl",
            "wget",
            "https://",
            "http://",
            "example.invalid",
            "example.com",
            "TrustAll",
            "--skipinteg",
        ):
            self.assertNotIn(forbidden, text, forbidden)

    def test_live_repo_is_local_file_only(self) -> None:
        text = LIVE_PACMAN.read_text(encoding="utf-8")
        servers = re.findall(
            r"(?ms)^\[zankouria\]\s*\n((?:[^\[].*\n?)*)", text
        )
        self.assertEqual(len(servers), 1)
        block = servers[0]
        self.assertIn("Server = file:///opt/zankouria/repo/$arch", block)
        self.assertNotRegex(block, r"https?://|example\.")


class PackageBuildOrderTests(unittest.TestCase):
    def test_expected_package_set_and_order_in_both_builders(self) -> None:
        host = parse_shell_array(BUILD_PACKAGES.read_text(encoding="utf-8"), "EXPECTED_PACKAGES")
        inner = parse_shell_array(INNER_PACKAGES.read_text(encoding="utf-8"), "EXPECTED_PACKAGES")
        self.assertEqual(host, list(EXPECTED_PACKAGES))
        self.assertEqual(inner, list(EXPECTED_PACKAGES))

    def test_expected_package_set_is_complete_and_unique(self) -> None:
        self.assertEqual(len(EXPECTED_PACKAGES), 10)
        self.assertEqual(len(set(EXPECTED_PACKAGES)), len(EXPECTED_PACKAGES))
        self.assertIn("hardware-probe", EXPECTED_PACKAGES)
        for script in (BUILD_PACKAGES, INNER_PACKAGES):
            names = parse_shell_array(script.read_text(encoding="utf-8"), "EXPECTED_PACKAGES")
            self.assertEqual(len(names), len(set(names)), f"duplicados en {script}")

    def test_dependency_order_is_explicit(self) -> None:
        inner = parse_shell_array(INNER_PACKAGES.read_text(encoding="utf-8"), "EXPECTED_PACKAGES")
        index = {name: pos for pos, name in enumerate(inner)}
        self.assertLess(index["zankouria-wallpapers"], index["zankouria-branding"])
        self.assertLess(index["zankouria-branding"], index["zankouria-kde-theme"])
        self.assertLess(index["zankouria-profiles"], index["zankouria-cli"])
        self.assertLess(index["zankouria-calamares"], index["zankouria-calamares-config"])
        text = INNER_PACKAGES.read_text(encoding="utf-8")
        self.assertIn('build_names=("${EXPECTED_PACKAGES[@]}")', text)
        self.assertIn('read_pkgname', text)
        self.assertIn("install_built_packages_in_chroot", text)
        self.assertIn("Dependencias Zankouria no satisfechas por el orden de build", text)
        self.assertIn("complete_set", text)

    def test_inner_complete_set_matches_expected_packages(self) -> None:
        text = INNER_PACKAGES.read_text(encoding="utf-8")
        match = re.search(
            r"complete_set = sorted\(p\[\"name\"\] for p in packages\) == sorted\(\[(.*?)\]\)",
            text,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        names = re.findall(r'"([a-z0-9-]+)"', match.group(1))
        self.assertEqual(sorted(names), sorted(EXPECTED_PACKAGES))
        self.assertIn('e_pkgname', text)
        self.assertIn('read_pkgname', text)
        self.assertNotIn('"$name" = "calamares"', text)

    def test_required_paths_cover_new_packages(self) -> None:
        text = INNER_PACKAGES.read_text(encoding="utf-8")
        for name, path in (
            ("zankouria-profiles", "usr/share/zankouria/profiles/validate_profiles.py"),
            ("zankouria-profiles", "usr/share/zankouria/profiles/catalog/verified-packages.yaml"),
            ("zankouria-calamares", "usr/bin/calamares"),
            ("zankouria-calamares-config", "etc/calamares/settings.conf"),
            ("hardware-probe", "usr/bin/hardware-probe"),
        ):
            self.assertRegex(text, rf"(?m)^\s*{re.escape(name)}\)")
            self.assertIn(path, text)

    def test_internal_preinstall_uses_disposable_copy_without_touching_base_policy(self) -> None:
        text = INNER_PACKAGES.read_text(encoding="utf-8")
        start = text.index("install_built_packages_in_chroot() {")
        end = text.index("\n}\n", start) + 3
        func = text[start:end]
        with tempfile.TemporaryDirectory(prefix="zk-built-preinstall-") as tmp_name:
            tmp = Path(tmp_name)
            copydir = tmp / "copydir"
            (copydir / "etc").mkdir(parents=True)
            (copydir / "etc" / "pacman.conf").write_text(
                "[options]\nSigLevel = Required DatabaseOptional\n"
                "LocalFileSigLevel = Required\n",
                encoding="utf-8",
            )
            pkg_stage = tmp / "stage"
            pkg_stage.mkdir()
            (pkg_stage / "zankouria-profiles-0.1.0-1-any.pkg.tar.zst").write_bytes(b"pkg\n")
            log = tmp / "arch-nspawn.log"
            script = (
                "set -euo pipefail\n"
                f"PKG_STAGE={str(pkg_stage)!r}\n"
                f"LOG_STAGE={str(tmp)!r}\n"
                "log() { printf '%s\\n' \"$*\" >> \"${LOG_FILE:?}\"; }\n"
                "arch-nspawn() { log \"$@\"; }\n"
                + func
                + f"install_built_packages_in_chroot {str(copydir)!r} testpkg\n"
            )
            env = os.environ.copy()
            env["LOG_FILE"] = str(log)
            result = subprocess.run(
                ["bash", "-c", script],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            invocation = log.read_text(encoding="utf-8")
            self.assertIn("--config /etc/pacman-local.conf", invocation)
            self.assertIn("-U --noconfirm --nodeps --nodeps", invocation)
            self.assertIn("/var/lib/zankouria-built/zankouria-profiles-0.1.0-1-any.pkg.tar.zst", invocation)
            self.assertFalse((copydir / "var" / "lib" / "zankouria-built").exists())
            self.assertFalse((copydir / "etc" / "pacman-local.conf").exists())
            self.assertEqual(
                (copydir / "etc" / "pacman.conf").read_text(encoding="utf-8"),
                "[options]\nSigLevel = Required DatabaseOptional\n"
                "LocalFileSigLevel = Required\n",
            )

    def test_read_pkgname_maps_pkgbuild_without_host_eval(self) -> None:
        for script in (BUILD_PACKAGES, INNER_PACKAGES):
            text = script.read_text(encoding="utf-8")
            start = text.index("read_pkgname() {")
            end = text.index("\n}\n", start) + 3
            func = text[start:end]
            with tempfile.TemporaryDirectory(prefix="zk-pkgname-") as tmp_name:
                tmp = Path(tmp_name)
                good = tmp / "good"
                good.write_text("pkgname=zankouria-calamares\n", encoding="utf-8")
                quoted = tmp / "quoted"
                quoted.write_text('pkgname="zankouria-base" # comment\n', encoding="utf-8")
                bad = tmp / "bad"
                bad.write_text("pkgname=$dynamic\n", encoding="utf-8")
                for path, expected in ((good, "zankouria-calamares"), (quoted, "zankouria-base")):
                    result = subprocess.run(
                        ["bash", "-c", f"set -euo pipefail\n{func}\nread_pkgname {str(path)!r}"],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout.strip(), expected)
                result = subprocess.run(
                    ["bash", "-c", f"set -euo pipefail\n{func}\nread_pkgname {str(bad)!r}"],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertNotEqual(result.returncode, 0)

    def test_build_packages_sh_compares_sorted_set(self) -> None:
        text = BUILD_PACKAGES.read_text(encoding="utf-8")
        self.assertIn("expected_sorted", text)
        self.assertIn("sort", text)
        self.assertNotIn("los seis paquetes", text.lower())


if __name__ == "__main__":
    unittest.main()
