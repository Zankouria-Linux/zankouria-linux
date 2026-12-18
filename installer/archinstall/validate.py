#!/usr/bin/env python3
"""Validación estática de la integración Archinstall 4.5 de Zankouria Linux.

Este script no ejecuta archinstall, pacman, parted, mkfs ni ninguna operación
sobre dispositivos. Solo lee JSON versionados y comprueba que encajan con el
formato de configuración de Archinstall 4.5 y con las reglas de seguridad de
Zankouria (sin secretos, sin multilib en la base, sin perfiles automáticos).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from pathlib import Path

ARCHINSTALL_VERSION = "4.5"
HERE = Path(__file__).resolve().parent
PRESETS_DIR = HERE / "presets"
DISK_LAYOUTS_DIR = HERE / "disk-layouts"
CREDENTIALS_EXAMPLE = HERE / "credentials.example.json"
POST_INSTALL_SCRIPT = HERE / "post-install" / "apply-system-config.py"
POST_INSTALL_MARKER = "ZANKOURIA_POST_INSTALL"

BOOTLOADERS = {"Systemd-boot", "Grub", "Efistub", "Limine", "Refind"}
UEFI_ONLY_BOOTLOADERS = {"Systemd-boot", "Efistub", "Refind"}
PLYMOUTH_THEMES = {
    "bgrt",
    "fade-in",
    "glow",
    "script",
    "solar",
    "spinner",
    "spinfinity",
    "tribar",
    "text",
    "details",
}
GFX_DRIVERS = {
    "All open-source",
    "AMD / ATI (open-source)",
    "Intel (open-source)",
    "Nvidia (open kernel module for newer GPUs, Turing+)",
    "Nvidia (open-source nouveau driver)",
    "VirtualBox (open-source)",
}
FOSS_FIRST_GFX_DRIVERS = {
    "All open-source",
    "AMD / ATI (open-source)",
    "Intel (open-source)",
    "Nvidia (open-source nouveau driver)",
    "VirtualBox (open-source)",
}
GREETERS = {
    "lightdm-gtk-greeter",
    "lightdm-slick-greeter",
    "sddm",
    "gdm",
    "ly",
    "cosmic-greeter",
    "plasma-login-manager",
    "dms-greeter",
}
NETWORK_TYPES = {"iso", "nm", "nm_iwd", "iwd", "manual"}
PROFILE_MAINS = {"Desktop", "Minimal"}
PLASMA_FLAVORS = {"plasma-meta", "plasma", "plasma-desktop"}
AUDIO_SERVERS = {"pipewire", "pulseaudio", "No audio server"}
POWER_MANAGEMENT = {"power-profiles-daemon", "tuned"}
FIREWALLS = {"ufw", "firewalld"}
FONT_PACKAGES = {
    "noto-fonts",
    "noto-fonts-emoji",
    "noto-fonts-cjk",
    "ttf-liberation",
    "ttf-dejavu",
}
KERNELS = {"linux", "linux-lts", "linux-zen", "linux-hardened"}
SWAP_ALGORITHMS = {"zstd", "lzo-rle", "lzo", "lz4", "lz4hc"}
REPOSITORIES = {
    "core",
    "extra",
    "multilib",
    "testing",
    "multilib-testing",
    "core-testing",
    "extra-testing",
}
SIGN_CHECKS = {"Never", "Optional", "Required"}
SIGN_OPTIONS = {"TrustedOnly", "TrustAll"}
TOP_LEVEL_KEYS = {
    "version",
    "script",
    "hostname",
    "kernels",
    "firmware_optdeps",
    "ntp",
    "timezone",
    "locale_config",
    "disk_config",
    "profile_config",
    "mirror_config",
    "network_config",
    "bootloader_config",
    "app_config",
    "auth_config",
    "swap",
    "packages",
    "pacman_config",
    "services",
    "custom_commands",
    "additional-repositories",
    "archinstall-language",
    "offline",
    "debug",
    "no_pkg_lookups",
    "users",
    "root_enc_password",
    "encryption_password",
    "disk_encryption",
}
CREDENTIAL_KEYS = {
    "users",
    "root_enc_password",
    "encryption_password",
    "!users",
    "!root-password",
    "!password",
    "password",
    "enc_password",
    "auth_config",
    "disk_encryption",
}
ZANKOURIA_BASE_PACKAGES = {
    "zankouria-base",
    "zankouria-cli",
    "zankouria-profiles",
    "zankouria-branding",
    "zankouria-wallpapers",
    "zankouria-kde-theme",
}
ZANKOURIA_MINIMAL_PACKAGES = {"zankouria-base", "zankouria-cli", "zankouria-profiles"}
KDE_APPLET_PACKAGES = {"plasma-nm", "bluedevil"}
# Apps KDE base presentes en el live/Calamares para equivalencia de escritorio.
KDE_DESKTOP_PACKAGES = {"dolphin", "kate", "konsole", "ark"}
ARCH_MIRROR_URLS = {
    "https://geo.mirror.pkgbuild.com/$repo/os/$arch",
    "https://fastly.mirror.pkgbuild.com/$repo/os/$arch",
}
REQUIRED_SERVICES = {"NetworkManager.service", "bluetooth.service"}
ALLOWED_SERVICES = set(REQUIRED_SERVICES)
FORBIDDEN_UCODE_PACKAGES = {"intel-ucode", "amd-ucode"}
FIRMWARE_OPTDEP_PACKAGES = {
    "linux-firmware-liquidio",
    "linux-firmware-marvell",
    "linux-firmware-mellanox",
    "linux-firmware-nfp",
    "linux-firmware-qcom",
    "linux-firmware-qlogic",
}
FORBIDDEN_PRESET_SUBSTRINGS = (
    "file:///opt/zankouria",
    "TrustAll",
    "SigLevel = Never",
    "SigLevel=Never",
    "--skipinteg",
    "zankouria profile apply",
)
REQUIRED_POST_INSTALL_MARKERS = (
    "/etc/pacman.conf",
    "/etc/zankouria/profile-selection.json",
    "/etc/zankouria/perfiles-pendientes.txt",
    "/etc/zankouria/repo-status.txt",
    "zankouria profile list",
    "zankouria profile show <id>",
    "zankouria profile plan <id>",
    "zankouria profile install <id>",
)
DANGEROUS_COMMAND_PATTERNS = (
    re.compile(r"\bpacman\s+-(?:S|R|U|F|Q[kK])", re.IGNORECASE),
    re.compile(r"\bpacman-key\b", re.IGNORECASE),
    re.compile(r"\bzankouria\s+profile\s+apply\b", re.IGNORECASE),
    re.compile(r"\b(?:curl|wget|git\s+clone|pip\s+install|uv\s+pip|flatpak)\b", re.IGNORECASE),
    re.compile(r"\b(?:mkfs(?:\.[a-z0-9]+)?|parted|wipefs|sfdisk|fdisk|dd)\b", re.IGNORECASE),
    re.compile(r"\bsystemctl\s+(?:enable|disable|start|stop)\b", re.IGNORECASE),
)
SAFE_NOTICE_REDIRECT = re.compile(r"^/etc/zankouria/[A-Za-z0-9._-]+$")
HOSTNAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
TIMEZONE_RE = re.compile(r"^[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)*$")
PACKAGE_RE = re.compile(r"^[a-z0-9][a-z0-9+._-]*$")
SERVICE_RE = re.compile(r"^[A-Za-z0-9@_.-]+$")
USERNAME_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
SIZE_UNITS = {
    "B": 1,
    "KiB": 1024,
    "MiB": 1024**2,
    "GiB": 1024**3,
    "kB": 1000,
    "MB": 1000**2,
    "GB": 1000**3,
}
ONE_MIB = 1024**2


class ValidationError(ValueError):
    pass


def _fail(ctx: str, message: str) -> None:
    raise ValidationError(f"{ctx}: {message}")


def _expect_dict(value: object, ctx: str, allowed: set[str] | None = None) -> dict:
    if not isinstance(value, dict):
        _fail(ctx, "debe ser un objeto JSON")
    if allowed is not None:
        unknown = set(value) - allowed
        if unknown:
            _fail(ctx, f"claves no soportadas por Archinstall 4.5/Zankouria: {sorted(unknown)}")
    return value


def _expect_list(value: object, ctx: str) -> list:
    if not isinstance(value, list):
        _fail(ctx, "debe ser una lista JSON")
    return value


def _expect_str(value: object, ctx: str, *, nonempty: bool = True) -> str:
    if not isinstance(value, str) or (nonempty and not value.strip()):
        _fail(ctx, "debe ser una cadena no vacía")
    return value


def _expect_bool(value: object, ctx: str) -> bool:
    if not isinstance(value, bool):
        _fail(ctx, "debe ser booleano")
    return value


def _expect_int(value: object, ctx: str, *, minimum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(ctx, "debe ser un entero")
    if minimum is not None and value < minimum:
        _fail(ctx, f"debe ser >= {minimum}")
    return value


def _walk_keys(value: object, ctx: str) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str):
                found.append((f"{ctx}.{key}", key))
            found.extend(_walk_keys(item, f"{ctx}.{key}"))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found.extend(_walk_keys(item, f"{ctx}[{index}]"))
    return found


def _check_no_secrets(data: dict, ctx: str) -> None:
    for path, key in _walk_keys(data, ctx):
        lowered = key.lower()
        if lowered in CREDENTIAL_KEYS or "password" in lowered or lowered in {
            "enc_password",
            "encryption_password",
        }:
            _fail(path, "los presets no pueden contener usuarios, contraseñas ni hashes; usa --creds")


def _validate_size(value: object, ctx: str) -> int:
    size = _expect_dict(value, ctx, {"value", "unit", "sector_size"})
    _expect_int(size.get("value"), f"{ctx}.value", minimum=1)
    unit = _expect_str(size.get("unit"), f"{ctx}.unit")
    if unit not in SIZE_UNITS:
        _fail(f"{ctx}.unit", f"unidad no soportada: {unit}")
    sector = _expect_dict(size.get("sector_size"), f"{ctx}.sector_size", {"value", "unit"})
    if sector.get("value") != 512 or sector.get("unit") != "B":
        _fail(f"{ctx}.sector_size", "solo se admite sector_size {value: 512, unit: B}")
    return int(size["value"]) * SIZE_UNITS[unit]


def _validate_partition(part: object, ctx: str) -> dict:
    data = _expect_dict(
        part,
        ctx,
        {
            "btrfs",
            "dev_path",
            "flags",
            "fs_type",
            "size",
            "mount_options",
            "mountpoint",
            "obj_id",
            "start",
            "status",
            "type",
        },
    )
    for key in ("btrfs", "dev_path", "flags", "fs_type", "size", "mount_options",
                "mountpoint", "obj_id", "start", "status", "type"):
        if key not in data:
            _fail(ctx, f"falta la clave requerida {key}")
    if _expect_list(data["btrfs"], f"{ctx}.btrfs"):
        _fail(f"{ctx}.btrfs", "las plantillas ext4/fat32 no usan subvolúmenes")
    if data["dev_path"] is not None:
        _fail(f"{ctx}.dev_path", "debe ser null al crear particiones")
    flags = _expect_list(data["flags"], f"{ctx}.flags")
    if any(flag not in {"boot", "esp", "bls_boot", "linux-home", "swap"} for flag in flags):
        _fail(f"{ctx}.flags", f"flags no soportadas: {flags}")
    if len(set(flags)) != len(flags):
        _fail(f"{ctx}.flags", f"flags duplicadas: {flags}")
    fs_type = _expect_str(data["fs_type"], f"{ctx}.fs_type")
    if fs_type not in {"ext4", "fat32"}:
        _fail(f"{ctx}.fs_type", "las plantillas solo admiten ext4 y fat32")
    if _expect_str(data["status"], f"{ctx}.status") != "create":
        _fail(f"{ctx}.status", "debe ser create")
    if _expect_str(data["type"], f"{ctx}.type") != "primary":
        _fail(f"{ctx}.type", "debe ser primary")
    obj_id = _expect_str(data["obj_id"], f"{ctx}.obj_id")
    try:
        uuid.UUID(obj_id)
    except ValueError:
        _fail(f"{ctx}.obj_id", "debe ser un UUID válido")
    mountpoint = data["mountpoint"]
    if mountpoint is not None:
        mountpoint = _expect_str(mountpoint, f"{ctx}.mountpoint")
        if not mountpoint.startswith("/"):
            _fail(f"{ctx}.mountpoint", "debe ser una ruta absoluta o null")
    mount_options = _expect_list(data["mount_options"], f"{ctx}.mount_options")
    if any(not isinstance(item, str) for item in mount_options):
        _fail(f"{ctx}.mount_options", "debe contener cadenas")
    start = _validate_size(data["start"], f"{ctx}.start")
    length = _validate_size(data["size"], f"{ctx}.size")
    if start < ONE_MIB:
        _fail(f"{ctx}.start", "debe empezar en >= 1 MiB")
    if start % ONE_MIB or length % ONE_MIB:
        _fail(ctx, "start y size deben estar alineados a 1 MiB")
    return {
        "start": start,
        "length": length,
        "end": start + length,
        "fs_type": fs_type,
        "flags": set(flags),
        "mountpoint": mountpoint,
        "obj_id": obj_id,
    }


def validate_disk_layout(data: object, ctx: str = "disk_config") -> None:
    layout = _expect_dict(data, ctx, {"config_type", "device_modifications"})
    if layout.get("config_type") != "manual_partitioning":
        _fail(f"{ctx}.config_type", "las plantillas deben ser manual_partitioning")
    mods = _expect_list(layout.get("device_modifications"), f"{ctx}.device_modifications")
    if len(mods) != 1:
        _fail(f"{ctx}.device_modifications", "las plantillas deben describir exactamente un disco")
    mod = _expect_dict(mods[0], f"{ctx}.device_modifications[0]", {"device", "wipe", "partitions"})
    device = _expect_str(mod.get("device"), f"{ctx}.device")
    if device != "/dev/CHANGE_ME":
        _fail(
            f"{ctx}.device",
            "las plantillas versionadas deben usar /dev/CHANGE_ME; nunca un dispositivo real",
        )
    if _expect_bool(mod.get("wipe"), f"{ctx}.wipe") is not True:
        _fail(f"{ctx}.wipe", "la plantilla asume disco dedicado; debe declarar wipe=true")
    parts_raw = _expect_list(mod.get("partitions"), f"{ctx}.partitions")
    if not parts_raw:
        _fail(f"{ctx}.partitions", "debe declarar al menos una partición")
    parts = [_validate_partition(item, f"{ctx}.partitions[{i}]") for i, item in enumerate(parts_raw)]
    if len({part["obj_id"] for part in parts}) != len(parts):
        _fail(f"{ctx}.partitions", "obj_id duplicado")
    ordered = sorted(parts, key=lambda part: part["start"])
    for previous, current in zip(ordered, ordered[1:]):
        if current["start"] < previous["end"]:
            _fail(f"{ctx}.partitions", "las particiones se solapan")
    roots = [part for part in parts if part["mountpoint"] == "/"]
    if len(roots) != 1:
        _fail(f"{ctx}.partitions", "debe existir exactamente una partición montada en /")
    root = roots[0]
    if root["fs_type"] != "ext4":
        _fail(f"{ctx}.partitions", "la raíz de la plantilla debe ser ext4")
    lowered = ctx.lower()
    if "uefi" in lowered:
        boots = [part for part in parts if part["mountpoint"] == "/boot"]
        if len(boots) != 1:
            _fail(f"{ctx}.partitions", "UEFI requiere una partición /boot")
        boot = boots[0]
        if boot["fs_type"] != "fat32" or "boot" not in boot["flags"] or "esp" not in boot["flags"]:
            _fail(
                f"{ctx}.partitions",
                "UEFI requiere /boot fat32 con flags boot y esp (Archinstall 4.5 detecta ESP solo con esp)",
            )
        if "boot" in root["flags"]:
            _fail(f"{ctx}.partitions", "la raíz UEFI no debe llevar flag boot")
        if "esp" in root["flags"]:
            _fail(f"{ctx}.partitions", "la raíz UEFI no debe llevar flag esp")
    elif "bios" in lowered:
        if "boot" not in root["flags"]:
            _fail(f"{ctx}.partitions", "BIOS/GRUB requiere flag boot en la partición raíz")
        if any("esp" in part["flags"] for part in parts):
            _fail(f"{ctx}.partitions", "la plantilla BIOS no debe usar flag esp (solo UEFI)")
        if any(part["fs_type"] == "fat32" for part in parts):
            _fail(f"{ctx}.partitions", "la plantilla BIOS no debe crear una ESP fat32")
    else:
        _fail(ctx, "el nombre de la plantilla debe indicar uefi o bios")


def _validate_bootloader(data: object, ctx: str) -> str:
    config = _expect_dict(data, ctx, {"bootloader", "uki", "removable", "plymouth"})
    bootloader = _expect_str(config.get("bootloader"), f"{ctx}.bootloader")
    if bootloader not in BOOTLOADERS:
        _fail(f"{ctx}.bootloader", f"valor no válido para Archinstall 4.5: {bootloader}")
    _expect_bool(config.get("uki", False), f"{ctx}.uki")
    _expect_bool(config.get("removable", False), f"{ctx}.removable")
    if "plymouth" in config:
        plymouth = _expect_str(config["plymouth"], f"{ctx}.plymouth")
        if plymouth not in PLYMOUTH_THEMES:
            _fail(f"{ctx}.plymouth", f"tema Plymouth no válido: {plymouth}")
    return bootloader


def _validate_locale(data: object, ctx: str) -> None:
    config = _expect_dict(data, ctx, {"kb_layout", "sys_lang", "sys_enc", "console_font"})
    for key in ("kb_layout", "sys_lang", "sys_enc"):
        _expect_str(config.get(key), f"{ctx}.{key}")
    if "console_font" in config:
        _expect_str(config["console_font"], f"{ctx}.console_font")


def _validate_profile(data: object, ctx: str) -> None:
    config = _expect_dict(data, ctx, {"profile", "gfx_driver", "greeter"})
    profile = _expect_dict(config.get("profile"), f"{ctx}.profile",
                           {"main", "details", "custom_settings", "path"})
    if "path" in profile:
        _fail(
            f"{ctx}.profile.path",
            "no se permiten perfiles Python/URLs arbitrarios en la integración 0.1",
        )
    main = _expect_str(profile.get("main"), f"{ctx}.profile.main")
    if main not in PROFILE_MAINS:
        _fail(f"{ctx}.profile.main", f"perfil no soportado en 0.1: {main}")
    details = profile.get("details", [])
    details = _expect_list(details, f"{ctx}.profile.details")
    if any(not isinstance(item, str) for item in details):
        _fail(f"{ctx}.profile.details", "debe contener cadenas")
    if main == "Desktop":
        if details != ["KDE Plasma"]:
            _fail(f"{ctx}.profile.details", "0.1 solo valida el escritorio KDE Plasma")
        if config.get("greeter") not in GREETERS:
            _fail(f"{ctx}.greeter", "KDE Plasma debe fijar un greeter válido (sddm en Zankouria)")
        settings = _expect_dict(
            profile.get("custom_settings", {}),
            f"{ctx}.profile.custom_settings",
            {"KDE Plasma"},
        )
        if settings:
            plasma = _expect_dict(
                settings["KDE Plasma"], f"{ctx}.profile.custom_settings.KDE Plasma", {"plasma_flavor"}
            )
            flavor = _expect_str(plasma.get("plasma_flavor"), f"{ctx}.profile.custom_settings.KDE Plasma.plasma_flavor")
            if flavor not in PLASMA_FLAVORS:
                _fail(f"{ctx}.profile.custom_settings.KDE Plasma.plasma_flavor", f"flavor no válido: {flavor}")
    else:
        if details:
            _fail(f"{ctx}.profile.details", "Minimal no admite details")
        if "greeter" in config:
            _fail(f"{ctx}.greeter", "Minimal no debe instalar greeter")
        if "custom_settings" in profile and profile["custom_settings"]:
            _fail(f"{ctx}.profile.custom_settings", "Minimal no usa custom_settings")
    if "gfx_driver" in config:
        driver = _expect_str(config["gfx_driver"], f"{ctx}.gfx_driver")
        if driver not in GFX_DRIVERS:
            _fail(f"{ctx}.gfx_driver", f"valor no válido para Archinstall 4.5: {driver}")
        if driver not in FOSS_FIRST_GFX_DRIVERS:
            _fail(
                f"{ctx}.gfx_driver",
                "los presets base son FOSS-first con excepciones de firmware/microcódigo documentadas; NVIDIA con userspace propietario requiere perfil explícito",
            )
    if "greeter" in config and config["greeter"] not in GREETERS:
        _fail(f"{ctx}.greeter", f"greeter no válido para Archinstall 4.5: {config['greeter']}")


def _validate_network(data: object, ctx: str) -> None:
    config = _expect_dict(data, ctx, {"type", "nics"})
    nic_type = _expect_str(config.get("type"), f"{ctx}.type")
    if nic_type not in NETWORK_TYPES:
        _fail(f"{ctx}.type", f"tipo de red no válido para Archinstall 4.5: {nic_type}")
    if nic_type == "manual":
        nics = _expect_list(config.get("nics", []), f"{ctx}.nics")
        if not nics:
            _fail(f"{ctx}.nics", "manual requiere al menos una interfaz")
        for index, nic in enumerate(nics):
            item = _expect_dict(
                nic, f"{ctx}.nics[{index}]", {"iface", "ip", "dhcp", "gateway", "dns"}
            )
            _expect_str(item.get("iface"), f"{ctx}.nics[{index}].iface")
            _expect_bool(item.get("dhcp", True), f"{ctx}.nics[{index}].dhcp")
            if "dns" in item:
                dns = _expect_list(item["dns"], f"{ctx}.nics[{index}].dns")
                if any(not isinstance(entry, str) for entry in dns):
                    _fail(f"{ctx}.nics[{index}].dns", "debe contener cadenas")
    elif "nics" in config:
        _fail(f"{ctx}.nics", "solo se usa con network_config.type=manual")


def _validate_app(data: object, ctx: str) -> None:
    config = _expect_dict(
        data,
        ctx,
        {
            "audio_config",
            "bluetooth_config",
            "power_management_config",
            "print_service_config",
            "firewall_config",
            "fonts_config",
        },
    )
    if "audio_config" in config:
        audio = _expect_dict(config["audio_config"], f"{ctx}.audio_config", {"audio"})
        if audio.get("audio") not in AUDIO_SERVERS:
            _fail(f"{ctx}.audio_config.audio", f"servidor de audio no válido: {audio.get('audio')}")
    if "bluetooth_config" in config:
        bt = _expect_dict(config["bluetooth_config"], f"{ctx}.bluetooth_config", {"enabled"})
        _expect_bool(bt.get("enabled"), f"{ctx}.bluetooth_config.enabled")
    if "power_management_config" in config:
        pm = _expect_dict(
            config["power_management_config"], f"{ctx}.power_management_config", {"power_management"}
        )
        if pm.get("power_management") not in POWER_MANAGEMENT:
            _fail(f"{ctx}.power_management_config.power_management", "valor no válido")
    if "print_service_config" in config:
        ps = _expect_dict(config["print_service_config"], f"{ctx}.print_service_config", {"enabled"})
        _expect_bool(ps.get("enabled"), f"{ctx}.print_service_config.enabled")
    if "firewall_config" in config:
        fw = _expect_dict(config["firewall_config"], f"{ctx}.firewall_config", {"firewall"})
        if fw.get("firewall") not in FIREWALLS:
            _fail(f"{ctx}.firewall_config.firewall", "valor no válido")
    if "fonts_config" in config:
        fonts = _expect_dict(config["fonts_config"], f"{ctx}.fonts_config", {"fonts"})
        entries = _expect_list(fonts.get("fonts"), f"{ctx}.fonts_config.fonts")
        if not entries or any(entry not in FONT_PACKAGES for entry in entries):
            _fail(f"{ctx}.fonts_config.fonts", f"fuentes no válidas: {entries}")


def _validate_swap(data: object, ctx: str) -> None:
    if isinstance(data, bool):
        return
    config = _expect_dict(data, ctx, {"enabled", "algorithm"})
    _expect_bool(config.get("enabled"), f"{ctx}.enabled")
    if "algorithm" in config and config["algorithm"] not in SWAP_ALGORITHMS:
        _fail(f"{ctx}.algorithm", f"algoritmo no válido: {config['algorithm']}")


def _validate_mirror(data: object, ctx: str) -> None:
    config = _expect_dict(
        data,
        ctx,
        {"mirror_regions", "custom_servers", "optional_repositories", "custom_repositories"},
    )
    if "mirror_regions" in config:
        regions = _expect_dict(config["mirror_regions"], f"{ctx}.mirror_regions")
        for region, urls in regions.items():
            _expect_str(region, f"{ctx}.mirror_regions")
            entries = _expect_list(urls, f"{ctx}.mirror_regions.{region}")
            if any(not isinstance(url, str) or not url.startswith(("http://", "https://")) for url in entries):
                _fail(f"{ctx}.mirror_regions.{region}", "las URLs deben ser http(s)")
    if "custom_servers" in config:
        servers = _expect_list(config["custom_servers"], f"{ctx}.custom_servers")
        if not servers:
            _fail(f"{ctx}.custom_servers", "debe declarar al menos un mirror oficial")
        for index, server in enumerate(servers):
            item = _expect_dict(server, f"{ctx}.custom_servers[{index}]", {"url"})
            url = _expect_str(item.get("url"), f"{ctx}.custom_servers[{index}].url")
            if not url.startswith("https://"):
                _fail(f"{ctx}.custom_servers[{index}].url", "el mirror debe ser https://")
    if "optional_repositories" in config:
        repos = _expect_list(config["optional_repositories"], f"{ctx}.optional_repositories")
        if any(repo not in REPOSITORIES for repo in repos):
            _fail(f"{ctx}.optional_repositories", f"repositorios no válidos: {repos}")
    if "custom_repositories" in config:
        repos = _expect_list(config["custom_repositories"], f"{ctx}.custom_repositories")
        for index, repo in enumerate(repos):
            item = _expect_dict(
                repo,
                f"{ctx}.custom_repositories[{index}]",
                {"name", "url", "sign_check", "sign_option"},
            )
            _expect_str(item.get("name"), f"{ctx}.custom_repositories[{index}].name")
            _expect_str(item.get("url"), f"{ctx}.custom_repositories[{index}].url")
            if item.get("sign_check") not in SIGN_CHECKS:
                _fail(f"{ctx}.custom_repositories[{index}].sign_check", "valor no válido")
            if item.get("sign_option") == "TrustAll":
                _fail(f"{ctx}.custom_repositories[{index}].sign_option", "TrustAll está prohibido por la política de Zankouria")
            if item.get("sign_option") not in SIGN_OPTIONS:
                _fail(f"{ctx}.custom_repositories[{index}].sign_option", "valor no válido")


def _post_install_command() -> str:
    try:
        script = POST_INSTALL_SCRIPT.read_text(encoding="utf-8")
    except OSError as err:
        raise ValidationError(f"{POST_INSTALL_SCRIPT}: no se puede leer el script post-install: {err}") from err
    for marker in REQUIRED_POST_INSTALL_MARKERS:
        if marker not in script:
            _fail(str(POST_INSTALL_SCRIPT), f"falta marcador obligatorio del post-install: {marker}")
    if not script.endswith("\n"):
        script += "\n"
    return f"python3 - <<'{POST_INSTALL_MARKER}'\n{script}{POST_INSTALL_MARKER}\n"


def _validate_custom_commands(data: object, ctx: str) -> None:
    commands = _expect_list(data, ctx)
    if len(commands) != 1:
        _fail(ctx, "debe existir exactamente un custom_command: el post-install versionado")
    for index, command in enumerate(commands):
        text = _expect_str(command, f"{ctx}[{index}]")
        for pattern in DANGEROUS_COMMAND_PATTERNS:
            if pattern.search(text):
                _fail(f"{ctx}[{index}]", "comando no permitido en la base (instalación/perfil automáticos o red)")
        for match in re.finditer(r"(?<!\S)(>>?)\s*(\S+)", text):
            target = match.group(2).strip("'\"")
            if not SAFE_NOTICE_REDIRECT.match(target):
                _fail(f"{ctx}[{index}]", f"redirección fuera de /etc/zankouria no permitida: {target}")
        if text != _post_install_command():
            _fail(f"{ctx}[{index}]", "custom_commands debe ser exactamente el script post-install versionado")


def validate_preset(data: object, ctx: str = "preset") -> None:
    config = _expect_dict(data, ctx, TOP_LEVEL_KEYS)
    _check_no_secrets(config, ctx)
    if "disk_config" in config:
        _fail(
            f"{ctx}.disk_config",
            "los presets base no incluyen particionado destructivo; selecciona el disco en la TUI o usa una plantilla revisada",
        )
    if "auth_config" in config:
        _fail(f"{ctx}.auth_config", "las credenciales van en --creds, nunca en el preset")
    if "version" in config and config["version"] != ARCHINSTALL_VERSION:
        _fail(f"{ctx}.version", f"se espera la versión fijada {ARCHINSTALL_VERSION}")
    if "script" in config and config["script"] != "guided":
        _fail(f"{ctx}.script", "solo se valida el script guided")
    if "hostname" in config:
        hostname = _expect_str(config["hostname"], f"{ctx}.hostname")
        if not HOSTNAME_RE.match(hostname):
            _fail(f"{ctx}.hostname", f"hostname inválido: {hostname}")
    if "kernels" in config:
        kernels = _expect_list(config["kernels"], f"{ctx}.kernels")
        if not kernels or any(kernel not in KERNELS for kernel in kernels):
            _fail(f"{ctx}.kernels", f"kernels no válidos: {kernels}")
    if "timezone" in config:
        zone = _expect_str(config["timezone"], f"{ctx}.timezone")
        if not TIMEZONE_RE.match(zone):
            _fail(f"{ctx}.timezone", f"zona horaria inválida: {zone}")
    if "ntp" in config:
        _expect_bool(config["ntp"], f"{ctx}.ntp")
    if "locale_config" in config:
        _validate_locale(config["locale_config"], f"{ctx}.locale_config")
    if "bootloader_config" in config:
        _validate_bootloader(config["bootloader_config"], f"{ctx}.bootloader_config")
    if "network_config" in config:
        _validate_network(config["network_config"], f"{ctx}.network_config")
        if config["network_config"].get("type") != "nm":
            _fail(
                f"{ctx}.network_config.type",
                "la base usa NetworkManager (type=nm) con wpa_supplicant; sin iwd/manual/iso",
            )
    if "profile_config" in config:
        _validate_profile(config["profile_config"], f"{ctx}.profile_config")
    if "app_config" in config:
        _validate_app(config["app_config"], f"{ctx}.app_config")
    if "swap" in config:
        _validate_swap(config["swap"], f"{ctx}.swap")
    if "mirror_config" in config:
        _validate_mirror(config["mirror_config"], f"{ctx}.mirror_config")
        if config["mirror_config"].get("optional_repositories"):
            _fail(
                f"{ctx}.mirror_config.optional_repositories",
                "la base no debe habilitar multilib/testing; eso pertenece a perfiles explícitos",
            )
        if config["mirror_config"].get("custom_repositories"):
            _fail(
                f"{ctx}.mirror_config.custom_repositories",
                "la base no declara repositorios personalizados; solo mirrors oficiales Arch",
            )
        if config["mirror_config"].get("mirror_regions"):
            _fail(
                f"{ctx}.mirror_config.mirror_regions",
                "la base usa custom_servers oficiales deterministas, no regiones remotas",
            )
        urls = [server.get("url") for server in config["mirror_config"].get("custom_servers", [])]
        if not urls or any(url not in ARCH_MIRROR_URLS for url in urls):
            _fail(
                f"{ctx}.mirror_config.custom_servers",
                f"solo mirrors oficiales Arch https: {sorted(ARCH_MIRROR_URLS)}",
            )
    if "additional-repositories" in config:
        repos = _expect_list(config["additional-repositories"], f"{ctx}.additional-repositories")
        if any(repo not in REPOSITORIES for repo in repos):
            _fail(f"{ctx}.additional-repositories", f"repositorios no válidos: {repos}")
    if "packages" in config:
        packages = _expect_list(config["packages"], f"{ctx}.packages")
        if not packages or any(not isinstance(pkg, str) or not PACKAGE_RE.match(pkg) for pkg in packages):
            _fail(f"{ctx}.packages", "lista de paquetes inválida")
        if len(set(packages)) != len(packages):
            _fail(f"{ctx}.packages", "paquetes duplicados")
        forbidden_ucode = set(packages) & FORBIDDEN_UCODE_PACKAGES
        if forbidden_ucode:
            _fail(
                f"{ctx}.packages",
                f"no listar microcódigo en el preset ({sorted(forbidden_ucode)}); Archinstall 4.5 lo selecciona según CPU",
            )
        unknown = set(packages) - (ZANKOURIA_BASE_PACKAGES | KDE_APPLET_PACKAGES | KDE_DESKTOP_PACKAGES)
        if unknown:
            _fail(
                f"{ctx}.packages",
                f"la base solo admite paquetes Zankouria verificados y apps base KDE; no incluidos: {sorted(unknown)}",
            )
        if "zankouria-keyring" in packages:
            _fail(f"{ctx}.packages", "zankouria-keyring es solo de desarrollo y no debe instalarse")
        if not ZANKOURIA_MINIMAL_PACKAGES <= set(packages):
            _fail(f"{ctx}.packages", "faltan paquetes mínimos obligatorios de la base")
        profile = config.get("profile_config", {}).get("profile", {})
        if isinstance(profile, dict) and profile.get("main") == "Desktop":
            if not (KDE_APPLET_PACKAGES | KDE_DESKTOP_PACKAGES) <= set(packages):
                _fail(
                    f"{ctx}.packages",
                    "preset KDE debe incluir plasma-nm, bluedevil y apps KDE base (dolphin/kate/konsole/ark)",
                )
    if "pacman_config" in config:
        pacman = _expect_dict(config["pacman_config"], f"{ctx}.pacman_config", {"color", "parallel_downloads"})
        if "color" in pacman:
            _expect_bool(pacman["color"], f"{ctx}.pacman_config.color")
        if "parallel_downloads" in pacman:
            _expect_int(pacman["parallel_downloads"], f"{ctx}.pacman_config.parallel_downloads", minimum=1)
    if "services" in config:
        services = _expect_list(config["services"], f"{ctx}.services")
        if any(not isinstance(service, str) or not SERVICE_RE.match(service) for service in services):
            _fail(f"{ctx}.services", "lista de servicios inválida")
        if len(set(services)) != len(services):
            _fail(f"{ctx}.services", "servicios duplicados")
        forbidden_services = set(services) - ALLOWED_SERVICES
        if forbidden_services:
            _fail(
                f"{ctx}.services",
                f"servicios no permitidos en la base: {sorted(forbidden_services)}",
            )
        if set(services) != REQUIRED_SERVICES:
            _fail(
                f"{ctx}.services",
                "la base debe habilitar exactamente NetworkManager.service y bluetooth.service",
            )
    if "custom_commands" in config:
        _validate_custom_commands(config["custom_commands"], f"{ctx}.custom_commands")
    if "firmware_optdeps" in config:
        entries = _expect_list(config["firmware_optdeps"], f"{ctx}.firmware_optdeps")
        if any(not isinstance(entry, str) or entry not in FIRMWARE_OPTDEP_PACKAGES for entry in entries):
            _fail(
                f"{ctx}.firmware_optdeps",
                f"solo se admiten firmware opcionales de Archinstall 4.5: {sorted(FIRMWARE_OPTDEP_PACKAGES)}",
            )
        if len(set(entries)) != len(entries):
            _fail(f"{ctx}.firmware_optdeps", "firmware_optdeps duplicados")
    if "archinstall-language" in config:
        _expect_str(config["archinstall-language"], f"{ctx}.archinstall-language")
    for flag in ("offline", "debug", "no_pkg_lookups"):
        if flag in config:
            _expect_bool(config[flag], f"{ctx}.{flag}")


def validate_credentials_template(data: object, ctx: str = "credentials.example.json") -> None:
    creds = _expect_dict(data, ctx, {"root_enc_password", "users"})
    root_hash = _expect_str(creds.get("root_enc_password"), f"{ctx}.root_enc_password")
    if root_hash != "REPLACE_WITH_YESCRYPT_HASH":
        _fail(f"{ctx}.root_enc_password", "la plantilla debe conservar el placeholder, no un hash real")
    users = _expect_list(creds.get("users"), f"{ctx}.users")
    if not users:
        _fail(f"{ctx}.users", "la plantilla debe mostrar al menos un usuario")
    if not any(isinstance(user, dict) and user.get("sudo") is True for user in users):
        _fail(f"{ctx}.users", "debe existir un usuario con sudo=true")
    for index, user in enumerate(users):
        item = _expect_dict(user, f"{ctx}.users[{index}]", {"username", "enc_password", "sudo", "groups"})
        username = _expect_str(item.get("username"), f"{ctx}.users[{index}].username")
        if username != "REPLACE_WITH_USERNAME" and not USERNAME_RE.match(username):
            _fail(f"{ctx}.users[{index}].username", "nombre de usuario inválido")
        enc = _expect_str(item.get("enc_password"), f"{ctx}.users[{index}].enc_password")
        if enc != "REPLACE_WITH_YESCRYPT_HASH":
            _fail(f"{ctx}.users[{index}].enc_password", "la plantilla no puede contener hashes reales")
        _expect_bool(item.get("sudo"), f"{ctx}.users[{index}].sudo")
        if "groups" in item:
            groups = _expect_list(item["groups"], f"{ctx}.users[{index}].groups")
            if any(not isinstance(group, str) or not USERNAME_RE.match(group) for group in groups):
                _fail(f"{ctx}.users[{index}].groups", "grupos inválidos")


def _load_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as err:
        raise ValidationError(f"{path}: JSON inválido: {err}") from err


def validate_repository(presets_dir: Path = PRESETS_DIR, disk_dir: Path = DISK_LAYOUTS_DIR,
                        credentials: Path = CREDENTIALS_EXAMPLE) -> list[str]:
    ok: list[str] = []
    preset_files = sorted(presets_dir.glob("*.json"))
    if not preset_files:
        raise ValidationError(f"{presets_dir}: no hay presets")
    for path in preset_files:
        name = path.name
        data = _load_json(path)
        validate_preset(data, str(path))
        lowered = name.lower()
        if "uefi" not in lowered and "bios" not in lowered:
            _fail(str(path), "el nombre debe indicar uefi o bios")
        bootloader = data.get("bootloader_config", {}).get("bootloader")
        if "uefi" in lowered and bootloader != "Systemd-boot":
            _fail(str(path), "preset UEFI debe usar Systemd-boot")
        if "bios" in lowered and bootloader != "Grub":
            _fail(str(path), "preset BIOS debe usar Grub")
        text = path.read_text(encoding="utf-8")
        for forbidden in FORBIDDEN_PRESET_SUBSTRINGS:
            if forbidden in text:
                _fail(str(path), f"cadena prohibida en el preset: {forbidden!r}")
        if set(data.get("services", [])) != REQUIRED_SERVICES:
            _fail(str(path), "la base debe habilitar exactamente NetworkManager.service y bluetooth.service")
        mirror = data.get("mirror_config")
        if not isinstance(mirror, dict) or not mirror.get("custom_servers"):
            _fail(
                str(path),
                "la base debe declarar mirror_config.custom_servers oficiales para dejar mirrorlist válido en el destino",
            )
        if mirror.get("mirror_regions") or mirror.get("optional_repositories") or mirror.get("custom_repositories"):
            _fail(str(path), "mirror_config base solo admite custom_servers oficiales Arch")
        urls = [server.get("url") for server in mirror.get("custom_servers", [])]
        if not urls or any(url not in ARCH_MIRROR_URLS for url in urls):
            _fail(str(path), f"mirror_config.custom_servers solo admite mirrors oficiales Arch: {sorted(ARCH_MIRROR_URLS)}")
        if len(set(urls)) != len(urls):
            _fail(str(path), "mirror_config.custom_servers duplicados")
        app = data.get("app_config", {})
        if app.get("audio_config", {}).get("audio") != "pipewire":
            _fail(str(path), "la base debe usar PipeWire")
        if app.get("bluetooth_config", {}).get("enabled") is not True:
            _fail(str(path), "la base debe habilitar Bluetooth (bluez/bluez-utils)")
        if "kde" in lowered:
            profile = data.get("profile_config", {})
            if profile.get("profile", {}).get("main") != "Desktop":
                _fail(str(path), "preset KDE debe usar profile Desktop/KDE Plasma")
            if profile.get("greeter") != "sddm":
                _fail(str(path), "preset KDE debe usar greeter sddm (tema Zankouria)")
            if not ZANKOURIA_BASE_PACKAGES <= set(data.get("packages", [])):
                _fail(str(path), "preset KDE debe incluir los paquetes Zankouria base, perfiles y branding")
            if not (KDE_APPLET_PACKAGES | KDE_DESKTOP_PACKAGES) <= set(data.get("packages", [])):
                _fail(str(path), "preset KDE debe incluir plasma-nm, bluedevil y apps KDE base (dolphin/kate/konsole/ark)")
            if set(data.get("packages", [])) - (ZANKOURIA_BASE_PACKAGES | KDE_APPLET_PACKAGES | KDE_DESKTOP_PACKAGES):
                _fail(str(path), "preset KDE incluye paquetes no permitidos")
            fonts = app.get("fonts_config", {}).get("fonts", [])
            if "noto-fonts" not in fonts:
                _fail(str(path), "preset KDE debe incluir noto-fonts")
        if "minimal" in lowered:
            profile = data.get("profile_config", {})
            if profile.get("profile", {}).get("main") != "Minimal":
                _fail(str(path), "preset minimal debe usar profile Minimal")
            if "greeter" in profile:
                _fail(str(path), "preset minimal no debe usar greeter")
            if set(data.get("packages", [])) != ZANKOURIA_MINIMAL_PACKAGES:
                _fail(str(path), "preset minimal solo debe incluir zankouria-base, zankouria-cli y zankouria-profiles")
        if "additional-repositories" in data:
            _fail(str(path), "la base no debe habilitar multilib/testing; eso pertenece a perfiles explícitos")
        commands = data.get("custom_commands", [])
        if len(commands) != 1:
            _fail(str(path), "falta el post-install versionado de perfiles/pacman")
        ok.append(f"OK preset {path.name}")
    layout_files = sorted(disk_dir.glob("*.json"))
    if not layout_files:
        raise ValidationError(f"{disk_dir}: no hay plantillas de disco")
    for path in layout_files:
        data = _load_json(path)
        validate_disk_layout(data, path.name)
        lowered = path.name.lower()
        if "uefi" not in lowered and "bios" not in lowered:
            _fail(str(path), "la plantilla debe indicar uefi o bios en el nombre")
        ok.append(f"OK disk-layout {path.name}")
    if credentials.exists():
        validate_credentials_template(_load_json(credentials), str(credentials))
        ok.append(f"OK credentials {credentials.name}")
    else:
        raise ValidationError(f"{credentials}: falta la plantilla de credenciales")
    return ok


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Valida presets Archinstall 4.5 de Zankouria Linux (estático)")
    parser.add_argument("--presets-dir", type=Path, default=PRESETS_DIR)
    parser.add_argument("--disk-layouts-dir", type=Path, default=DISK_LAYOUTS_DIR)
    parser.add_argument("--credentials", type=Path, default=CREDENTIALS_EXAMPLE)
    args = parser.parse_args(argv)
    try:
        for line in validate_repository(args.presets_dir, args.disk_layouts_dir, args.credentials):
            print(line)
    except ValidationError as err:
        print(f"FAIL {err}", file=sys.stderr)
        return 1
    print("Validación Archinstall correcta (estática; sin ejecutar archinstall ni tocar discos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
