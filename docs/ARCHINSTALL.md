# Integración de Archinstall 4.5 en Zankouria Linux

Referencia técnica de la integración versionada en
`installer/archinstall/`. La guía de uso está en [INSTALLATION.md](INSTALLATION.md).

## Estado y decisión

- **Archinstall** es la ruta de instalación de referencia y el instalador
  avanzado de Zankouria. Usa su formato nativo (`--config`, `--creds`), su TUI
  y `custom_commands`, sin parchear Archinstall ni depender de forks.
- **Calamares** es la ruta gráfica alternativa experimental ya integrada en la
  ISO live: paquete `zankouria-calamares` 3.4.3-1 (`provides=('calamares')`) y
  configuración `zankouria-calamares-config` en `/etc/calamares`; ver
  [LIVE_ISO.md](LIVE_ISO.md). No se declara instalable ni validado end-to-end
  hasta tener una instalación real desechable y comparación de equivalencia con
  Archinstall; tampoco se presenta como opción exclusiva. Este documento describe la ruta
  Archinstall y no declara 0.1 finalizada ni ISO de producción.
- Versión objetivo fijada: **Archinstall 4.5** (`archinstall` 4.5-1 en `extra`,
  build 2026-09-29; tag upstream `4.5`, commit
  `78982a624824aa415f59bf88c515676a589e3c55`). Los modelos reales de 4.5 se
  verificaron en la fuente del tag y en el paquete oficial descargado del
  mirror Arch (`archinstall-4.5-1-any.pkg.tar.zst`).
- En la ISO live, `scripts/iso-build-inner.sh` copia `installer/archinstall/`
  a `/usr/share/zankouria/archinstall/` y el launcher
  `/usr/local/bin/zankouria-archinstall` detecta UEFI/BIOS y lanza la TUI con
  el preset correspondiente (nunca `--silent`, nunca automáticamente). La
  elevación del live usa la regla exacta de
  `/etc/sudoers.d/10-zankouria-live` descrita en
  [LIVE_SECURITY.md](LIVE_SECURITY.md); el comando directo documentado abajo
  usa `archinstall --config`.
- **Corrección UEFI tras QEMU real**: la plantilla `uefi-gpt-ext4.json` usaba
  `flags: ["boot"]`; Archinstall 4.5 creaba el GPT EFI pero
  `PartitionModification.is_efi()` (que exige `PartitionFlag.ESP`) no la
  detectaba y fallaba systemd-boot con `Could not detect EFI system
  partition`. Corregido a `flags: ["esp", "boot"]`; la evidencia QEMU
  experimental 4/4 del ciclo previo (ISO no pública) cubrió UEFI y BIOS con
  Archinstall 4.5 y Calamares 3.4.3 sobre la ISO experimental de referencia `8890e149…`.
  La validación física Live inicial reportó Bluetooth FAIL y Firefox ausente, corregidos en
  la rama integrada (Firefox en los cuatro presets y asociaciones por defecto) pendiente de
  rebuild/revalidación. No se declara 0.1 finalizada ni release (0.1 NO-GO por C-01).

## Auditoría del estado inicial (main `0fe7f4f9`)

Lo que existía en main antes de esta integración:

| Área | Estado observado |
|---|---|
| Presets Archinstall | Cuatro JSON 4.5 guiados (`base-kde-{uefi,bios}`, `minimal-{uefi,bios}`), plantillas destructivas separadas, `credentials.example.json`, `validate.py` y tests estáticos |
| ISO live | `archinstall` estaba en `iso/profile/packages.x86_64`; los presets no se copiaban aún a la ISO; `/etc/pacman.conf` live apuntaba a `[zankouria] file:///opt/zankouria/repo/$arch` con clave dev |
| Perfiles | `profiles/` v1.0 en `zankouria-packages`; el paquete `zankouria-profiles` instala catálogo en `/usr/share/zankouria/profiles/` |
| Base/hardware | `zankouria-base` sin dependencias hardware en el main inicial; la integración actual añade `networkmanager`, `wpa_supplicant`, `bluez`, `bluez-utils`, `plasma-nm`, `bluedevil`, `linux-firmware` y helpers de microcódigo |
| Instalación real | Sin evidencia end-to-end en el estado inicial; la evidencia QEMU 4/4 BIOS/UEFI experimental (ISO no pública `8890e149…`) cubrió instalación y primer arranque; la validación física Live inicial detectó Bluetooth FAIL y Firefox ausente, corregidos en la rama integrada pendiente de rebuild/revalidación |
| Calamares | Ruta legada retirada; la ruta gráfica alternativa se integra con `zankouria-calamares` 3.4.3-1 (`provides=('calamares')`) y `zankouria-calamares-config` |

