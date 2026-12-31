#!/usr/bin/env python3
"""Configuración post-install de Archinstall 4.5 para el sistema Zankouria instalado.

Se ejecuta dentro del chroot destino mediante `custom_commands` (o con `--root`
en tests). Sanea `/etc/pacman.conf` copiado del live, escribe la selección
pendiente de perfiles según el contrato v1.0 y deja avisos de repositorio/estado.
Todos los cambios del sistema se escriben atómicamente y solo tras validar toda
la configuración (fail-closed). No ejecuta pacman, systemctl, red ni perfiles.

Rutas que escribe/valida en el sistema destino:
- `/etc/pacman.conf` (saneado, sin la sección [zankouria] file:// del live)
- `/etc/pacman.d/mirrorlist` (deduplicación determinista de `Server` idénticos y validación de repos oficiales)
- `/etc/zankouria/profile-selection.json` (selección pendiente vacía v1.0)
- `/etc/zankouria/perfiles-pendientes.txt` (aviso legado informativo)
- `/etc/zankouria/repo-status.txt` (política de repositorio hasta ZK-030)
- `/etc/xdg/mimeapps.list`, `/etc/skel/.config/mimeapps.list`, `/home/*/.config/mimeapps.list`
  y `/etc/xdg/kdeglobals` (asociaciones por defecto HTTP/HTTPS/text/html con Firefox)

Los usuarios objetivo se resuelven desde `<root>/etc/passwd` (o `--user`), y
`.config`/archivos gestionados en cada home se crean o ajustan con su UID/GID y
modo seguros (`.config` 0755/0700 sin escritura de grupo/otros; archivos 0644)
para que KDE pueda escribir en el primer arranque. Sin usuario/passwd/UID
válidos o ante symlinks se falla cerrado antes de escribir estado.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

LIVE_SERVER = re.compile(r"file://" + r"/opt/" + r"zankouria/repo(?:/\$arch|/x86_64)?/?$")
HEADER = re.compile(r"^\s*\[([^\]]+)\]\s*$")
SERVER_RE = re.compile(r"^\s*Server\s*=\s*(.+?)\s*$", re.IGNORECASE)
SIGLEVEL_RE = re.compile(r"^\s*SigLevel\s*=\s*(.+?)\s*$", re.IGNORECASE)
INCLUDE_MIRRORLIST_RE = re.compile(r"^\s*Include\s*=\s*/etc/pacman\.d/mirrorlist\s*$")
MIRROR_SERVER_RE = re.compile(r"^\s*Server\s*=\s*https?://\S+", re.IGNORECASE)
ALLOWED_SIGLEVEL_TOKENS = {
    "Required",
    "Optional",
    "DatabaseOptional",
    "PackageOptional",
    "DatabaseRequired",
    "PackageRequired",
    "TrustedOnly",
}
ALLOWED_ACTIVE_SECTIONS = {"options", "core", "extra"}
LOCAL_PATH = "/" + "opt/" + "zankouria"
REQUIRED_INSTALLED_PACKAGES = ("zankouria-base", "zankouria-cli", "zankouria-profiles", "firefox")
FORBIDDEN_INSTALLED_PACKAGES = ("zankouria-keyring",)
DEV_KEY_RELATIVE = Path("usr/share/zankouria/keys/zankouria-dev.gpg")
FIREFOX_DESKTOP_RELATIVE = Path("usr/share/applications/firefox.desktop")
DEFAULT_BROWSER = "firefox.desktop"
DEFAULT_BROWSER_ENTRIES = (
    "text/html",
    "application/xhtml+xml",
    "x-scheme-handler/http",
    "x-scheme-handler/https",
)
MIMEAPPS_DEFAULT_TEXT = (
    "[Default Applications]\n"
    + "".join(f"{entry}={DEFAULT_BROWSER}\n" for entry in DEFAULT_BROWSER_ENTRIES)
)
KDEGLOBALS_BROWSER_TEXT = "[General]\nBrowserApplication=firefox.desktop\n"
PASSWD_RELATIVE = Path("etc/passwd")
USER_NAME_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
NOLOGIN_SHELLS = frozenset(
    {
        "/bin/false",
        "/usr/bin/false",
        "/bin/nologin",
        "/usr/bin/nologin",
        "/sbin/nologin",
        "/usr/sbin/nologin",
    }
)
USER_CONFIG_FILES = ("mimeapps.list", "kdeglobals", "plasmarc")
MAX_UID = 4294967294
NOTICE_LEGACY = (
    "Zankouria Linux: instalación base completada.\n"
    "Perfiles opcionales (Development, AI/ML, Data Engineering, Local LLM, Gaming, GPU) "
    "NO se instalan automáticamente.\n"
    "Estado canónico: /etc/zankouria/profile-selection.json (status empty, sin selección).\n"
    "Tras el primer arranque ejecuta: zankouria profile list\n"
    "Previsualiza: zankouria profile show <id>\n"
    "Planifica: zankouria profile plan <id>\n"
    "Instala con confirmación explícita: zankouria profile install <id>\n"
    "No se instalan modelos de IA ni componentes Mixed/Proprietary sin confirmación explícita.\n"
)
REPO_STATUS = (
    "Repositorio [zankouria] del live retirado del sistema instalado.\n"
    "No hay repositorio Zankouria de produccion configurado (ZK-030/ZK-031).\n"
    "Los paquetes Zankouria instalados permanecen; para anadir mas usa solo\n"
    "un repositorio firmado oficial cuando exista. No se usan claves dev.\n"
)


class ConfigError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _active_lines(lines: list[str]):
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        yield line


def sanitize_pacman_conf(text: str) -> tuple[str, bool]:
    """Quita la sección [zankouria] file:// del live y valida el pacman.conf base."""
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    block: list[str] = []
    section: str | None = None
    found_live = False

    def flush() -> None:
        nonlocal block, section, found_live
        if section is None:
            out.extend(block)
        elif section == "zankouria":
            servers = []
            for line in _active_lines(block[1:]):
                match = SERVER_RE.match(line)
                if match:
                    servers.append(match.group(1))
            if not servers or not all(LIVE_SERVER.match(server) for server in servers):
                raise ConfigError(
                    "ZANKOURIA_REMOTE_REPO",
                    f"[zankouria] no es el repo file:// del live (servidores: {servers!r}); no se modifica",
                )
            found_live = True
        else:
            out.extend(block)
        block = []

    for line in lines:
        match = HEADER.match(line.rstrip("\r\n"))
        if match:
            flush()
            section = match.group(1).strip()
            block = [line]
        elif section is None:
            block.append(line)
        else:
            block.append(line)
    flush()

    cleaned = "".join(out)
    if cleaned:
        cleaned = cleaned.rstrip("\n") + "\n"

    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in cleaned.splitlines():
        match = HEADER.match(line)
        if match:
            current = match.group(1).strip()
            sections.setdefault(current, [])
            continue
        if current is not None:
            sections[current].append(line)

    unexpected = sorted(set(sections) - ALLOWED_ACTIVE_SECTIONS)
    if unexpected:
        raise ConfigError(
            "UNEXPECTED_REPOSITORY",
            f"secciones activas no permitidas en la base: {unexpected}",
        )
    for required in ("options", "core", "extra"):
        if required not in sections:
            raise ConfigError("MISSING_OFFICIAL_REPOSITORY", f"falta la sección [{required}] en pacman.conf")

    for section_name, block_lines in sections.items():
        for line in _active_lines(block_lines):
            if SERVER_RE.match(line) and LOCAL_PATH in line:
                raise ConfigError(
                    "LOCAL_REPO_LEFTOVER",
                    f"queda un Server local de {LOCAL_PATH} en [{section_name}]",
                )
            sig = SIGLEVEL_RE.match(line)
            if sig:
                tokens = sig.group(1).split()
                if not tokens or any(token not in ALLOWED_SIGLEVEL_TOKENS for token in tokens):
                    raise ConfigError(
                        "SIGLEVEL_UNSAFE",
                        f"SigLevel no permitido en [{section_name}]: {sig.group(1)}",
                    )

    options_siglevels = [
        match.group(1)
        for line in _active_lines(sections["options"])
        if (match := SIGLEVEL_RE.match(line))
    ]
    if not any("Required" in value.split() for value in options_siglevels):
        raise ConfigError("SIGLEVEL_REQUIRED_MISSING", "[options] debe conservar SigLevel = Required ...")

    for repo in ("core", "extra"):
        active = list(_active_lines(sections[repo]))
        if not any(INCLUDE_MIRRORLIST_RE.match(line) for line in active):
            raise ConfigError(
                "OFFICIAL_REPO_WITHOUT_MIRRORLIST",
                f"[{repo}] debe incluir /etc/pacman.d/mirrorlist",
            )

    return cleaned, found_live


