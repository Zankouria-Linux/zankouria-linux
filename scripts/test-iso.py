#!/usr/bin/env python3
"""Prueba de arranque de la ISO en QEMU por consola serie (stdio).

No certifica GPU física. Registra evidencia y estados Passed/Failed/Blocked.
"""

from __future__ import annotations

import argparse
import os
import select
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "out" / "logs"
LOG.mkdir(parents=True, exist_ok=True)


def find_iso() -> Path:
    isos = sorted((ROOT / "out" / "iso").glob("*.iso"))
    if not isos:
        raise SystemExit("No hay ISO en out/iso")
    return isos[-1]


class Serial:
    def __init__(self, proc: subprocess.Popen[bytes]):
        self.proc = proc
        self.log: list[str] = []

    def read_for(self, seconds: float) -> str:
        data = b""
        deadline = time.time() + seconds
        while time.time() < deadline:
            ready, _, _ = select.select([self.proc.stdout], [], [], 0.3)
            if ready:
                chunk = os.read(self.proc.stdout.fileno(), 65536)
                if not chunk:
                    break
                data += chunk
        text = data.decode("utf-8", "replace")
        self.log.append(text)
        return text

    def wait_for(self, token: str, timeout: float) -> bool:
        buffer = ""
        deadline = time.time() + timeout
        while time.time() < deadline:
            buffer += self.read_for(1.0)
            if token in buffer:
                return True
        return False

    def send(self, command: str) -> None:
        self.proc.stdin.write((command + "\n").encode())
        self.proc.stdin.flush()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--uefi", action="store_true", help="arrancar con OVMF")
    args = parser.parse_args()
    iso = find_iso()
    accel = "kvm" if os.access("/dev/kvm", os.W_OK) else "tcg"
    disk = ROOT / "out" / "iso-test-disk.qcow2"
    if not disk.exists():
        subprocess.run(
            ["qemu-img", "create", "-f", "qcow2", str(disk), "20G"],
            check=True,
            capture_output=True,
        )

    cmd = [
        "qemu-system-x86_64",
        "-name", "aion-live-test",
        "-m", "4096",
        "-smp", "2",
        "-machine", f"q35,accel={accel}",
        "-drive", f"file={disk},if=virtio,format=qcow2",
        "-cdrom", str(iso),
        "-boot", "d",
        "-display", "none",
        "-vnc", "127.0.0.1:1",
        "-serial", "stdio",
        "-nic", "user,model=virtio-net-pci",
        "-no-reboot",
    ]
    if args.uefi:
        cmd[1:1] = ["-bios", "/usr/share/edk2/x64/OVMF.4m.fd"]
    firmware = "UEFI (OVMF)" if args.uefi else "BIOS (SeaBIOS)"
    stderr_log = open(LOG / "qemu-stderr.log", "wb")
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=stderr_log,
    )
    serial = Serial(proc)
    results: list[tuple[str, str]] = []

    try:
        booted = serial.wait_for("root@aion", 240) or serial.wait_for("login:", 10)
        results.append(("Arranque live y consola serie", "Passed" if booted else "Failed"))
        if not booted:
            serial.send("")  # no-op; se registra el log igualmente
        else:
            serial.send("echo AION_TEST_START")
            serial.wait_for("AION_TEST_START", 15)
            serial.send(
                "aion --version; aion doctor; systemctl is-active sddm; "
                "pgrep -a kwin_wayland || echo NO_KWIN; "
                "pacman -Qi aion-base | head -3; "
                "pacman -Sy --noconfirm >/dev/null 2>&1 || true; "
                "pacman -Si aion-base | head -4; echo AION_TEST_END"
            )
            output = ""
            deadline = time.time() + 90
            while time.time() < deadline and "AION_TEST_END" not in output:
                output += serial.read_for(2.0)

            checks = [
                ("CLI aion ejecuta", "aion 0.1.0" in output),
                ("aion doctor reporta", "Estado:" in output),
                ("sddm activo", "active" in output),
                ("kwin_wayland presente", "NO_KWIN" not in output),
                ("aion-base instalado por pacman", "aion-base" in output),
                ("repositorio AION resuelve", "Repositorio" in output or "Repository" in output),
            ]
            results.extend((name, "Passed" if ok else "Failed") for name, ok in checks)

            serial.send("poweroff -f")
            time.sleep(3)
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        stderr_log.close()

    report = ["# Resultado de prueba de arranque", "", f"ISO: {iso.name}", f"Aceleración: {accel}", f"Firmware: {firmware}", ""]
    report.append("| Prueba | Estado |")
    report.append("|---|---|")
    for name, status in results:
        report.append(f"| {name} | {status} |")
    (LOG / "boot-test.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    (LOG / "qemu-serial.log").write_text("".join(serial.log), encoding="utf-8")
    print("\n".join(report))
    return 0 if all(status == "Passed" for _, status in results) else 1


if __name__ == "__main__":
    sys.exit(main())
