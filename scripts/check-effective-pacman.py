#!/usr/bin/env python3
"""Valida la configuración efectiva de pacman-conf dentro del chroot.

Acepta la salida resuelta de `pacman-conf` y, opcionalmente, el pacman.conf
fuente para comprobar que la configuración efectiva no sustituyó rutas,
repositorios o políticas por valores por defecto o externos.
"""

from __future__ import annotations

import argparse
import posixpath
import re
import sys
from pathlib import Path

HEX_PLACEHOLDER_RE = re.compile(r"<[^<>]*>|@[A-Za-z0-9_./:+-]*[A-Za-z0-9_]@")
PENDING_RE = re.compile(r"\bPENDIENTE\b", re.IGNORECASE)
HOST_PATH_PREFIXES = ("/home/", "/mnt/", "/media/", "/root/", "/Users/")
RO_PREFIXES = ("/arch-snapshot", "/sources", "/out", "/keys")
UPSTREAM_SIGLEVEL = {
    "PackageRequired",
    "PackageTrustedOnly",
    "DatabaseOptional",
    "DatabaseTrustedOnly",
}
STRICT_SIGLEVEL = {
    "PackageRequired",
    "PackageTrustedOnly",
    "DatabaseRequired",
    "DatabaseTrustedOnly",
}
FILE_SIGLEVEL = {"PackageRequired", "PackageTrustedOnly"}
FORBIDDEN_TOKENS = {
    "packageoptional",
    "packagenever",
    "packagetrustall",
    "optional",
    "never",
    "trustall",
    "trustedall",
    "databaseneutral",
    "databasenever",
    "databasetrustall",
}
ALLOWED_SNAPSHOT_REPOS = {"core", "extra", "zankouria"}
ALLOWED_ROLLING_REPOS = {"core", "extra", "multilib"}


def fail(message: str) -> None:
    print(f"STOP: {message}", file=sys.stderr)
    raise SystemExit(1)


def has_placeholder(value: str) -> bool:
    return bool(HEX_PLACEHOLDER_RE.search(value) or PENDING_RE.search(value))


def parse_pacman_conf_output(text: str, label: str) -> dict:
    sections: dict[str, dict] = {}
    order = []
    current = None
    for lineno, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            name = line[1:-1].strip()
            if not name:
                fail(f"{label}:{lineno}: sección vacía")
            if name in sections:
                fail(f"{label}:{lineno}: sección duplicada [{name}]")
            sections[name] = {"values": {}, "flags": []}
            order.append(name)
            current = name
            continue
        if current is None:
            fail(f"{label}:{lineno}: directiva fuera de sección")
        if "=" in line:
            key, value = line.split("=", 1)
            key = key.strip().lower()
            value = value.strip()
            if not key or not value:
                fail(f"{label}:{lineno}: directiva incompleta: {line}")
            sections[current]["values"].setdefault(key, []).append(value)
        else:
            if current != "options":
                fail(f"{label}:{lineno}: flag fuera de [options]: {line}")
            sections[current]["flags"].append(line)
    return {"sections": sections, "order": order}


def parse_source_conf(path: Path) -> dict:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        fail(f"pacman.conf fuente ilegible: {exc}")
    if raw.startswith(b"\xef\xbb\xbf"):
        fail("pacman.conf fuente: BOM no permitido")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        fail(f"pacman.conf fuente: UTF-8 inválido: {exc}")
    sections: dict[str, dict[str, list[str]]] = {}
    current = None
    for lineno, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        code = re.split(r"\s+#", line, maxsplit=1)[0].strip()
        if not code:
            continue
        if code.startswith("[") and code.endswith("]"):
            name = code[1:-1].strip()
            if not name or name in sections:
                fail(f"pacman.conf fuente:{lineno}: sección vacía/duplicada")
            sections[name] = {}
            current = name
            continue
        if current is None:
            fail(f"pacman.conf fuente:{lineno}: directiva fuera de sección")
        if "=" in code:
            key, value = code.split("=", 1)
            key = key.strip().lower()
            value = value.strip()
            if key and value:
                sections[current].setdefault(key, []).append(value)
    return sections


def scalar(values: list[str], key: str, label: str) -> str:
    if len(values) != 1:
        fail(f"{label}: se esperaba exactamente un valor para {key}")
    value = values[0].strip()
    if not value or any(ch.isspace() for ch in value) or any(ord(ch) < 32 for ch in value):
        fail(f"{label}: valor inválido para {key}: {value!r}")
    return value.rstrip("/") or "/"


def sig_tokens(values: list[str], label: str) -> set[str]:
    tokens = set()
    for value in values:
        for token in value.split():
            tokens.add(token)
    if not tokens:
        fail(f"{label}: SigLevel vacío")
    lowered = {token.lower() for token in tokens}
    bad = sorted(lowered & FORBIDDEN_TOKENS)
    if bad:
        fail(f"{label}: SigLevel debilitado/forzado: {', '.join(bad)}")
    if "required" in lowered or "optional" in lowered or "never" in lowered:
        fail(f"{label}: SigLevel sin expandir/se esperaba salida resuelta de pacman-conf")
    return tokens