def deduplicate_mirrorlist_servers(text: str) -> tuple[str, int]:
    """Elimina líneas Server activas idénticas conservando orden y primera aparición."""
    seen: set[str] = set()
    out: list[str] = []
    removed = 0
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        suffix = line[len(body):]
        match = SERVER_RE.match(body)
        if match:
            server = match.group(1)
            if server in seen:
                removed += 1
                continue
            seen.add(server)
        out.append(body + suffix)
    return "".join(out), removed


def prepare_mirrorlist(root: Path) -> tuple[Path, str, int]:
    mirrorlist = root / "etc/pacman.d/mirrorlist"
    if mirrorlist.is_symlink():
        raise ConfigError("MIRRORLIST_SYMLINK", "el mirrorlist destino es un symlink; no se sanea")
    if not mirrorlist.is_file():
        raise ConfigError("MIRRORLIST_MISSING", "falta /etc/pacman.d/mirrorlist en el destino")
    try:
        original = mirrorlist.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ConfigError("MIRRORLIST_ENCODING", f"el mirrorlist destino no es UTF-8 válido: {exc}") from exc
    cleaned, removed = deduplicate_mirrorlist_servers(original)
    return mirrorlist, cleaned, removed


def validate_target_state(root: Path, mirrorlist_text: str | None = None) -> None:
    mirrorlist = root / "etc/pacman.d/mirrorlist"
    if mirrorlist.is_symlink():
        raise ConfigError("MIRRORLIST_SYMLINK", "el mirrorlist destino es un symlink; no se sanea")
    if not mirrorlist.is_file():
        raise ConfigError("MIRRORLIST_MISSING", "falta /etc/pacman.d/mirrorlist en el destino")
    if mirrorlist_text is None:
        try:
            mirrorlist_text = mirrorlist.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise ConfigError("MIRRORLIST_ENCODING", f"el mirrorlist destino no es UTF-8 válido: {exc}") from exc
    mirror_lines = mirrorlist_text.splitlines()
    servers = [match.group(0) for line in _active_lines(mirror_lines) if (match := MIRROR_SERVER_RE.match(line))]
    if not servers:
        raise ConfigError("MIRRORLIST_EMPTY", "el mirrorlist destino no tiene Server http(s) activos")
    for line in _active_lines(mirror_lines):
        if SERVER_RE.match(line) and "file://" in line:
            raise ConfigError("MIRRORLIST_LOCAL", "el mirrorlist destino no puede contener repos file://")

    if (root / DEV_KEY_RELATIVE).exists():
        raise ConfigError("DEV_KEY_PRESENT", "clave dev de Zankouria presente en el sistema destino")

    local_db = root / "var/lib/pacman/local"
    if not local_db.is_dir():
        raise ConfigError("PACMAN_LOCAL_DB_MISSING", "falta /var/lib/pacman/local en el destino")
    names = [entry.name for entry in local_db.iterdir()]
    for forbidden in FORBIDDEN_INSTALLED_PACKAGES:
        if any(name.startswith(forbidden + "-") for name in names):
            raise ConfigError("DEV_KEYRING_PACKAGE_PRESENT", f"paquete solo-dev instalado: {forbidden}")
    missing = [
        package
        for package in REQUIRED_INSTALLED_PACKAGES
        if not any(name.startswith(package + "-") for name in names)
    ]
    if missing:
        raise ConfigError("REQUIRED_PACKAGE_NOT_INSTALLED", f"faltan paquetes requeridos en el destino: {missing}")
    desktop = root / FIREFOX_DESKTOP_RELATIVE
    if desktop.is_symlink() or not desktop.is_file() or desktop.stat().st_size == 0:
        raise ConfigError(
            "FIREFOX_DESKTOP_MISSING",
            f"falta {FIREFOX_DESKTOP_RELATIVE} regular y no vacio en el destino",
        )


