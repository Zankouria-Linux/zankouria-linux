#!/usr/bin/env python3
"""Static checks for the Zankouria ISO boot entries and Archiso substitutions.

The test combines the installed archiso releng profile with the repository
overlay, applies the same placeholders that mkarchiso substitutes, and checks
the rendered entries. If ZANKOURIA_ISO is set, it also inspects the generated
ISO's GPT, El Torito catalog and EFI system partition. It never builds an ISO.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import os
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
import uuid
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROFILE = ROOT / "iso" / "profile"
RELENG = Path(os.environ.get("ARCHISO_RELENG", "/usr/share/archiso/configs/releng"))
SOURCE_DATE_EPOCH = int(os.environ.get("SOURCE_DATE_EPOCH", "1797244876"))
ISO_PATH = os.environ.get("ZANKOURIA_ISO")
ESP_TYPE_GUID = uuid.UUID("c12a7328-f81f-11d2-ba4b-00a0c93ec93b")


def assignment(text: str, name: str) -> str:
    match = re.search(rf"^\s*{re.escape(name)}=['\"]([^'\"]*)['\"]", text, re.MULTILINE)
    return match.group(1) if match else ""


def shell_array(text: str, name: str) -> list[str]:
    match = re.search(rf"^\s*{re.escape(name)}=\((.*?)\)", text, re.MULTILINE | re.DOTALL)
    return re.findall(r"['\"]([^'\"]+)['\"]", match.group(1)) if match else []


def iso_uuid() -> str:
    # Same format and UTC basis as mkarchiso.
    return dt.datetime.fromtimestamp(SOURCE_DATE_EPOCH, dt.timezone.utc).strftime(
        "%Y-%m-%d-%H-%M-%S-00"
    )


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def gpt_partitions(archive: Path) -> list[dict[str, object]]:
    with archive.open("rb") as handle:
        handle.seek(512)
        header = handle.read(512)
        if header[:8] != b"EFI PART":
            raise AssertionError("GPT header not found at LBA 1")
        header_size = struct.unpack_from("<I", header, 12)[0]
        if not 92 <= header_size <= len(header):
            raise AssertionError(f"unexpected GPT header size: {header_size}")
        expected_crc = struct.unpack_from("<I", header, 16)[0]
        crc_data = bytearray(header[:header_size])
        crc_data[16:20] = b"\0\0\0\0"
        if zlib.crc32(crc_data) & 0xFFFFFFFF != expected_crc:
            raise AssertionError("GPT header CRC mismatch")
        current_lba, backup_lba = struct.unpack_from("<QQ", header, 24)
        entry_lba, entry_count, entry_size, entry_crc = struct.unpack_from(
            "<QIII", header, 72
        )
        if current_lba != 1:
            raise AssertionError(f"unexpected GPT current LBA: {current_lba}")
        if entry_size < 128 or entry_count == 0:
            raise AssertionError("invalid GPT partition entry array")
        archive_size = archive.stat().st_size
        sectors = archive_size // 512
        if not 0 <= backup_lba < sectors:
            raise AssertionError(f"GPT backup LBA outside image: {backup_lba}")
        if entry_lba * 512 + entry_count * entry_size > archive_size:
            raise AssertionError("GPT partition entry array outside image")
        handle.seek(entry_lba * 512)
        entries = handle.read(entry_count * entry_size)
        if len(entries) != entry_count * entry_size:
            raise AssertionError("truncated GPT partition entry array")
        if zlib.crc32(entries) & 0xFFFFFFFF != entry_crc:
            raise AssertionError("GPT partition entry array CRC mismatch")

        partitions: list[dict[str, object]] = []
        for index in range(entry_count):
            raw = entries[index * entry_size : (index + 1) * entry_size]
            if raw[:16] == b"\0" * 16:
                continue
            first_lba, last_lba, flags = struct.unpack_from("<QQQ", raw, 32)
            if first_lba > last_lba or last_lba >= sectors:
                raise AssertionError(f"GPT partition {index + 1} outside image")
            partitions.append(
                {
                    "index": index + 1,
                    "name": raw[56:128].decode("utf-16le", "replace").rstrip("\0"),
                    "type_guid": uuid.UUID(bytes_le=raw[:16]),
                    "unique_guid": uuid.UUID(bytes_le=raw[16:32]),
                    "first_lba": first_lba,
                    "last_lba": last_lba,
                    "sectors": last_lba - first_lba + 1,
                    "flags": flags,
                }
            )
    if not partitions:
        raise AssertionError("GPT contains no partitions")
    return partitions


def copy_range(source: Path, destination: Path, offset: int, length: int) -> None:
    with source.open("rb") as src, destination.open("wb") as dst:
        src.seek(offset)
        remaining = length
        while remaining:
            chunk = src.read(min(1024 * 1024, remaining))
            if not chunk:
                raise AssertionError("unexpected end of ISO while extracting ESP")
            dst.write(chunk)
            remaining -= len(chunk)


def el_torito_entries(archive: Path) -> list[dict[str, object]]:
    with archive.open("rb") as handle:
        handle.seek(17 * 2048)
        descriptor = handle.read(2048)
        if (
            descriptor[0] != 0
            or descriptor[1:6] != b"CD001"
            or descriptor[7:39].rstrip(b"\0") != b"EL TORITO SPECIFICATION"
        ):
            raise AssertionError("El Torito boot record volume descriptor not found")
        catalog_lba = struct.unpack_from("<I", descriptor, 71)[0]
        handle.seek(catalog_lba * 2048)
        catalog = handle.read(2048)

    if len(catalog) < 64:
        raise AssertionError("El Torito boot catalog is truncated")
    validation = catalog[:32]
    if validation[0] != 0x01:
        raise AssertionError("invalid El Torito validation entry")
    if sum(struct.unpack_from("<16H", validation, 0)) & 0xFFFF:
        raise AssertionError("El Torito validation entry checksum mismatch")

    def parse_entry(raw: bytes, platform: int) -> dict[str, object]:
        (
            boot_indicator,
            media_type,
            load_segment,
            system_type,
            _unused,
            sector_count,
            load_rba,
        ) = struct.unpack_from("<BBHBBHI", raw, 0)
        return {
            "platform": platform,
            "platform_name": {0x00: "BIOS", 0xEF: "UEFI"}.get(
                platform, f"0x{platform:02x}"
            ),
            "boot_indicator": boot_indicator,
            "media_type": media_type,
            "load_segment": load_segment,
            "system_type": system_type,
            "sector_count": sector_count,
            "load_rba": load_rba,
        }

    entries = [parse_entry(catalog[0x20:0x40], validation[1])]
    offset = 0x40
    while offset + 32 <= len(catalog):
        chunk = catalog[offset : offset + 32]
        if chunk == b"\0" * 32:
            break
        if chunk[0] in (0x90, 0x91):
            platform = chunk[1]
            count = struct.unpack_from("<H", chunk, 2)[0]
            offset += 32
            for _ in range(count):
                if offset + 32 > len(catalog):
                    raise AssertionError("truncated El Torito branch entry")
                entries.append(parse_entry(catalog[offset : offset + 32], platform))
                offset += 32
            continue
        entries.append(parse_entry(chunk, validation[1]))
        offset += 32
    return entries


class BootEntryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.profiledef = (PROFILE / "profiledef.sh").read_text(encoding="utf-8")
        cls.iso_label = assignment(cls.profiledef, "iso_label")
        cls.install_dir = assignment(cls.profiledef, "install_dir")
        cls.arch = assignment(cls.profiledef, "arch")
        cls.kernel_params = assignment(cls.profiledef, f"kernel_params_{cls.arch}")
        cls.uuid = iso_uuid()

        if not RELENG.is_dir():
            raise unittest.SkipTest(
                f"Archiso releng profile not found at {RELENG}; set ARCHISO_RELENG"
            )

        cls.tmp = tempfile.TemporaryDirectory(prefix="zankouria-iso-static-")
        cls.combined = Path(cls.tmp.name) / "profile"
        # Copiar solo los árboles de arranque de releng; el perfil completo contiene
        # symlinks colgantes en airootfs que no son relevantes para este test.
        shutil.copytree(RELENG / "syslinux", cls.combined / "syslinux")
        shutil.copytree(RELENG / "efiboot", cls.combined / "efiboot")
        for subdir in ("syslinux", "efiboot"):
            if (PROFILE / subdir).exists():
                shutil.copytree(PROFILE / subdir, cls.combined / subdir, dirs_exist_ok=True)

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "tmp"):
            cls.tmp.cleanup()

    def substitute(self, text: str, kernel_params: str | None = None) -> str:
        params = self.kernel_params if kernel_params is None else kernel_params
        return (
            text.replace("%ARCHISO_LABEL%", self.iso_label)
            .replace("%ARCHISO_UUID%", self.uuid)
            .replace("%INSTALL_DIR%", self.install_dir)
            .replace("%ARCH%", self.arch)
            .replace("%KERNEL_PARAMS%", params)
        )

    def rendered_tree(self, kernel_params: str | None = None) -> dict[str, str]:
        rendered: dict[str, str] = {}
        for rel in (
            "syslinux/syslinux.cfg",
            "syslinux/archiso_sys.cfg",
            "syslinux/archiso_head.cfg",
            "syslinux/archiso_tail.cfg",
            "syslinux/archiso_sys-linux.cfg",
        ):
            path = self.combined / rel
            if path.exists():
                rendered[rel] = self.substitute(path.read_text(encoding="utf-8"), kernel_params)
        for path in sorted((self.combined / "efiboot" / "loader" / "entries").glob("*.conf")):
            rendered[f"efiboot/loader/entries/{path.name}"] = self.substitute(
                path.read_text(encoding="utf-8"), kernel_params
            )
        loader = self.combined / "efiboot" / "loader" / "loader.conf"
        if loader.exists():
            rendered["efiboot/loader/loader.conf"] = self.substitute(
                loader.read_text(encoding="utf-8"), kernel_params
            )
        return rendered

    @staticmethod
    def options(block: str, prefix: str) -> list[str]:
        line = next(line for line in block.splitlines() if line.startswith(prefix))
        return line[len(prefix) :].split()

    def test_placeholders_and_uuid_mapping(self) -> None:
        self.assertEqual(self.substitute("%ARCHISO_LABEL%"), self.iso_label)
        self.assertEqual(self.substitute("%ARCHISO_UUID%"), self.uuid)
        self.assertEqual(self.substitute("%INSTALL_DIR%"), self.install_dir)
        self.assertEqual(self.substitute("%ARCH%"), self.arch)
        self.assertEqual(self.substitute("%KERNEL_PARAMS%", "a=1 b=2"), "a=1 b=2")
        self.assertRegex(self.uuid, r"^\d{4}-\d{2}-\d{2}-\d{2}-\d{2}-\d{2}-00$")

    def test_templates_and_releng_preservation(self) -> None:
        for rel in (
            "syslinux/archiso_sys-linux.cfg",
            "efiboot/loader/entries/01-archiso-linux.conf",
            "efiboot/loader/entries/02-archiso-speech-linux.conf",
            "efiboot/loader/entries/04-archiso-debug-linux.conf",
        ):
            text = (PROFILE / rel).read_text(encoding="utf-8")
            for token in ("%ARCHISO_UUID%", "%INSTALL_DIR%", "%ARCH%", "%KERNEL_PARAMS%"):
                self.assertIn(token, text, rel)
            self.assertNotIn("archisolabel=", text, rel)

        original = {
            p.relative_to(RELENG)
            for p in RELENG.rglob("*")
            if p.is_file() and (p.parent.name in {"syslinux", "entries"} or p.name == "loader.conf")
        }
        for rel in original:
            self.assertTrue((self.combined / rel).exists(), f"releng entry lost: {rel}")

        self.assertTrue((self.combined / "efiboot/loader/entries/03-archiso-memtest86+x64.conf").exists())
        self.assertTrue((self.combined / "efiboot/loader/entries/03-archiso-memtest86+IA32.conf").exists())

    def test_rendered_entries(self) -> None:
        for case, params in (
            ("actual", self.kernel_params),
            ("synthetic", "test.param=1 another.param=2"),
        ):
            rendered = self.rendered_tree(params)
            for rel, text in rendered.items():
                self.assertNotRegex(text, r"%[A-Z0-9_]+%", f"{case}: unresolved placeholder in {rel}")
                self.assertNotIn("archisolabel=", text, f"{case}: archisolabel in {rel}")

            bios = rendered["syslinux/archiso_sys-linux.cfg"]
            labels = re.findall(r"^LABEL (\S+)", bios, re.MULTILINE)
            self.assertEqual(labels, ["arch", "archspeech", "archdebug"])
            blocks = re.split(r"(?m)^LABEL ", bios)[1:]
            by_label = {block.splitlines()[0].strip(): block for block in blocks}
            for label in ("arch", "archspeech", "archdebug"):
                block = by_label[label]
                self.assertIn(f"LINUX /{self.install_dir}/boot/{self.arch}/vmlinuz-linux", block)
                self.assertIn(
                    f"INITRD /{self.install_dir}/boot/{self.arch}/initramfs-linux.img", block
                )
                opts = self.options(block, "APPEND ")
                self.assertIn(f"archisobasedir={self.install_dir}", opts)
                self.assertIn(f"archisosearchuuid={self.uuid}", opts)
                self.assertNotIn("archisolabel", opts)
                self.assertNotIn("%KERNEL_PARAMS%", block)
                if params:
                    self.assertEqual(block.count(params), 1, f"{case}: KERNEL_PARAMS lost in {label}")

            self.assertNotIn("console=ttyS0", by_label["arch"])
            self.assertNotIn("console=ttyS0", by_label["archspeech"])
            self.assertNotIn("console=tty0", by_label["arch"])
            self.assertNotIn("console=tty0", by_label["archspeech"])
            debug = by_label["archdebug"]
            self.assertEqual(debug.count("console=ttyS0,115200"), 1)
            self.assertEqual(debug.count("console=tty0"), 1)
            self.assertLess(debug.index("console=ttyS0,115200"), debug.index("console=tty0"))
            self.assertRegex(rendered["syslinux/archiso_sys.cfg"], r"(?m)^DEFAULT arch$")

            entries = {
                name: text
                for name, text in rendered.items()
                if name.startswith("efiboot/loader/entries/") and name.endswith(".conf")
            }
            for name in (
                "01-archiso-linux.conf",
                "02-archiso-speech-linux.conf",
                "04-archiso-debug-linux.conf",
            ):
                self.assertIn(f"efiboot/loader/entries/{name}", entries)
                block = entries[f"efiboot/loader/entries/{name}"]
                self.assertIn(
                    f"linux    /{self.install_dir}/boot/{self.arch}/vmlinuz-linux", block
                )
                self.assertIn(
                    f"initrd   /{self.install_dir}/boot/{self.arch}/initramfs-linux.img", block
                )
                opts = self.options(block, "options  ")
                self.assertIn(f"archisobasedir={self.install_dir}", opts)
                self.assertIn(f"archisosearchuuid={self.uuid}", opts)
                self.assertNotIn("archisolabel", opts)
                if params:
                    self.assertEqual(block.count(params), 1, f"{case}: KERNEL_PARAMS lost in {name}")

            normal = entries["efiboot/loader/entries/01-archiso-linux.conf"]
            speech = entries["efiboot/loader/entries/02-archiso-speech-linux.conf"]
            debug_uefi = entries["efiboot/loader/entries/04-archiso-debug-linux.conf"]
            self.assertNotIn("console=ttyS0", normal)
            self.assertNotIn("console=ttyS0", speech)
            self.assertEqual(debug_uefi.count("console=ttyS0,115200"), 1)
            self.assertEqual(debug_uefi.count("console=tty0"), 1)
            self.assertLess(
                debug_uefi.index("console=ttyS0,115200"), debug_uefi.index("console=tty0")
            )

            # systemd-boot sort-key uniqueness applies to entries usable on x86_64.
            keys: list[str] = []
            for name, block in entries.items():
                arch_match = re.search(r"^architecture\s+(\S+)", block, re.MULTILINE)
                if arch_match and arch_match.group(1) != "x64":
                    continue
                key_match = re.search(r"^sort-key\s+(\S+)", block, re.MULTILINE)
                if key_match:
                    keys.append(key_match.group(1))
            self.assertEqual(len(keys), len(set(keys)), f"{case}: duplicate sort-key {keys}")
            self.assertEqual(
                len(re.findall(r"(?m)^title\s+", entries["efiboot/loader/entries/01-archiso-linux.conf"])),
                1,
            )
            self.assertRegex(
                rendered["efiboot/loader/loader.conf"],
                r"(?m)^default 01-archiso-linux\.conf$",
            )

    def test_profiledef_bootmodes(self) -> None:
        modes = shell_array(self.profiledef, "bootmodes")
        self.assertIn("bios.syslinux", modes)
        self.assertIn("uefi.systemd-boot", modes)
        self.assertEqual(len(modes), len(set(modes)), f"duplicate bootmodes: {modes}")
        self.assertLess(
            modes.index("bios.syslinux"),
            modes.index("uefi.systemd-boot"),
            "bios.syslinux must precede uefi.systemd-boot for mkarchiso 92-1",
        )
        self.assertFalse(
            {"uefi.systemd-boot", "uefi.grub"} <= set(modes),
            "systemd-boot and GRUB cannot both be UEFI bootloaders",
        )
        supported = {"bios.syslinux", "uefi.systemd-boot", "uefi.grub"}
        self.assertEqual(
            [mode for mode in modes if mode not in supported],
            [],
            f"obsolete or unknown bootmodes: {modes}",
        )

    def test_systemd_boot_requirements(self) -> None:
        packages = set(
            (PROFILE / "packages.x86_64").read_text(encoding="utf-8").splitlines()
        )
        for package in ("systemd", "linux", "mkinitcpio", "mkinitcpio-archiso"):
            self.assertIn(package, packages)
        self.assertEqual(self.arch, "x86_64")
        self.assertTrue((PROFILE / "efiboot/loader/loader.conf").is_file())
        entries_dir = PROFILE / "efiboot/loader/entries"
        self.assertTrue(entries_dir.is_dir())
        self.assertTrue(list(entries_dir.glob("*.conf")))
        for name in (
            "01-archiso-linux.conf",
            "02-archiso-speech-linux.conf",
            "04-archiso-debug-linux.conf",
        ):
            self.assertTrue((entries_dir / name).is_file(), name)

    def test_live_firmware_and_microcode_packages(self) -> None:
        packages = (PROFILE / "packages.x86_64").read_text(encoding="utf-8").splitlines()
        # La ISO live debe arrancar en hardware Intel y AMD genéricos; ambos
        # microcódigos y linux-firmware son datos de firmware, no drivers GPU
        # propietarios. El sistema instalado elige microcódigo según CPU.
        for package in ("linux-firmware", "intel-ucode", "amd-ucode"):
            self.assertIn(package, packages)
        self.assertNotIn("linux-firmware-intel", packages)

    def test_script_does_not_rewrite_console(self) -> None:
        script = (ROOT / "scripts" / "iso-build-inner.sh").read_text(encoding="utf-8")
        self.assertNotIn("console=ttyS0", script)
        self.assertNotIn("archisolabel=ZANKOURIA_0_1", script)

    def test_iso_uuid_marker_when_requested(self) -> None:
        if not ISO_PATH:
            self.skipTest("set ZANKOURIA_ISO to verify the generated ISO marker")
        archive = Path(ISO_PATH)
        self.assertTrue(archive.exists(), archive)
        listing = subprocess.check_output(
            ["bsdtar", "-tf", str(archive)], text=True
        ).splitlines()
        self.assertIn(f"boot/{self.uuid}.uuid", listing)

    def test_generated_iso_uefi_layout_when_requested(self) -> None:
        if not ISO_PATH:
            self.skipTest("set ZANKOURIA_ISO to verify GPT/ESP layout")
        archive = Path(ISO_PATH)
        self.assertTrue(archive.exists(), archive)

        partitions = gpt_partitions(archive)
        esp_partitions = [p for p in partitions if p["type_guid"] == ESP_TYPE_GUID]
        self.assertEqual(len(esp_partitions), 1, f"GPT partitions: {partitions}")
        esp = esp_partitions[0]
        offset = int(esp["first_lba"]) * 512
        length = int(esp["sectors"]) * 512

        listing = subprocess.check_output(["bsdtar", "-tf", str(archive)], text=True)
        iso_paths = [path for path in listing.splitlines() if path]
        self.assertIn(f"boot/{self.uuid}.uuid", iso_paths)
        iso_by_lower = {path.lower(): path for path in iso_paths}

        with tempfile.TemporaryDirectory(prefix="zankouria-iso-uefi-") as tmp_name:
            tmp = Path(tmp_name)
            esp_image = tmp / "esp.img"
            copy_range(archive, esp_image, offset, length)
            try:
                mdir = subprocess.check_output(
                    ["mdir", "-i", str(esp_image), "-/", "-b", "::/"],
                    text=True,
                    stderr=subprocess.STDOUT,
                )
            except subprocess.CalledProcessError as exc:
                self.fail(f"ESP is not readable as FAT: {exc.output}")
            esp_files = sorted(
                line[3:]
                for line in mdir.splitlines()
                if line.startswith("::/") and not line.endswith("/")
            )
            self.assertTrue(esp_files, "ESP contains no files")
            esp_by_lower = {path.lower(): path for path in esp_files}

            required = (
                "EFI/BOOT/BOOTX64.EFI",
                "loader/loader.conf",
                "loader/entries/01-archiso-linux.conf",
                "loader/entries/02-archiso-speech-linux.conf",
                "loader/entries/04-archiso-debug-linux.conf",
                f"{self.install_dir}/boot/{self.arch}/vmlinuz-linux",
                f"{self.install_dir}/boot/{self.arch}/initramfs-linux.img",
            )
            for path in required:
                self.assertIn(path.lower(), esp_by_lower, f"missing {path} in ESP")

            iso_entries = [
                path
                for path in iso_paths
                if path.startswith("loader/entries/") and path.endswith(".conf")
            ]
            for path in iso_entries:
                self.assertIn(path.lower(), esp_by_lower, f"missing {path} in ESP")

            esp_dir = tmp / "esp"
            iso_dir = tmp / "iso"
            esp_dir.mkdir()
            iso_dir.mkdir()
            for path in esp_files:
                destination = esp_dir / path
                destination.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(
                    ["mcopy", "-i", str(esp_image), f"::/{path}", str(destination)],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            iso_extract: list[str] = []
            for path in esp_files:
                iso_path = iso_by_lower.get(path.lower())
                self.assertIsNotNone(iso_path, f"ESP file missing from ISO: {path}")
                iso_extract.append(str(iso_path))
            subprocess.run(
                ["bsdtar", "-xf", str(archive), "-C", str(iso_dir), *iso_extract],
                check=True,
                capture_output=True,
                text=True,
            )
            for path, iso_path in zip(esp_files, iso_extract):
                self.assertEqual(
                    sha256(esp_dir / path),
                    sha256(iso_dir / iso_path),
                    f"ESP file differs from ISO: {path}",
                )

            loader_conf = (esp_dir / "loader/loader.conf").read_text(encoding="utf-8")
            self.assertRegex(loader_conf, r"(?m)^default\s+01-archiso-linux\.conf$")
            for name in (
                "01-archiso-linux.conf",
                "02-archiso-speech-linux.conf",
                "04-archiso-debug-linux.conf",
            ):
                actual = esp_by_lower[f"loader/entries/{name}".lower()]
                text = (esp_dir / actual).read_text(encoding="utf-8")
                self.assertIn(
                    f"linux    /{self.install_dir}/boot/{self.arch}/vmlinuz-linux", text
                )
                self.assertIn(
                    f"initrd   /{self.install_dir}/boot/{self.arch}/initramfs-linux.img", text
                )
                self.assertIn(f"archisosearchuuid={self.uuid}", text)

    def test_generated_iso_uefi_eltorito_when_requested(self) -> None:
        if not ISO_PATH:
            self.skipTest("set ZANKOURIA_ISO to verify the El Torito UEFI entry")
        archive = Path(ISO_PATH)
        self.assertTrue(archive.exists(), archive)

        partitions = gpt_partitions(archive)
        esp_partitions = [p for p in partitions if p["type_guid"] == ESP_TYPE_GUID]
        self.assertEqual(len(esp_partitions), 1, f"GPT partitions: {partitions}")
        esp_offset = int(esp_partitions[0]["first_lba"]) * 512
        self.assertEqual(esp_offset % 2048, 0, "ESP is not aligned to El Torito blocks")
        esp_block = esp_offset // 2048

        entries = el_torito_entries(archive)
        bios = [entry for entry in entries if entry["platform"] == 0x00]
        uefi = [entry for entry in entries if entry["platform"] == 0xEF]
        self.assertTrue(bios, f"missing BIOS El Torito entry: {entries}")
        self.assertTrue(
            uefi,
            f"missing UEFI (platform 0xEF) El Torito entry; catalog only has: {entries}",
        )
        self.assertTrue(
            any(
                entry["media_type"] == 0
                and entry["boot_indicator"] == 0x88
                and entry["load_rba"] == esp_block
                for entry in uefi
            ),
            "UEFI El Torito entry does not reference appended ESP "
            f"at LBA {esp_block}: {uefi}",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