## Formato real de Archinstall 4.5

Fuente verificada: repositorio `archlinux/archinstall` tag `4.5`
(`archinstall/lib/args.py::ArchConfig.from_config`, `models/*.py`,
`scripts/guided.py`, `installer.py`, `pacman/config.py`, `hardware.py`) y
paquete `archinstall-4.5-1-any.pkg.tar.zst` (sha256
`26add2c1d6a1d7cd5c1a785f9a41ea67315fbd1771f8965e9bb22d5b7b2b67be`).

Claves usadas por los presets, parseadas con `ArchConfig.from_config`:

- `version: "4.5"`, `script: "guided"`, `hostname`, `kernels`, `timezone`,
  `ntp`, `locale_config` (`kb_layout`, `sys_lang`, `sys_enc`, `console_font`).
- `bootloader_config`: `bootloader` ∈ `Systemd-boot`, `Grub`, `Efistub`,
  `Limine`, `Refind`; `uki`, `removable`, `plymouth` opcional.
- `network_config`: `type` ∈ `iso`, `nm`, `nm_iwd`, `iwd`, `manual`; el base
  Zankouria usa solo `nm`.
- `mirror_config`: los presets **no** lo declaran. El paquete Arch
  `pacman-mirrorlist 20260610-1` instala `/etc/pacman.d/mirrorlist` con
  servidores oficiales activos (fastly, geo, etc.) en live y destino. Si se
  declara `mirror_config.custom_servers`, Archinstall 4.5 (`set_mirrors()`)
  antepone esos `Server` al mirrorlist existente y genera duplicados; por eso
  la base lo omite y el validador lo rechaza en presets versionados.
- `app_config`: `audio_config.audio` (`pipewire`), `bluetooth_config.enabled`,
  `fonts_config.fonts`; también existen `power_management_config`,
  `print_service_config`, `firewall_config`.
- `profile_config`: `profile.main` (`Desktop`/`Minimal`), `profile.details`
  (`["KDE Plasma"]`), `profile.custom_settings` (`KDE Plasma.plasma_flavor`
  ∈ `plasma-meta`, `plasma`, `plasma-desktop`), `gfx_driver` (enum
  `GfxDriver`), `greeter` (enum `GreeterType`). `profile.path` carga perfiles
  Python/URL arbitrarios: se rechaza en los presets.
- `packages`, `services`, `pacman_config` (`color`, `parallel_downloads`),
  `swap` (`enabled`, `algorithm`, p. ej. zram `zstd`), `custom_commands`.
- Credenciales: `--creds` usa claves de nivel superior `root_enc_password` y
  `users` (`username`, `enc_password`, `sudo`, `groups`); `auth_config` en
  4.5 solo modela U2F y no los usuarios del preset. `enc_password` es un hash
  yescrypt (`mkpasswd -m yescrypt`) o `!password` en claro (no se usa).
- `custom_commands` se ejecuta **dentro del sistema instalado** mediante
  `arch-chroot <target> bash /var/tmp/user-command.N.sh` al final de la
  instalación; no se ejecuta en el live. Un código de salida distinto de cero
  falla el comando y aborta la instalación con error.
- Los ejemplos antiguos (`examples/config-sample.json`, `schema.json` de la
  raíz upstream) están desactualizados; la referencia es el código del tag 4.5.

## Diseño de archivos

```text
installer/archinstall/
├── README.md
├── validate.py                          # validador estático (stdlib; sin discos)
├── credentials.example.json             # plantilla --creds con placeholders
├── post-install/
│   └── apply-system-config.py           # script embebido en custom_commands (pacman/mirrorlist, perfiles y Firefox predeterminado)
├── presets/
│   ├── zankouria-base-kde-uefi.json     # UEFI systemd-boot + KDE + hardware + perfiles
│   ├── zankouria-base-kde-bios.json     # BIOS GRUB + KDE + hardware + perfiles
│   ├── zankouria-minimal-uefi.json      # UEFI mínimo sin escritorio
│   └── zankouria-minimal-bios.json      # BIOS mínimo sin escritorio
└── disk-layouts/
    ├── README.md
    ├── uefi-gpt-ext4.json               # ESP 1 GiB flags ["esp","boot"] + raíz ext4 30 GiB (/dev/CHANGE_ME)
    └── bios-mbr-ext4.json               # raíz ext4 30 GiB flag boot (/dev/CHANGE_ME)
```