def _reject_symlink_parents(path: Path) -> None:
    for parent in path.parents:
        if parent.is_symlink():
            raise ConfigError("PATH_SYMLINK", f"{parent} es un symlink; no se escribe")


def _lstat_or_none(path: Path):
    try:
        return os.lstat(path)
    except FileNotFoundError:
        return None


def _validate_user_paths(user: dict) -> None:
    home_path: Path = user["home_path"]
    _reject_symlink_parents(home_path)
    st = _lstat_or_none(home_path)
    if st is None:
        raise ConfigError(
            "TARGET_HOME_MISSING",
            f"falta el home del usuario {user['name']}: {user['home']}",
        )
    if stat.S_ISLNK(st.st_mode):
        raise ConfigError("PATH_SYMLINK", f"{home_path} es un symlink; no se escribe")
    if not stat.S_ISDIR(st.st_mode):
        raise ConfigError(
            "TARGET_HOME_INVALID",
            f"el home del usuario {user['name']} no es un directorio: {user['home']}",
        )
    config_dir = home_path / ".config"
    config_st = _lstat_or_none(config_dir)
    if config_st is not None:
        if stat.S_ISLNK(config_st.st_mode):
            raise ConfigError("PATH_SYMLINK", f"{config_dir} es un symlink; no se escribe")
        if not stat.S_ISDIR(config_st.st_mode):
            raise ConfigError(
                "CONFIG_NOT_DIRECTORY",
                f"{config_dir} existe y no es un directorio",
            )
    for name in USER_CONFIG_FILES:
        path = config_dir / name
        file_st = _lstat_or_none(path)
        if file_st is None:
            continue
        if stat.S_ISLNK(file_st.st_mode):
            raise ConfigError("PATH_SYMLINK", f"{path} es un symlink; no se escribe")
        if not stat.S_ISREG(file_st.st_mode):
            raise ConfigError("CONFIG_FILE_INVALID", f"{path} no es un archivo regular")


