# Instalación de Zankouria Linux 0.1 con Archinstall

Guía de usuario para la instalación de referencia de 0.1. El único instalador
considerado en 0.1 es **Archinstall** (CLI). Calamares y `iso/calamares/` son
legado experimental, no están incluidos en la ISO 0.1 y no se usan aquí.

> Estado: integración **preparada y validada estáticamente** (presets,
> plantillas y pruebas). **No** se ha ejecutado una instalación real en VM ni en
> hardware con estos archivos; ZK-048/ZK-010 siguen pendientes. No se declara
> 0.1 instalable por este documento.

## Requisitos y alcance

- Versión fijada de Archinstall: **4.5** (`archinstall` 4.5-1 en `extra` de
  Arch Linux, empaquetado 2026-09-29; commit upstream `78982a6` del tag `4.5`).
- La ISO live de Zankouria debe incluir `archinstall` (ya está en
  `iso/profile/packages.x86_64`) y los paquetes Zankouria en el repositorio
  local de la ISO.
- Red: la instalación base+KDE usa repositorios oficiales de Arch, por lo que
  necesita red (Wi-Fi/Ethernet) o un mirror local. El repositorio Zankouria de
  producción y la prueba con red desconectada siguen pendientes (ZK-030/ZK-048).
- Firmware: BIOS (SeaBIOS/legacy) o UEFI. Secure Boot queda fuera de 0.1.
- Hardware mínimo orientativo para base+KDE: CPU x86_64, 4 GB RAM (8 GB
  recomendados para Plasma), 30 GB de disco para el layout de ejemplo (la
  plantilla UEFI usa 1 GiB ESP + 30 GiB raíz; amplía la raíz si vas a instalar
  perfiles de desarrollo/IA). No es una matriz certificada.
- Perfiles especializados (Development, AI/ML, Data Engineering, Local LLM,
  Gaming, GPU) **no** se instalan en la base y pueden requerir más disco, RAM,
  GPU, `multilib` y componentes Mixed/Proprietary con confirmación explícita.

## 1. Arrancar el entorno live

Arranca la ISO en el modo correspondiente a tu firmware y entra en la consola
del live. Comprueba el modo de arranque:

```bash
[ -d /sys/firmware/efi ] && echo UEFI || echo BIOS
```

Comprueba la versión del instalador:

```bash
archinstall --version   # debe informar 4.5
```

Los presets versionados viven en `installer/archinstall/presets/` del
repositorio. La ISO actual todavía no los copia automáticamente; para probar
esta integración en el live, copia el directorio `installer/archinstall/` al
medio live (por ejemplo a `/root/installer/archinstall/`) o clona el repositorio
en el live. La integración de estos archivos en la ISO la realizará el cambio
de perfil ISO correspondiente (fuera de este cambio).

## 2. Elegir preset y ejecutar Archinstall (recomendado)

Elige el preset según el firmware:

| Firmware | Preset | Bootloader |
|---|---|---|
| UEFI | `installer/archinstall/presets/zankouria-base-kde-uefi.json` | `systemd-boot` (ESP FAT32 en `/boot`) |
| BIOS | `installer/archinstall/presets/zankouria-base-kde-bios.json` | GRUB (flag `boot` en la raíz) |

Variantes mínimas sin escritorio (solo base + `zankouria-base` +
`zankouria-cli`): `zankouria-minimal-uefi.json` y
`zankouria-minimal-bios.json`.

