#!/usr/bin/env python3
"""Pruebas estáticas de seguridad del sistema live Zankouria (M-05).

Leen el perfil airootfs, el script de personalización de build, sudoers, SSH,
SDDM, pacman live y el generador de clave dev. No requieren root, Docker, red
ni ejecutan mkarchiso; la única ejecución es un negativo rápido del generador
de clave con un directorio dentro de un repo temporal.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AIROOT = ROOT / "iso" / "profile" / "airootfs"
CUSTOMIZE = AIROOT / "root" / "customize_airootfs.sh.in"
PACMAN_LIVE = AIROOT / "etc" / "pacman.conf"
PACMAN_BUILD = ROOT / "iso" / "profile" / "pacman.conf"
SUDOERS = AIROOT / "etc" / "sudoers.d" / "10-zankouria-live"
SSHD_CONFIG = AIROOT / "etc" / "ssh" / "sshd_config.d" / "10-archiso.conf"
SDDM_CONFIG = AIROOT / "etc" / "sddm.conf.d" / "10-zankouria.conf"
DEV_KEY_SCRIPT = ROOT / "repositories" / "scripts" / "make-dev-key.sh"

ALLOWED_SUDO_COMMANDS = {
    '/usr/bin/calamares ""',
    "/usr/bin/archinstall --config /usr/share/zankouria/archinstall/presets/zankouria-base-kde-uefi.json",
    "/usr/bin/archinstall --config /usr/share/zankouria/archinstall/presets/zankouria-base-kde-bios.json",
}
ALLOWED_ENV_KEEP = {
    "DISPLAY",
    "WAYLAND_DISPLAY",
    "XAUTHORITY",
    "XDG_RUNTIME_DIR",
    "QT_QPA_PLATFORM",
}


def active_lines(text: str) -> list[str]:
    result = []
    for raw in text.splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            result.append(line)
    return result


def parse_pacman_conf(text: str) -> dict[str, dict[str, list[str]]]:
    sections: dict[str, dict[str, list[str]]] = {}
    current = None
    for line in active_lines(text):
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1].strip()
            sections.setdefault(current, {})
            continue
        if current is None or "=" not in line:
            continue
        key, value = line.split("=", 1)
        sections[current].setdefault(key.strip().lower(), []).append(" ".join(value.split()))
    return sections


def parse_simple_ini(text: str) -> dict[str, dict[str, str]]:
    sections: dict[str, dict[str, str]] = {}
    current = None
    for line in active_lines(text):
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1].strip()
            sections.setdefault(current, {})
            continue
        if current is not None and "=" in line:
            key, value = line.split("=", 1)
            sections[current][key.strip()] = value.strip()
    return sections


class AutologinAndUserTests(unittest.TestCase):
    def test_no_root_autologin_or_serial_getty_dropins(self) -> None:
        for path in AIROOT.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(AIROOT).as_posix()
            self.assertNotIn("serial-getty", rel, rel)
            self.assertNotIn("autologin.conf", rel, rel)
            text = path.read_text(encoding="utf-8", errors="replace")
            self.assertNotIn("--autologin", text, rel)
            self.assertNotIn("autologin root", text.lower(), rel)
        systemd_dir = AIROOT / "etc/systemd/system"
        if systemd_dir.exists():
            self.assertEqual(
                [p.relative_to(AIROOT).as_posix() for p in systemd_dir.rglob("*")],
                [],
            )
        customize = CUSTOMIZE.read_text(encoding="utf-8")
        self.assertNotIn("serial-getty@ttyS0.service.d/autologin", customize)
        self.assertIn("getty@tty1.service.d/autologin.conf", customize)
        self.assertRegex(
            customize,
            r"rm -f /etc/systemd/system/getty@tty1\.service\.d/autologin\.conf",
        )
        for unit in (
            "getty@tty1.service",
            "serial-getty@ttyS0.service",
        ):
            self.assertIn(f"ln -sfn /dev/null /etc/systemd/system/{unit}", customize)

    def test_sddm_autologin_is_graphical_limited_user_only(self) -> None:
        data = parse_simple_ini(SDDM_CONFIG.read_text(encoding="utf-8"))
        self.assertEqual(data["Autologin"]["User"], "zankouria")
        self.assertEqual(data["Autologin"]["Session"], "plasma")
        self.assertEqual(data["Autologin"]["Relogin"], "false")
        self.assertNotEqual(data["Autologin"]["User"], "root")
        sddm_files = sorted((AIROOT / "etc/sddm.conf.d").glob("*"))
        self.assertEqual([p.name for p in sddm_files], ["10-zankouria.conf"])

    def test_live_user_limited_and_passwords_locked(self) -> None:
        customize = CUSTOMIZE.read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"(?m)(?:^|\s)passwd\s+-d\b", customize))
        self.assertNotIn("useradd -m -G wheel", customize)
        self.assertIn("usermod -p '!' root", customize)
        self.assertIn("usermod -p '!' zankouria", customize)
        self.assertIn("gpasswd -d zankouria wheel", customize)
        self.assertNotIn("root::", customize)
        self.assertNotIn("zankouria::", customize)
        groups = re.findall(r"-G\s+([^\s]+)\s+zankouria", customize)
        self.assertTrue(groups, "no se encontraron grupos del usuario live")
        for spec in groups:
            self.assertEqual(
                set(spec.split(",")),
                {"video", "render", "audio", "storage"},
                spec,
            )
            self.assertNotIn("wheel", spec)
        self.assertRegex(customize, r"usermod -d /home/zankouria -s /bin/bash")
        self.assertIn("chmod 0700 /home/zankouria", customize)

    def test_default_target_graphical_and_no_serial_enable(self) -> None:
        customize = CUSTOMIZE.read_text(encoding="utf-8")
        self.assertIn("systemctl set-default graphical.target", customize)
        self.assertNotIn("enable serial-getty", customize)
        self.assertNotIn("enable zankouria-dev-key", customize)


class ServiceAndSshTests(unittest.TestCase):
    def test_live_services_enabled_and_forbidden_absent(self) -> None:
        customize = CUSTOMIZE.read_text(encoding="utf-8")
        enabled: set[str] = set()
        for line in active_lines(customize):
            match = re.match(r"systemctl\s+enable\s+(.+?)\s*$", line)
            if match:
                enabled.update(match.group(1).split())
        self.assertEqual(
            enabled,
            {"NetworkManager.service", "bluetooth.service", "sddm.service"},
        )
        for forbidden in (
            "sshd",
            "serial-getty",
            "zankouria-dev-key",
            "iwd",
            "systemd-networkd",
            "ModemManager",
        ):
            self.assertNotIn(forbidden, "\n".join(enabled), forbidden)

    def test_bluetooth_enabled_not_disabled_or_masked(self) -> None:
        customize = CUSTOMIZE.read_text(encoding="utf-8")
        self.assertIn("systemctl enable bluetooth.service", customize)
        self.assertNotIn("multi-user.target.wants/bluetooth.service", customize)
        self.assertNotIn(
            "ln -sfn /dev/null /etc/systemd/system/bluetooth.service", customize
        )
        for line in active_lines(customize):
            if re.search(r"systemctl\s+disable\b", line):
                self.assertNotIn("bluetooth", line)

    def test_releng_services_cleanup_and_masks(self) -> None:
        customize = CUSTOMIZE.read_text(encoding="utf-8")
        for name in (
            "multi-user.target.wants/sshd.service",
            "multi-user.target.wants/iwd.service",
            "multi-user.target.wants/systemd-networkd.service",
            "multi-user.target.wants/ModemManager.service",
            "network-online.target.wants/systemd-networkd-wait-online.service",
            "sockets.target.wants/systemd-networkd.socket",
            "cloud-init.target.wants",
            "pacman-init.service",
            "etc-pacman.d-gnupg.mount",
            "zankouria-dev-key.service",
            "zankouria-dev-key.service.in",
        ):
            self.assertIn(name, customize, name)
        for mask in ("sshd.service", "sshd.socket"):
            self.assertIn(f"ln -sfn /dev/null /etc/systemd/system/{mask}", customize)
        self.assertIn("systemctl disable sshd.service", customize)
        self.assertIn("rm -rf /opt/zankouria/buildrepo", customize)

    def test_no_dangerous_or_key_generating_systemd_units(self) -> None:
        for path in AIROOT.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(AIROOT).as_posix()
            self.assertNotIn("dev-key", rel, rel)
            if not (
                rel.startswith("etc/systemd/")
                or path.name.endswith((".service", ".service.in", ".socket", ".mount", ".timer"))
            ):
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for needle in (
                "pacman-key",
                "--quick-generate-key",
                "--generate-key",
                "--lsign-key",
                "gpg --gen-key",
                "--autologin",
            ):
                self.assertNotIn(needle, text, f"{needle} en {rel}")

    def test_sshd_disabled_and_strict_dropin_replaces_releng(self) -> None:
        self.assertTrue(SSHD_CONFIG.is_file())
        lines = set(active_lines(SSHD_CONFIG.read_text(encoding="utf-8")))
        self.assertEqual(
            lines,
            {
                "PasswordAuthentication no",
                "KbdInteractiveAuthentication no",
                "PermitRootLogin no",
                "PermitEmptyPasswords no",
            },
        )
        self.assertFalse(
            (AIROOT / "etc/systemd/system/multi-user.target.wants/sshd.service").exists()
        )
        customize = CUSTOMIZE.read_text(encoding="utf-8")
        self.assertIn("multi-user.target.wants/sshd.service", customize)
        self.assertIn("ln -sfn /dev/null /etc/systemd/system/sshd.service", customize)


class SudoersTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.raw = SUDOERS.read_text(encoding="utf-8")
        logical: list[str] = []
        current = ""
        for line in cls.raw.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if stripped.endswith("\\"):
                current += stripped[:-1].rstrip() + " "
                continue
            logical.append((current + stripped).strip())
            current = ""
        cls.logical = logical

    def test_only_exact_installers_are_allowed(self) -> None:
        specs = [line for line in self.logical if line.startswith("zankouria ")]
        self.assertEqual(len(specs), 1, specs)
        line = specs[0]
        self.assertRegex(line, r"^zankouria ALL=\(root\) NOPASSWD: ")
        commands = {
            part.strip()
            for part in line.split("NOPASSWD:", 1)[1].split(",")
            if part.strip()
        }
        self.assertEqual(commands, ALLOWED_SUDO_COMMANDS)
        active = "\n".join(self.logical)
        for needle in (
            "NOPASSWD: ALL",
            "%wheel",
            "SETENV",
            "sudoedit",
            "/bin/sh",
            "/bin/bash",
            "/usr/bin/env",
            "/usr/bin/pacman",
            "/usr/bin/python",
            "LD_PRELOAD",
            "PYTHONPATH",
        ):
            self.assertNotIn(needle, active, needle)
        self.assertNotRegex(active, r"(?m)^\s*[^#]*\bALL\s*=\s*\(ALL")

    def test_env_keep_limited_to_gui_session_vars(self) -> None:
        defaults = [line for line in self.logical if line.startswith("Defaults:zankouria")]
        self.assertEqual(len(defaults), 1, defaults)
        match = re.fullmatch(
            r'Defaults:zankouria env_keep \+= "([^"]+)"', defaults[0]
        )
        self.assertIsNotNone(match, defaults[0])
        self.assertEqual(set(match.group(1).split()), ALLOWED_ENV_KEEP)

    def test_visudo_accepts_file(self) -> None:
        if shutil.which("visudo") is None:
            self.skipTest("visudo no disponible")
        result = subprocess.run(
            ["visudo", "-cf", str(SUDOERS)],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def test_customize_validates_sudoers_and_permissions(self) -> None:
        customize = CUSTOMIZE.read_text(encoding="utf-8")
        self.assertIn("visudo -c", customize)
        self.assertIn("chmod 0440 /etc/sudoers", customize)
        self.assertIn("chmod 0750 /etc/sudoers.d", customize)
        self.assertIn("chmod 0440 /etc/sudoers.d/*", customize)
        self.assertIn("chown -R root:root /etc/sudoers.d", customize)


class PacmanAndKeyringTests(unittest.TestCase):
    def test_live_pacman_is_fail_closed(self) -> None:
        text = PACMAN_LIVE.read_text(encoding="utf-8")
        sections = parse_pacman_conf(text)
        options = sections["options"]
        self.assertEqual(options["siglevel"], ["Required DatabaseOptional"])
        self.assertEqual(options["localfilesiglevel"], ["Required"])
        self.assertEqual(options["remotefilesiglevel"], ["Required"])
        self.assertNotIn("trustall", text.lower())
        active = "\n".join(active_lines(text))
        self.assertIsNone(
            re.search(r"(?i)\b(trustall|never|optional)\b", active),
            "token de firma debilitado en pacman.conf live",
        )
        for repo in ("core", "extra"):
            self.assertIn("include", sections[repo])
            self.assertEqual(sections[repo]["include"], ["/etc/pacman.d/mirrorlist"])
        zk = sections["zankouria"]
        self.assertEqual(zk["server"], ["file:///opt/zankouria/repo/$arch"])
        self.assertEqual(zk["siglevel"], ["Required DatabaseRequired"])
        self.assertIn("solo live", text.lower())
        self.assertIn("sistema instalado no debe copiar", text.lower())

    def test_build_profile_pacman_is_build_only_and_not_trustall(self) -> None:
        text = PACMAN_BUILD.read_text(encoding="utf-8")
        active = "\n".join(active_lines(text))
        self.assertNotIn("TrustAll", active)
        self.assertNotIn("Never", active)
        sections = parse_pacman_conf(text)
        self.assertEqual(sections["zankouria"]["server"], ["@ZANKOURIA_REPO_SERVER@"])
        self.assertNotEqual(PACMAN_LIVE.read_text(encoding="utf-8"), text)
        customize = CUSTOMIZE.read_text(encoding="utf-8")
        self.assertNotIn("pacman.conf", customize)

    def test_keyring_built_in_build_and_private_keys_deleted(self) -> None:
        customize = CUSTOMIZE.read_text(encoding="utf-8")
        for command in (
            "--init",
            "--populate archlinux",
            '--add "$DEV_KEY"',
            '--lsign-key "$DEV_FPR"',
        ):
            pattern = re.compile(
                r"pacman-key --gpgdir /etc/pacman\.d/gnupg " + re.escape(command)
            )
            matches = [line for line in customize.splitlines() if pattern.search(line)]
            self.assertEqual(len(matches), 1, command)
            self.assertNotIn("|| true", matches[0], matches[0])
        for path in (
            "private-keys-v1.d",
            "secring.gpg",
            "openpgp-revocs.d",
            "tofu.db",
        ):
            self.assertIn(path, customize, path)
        self.assertIn("name 'private-keys*'", customize)
        self.assertIn("--kill gpg-agent", customize)
        self.assertIn("rm -rf /etc/systemd/system/cloud-init.target.wants", customize)
        self.assertIn("d-gnupg.mount", customize)
        self.assertNotIn("pacman-init.service", "".join(
            line for line in customize.splitlines() if "systemctl enable" in line
        ))

    def test_no_private_key_material_or_committed_keys_in_live(self) -> None:
        for base in (AIROOT, ROOT / "repositories"):
            for path in base.rglob("*"):
                if not path.is_file():
                    continue
                rel = path.relative_to(ROOT).as_posix()
                self.assertNotIn(path.suffix.lower(), {".gpg", ".asc", ".key"}, rel)
                data = path.read_bytes()
                self.assertNotIn(b"BEGIN PGP " + b"PRIVATE KEY", data, rel)
                self.assertNotIn(b"BEGIN PGP SECRET", data, rel)
                self.assertNotIn(b"PRIVATE KEY BLOCK", data, rel)
        self.assertFalse((AIROOT / "usr/share/zankouria/keys").exists())
        customize = CUSTOMIZE.read_text(encoding="utf-8")
        self.assertIn("DEV_KEY=/usr/share/zankouria/keys/zankouria-dev.gpg", customize)
        self.assertIn("chmod 0644 \"$DEV_KEY\"", customize)

    def test_permissions_hardened_in_customize(self) -> None:
        customize = CUSTOMIZE.read_text(encoding="utf-8")
        for line in (
            "chmod 0400 /etc/shadow",
            "chmod 0700 /root",
            "chmod 0700 /etc/pacman.d/gnupg",
            "chmod 0644 \"$DEV_KEY\"",
            "chown -R zankouria:zankouria /home/zankouria",
            "chmod 0700 /home/zankouria",
        ):
            self.assertIn(line, customize, line)

    def test_make_dev_key_script_only_exports_public_and_rejects_repo_keydir(self) -> None:
        text = DEV_KEY_SCRIPT.read_text(encoding="utf-8")
        self.assertIn("umask 077", text)
        self.assertIn("realpath -m", text)
        self.assertIn("no puede estar dentro del repositorio", text)
        self.assertIn("PRIVATE KEY", text)
        self.assertNotIn("--export-secret", text)
        self.assertNotIn("--armor --export-secret", text)
        self.assertIn("chmod 0600", text)
        self.assertNotIn("passphrase 'live'", text)
        with tempfile.TemporaryDirectory(prefix="zk-devkey-test-") as tmp:
            repo = Path(tmp) / "repo"
            script = repo / "repositories" / "scripts" / "make-dev-key.sh"
            script.parent.mkdir(parents=True)
            shutil.copy2(DEV_KEY_SCRIPT, script)
            env = {
                "PATH": "/usr/local/bin:/usr/bin:/bin",
                "HOME": str(Path(tmp) / "home"),
                "ZANKOURIA_KEYRING_DIR": str(repo / "keys-inside-repo"),
            }
            result = subprocess.run(
                ["bash", str(script)],
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("dentro del repositorio", result.stderr)
            self.assertFalse((repo / "keys-inside-repo").exists())

    def test_documentation_present(self) -> None:
        doc = ROOT / "docs" / "LIVE_SECURITY.md"
        self.assertTrue(doc.is_file())
        text = doc.read_text(encoding="utf-8")
        for needle in (
            "M-05",
            "zankouria",
            "sudoers",
            "sshd",
            "pacman-key",
            "private-keys-v1.d",
            "Required DatabaseRequired",
            "zankouria-dev-key",
            "limitaciones",
        ):
            self.assertIn(needle.lower(), text.lower(), needle)


if __name__ == "__main__":
    unittest.main()