def resolve_target_users(root: Path, requested_user: str | None = None) -> list[dict]:
    """Resuelve usuarios objetivo desde <root>/etc/passwd y valida home/config."""
    passwd = root / PASSWD_RELATIVE
    _reject_symlink_parents(passwd)
    if passwd.is_symlink():
        raise ConfigError("PATH_SYMLINK", f"{passwd} es un symlink; no se escribe")
    if not passwd.is_file():
        raise ConfigError("PASSWD_MISSING", f"falta {PASSWD_RELATIVE} en el destino")
    try:
        text = passwd.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigError("PASSWD_INVALID", f"no se pudo leer {PASSWD_RELATIVE}: {exc}") from exc
    if requested_user is not None and not USER_NAME_RE.fullmatch(requested_user):
        raise ConfigError("TARGET_USER_INVALID", f"usuario objetivo inválido: {requested_user!r}")
    parsed: list[dict] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        if not raw.strip() or raw.startswith("#"):
            continue
        fields = raw.split(":")
        if len(fields) != 7:
            raise ConfigError("PASSWD_INVALID", f"{PASSWD_RELATIVE}:{lineno}: se esperaban 7 campos")
        name, _pw, uid_s, gid_s, _gecos, home, shell = fields
        if not USER_NAME_RE.fullmatch(name):
            raise ConfigError("PASSWD_INVALID", f"{PASSWD_RELATIVE}:{lineno}: nombre inválido {name!r}")
        if not uid_s.isdigit() or not gid_s.isdigit():
            raise ConfigError("PASSWD_INVALID", f"{PASSWD_RELATIVE}:{lineno}: UID/GID inválidos para {name!r}")
        uid, gid = int(uid_s), int(gid_s)
        if MAX_UID < uid or MAX_UID < gid:
            raise ConfigError("PASSWD_INVALID", f"{PASSWD_RELATIVE}:{lineno}: UID/GID fuera de rango para {name!r}")
        pure_home = PurePosixPath(home) if home else None
        home_valid = (
            pure_home is not None
            and pure_home.is_absolute()
            and ".." not in pure_home.parts
            and 3 <= len(pure_home.parts)
            and pure_home.parts[1] == "home"
        )
        user = {
            "name": name,
            "uid": uid,
            "gid": gid,
            "home": home,
            "shell": shell,
            "home_valid": home_valid,
            "home_path": root.joinpath(*pure_home.parts[1:]) if home_valid else None,
        }
        parsed.append(user)
    if requested_user is not None:
        selected = [u for u in parsed if u["name"] == requested_user]
        if not selected:
            raise ConfigError("TARGET_USER_MISSING", f"usuario objetivo ausente en {PASSWD_RELATIVE}: {requested_user}")
        user = selected[0]
        if user["uid"] == 0:
            raise ConfigError("TARGET_UID_INVALID", f"el usuario objetivo {requested_user!r} no puede ser root")
        if not user["home_valid"]:
            raise ConfigError(
                "TARGET_HOME_INVALID",
                f"home inválido para {requested_user!r}: {user['home']!r} (se espera /home/<usuario>)",
            )
        users = [user]
    else:
        users = [
            u
            for u in parsed
            if u["uid"] != 0
            and u["home_valid"]
            and u["shell"] not in NOLOGIN_SHELLS
        ]
        if not users:
            raise ConfigError(
                "TARGET_USER_MISSING",
                f"no hay usuario objetivo con home en /home en {PASSWD_RELATIVE}",
            )
    for user in users:
        _validate_user_paths(user)
    return users