```bash
# UEFI
archinstall --config installer/archinstall/presets/zankouria-base-kde-uefi.json

# BIOS
archinstall --config installer/archinstall/presets/zankouria-base-kde-bios.json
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
- `network_config.type = "nm"`: NetworkManager + `wpa_supplicant` (+ applet en
  KDE).
- `profile_config`: `Desktop` / `KDE Plasma` (`plasma-meta`), greeter `sddm`
  (necesario para el tema SDDM de `zankouria-branding`), driver
  `All open-source` (FOSS-only; sin userspace NVIDIA propietario).
- `locale_config`: teclado `us`, locale `en_US.UTF-8`, consola `default8x16`;
  `timezone: UTC`; `ntp: true`. Puedes cambiarlos en la TUI antes de instalar.
- `app_config`: PipeWire, Bluetooth y fuentes Noto/DejaVu (en KDE).
- `swap`: zram con `zstd`; `pacman_config`: color y 5 descargas paralelas.
- `packages`: `zankouria-base`, `zankouria-cli`, `zankouria-branding`,
  `zankouria-wallpapers`, `zankouria-kde-theme` (en KDE). En mínimo solo
  `zankouria-base` y `zankouria-cli`.
- `custom_commands`: un único aviso no destructivo que escribe
  `/etc/zankouria/perfiles-pendientes.txt`; no instala nada, no toca repos y no
  ejecuta perfiles.

`zankouria-keyring` no se incluye: es un paquete solo de desarrollo, con
`sha256sums=('SKIP')`, y la clave dev no está versionada en Git.

## 3. Instalación desatendida (avanzada, no recomendada aún)

Archinstall 4.5 admite `--config` + `--creds` + `--silent`. Para un flujo
desatendido necesitas:

1. Un `disk_config` revisado. No hay ningún dispositivo real en los presets;
   las plantillas de `installer/archinstall/disk-layouts/` usan
   `/dev/CHANGE_ME` y `wipe: true`, y **borran el disco**. Sustituye
   `/dev/CHANGE_ME` por el dispositivo correcto solo tras revisar el layout.
2. Un archivo de credenciales basado en
   `installer/archinstall/credentials.example.json`, con hashes yescrypt en
   lugar de los placeholders. Genera hashes con
   `mkpasswd -m yescrypt` (paquete `whois`) y guarda el archivo con permisos
   `600`; no lo subas a Git. También puedes usar la TUI para introducir las
   contraseñas, que es lo recomendado.
3. Revisar que `[ -d /sys/firmware/efi ]` coincida con el preset (UEFI vs BIOS).

```bash
archinstall --config /ruta/config-revisado.json --creds /ruta/creds.json --silent
```

Advertencias:

- `--silent` desactiva todas las confirmaciones. No lo uses con las plantillas
  de disco sin revisar el dispositivo y aceptar que se borra.
- No uses `TrustAll` en repositorios; la política de Zankouria lo prohíbe.
- No ejecutes particionado destructivo sobre discos con datos en pruebas.
- La automatización QCOW2 con red desconectada (ZK-048) aún no existe.

## 4. Plantillas de disco (opcionales)

`installer/archinstall/disk-layouts/` contiene dos fragmentos `disk_config`
válidos para Archinstall 4.5:

- `uefi-gpt-ext4.json`: ESP FAT32 de 1 GiB en `/boot` con flag `boot` + raíz
  ext4 de 30 GiB.
- `bios-mbr-ext4.json`: raíz ext4 de 30 GiB con flag `boot` (GRUB en MBR).

Son plantillas **destructivas** (`wipe: true`) con dispositivo placeholder
`/dev/CHANGE_ME`. Están pensadas para revisión, VM o automatización futura, no
para copiarlas sin más a un equipo real. Ver
`installer/archinstall/disk-layouts/README.md`.

## 5. Primer arranque

Tras reiniciar y entrar en KDE Plasma con tu usuario:

```bash
zankouria doctor
zankouria repo status
```

Comprueba SDDM con tema Zankouria, NetworkManager, PipeWire y el tema oscuro.
Limitaciones conocidas de la integración actual:

- El `/etc/pacman.conf` live contiene `[zankouria] Server =
  file:///opt/zankouria/repo/$arch`; Archinstall copia la configuración de
  pacman del live al sistema instalado, pero esa ruta local no existe tras
  reiniciar. La configuración del repositorio Zankouria de producción/keyring
  en el sistema instalado sigue pendiente (ZK-030/ZK-031/ZK-032/ZK-047/ZK-048).
- El primer arranque, SDDM y `zankouria doctor` en el sistema instalado no se
  han probado end-to-end en este cambio.
- `zankouria-keyring` de desarrollo no se instala.

## 6. Perfiles opcionales: qué instala la base y cómo elegir después

La instalación base+KDE **no** instala Development, AI/ML, Data Engineering,
Local LLM, Gaming ni add-ons de GPU. La base incluye:

- Arch base (`base`, `sudo`, `linux`, `linux-firmware`, `mkinitcpio`),
  NetworkManager, PipeWire, Bluetooth, fuentes y herramientas mínimas del
  perfil Desktop de Archinstall (`nano`, `vim`, `openssh`, `htop`, `wget`,
  `smartmontools`, `xdg-utils`).
- KDE Plasma (`plasma-meta`), SDDM, zram `zstd`, `fstrim.timer`.
- Paquetes Zankouria de identidad/marca (solo en KDE).

Los perfiles opcionales se seleccionan **después de instalar**, ya en el
sistema instalado, con la CLI `zankouria` (Agente 4) y el contrato común de
perfiles v1.0 de `zankouria-packages` (Agente 1: `profiles/README.md`,
`profiles/schema/profile.schema.json`, `profiles/validate_profiles.py`,
`profiles/catalog/verified-packages.yaml`, manifiestos YAML
`profiles/<id>/profile.yaml` y `profiles/addons/<id>/profile.yaml`). Este
repositorio no duplica schema, IDs ni listas de paquetes, y no activa perfiles
automáticamente. El aviso `/etc/zankouria/perfiles-pendientes.txt` recuerda el
flujo:

```bash
zankouria profile list              # IDs, descripción, requisitos y licencias
zankouria profile show <id>         # vista previa: paquetes, repos, multilib, espacio, Mixed/Proprietary
zankouria profile apply <id>        # pide confirmación explícita antes de cambiar nada
```

IDs del contrato v1.0:

- Base implícita: `base` (`kind: base`, `default_enabled: true`; se incluye en
  toda composición).
- Perfiles especializados (`default_enabled: false`): `development`, `ai-ml`,
  `data-engineering`, `local-llm`, `gaming`.
- Add-ons GPU (`kind: gpu-compute`, `default_enabled: false`,
  `driver_auto_install: false`): `amd-gpu-compute`, `nvidia-gpu-compute`,
  `intel-gpu-compute`.

Contrato de integración esperado con Agente 4 (la fuente de verdad de
composición es `python3 profiles/validate_profiles.py resolve --profile ID
[--profile ID ...] --json` en `zankouria-packages`):

- `profile list` debe listar los perfiles disponibles con ID estable, nombre,
  `kind`, tamaño aproximado, requisitos de hardware, si requiere `multilib` y
  si incluye componentes Mixed/Proprietary.
- `profile show <id>` debe previsualizar el resultado de `resolve` sin
  modificar el sistema: `packages` por rol, `pacman_packages`,
  `upstream_packages`, `warnings`, `hardware_requirements`,
  `license_summary` y `requires_explicit_consent`.
- `profile apply <id>` debe mostrar la vista previa y exigir confirmación
  explícita; un modo no interactivo solo puede existir con una bandera
  explícita (`--yes`) que el instalador nunca pasa automáticamente. Si el
  resultado incluye `Mixed`/`Proprietary` o `requires_explicit_consent: true`,
  debe mostrar el inventario no libre y pedir consentimiento explícito.
- Un ID desconocido (`UNKNOWN_PROFILE`), un conflicto (`PROFILE_CONFLICT`),
  arquitectura incompatible (`ARCHITECTURE_INCOMPATIBLE`), dependencia
  inexistente/ciclo, paquete no verificado (`PACKAGE_NOT_VERIFIED`) o
  `license_class: Unknown` deben fallar cerrado y sin cambios parciales.
- `source: multilib` requiere advertencia explícita y que el usuario habilite
  `[multilib]` en `pacman.conf`; `source: upstream` (wheels/venv) no se instala
  automáticamente por el instalador 0.1; AUR no es admisible en perfiles
  activos.
- Los add-ons GPU no instalan drivers automáticamente
  (`driver_auto_install: false`) ni se auto-seleccionan por detección de GPU.
- Ningún perfil se instala en segundo plano, como hook automático ni durante
  `archinstall`.

Familias de perfiles previstas y lo que el usuario debe entender:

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

Reglas de licencia y seguridad que la CLI y la documentación del catálogo deben
mantener:

- La base es FOSS-only: no incluye driver NVIDIA con userspace propietario,
  CUDA, firmware propietario opcional ni componentes `Mixed`/`Proprietary`.
- `multilib` no se habilita en la base; solo un perfil que lo declare (por
  ejemplo Gaming) puede proponerlo, mostrando el cambio antes de aplicarlo.
- Cualquier componente Mixed/Proprietary requiere inventario y confirmación
  explícita; nunca instalación silenciosa.
- Los modelos de IA y datasets no viajan en la ISO ni se descargan solos.
- La selección de perfiles no debe activar configuraciones destructivas.

## 7. Solución de problemas

- **`archinstall --version` no es 4.5**: la configuración está validada contra
  4.5; no uses otra versión sin revisar el formato (el esquema cambia entre
  versiones).
- **UEFI con preset BIOS o viceversa**: Archinstall rechaza bootloaders
  UEFI-only en BIOS o falta la ESP; arranca de nuevo con el preset correcto.
- **Fallo al instalar paquetes `zankouria-*`**: el live debe tener el
  repositorio local Zankouria y la clave dev firmada en el keyring live; en una
  ISO Arch genérica esos paquetes no existen.
- **Pantalla de login sin tema**: comprueba que `zankouria-branding` se
  instaló y que el greeter es `sddm` (no `plasma-login-manager`).
- **Repositorio Zankouria tras reiniciar**: ver limitación conocida en la
  sección 5.

Para el detalle técnico, formato de configuración y validación, consulta
[ARCHINSTALL.md](ARCHINSTALL.md).