En la ISO live el árbol completo se espeja en
`/usr/share/zankouria/archinstall/` (incluido `post-install/apply-system-config.py`
como copia auditable; el preset lleva el script embebido porque el chroot
destino no ve el sistema live). El validador exige que `custom_commands` sea
exactamente el script versionado envuelto en `python3 - <<'ZANKOURIA_POST_INSTALL'`.

## Base instalada por los presets

Los presets **no** incluyen `disk_config` ni credenciales: el disco y el
usuario/contraseña se eligen en la TUI con confirmación. La base KDE instala:

| Componente | Origen en Archinstall 4.5 / preset |
|---|---|
| Base Arch | `base`, `sudo`, `linux`, `linux-firmware`, `mkinitcpio`, kernel `linux` (paquetes base de `Installer`) |
| KDE Plasma | `profile_config` `Desktop` / `KDE Plasma` con `plasma_flavor: plasma-meta` |
| SDDM | `greeter: sddm` (instala `sddm` y habilita su servicio); el tema Zankouria viene de `zankouria-branding` |
| Audio/fuentes | `audio_config: pipewire` (PipeWire/WirePlumber), `fonts_config: noto-fonts`, `ttf-dejavu` |
| Red | `network_config.type = "nm"`: `networkmanager` + `wpa_supplicant` (+ `network-manager-applet` por perfil Desktop); el preset añade `plasma-nm`. Sin `iwd` ni doble backend |
| Bluetooth | `bluetooth_config.enabled = true`: `bluez` + `bluez-utils`; el preset añade `bluedevil` |
| Navegador | `firefox` (`extra`, `MPL-2.0`, FOSS) en los cuatro presets; `apply-system-config.py` verifica `firefox.desktop` y escribe asociaciones HTTP/HTTPS/text/html en `/etc/xdg/mimeapps.list`, `/etc/skel/.config/mimeapps.list`, `/etc/xdg/kdeglobals` y homes existentes; en cada home resuelto por `/etc/passwd` (o `--user`) deja `.config` y archivos con ownership UID/GID del usuario (`.config` 0755/0700, archivos 0644) |
| Servicios | `services: ["NetworkManager.service", "bluetooth.service"]` (enable en destino; sin `iwd.service`, `wpa_supplicant.service`, `NetworkManager-wait-online.service` ni servicios conflictivos) |
| Zankouria | `zankouria-base`, `zankouria-cli`, `zankouria-profiles`, `zankouria-branding`, `zankouria-wallpapers`, `zankouria-kde-theme` |
| GPU | `gfx_driver: "All open-source"` (Mesa/Vulkan/Xorg FOSS); sin driver NVIDIA propietario/CUDA/ROCm automático |
| Swap | zram `zstd`; `pacman_config`: color + 5 descargas paralelas |

El preset mínimo instala `zankouria-base`, `zankouria-cli`,
`zankouria-profiles`, `firefox`, PipeWire, red/Bluetooth y los servicios
anteriores, sin `profile_config` de escritorio ni greeter. `zankouria-base`
declara las dependencias hardware base (`networkmanager`, `wpa_supplicant`,
`bluez`, `bluez-utils`, `plasma-nm`, `bluedevil`, `linux-firmware`); Firefox se
instala por declaración explícita del preset/Base (`firefox` no se duplica en
`zankouria-base`) y el post-install configura las asociaciones de navegador
predeterminado. El instalador no añade paquetes de perfiles especializados.

**No se instala automáticamente** Development, AI/ML, Data Engineering, Local
LLM, Gaming, add-ons GPU compute (`amd-gpu-compute`, `nvidia-gpu-compute`,
`intel-gpu-compute`) ni `zankouria-keyring` (solo desarrollo).

## Microcódigo, initramfs y bootloader (Archinstall 4.5 real)

Verificado en `archinstall/lib/installer.py::_get_microcode` y
`archinstall/lib/hardware.py::CPUVendor.get_ucode`:

1. Si `SysInfo.is_vm()` es verdadero (live en QEMU/KVM, etc.), Archinstall
   **no instala microcódigo**: el microcódigo pertenece al host/hipervisor y no
   al invitado. En QEMU es esperado que no estén ni `intel-ucode` ni
   `amd-ucode`.