def _ensure_dir_owned(path: Path, uid: int, gid: int, mode: int = 0o755) -> bool:
    st = _lstat_or_none(path)
    created = False
    if st is None:
        _reject_symlink_parents(path)
        os.mkdir(path, mode)
        created = True
        try:
            os.chown(path, uid, gid, follow_symlinks=False)
            os.chmod(path, mode)
        except BaseException:
            try:
                os.rmdir(path)
            except OSError:
                pass
            raise
        return created
    if stat.S_ISLNK(st.st_mode):
        raise ConfigError("PATH_SYMLINK", f"{path} es un symlink; no se escribe")
    if not stat.S_ISDIR(st.st_mode):
        raise ConfigError("CONFIG_NOT_DIRECTORY", f"{path} existe y no es un directorio")
    if st.st_uid != uid or st.st_gid != gid:
        os.chown(path, uid, gid, follow_symlinks=False)
    current_mode = stat.S_IMODE(st.st_mode)
    target_mode = (current_mode | 0o700) & ~0o022
    if target_mode != current_mode:
        os.chmod(path, target_mode)
    return created


def _ensure_file_owner_mode(path: Path, uid: int, gid: int, mode: int = 0o644) -> None:
    st = _lstat_or_none(path)
    if st is None:
        raise ConfigError("CONFIG_FILE_MISSING", f"falta {path}")
    if stat.S_ISLNK(st.st_mode):
        raise ConfigError("PATH_SYMLINK", f"{path} es un symlink; no se escribe")
    if not stat.S_ISREG(st.st_mode):
        raise ConfigError("CONFIG_FILE_INVALID", f"{path} no es un archivo regular")
    if st.st_uid != uid or st.st_gid != gid:
        os.chown(path, uid, gid, follow_symlinks=False)
    if stat.S_IMODE(st.st_mode) != mode:
        os.chmod(path, mode)


