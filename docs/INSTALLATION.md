# Instalación de Zankouria Linux con Archinstall

Guía de usuario de la instalación con **Archinstall 4.5**, ruta de referencia y
avanzada de Zankouria Linux. La ISO live integra además una **ruta gráfica
alternativa con Calamares** (experimental, integrada y validada estáticamente;
paquetes `zankouria-calamares` 3.4.3-1 con `provides=('calamares')` y
`zankouria-calamares-config`); este documento cubre Archinstall y enlaza
[LIVE_ISO.md](LIVE_ISO.md) para la ruta Calamares. Ambas rutas están completas
como integración experimental; la evidencia QEMU experimental 4/4 del ciclo previo
cubre escenarios BIOS/UEFI (Archinstall 4.5 y Calamares 3.4.3: instalación, primer
arranque, SDDM/KDE, Welcome y CLI) sobre una ISO experimental no pública (ISO de referencia `8890e149…`). La validación
física Live inicial reportó Bluetooth FAIL y Firefox ausente, corregidos en la rama
integrada (Firefox en presets y asociaciones por defecto, `bluetooth.service` habilitado
y diagnóstico de solo lectura), pendiente de reconstruir y revalidar la ISO. Ninguna ruta se
declara release ni 0.1 finalizada; el release 0.1 es NO-GO por C-01 (sin cadena de
confianza de producción).

> Estado: presets, plantillas, validador y script post-install versionados y
> validados estáticamente; el script post-install se prueba con raíces
> temporales y los presets/layouts se validan con el parser real de Archinstall
> 4.5 en contenedor. La validación QEMU experimental del ciclo previo ejecutó
> BIOS/UEFI completos (4/4 escenarios Archinstall 4.5 y Calamares 3.4.3 sobre ISO
> experimental no pública) con la plantilla corregida `flags: ["esp", "boot"]`;
> con la plantilla UEFI original (solo `boot`) la instalación había fallado en
> systemd-boot con `Could not detect EFI system partition`. La evidencia QEMU es
> experimental y no sustituye hardware físico ni release firmada. La validación física Live
> inicial reportó Bluetooth FAIL y Firefox ausente, corregidos en la rama integrada pendiente
> de rebuild/revalidación. No se declara 0.1 instalable ni finalizada por este documento;
> release 0.1 NO-GO por C-01.

## Requisitos y alcance

- Versión fijada de Archinstall: **4.5** (`archinstall` 4.5-1 en `extra` de
  Arch Linux, empaquetado 2026-09-29; tag upstream `4.5`, commit
  `78982a6`). No uses otra versión sin revisar el formato.
- La ISO live incluye `archinstall` y copia esta integración en
  `/usr/share/zankouria/archinstall/`; el menú/lanzador live ofrece
  `Archinstall (advanced installer)` sin ejecutarlo automáticamente. La otra
  entrada, `Install Zankouria`, lanza Calamares con la configuración de
  `zankouria-calamares-config` y la regla exacta de `sudoers.d/10-zankouria-live`
  descrita en [LIVE_ISO.md](LIVE_ISO.md) y [LIVE_SECURITY.md](LIVE_SECURITY.md).
- Red: la instalación base+KDE usa repositorios oficiales Arch, por lo que
  necesita red (Wi-Fi/Ethernet) o un mirror local. El repositorio Zankouria de
  producción y la prueba con red desconectada siguen pendientes
  (ZK-030/ZK-048).
- Firmware: BIOS (SeaBIOS/legacy) o UEFI. Secure Boot queda fuera de 0.1.
- Hardware mínimo orientativo para base+KDE: CPU x86_64, 4 GB RAM (8 GB
  recomendados para Plasma), 30 GB de disco para el layout de ejemplo (ESP
  1 GiB + raíz ext4 30 GiB); amplía la raíz si vas a instalar perfiles de
  desarrollo/IA. No es una matriz certificada.
- Los perfiles especializados (Development, AI/ML, Data Engineering, Local
  LLM, Gaming, GPU) **no** se instalan en la base y pueden requerir más disco,
  RAM, GPU, `multilib` y componentes Mixed/Proprietary con confirmación
  explícita.

## 1. Arrancar el entorno live

Arranca la ISO en el modo correspondiente a tu firmware y entra en la sesión
live. Comprueba el modo de arranque y la versión del instalador:

