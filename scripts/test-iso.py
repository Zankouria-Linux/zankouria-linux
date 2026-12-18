#!/usr/bin/env python3
"""Prueba de arranque de la ISO live endurecida en QEMU (sin root serial).

El live endurecido (Agente 10) bloquea contraseñas y no ofrece shell root por
serial ni SSH; el único acceso es la sesión gráfica KDE autologueada. Por eso
esta prueba ya no envía comandos por consola serie ni asume `root@zankouria`:

1. Arranca la ISO (BIOS o UEFI) con disco desechable y VNC local.
2. Comprueba que la consola serie no expone prompt root (`root@zankouria`).
3. Obtiene una captura real de la pantalla por QMP (`screendump`) y verifica
   que la salida gráfica no está vacía (SDDM/KDE en marcha).
4. Marca como `Blocked` la verificación funcional interactiva de CLI e
   instaladores, que corresponde a QEMU/VNC de Agente 11 o al sistema
   instalado; no fabrica resultados sin acceso a la sesión.

No certifica GPU física ni ejecuta instaladores. Registra evidencia en
`out/logs/` y estados Passed/Failed/Blocked.
"""

from __future__ import annotations

import argparse
import json
import os
import select
import socket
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
            ready, _, _ = select.select([self.proc.stdout], [], [], 0.2)
            if ready:
                chunk = os.read(self.proc.stdout.fileno(), 65536)
                if not chunk:
                    break
                data += chunk
        text = data.decode("utf-8", "replace")
        if text:
            self.log.append(text)
        return text

    @property
    def text(self) -> str:
        return "".join(self.log)


def qmp_command(sock_path: Path, execute: str, arguments: dict | None = None) -> dict:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.settimeout(10)
        sock.connect(str(sock_path))
        reader = sock.makefile("rb")
        greeting = reader.readline()
        if not greeting:
            raise RuntimeError("QMP sin saludo")
        sock.sendall(json.dumps({"execute": "qmp_capabilities"}).encode() + b"\n")
        while True:
            line = reader.readline()
            if not line:
                raise RuntimeError("QMP cerró durante qmp_capabilities")
            message = json.loads(line)
            if "return" in message or "error" in message:
                if "error" in message:
                    raise RuntimeError(f"QMP qmp_capabilities: {message['error']}")
                break
        payload: dict = {"execute": execute}
        if arguments:
            payload["arguments"] = arguments
        sock.sendall(json.dumps(payload).encode() + b"\n")
        while True:
            line = reader.readline()
            if not line:
                raise RuntimeError(f"QMP cerró durante {execute}")
            message = json.loads(line)
            if "return" in message:
                return message
            if "error" in message:
                raise RuntimeError(f"QMP {execute}: {message['error']}")


def parse_ppm(data: bytes) -> tuple[int, int, bytes] | None:
    if not data.startswith(b"P6"):
        return None
    tokens: list[bytes] = []
    index = 0
    length = len(data)
    while len(tokens) < 4 and index < length:
        while index < length and data[index] in b" \t\r\n":
            index += 1
        if index < length and data[index] == ord("#"):
            while index < length and data[index] not in b"\r\n":
                index += 1
            continue
        start = index
        while index < length and data[index] not in b" \t\r\n":
            index += 1
        tokens.append(data[start:index])
    if len(tokens) != 4:
        return None
    if tokens[0] != b"P6":
        return None
    try:
        width = int(tokens[1])
        height = int(tokens[2])
        maxval = int(tokens[3])
    except ValueError:
        return None
    if maxval != 255 or width <= 0 or height <= 0:
        return None
    if index >= length or data[index] not in b" \t\r\n":
        return None
    index += 1
    pixels = data[index:]
    if len(pixels) < width * height * 3:
        return None
    return width, height, pixels