2. Si no es VM, lee el `vendor_id` de la CPU live: `GenuineIntel` añade solo
   `intel-ucode`; `AuthenticAMD` añade solo `amd-ucode`; otro/desconocido no
   añade ninguno. Nunca instala ambos.
3. `mkinitcpio` incluye el hook `microcode` en `HOOKS` (por defecto
   `base systemd autodetect microcode modconf kms ...`). Con `autodetect` antes
   de `microcode`, el initramfs combinado incluye el microcódigo de la CPU
   local (`/kernel/x86/microcode/GenuineIntel.bin` o `AuthenticAMD.bin`); no
   hacen falta líneas `initrd` separadas en systemd-boot ni GRUB, y no se usan
   opciones obsoletas `--microcode`/`ALL_microcode`.
4. `Installer.minimal_installation()` ejecuta `mkinitcpio -P` antes de añadir
   el bootloader; `_add_systemd_bootloader` (UEFI) escribe entradas BLS con
   `initrd /initramfs-linux.img` y `_add_grub_bootloader` (BIOS/UEFI) ejecuta
   `grub-mkconfig`; no se añaden `-ucode.img` separados.
5. El contrato de hardware de `zankouria-base` (`/usr/lib/zankouria/hardware/ucode-select`
   y `mkinitcpio-check`) replica esta misma tabla para Calamares; Archinstall
   usa su implementación nativa y no llama al helper.
6. El validador rechaza que los presets listen `intel-ucode` o `amd-ucode`
   (evita fijar ambos o uno incorrecto); los tests comprueban que no aparecen.

## Repositorio y `pacman.conf` del sistema instalado

Hecho verificado en Archinstall 4.5: `PacmanConfig.persist()` copia el
`/etc/pacman.conf` **live** al destino y `PacmanConfig.configure()` solo ajusta
`Color`/`ParallelDownloads`. El live Zankouria usa
`[zankouria] Server = file:///opt/zankouria/repo/$arch` para `pacstrap`; esa
ruta no existe tras reiniciar. Sin corrección, el sistema instalado quedaría
con un repo roto y una `SigLevel` de live.

El paquete Arch `pacman-mirrorlist 20260610-1` instala
`/etc/pacman.d/mirrorlist` con los `Server` oficiales ya activos (fastly, geo
y el resto de mirrors); no están todos comentados. Archinstall 4.5 solo llama a
`set_mirrors()` si el preset declara `mirror_config`; con `custom_servers`,
`set_mirrors()` antepone `## Custom Servers` al mirrorlist vivo y al del
destino, duplicando los servidores ya presentes (fastly/geo). Por eso la base
no declara `mirror_config` y el validador rechaza `mirror_config` (incluidos
`custom_servers`, `mirror_regions`, `optional_repositories` y
`custom_repositories`) en los presets versionados.

El script `post-install/apply-system-config.py` (embebido en `custom_commands`,
misma semántica que `/usr/local/bin/zankouria-sanitize-installed-pacman` de la
ISO live) se ejecuta dentro del chroot destino:

1. Si existe `[zankouria]`, exige que todos sus `Server` sean el repo
   `file:///opt/zankouria/repo/$arch` del live y elimina la sección completa.
   Si detecta un `[zankouria]` remoto o con otro servidor, **falla cerrado** y
   no escribe nada.
2. Deduplica de forma determinista `/etc/pacman.d/mirrorlist` (conserva el
   orden y la primera aparición de cada `Server` idéntico; no elimina
   servidores distintos ni comentarios; rechaza symlink, no regular o no UTF-8;
   no escribe nada si la validación posterior falla). Después rechaza
   secciones activas distintas de `[options]`, `[core]`, `[extra]` (p. ej.
   `testing`/`multilib` dejados por error), exige `[core]`/`[extra]` con
   `Include = /etc/pacman.d/mirrorlist`, mirrorlist destino con
   `Server = http(s)://` activo y `[options]` con `SigLevel` que contenga
   `Required` y solo tokens permitidos (sin `TrustAll`/`Never`/valores
   debilitados).
3. Rechaza cualquier `Server` activo que apunte a `/opt/zankouria`, la clave
   dev `/usr/share/zankouria/keys/zankouria-dev.gpg` y el paquete
   `zankouria-keyring` en `/var/lib/pacman/local`.