```bash
[ -d /sys/firmware/efi ] && echo UEFI || echo BIOS
archinstall --version   # debe informar 4.5
```

Los presets están en la ISO en `/usr/share/zankouria/archinstall/` (copia de
`installer/archinstall/`):

```text
/usr/share/zankouria/archinstall/
├── presets/zankouria-base-kde-uefi.json
├── presets/zankouria-base-kde-bios.json
├── presets/zankouria-minimal-uefi.json
├── presets/zankouria-minimal-bios.json
├── disk-layouts/{uefi-gpt-ext4.json,bios-mbr-ext4.json}
├── credentials.example.json
├── post-install/apply-system-config.py
├── validate.py
└── README.md
```

El lanzador `/usr/local/bin/zankouria-archinstall` del menú KDE detecta
UEFI/BIOS y abre Archinstall con el preset correspondiente. La elevación desde
la sesión live usa `sudo -n /usr/bin/archinstall --config <preset>` con la regla
exacta de `/etc/sudoers.d/10-zankouria-live` descrita en
[LIVE_SECURITY.md](LIVE_SECURITY.md); no ejecuta `--silent` ni instala
automáticamente. Si ya estás en una consola root, invoca directamente los
comandos siguientes.

## 2. Elegir preset y ejecutar Archinstall (recomendado)

Elige el preset según el firmware:

| Firmware | Preset | Bootloader |
|---|---|---|
| UEFI | `/usr/share/zankouria/archinstall/presets/zankouria-base-kde-uefi.json` | `systemd-boot` (ESP FAT32 en `/boot` con flags `esp` y `boot`) |
| BIOS | `/usr/share/zankouria/archinstall/presets/zankouria-base-kde-bios.json` | GRUB (flag `boot` en la raíz) |

Variantes mínimas sin escritorio (solo base + `zankouria-base` +
`zankouria-cli` + `zankouria-profiles` + `firefox`): `zankouria-minimal-uefi.json`
y `zankouria-minimal-bios.json`.

```bash
# UEFI
archinstall --config /usr/share/zankouria/archinstall/presets/zankouria-base-kde-uefi.json

# BIOS
archinstall --config /usr/share/zankouria/archinstall/presets/zankouria-base-kde-bios.json
```

No uses `--silent` en esta guía interactiva. El preset **no** incluye
`disk_config` ni credenciales a propósito:

1. Archinstall abre su TUI con el resto de opciones precargadas.
2. **Disco:** elige el disco y el esquema en el menú de Archinstall. La
   selección y el borrado requieren tu confirmación dentro de la TUI. No hay
   ningún dispositivo preconfigurado en los presets.
3. **Usuarios/contraseñas:** crea tu usuario con `sudo` y contraseña propia; no
   se usan credenciales del live ni contraseñas vacías. Archinstall exige al
   menos un usuario con privilegios o contraseña de root.
4. Revisa el **resumen** (bootloader, disco, perfil KDE Plasma, paquetes
   Zankouria, red, locale/UTC) y confirma la instalación.

El preset fija:

- `bootloader_config`: UEFI `Systemd-boot` o BIOS `Grub`, sin UKI
  (`uki: false`) y sin instalación removible.
- `network_config.type = "nm"`: NetworkManager + `wpa_supplicant` (+
  `network-manager-applet` en escritorio); el preset añade `plasma-nm`. Sin
  `iwd` ni doble backend.
- `mirror_config`: no se declara; el paquete `pacman-mirrorlist` ya instala
  `/etc/pacman.d/mirrorlist` con los `Server` oficiales activos en live y
  destino. Añadir `custom_servers` hace que Archinstall 4.5 anteponga
  servidores duplicados (fastly/geo) y rompe la validación estricta de
  `zankouria repo status`.
- `app_config`: PipeWire, Bluetooth habilitado (`bluez`/`bluez-utils`) y
  fuentes Noto/DejaVu (en KDE); el preset añade `bluedevil`.
- `services`: `NetworkManager.service` y `bluetooth.service` (enable en el
  sistema instalado; sin `iwd.service`, `wpa_supplicant.service` ni servicios
  conflictivos/innecesarios).