def screenshot_has_content(path: Path) -> tuple[bool, str]:
    try:
        parsed = parse_ppm(path.read_bytes())
    except OSError as exc:
        return False, f"captura ilegible: {exc}"
    if parsed is None:
        return False, "captura PPM inválida/incompleta"
    width, height, pixels = parsed
    if width < 640 or height < 480:
        return False, f"resolución inesperada {width}x{height}"
    step = max(3, (len(pixels) // 30000) // 3 * 3)
    colors: set[bytes] = set()
    min_lum = 255
    max_lum = 0
    for offset in range(0, len(pixels) - 3, step):
        pixel = pixels[offset : offset + 3]
        colors.add(pixel)
        if len(colors) > 24:
            break
        lum = (pixel[0] + pixel[1] + pixel[2]) // 3
        min_lum = min(min_lum, lum)
        max_lum = max(max_lum, lum)
    if len(colors) <= 3 or max_lum - min_lum < 16:
        return False, f"pantalla casi uniforme ({len(colors)} colores, rango {max_lum - min_lum})"
    return True, f"{width}x{height}, {len(colors)}{'+' if len(colors) > 24 else ''} colores"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--uefi", action="store_true", help="arrancar con OVMF")
    parser.add_argument("--timeout", type=float, default=180.0, help="espera máxima de arranque gráfico")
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

    qmp_sock = LOG / f"qmp-{os.getpid()}.sock"
    screenshot = LOG / "boot-screenshot.ppm"
    for path in (qmp_sock, screenshot):
        try:
            path.unlink()
        except FileNotFoundError:
            pass

    cmd = [
        "qemu-system-x86_64",
        "-name", "zankouria-live-test",
        "-m", "4096",
        "-smp", "2",
        "-machine", f"q35,accel={accel}",
        "-device", "virtio-vga",
        "-drive", f"file={disk},if=virtio,format=qcow2",
        "-cdrom", str(iso),
        "-boot", "d",
        "-display", "none",
        "-vnc", "127.0.0.1:1",
        "-qmp", f"unix:{qmp_sock},server,nowait",
        "-serial", "stdio",
        "-nic", "user,model=virtio-net-pci",
        "-no-reboot",
    ]
    if args.uefi:
        cmd[1:1] = ["-bios", "/usr/share/edk2/x64/OVMF.4m.fd"]
        idx = cmd.index("-cdrom")
        del cmd[idx : idx + 2]
        cmd += ["-drive", f"file={iso},format=raw,if=virtio"]
    firmware = "UEFI (OVMF)" if args.uefi else "BIOS (SeaBIOS)"
    stderr_log = open(LOG / "qemu-stderr.log", "wb")
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=stderr_log,
    )
    serial = Serial(proc)
    results: list[tuple[str, str]] = []
    notes: list[str] = []

    try:
        deadline = time.time() + args.timeout
        qmp_ready = False
        graphical = False
        graphic_detail = "sin captura"
        while time.time() < deadline:
            serial.read_for(1.0)
            if proc.poll() is not None:
                notes.append(f"QEMU terminó antes de tiempo (rc={proc.returncode})")
                break
            if not qmp_ready and qmp_sock.exists():
                try:
                    qmp_command(qmp_sock, "query-status")
                    qmp_ready = True
                except (OSError, RuntimeError, ValueError):
                    qmp_ready = False
            if qmp_ready:
                try:
                    qmp_command(qmp_sock, "screendump", {"filename": str(screenshot)})
                    ok, detail = screenshot_has_content(screenshot)
                    graphic_detail = detail
                    if ok:
                        graphical = True
                        break
                except (OSError, RuntimeError, ValueError) as exc:
                    graphic_detail = f"QMP screendump falló: {exc}"
        final_serial = serial.read_for(1.0)
        del final_serial
        root_prompt = "root@zankouria" in serial.text
        alive = proc.poll() is None
        results.append((
            "Arranque live sin autologin root por serial",
            "Passed" if alive and not root_prompt else "Failed",
        ))
        if root_prompt:
            notes.append("la consola serie expuso root@zankouria (regresión de hardening)")
        results.append((
            "Pantalla gráfica live no vacía (QMP screendump)",
            "Passed" if graphical else "Failed",
        ))
        if not graphical:
            notes.append(f"captura gráfica: {graphic_detail}")
        results.append((
            "Verificación funcional CLI/instaladores en live",
            "Blocked",
        ))
        notes.append(
            "CLI/Calamares/Archinstall requieren sesión gráfica interactiva o "
            "instalación real en QEMU; validación end-to-end de Agente 11."
        )
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        stderr_log.close()
        for path in (LOG / f"qmp-{os.getpid()}.sock"):
            try:
                path.unlink()
            except FileNotFoundError:
                pass

    report = [
        "# Resultado de prueba de arranque live",
        "",
        f"ISO: {iso.name}",
        f"Aceleración: {accel}",
        f"Firmware: {firmware}",
        "",
        "| Prueba | Estado |",
        "|---|---|",
    ]
    report.extend(f"| {name} | {status} |" for name, status in results)
    if notes:
        report.extend(["", "## Notas", ""])
        report.extend(f"- {note}" for note in notes)
    (LOG / "boot-test.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    (LOG / "qemu-serial.log").write_text(serial.text, encoding="utf-8")
    print("\n".join(report))
    critical = results[:2]
    return 0 if all(status == "Passed" for _, status in critical) else 1


if __name__ == "__main__":
    sys.exit(main())