def _atomic_write(
    path: Path,
    content: str,
    mode: int = 0o644,
    uid: int | None = None,
    gid: int | None = None,
) -> None:
    if path.is_symlink():
        raise ConfigError("PATH_SYMLINK", f"{path} es un symlink; no se escribe")
    _reject_symlink_parents(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        if uid is not None or gid is not None:
            if uid is None or gid is None:
                raise ConfigError("OWNERSHIP_INVALID", "uid y gid deben indicarse juntos")
            os.chown(tmp_name, uid, gid, follow_symlinks=False)
        os.chmod(tmp_name, mode)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def build_selection(created_at: str) -> dict:
    return {
        "schema_version": "1.0",
        "kind": "zankouria.profile-selection",
        "status": "empty",
        "source": "archinstall",
        "created_at": created_at,
        "profiles": [],
        "options": {"include_optional": False},
        "notes": (
            "Instalación base Archinstall completada; sin selección de perfiles "
            "especializados. Ejecuta zankouria profile list/show/plan/install."
        ),
    }


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def merge_mimeapps_defaults(text: str) -> str:
    """Asegura las asociaciones Firefox en [Default Applications] sin borrar el resto."""
    lines = text.splitlines()
    entry_line = {entry: f"{entry}={DEFAULT_BROWSER}" for entry in DEFAULT_BROWSER_ENTRIES}
    out: list[str] = []
    section: str | None = None
    present: set[str] = set()
    section_index: int | None = None
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1].strip()
            out.append(line)
            if section == "Default Applications" and section_index is None:
                section_index = len(out)
            continue
        if section == "Default Applications" and "=" in line:
            key = line.split("=", 1)[0].strip()
            if key in entry_line:
                out.append(entry_line[key])
                present.add(key)
                continue
        out.append(line)
    if section_index is None:
        if out and out[-1].strip():
            out.append("")
        out.append("[Default Applications]")
        out.extend(entry_line[e] for e in DEFAULT_BROWSER_ENTRIES)
    else:
        missing = [entry_line[e] for e in DEFAULT_BROWSER_ENTRIES if e not in present]
        out[section_index:section_index] = missing
    return "\n".join(out) + "\n"


def ensure_default_browser(
    root: Path,
    users: list[dict] | None = None,
    *,
    user: str | None = None,
) -> dict:
    """Escribe asociaciones por defecto y deja .config/archivos del usuario."""
    if users is None:
        users = resolve_target_users(root, user)
    written: list[str] = []
    targets = [
        (root / "etc/xdg/mimeapps.list", MIMEAPPS_DEFAULT_TEXT),
        (root / "etc/skel/.config/mimeapps.list", MIMEAPPS_DEFAULT_TEXT),
        (root / "etc/xdg/kdeglobals", KDEGLOBALS_BROWSER_TEXT),
    ]
    for path, expected in targets:
        current = None
        if path.is_file() and not path.is_symlink():
            current = path.read_text(encoding="utf-8")
        if current == expected:
            continue
        _atomic_write(path, expected, mode=0o644)
        written.append(str(path.relative_to(root)))
    for target in users:
        uid = target["uid"]
        gid = target["gid"]
        config_dir = target["home_path"] / ".config"
        _ensure_dir_owned(config_dir, uid, gid)
        for name in ("kdeglobals", "plasmarc"):
            path = config_dir / name
            if _lstat_or_none(path) is not None:
                _ensure_file_owner_mode(path, uid, gid, mode=0o644)
        mimeapps = config_dir / "mimeapps.list"
        if mimeapps.is_symlink():
            raise ConfigError("PATH_SYMLINK", f"{mimeapps} es un symlink; no se escribe")
        if _lstat_or_none(mimeapps) is not None:
            if not mimeapps.is_file():
                raise ConfigError("CONFIG_FILE_INVALID", f"{mimeapps} no es un archivo regular")
            try:
                current = mimeapps.read_text(encoding="utf-8")
            except UnicodeDecodeError as exc:
                raise ConfigError("MIMEAPPS_ENCODING", f"{mimeapps} no es UTF-8 válido: {exc}") from exc
            merged = merge_mimeapps_defaults(current)
            if merged != current:
                _atomic_write(mimeapps, merged, mode=0o644, uid=uid, gid=gid)
                written.append(str(mimeapps.relative_to(root)))
            else:
                _ensure_file_owner_mode(mimeapps, uid, gid, mode=0o644)
        else:
            _atomic_write(mimeapps, MIMEAPPS_DEFAULT_TEXT, mode=0o644, uid=uid, gid=gid)
            written.append(str(mimeapps.relative_to(root)))
    return {
        "default_browser": DEFAULT_BROWSER,
        "written": written,
        "users": [
            {"name": t["name"], "uid": t["uid"], "gid": t["gid"], "home": t["home"]}
            for t in users
        ],
    }


