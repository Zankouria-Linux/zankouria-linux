#!/usr/bin/env python3
"""Pruebas de la integración Archinstall 4.5 de Zankouria Linux.

No ejecutan archinstall, pacman, parted ni operaciones sobre dispositivos
reales. Las pruebas del script post-install usan raíces temporales y fixtures;
si el paquete real de Archinstall 4.5 está disponible en Python, verifican
además que los presets se parsean con su `ArchConfig.from_config`.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
INSTALLER = ROOT / "installer" / "archinstall"
PRESETS = INSTALLER / "presets"
LAYOUTS = INSTALLER / "disk-layouts"
CREDS = INSTALLER / "credentials.example.json"
VALIDATOR_PATH = INSTALLER / "validate.py"
POST_INSTALL_SCRIPT = INSTALLER / "post-install" / "apply-system-config.py"
POST_INSTALL_MARKER = "ZANKOURIA_POST_INSTALL"

try:  # La prueba real solo corre cuando el entorno tiene Archinstall 4.5.
    from archinstall.lib.args import ArchConfig, Arguments
except Exception:  # pragma: no cover - hosted-safe sin Archinstall
    ArchConfig = None  # type: ignore[assignment]
    Arguments = None  # type: ignore[assignment]

LIVE_PACMAN_CONF = """\
#
# pacman.conf del sistema live e instalado.
#
[options]
HoldPkg     = pacman glibc
Architecture = auto
Color
CheckSpace
ParallelDownloads = 5
SigLevel    = Required DatabaseOptional
LocalFileSigLevel = Required
RemoteFileSigLevel = Required

[core]
Include = /etc/pacman.d/mirrorlist

[extra]
Include = /etc/pacman.d/mirrorlist

[zankouria]
Server = file:///opt/zankouria/repo/$arch
SigLevel = Required DatabaseRequired
"""

CLEAN_PACMAN_CONF = """\
#
# pacman.conf del sistema live e instalado.
#
[options]
HoldPkg     = pacman glibc
Architecture = auto
Color
CheckSpace
ParallelDownloads = 5
SigLevel    = Required DatabaseOptional
LocalFileSigLevel = Required
RemoteFileSigLevel = Required

[core]
Include = /etc/pacman.d/mirrorlist

[extra]
Include = /etc/pacman.d/mirrorlist
"""

MIRRORLIST = """\
##
## Arch Linux repository mirrorlist
##
Server = https://geo.mirror.pkgbuild.com/$repo/os/$arch
"""

# Mirrorlist real observado en destinos Archinstall BIOS/UEFI: custom_servers
# del preset antepuestos al mirrorlist activo de pacman-mirrorlist.
OBSERVED_DUPLICATE_MIRRORLIST = """\
## Custom Servers
Server = https://geo.mirror.pkgbuild.com/$repo/os/$arch
Server = https://fastly.mirror.pkgbuild.com/$repo/os/$arch