4. Verifica que `zankouria-base`, `zankouria-cli` y `zankouria-profiles`
   estén instalados en `/var/lib/pacman/local` (los paquetes instalados desde
   el repo local live permanecen instalados en el destino).
5. Escribe atómicamente `pacman.conf` y `mirrorlist` solo si cambiaron
   (idempotente; el mirrorlist solo cambia si eliminó duplicados idénticos) y
   deja `/etc/zankouria/repo-status.txt` indicando que no hay repo Zankouria
   de producción configurado (ZK-030/ZK-031) y que solo debe añadirse uno
   firmado oficial cuando exista. No se inventan URLs, claves ni `[zankouria]`
   remoto.
6. Hasta que exista repo productivo, la instalación usa el repo local firmado
   de la ISO durante `pacstrap` y el sistema instalado usa solo los repos
   oficiales Arch (`core`/`extra` con mirrorlist). Los perfiles posteriores se
   planifican con esa configuración; `zankouria repo status` reporta el repo
   Zankouria ausente sin falsear estado.
7. Verificado en `archinstall/lib/pacman/pacman.py::Pacman.strap`: Archinstall
   4.5 ejecuta `pacstrap -C /etc/pacman.conf -K <target> ...`; `-K` inicializa
   un keyring vacío en el destino (no copia el keyring live con la clave dev) y
   `archlinux-keyring.post_install` ejecuta `pacman-key --populate archlinux`.
   El script post-install comprueba además ausencia de clave dev y de
   `zankouria-keyring`.
8. Resuelve los usuarios objetivo desde `<root>/etc/passwd` (o `--user` en
   tests/CLI) y crea/ajusta el ownership de `.config` y de
   `mimeapps.list`/`kdeglobals`/`plasmarc` en cada home con el UID/GID real del
   usuario y modos seguros (`.config` 0755/0700; archivos 0644) antes de
   escribir el estado. Falla cerrado (`PASSWD_MISSING`, `PASSWD_INVALID`,
   `TARGET_USER_MISSING`, `TARGET_UID_INVALID`, `TARGET_HOME_INVALID`,
   `TARGET_HOME_MISSING`, `PATH_SYMLINK`) sin tocar `/home` entero ni homes
   huérfanos; un `.config` previo propiedad de root se corrige y el contenido
   ajeno no se modifica.

## Selección pendiente de perfiles y estado inicial

Archinstall 4.5 no tiene pantalla de perfiles Zankouria; su `profile_config`
solo elige escritorio/servidor Arch. El contrato común de perfiles v1.0 de
`zankouria-packages` (`profiles/README.md`, `profiles/docs/ARCHITECTURE.md`)
fija:

```text
/etc/zankouria/profile-selection.json
```

El script post-install escribe un objeto cerrado v1.0 con `status: "empty"`,
`source: "archinstall"`, `profiles: []`, `options.include_optional: false`,
`created_at` UTC y `notes` informativo. No contiene paquetes resueltos ni
selecciona perfiles; `status: "empty"` significa que no hay intención pendiente
que ejecutar. También escribe el aviso legado
`/etc/zankouria/perfiles-pendientes.txt` (informativo, no fuente de verdad) con
los comandos canónicos.

Estado inicial esperado en el sistema instalado (`zankouria profile installed`
de `zankouria-cli` sobre el catálogo `/usr/share/zankouria/profiles/` y
verificación real con `pacman -Qq`):

- `base`: `installed` (sus paquetes requeridos están presentes; sin registro
  local también se reconoce por paquetes reales).
- `development`, `ai-ml`, `data-engineering`, `local-llm`, `gaming`,
  `amd-gpu-compute`, `nvidia-gpu-compute`, `intel-gpu-compute`:
  `not_installed` (disponibles, sin registro ni paquetes).
- Sin registros en `/var/lib/zankouria/profiles/state.json`; `profile
  list/show/check/plan` son solo lectura; `profile install <id>` (alias
  temporal `zankouria profile apply <id>`) exige plan, consentimiento
  explícito para Mixed/Proprietary y confirmación. `zankouria welcome` es la
  bienvenida de primer inicio y usa `kdialog` (dependencia de `zankouria-cli`);
  `zankouria-cli` instala `/etc/xdg/plasma-welcomerc` para suprimir Plasma
  Welcome Center.