def apply(root: Path, now: str | None = None, user: str | None = None) -> dict:
    pacman_conf = root / "etc/pacman.conf"
    if pacman_conf.is_symlink():
        raise ConfigError("PACMAN_CONF_SYMLINK", "/etc/pacman.conf del destino es un symlink; no se sanea")
    if not pacman_conf.is_file():
        raise ConfigError("PACMAN_CONF_MISSING", "falta /etc/pacman.conf en el destino")
    original = pacman_conf.read_text(encoding="utf-8")
    cleaned, found_live = sanitize_pacman_conf(original)
    mirrorlist, mirrorlist_text, removed_duplicates = prepare_mirrorlist(root)
    validate_target_state(root, mirrorlist_text=mirrorlist_text)
    users = resolve_target_users(root, user)

    changed = cleaned != original
    if changed:
        mode = stat.S_IMODE(pacman_conf.stat().st_mode)
        _atomic_write(pacman_conf, cleaned, mode=mode)
    if removed_duplicates:
        mode = stat.S_IMODE(mirrorlist.stat().st_mode)
        _atomic_write(mirrorlist, mirrorlist_text, mode=mode)
    browser = ensure_default_browser(root, users)
    state_dir = root / "etc/zankouria"
    selection = build_selection(now or utc_now())
    _atomic_write(state_dir / "profile-selection.json", json.dumps(selection, indent=2, ensure_ascii=False) + "\n")
    _atomic_write(state_dir / "perfiles-pendientes.txt", NOTICE_LEGACY)
    _atomic_write(state_dir / "repo-status.txt", REPO_STATUS)
    return {
        "removed_live_repo": found_live,
        "changed": changed,
        "mirrorlist_changed": bool(removed_duplicates),
        "mirrorlist_duplicates_removed": removed_duplicates,
        "default_browser": browser,
        "selection": selection,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Post-install Archinstall Zankouria (destino)")
    parser.add_argument("--root", type=Path, default=Path("/"))
    parser.add_argument("--created-at", default=None)
    parser.add_argument(
        "--user",
        default=None,
        help="usuario objetivo en <root>/etc/passwd (por defecto: usuarios con home en /home)",
    )
    args = parser.parse_args(argv)
    try:
        result = apply(args.root, now=args.created_at, user=args.user)
    except (ConfigError, OSError) as err:
        code = getattr(err, "code", "OS_ERROR")
        print(f"ERROR[{code}]: {err}", file=sys.stderr)
        return 1
    print(
        "OK: pacman destino saneado"
        + (" (sección [zankouria] live eliminada)" if result["removed_live_repo"] else " (sin cambios)")
    )
    if result["mirrorlist_duplicates_removed"]:
        print(
            "OK: mirrorlist destino deduplicado "
            f"({result['mirrorlist_duplicates_removed']} duplicado(s) idéntico(s) eliminado(s))"
        )
    else:
        print("OK: mirrorlist destino sin duplicados idénticos")
    users_text = ", ".join(
        f"{item['name']}:{item['uid']}:{item['gid']}"
        for item in result["default_browser"]["users"]
    )
    print(
        "OK: ownership de .config/mimeapps.list ajustado al usuario del destino"
        f" ({users_text})"
    )
    print("OK: selección pendiente vacía y avisos escritos en /etc/zankouria/")
    print("OK: navegador predeterminado Firefox configurado (mimeapps.list y kdeglobals)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
