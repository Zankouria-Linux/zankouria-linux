# Integración Archinstall 4.5 para Zankouria Linux

Configuración nativa de **Archinstall 4.5** para instalar la Base de Zankouria
Linux (KDE Plasma + SDDM + NetworkManager + Bluetooth + hardware base +
`zankouria-profiles`) sin parchear Archinstall ni usar forks. No hay
operaciones destructivas en los presets: el disco se selecciona en la TUI de
Archinstall con confirmación.

- Guía de usuario: [docs/INSTALLATION.md](../../docs/INSTALLATION.md)
- Referencia técnica y auditoría: [docs/ARCHINSTALL.md](../../docs/ARCHINSTALL.md)
- Versión fijada: `archinstall` 4.5-1 (Arch `extra`, 2026-09-29, tag upstream
  `4.5`, commit `78982a624824aa415f59bf88c515676a589e3c55`).
- En la ISO live los archivos se copian a `/usr/share/zankouria/archinstall/`
  por la integración de Agente 5; el launcher los invoca con `--config`.

## Archivos

| Ruta | Uso |
|---|---|
| `presets/zankouria-base-kde-uefi.json` | UEFI (`Systemd-boot`) + KDE Plasma + SDDM + branding + Firefox predeterminado + NetworkManager/`plasma-nm` + Bluetooth/`bluedevil` + `zankouria-profiles` |
| `presets/zankouria-base-kde-bios.json` | BIOS (`Grub`) + KDE Plasma + SDDM + branding + Firefox predeterminado + NetworkManager/`plasma-nm` + Bluetooth/`bluedevil` + `zankouria-profiles` |
| `presets/zankouria-minimal-uefi.json` | UEFI mínimo: base + `zankouria-base` + `zankouria-cli` + `zankouria-profiles` + `firefox`, sin escritorio |
| `presets/zankouria-minimal-bios.json` | BIOS mínimo: base + `zankouria-base` + `zankouria-cli` + `zankouria-profiles` + `firefox`, sin escritorio |
| `disk-layouts/uefi-gpt-ext4.json` | Plantilla destructiva UEFI GPT (ESP 1 GiB con flags `["esp", "boot"]` + raíz ext4 30 GiB), dispositivo `/dev/CHANGE_ME` |
| `disk-layouts/bios-mbr-ext4.json` | Plantilla destructiva BIOS MBR (raíz ext4 30 GiB con flag `boot`), dispositivo `/dev/CHANGE_ME` |
| `credentials.example.json` | Plantilla `--creds` con placeholders (sin contraseñas ni hashes reales) |
| `post-install/apply-system-config.py` | Script post-install embebido en `custom_commands` (pacman destino, selección pendiente JSON, avisos); copia auditada en la ISO |
| `validate.py` | Validación estática; no ejecuta Archinstall, pacman ni toca discos |

## Uso rápido

En el live (root o con la elevación interactiva que configure Agente 10),
usando la copia de la ISO en `/usr/share/zankouria/archinstall/`:

```bash
# UEFI
archinstall --config /usr/share/zankouria/archinstall/presets/zankouria-base-kde-uefi.json

# BIOS
archinstall --config /usr/share/zankouria/archinstall/presets/zankouria-base-kde-bios.json
```

El preset no incluye disco ni credenciales: completa ambos en la TUI y confirma
el resumen. No uses `--silent` sin revisar antes disco y credenciales. Los
presets instalan una base FOSS-first con excepciones de firmware/microcódigo
documentadas (ver `docs/FOSS_POLICY.md` en el repositorio; sin `multilib`, sin
NVIDIA propietario, sin perfiles AI/ML/Data Engineering/Local LLM/Gaming ni
add-ons GPU). Los perfiles
opcionales quedan disponibles en `/usr/share/zankouria/profiles/` (paquete
`zankouria-profiles`) y se planifican/instalan después con la CLI `zankouria`.
El instalador solo deja `/etc/zankouria/profile-selection.json` con
`status: "empty"` y `profiles: []`, más el aviso legado
`/etc/zankouria/perfiles-pendientes.txt`.

## Comportamiento verificado de Archinstall 4.5

- **Microcódigo**: `Installer._get_microcode()` detecta CPU (`GenuineIntel` /
  `AuthenticAMD`) y solo añade `intel-ucode` o `amd-ucode` si no es VM; en VM
  no instala microcódigo (pertenece al host). `mkinitcpio` incluye el hook
  `microcode` y el initramfs combinado lleva el microcódigo; systemd-boot/GRUB
  no necesitan `initrd` separado. Los presets no listan paquetes de
  microcódigo.
- **Red/Bluetooth**: `network_config.type = "nm"` instala `networkmanager` y
  `wpa_supplicant` (sin `iwd`) y el preset añade `plasma-nm`;
  `bluetooth_config.enabled = true` instala `bluez`/`bluez-utils` y el preset
  añade `bluedevil`. `services` habilita exactamente `NetworkManager.service`
  y `bluetooth.service`.
- **Repositorio y mirrorlist destino**: los presets no declaran
  `mirror_config` (el paquete `pacman-mirrorlist` ya deja servidores oficiales
  activos y `custom_servers` los duplicaría). Archinstall copia el
  `/etc/pacman.conf` live al destino. El post-install retira la sección
  `[zankouria]` `file://` del live, deduplica `Server` idénticos en
  `/etc/pacman.d/mirrorlist` preservando orden y primera aparición, exige
  `[options]`/`[core]`/`[extra]` con mirrorlist válido y `SigLevel` estricto,
  rechaza repos no permitidos/claves dev y deja `/etc/zankouria/repo-status.txt`.
  Los paquetes Zankouria instalados desde el repo local live permanecen
  instalados; no se inventa URL de repo producción (ZK-030 pendiente).
- **Firefox predeterminado**: los cuatro presets instalan `firefox` (`MPL-2.0`,
  FOSS); el post-install verifica `firefox.desktop` y escribe las asociaciones
  HTTP/HTTPS/text/html con `firefox.desktop` en `/etc/xdg/mimeapps.list`,
  `/etc/skel/.config/mimeapps.list` y `/etc/xdg/kdeglobals`, además de fusionar
  `/home/*/.config/mimeapps.list` existentes.
- **Ownership de `.config` del usuario**: el post-install resuelve los usuarios
  desde `/etc/passwd` del destino (o `--user`), crea/ajusta `.config` y
  `mimeapps.list`/`kdeglobals`/`plasmarc` con el UID/GID del usuario y modos
  seguros (`.config` 0755/0700, archivos 0644) para que KDE pueda escribir en
  el primer arranque; falla cerrado si falta el usuario, el passwd, un UID/GID
  válido o si hay symlinks, sin tocar homes ajenos ni `/home` entero.
- **Selección pendiente**: JSON canónico `/etc/zankouria/profile-selection.json`
  del contrato v1.0 de Agente 1/8; nunca instala perfiles automáticamente.

## Validación

```bash
python3 installer/archinstall/validate.py
python3 -m unittest discover -s tests/ci -p 'test_archinstall*.py' -v
```

La validación es estática y incluye pruebas del script post-install con raíces
temporales (sin tocar `/etc` real ni discos). Si Archinstall 4.5 real está
instalado (p. ej. contenedor Arch), las pruebas parsean los presets con
`ArchConfig.from_config`. No se ha ejecutado una instalación real a disco en
este cambio; QEMU end-to-end corresponde a Agente 11. Ver limitaciones y
dependencias en `docs/ARCHINSTALL.md`.
