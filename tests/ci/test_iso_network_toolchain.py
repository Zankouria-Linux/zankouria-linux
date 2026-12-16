#!/usr/bin/env python3
"""Contratos de red controlada y toolchain fijada del builder ISO.

No usa Docker ni red externa: valida constantes contra el lock de
builder-image, extrae el proxy Unix y el relay embebidos en los scripts y
prueba en local el rechazo de destinos no permitidos y el puente TCP/Unix.
"""

from __future__ import annotations

import json
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILDER = ROOT / "scripts" / "build-iso.sh"
INNER = ROOT / "scripts" / "iso-build-inner.sh"
LOCK = ROOT / "builder-image" / "builder-image.lock.json"


def extract_heredoc(text: str, delimiter: str) -> str:
    match = re.search(
        rf"cat > [^\n]+ <<'{re.escape(delimiter)}'\n(.*?)\n{re.escape(delimiter)}\n",
        text,
        re.DOTALL,
    )
    if not match:
        raise AssertionError(f"no se encontró el heredoc {delimiter}")
    return match.group(1)


class IsoNetworkToolchainStaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.builder = BUILDER.read_text(encoding="utf-8")
        cls.inner = INNER.read_text(encoding="utf-8")
        cls.lock = json.loads(LOCK.read_text(encoding="utf-8"))

    def test_default_image_and_snapshot_match_builder_lock(self) -> None:
        match = re.search(r'^DEFAULT_IMAGE="([^"]+)"', self.builder, re.MULTILINE)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), self.lock["build_result"]["image_id"])
        match = re.search(
            r'^ARCH_SNAPSHOT_DATE="\$\{ZANKOURIA_ISO_ARCH_SNAPSHOT_DATE:-([^}]+)\}"',
            self.builder,
            re.MULTILINE,
        )
        self.assertIsNotNone(match)
        expected = self.lock["snapshot"]["snapshot_date_utc"].replace("-", "/")
        self.assertEqual(match.group(1), expected)

    def test_network_mode_defaults_to_controlled_proxy_without_fallback(self) -> None:
        self.assertIn('NETWORK_MODE="${ZANKOURIA_ISO_NETWORK:-proxy}"', self.builder)
        self.assertIn("--network none", self.builder)
        self.assertIn("--network host", self.builder)
        self.assertIn("ZANKOURIA_ISO_NETWORK inválido", self.builder)
        proxy = extract_heredoc(self.builder, "ZK_EGRESS_PROXY_PY")
        self.assertIn('ALLOWED = {("archive.archlinux.org", 443)}', proxy)
        self.assertNotIn("example.com", proxy)
        self.assertNotIn("0.0.0.0", proxy)
        self.assertIn("deny(conn)", proxy)
        self.assertIn("Modo proxy exige solo la interfaz loopback", self.inner)
        self.assertIn("Modo proxy no debe tener ruta por defecto", self.inner)

    def test_toolchain_and_profile_pacman_are_pinned_to_snapshot(self) -> None:
        self.assertIn("ZANKOURIA_ISO_ARCH_SNAPSHOT_DATE", self.builder)
        self.assertIn("Server = https://archive.archlinux.org/repos/$ARCH_SNAPSHOT_DATE/", self.inner)
        self.assertIn("pacman --config /tmp/zankouria-toolchain-pacman.conf -Sy", self.inner)
        self.assertIn("pin_profile_pacman_conf", self.inner)
        self.assertIn("no se permite fallback rolling", self.inner)
        self.assertIn("No se fijaron exactamente dos servidores de snapshot", self.inner)
        self.assertIn("SigLevel = Required DatabaseOptional", self.inner)

    def test_production_release_modes_fail_closed(self) -> None:
        self.assertIn("release|release-candidate|production-release", self.builder)
        self.assertIn("cadena/clave de producción está ausente", self.builder)
        self.assertIn("release|release-candidate|production-release", self.inner)
        self.assertNotIn("GPG key", self.builder)

    def test_host_proxy_denies_unlisted_destination_without_network(self) -> None:
        proxy_code = extract_heredoc(self.builder, "ZK_EGRESS_PROXY_PY")
        with tempfile.TemporaryDirectory(prefix="zk-proxy-test-") as tmp_name:
            tmp = Path(tmp_name)
            script = tmp / "proxy.py"
            script.write_text(proxy_code, encoding="utf-8")
            sock_path = tmp / "proxy.sock"
            proc = subprocess.Popen(
                [sys.executable, str(script), str(sock_path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                deadline = time.time() + 5
                while not sock_path.exists() and time.time() < deadline:
                    time.sleep(0.02)
                self.assertTrue(sock_path.exists(), "el proxy Unix no abrió el socket")
                for request in (
                    b"CONNECT example.com:443 HTTP/1.1\r\nHost: example.com:443\r\n\r\n",
                    b"GET http://archive.archlinux.org/ HTTP/1.1\r\nHost: archive.archlinux.org\r\n\r\n",
                    b"CONNECT archive.archlinux.org:22 HTTP/1.1\r\n\r\n",
                ):
                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                        client.settimeout(5)
                        client.connect(str(sock_path))
                        client.sendall(request)
                        response = client.recv(4096)
                    self.assertTrue(
                        response.startswith(b"HTTP/1.1 403"),
                        f"respuesta inesperada: {response!r}",
                    )
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)

    def test_inner_relay_bridges_tcp_to_unix_socket(self) -> None:
        relay_code = extract_heredoc(self.inner, "ZK_EGRESS_RELAY_PY")
        with tempfile.TemporaryDirectory(prefix="zk-relay-test-") as tmp_name:
            tmp = Path(tmp_name)
            script = tmp / "relay.py"
            script.write_text(relay_code, encoding="utf-8")
            unix_path = tmp / "proxy.sock"
            stop = threading.Event()

            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(str(unix_path))
            server.listen(4)
            server.settimeout(0.2)

            def echo_server() -> None:
                while not stop.is_set():
                    try:
                        conn, _ = server.accept()
                    except socket.timeout:
                        continue
                    except OSError:
                        break
                    with conn:
                        data = conn.recv(4096)
                        if data:
                            conn.sendall(b"echo:" + data)

            thread = threading.Thread(target=echo_server, daemon=True)
            thread.start()
            port_probe = socket.socket()
            port_probe.bind(("127.0.0.1", 0))
            port = port_probe.getsockname()[1]
            port_probe.close()
            proc = subprocess.Popen(
                [sys.executable, str(script), str(unix_path), str(port)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                deadline = time.time() + 5
                while time.time() < deadline:
                    try:
                        with socket.create_connection(("127.0.0.1", port), timeout=0.5) as client:
                            client.sendall(b"ping")
                            self.assertEqual(client.recv(4096), b"echo:ping")
                        break
                    except OSError:
                        time.sleep(0.05)
                else:
                    self.fail("el relay del inner no aceptó conexiones TCP locales")
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
                stop.set()
                server.close()
                thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