def validate_isolated_path(label: str, value: str, allow_snapshot_repo: bool = False) -> None:
    if has_placeholder(value):
        fail(f"{label}: marcador sin renderizar: {value!r}")
    if not value.startswith("/") or value == "/":
        fail(f"{label}: ruta absoluta no válida: {value!r}")
    if ".." in value.split("/"):
        fail(f"{label}: ruta con '..': {value!r}")
    if posixpath.normpath(value) != value:
        fail(f"{label}: ruta no normalizada: {value!r}")
    if any(value == p.rstrip("/") or value.startswith(p) for p in HOST_PATH_PREFIXES):
        fail(f"{label}: ruta de host no aislada: {value!r}")
    if not allow_snapshot_repo and any(
        value == p or value.startswith(p + "/") for p in RO_PREFIXES
    ):
        fail(f"{label}: ruta bajo montaje de solo lectura: {value!r}")


def validate_effective(parsed: dict, mode: str, source: dict | None) -> None:
    sections = parsed["sections"]
    if "options" not in sections:
        fail("pacman-conf efectivo: falta sección [options]")
    opts = sections["options"]["values"]

    required_scalars = ["architecture", "gpgdir", "dbpath", "logfile", "hookdir"]
    for key in required_scalars:
        if key not in opts:
            fail(f"pacman-conf efectivo: falta {key} en [options]")
    if "siglevel" not in opts or "localfilesiglevel" not in opts or "remotefilesiglevel" not in opts:
        fail("pacman-conf efectivo: faltan SigLevel/LocalFileSigLevel/RemoteFileSigLevel")
    if "rootdir" in opts:
        rootdir = scalar(opts["rootdir"], "RootDir", "options")
        if rootdir != "/":
            fail(f"pacman-conf efectivo: RootDir debe ser / (recibido: {rootdir})")

    architecture = scalar(opts["architecture"], "Architecture", "options")
    if architecture != "x86_64":
        fail(f"pacman-conf efectivo: Architecture debe ser x86_64 (recibido: {architecture})")

    options_sig = sig_tokens(opts["siglevel"], "options SigLevel")
    if options_sig not in (UPSTREAM_SIGLEVEL, STRICT_SIGLEVEL):
        fail(
            "pacman-conf efectivo: SigLevel de [options] debe ser "
            f"Required DatabaseOptional/Required DatabaseRequired resuelto: {sorted(options_sig)}"
        )
    local_sig = sig_tokens(opts["localfilesiglevel"], "LocalFileSigLevel")
    remote_sig = sig_tokens(opts["remotefilesiglevel"], "RemoteFileSigLevel")
    if local_sig != FILE_SIGLEVEL:
        fail(f"pacman-conf efectivo: LocalFileSigLevel efectivo inválido: {sorted(local_sig)}")
    if remote_sig != FILE_SIGLEVEL:
        fail(f"pacman-conf efectivo: RemoteFileSigLevel efectivo inválido: {sorted(remote_sig)}")

    gpgdir = scalar(opts["gpgdir"], "GPGDir", "options")
    dbpath = scalar(opts["dbpath"], "DBPath", "options")
    logfile = scalar(opts["logfile"], "LogFile", "options")
    hookdir = scalar(opts["hookdir"], "HookDir", "options")
    for key, value in (
        ("GPGDir", gpgdir),
        ("DBPath", dbpath),
        ("LogFile", logfile),
        ("HookDir", hookdir),
    ):
        validate_isolated_path(f"options {key}", value)

    if "cachedir" not in opts:
        fail("pacman-conf efectivo: falta CacheDir")
    cache_values: list[str] = []
    for raw in opts["cachedir"]:
        for token in raw.split():
            cache_values.append(token.rstrip("/") or "/")
    if not cache_values:
        fail("pacman-conf efectivo: CacheDir vacío")
    validate_isolated_path("options CacheDir", cache_values[0])
    if len(set(cache_values)) != len(cache_values):
        fail("pacman-conf efectivo: CacheDir contiene rutas duplicadas")

    repo_names = [name for name in parsed["order"] if name != "options"]
    allowed_repos = ALLOWED_SNAPSHOT_REPOS if mode.startswith("snapshot") else ALLOWED_ROLLING_REPOS
    unknown = sorted(set(repo_names) - allowed_repos)
    if unknown:
        fail(f"pacman-conf efectivo: repositorios no permitidos: {', '.join(unknown)}")
    for required in ("core", "extra"):
        if required not in repo_names:
            fail(f"pacman-conf efectivo: falta repositorio requerido [{required}]")

    if mode.startswith("snapshot"):
        for repo in repo_names:
            repo_values = sections[repo]["values"]
            if "siglevel" not in repo_values:
                fail(f"pacman-conf efectivo: [{repo}] sin SigLevel efectivo")
            tokens = sig_tokens(repo_values["siglevel"], f"repositorio [{repo}]")
            if repo in {"core", "extra"}:
                if tokens != UPSTREAM_SIGLEVEL:
                    fail(
                        f"pacman-conf efectivo: [{repo}] debe usar exactamente "
                        f"Required DatabaseOptional resuelto: {sorted(tokens)}"
                    )
            else:
                if tokens != STRICT_SIGLEVEL:
                    fail(
                        f"pacman-conf efectivo: [{repo}] debe usar exactamente "
                        f"Required DatabaseRequired resuelto: {sorted(tokens)}"
                    )
            servers = repo_values.get("server", [])
            if len(servers) != 1:
                fail(f"pacman-conf efectivo: [{repo}] debe tener exactamente un Server")
            expected_server = f"file:///arch-snapshot/repos/{repo}/os/x86_64"
            if servers[0].strip() != expected_server:
                fail(
                    f"pacman-conf efectivo: [{repo}] Server no autorizado: "
                    f"{servers[0]!r} (se espera {expected_server})"
                )
            if "include" in repo_values:
                fail(f"pacman-conf efectivo: [{repo}] contiene Include")
        allowed_extra_cache = {
            f"/arch-snapshot/repos/{repo}" for repo in repo_names
        }
        # devtools 1.5.3-1 (arch-nspawn) añade también el directorio padre
        # /arch-snapshot/repos (normalizado sin '/' final); se admite solo esa
        # forma exacta además de los repos snapshot derivados de Server.
        allowed_extra_cache.add("/arch-snapshot/repos")
        for extra in cache_values[1:]:
            if extra not in allowed_extra_cache:
                fail(
                    "pacman-conf efectivo: CacheDir adicional no permitido "
                    f"(solo repos snapshot esperados): {extra}"
                )
    else:
        for repo in repo_names:
            repo_values = sections[repo]["values"]
            if "siglevel" not in repo_values:
                fail(f"pacman-conf efectivo: [{repo}] sin SigLevel efectivo")
            tokens = sig_tokens(repo_values["siglevel"], f"repositorio [{repo}]")
            if tokens not in (UPSTREAM_SIGLEVEL, STRICT_SIGLEVEL):
                fail(
                    f"pacman-conf efectivo rolling: [{repo}] SigLevel no permitido: {sorted(tokens)}"
                )
            servers = repo_values.get("server", [])
            if not servers or not any(server.strip() for server in servers):
                fail(f"pacman-conf efectivo rolling: [{repo}] sin Server")
            if len(cache_values) != 1:
                fail("pacman-conf efectivo rolling: CacheDir adicional no permitido")

    if source is None:
        return
    source_repos = [name for name in source if name != "options"]
    if set(source_repos) != set(repo_names):
        fail(
            "pacman-conf efectivo: los repositorios difieren del pacman.conf fuente: "
            f"fuente={sorted(source_repos)} efectivo={sorted(repo_names)}"
        )
    source_opts = source.get("options", {})
    for key, effective_value in (
        ("architecture", architecture),
        ("gpgdir", gpgdir),
        ("dbpath", dbpath),
        ("logfile", logfile),
        ("hookdir", hookdir),
    ):
        raw_values = source_opts.get(key)
        if not raw_values or len(raw_values) != 1:
            fail(f"pacman.conf fuente: falta/duplica {key}")
        expected = raw_values[0].strip().rstrip("/") or "/"
        if expected != effective_value:
            fail(
                f"pacman-conf efectivo: {key} no coincide con la fuente "
                f"({effective_value!r} != {expected!r})"
            )
    raw_cache = source_opts.get("cachedir", [])
    source_cache = []
    for value in raw_cache:
        source_cache.extend(value.split())
    if len(source_cache) != 1:
        fail("pacman.conf fuente: CacheDir debe tener exactamente una ruta")
    if source_cache[0].rstrip("/") != cache_values[0]:
        fail(
            "pacman-conf efectivo: CacheDir principal no coincide con la fuente "
            f"({cache_values[0]!r} != {source_cache[0]!r})"
        )
    if source_repos:
        for repo in source_repos:
            if mode.startswith("snapshot") and "include" in source.get(repo, {}):
                fail(f"pacman.conf fuente: [{repo}] contiene Include")
            servers = source.get(repo, {}).get("server", [])
            if mode.startswith("snapshot") and len(servers) != 1:
                fail(f"pacman.conf fuente: [{repo}] Server único esperado")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        required=True,
        choices=["snapshot-experimental", "rolling-experimental"],
    )
    parser.add_argument("--input", required=True, help="salida de pacman-conf (o -)")
    parser.add_argument("--source-conf", help="pacman.conf fuente para comparar")
    args = parser.parse_args(argv)
    if args.input == "-":
        text = sys.stdin.read()
    else:
        try:
            text = Path(args.input).read_text(encoding="utf-8")
        except OSError as exc:
            fail(f"salida pacman-conf ilegible: {exc}")
    if text.startswith("\ufeff"):
        fail("salida pacman-conf: BOM no permitido")
    parsed = parse_pacman_conf_output(text, "pacman-conf efectivo")
    source = parse_source_conf(Path(args.source_conf)) if args.source_conf else None
    validate_effective(parsed, args.mode, source)
    print(
        f"OK pacman-conf efectivo: mode={args.mode} "
        f"repos={[n for n in parsed['order'] if n != 'options']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
