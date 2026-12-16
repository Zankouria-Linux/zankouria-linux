#!/usr/bin/env python3
"""Static recipe verification and runtime verification for the Zankouria builder image.

Static checks validate builder-image.lock.json, Containerfile, pacman.conf and
packages.sha256 without touching Docker. Optional --snapshot-dir verifies the
locked package/signature files against a local snapshot directory.

Runtime checks (--image TAG) run non-privileged, network-disabled probes inside
the built image and compare tool versions, builder user, environment, absence of
privilege escalation, hashes, no private key material and read-only access to
snapshot/inputs mounts with the lock. This never pushes or publishes an image.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCK_PATH = HERE / "builder-image.lock.json"
CONTAINERFILE_PATH = HERE / "Containerfile"
PACMAN_CONF_PATH = HERE / "pacman.conf"
PACKAGES_SHA_PATH = HERE / "packages.sha256"
HEX64 = re.compile(r"^[0-9a-f]{64}$")
DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9+._:@-]*$")


class VerifyError(Exception):
    pass


def fail(message: str) -> None:
    raise VerifyError(message)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json(value) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            fail(f"clave JSON duplicada: {key}")
        result[key] = value
    return result


def load_lock() -> dict:
    try:
        raw = LOCK_PATH.read_bytes()
    except OSError as exc:
        fail(f"lock ilegible: {exc}")
    if raw.startswith(b"\xef\xbb\xbf"):
        fail("lock: BOM UTF-8 no permitido")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        fail(f"lock: UTF-8 inválido: {exc}")
    try:
        lock = json.loads(text, object_pairs_hook=no_duplicates)
    except ValueError as exc:
        fail(f"lock: JSON inválido: {exc}")
    if not isinstance(lock, dict):
        fail("lock debe ser objeto JSON")
    if lock.get("schema_version") != "1.0" or lock.get("kind") != "zankouria.builder-image.lock":
        fail("lock: schema_version/kind inesperados")
    return lock


def active_lines(text: str) -> list[str]:
    return [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def compute_definition_sha(lock: dict, containerfile_bytes: bytes) -> str:
    core = json.loads(json.dumps(lock))
    core.pop("build_result", None)
    core.setdefault("definition", {}).pop("definition_sha256", None)
    return sha256_bytes(containerfile_bytes + b"\n" + canonical_json(core))


def verify_static(lock: dict, snapshot_dir: Path | None = None) -> dict:
    checks: dict[str, object] = {}
    containerfile_bytes = CONTAINERFILE_PATH.read_bytes()
    containerfile_text = containerfile_bytes.decode("utf-8")
    active = active_lines(containerfile_text)
    active_joined = "\n".join(active)

    # Base image pinned by digest; no tag-only FROM.
    base = lock["base_image"]
    if not DIGEST_RE.fullmatch(base["digest"]):
        fail("base_image.digest inválido")
    expected_from = f"FROM archlinux@{base['digest']}"
    froms = [line for line in active if line.startswith("FROM ")]
    if froms != [expected_from]:
        fail(f"Containerfile: FROM debe ser exactamente {expected_from!r} (recibido {froms!r})")
    if base["ref"] != expected_from.split(" ", 1)[1]:
        fail("base_image.ref no coincide con base_image.digest")
    if ":latest" in active_joined:
        fail("Containerfile: tag móvil :latest en instrucción activa")
    checks["containerfile_from_pinned"] = True

    # Definition hashes.
    defn = lock["definition"]
    if defn["containerfile_sha256"] != sha256_bytes(containerfile_bytes):
        fail("definition.containerfile_sha256 no coincide con Containerfile")
    if defn["pacman_conf_sha256"] != sha256_file(PACMAN_CONF_PATH) or lock["pacman_conf"]["sha256"] != sha256_file(PACMAN_CONF_PATH):
        fail("hash de pacman.conf no coincide con lock")
    if defn["packages_sha256_file_sha256"] != sha256_file(PACKAGES_SHA_PATH) or lock["packages_sha256"]["sha256"] != sha256_file(PACKAGES_SHA_PATH):
        fail("hash de packages.sha256 no coincide con lock")
    computed_definition = compute_definition_sha(lock, containerfile_bytes)
    if defn["definition_sha256"] != computed_definition:
        fail(
            "definition.definition_sha256 no coincide: "
            f"{defn['definition_sha256']} != {computed_definition}"
        )
    if not HEX64.fullmatch(defn["definition_sha256"]):
        fail("definition.definition_sha256 no es SHA-256 hex")
    checks["definition_sha256"] = computed_definition

    # Environment, build args, labels, builder user and installation steps.
    env = lock["environment"]
    build_args = lock["build_args"]
    for token in (
        f"ARG SOURCE_DATE_EPOCH={env['SOURCE_DATE_EPOCH']}",
        f"ARG PACKAGE_MIRROR={build_args['PACKAGE_MIRROR']}",
        "ARG DEFINITION_SHA256=",
        f"ENV LC_ALL={env['LC_ALL']}",
        f"LANG={env['LANG']}",
        f"TZ={env['TZ']}",
        "SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH}",
        "COPY pacman.conf /etc/pacman.conf",
        "COPY packages.sha256 /usr/share/zankouria/builder-image/packages.sha256",
        f'org.zankouria.builder-image.base-digest="{base["digest"]}"',
        f'org.zankouria.builder-image.snapshot-id="{lock["snapshot"]["arch_snapshot_id"]}"',
        'org.zankouria.builder-image.experimental="true"',
        'org.zankouria.builder-image.release-ready="false"',
        'org.zankouria.builder-image.definition-sha256="${DEFINITION_SHA256}"',
        "pacman-key --gpgdir /tmp/builder-gnupg --init",
        "pacman-key --gpgdir /tmp/builder-gnupg --populate-from /usr/share/pacman/keyrings --populate archlinux",
        "sha256sum -c /usr/share/zankouria/builder-image/packages.sha256",
        "pacman -U --noconfirm --noprogressbar --assume-installed sudo=1.9.17.p2-7",
        "groupadd --gid 65532 builder",
        "useradd --uid 65532 --gid 65532 --home-dir /home/builder --create-home --shell /bin/bash --no-user-group builder",
        "passwd -l builder",
        "install -d -m 0755 /out /inputs /build",
        "chown 65532:65532 /build",
        "USER root",
    ):
        if token not in containerfile_text:
            fail(f"Containerfile: falta fragmento esperado: {token}")
    if build_args["SOURCE_DATE_EPOCH"] != env["SOURCE_DATE_EPOCH"]:
        fail("build_args.SOURCE_DATE_EPOCH != environment.SOURCE_DATE_EPOCH")
    for forbidden in ("pacman -Sy", "pacman -Syu", "mirrorlist", "--privileged", "docker push"):
        if forbidden in active_joined:
            fail(f"Containerfile: instrucción activa prohibida: {forbidden}")
    if "PRIVATE KEY" in containerfile_text:
        fail("Containerfile contiene material de clave privada")
    checks["containerfile_contract"] = True

    # Fixed pacman.conf policy.
    pacman_text = PACMAN_CONF_PATH.read_text(encoding="utf-8")
    pacman_active = "\n".join(active_lines(pacman_text))
    for needle in (
        "SigLevel = Required DatabaseOptional",
        "LocalFileSigLevel = Required",
        "RemoteFileSigLevel = Required",
        "NoExtract = etc/pacman.conf etc/pacman.d/mirrorlist",
        "GPGDir = /etc/pacman.d/gnupg",
        "DBPath = /var/lib/pacman",
        "CacheDir = /var/cache/pacman/pkg",
        "[core]",
        "[extra]",
        "Server = https://archive.archlinux.org/repos/2026/12/10/$repo/os/$arch",
    ):
        if needle not in pacman_active:
            fail(f"pacman.conf: falta política esperada: {needle}")
    if pacman_active.count("Server = https://archive.archlinux.org/repos/2026/12/10/$repo/os/$arch") != 2:
        fail("pacman.conf: se esperaban exactamente dos Server fijados (core y extra)")
    for line in active_lines(pacman_text):
        lower = line.lower()
        if re.search(r"\b(trustall|never|optional)\b", lower):
            fail(f"pacman.conf: política debilitada: {line}")
        if lower.startswith("include") or "mirrorlist" in lower and not lower.startswith("noextract"):
            fail(f"pacman.conf: Include/mirrorlist no permitido: {line}")
    checks["pacman_conf_policy"] = True

    # Package lock and packages.sha256 consistency.
    packages = lock["packages"]
    if not isinstance(packages, list) or not packages:
        fail("lock.packages vacío")
    names = [entry["name"] for entry in packages]
    if len(names) != len(set(names)):
        fail("lock.packages contiene nombres duplicados")
    if "sudo" in names:
        fail("lock.packages no debe incluir sudo (excluded_packages)")
    sha_lines = [line for line in PACKAGES_SHA_PATH.read_text(encoding="utf-8").splitlines() if line]
    if len(sha_lines) != 2 * len(packages) or lock["packages_sha256"]["entries"] != len(sha_lines):
        fail("packages.sha256: número de entradas no coincide con lock")
    expected_hashes: dict[str, str] = {}
    for entry in packages:
        for field in ("name", "version", "arch", "filename", "archive_path", "source_url", "signature_archive_path", "signature_source_url"):
            if not isinstance(entry.get(field), str) or not entry[field]:
                fail(f"paquete {entry.get('name')}: campo inválido {field}")
        for field in ("sha256", "signature_sha256"):
            if not HEX64.fullmatch(entry[field]):
                fail(f"paquete {entry['name']}: {field} inválido")
        if not SAFE_NAME.fullmatch(entry["filename"]):
            fail(f"paquete {entry['name']}: filename no seguro")
        if entry["source_url"] != "https://archive.archlinux.org/packages/" + entry["archive_path"]:
            fail(f"paquete {entry['name']}: source_url/archive_path incoherentes")
        if entry["signature_archive_path"] != entry["archive_path"] + ".sig":
            fail(f"paquete {entry['name']}: signature_archive_path incoherente")
        if entry["signature_source_url"] != entry["source_url"] + ".sig":
            fail(f"paquete {entry['name']}: signature_source_url incoherente")
        expected_hashes[entry["archive_path"]] = entry["sha256"]
        expected_hashes[entry["signature_archive_path"]] = entry["signature_sha256"]
    parsed_hashes: dict[str, str] = {}
    previous_path = None
    for line in sha_lines:
        match = re.fullmatch(r"([0-9a-f]{64})  (\S+)", line)
        if not match:
            fail(f"packages.sha256: línea con formato inválido: {line[:80]}")
        digest, rel = match.groups()
        if rel in parsed_hashes:
            fail(f"packages.sha256: ruta duplicada: {rel}")
        if previous_path is not None and rel < previous_path:
            fail("packages.sha256: no está ordenado por ruta")
        previous_path = rel
        parsed_hashes[rel] = digest
    if parsed_hashes != expected_hashes:
        fail("packages.sha256 no coincide con lock.packages (rutas/hashes)")
    by_name = {entry["name"]: entry for entry in packages}
    required_packages = {
        "python", "pacman", "devtools", "base-devel", "dbus", "namcap",
        "btrfs-progs", "libarchive", "git", "gnupg", "archlinux-keyring",
    }
    missing_required = sorted(required_packages - set(by_name))
    if missing_required:
        fail(f"lock.packages: faltan paquetes requeridos: {missing_required}")
    toolchain = lock["toolchain"]
    expected_versions = {
        "python": toolchain["python"]["version"],
        "pacman": toolchain["pacman"]["version"],
        "devtools": toolchain["devtools"]["version"],
        "base-devel": toolchain["base_devel"]["version"],
        "dbus": toolchain["dbus"]["version"],
        "namcap": toolchain["namcap"]["version"],
        "btrfs-progs": toolchain["btrfs_progs"]["version"],
        "libarchive": toolchain["libarchive"]["version"],
        "git": toolchain["git"]["version"],
        "gnupg": toolchain["gnupg"]["version"],
        "archlinux-keyring": toolchain["archlinux_keyring"]["version"],
        "glibc": toolchain["glibc"]["version"],
    }
    for pkg_name, version in expected_versions.items():
        if by_name[pkg_name]["version"] != version:
            fail(f"toolchain {pkg_name}: versión no coincide con lock.packages")
    if toolchain["makepkg"]["version"] != toolchain["pacman"]["version"]:
        fail("toolchain.makepkg.version debe coincidir con pacman")
    excluded_names = {entry["name"] for entry in lock.get("excluded_packages", [])}
    if excluded_names != {"sudo"}:
        fail("excluded_packages debe declarar exactamente sudo")
    keyring = lock["keyring"]
    if keyring["version"] != by_name["archlinux-keyring"]["version"] or keyring["package_sha256"] != by_name["archlinux-keyring"]["sha256"]:
        fail("keyring no coincide con lock.packages[archlinux-keyring]")
    for label, field in (
        ("archlinux.gpg", "archlinux_gpg_sha256"),
        ("archlinux-trusted", "archlinux_trusted_sha256"),
        ("archlinux-revoked", "archlinux_revoked_sha256"),
    ):
        if keyring[field] not in containerfile_text:
            fail(f"Containerfile no verifica el hash fijado de keyring {label}")
    checks["packages_manifest"] = {"count": len(packages), "sha_lines": len(sha_lines)}

    # Optional local snapshot verification.
    if snapshot_dir is not None:
        snap = snapshot_dir.resolve()
        manifest_path = snap / "ARCH-SNAPSHOT.json"
        checksums_path = snap / "checksums.sha256"
        if not manifest_path.is_file() or not checksums_path.is_file():
            fail(f"snapshot-dir incompleto: {snap}")
        manifest_hash = sha256_file(manifest_path)
        checksums_hash = sha256_file(checksums_path)
        if manifest_hash != lock["snapshot"]["manifest_sha256"]:
            fail("snapshot ARCH-SNAPSHOT.json no coincide con lock.snapshot.manifest_sha256")
        if checksums_hash != lock["snapshot"]["checksums_sha256"]:
            fail("snapshot checksums.sha256 no coincide con lock.snapshot.checksums_sha256")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("arch_snapshot_id") != lock["snapshot"]["arch_snapshot_id"]:
            fail("snapshot arch_snapshot_id no coincide con lock")
        verified = 0
        for entry in packages:
            repo_dir = snap / "repos" / entry["repo"] / "os" / "x86_64"
            pkg = repo_dir / entry["filename"]
            sig = repo_dir / entry["signature_filename"]
            for path, expected, size in (
                (pkg, entry["sha256"], entry["size_bytes"]),
                (sig, entry["signature_sha256"], entry["signature_size_bytes"]),
            ):
                if not path.is_file() or path.is_symlink():
                    fail(f"snapshot-dir: falta archivo regular {path}")
                if path.stat().st_size != size or sha256_file(path) != expected:
                    fail(f"snapshot-dir: hash/tamaño no coincide para {path.name}")
            verified += 1
        checks["snapshot_dir_verified"] = {"path": str(snap), "packages": verified}

    return {"ok": True, "static": checks, "definition_sha256": defn["definition_sha256"]}


def build_probe_script(expected: dict, snapshot_mounted: bool) -> str:
    template = r'''
import grp, hashlib, json, os, pwd, shutil, stat, subprocess, sys

EXPECTED = json.loads(__import__("base64").b64decode("__EXPECTED_B64__").decode("utf-8"))
SNAPSHOT_MOUNTED = __SNAPSHOT_MOUNTED__
out = {}

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def run(cmd, timeout=30, stdin_data=None):
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, input=stdin_data, text=True)
        return {"rc": p.returncode, "stdout": p.stdout.strip(), "stderr": p.stderr.strip()}
    except FileNotFoundError as exc:
        return {"rc": 127, "stdout": "", "stderr": str(exc)}
    except subprocess.TimeoutExpired:
        return {"rc": 124, "stdout": "", "stderr": "timeout"}

out["env"] = {k: os.environ.get(k) for k in ("LC_ALL", "LANG", "TZ", "SOURCE_DATE_EPOCH", "HOME", "PATH")}
out["os_release"] = open("/etc/os-release", encoding="utf-8").read()
out["hashes"] = {
    "pacman_conf": sha256_file("/etc/pacman.conf"),
    "packages_sha256": sha256_file("/usr/share/zankouria/builder-image/packages.sha256"),
    "makepkg_conf": sha256_file("/etc/makepkg.conf") if os.path.isfile("/etc/makepkg.conf") else None,
}
pkgs = {}
p = subprocess.run(["pacman", "-Q"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
out["pacman_Q_rc"] = p.returncode
for line in p.stdout.splitlines():
    parts = line.split()
    if len(parts) == 2:
        pkgs[parts[0]] = parts[1]
out["installed_packages"] = pkgs

tools = {}
for name in EXPECTED["required_tools"]:
    tools[name] = shutil.which(name)
out["required_tools"] = tools

versions = {}
for key, cmd in {
    "python3": ["python3", "--version"],
    "pacman": ["pacman", "--version"],
    "makepkg": ["makepkg", "--version"],
    "pacman_key": ["pacman-key", "--version"],
    "gpg": ["gpg", "--version"],
    "bsdtar": ["bsdtar", "--version"],
    "namcap": ["namcap", "--version"],
    "btrfs": ["btrfs", "--version"],
    "git": ["git", "--version"],
    "mkarchroot": ["mkarchroot", "--version"],
    "arch_nspawn": ["arch-nspawn", "--version"],
    "fakeroot": ["fakeroot", "--version"],
    "gcc": ["gcc", "--version"],
    "make": ["make", "--version"],
    "pkgconf": ["pkgconf", "--version"],
}.items():
    res = run(cmd, timeout=15)
    versions[key] = {"rc": res["rc"], "first_line": (res["stdout"] or res["stderr"]).splitlines()[0] if (res["stdout"] or res["stderr"]) else ""}
out["versions"] = versions
out["locale"] = run(["locale"], timeout=15)

# Builder user and shadow.
try:
    pw = pwd.getpwnam("builder")
    out["builder_user"] = {"exists": True, "uid": pw.pw_uid, "gid": pw.pw_gid, "home": pw.pw_dir, "shell": pw.pw_shell}
except KeyError:
    out["builder_user"] = {"exists": False}
shadow_entry = None
for line in open("/etc/shadow", encoding="utf-8"):
    if line.startswith("builder:"):
        shadow_entry = line.rstrip("\n").split(":")
        break
out["builder_shadow"] = {"present": shadow_entry is not None, "password_field": shadow_entry[1] if shadow_entry else None, "lastchg": shadow_entry[2] if shadow_entry else None}
out["root_shadow_password_field"] = next((line.split(":")[1] for line in open("/etc/shadow", encoding="utf-8") if line.startswith("root:")), None)
sudoers_text = ""
for path in ("/etc/sudoers",):
    if os.path.isfile(path):
        sudoers_text += open(path, encoding="utf-8", errors="replace").read()
sudoers_d = []
if os.path.isdir("/etc/sudoers.d"):
    for name in sorted(os.listdir("/etc/sudoers.d")):
        sudoers_d.append(name)
        p = os.path.join("/etc/sudoers.d", name)
        if os.path.isfile(p):
            sudoers_text += open(p, encoding="utf-8", errors="replace").read()
out["sudoers"] = {
    "builder_mentioned": "builder" in sudoers_text,
    "sudoers_d": sudoers_d,
    "sudo_binary": shutil.which("sudo"),
    "su_binary": shutil.which("su"),
    "pkexec_binary": shutil.which("pkexec"),
    "doas_binary": shutil.which("doas"),
    "run0_binary": shutil.which("run0"),
    "systemd_run_binary": shutil.which("systemd-run"),
}

# Escalation attempts from builder.
esc = {}
esc["sudo"] = run(["runuser", "-u", "builder", "--", "sudo", "-n", "-u", "root", "true"], timeout=5)
esc["su"] = run(["runuser", "-u", "builder", "--", "su", "-c", "id -u"], timeout=5, stdin_data="")
esc["pkexec"] = run(["runuser", "-u", "builder", "--", "pkexec", "true"], timeout=5)
esc["doas"] = run(["runuser", "-u", "builder", "--", "doas", "true"], timeout=5)
esc["run0"] = run(["runuser", "-u", "builder", "--", "timeout", "3", "run0", "true"], timeout=5)
esc["systemd_run"] = run(["runuser", "-u", "builder", "--", "timeout", "3", "systemd-run", "--wait", "true"], timeout=5)
out["escalation_attempts"] = esc

# Directories and permissions.
dirs = {}
for path in ("/out", "/inputs", "/build", "/home/builder"):
    if os.path.isdir(path):
        st = os.stat(path)
        dirs[path] = {"exists": True, "mode": oct(stat.S_IMODE(st.st_mode)), "uid": st.st_uid, "gid": st.st_gid}
    else:
        dirs[path] = {"exists": False}
out["directories"] = dirs
writes = {}
for path in ("/out", "/inputs", "/build", "/home/builder"):
    res = run(["runuser", "-u", "builder", "--", "test", "-w", path], timeout=5)
    writes[path] = res["rc"] == 0
out["builder_writable_dirs"] = writes

# Private key material scan.
private_dirs = []
for path in ("/root/.gnupg", "/root/.ssh", "/home/builder/.gnupg", "/home/builder/.ssh", "/etc/pacman.d/gnupg/private-keys-v1.d"):
    if os.path.isdir(path):
        private_dirs.append({"path": path, "entries": sorted(os.listdir(path))})
markers = []
# Split literals so repository private-key scanners do not flag this detector source.
needles = tuple(b"BEGIN " + label + b" PRIVATE KEY" for label in (b"PGP", b"OPENSSH", b"RSA", b"EC"))
for root in ("/etc", "/root", "/home", "/usr/local", "/var/lib/pacman"):
    if not os.path.isdir(root):
        continue
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in filenames:
            p = os.path.join(dirpath, name)
            try:
                if os.path.islink(p) or os.path.getsize(p) > 2_000_000:
                    continue
                data = open(p, "rb").read()
            except OSError:
                continue
            if any(needle in data for needle in needles):
                markers.append(p)
out["private_key_scan"] = {"private_dirs": private_dirs, "markers": markers}

# Snapshot mount read-only and readable.
if SNAPSHOT_MOUNTED and os.path.isdir("/arch-snapshot"):
    snap_info = {"mounted": True}
    try:
        if os.path.isfile("/arch-snapshot/ARCH-SNAPSHOT.json"):
            snap_info["manifest_sha256"] = sha256_file("/arch-snapshot/ARCH-SNAPSHOT.json")
        if os.path.isfile("/arch-snapshot/checksums.sha256"):
            snap_info["checksums_sha256"] = sha256_file("/arch-snapshot/checksums.sha256")
        sample = EXPECTED["snapshot_sample"]
        sample_path = os.path.join("/arch-snapshot", "repos", sample["repo"], "os", "x86_64", sample["filename"])
        snap_info["sample_package_sha256"] = sha256_file(sample_path) if os.path.isfile(sample_path) else None
    except OSError as exc:
        snap_info["read_error"] = str(exc)
    try:
        with open("/arch-snapshot/.zankouria-write-probe", "w") as f:
            f.write("no")
        snap_info["root_write_blocked"] = False
    except OSError:
        snap_info["root_write_blocked"] = True
    res = run(["runuser", "-u", "builder", "--", "sh", "-c", "sha256sum /arch-snapshot/ARCH-SNAPSHOT.json >/dev/null"], timeout=15)
    snap_info["builder_read_rc"] = res["rc"]
    res = run(["runuser", "-u", "builder", "--", "sh", "-c", "echo no > /arch-snapshot/.zankouria-builder-write"], timeout=5)
    snap_info["builder_write_rc"] = res["rc"]
    out["snapshot_mount"] = snap_info
else:
    out["snapshot_mount"] = {"mounted": False}

# Inputs mount read-only and readable.
inputs_info = {"mounted": os.path.isdir("/inputs")}
if os.path.isdir("/inputs"):
    probe = "/inputs/probe-input.txt"
    try:
        inputs_info["content"] = open(probe, encoding="utf-8").read()
    except OSError as exc:
        inputs_info["content"] = None
        inputs_info["read_error"] = str(exc)
    try:
        with open("/inputs/.zankouria-write-probe", "w") as f:
            f.write("no")
        inputs_info["root_write_blocked"] = False
    except OSError:
        inputs_info["root_write_blocked"] = True
    res = run(["runuser", "-u", "builder", "--", "cat", probe], timeout=5)
    inputs_info["builder_read_rc"] = res["rc"]
    inputs_info["builder_read_stdout"] = res["stdout"]
    res = run(["runuser", "-u", "builder", "--", "sh", "-c", "echo no > /inputs/.zankouria-builder-write"], timeout=5)
    inputs_info["builder_write_rc"] = res["rc"]
out["inputs_mount"] = inputs_info

print(json.dumps(out, sort_keys=True))
'''
    import base64

    encoded = base64.b64encode(json.dumps(expected, sort_keys=True).encode("utf-8")).decode("ascii")
    return (
        template.replace("__EXPECTED_B64__", encoded)
        .replace("__SNAPSHOT_MOUNTED__", "True" if snapshot_mounted else "False")
    )


def verify_runtime(
    lock: dict,
    image: str,
    snapshot_dir: Path | None,
    expected_definition: str,
) -> dict:
    if shutil.which("docker") is None:
        fail("docker no está instalado")
    inspect_res = subprocess.run(
        ["docker", "image", "inspect", image],
        capture_output=True,
        text=True,
    )
    if inspect_res.returncode != 0:
        fail(f"docker image inspect falló para {image}: {inspect_res.stderr.strip()}")
    try:
        inspect = json.loads(inspect_res.stdout)[0]
    except Exception as exc:
        fail(f"docker image inspect JSON inválido: {exc}")
    config = inspect.get("Config", {})
    labels = config.get("Labels", {}) or {}
    expected_labels = {
        "org.zankouria.builder-image.name": lock["image"]["name"],
        "org.zankouria.builder-image.version": lock["image"]["version"],
        "org.zankouria.builder-image.experimental": "true",
        "org.zankouria.builder-image.release-ready": "false",
        "org.zankouria.builder-image.base-digest": lock["base_image"]["digest"],
        "org.zankouria.builder-image.snapshot-id": lock["snapshot"]["arch_snapshot_id"],
        "org.zankouria.builder-image.definition-sha256": expected_definition,
    }
    for key, value in expected_labels.items():
        if labels.get(key) != value:
            fail(f"label {key}: {labels.get(key)!r} != {value!r}")
    if inspect.get("Architecture") != "amd64" or inspect.get("Os") != "linux":
        fail(f"plataforma inesperada: {inspect.get('Architecture')}/{inspect.get('Os')}")
    if config.get("User", "") not in ("", "root"):
        fail(f"Config.User inesperado: {config.get('User')!r} (el builder funcional exige root por defecto)")
    env_map = {}
    for item in config.get("Env", []) or []:
        if "=" in item:
            key, value = item.split("=", 1)
            env_map[key] = value
    expected_env = {
        "LC_ALL": lock["environment"]["LC_ALL"],
        "LANG": lock["environment"]["LANG"],
        "TZ": lock["environment"]["TZ"],
        "SOURCE_DATE_EPOCH": str(lock["environment"]["SOURCE_DATE_EPOCH"]),
        "HOME": lock["environment"]["HOME"],
    }
    for key, value in expected_env.items():
        if env_map.get(key) != value:
            fail(f"image Config.Env[{key}]: {env_map.get(key)!r} != {value!r}")

    meta = {
        "tag": image,
        "image_id": inspect.get("Id"),
        "repo_digests": inspect.get("RepoDigests", []),
        "repo_tags": inspect.get("RepoTags", []),
        "created": inspect.get("Created"),
        "size_bytes": inspect.get("Size"),
        "architecture": inspect.get("Architecture"),
        "os": inspect.get("Os"),
        "config_user": config.get("User", ""),
        "layers": inspect.get("RootFS", {}).get("Layers", []),
        "labels": labels,
        "env": env_map,
    }

    sample_pkg = next(entry for entry in lock["packages"] if entry["name"] == "which")
    expected = {
        "required_tools": lock["required_tools"],
        "packages": {entry["name"]: entry["version"] for entry in lock["packages"]},
        "toolchain": lock["toolchain"],
        "builder_user": lock["builder_user"],
        "environment": lock["environment"],
        "hashes": {
            "pacman_conf": lock["pacman_conf"]["sha256"],
            "packages_sha256": lock["packages_sha256"]["sha256"],
            "makepkg_conf": lock["toolchain"]["makepkg_conf_sha256"],
        },
        "snapshot": lock["snapshot"],
        "snapshot_sample": {
            "repo": sample_pkg["repo"],
            "filename": sample_pkg["filename"],
            "sha256": sample_pkg["sha256"],
        },
        "directories": lock["directories"],
        "input_probe_content": "zankouria-builder-input-probe\n",
    }
    probe_script = build_probe_script(expected, snapshot_dir is not None)

    tmp_inputs = tempfile.TemporaryDirectory(prefix="agent04-inputs-", dir="/tmp/opencode" if Path("/tmp/opencode").is_dir() else None)
    try:
        os.chmod(tmp_inputs.name, 0o755)
        probe_file = Path(tmp_inputs.name) / "probe-input.txt"
        probe_file.write_text("zankouria-builder-input-probe\n", encoding="utf-8")
        os.chmod(probe_file, 0o644)
        cmd = [
            "docker", "run", "--rm", "--network", "none", "-i",
            "-v", f"{tmp_inputs.name}:/inputs:ro",
        ]
        if snapshot_dir is not None:
            cmd += ["-v", f"{snapshot_dir.resolve()}:/arch-snapshot:ro"]
        cmd += [image, "python3", "-"]
        probe = subprocess.run(cmd, input=probe_script, capture_output=True, text=True, timeout=300)
        if probe.returncode != 0:
            fail(f"probe runtime falló rc={probe.returncode}: {probe.stderr[-2000:]}")
        try:
            data = json.loads(probe.stdout)
        except Exception as exc:
            fail(f"probe runtime JSON inválido: {exc}: {probe.stdout[-1000:]}")
    finally:
        tmp_inputs.cleanup()

    # Directory ownership/mode without bind mounts (the probe mounts /inputs ro).
    dirs_script = (
        "import json, os, stat\n"
        "out = {}\n"
        "for p in ['/out','/inputs','/build','/home/builder']:\n"
        "    if os.path.isdir(p):\n"
        "        s = os.stat(p)\n"
        "        out[p] = {'exists': True, 'mode': oct(stat.S_IMODE(s.st_mode)), 'uid': s.st_uid, 'gid': s.st_gid}\n"
        "    else:\n"
        "        out[p] = {'exists': False}\n"
        "print(json.dumps(out))\n"
    )
    dirs_probe = subprocess.run(
        ["docker", "run", "--rm", "--network", "none", image, "python3", "-c", dirs_script],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if dirs_probe.returncode != 0:
        fail(f"probe de directorios falló: {dirs_probe.stderr[-1000:]}")
    data["directories"] = json.loads(dirs_probe.stdout)

    checks: dict[str, object] = {}

    # Environment and locale.
    env_ok = all(data["env"].get(k) == str(v) for k, v in expected_env.items())
    if not env_ok:
        fail(f"env runtime no coincide: {data['env']}")
    if data["locale"]["rc"] != 0:
        fail(f"locale falló: {data['locale']}")
    checks["environment"] = data["env"]
    checks["locale_stdout"] = data["locale"]["stdout"]

    # Exact package versions for every locked package.
    installed = data["installed_packages"]
    mismatched = []
    for name, version in expected["packages"].items():
        if installed.get(name) != version:
            mismatched.append(f"{name}: {installed.get(name)} != {version}")
    if mismatched:
        fail("versiones instaladas no coinciden: " + "; ".join(mismatched[:20]))
    if "sudo" in installed:
        fail("sudo no debe estar instalado en la imagen")
    if data["pacman_Q_rc"] != 0:
        fail("pacman -Q falló en la imagen")
    checks["locked_packages_installed_exact"] = len(expected["packages"])
    checks["sudo_absent"] = True

    # Tool presence and key version outputs.
    missing_tools = [name for name, path in data["required_tools"].items() if not path]
    if missing_tools:
        fail(f"herramientas requeridas ausentes: {missing_tools}")
    checks["required_tools_present"] = sorted(data["required_tools"])
    versions = data["versions"]
    py_expected = f"Python {lock['toolchain']['python']['binary_version']}"
    if versions["python3"]["first_line"] != py_expected:
        fail(f"python3 --version: {versions['python3']} != {py_expected!r}")
    if versions["makepkg"]["first_line"] != lock["toolchain"]["makepkg"]["version_line"]:
        fail(f"makepkg --version: {versions['makepkg']} != {lock['toolchain']['makepkg']['version_line']!r}")
    gpg_binary = lock["toolchain"]["gnupg"]["version"].rsplit("-", 1)[0]
    if gpg_binary not in versions["gpg"]["first_line"]:
        fail(f"gpg --version no contiene {gpg_binary}: {versions['gpg']}")
    bsdtar_binary = lock["toolchain"]["libarchive"]["version"].rsplit("-", 1)[0]
    if bsdtar_binary not in versions["bsdtar"]["first_line"]:
        fail(f"bsdtar --version no contiene {bsdtar_binary}: {versions['bsdtar']}")
    if installed.get("pacman") != lock["toolchain"]["pacman"]["version"]:
        fail("pacman version mismatch")
    checks["versions"] = {
        "python3": versions["python3"]["first_line"],
        "pacman_package": installed.get("pacman"),
        "makepkg": versions["makepkg"]["first_line"],
        "devtools_package": installed.get("devtools"),
        "base_devel_package": installed.get("base-devel"),
        "gpg": versions["gpg"]["first_line"],
        "bsdtar": versions["bsdtar"]["first_line"],
        "namcap": versions["namcap"]["first_line"],
        "git": versions["git"]["first_line"],
        "mkarchroot": versions["mkarchroot"]["first_line"],
        "arch_nspawn": versions["arch_nspawn"]["first_line"],
        "btrfs": versions["btrfs"]["first_line"],
        "fakeroot": versions["fakeroot"]["first_line"],
        "gcc": versions["gcc"]["first_line"],
        "make": versions["make"]["first_line"],
        "pkgconf": versions["pkgconf"]["first_line"],
    }

    # Hashes inside image.
    for key, expected_hash in expected["hashes"].items():
        actual = data["hashes"].get(key)
        if actual != expected_hash:
            fail(f"hash en imagen {key}: {actual} != {expected_hash}")
    checks["in_image_hashes"] = data["hashes"]

    # Builder user and privileges.
    bu = data["builder_user"]
    if not bu.get("exists"):
        fail("usuario builder ausente")
    for field, lock_field in (("uid", "uid"), ("gid", "gid"), ("home", "home"), ("shell", "shell")):
        if bu.get(field) != lock["builder_user"][lock_field]:
            fail(f"builder {field}: {bu.get(field)} != {lock['builder_user'][lock_field]}")
    if bu["uid"] == 0 or bu["gid"] == 0:
        fail("builder no puede ser root")
    shadow = data["builder_shadow"]
    if not shadow["present"] or not str(shadow["password_field"]).startswith("!"):
        fail(f"password de builder no bloqueado: {shadow}")
    if shadow["lastchg"] != str(lock["builder_user"]["shadow_lastchg_day"]):
        fail(f"builder shadow lastchg: {shadow['lastchg']} != {lock['builder_user']['shadow_lastchg_day']}")
    if str(data["root_shadow_password_field"]) not in ("*", "!", "!!"):
        fail(f"root shadow password no bloqueado: {data['root_shadow_password_field']!r}")
    sudoers = data["sudoers"]
    if sudoers["builder_mentioned"]:
        fail("builder aparece en sudoers")
    if sudoers["sudo_binary"] is not None:
        fail(f"sudo no debe existir en la imagen: {sudoers['sudo_binary']}")
    if sudoers["pkexec_binary"] is not None or sudoers["doas_binary"] is not None:
        fail(f"elevación no esperada presente: {sudoers}")
    attempts = data["escalation_attempts"]
    for name, res in attempts.items():
        if res["rc"] == 0:
            fail(f"intento de elevación como builder tuvo éxito: {name}: {res}")
    checks["builder_user"] = {
        "user": bu,
        "shadow_password_locked": True,
        "shadow_lastchg": shadow["lastchg"],
        "root_password_field": data["root_shadow_password_field"],
        "sudoers_builder_mentioned": sudoers["builder_mentioned"],
        "sudo_binary": sudoers["sudo_binary"],
        "su_binary": sudoers["su_binary"],
        "pkexec_binary": sudoers["pkexec_binary"],
        "doas_binary": sudoers["doas_binary"],
        "run0_binary": sudoers["run0_binary"],
        "systemd_run_binary": sudoers["systemd_run_binary"],
        "escalation_attempts": {k: {"rc": v["rc"], "first_error": (v["stderr"] or v["stdout"]).splitlines()[0] if (v["stderr"] or v["stdout"]) else ""} for k, v in attempts.items()},
    }

    # Directories and builder writable boundaries.
    dirs = data["directories"]
    for path in ("/out", "/inputs", "/build", "/home/builder"):
        if not dirs.get(path, {}).get("exists"):
            fail(f"directorio requerido ausente en imagen: {path}")
    for root_path in ("/out", "/inputs"):
        if dirs[root_path]["uid"] != 0 or dirs[root_path]["gid"] != 0 or dirs[root_path]["mode"] != "0o755":
            fail(f"{root_path} ownership/mode inesperado: {dirs[root_path]}")
    if dirs["/build"]["uid"] != lock["builder_user"]["uid"] or dirs["/build"]["gid"] != lock["builder_user"]["gid"] or dirs["/build"]["mode"] != "0o755":
        fail(f"/build ownership/mode inesperado: {dirs['/build']}")
    if dirs["/home/builder"]["uid"] != lock["builder_user"]["uid"] or dirs["/home/builder"]["gid"] != lock["builder_user"]["gid"] or dirs["/home/builder"]["mode"] != "0o700":
        fail(f"/home/builder ownership/mode inesperado: {dirs['/home/builder']}")
    writable = data["builder_writable_dirs"]
    if writable["/out"] or writable["/inputs"]:
        fail(f"builder no debe poder escribir /out ni /inputs: {writable}")
    if not writable["/home/builder"]:
        fail("builder debe poder escribir su home")
    checks["directories"] = dirs
    checks["builder_writable_dirs"] = writable

    # No private key material.
    pks = data["private_key_scan"]
    if pks["markers"]:
        fail(f"marcadores de clave privada en imagen: {pks['markers']}")
    for entry in pks["private_dirs"]:
        if entry["entries"]:
            fail(f"directorio de claves privadas no vacío: {entry}")
    checks["private_keys"] = pks

    # Snapshot and inputs mounts.
    snap = data["snapshot_mount"]
    if snapshot_dir is not None:
        if not snap.get("mounted"):
            fail("snapshot no montado en runtime probe")
        if snap.get("manifest_sha256") != lock["snapshot"]["manifest_sha256"]:
            fail(f"snapshot manifest hash runtime: {snap}")
        if snap.get("checksums_sha256") != lock["snapshot"]["checksums_sha256"]:
            fail(f"snapshot checksums hash runtime: {snap}")
        if snap.get("sample_package_sha256") != expected["snapshot_sample"]["sha256"]:
            fail(f"snapshot sample package hash runtime: {snap}")
        if not snap.get("root_write_blocked") or snap.get("builder_read_rc") != 0 or snap.get("builder_write_rc") == 0:
            fail(f"snapshot mount RO/read checks fallaron: {snap}")
    inputs = data["inputs_mount"]
    if not inputs.get("mounted"):
        fail("inputs no montado en runtime probe")
    if inputs.get("content") != expected["input_probe_content"]:
        fail(f"/inputs probe content inesperado: {inputs}")
    if not inputs.get("root_write_blocked") or inputs.get("builder_read_rc") != 0 or inputs.get("builder_read_stdout") != expected["input_probe_content"].strip() or inputs.get("builder_write_rc") == 0:
        fail(f"inputs mount RO/read checks fallaron: {inputs}")
    checks["snapshot_mount"] = snap
    checks["inputs_mount"] = inputs

    return {"ok": True, "image": meta, "runtime": checks}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot-dir", help="snapshot-extended directory to verify against lock")
    parser.add_argument("--image", help="built Docker image tag to verify at runtime")
    parser.add_argument("--report", help="write JSON report to this path")
    args = parser.parse_args(argv)

    try:
        lock = load_lock()
        snapshot_dir = Path(args.snapshot_dir) if args.snapshot_dir else None
        report = {"schema_version": "1.0", "kind": "zankouria.builder-image.verification"}
        static = verify_static(lock, snapshot_dir)
        report.update(static)
        if args.image:
            runtime = verify_runtime(lock, args.image, snapshot_dir, static["definition_sha256"])
            report["runtime_verification"] = runtime
        if args.report:
            Path(args.report).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        summary = {
            "ok": True,
            "definition_sha256": static["definition_sha256"],
            "image": args.image,
            "report": args.report,
        }
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    except VerifyError as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