Reglas del contrato de perfiles que este instalador respeta sin duplicar el
resolver: `schema_version` `"1.0"`; catálogo verificado en
`/usr/share/zankouria/profiles/catalog/verified-packages.yaml`; `Unknown` y
AUR rechazados fail-closed; `Mixed`/`Proprietary` solo con inventario y
consentimiento (`requires_explicit_consent`); add-ons GPU con
`driver_auto_install: false` nunca auto-seleccionados; `multilib` solo con
aviso y habilitación manual explícita en `pacman.conf`; modelos/datasets de IA
no se descargan ni empaquetan. El paquete `zankouria-profiles` es dependencia
obligatoria de los presets; si falta, la instalación falla en `pacstrap`.

## Validación y pruebas

`python3 installer/archinstall/validate.py` valida estáticamente todos los
JSON versionados y el script post-install (sin invocar `archinstall`, `pacman`,
`parted` ni tocar discos):

- claves/enums reales de Archinstall 4.5; preset UEFI ↔ `Systemd-boot`, BIOS ↔
  `Grub`; `uki`/`removable` falsos; `network_config.type = nm`;
  `app_config` con PipeWire y Bluetooth habilitado;
- KDE ↔ `Desktop`/`KDE Plasma` + `sddm` + paquetes Zankouria (incluido
  `zankouria-profiles`) + `plasma-nm`/`bluedevil`; mínimo ↔ `Minimal` +
  `zankouria-base`/`zankouria-cli`/`zankouria-profiles`, sin greeter;
- `services` exactamente `NetworkManager.service` y `bluetooth.service`; sin
  `iwd`; sin perfiles especializados ni drivers GPU propietarios; sin
  microcódigo fijo;
- `custom_commands` exactamente el script `post-install/apply-system-config.py`
  versionado; sin `disk_config`/credenciales/secretos, sin `mirror_config`
  (evita duplicar `Server` del mirrorlist activo), sin `TrustAll`,
  `--skipinteg`, `[multilib]`/`testing` en la base;
- plantillas de disco: `manual_partitioning`, `/dev/CHANGE_ME`, `wipe: true`,
  UUIDs, alineación 1 MiB, sin solapamientos, raíz ext4, ESP FAT32 en UEFI con
  `flags: ["esp", "boot"]` (se exige `esp` además de `boot`; regresión
  detectada en QEMU UEFI), flag `boot` en BIOS sin `esp`;
- credenciales de ejemplo con placeholders, sin hashes reales ni contraseñas.

Pruebas en `tests/ci/test_archinstall_config.py` (unittest, stdlib,
hosted-safe; se ejecutan con `make test-ci` y `make test`):

- validación positiva de presets/plantillas/credenciales y parseo con
  Archinstall 4.5 real cuando el paquete está disponible (contenedor Arch),
  incluido `DiskLayoutConfiguration.parse_arg` con dispositivo simulado:
  `get_efi_partition()` devuelve la ESP `/boot` con `PartitionFlag.ESP` y
  `PartitionFlag.BOOT`, y devuelve `None` si se quita `esp` (regresión);
- pruebas del script post-install ejecutado sobre raíces temporales: retirada
  de `[zankouria] file://`, preservación de `[options]/[core]/[extra]` y
  `SigLevel`, idempotencia, JSON `profile-selection.json` válido, avisos,
  deduplicación determinista del mirrorlist duplicado observado en QEMU
  (conserva el orden y la primera aparición; los `Server` distintos
  permanecen) y validación con el evaluador real de `zankouria-cli` cuando
  `deps/zankouria-packages` está disponible, fallo cerrado sin modificar el
  archivo ante `[zankouria]` remoto, repo inesperado, mirrorlist
  ausente/local/symlink, `SigLevel` debilitado, clave dev o
  `zankouria-keyring` instalado, paquetes Zankouria ausentes; regresión de
  ownership con `/etc/passwd` (`tester` UID/GID 1000), `.config` previo
  root-owned, usuario/--user ausente, UID inválido, home ausente, symlinks en
  passwd/home/.config/archivos, idempotencia y simulación root con `fakeroot`;
- regresivos de presets: selección KDE/mínimo, UEFI/BIOS, ausencia de
  secretos, `path` Python, comandos peligrosos, disk_config en preset,
  `TrustAll`, layout con dispositivo real/solapado/desalineado, y regresión
  UEFI sin `esp` / BIOS con `esp` / flags duplicadas.