- `profile_config`: `Desktop` / `KDE Plasma` (`plasma-meta`), greeter `sddm`
  (necesario para el tema SDDM de `zankouria-branding`), driver
  `All open-source` (stack gráfico FOSS: Mesa/Vulkan/Xorg; sin userspace NVIDIA
  propietario ni CUDA/ROCm; la instalación incluye firmware como excepción declarada,
  por lo que no se etiqueta todo el sistema como FOSS-only).
- `locale_config`: teclado `us`, locale `en_US.UTF-8`, consola `default8x16`;
  `timezone: UTC`; `ntp: true`. Puedes cambiarlos en la TUI antes de instalar.
- `swap`: zram con `zstd`; `pacman_config`: color y 5 descargas paralelas.
- `packages`: `zankouria-base`, `zankouria-cli`, `zankouria-profiles`,
  `zankouria-branding`, `zankouria-wallpapers`, `zankouria-kde-theme`,
  `firefox`, `plasma-nm`, `bluedevil` (en KDE). En mínimo solo
  `zankouria-base`, `zankouria-cli`, `zankouria-profiles` y `firefox`.
- `custom_commands`: un único script post-install versionado
  (`post-install/apply-system-config.py`) que se ejecuta en el chroot destino:
  sanea `/etc/pacman.conf`, deduplica `/etc/pacman.d/mirrorlist`, verifica
  `firefox` y `firefox.desktop`, escribe las asociaciones de navegador
  predeterminado HTTP/HTTPS/text/html en `/etc/xdg/mimeapps.list`,
  `/etc/skel/.config/mimeapps.list`, `/etc/xdg/kdeglobals` y los
  `/home/*/.config/mimeapps.list` existentes, y crea o ajusta `.config` y los
  archivos de usuario con el ownership UID/GID resuelto desde
  `/etc/passwd` del destino (o `--user`), con modos seguros (`.config`
  0755/0700, archivos 0644), escribe
  `/etc/zankouria/profile-selection.json` (vacío), el aviso legado
  `/etc/zankouria/perfiles-pendientes.txt` y `/etc/zankouria/repo-status.txt`.
  No instala perfiles, no ejecuta pacman, no descarga nada.
- **Navegador predeterminado:** `/usr/share/applications/firefox.desktop`
  queda en el menú KDE y `firefox.desktop` es el valor por defecto para
  `text/html`, `application/xhtml+xml`, `x-scheme-handler/http` y
  `x-scheme-handler/https`; `BrowserApplication=firefox.desktop` en
  `/etc/xdg/kdeglobals` cubre el escritorio KDE.

`zankouria-keyring` no se incluye: es un paquete solo de desarrollo, con
`sha256sums=('SKIP')`, y la clave dev no está versionada en Git.

### Microcódigo, firmware y hardware

Archinstall 4.5 instala el **microcódigo de forma nativa** según la CPU del
live: si no es una VM y la CPU es Intel (`GenuineIntel`) añade solo
`intel-ucode`; si es AMD (`AuthenticAMD`) añade solo `amd-ucode`; en una VM
(QEMU/KVM, etc.) **no instala ninguno** porque el microcódigo pertenece al
host. El hook `microcode` de `mkinitcpio` empaqueta el microcódigo en el
initramfs combinado; systemd-boot y GRUB no necesitan `initrd` separados. Los
presets no listan `intel-ucode`/`amd-ucode` ni ambos.

`linux-firmware` (meta por defecto de Archinstall) y los paquetes
`networkmanager`, `wpa_supplicant`, `bluez`, `bluez-utils`, `plasma-nm`,
`bluedevil` cubren el hardware base junto con `zankouria-base` (que declara esas
dependencias y los helpers de microcódigo); no se instalan drivers GPU
propietarios ni add-ons GPU automáticamente. Los firmware opcionales extra de
`linux-firmware` (p. ej. `qcom`, `marvell`) no se instalan por defecto.

## 3. Instalación desatendida (avanzada, no recomendada aún)

Archinstall 4.5 admite `--config` + `--creds` + `--silent`. Para un flujo
desatendido necesitas:

1. Un `disk_config` revisado. No hay ningún dispositivo real en los presets;
   las plantillas de `disk-layouts/` usan `/dev/CHANGE_ME` y `wipe: true`, y
   **borran el disco**. Sustituye `/dev/CHANGE_ME` por el dispositivo correcto
   solo tras revisar el layout.
