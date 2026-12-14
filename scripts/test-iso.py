#!/usr/bin/env python3
"""Prueba de arranque de la ISO en QEMU por consola serie.

No certifica GPU física. Registra evidencia y estados Passed/Failed/Blocked.
"""

from __future__ import annotations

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
    def __init__(self, base: Path):
        self.out_path = Path(f"{base}.out")
        self.in_path = Path(f"{base}.in")
        self.log = []
        self.fd_out = None
        self.fd_in = None

    def open(self, timeout: float = 20.0) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.out_path.exists() and self.in_path.exists():
                self.fd_out = os.open(self.out_path, os.O_RDONLY | os.O_NONBLOCK)
                self.fd_in = os.open(self.in_path, os.O_WRONLY | os.O_NONBLOCK)
                return
            time.sleep(0.2)
        raise SystemExit("No se crearon los pipes de la consola serie")

    def read_for(self, seconds: float) -> str:
        data = b""
        deadline = time.time() + seconds
        while time.time() < deadline:
            ready, _, _ = select.select([self.fd_out], [], [], 0.3)
            if ready:
                try:
                    chunk = os.read(self.fd_out, 65536)
                except OSError:
                    break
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
        os.write(self.fd_in, (command + "\n").encode())

    def close(self) -> None:
        for fd in (self.fd_out, self.fd_in):
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass


def main() -> int:
    iso = find_iso()
    accel = "kvm" if os.access("/dev/kvm", os.W_OK) else "tcg"
    disk = ROOT / "out" / "iso-test-disk.qcow2"
    if not disk.exists():
        subprocess.run(
            ["qemu-img", "create", "-f", "qcow2", str(disk), "20G"],
            check=True,
            capture_output=True,
        )

    serial_base = LOG / "qemu-serial"
    for suffix in (".in", ".out"):
        Path(str(serial_base) + suffix).unlink(missing_ok=True)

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
        "-serial", f"pipe:{serial_base}",
        "-nic", "user,model=virtio-net-pci",
        "-no-reboot",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    serial = Serial(serial_base)
    results: list[tuple[str, str]] = []

    try:
        serial.open()
        booted = serial.wait_for("root@aion", 240) or serial.wait_for("login:", 10)
        results.append(("Arranque live y consola serie", "Passed" if booted else "Failed"))
        if not booted:
            raise SystemExit(1)

        serial.send("echo AION_TEST_START")
        serial.wait_for("AION_TEST_START", 15)
        serial.send("aion --version; aion doctor; systemctl is-active sddm; "
                    "pgrep -a kwin_wayland || echo NO_KWIN; "
                    "pacman -Qi aion-base | head -3; "
                    "pacman -Sy --noconfirm >/dev/null 2>&1 || true; "
                    "pacman -Si aion-base | head -4; echo AION_TEST_END")
        output = ""
        deadline = time.time() + 90
        while time.time() < deadline and "AION_TEST_END" not in output:
            output += serial.read_for(2.0)
        results.append(("CLI aion ejecuta", "Passed" if "aion 0.1.0" in output else "Failed"))
        results.append(("aion doctor reporta", "Passed" if "Estado:" in output else "Failed"))
        results.append(("sddm activo", "Passed" if "active" in output else "Failed"))
        results.append(("kwin_wayland presente", "Passed" if "NO_KWIN" not in output else "Failed"))
        results.append(("aion-base instalado por pacman", "Passed" if "aion-base" in output else "Failed"))
        results.append(("repositorio AION resuelve", "Passed" if "Repository" in output or "Repositorio" in output else "Failed"))

        serial.send("poweroff -f")
        time.sleep(3)
    finally:
        serial.close()
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()

    report = ["# Resultado de prueba de arranque", "", f"ISO: {iso.name}", f"Aceleración: {accel}", ""]
    report.append("| Prueba | Estado |")
    report.append("|---|---|")
    for name, status in results:
        report.append(f"| {name} | {status} |")
    (LOG / "boot-test.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))
    return 0 if all(status == "Passed" for _, status in results) else 1


if __name__ == "__main__":
    sys.exit(main())