Limitaciones de esta validación: en esta rama las pruebas son estáticas/simuladas
con fixtures y parser real en contenedor; no se ejecutó `archinstall --dry-run`
ni particionado destructivo real desde el host. La evidencia QEMU experimental 4/4
(BIOS/UEFI con Archinstall 4.5 y Calamares 3.4.3) corresponde a la ISO experimental de
referencia `8890e149…`; la validación física Live inicial reportó Bluetooth FAIL y Firefox
ausente, corregidos en la rama integrada pendiente de rebuild/revalidación. No sustituye
hardware físico ni release firmada, y el release 0.1 sigue NO-GO por C-01. No se declara
0.1 instalable ni finalizada.

## Dependencias y riesgos

| Dependencia | Estado / riesgo |
|---|---|
| ISO live y launchers | `scripts/iso-build-inner.sh` copia `installer/archinstall/` a `/usr/share/zankouria/archinstall/`; incluir `zankouria-profiles` y paquetes hardware/Zankouria en el repo local firmado; launcher con preset y regla exacta de `/etc/sudoers.d/10-zankouria-live` ([LIVE_ISO.md](LIVE_ISO.md), [LIVE_SECURITY.md](LIVE_SECURITY.md)) |
| `zankouria-base` | Aporta dependencias `networkmanager`/`wpa_supplicant`/`bluez`/`bluez-utils`/`plasma-nm`/`bluedevil`/`linux-firmware` y helpers de microcódigo; verificar en QEMU/hardware real |
| `zankouria-profiles` y `zankouria-cli` | `zankouria-profiles` debe estar en el repo live; CLI/Welcome consumen `/usr/share/zankouria/profiles/`, `/etc/zankouria/profile-selection.json`, `/var/lib/zankouria/profiles/state.json` y verificación real pacman |
| Calamares | Ruta gráfica alternativa con selección `source: "calamares"` en `profile-selection.json`; `zankouria-calamares` 3.4.3-1 (`provides=('calamares')`) + `zankouria-calamares-config`; no declarar equivalencia ni Calamares listo sin QEMU |
| Hardening live | `sudoers` NOPASSWD por binario y argumentos exactos; launcher y preset deben coincidir con la regla. Live sin autologin root cambia el arranque de pruebas QEMU |
| Validación QEMU | Evidencia experimental 4/4 BIOS/UEFI Archinstall 4.5/Calamares 3.4.3 en ISO no pública `8890e149…`; validación física Live inicial con Bluetooth FAIL y Firefox ausente corregidos en rama integrada pendiente de rebuild; no sustituye hardware físico ni release firmada |
| Archinstall upstream | Fijado 4.5; cambios de esquema futuros exigen revisar validador/presets y pruebas reales |
| Repo producción ZK-030/ZK-031 | Ausente; el destino queda solo con repos oficiales y `repo-status.txt`; no inventar URL/clave |

Riesgos principales: instalar sin red/mirror local fallará en paquetes Arch;
usar plantillas de disco sin revisar `/dev/CHANGE_ME` borra un disco; el
launcher del live puede fallar si sudoers/args no coinciden; la evidencia QEMU
4/4 es experimental (ISO no pública `8890e149…`) y no cubre hardware físico ni una
equivalencia formal total entre instaladores; la validación física Live inicial reportó
Bluetooth FAIL y Firefox ausente, corregidos en la rama integrada pendiente de rebuild y
revalidación; no hay repo Zankouria de producción para instalar perfiles que requieran
paquetes Zankouria nuevos ni cadena de firma de release (C-01).

## Recomendación

Mantener Archinstall 4.5 como ruta de referencia y avanzada y Calamares 3.4.3
como ruta gráfica experimental. La evidencia QEMU experimental 4/4 cubre instalación
BIOS/UEFI, primer arranque, KDE/SDDM/Welcome/CLI y catálogo sobre ISO no pública
`8890e149…`; las PRs Linux #34–#40, packages #32–#36 y branding #10 están fusionadas
(0 abiertas). Antes de declarar instalable 0.1 faltan reconstruir la ISO con la rama
integrada (Bluetooth Live, Firefox/Base, lock final `35fcb1d1…`/`a68412ba…`), revalidar
QEMU y completar pruebas físicas (instalación/primer arranque pendientes), cerrar L-14 y
residuales documentales, cadena de confianza de producción
(ZK-030/ZK-031/ZK-032/ZK-034) y release firmada. El release 0.1 es NO-GO por C-01 y no se
declara 0.1 finalizada.