2. Un archivo de credenciales basado en `credentials.example.json`, con hashes
   yescrypt en lugar de los placeholders. Genera hashes con
   `mkpasswd -m yescrypt` (paquete `whois`) y guarda el archivo con permisos
   `600`; no lo subas a Git. También puedes usar la TUI para introducir las
   contraseñas, que es lo recomendado.
3. Revisar que `[ -d /sys/firmware/efi ]` coincida con el preset (UEFI vs
   BIOS).

```bash
archinstall --config /ruta/config-revisado.json --creds /ruta/creds.json --silent
```

Advertencias:

- `--silent` desactiva todas las confirmaciones. No lo uses con las plantillas
  de disco sin revisar el dispositivo y aceptar que se borra.
- No uses `TrustAll` ni debilites `SigLevel`; la política de Zankouria lo
  prohíbe. El validador rechaza `TrustAll`, `--skipinteg` y repos de prueba.
- No ejecutes particionado destructivo sobre discos con datos en pruebas.
- La automatización QCOW2 con red desconectada (ZK-048) aún no existe.

## 4. Plantillas de disco (opcionales)

`disk-layouts/` contiene dos fragmentos `disk_config` válidos para Archinstall
4.5:

- `uefi-gpt-ext4.json`: ESP FAT32 de 1 GiB en `/boot` con flags
  `["esp", "boot"]` + raíz ext4 de 30 GiB. El flag `esp` es obligatorio en
  Archinstall 4.5: `PartitionModification.is_efi()` exige
  `PartitionFlag.ESP`; con solo `"boot"` (`PartitionFlag.BOOT`) la partición
  se crea con tipo GPT EFI pero Archinstall no la detecta como ESP y falla al
  instalar systemd-boot con `Could not detect EFI system partition`.
- `bios-mbr-ext4.json`: raíz ext4 de 30 GiB con flag `boot` (sin `esp`) (GRUB
  en MBR).

Son plantillas **destructivas** (`wipe: true`) con dispositivo placeholder
`/dev/CHANGE_ME`. Están pensadas para revisión, VM o automatización futura, no
para copiarlas sin más a un equipo real. Ver
`/usr/share/zankouria/archinstall/disk-layouts/README.md`. No se ejecutó
particionado real en las pruebas de este repositorio; las pruebas validan la
geometría y flags (incluido el parser real de Archinstall 4.5 en contenedor); la
validación QEMU experimental del ciclo previo probó en UEFI un fixture con
`flags: ["esp", "boot"]` y cubrió 4/4 escenarios BIOS/UEFI Archinstall/Calamares
sobre ISO experimental no pública (ISO de referencia `8890e149…`, QEMU 4/4 PASS). La
validación física Live inicial reportó Bluetooth FAIL y Firefox ausente, corregidos en la
rama integrada pendiente de rebuild; no se declara 0.1 instalable/finalizada ni release.

## 5. Primer arranque y repositorio del sistema instalado

Tras reiniciar y entrar en KDE Plasma con tu usuario:

```bash
zankouria welcome
zankouria profile list
zankouria profile installed
zankouria doctor
zankouria repo status
```

Comprueba SDDM con tema Zankouria, NetworkManager, Bluetooth, PipeWire y el
tema oscuro. Comportamiento esperado del sistema instalado:

- `/etc/zankouria/profile-selection.json` existe con `schema_version: "1.0"`,
  `kind: "zankouria.profile-selection"`, `status: "empty"`, `source:
  "archinstall"`, `profiles: []` y `options.include_optional: false`. No hay
  selección pendiente que ejecutar; el aviso legado
  `/etc/zankouria/perfiles-pendientes.txt` es solo informativo.
- `zankouria profile installed` verifica paquetes reales con `pacman -Qq`
  además de leer el estado root-owned `/var/lib/zankouria/profiles/state.json`:
  muestra `Base` como instalada y los perfiles especializados (Development,
  AI/ML, Data Engineering, Local LLM, Gaming, add-ons GPU) como no instalados.
