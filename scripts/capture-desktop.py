#!/usr/bin/env python3
"""Captura el escritorio del ISO con grim y un share 9p de QEMU."""

from __future__ import annotations

import os
import select
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "out" / "logs"
SHOTS = ROOT / "docs" / "screenshots"
SHARE = Path("/tmp/zankouria-share")
SHOTS.mkdir(parents=True, exist_ok=True)
LOG.mkdir(parents=True, exist_ok=True)
SHARE.mkdir(parents=True, exist_ok=True)
SHARE.chmod(0o777)
for stale in SHARE.glob("*"):
    stale.unlink()


def iso_path() -> Path:
    isos = sorted((ROOT / "out" / "iso").glob("*.iso"))
    if not isos:
        raise SystemExit("No hay ISO en out/iso")
    return isos[-1]


def main() -> int:
    iso = iso_path()
    cmd = [
        "qemu-system-x86_64",
        "-name", "zankouria-capture",
        "-m", "4096",
        "-smp", "2",
        "-machine", "q35,accel=kvm",
        "-device", "virtio-vga,xres=1920,yres=1080",
        "-cdrom", str(iso),
        "-boot", "d",
        "-display", "none",
        "-serial", "stdio",
        "-virtfs", f"local,path={SHARE},mount_tag=hostshare,security_model=none",
        "-nic", "user,model=virtio-net-pci",
        "-no-reboot",
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL)
    buffer = b""

    def read_for(seconds: float) -> None:
        nonlocal buffer
        deadline = time.time() + seconds
        while time.time() < deadline:
            ready, _, _ = select.select([proc.stdout], [], [], 0.3)
            if ready:
                chunk = os.read(proc.stdout.fileno(), 65536)
                if not chunk:
                    break
                buffer += chunk

    def wait_for(token: str, timeout: float) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            read_for(1.0)
            if token.encode() in buffer:
                return True
        return False

    def send(command: str) -> None:
        proc.stdin.write((command + "\n").encode())
        proc.stdin.flush()

    try:
        if not wait_for("root@zankouria", 240):
            print("Sin prompt de Zankouria", file=sys.stderr)
            return 1
        send(
            "sleep 30; "
            "runuser -u zankouria -- env HOME=/home/zankouria "
            "XDG_RUNTIME_DIR=/run/user/$(id -u zankouria) WAYLAND_DISPLAY=wayland-1 "
            "QT_QPA_PLATFORM=wayland DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u zankouria)/bus "
            "spectacle -b -n -f -o /tmp/desktop.png 2>&1 || echo SPECTACLE_FAIL; "
            "mkdir -p /mnt/host; mount -t 9p -o trans=virtio,version=9p2000.L hostshare /mnt/host 2>&1 || echo MOUNT_FAIL; "
            "cp /tmp/desktop.png /mnt/host/desktop.png 2>&1 || echo COPY_FAIL; "
            "echo CAPTURE_DONE"
        )
        if not wait_for("CAPTURE_DONE", 90):
            print("La captura no terminó", file=sys.stderr)
            return 1
        source = SHARE / "desktop.png"
        if not source.exists():
            print("grim no generó la imagen; revisar el log serial", file=sys.stderr)
            return 1
        out = SHOTS / "desktop-1920x1080.png"
        shutil.copyfile(source, out)
        print(f"Captura: {out}")
        send("poweroff -f")
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    sys.exit(main())
