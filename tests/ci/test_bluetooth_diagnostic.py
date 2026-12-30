#!/usr/bin/env python3
"""Pruebas del diagnóstico Bluetooth: sintaxis, solo lectura, redacción y perfil live."""

from __future__ import annotations

import os
import re
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = (
    ROOT
    / "iso"
    / "profile"
    / "airootfs"
    / "usr"
    / "local"
    / "bin"
    / "zankouria-diagnose-bluetooth"
)
WRAPPER = ROOT / "scripts" / "diagnose-bluetooth.sh"
PROFILEDEF = ROOT / "iso" / "profile" / "profiledef.sh"
PACKAGES = ROOT / "iso" / "profile" / "packages.x86_64"

FORBIDDEN_ACTIVE_COMMANDS = (
    r"\bsudo\b",
    r"\bmodprobe\b",
    r"\brmmod\b",
    r"\binsmod\b",
    r"\bpacman\s+-(?:S|R|U)\b",
    r"\bsystemctl\s+(?:start|stop|restart|enable|disable|mask|unmask|reload|daemon-reload)\b",
    r"\brfkill\s+(?:block|unblock)\b",
    r"\bbluetoothctl\s+(?:power|scan|connect|disconnect|pair|remove|trust|agent|discoverable)\b",
    r"\b(?:nmcli|iw)\b",
    r"\btee\b",
)


def active_code_lines(text: str) -> list[str]:
    lines = []
    for raw in text.splitlines():
        if raw.lstrip().startswith("#"):
            continue
        lines.append(raw)
    return lines


def write_command(path: Path, body: str) -> None:
    path.write_text(body, encoding="utf-8")
    path.chmod(0o755)