- `zankouria profile list` descubre el catálogo instalado por
  `zankouria-profiles` en `/usr/share/zankouria/profiles/`; no depende de Git
  ni worktrees. La CLI (`zankouria-cli`) declara `python`, `python-yaml`,
  `zankouria-profiles` y `kdialog` como dependencias; `zankouria welcome` usa
  `kdialog` y el paquete instala `/etc/xdg/plasma-welcomerc` para suprimir
  Plasma Welcome Center. Detalle de comandos y códigos de salida en
  `packages/tools/zankouria-cli/README.md` de `zankouria-packages`.

### Repositorio y `pacman.conf` destino

La ISO live usa un repo local `[zankouria]` con `file:///opt/zankouria/repo/$arch`
para instalar los paquetes Zankouria durante `pacstrap`. Ese repo y su clave
dev **no** deben quedar configurados en el sistema instalado. El script
post-install retira la sección `[zankouria]` de `/etc/pacman.conf` del destino,
deduplica `Server` idénticos en `/etc/pacman.d/mirrorlist` (conservando orden y
primera aparición, sin tocar servidores distintos), exige
`[options]`/`[core]`/`[extra]` con `Include = /etc/pacman.d/mirrorlist`,
mirrorlist válido y `SigLevel` estricto (sin `TrustAll`/`Never`/firmas
debilitadas), rechaza claves dev/`zankouria-keyring` y deja
`/etc/zankouria/repo-status.txt`.

- Los paquetes Zankouria instalados durante la instalación (`zankouria-base`,
  `zankouria-cli`, `zankouria-profiles`, branding) permanecen instalados.
- No hay repositorio Zankouria de producción en 0.1 (ZK-030/ZK-031): no se
  inventa URL ni clave; el destino usa solo repos oficiales Arch. `zankouria
  repo status` debe reportar el repo Zankouria ausente sin falsear estado.
- Si el script de saneo detecta un `[zankouria]` remoto, repos inesperados o
  mirrorlist inválido, falla cerrado y aborta la instalación; no deja el
  sistema con una configuración contradictoria.

Limitaciones conocidas actualmente:

- La evidencia QEMU experimental 4/4 (BIOS/UEFI) del ciclo previo cubrió
  instalación, primer arranque, SDDM/KDE, Welcome y CLI con Archinstall 4.5 y
  Calamares 3.4.3 sobre una ISO experimental no pública; no hay validación
  funcional completa en hardware físico ni release de producción, y la matriz de
  equivalencia documenta diferencias justificadas (bootloader/apps/upstream) sin
  declarar paridad total.
- La ISO experimental de referencia `8890e149…` tiene QEMU 4/4 PASS; la validación física
  Live inicial reportó Bluetooth FAIL y Firefox ausente, corregidos en la rama integrada
  pendiente de rebuild/revalidación física completa (instalación/primer arranque pendientes).
- La ruta gráfica alternativa Calamares está integrada como experimental; no se
  declara release ni equivalente formal sin revisión de la matriz QEMU.
- La ISO histórica (`0c1f2724…`) es experimental y no se publica ni se firma como
  release; release 0.1 NO-GO por C-01 (sin claves, repositorio ni firma de
  producción) y los perfiles que instalen paquetes Zankouria nuevos necesitarán un
  repo firmado cuando exista.

## 6. Perfiles opcionales: qué instala la base y cómo elegir después

La instalación base+KDE **no** instala Development, AI/ML, Data Engineering,
Local LLM, Gaming ni add-ons de GPU. La base incluye:

- Arch base (`base`, `sudo`, `linux`, `linux-firmware`, `mkinitcpio`) y
  microcódigo nativo de Archinstall según CPU (ninguno en VM).
- KDE Plasma (`plasma-meta`), SDDM, zram `zstd`, `fstrim.timer`, PipeWire,
  NetworkManager/`wpa_supplicant`/`plasma-nm`, Bluetooth/`bluez`/`bluez-utils`/
  `bluedevil`.
- Paquetes Zankouria: `zankouria-base`, `zankouria-cli`, `zankouria-profiles`,
  `zankouria-branding`, `zankouria-wallpapers`, `zankouria-kde-theme`.

Los perfiles opcionales se seleccionan **después de instalar**, ya en el
sistema instalado, con la CLI `zankouria` y el contrato común de perfiles v1.0
de `zankouria-packages` (catálogo en `/usr/share/zankouria/profiles/`,
`validate_profiles.py`, manifiestos YAML y catálogo verificado; fuente única en
`profiles/README.md` y `profiles/docs/ARCHITECTURE.md`). Este repositorio no
duplica schema, IDs ni listas de paquetes y no activa perfiles automáticamente.