##
## Arch Linux repository mirrorlist
## Generated on 2026-06-10
##
Server = https://fastly.mirror.pkgbuild.com/$repo/os/$arch
Server = https://geo.mirror.pkgbuild.com/$repo/os/$arch
Server = https://ftpmirror.infania.net/mirror/archlinux/$repo/os/$arch
Server = https://mirror.rackspace.com/archlinux/$repo/os/$arch
"""
CLI_REPO_PATH = (
    ROOT / "deps" / "zankouria-packages" / "packages" / "tools"
    / "zankouria-cli" / "zankourialib" / "repo.py"
)
CLI_PACKAGE_DIR = CLI_REPO_PATH.parent.parent


def evaluate_with_real_cli_repo(conf_path: Path) -> dict:
    """Ejecuta el evaluador real importando el paquete completo zankourialib."""
    code = (
        "import json, sys\n"
        "from zankourialib.repo import evaluate_pacman_conf\n"
        "r = evaluate_pacman_conf(sys.argv[1])\n"
        "out = {k: r.get(k) for k in ('present', 'errors', 'duplicates', 'contradictions')}\n"
        "out['repos'] = [\n"
        "    {'name': x.name, 'secure': bool(x.secure), 'servers': list(x.servers),\n"
        "     'insecure_reasons': list(x.insecure_reasons)}\n"
        "    for x in r['repos']\n"
        "]\n"
        "print(json.dumps(out))\n"
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = str(CLI_PACKAGE_DIR) + (
        os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
    )
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(
        [sys.executable, "-c", code, str(conf_path)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"evaluador CLI falló (rc={proc.returncode}): {proc.stderr}")
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"salida no JSON del evaluador CLI: {proc.stdout!r}") from exc

REQUIRED_PACKAGES = ("zankouria-base", "zankouria-cli", "zankouria-profiles", "firefox")
TEST_UID, TEST_GID = (1000, 1000) if os.getuid() == 0 else (os.getuid(), os.getgid())


def passwd_line(
    name: str,
    uid: int = TEST_UID,
    gid: int = TEST_GID,
    home: str | None = None,
    shell: str = "/usr/bin/bash",
) -> str:
    home = home if home is not None else f"/home/{name}"
    return f"{name}:x:{uid}:{gid}::{home}:{shell}\n"


def write_passwd(root: Path, entries: list[str]) -> None:
    passwd = root / "etc" / "passwd"
    passwd.parent.mkdir(parents=True, exist_ok=True)
    passwd.write_text(
        "root:x:0:0::/root:/usr/bin/bash\n" + "".join(entries),
        encoding="utf-8",
    )


def make_home(root: Path, name: str, *, uid: int = TEST_UID, gid: int = TEST_GID) -> Path:
    home = root / "home" / name
    home.mkdir(parents=True, exist_ok=True)
    os.chmod(home, 0o700)
    os.chown(home, uid, gid)
    return home


def load_post_install_module():
    spec = importlib.util.spec_from_file_location(
        "zankouria_archinstall_post_install", POST_INSTALL_SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def load_validator():
    spec = importlib.util.spec_from_file_location("zankouria_archinstall_validate", VALIDATOR_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


V = load_validator()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def embedded_script(preset: dict) -> str:
    command = preset["custom_commands"][0]
    prefix = f"python3 - <<'{POST_INSTALL_MARKER}'\n"
    assert command.startswith(prefix), command[:80]
    suffix = f"{POST_INSTALL_MARKER}\n"
    assert command.endswith(suffix), command[-80:]
    return command[len(prefix):-len(suffix)]


def make_target_root(base: Path, *, pacman_conf: str = LIVE_PACMAN_CONF,
                     mirrorlist: str | None = MIRRORLIST,
                     packages=REQUIRED_PACKAGES, dev_key: bool = False,
                     extra_local_entries: tuple[str, ...] = ()) -> Path:
    root = base
    (root / "etc/pacman.d").mkdir(parents=True, exist_ok=True)
    (root / "etc/pacman.conf").write_text(pacman_conf, encoding="utf-8")
    if mirrorlist is not None:
        (root / "etc/pacman.d/mirrorlist").write_text(mirrorlist, encoding="utf-8")
    local_db = root / "var/lib/pacman/local"
    local_db.mkdir(parents=True, exist_ok=True)
    for package in packages:
        (local_db / f"{package}-0.1.0-1").mkdir()
    for entry in extra_local_entries:
        (local_db / entry).mkdir()
    desktop = root / "usr/share/applications/firefox.desktop"
    desktop.parent.mkdir(parents=True, exist_ok=True)
    desktop.write_text(
        "[Desktop Entry]\nType=Application\nName=Firefox\nExec=firefox %u\n",
        encoding="utf-8",
    )
    if dev_key:
        key = root / "usr/share/zankouria/keys/zankouria-dev.gpg"
        key.parent.mkdir(parents=True, exist_ok=True)
        key.write_bytes(b"dev-key-fixture")
    write_passwd(root, [passwd_line("tester")])
    make_home(root, "tester")
    return root


def run_post_install(root: Path, script: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", script, "--root", str(root), *args],
        text=True,
        capture_output=True,
        check=False,
    )


class ArchinstallRepositoryTests(unittest.TestCase):
    def test_expected_files_exist(self) -> None:
        for path in (
            INSTALLER / "README.md",
            VALIDATOR_PATH,
            CREDS,
            POST_INSTALL_SCRIPT,
            ROOT / "docs" / "ARCHINSTALL.md",
            ROOT / "docs" / "INSTALLATION.md",
            LAYOUTS / "README.md",
        ):
            self.assertTrue(path.is_file(), str(path))
        self.assertEqual(
            sorted(p.name for p in PRESETS.glob("*.json")),
            [
                "zankouria-base-kde-bios.json",
                "zankouria-base-kde-uefi.json",
                "zankouria-minimal-bios.json",
                "zankouria-minimal-uefi.json",
            ],
        )
        self.assertEqual(
            sorted(p.name for p in LAYOUTS.glob("*.json")),
            ["bios-mbr-ext4.json", "uefi-gpt-ext4.json"],
        )

    def test_foss_label_precise_with_firmware_exception(self) -> None:
        # Residual L-07: la Base incluye firmware/microcódigo como excepción
        # declarada; no debe etiquetarse como solo FOSS.
        readme = (INSTALLER / "README.md").read_text(encoding="utf-8")
        validator = VALIDATOR_PATH.read_text(encoding="utf-8")
        forbidden = "foss" + "-only"
        for text in (readme, validator):
            lowered = text.lower()
            self.assertNotIn(forbidden, lowered)
            self.assertNotIn("foss only", lowered)
        self.assertIn("foss-first", readme.lower())
        self.assertIn("firmware", readme.lower())
        self.assertIn("microcódigo", readme)
        self.assertIn("docs/foss_policy.md", readme.lower())
        self.assertIn("foss-first", validator.lower())
        self.assertIn("firmware", validator.lower())
        self.assertIn("perfil explícito", validator.lower())

    def test_validator_cli_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(VALIDATOR_PATH)],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Validación Archinstall correcta", result.stdout)

    def test_repository_validation_function(self) -> None:
        lines = V.validate_repository(PRESETS, LAYOUTS, CREDS)
        self.assertEqual(len(lines), 7)

    def test_presets_are_valid_and_safe(self) -> None:
        for path in sorted(PRESETS.glob("*.json")):
            data = read_json(path)
            V.validate_preset(data, path.name)
            self.assertNotIn("disk_config", data, path.name)
            self.assertNotIn("auth_config", data, path.name)
            self.assertNotIn("users", data, path.name)
            self.assertNotIn("root_enc_password", data, path.name)
            self.assertNotIn("additional-repositories", data, path.name)
            self.assertNotIn("mirror_config", data, path.name)
            self.assertEqual(data["version"], "4.5")
            self.assertEqual(data["script"], "guided")
            self.assertEqual(data["hostname"], "zankouria")
            self.assertEqual(data["kernels"], ["linux"])
            self.assertEqual(data["timezone"], "UTC")
            self.assertTrue(data["ntp"])
            self.assertEqual(data["network_config"], {"type": "nm"})
            self.assertEqual(data["locale_config"]["sys_lang"], "en_US.UTF-8")
            self.assertEqual(data["swap"], {"enabled": True, "algorithm": "zstd"})
            self.assertEqual(
                data["services"], ["NetworkManager.service", "bluetooth.service"]
            )
            self.assertEqual(data["app_config"]["audio_config"], {"audio": "pipewire"})
            self.assertEqual(data["app_config"]["bluetooth_config"], {"enabled": True})
            self.assertEqual(data["bootloader_config"]["uki"], False)
            self.assertEqual(data["bootloader_config"]["removable"], False)
            self.assertNotIn("intel-ucode", data["packages"])
            self.assertNotIn("amd-ucode", data["packages"])
            self.assertNotIn("iwd", data["packages"])
            self.assertNotIn("zankouria-keyring", data["packages"])
            forbidden_profile_packages = {
                "python-pytorch", "tensorflow", "ollama", "llama-cpp", "steam",
                "cuda", "cudnn", "nvidia-utils", "nvidia-open-dkms", "rocm-hip-sdk",
                "hip-runtime-amd", "intel-oneapi-basekit",
            }
            self.assertFalse(forbidden_profile_packages & set(data["packages"]), path.name)
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("file:///opt/zankouria", text)
            self.assertNotIn("TrustAll", text)
            self.assertNotIn("--skipinteg", text)
            self.assertNotIn("SigLevel = Never", text)
            self.assertNotIn("$y$", text)
            self.assertNotIn("$6$", text)
            self.assertNotIn("$argon2", text)

    def test_minimal_and_kde_selection(self) -> None:
        expected_kde = {
            "zankouria-base",
            "zankouria-cli",
            "zankouria-profiles",
            "zankouria-branding",
            "zankouria-wallpapers",
            "zankouria-kde-theme",
            "firefox",
            "plasma-nm",
            "bluedevil",
            "dolphin",
            "kate",
            "konsole",
            "ark",
        }
        expected_minimal = {"zankouria-base", "zankouria-cli", "zankouria-profiles", "firefox"}
        for flow in ("uefi", "bios"):
            kde = read_json(PRESETS / f"zankouria-base-kde-{flow}.json")
            minimal = read_json(PRESETS / f"zankouria-minimal-{flow}.json")
            self.assertEqual(set(kde["packages"]), expected_kde)
            self.assertEqual(set(minimal["packages"]), expected_minimal)
            self.assertEqual(kde["profile_config"]["profile"]["main"], "Desktop")
            self.assertEqual(kde["profile_config"]["profile"]["details"], ["KDE Plasma"])
            self.assertEqual(
                kde["profile_config"]["profile"]["custom_settings"],
                {"KDE Plasma": {"plasma_flavor": "plasma-meta"}},
            )
            self.assertEqual(kde["profile_config"]["greeter"], "sddm")
            self.assertEqual(kde["profile_config"]["gfx_driver"], "All open-source")
            self.assertEqual(minimal["profile_config"]["profile"]["main"], "Minimal")
            self.assertNotIn("greeter", minimal["profile_config"])
            self.assertIn("noto-fonts", kde["app_config"]["fonts_config"]["fonts"])
            self.assertNotIn("fonts_config", minimal["app_config"])

    def test_uefi_and_bios_flows_match(self) -> None:
        for name in ("zankouria-base-kde", "zankouria-minimal"):
            uefi = read_json(PRESETS / f"{name}-uefi.json")
            bios = read_json(PRESETS / f"{name}-bios.json")
            self.assertEqual(uefi["bootloader_config"]["bootloader"], "Systemd-boot")
            self.assertFalse(uefi["bootloader_config"]["uki"])
            self.assertEqual(bios["bootloader_config"]["bootloader"], "Grub")
            self.assertFalse(bios["bootloader_config"]["uki"])
            self.assertEqual(uefi["profile_config"], bios["profile_config"])
            self.assertEqual(uefi["packages"], bios["packages"])
            self.assertEqual(uefi["services"], bios["services"])

    def test_disk_layout_templates_are_safe_placeholders(self) -> None:
        for path in sorted(LAYOUTS.glob("*.json")):
            data = read_json(path)
            V.validate_disk_layout(data, path.name)
            mod = data["device_modifications"][0]
            self.assertEqual(mod["device"], "/dev/CHANGE_ME")
            self.assertTrue(mod["wipe"])
            self.assertNotRegex(path.read_text(), r"/dev/(?:sd|nvme|vd|hd|xvd|disk)")
        uefi = read_json(LAYOUTS / "uefi-gpt-ext4.json")
        parts = uefi["device_modifications"][0]["partitions"]
        self.assertEqual([p["mountpoint"] for p in parts], ["/boot", "/"])
        self.assertEqual(parts[0]["fs_type"], "fat32")
        self.assertEqual(parts[0]["flags"], ["esp", "boot"])
        self.assertIn("esp", parts[0]["flags"])
        self.assertIn("boot", parts[0]["flags"])
        # Geometría ficticia: ESP 1 GiB en 1 MiB; raíz ext4 contigua de 30 GiB.
        esp_start_mib = 1
        esp_size_mib = 1024
        root_start_mib = 1025
        root_size_mib = 30 * 1024
        self.assertGreaterEqual(esp_start_mib, 1)
        self.assertEqual(parts[0]["start"]["value"], esp_start_mib)
        self.assertEqual(parts[0]["size"]["value"], esp_size_mib)
        self.assertEqual(parts[0]["size"]["unit"], "MiB")
        self.assertEqual(parts[1]["start"]["value"], root_start_mib)
        self.assertEqual(parts[1]["size"]["value"], 30)
        self.assertEqual(parts[1]["size"]["unit"], "GiB")
        self.assertEqual(root_start_mib + root_size_mib, 1 + 1024 + 30 * 1024)
        bios = read_json(LAYOUTS / "bios-mbr-ext4.json")
        root = bios["device_modifications"][0]["partitions"][0]
        self.assertEqual(root["mountpoint"], "/")
        self.assertIn("boot", root["flags"])
        self.assertNotIn("esp", root["flags"])
        self.assertEqual(root["fs_type"], "ext4")
        self.assertNotIn("fat32", {p["fs_type"] for p in bios["device_modifications"][0]["partitions"]})

    def test_uefi_layout_requires_esp_flag(self) -> None:
        # Regresión QEMU UEFI (Agente 11): flags ["boot"] sin "esp" crea GPT ESP
        # pero Archinstall 4.5 no detecta efi_partition y falla systemd-boot.
        bad = read_json(LAYOUTS / "uefi-gpt-ext4.json")
        bad["device_modifications"][0]["partitions"][0]["flags"] = ["boot"]
        with self.assertRaises(V.ValidationError):
            V.validate_disk_layout(bad, "uefi-gpt-ext4.json")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "presets").mkdir()
            (root / "layouts").mkdir()
            shutil.copy(
                PRESETS / "zankouria-base-kde-uefi.json",
                root / "presets/zankouria-base-kde-uefi.json",
            )
            (root / "layouts/uefi-gpt-ext4.json").write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaises(V.ValidationError):
                V.validate_repository(root / "presets", root / "layouts", CREDS)
        bad = read_json(LAYOUTS / "uefi-gpt-ext4.json")
        bad["device_modifications"][0]["partitions"][0]["flags"] = ["esp"]
        with self.assertRaises(V.ValidationError):
            V.validate_disk_layout(bad, "uefi-gpt-ext4.json")
        bios = read_json(LAYOUTS / "bios-mbr-ext4.json")
        bios["device_modifications"][0]["partitions"][0]["flags"] = ["boot", "esp"]
        with self.assertRaises(V.ValidationError):
            V.validate_disk_layout(bios, "bios-mbr-ext4.json")
        bad = read_json(LAYOUTS / "uefi-gpt-ext4.json")
        bad["device_modifications"][0]["partitions"][0]["flags"] = ["esp", "boot", "esp"]
        with self.assertRaises(V.ValidationError):
            V.validate_disk_layout(bad, "uefi-gpt-ext4.json")

    def test_post_install_is_canonical_versioned_script(self) -> None:
        canonical = POST_INSTALL_SCRIPT.read_text(encoding="utf-8")
        self.assertTrue(canonical.endswith("\n"))
        for path in sorted(PRESETS.glob("*.json")):
            data = read_json(path)
            command = data["custom_commands"][0]
            self.assertEqual(len(data["custom_commands"]), 1)
            self.assertEqual(command, f"python3 - <<'{POST_INSTALL_MARKER}'\n{canonical}{POST_INSTALL_MARKER}\n")
            self.assertEqual(embedded_script(data), canonical)
            for marker in (
                "/etc/pacman.conf",
                "/etc/zankouria/profile-selection.json",
                "/etc/zankouria/perfiles-pendientes.txt",
                "/etc/zankouria/repo-status.txt",
                "/etc/passwd",
                "resolve_target_users",
                "zankouria profile list",
                "zankouria profile show <id>",
                "zankouria profile plan <id>",
                "zankouria profile install <id>",
            ):
                self.assertIn(marker, canonical)
            self.assertNotIn("profile apply", command.lower())
            self.assertNotIn("--silent", command.lower())
            self.assertNotIn("TrustAll", command)
            self.assertNotIn("--skipinteg", command)
            for pattern in V.DANGEROUS_COMMAND_PATTERNS:
                self.assertIsNone(pattern.search(command), pattern.pattern)

    def test_credentials_template_has_no_real_secrets(self) -> None:
        data = read_json(CREDS)
        V.validate_credentials_template(data)
        self.assertEqual(data["root_enc_password"], "REPLACE_WITH_YESCRYPT_HASH")
        user = data["users"][0]
        self.assertTrue(user["sudo"])
        self.assertEqual(user["username"], "REPLACE_WITH_USERNAME")
        self.assertEqual(user["enc_password"], "REPLACE_WITH_YESCRYPT_HASH")
        text = CREDS.read_text(encoding="utf-8")
        self.assertNotIn("$y$", text)
        self.assertNotIn("!password", text)
        self.assertNotIn('"password"', text)

    def test_validator_has_no_destructive_or_exec_imports(self) -> None:
        source = VALIDATOR_PATH.read_text(encoding="utf-8")
        self.assertNotIn("subprocess", source)
        self.assertNotIn("os.system", source)
        self.assertNotIn("Popen", source)
        self.assertNotIn("shutil", source)
        self.assertNotIn("/dev/sd", source)
        self.assertNotIn("/dev/nvme", source)
        script_source = POST_INSTALL_SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("subprocess", script_source)
        self.assertNotIn("os.system", script_source)
        self.assertNotIn("Popen", script_source)
        self.assertNotRegex(script_source, r"systemctl\s+(?:enable|disable|start|stop)")
        self.assertNotIn("--skipinteg", script_source)
        self.assertNotIn("TrustAll", script_source)

    def test_documentation_covers_required_ux(self) -> None:
        installation = (ROOT / "docs" / "INSTALLATION.md").read_text(encoding="utf-8")
        technical = (ROOT / "docs" / "ARCHINSTALL.md").read_text(encoding="utf-8")
        combined = installation + "\n" + technical
        for needle in (
            "Archinstall 4.5",
            "Calamares",
            "Systemd-boot",
            "Grub",
            "KDE Plasma",
            "sddm",
            "NetworkManager",
            "NetworkManager.service",
            "bluetooth.service",
            "plasma-nm",
            "bluedevil",
            "bluez-utils",
            "wpa_supplicant",
            "iwd",
            "firefox",
            "firefox.desktop",
            "mimeapps.list",
            "BrowserApplication=firefox.desktop",
            "/etc/passwd",
            "--user",
            "ownership",
            "zankouria-profiles",
            "/usr/share/zankouria/archinstall/",
            "/usr/share/zankouria/profiles/",
            "/etc/zankouria/profile-selection.json",
            "/etc/zankouria/repo-status.txt",
            "profile-selection.json",
            "Microcódigo",
            "microcódigo",
            "GenuineIntel",
            "AuthenticAMD",
            "VM",
            "microcode",
            "initramfs",
            "archinstall",
            "zankouria profile list",
            "zankouria profile show <id>",
            "zankouria profile plan <id>",
            "zankouria profile install <id>",
            "zankouria profile apply <id>",
            "development",
            "ai-ml",
            "data-engineering",
            "local-llm",
            "gaming",
            "amd-gpu-compute",
            "nvidia-gpu-compute",
            "intel-gpu-compute",
            "schema_version",
            "requires_explicit_consent",
            "driver_auto_install",
            "Mixed",
            "Proprietary",
            "multilib",
            "modelos",
            "confirmación",
            "/dev/CHANGE_ME",
            "wipe: true",
            "ZK-048",
            "ruta gráfica alternativa",
            "mirrorlist",
            "custom_servers",
            'flags: ["esp", "boot"]',
            "partitionflag.esp",
            "could not detect efi system partition",
        ):
            self.assertIn(needle, combined.lower() if needle.islower() else combined, needle)
        self.assertNotIn("0.1 instalable validada", combined)
        self.assertIn("no se declara 0.1 instalable", combined.lower())
        self.assertNotIn("Calamares queda fuera de 0.1", combined)
        self.assertNotIn("único instalador", combined)


class ArchinstallNegativeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.kde = read_json(PRESETS / "zankouria-base-kde-uefi.json")
        self.minimal = read_json(PRESETS / "zankouria-minimal-uefi.json")
        self.layout = read_json(LAYOUTS / "uefi-gpt-ext4.json")
        self.creds = read_json(CREDS)

    def test_unknown_profile_is_rejected(self) -> None:
        bad = copy.deepcopy(self.kde)
        bad["profile_config"]["profile"]["main"] = "UnknownProfile"
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["profile_config"]["profile"]["details"] = ["GNOME"]
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)

    def test_incompatible_gfx_driver_is_rejected(self) -> None:
        bad = copy.deepcopy(self.kde)
        bad["profile_config"]["gfx_driver"] = "Nvidia (open kernel module for newer GPUs, Turing+)"
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["profile_config"]["gfx_driver"] = "Nvidia (proprietary)"
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)

    def test_unknown_package_or_profile_dependency_is_rejected(self) -> None:
        bad = copy.deepcopy(self.kde)
        bad["packages"].append("paquete-inexistente")
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["packages"].append("zankouria-keyring")
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["packages"].append("cuda")
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["packages"].remove("zankouria-profiles")
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        for extra in ("plasma-nm", "dolphin"):
            bad = copy.deepcopy(self.minimal)
            bad["packages"].append(extra)
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "presets").mkdir()
                (root / "layouts").mkdir()
                shutil.copy(LAYOUTS / "uefi-gpt-ext4.json", root / "layouts/uefi-gpt-ext4.json")
                (root / "presets/zankouria-minimal-uefi.json").write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaises(V.ValidationError):
                    V.validate_repository(root / "presets", root / "layouts", CREDS)
        for app in ("dolphin", "kate", "konsole", "ark"):
            bad = copy.deepcopy(self.kde)
            bad["packages"].remove(app)
            with self.assertRaises(V.ValidationError):
                V.validate_preset(bad)
        for preset in (self.kde, self.minimal):
            bad = copy.deepcopy(preset)
            bad["packages"].remove("firefox")
            with self.assertRaises(V.ValidationError):
                V.validate_preset(bad)

    def test_microcode_must_not_be_listed_in_presets(self) -> None:
        for package in ("intel-ucode", "amd-ucode"):
            bad = copy.deepcopy(self.kde)
            bad["packages"].append(package)
            with self.assertRaises(V.ValidationError):
                V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["packages"].extend(["intel-ucode", "amd-ucode"])
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["firmware_optdeps"] = ["intel-ucode"]
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)

    def test_network_and_services_contract_is_strict(self) -> None:
        for nic_type in ("iwd", "nm_iwd", "manual", "iso"):
            bad = copy.deepcopy(self.kde)
            bad["network_config"] = {"type": nic_type}
            with self.assertRaises(V.ValidationError):
                V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["packages"].append("iwd")
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["app_config"]["bluetooth_config"] = {"enabled": False}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "presets").mkdir()
            (root / "layouts").mkdir()
            shutil.copy(LAYOUTS / "uefi-gpt-ext4.json", root / "layouts/uefi-gpt-ext4.json")
            (root / "presets/zankouria-base-kde-uefi.json").write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaises(V.ValidationError):
                V.validate_repository(root / "presets", root / "layouts", CREDS)
        bad = copy.deepcopy(self.kde)
        bad["services"] = ["NetworkManager.service", "iwd.service"]
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["services"] = ["NetworkManager.service", "bluetooth.service", "wpa_supplicant.service"]
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["services"] = []
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)

    def test_mirror_config_must_be_official_and_non_local(self) -> None:
        for servers in (
            [{"url": "file:///opt/zankouria/mirror"}],
            [{"url": "http://insecure.example/$repo/os/$arch"}],
            [{"url": "https://example.invalid/$repo/os/$arch"}],
            [],
        ):
            bad = copy.deepcopy(self.kde)
            bad["mirror_config"] = {"custom_servers": servers}
            with self.assertRaises(V.ValidationError):
                V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["mirror_config"] = {
            "custom_repositories": [
                {"name": "zankouria", "url": "https://example.invalid/$repo/os/$arch",
                 "sign_check": "Required", "sign_option": "TrustedOnly"}
            ]
        }
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)

    def test_custom_commands_must_be_canonical_script(self) -> None:
        bad = copy.deepcopy(self.kde)
        bad["custom_commands"] = ["pacman -Syu --noconfirm"]
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["custom_commands"] = ["zankouria profile apply ai-ml --yes"]
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["custom_commands"] = ["echo x > /etc/shadow"]
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["custom_commands"] = ["echo aviso > /etc/zankouria/notice.txt"]
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["custom_commands"] = [bad["custom_commands"][0] + "\necho extra"]
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)

    def test_multilib_in_base_is_rejected(self) -> None:
        bad = copy.deepcopy(self.kde)
        bad["additional-repositories"] = ["multilib"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            presets = root / "presets"
            layouts = root / "layouts"
            presets.mkdir()
            layouts.mkdir()
            shutil.copy(LAYOUTS / "uefi-gpt-ext4.json", layouts / "uefi-gpt-ext4.json")
            (presets / "zankouria-base-kde-uefi.json").write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaises(V.ValidationError):
                V.validate_repository(presets, layouts, CREDS)
        with self.assertRaises(V.ValidationError):
            V.validate_preset({**copy.deepcopy(self.kde), "mirror_config": {
                "optional_repositories": ["multilib"]}})

    def test_secrets_and_disk_config_in_preset_are_rejected(self) -> None:
        bad = copy.deepcopy(self.kde)
        bad["users"] = [{"username": "x", "enc_password": "$y$hash", "sudo": True}]
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["disk_config"] = self.layout
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["profile_config"]["profile"]["path"] = "/tmp/evil.py"
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)

    def test_forbidden_literals_in_preset_files_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            presets = root / "presets"
            layouts = root / "layouts"
            presets.mkdir()
            layouts.mkdir()
            shutil.copy(LAYOUTS / "uefi-gpt-ext4.json", layouts / "uefi-gpt-ext4.json")
            bad = copy.deepcopy(self.kde)
            bad["hostname"] = "ok"
            text = json.dumps(bad, indent=2).replace(
                '"hostname": "ok"',
                '"hostname": "ok", "notes": "file:///opt/zankouria/repo"',
            )
            (presets / "zankouria-base-kde-uefi.json").write_text(text, encoding="utf-8")
            # La clave extra también falla por TOP_LEVEL_KEYS; el literal prohibido es defensa en profundidad.
            with self.assertRaises(V.ValidationError):
                V.validate_repository(presets, layouts, CREDS)

    def test_trust_all_is_rejected(self) -> None:
        bad = copy.deepcopy(self.kde)
        bad["mirror_config"] = {
            "custom_repositories": [
                {
                    "name": "zankouria",
                    "url": "https://example.invalid/$repo/os/$arch",
                    "sign_check": "Required",
                    "sign_option": "TrustAll",
                }
            ]
        }
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)

    def test_disk_layout_rejects_real_device_overlap_misalignment_and_wrong_flow(self) -> None:
        bad = copy.deepcopy(self.layout)
        bad["device_modifications"][0]["device"] = "/dev/sda"
        with self.assertRaises(V.ValidationError):
            V.validate_disk_layout(bad, "uefi-gpt-ext4.json")

        bad = copy.deepcopy(self.layout)
        bad["device_modifications"][0]["partitions"][1]["start"]["value"] = 512
        with self.assertRaises(V.ValidationError):
            V.validate_disk_layout(bad, "uefi-gpt-ext4.json")

        bad = copy.deepcopy(self.layout)
        bad["device_modifications"][0]["partitions"][1]["start"]["unit"] = "B"
        bad["device_modifications"][0]["partitions"][1]["start"]["value"] = 1025 * 1024 * 1024 + 512
        with self.assertRaises(V.ValidationError):
            V.validate_disk_layout(bad, "uefi-gpt-ext4.json")

        bad = copy.deepcopy(self.layout)
        bad["device_modifications"][0]["partitions"][0]["flags"] = []
        with self.assertRaises(V.ValidationError):
            V.validate_disk_layout(bad, "uefi-gpt-ext4.json")

        bad = copy.deepcopy(self.layout)
        with self.assertRaises(V.ValidationError):
            V.validate_disk_layout(bad, "bios-mbr-ext4.json")

        bad = copy.deepcopy(self.layout)
        bad["device_modifications"][0]["partitions"][0]["obj_id"] = "no-uuid"
        with self.assertRaises(V.ValidationError):
            V.validate_disk_layout(bad, "uefi-gpt-ext4.json")

        bad = copy.deepcopy(self.layout)
        bad["device_modifications"][0]["wipe"] = False
        with self.assertRaises(V.ValidationError):
            V.validate_disk_layout(bad, "uefi-gpt-ext4.json")

    def test_credentials_template_rejects_real_hashes_and_plaintext(self) -> None:
        bad = copy.deepcopy(self.creds)
        bad["users"][0]["enc_password"] = "$y$j9T$examplehash"
        with self.assertRaises(V.ValidationError):
            V.validate_credentials_template(bad)
        bad = copy.deepcopy(self.creds)
        bad["users"][0]["!password"] = "plaintext"
        with self.assertRaises(V.ValidationError):
            V.validate_credentials_template(bad)
        bad = copy.deepcopy(self.creds)
        bad["users"][0]["sudo"] = False
        with self.assertRaises(V.ValidationError):
            V.validate_credentials_template(bad)

    def test_validator_cli_fails_on_bad_preset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            presets = root / "presets"
            layouts = root / "layouts"
            presets.mkdir()
            layouts.mkdir()
            shutil.copy(LAYOUTS / "uefi-gpt-ext4.json", layouts / "uefi-gpt-ext4.json")
            bad = copy.deepcopy(self.kde)
            bad["profile_config"]["profile"]["main"] = "Unknown"
            (presets / "zankouria-base-kde-uefi.json").write_text(json.dumps(bad), encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(VALIDATOR_PATH),
                    "--presets-dir",
                    str(presets),
                    "--disk-layouts-dir",
                    str(layouts),
                    "--credentials",
                    str(CREDS),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL", result.stderr)


class PostInstallScriptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.preset = read_json(PRESETS / "zankouria-base-kde-uefi.json")
        cls.script = embedded_script(cls.preset)
        cls.canonical = POST_INSTALL_SCRIPT.read_text(encoding="utf-8")

    def assert_owned(self, path: Path, uid: int, gid: int, mode: int) -> None:
        st = os.stat(path, follow_symlinks=False)
        self.assertEqual(st.st_uid, uid, f"{path}: uid {st.st_uid} != {uid}")
        self.assertEqual(st.st_gid, gid, f"{path}: gid {st.st_gid} != {gid}")
        self.assertEqual(stat.S_IMODE(st.st_mode), mode, f"{path}: modo inesperado")

    def test_embedded_script_matches_canonical(self) -> None:
        self.assertEqual(self.script, self.canonical)

    def test_apply_sanitizes_pacman_and_writes_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            result = run_post_install(root, self.script)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("OK: pacman destino saneado (sección [zankouria] live eliminada)", result.stdout)
            pacman = (root / "etc/pacman.conf").read_text(encoding="utf-8")
            self.assertEqual(pacman, CLEAN_PACMAN_CONF)
            for section in ("options", "core", "extra"):
                self.assertIn(f"[{section}]", pacman)
            self.assertNotIn("[zankouria]", pacman)
            self.assertNotIn("file://", pacman)
            self.assertNotIn("/opt/zankouria", pacman)
            self.assertIn("SigLevel    = Required DatabaseOptional", pacman)
            self.assertIn("LocalFileSigLevel = Required", pacman)
            self.assertEqual(pacman.count("Include = /etc/pacman.d/mirrorlist"), 2)
            self.assertEqual(stat.S_IMODE((root / "etc/pacman.conf").stat().st_mode), 0o644)

            selection_path = root / "etc/zankouria/profile-selection.json"
            selection = json.loads(selection_path.read_text(encoding="utf-8"))
            self.assertEqual(
                set(selection),
                {"schema_version", "kind", "status", "source", "created_at", "profiles", "options", "notes"},
            )
            self.assertEqual(selection["schema_version"], "1.0")
            self.assertEqual(selection["kind"], "zankouria.profile-selection")
            self.assertEqual(selection["status"], "empty")
            self.assertEqual(selection["source"], "archinstall")
            self.assertEqual(selection["profiles"], [])
            self.assertEqual(selection["options"], {"include_optional": False})
            self.assertEqual(selection["notes"].count("zankouria profile"), 1)
            self.assertRegex(selection["created_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
            self.assertEqual(stat.S_IMODE(selection_path.stat().st_mode), 0o644)

            legacy = (root / "etc/zankouria/perfiles-pendientes.txt").read_text(encoding="utf-8")
            self.assertIn("zankouria profile list", legacy)
            self.assertIn("zankouria profile show <id>", legacy)
            self.assertIn("zankouria profile plan <id>", legacy)
            self.assertIn("zankouria profile install <id>", legacy)
            self.assertIn("/etc/zankouria/profile-selection.json", legacy)
            self.assertNotIn("profile apply", legacy)
            repo_status = (root / "etc/zankouria/repo-status.txt").read_text(encoding="utf-8")
            self.assertIn("No hay repositorio Zankouria de produccion configurado (ZK-030/ZK-031)", repo_status)
            self.assertIn("repositorio firmado oficial", repo_status)
            self.assertIn("No se usan claves dev", repo_status)
            mimeapps = (
                "[Default Applications]\n"
                "text/html=firefox.desktop\n"
                "application/xhtml+xml=firefox.desktop\n"
                "x-scheme-handler/http=firefox.desktop\n"
                "x-scheme-handler/https=firefox.desktop\n"
            )
            for rel in ("etc/xdg/mimeapps.list", "etc/skel/.config/mimeapps.list"):
                self.assertEqual((root / rel).read_text(encoding="utf-8"), mimeapps, rel)
                self.assertEqual(stat.S_IMODE((root / rel).stat().st_mode), 0o644)
            self.assertEqual(
                (root / "etc/xdg/kdeglobals").read_text(encoding="utf-8"),
                "[General]\nBrowserApplication=firefox.desktop\n",
            )
            home_config = root / "home/tester/.config"
            self.assertNotEqual(TEST_UID, 0)
            self.assert_owned(home_config, TEST_UID, TEST_GID, 0o755)
            self.assert_owned(home_config / "mimeapps.list", TEST_UID, TEST_GID, 0o644)
            self.assertEqual((home_config / "mimeapps.list").read_text(encoding="utf-8"), mimeapps)

    def test_apply_merges_existing_user_mimeapps_and_creates_missing_home(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            write_passwd(root, [passwd_line("alice"), passwd_line("bob")])
            alice_home = make_home(root, "alice")
            alice = alice_home / ".config"
            alice.mkdir(parents=True)
            os.chown(alice, TEST_UID, TEST_GID)
            existing = alice / "mimeapps.list"
            existing.write_text(
                "[Default Applications]\ntext/plain=org.kde.kwrite.desktop\n"
                "x-scheme-handler/http=other.desktop\n\n[Added Associations]\n"
                "text/html=other.desktop;\n",
                encoding="utf-8",
            )
            os.chown(existing, TEST_UID, TEST_GID)
            bob_home = make_home(root, "bob")
            orphan = root / "home/charlie"
            orphan.mkdir(parents=True)
            orphan_sentinel = orphan / "sentinel.txt"
            orphan_sentinel.write_text("no tocar\n", encoding="utf-8")
            before_orphan = orphan_sentinel.stat()
            result = run_post_install(root, self.script)
            self.assertEqual(result.returncode, 0, result.stderr)
            merged = existing.read_text(encoding="utf-8")
            for entry in ("text/html", "application/xhtml+xml", "x-scheme-handler/http", "x-scheme-handler/https"):
                self.assertIn(f"{entry}=firefox.desktop", merged)
            self.assertIn("text/plain=org.kde.kwrite.desktop", merged)
            self.assertIn("[Added Associations]\ntext/html=other.desktop;", merged)
            self.assertNotIn("x-scheme-handler/http=other.desktop", merged)
            self.assert_owned(alice, TEST_UID, TEST_GID, 0o755)
            self.assert_owned(existing, TEST_UID, TEST_GID, 0o644)
            bob_config = bob_home / ".config"
            bob = bob_config / "mimeapps.list"
            self.assertIn("x-scheme-handler/https=firefox.desktop", bob.read_text(encoding="utf-8"))
            self.assert_owned(bob_config, TEST_UID, TEST_GID, 0o755)
            self.assert_owned(bob, TEST_UID, TEST_GID, 0o644)
            # El home huérfano sin entrada passwd no se toca ni se le crea .config.
            self.assertFalse((orphan / ".config").exists())
            self.assertEqual(orphan_sentinel.read_text(encoding="utf-8"), "no tocar\n")
            self.assertEqual(orphan_sentinel.stat().st_uid, before_orphan.st_uid)
            # El home existente de alice no recibe sobrescritura de otras claves.
            second = run_post_install(root, self.script)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(existing.read_text(encoding="utf-8"), merged)
            self.assert_owned(existing, TEST_UID, TEST_GID, 0o644)

    def test_apply_explicit_user_selects_only_requested_home(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            write_passwd(root, [passwd_line("tester"), passwd_line("alice")])
            alice_home = make_home(root, "alice")
            result = run_post_install(root, self.script, "--user", "alice")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("ownership de .config/mimeapps.list", result.stdout)
            self.assertIn("alice", result.stdout)
            self.assert_owned(alice_home / ".config", TEST_UID, TEST_GID, 0o755)
            self.assert_owned(
                alice_home / ".config/mimeapps.list", TEST_UID, TEST_GID, 0o644
            )
            self.assertFalse((root / "home/tester/.config").exists())

    def test_apply_adjusts_existing_config_mode_and_preserves_unrelated_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            home = root / "home/tester"
            config = home / ".config"
            config.mkdir()
            os.chown(config, TEST_UID, TEST_GID)
            os.chmod(config, 0o700)
            kdeglobals = config / "kdeglobals"
            kdeglobals.write_text("[General]\nBrowserApplication=firefox.desktop\n", encoding="utf-8")
            os.chown(kdeglobals, TEST_UID, TEST_GID)
            os.chmod(kdeglobals, 0o600)
            unrelated = config / "unrelated.txt"
            unrelated.write_text("ajeno\n", encoding="utf-8")
            os.chown(unrelated, TEST_UID, TEST_GID)
            os.chmod(unrelated, 0o600)
            result = run_post_install(root, self.script)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assert_owned(config, TEST_UID, TEST_GID, 0o700)
            self.assert_owned(kdeglobals, TEST_UID, TEST_GID, 0o644)
            self.assertEqual(
                kdeglobals.read_text(encoding="utf-8"),
                "[General]\nBrowserApplication=firefox.desktop\n",
            )
            self.assert_owned(unrelated, TEST_UID, TEST_GID, 0o600)
            self.assertEqual(unrelated.read_text(encoding="utf-8"), "ajeno\n")
            self.assert_owned(
                config / "mimeapps.list", TEST_UID, TEST_GID, 0o644
            )
            # Idempotencia: segundo apply conserva contenido y ownership/modo.
            snapshot = {
                p: (
                    p.read_bytes() if p.is_file() else b"",
                    os.stat(p).st_uid,
                    os.stat(p).st_gid,
                    stat.S_IMODE(os.stat(p).st_mode),
                )
                for p in (config, kdeglobals, unrelated, config / "mimeapps.list")
            }
            second = run_post_install(root, self.script)
            self.assertEqual(second.returncode, 0, second.stderr)
            for path, expected in snapshot.items():
                self.assertEqual(
                    (
                        path.read_bytes() if path.is_file() else b"",
                        os.stat(path).st_uid,
                        os.stat(path).st_gid,
                        stat.S_IMODE(os.stat(path).st_mode),
                    ),
                    expected,
                    str(path),
                )

    def test_chown_calls_target_only_user_uid_gid_and_managed_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            target_uid = TEST_UID + 10000
            target_gid = TEST_GID + 10000
            write_passwd(
                root, [passwd_line("tester", uid=target_uid, gid=target_gid)]
            )
            orphan = root / "home/orphan"
            orphan.mkdir()
            (orphan / ".config").mkdir()
            sentinel = orphan / ".config/mimeapps.list"
            sentinel.write_text("no tocar\n", encoding="utf-8")
            module = load_post_install_module()
            calls: list[tuple[str, int | None, int | None]] = []

            def fake_chown(path, uid=None, gid=None, *, dir_fd=None, follow_symlinks=True):
                calls.append((str(path), uid, gid))

            with mock.patch.object(module.os, "chown", side_effect=fake_chown):
                result = module.apply(root)
            self.assertEqual(
                result["default_browser"]["users"],
                [{"name": "tester", "uid": target_uid, "gid": target_gid, "home": "/home/tester"}],
            )
            self.assertGreaterEqual(len(calls), 2)
            for path, uid, gid in calls:
                self.assertEqual((uid, gid), (target_uid, target_gid), path)
            paths = [path for path, _, _ in calls]
            config_name = str(root / "home/tester/.config")
            self.assertIn(config_name, paths)
            self.assertTrue(
                any(
                    path.endswith("mimeapps.list")
                    or ".mimeapps.list." in Path(path).name
                    for path in paths
                ),
                paths,
            )
            self.assertFalse(any("/home/orphan" in path for path in paths), paths)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "no tocar\n")

    @unittest.skipUnless(shutil.which("fakeroot"), "fakeroot no disponible para simular root")
    def test_root_simulated_existing_root_owned_config_is_fixed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            target_uid, target_gid = 1234, 1234
            write_passwd(
                root, [passwd_line("tester", uid=target_uid, gid=target_gid)]
            )
            wrapper = r'''
import json, os, runpy, stat, sys
script, root = sys.argv[1], sys.argv[2]
config = os.path.join(root, "home/tester/.config")
os.makedirs(config, mode=0o755, exist_ok=True)
os.chmod(config, 0o755)
with open(os.path.join(config, "mimeapps.list"), "w", encoding="utf-8") as h:
    h.write("[Default Applications]\ntext/html=firefox.desktop\napplication/xhtml+xml=firefox.desktop\nx-scheme-handler/http=firefox.desktop\nx-scheme-handler/https=firefox.desktop\n")
with open(os.path.join(config, "kdeglobals"), "w", encoding="utf-8") as h:
    h.write("[General]\nBrowserApplication=firefox.desktop\n")
with open(os.path.join(config, "unrelated.txt"), "w", encoding="utf-8") as h:
    h.write("own\n")
for name in ("mimeapps.list", "kdeglobals", "unrelated.txt"):
    os.chmod(os.path.join(config, name), 0o600 if name == "unrelated.txt" else 0o644)
sys.argv = [script, "--root", root]
try:
    runpy.run_path(script, run_name="__main__")
except SystemExit as exc:
    if exc.code not in (0, None):
        sys.exit(exc.code if isinstance(exc.code, int) else 1)
out = {}
for rel in ("home/tester/.config", "home/tester/.config/mimeapps.list", "home/tester/.config/kdeglobals", "home/tester/.config/unrelated.txt"):
    st = os.stat(os.path.join(root, rel))
    out[rel] = [st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode)]
print("RESULT:" + json.dumps(out))
'''
            env = dict(os.environ)
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            proc = subprocess.run(
                [
                    "fakeroot",
                    "--",
                    sys.executable,
                    "-c",
                    wrapper,
                    str(POST_INSTALL_SCRIPT),
                    str(root),
                ],
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("RESULT:")]
            self.assertTrue(lines, proc.stdout)
            result = json.loads(lines[-1].split("RESULT:", 1)[1])
            self.assertEqual(result["home/tester/.config"][:2], [target_uid, target_gid])
            self.assertEqual(result["home/tester/.config"][2], 0o755)
            self.assertEqual(
                result["home/tester/.config/mimeapps.list"][:2], [target_uid, target_gid]
            )
            self.assertEqual(result["home/tester/.config/mimeapps.list"][2], 0o644)
            self.assertEqual(
                result["home/tester/.config/kdeglobals"][:2], [target_uid, target_gid]
            )
            self.assertEqual(result["home/tester/.config/kdeglobals"][2], 0o644)
            self.assertEqual(result["home/tester/.config/unrelated.txt"][:2], [0, 0])
            self.assertEqual(result["home/tester/.config/unrelated.txt"][2], 0o600)

    def test_missing_or_invalid_passwd_user_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            (root / "etc/passwd").unlink()
            self.assert_fails_closed(root, "PASSWD_MISSING")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            write_passwd(root, [])
            self.assert_fails_closed(root, "TARGET_USER_MISSING")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            self.assert_fails_closed(root, "TARGET_USER_MISSING", "--user", "ghost")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            write_passwd(root, ["tester:x:not-a-uid:1000::/home/tester:/usr/bin/bash\n"])
            self.assert_fails_closed(root, "PASSWD_INVALID")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            write_passwd(root, ["tester:x:1000:-1::/home/tester:/usr/bin/bash\n"])
            self.assert_fails_closed(root, "PASSWD_INVALID")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            write_passwd(root, [passwd_line("tester", uid=0, gid=0)])
            self.assert_fails_closed(root, "TARGET_USER_MISSING")
            self.assert_fails_closed(root, "TARGET_UID_INVALID", "--user", "tester")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            write_passwd(root, [passwd_line("tester", home="/root")])
            self.assert_fails_closed(root, "TARGET_USER_MISSING")
            self.assert_fails_closed(root, "TARGET_HOME_INVALID", "--user", "tester")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            shutil.rmtree(root / "home/tester")
            self.assert_fails_closed(root, "TARGET_HOME_MISSING")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            real = root / "real-passwd"
            real.write_text((root / "etc/passwd").read_text(encoding="utf-8"), encoding="utf-8")
            (root / "etc/passwd").unlink()
            (root / "etc/passwd").symlink_to(real)
            self.assert_fails_closed(root, "PATH_SYMLINK")

    def test_symlinked_user_config_paths_fail_closed_without_writes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            outside = root / "outside-config"
            outside.mkdir()
            sentinel = outside / "sentinel.txt"
            sentinel.write_text("ok\n", encoding="utf-8")
            (root / "home/tester/.config").symlink_to(outside)
            self.assert_fails_closed(root, "PATH_SYMLINK")
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "ok\n")
            self.assertFalse((outside / "mimeapps.list").exists())
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            config = root / "home/tester/.config"
            config.mkdir()
            outside = root / "outside-mimeapps"
            outside.write_text("original\n", encoding="utf-8")
            (config / "mimeapps.list").symlink_to(outside)
            self.assert_fails_closed(root, "PATH_SYMLINK")
            self.assertEqual(outside.read_text(encoding="utf-8"), "original\n")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            config = root / "home/tester/.config"
            config.mkdir()
            outside = root / "outside-kdeglobals"
            outside.write_text("original-kde\n", encoding="utf-8")
            (config / "kdeglobals").symlink_to(outside)
            self.assert_fails_closed(root, "PATH_SYMLINK")
            self.assertEqual(outside.read_text(encoding="utf-8"), "original-kde\n")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            outside_home = root / "outside-home"
            outside_home.mkdir()
            (outside_home / "keep.txt").write_text("keep\n", encoding="utf-8")
            shutil.rmtree(root / "home/tester")
            (root / "home/tester").symlink_to(outside_home)
            self.assert_fails_closed(root, "PATH_SYMLINK")
            self.assertFalse((outside_home / ".config").exists())
            self.assertEqual((outside_home / "keep.txt").read_text(encoding="utf-8"), "keep\n")

    def test_missing_firefox_desktop_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            (root / "usr/share/applications/firefox.desktop").unlink()
            self.assert_fails_closed(root, "FIREFOX_DESKTOP_MISSING")

    def test_presets_do_not_inject_mirror_config_that_duplicates_live_mirrorlist(self) -> None:
        for path in sorted(PRESETS.glob("*.json")):
            data = read_json(path)
            self.assertNotIn("mirror_config", data, path.name)
            self.assertNotIn("custom_servers", json.dumps(data), path.name)
        bad = copy.deepcopy(read_json(PRESETS / "zankouria-base-kde-uefi.json"))
        bad["mirror_config"] = {
            "custom_servers": [{"url": "https://geo.mirror.pkgbuild.com/$repo/os/$arch"}]
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            presets = root / "presets"
            layouts = root / "layouts"
            presets.mkdir()
            layouts.mkdir()
            shutil.copy(LAYOUTS / "uefi-gpt-ext4.json", layouts / "uefi-gpt-ext4.json")
            (presets / "zankouria-base-kde-uefi.json").write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaises(V.ValidationError):
                V.validate_repository(presets, layouts, CREDS)

    def test_post_install_deduplicates_observed_archinstall_mirrorlist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(
                Path(tmp), pacman_conf=CLEAN_PACMAN_CONF, mirrorlist=OBSERVED_DUPLICATE_MIRRORLIST
            )
            result = run_post_install(root, self.script, "--created-at", "2026-12-30T00:00:00Z")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("mirrorlist destino deduplicado (2 duplicado(s) idéntico(s) eliminado(s))", result.stdout)
            cleaned = (root / "etc/pacman.d/mirrorlist").read_text(encoding="utf-8")
            active = [line.strip() for line in cleaned.splitlines() if line.strip().startswith("Server = ")]
            self.assertEqual(
                active,
                [
                    "Server = https://geo.mirror.pkgbuild.com/$repo/os/$arch",
                    "Server = https://fastly.mirror.pkgbuild.com/$repo/os/$arch",
                    "Server = https://ftpmirror.infania.net/mirror/archlinux/$repo/os/$arch",
                    "Server = https://mirror.rackspace.com/archlinux/$repo/os/$arch",
                ],
            )
            self.assertIn("## Custom Servers", cleaned)
            self.assertIn("## Arch Linux repository mirrorlist", cleaned)
            self.assertNotIn("file://", cleaned)
            second = run_post_install(root, self.script, "--created-at", "2026-12-30T00:00:00Z")
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertNotIn("deduplicado", second.stdout)
            self.assertEqual((root / "etc/pacman.d/mirrorlist").read_text(encoding="utf-8"), cleaned)

    @unittest.skipUnless(CLI_REPO_PATH.is_file(), "deps/zankouria-packages no disponible")
    def test_deduped_mirrorlist_passes_real_cli_repo_evaluator(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            def eval_target(target_root: Path) -> dict:
                configured = CLEAN_PACMAN_CONF.replace(
                    "Include = /etc/pacman.d/mirrorlist",
                    f"Include = {target_root}/etc/pacman.d/mirrorlist",
                )
                eval_conf = target_root / "eval-pacman.conf"
                eval_conf.write_text(configured, encoding="utf-8")
                return evaluate_with_real_cli_repo(eval_conf)
            duplicated = make_target_root(
                Path(tmp) / "dup",
                pacman_conf=CLEAN_PACMAN_CONF,
                mirrorlist=OBSERVED_DUPLICATE_MIRRORLIST,
            )
            bad = eval_target(duplicated)
            self.assertTrue(bad["present"])
            if bad.get("duplicates") is not None:
                self.assertTrue(bad["duplicates"])
                self.assertTrue(any("Server duplicado" in error for error in bad["errors"]))
            else:
                # Pin legacy 5ea: el evaluador no tiene gate de duplicados; el
                # modelo parseado debe conservar los Server repetidos.
                self.assertTrue(
                    any(
                        len(repo["servers"]) != len(set(repo["servers"]))
                        for repo in bad["repos"]
                    )
                )
            root = make_target_root(
                Path(tmp) / "fixed",
                pacman_conf=CLEAN_PACMAN_CONF,
                mirrorlist=OBSERVED_DUPLICATE_MIRRORLIST,
            )
            result = run_post_install(root, self.script)
            self.assertEqual(result.returncode, 0, result.stderr)
            evaluated = eval_target(root)
            self.assertTrue(evaluated["present"])
            self.assertEqual(evaluated["errors"], [])
            self.assertEqual(evaluated.get("duplicates") or [], [])
            self.assertEqual(evaluated.get("contradictions") or [], [])
            self.assertTrue(evaluated["repos"])
            for repo in evaluated["repos"]:
                self.assertTrue(repo["secure"], repo["insecure_reasons"])
                self.assertEqual(len(repo["servers"]), len(set(repo["servers"])))

    def test_apply_is_idempotent_and_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            first = run_post_install(root, self.script, "--created-at", "2026-12-17T00:00:00Z")
            self.assertEqual(first.returncode, 0, first.stderr)
            pacman_first = (root / "etc/pacman.conf").read_bytes()
            selection_first = (root / "etc/zankouria/profile-selection.json").read_bytes()
            browser_first = (root / "etc/xdg/mimeapps.list").read_bytes()
            second = run_post_install(root, self.script, "--created-at", "2026-12-17T00:00:00Z")
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertIn("OK: pacman destino saneado (sin cambios)", second.stdout)
            self.assertEqual((root / "etc/pacman.conf").read_bytes(), pacman_first)
            self.assertEqual((root / "etc/zankouria/profile-selection.json").read_bytes(), selection_first)
            self.assertEqual((root / "etc/xdg/mimeapps.list").read_bytes(), browser_first)

    def test_apply_on_clean_config_is_noop_for_pacman(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp), pacman_conf=CLEAN_PACMAN_CONF)
            result = run_post_install(root, self.script)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("(sin cambios)", result.stdout)
            self.assertEqual((root / "etc/pacman.conf").read_text(encoding="utf-8"), CLEAN_PACMAN_CONF)
            self.assertTrue((root / "etc/zankouria/profile-selection.json").is_file())

    def assert_fails_closed(self, root: Path, expected_code: str, *extra_args: str) -> None:
        conf = root / "etc/pacman.conf"
        original = conf.read_bytes() if conf.exists() and not conf.is_symlink() else None
        result = run_post_install(root, self.script, *extra_args)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(f"ERROR[{expected_code}]", result.stderr)
        if original is not None:
            self.assertEqual(conf.read_bytes(), original)
        self.assertFalse((root / "etc/zankouria/profile-selection.json").exists())
        self.assertFalse((root / "etc/zankouria/repo-status.txt").exists())

    def test_remote_zankouria_repo_fails_closed(self) -> None:
        remote = LIVE_PACMAN_CONF.replace(
            "file:///opt/zankouria/repo/$arch", "https://example.invalid/zankouria/$arch"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp), pacman_conf=remote)
            self.assert_fails_closed(root, "ZANKOURIA_REMOTE_REPO")

    def test_zankouria_section_without_servers_fails_closed(self) -> None:
        no_server = LIVE_PACMAN_CONF.replace("Server = file:///opt/zankouria/repo/$arch\n", "")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp), pacman_conf=no_server)
            self.assert_fails_closed(root, "ZANKOURIA_REMOTE_REPO")

    def test_unexpected_active_repository_fails_closed(self) -> None:
        with_testing = CLEAN_PACMAN_CONF + "\n[testing]\nInclude = /etc/pacman.d/mirrorlist\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp), pacman_conf=with_testing)
            self.assert_fails_closed(root, "UNEXPECTED_REPOSITORY")

    def test_missing_official_repository_fails_closed(self) -> None:
        missing_core = LIVE_PACMAN_CONF.replace(
            "[core]\nInclude = /etc/pacman.d/mirrorlist\n\n", ""
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp), pacman_conf=missing_core)
            self.assert_fails_closed(root, "MISSING_OFFICIAL_REPOSITORY")
        missing_include = LIVE_PACMAN_CONF.replace(
            "[extra]\nInclude = /etc/pacman.d/mirrorlist", "[extra]\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp), pacman_conf=missing_include)
            self.assert_fails_closed(root, "OFFICIAL_REPO_WITHOUT_MIRRORLIST")

    def test_weakened_siglevel_fails_closed(self) -> None:
        for replacement in (
            "SigLevel    = Required DatabaseOptional TrustAll",
            "SigLevel    = Never",
            "SigLevel    = Optional",
        ):
            conf = LIVE_PACMAN_CONF.replace("SigLevel    = Required DatabaseOptional", replacement)
            with tempfile.TemporaryDirectory() as tmp:
                root = make_target_root(Path(tmp), pacman_conf=conf)
                expected = "SIGLEVEL_REQUIRED_MISSING" if replacement == "SigLevel    = Optional" else "SIGLEVEL_UNSAFE"
                self.assert_fails_closed(root, expected)

    def test_local_server_in_other_section_fails_closed(self) -> None:
        extra = LIVE_PACMAN_CONF.replace(
            "[extra]\nInclude = /etc/pacman.d/mirrorlist",
            "[extra]\nInclude = /etc/pacman.d/mirrorlist\nServer = file:///opt/zankouria/repo/$arch",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp), pacman_conf=extra)
            self.assert_fails_closed(root, "LOCAL_REPO_LEFTOVER")

    def test_mirrorlist_problems_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp), mirrorlist=None)
            self.assert_fails_closed(root, "MIRRORLIST_MISSING")
        for mirror, code in (
            ("# vacío\n", "MIRRORLIST_EMPTY"),
            ("Server = file:///opt/zankouria/mirror\n", "MIRRORLIST_EMPTY"),
            ("Server = https://mirror.example/$repo\nServer = file:///local\n", "MIRRORLIST_LOCAL"),
            (
                "Server = https://mirror.example/$repo\nServer = https://mirror.example/$repo\nServer = file:///local\n",
                "MIRRORLIST_LOCAL",
            ),
        ):
            with tempfile.TemporaryDirectory() as tmp:
                root = make_target_root(Path(tmp), mirrorlist=mirror)
                self.assert_fails_closed(root, code)
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp), pacman_conf=CLEAN_PACMAN_CONF)
            real = Path(tmp) / "real-mirrorlist"
            real.write_text(MIRRORLIST, encoding="utf-8")
            (root / "etc/pacman.d/mirrorlist").unlink()
            (root / "etc/pacman.d/mirrorlist").symlink_to(real)
            result = run_post_install(root, self.script)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ERROR[MIRRORLIST_SYMLINK]", result.stderr)
            self.assertEqual(real.read_text(encoding="utf-8"), MIRRORLIST)
            self.assertFalse((root / "etc/zankouria/profile-selection.json").exists())

    def test_dev_key_and_keyring_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp), dev_key=True)
            self.assert_fails_closed(root, "DEV_KEY_PRESENT")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp), extra_local_entries=("zankouria-keyring-0.1.0-1",))
            self.assert_fails_closed(root, "DEV_KEYRING_PACKAGE_PRESENT")

    def test_missing_zankouria_packages_fail_closed(self) -> None:
        for missing in REQUIRED_PACKAGES:
            packages = tuple(p for p in REQUIRED_PACKAGES if p != missing)
            with tempfile.TemporaryDirectory() as tmp:
                root = make_target_root(Path(tmp), packages=packages)
                self.assert_fails_closed(root, "REQUIRED_PACKAGE_NOT_INSTALLED")

    def test_symlinked_or_missing_pacman_conf_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            target = root / "real-pacman.conf"
            target.write_text(LIVE_PACMAN_CONF, encoding="utf-8")
            (root / "etc/pacman.conf").unlink()
            (root / "etc/pacman.conf").symlink_to(target)
            result = run_post_install(root, self.script)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ERROR[PACMAN_CONF_SYMLINK]", result.stderr)
            self.assertEqual(target.read_text(encoding="utf-8"), LIVE_PACMAN_CONF)
            self.assertFalse((root / "etc/zankouria/profile-selection.json").exists())
        with tempfile.TemporaryDirectory() as tmp:
            root = make_target_root(Path(tmp))
            (root / "etc/pacman.conf").unlink()
            result = run_post_install(root, self.script)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ERROR[PACMAN_CONF_MISSING]", result.stderr)


@unittest.skipUnless(ArchConfig is not None, "Archinstall 4.5 real no disponible en el entorno")
class RealArchinstallSchemaTests(unittest.TestCase):
    def test_presets_parse_with_real_archinstall_config(self) -> None:
        for path in sorted(PRESETS.glob("*.json")):
            data = read_json(path)
            cfg = ArchConfig.from_config(data, Arguments())
            self.assertEqual(cfg.hostname, "zankouria")
            self.assertEqual(cfg.kernels, ["linux"])
            self.assertEqual(cfg.timezone, "UTC")
            self.assertTrue(cfg.ntp)
            self.assertIsNone(cfg.disk_config)
            self.assertEqual(cfg.packages[:3], ["zankouria-base", "zankouria-cli", "zankouria-profiles"])
            self.assertEqual(cfg.services, ["NetworkManager.service", "bluetooth.service"])
            self.assertEqual(cfg.network_config.type.value, "nm")
            self.assertIsNone(cfg.mirror_config)
            self.assertTrue(cfg.app_config.bluetooth_config.enabled)
            self.assertEqual(cfg.app_config.audio_config.audio.value, "pipewire")
            self.assertEqual(len(cfg.custom_commands), 1)
            if path.name == "zankouria-minimal-uefi.json" or path.name == "zankouria-minimal-bios.json":
                self.assertEqual(cfg.profile_config.profile.name, "Minimal")
                self.assertIsNone(cfg.profile_config.greeter)
            else:
                self.assertEqual(cfg.profile_config.profile.name, "Desktop")
                self.assertEqual(cfg.profile_config.profile.current_selection_names(), ["KDE Plasma"])
                self.assertEqual(cfg.profile_config.greeter.value, "sddm")
                self.assertEqual(cfg.profile_config.gfx_driver.value, "All open-source")
            if "uefi" in path.name:
                self.assertEqual(cfg.bootloader_config.bootloader.value, "Systemd-boot")
            else:
                self.assertEqual(cfg.bootloader_config.bootloader.value, "Grub")
            self.assertFalse(cfg.bootloader_config.uki)
            self.assertFalse(cfg.bootloader_config.removable)

    def test_credentials_example_parses_with_real_archinstall_config(self) -> None:
        cfg = ArchConfig.from_config(read_json(CREDS), Arguments())
        self.assertIsNotNone(cfg.auth_config)
        self.assertEqual(len(cfg.auth_config.users), 1)
        self.assertEqual(cfg.auth_config.users[0].username, "REPLACE_WITH_USERNAME")
        self.assertTrue(cfg.auth_config.users[0].sudo)
        self.assertIsNotNone(cfg.auth_config.root_enc_password)
        self.assertEqual(cfg.auth_config.users[0].password.enc_password, "REPLACE_WITH_YESCRYPT_HASH")

    def test_layouts_parse_with_real_archinstall_disk_parser(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import patch

        from archinstall.lib.disk.device_handler import device_handler
        from archinstall.lib.models.device import (
            DiskLayoutConfiguration,
            PartitionFlag,
            PartitionTable,
            SectorSize,
            Size,
            Unit,
        )

        class FakeDeviceInfo:
            path = Path("/dev/CHANGE_ME")
            total_size = Size(100, Unit.GiB, SectorSize.default())

        fake_device = SimpleNamespace(
            device_info=FakeDeviceInfo(),
            disk=SimpleNamespace(type="gpt"),
        )

        with (
            patch.object(device_handler, "get_device", return_value=fake_device),
            patch.object(device_handler, "_partition_table", PartitionTable.GPT),
        ):
            uefi = read_json(LAYOUTS / "uefi-gpt-ext4.json")
            parsed = DiskLayoutConfiguration.parse_arg(uefi)
            self.assertIsNotNone(parsed)
            mod = parsed.device_modifications[0]
            efi = mod.get_efi_partition()
            self.assertIsNotNone(efi)
            self.assertEqual(str(efi.mountpoint), "/boot")
            self.assertIn(PartitionFlag.ESP, efi.flags)
            self.assertIn(PartitionFlag.BOOT, efi.flags)
            self.assertIs(mod.get_boot_partition(), efi)
            root = mod.get_root_partition()
            self.assertIsNotNone(root)
            self.assertEqual(str(root.mountpoint), "/")
            self.assertNotIn(PartitionFlag.ESP, root.flags)
            self.assertEqual(uefi["device_modifications"][0]["device"], "/dev/CHANGE_ME")

            # Regresión: sin flag esp, el parser real no encuentra ESP.
            broken = copy.deepcopy(uefi)
            broken["device_modifications"][0]["partitions"][0]["flags"] = ["boot"]
            parsed_broken = DiskLayoutConfiguration.parse_arg(broken)
            self.assertIsNotNone(parsed_broken)
            self.assertIsNone(parsed_broken.device_modifications[0].get_efi_partition())

            bios = read_json(LAYOUTS / "bios-mbr-ext4.json")
            bios["device_modifications"][0]["partitions"][0]["flags"] = ["boot"]
            with patch.object(device_handler, "_partition_table", PartitionTable.MBR):
                parsed_bios = DiskLayoutConfiguration.parse_arg(bios)
            self.assertIsNotNone(parsed_bios)
            bios_mod = parsed_bios.device_modifications[0]
            self.assertIsNone(bios_mod.get_efi_partition())
            self.assertEqual(str(bios_mod.get_boot_partition().mountpoint), "/")


if __name__ == "__main__":
    unittest.main()
