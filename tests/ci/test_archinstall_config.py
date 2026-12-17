#!/usr/bin/env python3
"""Pruebas estáticas de la integración Archinstall 4.5 de Zankouria Linux.

No ejecutan archinstall, pacman, parted ni operaciones sobre dispositivos.
Solo leen los JSON versionados, el validador y la documentación.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INSTALLER = ROOT / "installer" / "archinstall"
PRESETS = INSTALLER / "presets"
LAYOUTS = INSTALLER / "disk-layouts"
CREDS = INSTALLER / "credentials.example.json"
VALIDATOR_PATH = INSTALLER / "validate.py"


def load_validator():
    spec = importlib.util.spec_from_file_location("zankouria_archinstall_validate", VALIDATOR_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


V = load_validator()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


class ArchinstallRepositoryTests(unittest.TestCase):
    def test_expected_files_exist(self) -> None:
        for path in (
            INSTALLER / "README.md",
            VALIDATOR_PATH,
            CREDS,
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
            text = json.dumps(data)
            self.assertNotIn("$y$", text)
            self.assertNotIn("$6$", text)
            self.assertNotIn("$argon2", text)

    def test_minimal_and_kde_selection(self) -> None:
        expected_kde = {
            "zankouria-base",
            "zankouria-cli",
            "zankouria-branding",
            "zankouria-wallpapers",
            "zankouria-kde-theme",
        }
        expected_minimal = {"zankouria-base", "zankouria-cli"}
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
            self.assertNotIn("zankouria-keyring", kde["packages"])
            self.assertNotIn("zankouria-keyring", minimal["packages"])
            self.assertIn("noto-fonts", kde["app_config"]["fonts_config"]["fonts"])

    def test_uefi_and_bios_flows_match(self) -> None:
        for name in ("zankouria-base-kde", "zankouria-minimal"):
            uefi = read_json(PRESETS / f"{name}-uefi.json")
            bios = read_json(PRESETS / f"{name}-bios.json")
            self.assertEqual(uefi["bootloader_config"]["bootloader"], "Systemd-boot")
            self.assertFalse(uefi["bootloader_config"]["uki"])
            self.assertEqual(bios["bootloader_config"]["bootloader"], "Grub")
            self.assertFalse(bios["bootloader_config"]["uki"])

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
        self.assertIn("boot", parts[0]["flags"])
        bios = read_json(LAYOUTS / "bios-mbr-ext4.json")
        root = bios["device_modifications"][0]["partitions"][0]
        self.assertEqual(root["mountpoint"], "/")
        self.assertIn("boot", root["flags"])

    def test_post_install_notice_is_non_destructive(self) -> None:
        for path in sorted(PRESETS.glob("*.json")):
            data = read_json(path)
            commands = data["custom_commands"]
            self.assertEqual(len(commands), 1)
            command = commands[0]
            self.assertIn("/etc/zankouria/perfiles-pendientes.txt", command)
            self.assertIn("zankouria profile list", command)
            self.assertIn("zankouria profile show <id>", command)
            self.assertNotIn("profile apply", command.lower())
            self.assertNotIn("pacman", command.lower())
            self.assertNotIn("curl", command.lower())
            self.assertNotIn("--silent", command.lower())

    def test_credentials_template_has_no_real_secrets(self) -> None:
        data = read_json(CREDS)
        V.validate_credentials_template(data)
        self.assertEqual(data["root_enc_password"], "REPLACE_WITH_YESCRYPT_HASH")
        user = data["users"][0]
        self.assertTrue(user["sudo"])
        self.assertEqual(user["username"], "REPLACE_WITH_USERNAME")
        self.assertEqual(user["enc_password"], "REPLACE_WITH_YESCRYPT_HASH")
        text = CREDS.read_text()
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
            "zankouria profile list",
            "zankouria profile show <id>",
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
        ):
            self.assertIn(needle, combined, needle)
        self.assertNotIn("0.1 instalable validada", combined)


class ArchinstallNegativeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.kde = read_json(PRESETS / "zankouria-base-kde-uefi.json")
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
        bad["disk_config"] = self.layout
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)
        bad = copy.deepcopy(self.kde)
        bad["profile_config"]["profile"]["path"] = "/tmp/evil.py"
        with self.assertRaises(V.ValidationError):
            V.validate_preset(bad)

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


if __name__ == "__main__":
    unittest.main()