```bash
zankouria welcome                   # bienvenida de primer inicio (solo lectura, kdialog)
zankouria profile list              # IDs, descripción, requisitos y licencias
zankouria profile show <id>         # vista previa sin cambios
zankouria profile check <id>        # compatibilidad hardware/repos
zankouria profile plan <id>         # plan completo: paquetes, roles, excluidos, licencias, tamaño
zankouria profile install <id>      # pide plan, consentimiento y confirmación explícita
zankouria profile installed         # estado real verificado con pacman
```

`zankouria profile apply <id>` es un alias temporal obsoleto de `install`
(imprime aviso de deprecación); la documentación, completions y presets usan
`install`. No existe el comando `zankouria apply` sin `profile`. Ningún
instalador llama a `profile apply`/`install` automáticamente. El registro de
estado vive en `/var/lib/zankouria/profiles/state.json` (root-owned, escritura
atómica) y la selección pendiente de instalador en
`/etc/zankouria/profile-selection.json`; ninguno se usa para afirmar
instalación sin verificar los paquetes reales con pacman.

IDs del contrato v1.0:

- Base implícita: `base` (`kind: base`, `default_enabled: true`; se incluye en
  toda composición).
- Perfiles especializados (`default_enabled: false`): `development`, `ai-ml`,
  `data-engineering`, `local-llm`, `gaming`.
- Add-ons GPU (`kind: gpu-compute`, `default_enabled: false`,
  `driver_auto_install: false`): `amd-gpu-compute`, `nvidia-gpu-compute`,
  `intel-gpu-compute`.

Contrato de integración de la CLI `zankouria-cli` (dueña de la ejecución; la
fuente de verdad de composición es
`python3 /usr/share/zankouria/profiles/validate_profiles.py resolve --profile ID [--profile ID ...] --json`
en `zankouria-packages`):

- `profile list` lista perfiles disponibles con ID estable, nombre, `kind`,
  tamaño aproximado, requisitos de hardware, si requiere `multilib` y si
  incluye componentes Mixed/Proprietary.
- `profile show <id>` y `profile plan <id>` son solo lectura: muestran
  `packages` por rol, `pacman_packages`, `upstream_packages`, `warnings`,
  `hardware_requirements`, `license_summary`, `requires_explicit_consent`,
  excluidos/opcionales y tamaño estimado.
- `profile install <id>` revalida catálogo/manifiestos/plan, muestra los
  paquetes y el impacto, pide confirmación explícita (default No) y
  consentimiento específico si hay `Mixed`/`Proprietary`
  (`requires_explicit_consent: true`). Un ID desconocido (`UNKNOWN_PROFILE`),
  conflicto (`PROFILE_CONFLICT`), arquitectura incompatible, dependencia
  inexistente/ciclo, paquete no verificado (`PACKAGE_NOT_VERIFIED`) o
  licencia `Unknown` falla cerrado sin cambios parciales.
- `profile installed` compara registro y paquetes reales (`pacman -Qq`): si se
  desinstala un paquete manualmente debe mostrar `partially_installed` o
  `inconsistent` con faltantes, nunca un falso positivo.
- `profile plan` no modifica `pacman.conf`, no descarga, no usa root. `source:
  multilib` requiere advertencia y habilitación manual explícita de
  `[multilib]`; `source: upstream` (wheels/venv) no se instala con pacman en
  0.1; AUR no es admisible en perfiles activos; add-ons GPU nunca se
  auto-seleccionan por detectar hardware.
- Ningún perfil se instala en segundo plano, como hook automático ni durante
  `archinstall`.

Familias de perfiles y lo que el usuario debe entender:

| ID | Qué añade (según catálogo verificado) | Requisitos/notas |
|---|---|---|
| `development` | toolchains, editores, contenedores, bases de datos | más disco; sin `multilib` salvo que el perfil lo indique |
| `ai-ml` | Python, PyTorch/JAX/TensorFlow, herramientas de entrenamiento | CPU/base por defecto; GPU solo con add-on explícito; RAM y disco altos; modelos/datasets no incluidos |
| `data-engineering` | bases de datos, procesamiento, orquestación | RAM/disco; servicios opcionales |
| `local-llm` | motores de inferencia local (p. ej. llama.cpp/Ollama) | CPU/base por defecto; modelos **no** se descargan ni incluyen; VRAM/RAM según modelo; GPU solo con add-on |
| `gaming` | Mesa/Vulkan/Wine/Proton/GameMode/MangoHud/Steam según catálogo | suele requerir `multilib` (advertencia y habilitación explícita); componentes de terceros con licencia propia declarados Mixed/Proprietary |
| `amd-gpu-compute` | add-on ROCm/HIP para AMD | GPU AMD compatible; sin driver automático; FOSS |
| `nvidia-gpu-compute` | add-on CUDA/NVIDIA oficial | `requires_explicit_consent: true`; `nvidia-open-dkms` Mixed, `nvidia-utils`/CUDA/cuDNN Proprietary; inventario y confirmación explícita; sin driver automático |
| `intel-gpu-compute` | add-on oneAPI/Level Zero para Intel | GPU Intel compatible; sin driver automático |

Reglas de licencia y seguridad:

- La base no incluye driver NVIDIA con userspace propietario, CUDA ni
  componentes `Mixed`/`Proprietary` en los perfiles declarados; incluye
  `linux-firmware`/firmware como excepción de firmware no FOSS declarada
  (`FOSS_POLICY`), por lo que no se etiqueta como FOSS-only sin matices.
- `multilib` no se habilita en la base; solo un perfil que lo declare (por
  ejemplo Gaming) puede proponerlo mostrando el cambio antes de aplicarlo.
- Cualquier componente Mixed/Proprietary requiere inventario y confirmación
  explícita; nunca instalación silenciosa. No se usa `--skipinteg` ni se
  desactivan firmas.
- Los modelos de IA y datasets no viajan en la ISO ni se descargan solos.
- La selección de perfiles no debe activar configuraciones destructivas; no se
  afirma reversibilidad automática sin mecanismo real.

## 7. Solución de problemas

- **`archinstall --version` no es 4.5**: la configuración está validada contra
  4.5; no uses otra versión sin revisar el formato.
- **UEFI con preset BIOS o viceversa**: Archinstall rechaza bootloaders
  UEFI-only en BIOS o falta la ESP; arranca de nuevo con el preset correcto.
- **`Could not detect EFI system partition` en UEFI**: revisa que la partición
  `/boot` del layout tenga flags `["esp", "boot"]`; `["boot"]` solo no basta
  porque Archinstall 4.5 detecta ESP por `PartitionFlag.ESP` (`esp`). No uses
  layouts modificados manualmente sin `esp`.
- **Fallo al instalar paquetes `zankouria-*`**: el live debe tener el repo
  local Zankouria firmado con los paquetes (`zankouria-profiles` incluido) y
  la clave pública en el keyring live; una ISO Arch genérica no los tiene.
- **Fallo del post-install (`ERROR[...]`)**: el script falla cerrado si el
  `pacman.conf` destino tiene un `[zankouria]` no local, repos inesperados,
  mirrorlist inválido, `SigLevel` debilitado, clave dev o falta de paquetes
  Zankouria. También falla cerrado si falta `/etc/passwd`, el usuario destino o
  su home, si el UID/GID no es válido o si hay symlinks en las rutas de
  `.config`; el ownership de `.config` y `mimeapps.list` del usuario se ajusta
  al UID/GID de `/etc/passwd` (o `--user` en pruebas). Revisa el mensaje y el
  log de Archinstall; no continuar con una configuración dudosa.
- **Pantalla de login sin tema**: comprueba que `zankouria-branding` se
  instaló y que el greeter es `sddm` (no `plasma-login-manager`).
- **Repositorio Zankouria tras reiniciar**: es esperado que no exista
  `[zankouria]` en el sistema instalado hasta que haya repo de producción
  firmado (ZK-030/ZK-031). Consulta `/etc/zankouria/repo-status.txt` y
  `zankouria repo status`; no añadas un `file:///opt/zankouria` a mano.

Para el detalle técnico, formato de configuración, comportamiento verificado
de Archinstall 4.5, microcódigo y validación, consulta
[ARCHINSTALL.md](ARCHINSTALL.md).