class BluetoothDiagnosticTests(unittest.TestCase):
    def test_script_present_executable_and_profile_wired(self) -> None:
        self.assertTrue(SCRIPT.is_file(), SCRIPT)
        self.assertTrue(SCRIPT.stat().st_mode & stat.S_IXUSR)
        self.assertTrue(WRAPPER.exists(), WRAPPER)
        self.assertEqual(WRAPPER.resolve(), SCRIPT.resolve())
        profile = PROFILEDEF.read_text(encoding="utf-8")
        self.assertIn(
            '["/usr/local/bin/zankouria-diagnose-bluetooth"]="0:0:755"', profile
        )
        packages = {
            line.strip()
            for line in PACKAGES.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        }
        for pkg in ("bluez", "bluez-utils", "bluedevil", "linux-firmware"):
            self.assertIn(pkg, packages)

    def test_syntax_and_read_only_surface(self) -> None:
        for path in (SCRIPT, WRAPPER):
            proc = subprocess.run(
                ["bash", "-n", str(path)], capture_output=True, text=True, check=False
            )
            self.assertEqual(proc.returncode, 0, f"{path}: {proc.stderr}")
        text = SCRIPT.read_text(encoding="utf-8")
        code = "\n".join(active_code_lines(text))
        for pattern in FORBIDDEN_ACTIVE_COMMANDS:
            self.assertIsNone(re.search(pattern, code), pattern)
        for line in active_code_lines(text):
            self.assertIsNone(
                re.search(r"(?<![\w<>-])>(?!\s*/dev/null|&)", line),
                f"redirección no permitida: {line}",
            )

    def test_fixture_output_redacts_mac_and_adapter_identity(self) -> None:
        with tempfile.TemporaryDirectory(prefix="zk-bt-diag-") as tmp:
            bin_dir = Path(tmp) / "bin"
            bin_dir.mkdir()
            write_command(
                bin_dir / "uname",
                "#!/usr/bin/env bash\necho 7.3.7-test\n",
            )
            write_command(
                bin_dir / "id",
                "#!/usr/bin/env bash\n"
                'if [ "${1:-}" = "-u" ]; then echo 1000; else echo "video render audio storage"; fi\n',
            )
            write_command(
                bin_dir / "pacman",
                "#!/usr/bin/env bash\n"
                'if [ "${1:-}" != "-Q" ]; then exit 9; fi\n'
                'case "${2:-}" in\n'
                "  bluez|bluez-utils|bluedevil|linux-firmware|linux-firmware-intel)\n"
                '    echo "$2 5.88-1" ;;\n'
                "  *) exit 1 ;;\n"
                "esac\n",
            )
            write_command(
                bin_dir / "systemctl",
                "#!/usr/bin/env bash\n"
                'case "${1:-}" in\n'
                '  is-active) echo active ;;\n'
                '  is-enabled) echo enabled ;;\n'
                "  show)\n"
                "    printf 'Id=bluetooth.service\\nLoadState=loaded\\nActiveState=active\\n'\n"
                "    printf 'SubState=running\\nUnitFileState=enabled\\n'\n"
                "    printf 'FragmentPath=/usr/lib/systemd/system/bluetooth.service\\nConditionResult=yes\\n'\n"
                "    ;;\n"
                '  *) echo "unexpected systemctl args: $*" >&2; exit 9 ;;\n'
                "esac\n",
            )
            write_command(
                bin_dir / "busctl",
                "#!/usr/bin/env bash\n"
                'if [ "${1:-}" != "--system" ]; then echo "unexpected busctl args: $*" >&2; exit 9; fi\n'
                'if [ "${2:-}" = "list" ]; then\n'
                "  echo 'org.bluez 1234 root:root org.bluez'\n"
                "  echo 'org.freedesktop.DBus 1 root:root org.freedesktop.DBus'\n"
                'elif [ "${2:-}" = "status" ]; then\n'
                "  echo 'org.bluez'\n"
                "else\n"
                '  echo "unexpected busctl args: $*" >&2; exit 9\n'
                "fi\n",
            )
            write_command(
                bin_dir / "lsmod",
                "#!/usr/bin/env bash\n"
                "printf 'Module Size Used by\\nbtusb 69632 0\\next4 1000 1\\n'\n",
            )
            write_command(
                bin_dir / "lspci",
                "#!/usr/bin/env bash\n"
                "printf '0000:00:14.3 Network controller [0280]: Intel Corporation Device [8086:a0f0]\\n'\n"
                "printf '\\tKernel driver in use: iwlwifi\\n'\n"
                "printf '0000:00:02.0 VGA compatible controller [0300]: Intel Corporation Device [8086:9a49]\\n'\n"
                "printf '\\tKernel driver in use: i915\\n'\n",
            )
            write_command(
                bin_dir / "lsusb",
                "#!/usr/bin/env bash\n"
                "echo 'Bus 001 Device 002: ID 8087:0029 Intel Corp. AX200 Bluetooth'\n"
                "echo 'Bus 001 Device 003: ID 1234:5678 Example Camera'\n",
            )
            write_command(
                bin_dir / "rfkill",
                "#!/usr/bin/env bash\n"
                'if [ "${1:-}" != "list" ]; then echo "unexpected rfkill args: $*" >&2; exit 9; fi\n'
                "printf '0: hci0: Bluetooth\\n\\tSoft blocked: no\\n\\tHard blocked: no\\n'\n",
            )
            write_command(
                bin_dir / "bluetoothctl",
                "#!/usr/bin/env bash\n"
                'case "${1:-}" in\n'
                '  --version) echo "bluetoothctl: 5.88" ;;\n'
                '  list)\n'
                "    echo 'Controller AA:BB:CC:DD:EE:FF secret-controller-host'\n"
                "    echo 'Controller 11:22:33:44:55:66 otro-host' ;;\n"
                "  show)\n"
                "    printf 'Controller AA:BB:CC:DD:EE:FF\\n\\tName: secret-host\\n\\tAlias: secret-alias\\n'\n"
                "    printf '\\tPowered: yes\\n\\tPowerState: on\\n' ;;\n"
                '  *) echo "unexpected bluetoothctl args: $*" >&2; exit 9 ;;\n'
                "esac\n",
            )
            write_command(
                bin_dir / "journalctl",
                "#!/usr/bin/env bash\n"
                "printf 'Bluetooth: hci0: AA:BB:CC:DD:EE:FF firmware loaded\\n'\n"
                "printf 'Name: secret-host\\n'\n"
                "printf 'bluetoothd: adapter AA:BB:CC:DD:EE:FF Alias: secret-alias\\n'\n"
                "printf '/org/bluez/hci0/dev_E8_9E_13_AA_A9_F9 ready\\n'\n",
            )
            write_command(
                bin_dir / "dmesg",
                "#!/usr/bin/env bash\n"
                "echo 'Bluetooth: hci0: AA:BB:CC:DD:EE:FF'\n",
            )
            env = {
                "PATH": f"{bin_dir}:/usr/bin:/bin",
                "LC_ALL": "C",
                "HOME": tmp,
            }
            proc = subprocess.run(
                ["bash", str(SCRIPT)],
                capture_output=True,
                text=True,
                env=env,
                timeout=20,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertNotIn("unexpected", proc.stderr)
            out = proc.stdout
            for leaked in (
                "AA:BB:CC:DD:EE:FF",
                "11:22:33:44:55:66",
                "E8_9E_13_AA_A9_F9",
                "secret-host",
                "secret-alias",
                "secret-controller-host",
                "otro-host",
            ):
                self.assertNotIn(leaked, out)
            self.assertIn("<redacted-mac>", out)
            self.assertIn("Powered: yes", out)
            self.assertIn("bluez 5.88-1", out)
            self.assertIn("linux-firmware-atheros: ausente", out)
            self.assertIn("btusb", out)
            self.assertIn("org.bluez", out)
            self.assertIn("Bluetooth", out)
            self.assertNotIn("i915", out)
            self.assertNotIn("Example Camera", out)


if __name__ == "__main__":
    unittest.main()
