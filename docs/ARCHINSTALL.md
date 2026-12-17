# Integración de Archinstall en Zankouria Linux 0.1

Referencia técnica de la integración versionada en
`installer/archinstall/`. La guía de uso está en [INSTALLATION.md](INSTALLATION.md).

## Estado y decisión

- Decisión 0.1: **Archinstall** es el único instalador de referencia;
  Calamares queda fuera de 0.1 y `iso/calamares/` es legado experimental no
  usado.
- Versión objetivo fijada: **Archinstall 4.5** (`archinstall` 4.5-1 en `extra`,
  build 2026-09-29; tag upstream `4.5`, commit
  `78982a624824aa415f59bf88c515676a589e3c55`). No se parchea Archinstall ni se
  depende de forks: se usa su configuración JSON nativa (`--config`,
  `--creds`), su TUI y `custom_commands`.
- Este cambio **no** modifica `scripts/build-iso.sh`,
  `scripts/iso-build-inner.sh`, `scripts/build-packages*`, `tools/*`,
  `dependencies.lock`, `iso/calamares/`, ADR/backlog ni perfiles/paquetes de
  otros agentes. Tampoco integra todavía los presets en la ISO ni ejecuta una
  instalación real.

## Auditoría del estado inicial (main `3b900cf5`)

Lo que existe realmente:

| Área | Estado observado |
|---|---|
| Instalador en ISO | `archinstall` está en `iso/profile/packages.x86_64`; no hay configuración de Archinstall versionada (`presets`, `disk-layouts`, `--config`, creds) |
| Calamares | `iso/calamares/` legado (settings, branding, unpackfs), no empaquetado, fuera de 0.1; no se tocó |
| Arranque live | Perfil mkarchiso con BIOS syslinux y UEFI systemd-boot; validado live en QEMU y T480s |
| Repositorio en live | `/etc/pacman.conf` live con `[zankouria] file:///opt/zankouria/repo/$arch`, `SigLevel = Required DatabaseOptional`; repo y clave dev en la ISO; `zankouria-dev-key.service` importa la clave dev en live |
| Paquetes propios | `zankouria-base`, `zankouria-cli`, `zankouria-branding`, `zankouria-wallpapers`, `zankouria-kde-theme`; `zankouria-keyring` es solo dev (`sha256sums=('SKIP')`, clave dev fuera de Git) |
| KDE/branding | KDE Plasma + SDDM + tema `zankouria` provisto por `zankouria-branding` (`/etc/sddm.conf.d/10-zankouria-theme.conf`), tema/autostart en `zankouria-kde-theme`; live aplica tema a `/etc/skel` |
| Red/audio | NetworkManager y PipeWire en live; no había configuración de instalado |
| Usuarios/locale/red | Live crea `zankouria` sin contraseña y autologin SDDM; no había flujo de usuario instalado ni locale/timezone de instalado |
| Primer arranque | Sin flujo validado; `/etc/pacman.conf` live copiado por Archinstall apuntaría a `file:///opt/zankouria/repo/$arch`, inexistente tras reiniciar; repo/keyring de producción pendientes |
| Pruebas | `tests/ci` con 67 pruebas (hosted-safe); sin pruebas de configuración Archinstall; `tests/boot/README.md` marca instalación como `Not Tested` |

Lo que faltaba para una experiencia Archinstall coherente: presets versionados
UEFI/BIOS con KDE/SDDM/NetworkManager/branding, plantillas de disco separadas y
seguras, validación estática del formato 4.5, documentación de usuario y un
diseño explícito para perfiles opcionales sin instalarlos en la base.

## Formato de Archinstall 4.5 verificado en upstream

Fuente: repositorio `archlinux/archinstall` tag `4.5` (`archinstall/lib/args.py`,
`archinstall/lib/models/*.py`, `docs/cli_parameters/config/*.rst`) y ficha del
paquete Arch `extra/archinstall 4.5-1` consultada el 2026-12-17. Notas:

- `--config` acepta JSON; no hay soporte nativo de YAML. Los ejemplos antiguos
  (`examples/config-sample.json`, `schema.json` de la raíz del repo upstream)
  están desactualizados o tienen JSON inválido; la referencia real son los
  modelos/dataclasses del tag 4.5.
- Claves usadas por los presets, validadas contra `ArchConfig.from_config`:
  `version`, `script`, `hostname`, `kernels`, `locale_config`, `timezone`, `ntp`,
  `bootloader_config` (`bootloader` ∈ `Systemd-boot`, `Grub`, `Efistub`,
  `Limine`, `Refind`; `uki`, `removable`), `network_config` (`type` ∈ `iso`,
  `nm`, `nm_iwd`, `iwd`, `manual`), `profile_config` (`profile.main` `Desktop`
  o `Minimal`, `profile.details` `["KDE Plasma"]`, `custom_settings` con
  `plasma_flavor`, `gfx_driver`, `greeter`), `app_config` (`audio_config`,
  `bluetooth_config`, `fonts_config`, etc.), `packages`, `pacman_config`,
  `swap`, `custom_commands`.
- `bootloader` de primer nivel es legado; se usa `bootloader_config`.
- `auth_config` en 4.5 no parsea usuarios: los usuarios y `root_enc_password`
  se leen en el nivel superior (normalmente desde `--creds`), con
  `enc_password` yescrypt o `!password` en claro (no se usa en claro).
- `profile_config.profile.path` carga perfiles Python/URL; se rechaza en los
  presets para evitar código arbitrario.
- `custom_commands` se ejecuta dentro del sistema instalado con `arch-chroot`
  al final de la instalación; se usa solo para un aviso no destructivo.
- `--dry-run` existe, pero esta integración no lo ejecuta en tests porque
  Archinstall 4.5 no está instalado en el entorno de validación hosted-safe; la
  validación es estática con `installer/archinstall/validate.py`.

## Diseño de archivos

```text
installer/archinstall/
├── README.md                         resumen de uso y versión fijada
├── validate.py                       validador estático (stdlib; no toca discos)
├── credentials.example.json          plantilla --creds con placeholders
├── presets/
│   ├── zankouria-base-kde-uefi.json  UEFI systemd-boot + KDE + branding
│   ├── zankouria-base-kde-bios.json  BIOS GRUB + KDE + branding
│   ├── zankouria-minimal-uefi.json   UEFI mínimo sin escritorio
│   └── zankouria-minimal-bios.json   BIOS mínimo sin escritorio
└── disk-layouts/
    ├── README.md                     advertencia destructiva y uso
    ├── uefi-gpt-ext4.json            ESP 1 GiB + raíz ext4 30 GiB (placeholder)
    └── bios-mbr-ext4.json            raíz ext4 30 GiB con flag boot (placeholder)
```

Decisiones de diseño:

- **Sin `disk_config` en los presets.** El particionado destructivo se elige en
  la TUI de Archinstall con confirmación. Las plantillas de disco viven
  separadas, usan `/dev/CHANGE_ME` y `wipe: true`, y están documentadas como
  destructivas; el validador rechaza dispositivos reales en plantillas.
- **Sin credenciales en presets.** Los presets no contienen usuarios, hashes ni
  contraseñas; `credentials.example.json` solo tiene placeholders. El
  validador rechaza claves de contraseña/hash en presets y hashes reales en la
  plantilla.
- **Base ligera y FOSS-only.** `gfx_driver: All open-source`, sin NVIDIA con
  userspace propietario, sin `multilib`/`testing` (`additional-repositories`
  ausente) y sin paquetes de perfiles especializados. KDE usa `plasma-meta` y
  greeter `sddm` para el tema de `zankouria-branding`.
- **Paquetes propios verificados.** Solo los cinco paquetes existentes en
  packages/branding (`zankouria-base`, `zankouria-cli`, `zankouria-branding`,
  `zankouria-wallpapers`, `zankouria-kde-theme`); mínimo solo base+CLI porque
  branding depende de KDE/SDDM. Se excluye `zankouria-keyring` (dev, `SKIP`).
- **Aviso no destructivo de perfiles.** `custom_commands` escribe
  `/etc/zankouria/perfiles-pendientes.txt` con `install -d`/`printf`; no ejecuta
  `zankouria profile apply`, no usa red, no toca `pacman` ni servicios.
- **Configuración de credenciales.** `credentials.example.json` usa claves de
  nivel superior `root_enc_password` y `users` (`username`, `enc_password`,
  `sudo`, `groups`) compatibles con `--creds` de 4.5.

## Selección de perfiles (contrato con Agentes 1 y 4)

Archinstall 4.5 no ofrece una pantalla de perfiles Zankouria; su
`profile_config` solo selecciona escritorio/servidor de Arch. Por tanto la
selección de perfiles opcionales se diseña como paso posterior mediante la CLI
`zankouria` (Agente 4, packages) sobre el contrato común v1.0 de Agente 1
(handoff leído en
`agent-01-evidence/profile-contract-handoff.md`, 2026-12-17, base packages
`2f6aa02f9eb18165c922d38d20fa11cf8331304b`):

- Fuente de verdad en `zankouria-packages/profiles/`: manifiestos YAML
  `profile.yaml`, `schema/profile.schema.json` (Draft 2020-12), validador
  `validate_profiles.py`, catálogo verificado `catalog/verified-packages.yaml`.
  IDs: `base` (implícito, `default_enabled: true`), `development`, `ai-ml`,
  `data-engineering`, `local-llm`, `gaming`, y add-ons GPU
  `amd-gpu-compute`, `nvidia-gpu-compute`, `intel-gpu-compute`.
- El resolutor de packages `validate_profiles.py resolve --profile ID
  [--profile ID ...] --json` devuelve `ok`, `schema_version`, `profiles`,
  `packages` por rol, `pacman_packages`, `upstream_packages`, `warnings`,
  `hardware_requirements`, `license_summary`, `requires_explicit_consent` y
  `documentation`; falla cerrado ante `UNKNOWN_PROFILE`, `PROFILE_CONFLICT`,
  `ARCHITECTURE_INCOMPATIBLE`, `DEPENDENCY_CYCLE`, `UNKNOWN_DEPENDENCY`,
  `PACKAGE_NOT_VERIFIED`, `LICENSE_UNKNOWN_FORBIDDEN`, etc.
- Contrato de CLI esperado (Agente 4): `zankouria profile list` (IDs,
  requisitos, multilib, Mixed/Proprietary), `zankouria profile show <id>`
  (vista previa sin cambios del resultado de `resolve`) y
  `zankouria profile apply <id>` (vista previa + confirmación explícita; modo
  no interactivo solo con bandera explícita que el instalador nunca pasa).
- Reglas del contrato que la CLI debe respetar: `Mixed`/`Proprietary` solo en
  perfiles no-base con justificación/warnings y consentimiento explícito
  (`requires_explicit_consent: true` en add-ons con paquetes no libres);
  `source: multilib` con advertencia y habilitación manual de `[multilib]`;
  `source: upstream` separado en `upstream_packages` y no instalado
  automáticamente por el instalador 0.1; AUR rechazado en perfiles activos;
  `driver_auto_install: false` y ningún add-on GPU se auto-selecciona; modelos
  y datasets de IA no se incluyen.
- Este repositorio no duplica schema, IDs ni listas de paquetes de perfiles; el
  handoff v1.0 está definido y su catálogo/implementación se publica en la rama
  local de Agente 1 en packages. La CLI `profile` de Agente 4 sigue pendiente;
  el preset solo deja un aviso no destructivo en el sistema instalado.

## Validación y pruebas

`python3 installer/archinstall/validate.py` valida estáticamente todos los
JSON versionados (sin invocar `archinstall`, `pacman`, `parted` ni discos):

- claves y enums de Archinstall 4.5 usados por los presets;
- preset UEFI ↔ `Systemd-boot`, BIOS ↔ `Grub`; KDE ↔ `Desktop`/`KDE Plasma` +
  `sddm` + cinco paquetes Zankouria; mínimo ↔ `Minimal` + base/CLI;
- ausencia de `disk_config`, credenciales, `multilib`/`testing`, perfiles
  Python/URL y comandos peligrosos en presets;
- plantillas de disco: `manual_partitioning`, dispositivo placeholder,
  `wipe: true`, UUIDs, alineación 1 MiB, sin solapamientos, raíz ext4, ESP
  FAT32 en UEFI, flag `boot` en BIOS;
- plantilla de credenciales sin hashes reales ni contraseñas en claro.

Pruebas nuevas en `tests/ci/test_archinstall_config.py` (unittest, stdlib,
hosted-safe; se ejecutan con `make test-ci` y `make test`):

- validación positiva de los cuatro presets, dos plantillas y credenciales;
- selección mínima vs base+KDE y consistencia de paquetes Zankouria;
- flujos UEFI/BIOS (bootloader y layout coherentes);
- negativas: perfil desconocido, driver NVIDIA Mixed/Proprietary en base,
  `multilib` en base, secreto en preset, `disk_config` en preset, plantilla con
  dispositivo real, comando `pacman`/`profile apply`, `TrustAll`, credenciales
  con hash real, dependencia/paquete desconocido, layout solapado o
  desalineado;
- seguridad: `validate.py` no importa ni ejecuta subprocess/herramientas de
  disco y los presets no contienen secretos.

Limitación: no se ejecutó `archinstall --dry-run` ni instalación real en VM,
QCOW2, BIOS/UEFI ni hardware; no se generó ISO. Las pruebas son estáticas.

## Dependencias y riesgos

| Dependencia | Qué falta / riesgo |
|---|---|
| Agente 1 (contrato de perfiles) | Handoff v1.0 recibido (2026-12-17); catálogo/validador/manifiestos se publican en su rama local de packages; mantener alineados IDs y campos |
| Agente 4 (CLI Zankouria) | Implementar `zankouria profile list/show/apply` consumiendo `validate_profiles.py resolve --json`, con vista previa y confirmación; sin eso el aviso post-install solo informa |
| Integración ISO / repositorio (Agentes 2/5/6/7/8) | Copiar `installer/archinstall/` a la ISO; resolver repo Zankouria de producción/keyring en el sistema instalado; el live actual apunta a `file:///opt/zankouria/repo/$arch` |
| ZK-048/ZK-010 | Prueba real de instalación QCOW2 con red desconectada, primer arranque, KDE/SDDM/doctor; no ejecutada |
| Archinstall upstream | Versión 4.5 fijada; cambios de esquema en versiones futuras exigen revisar validador/presets |

Riesgos principales: instalar desde una ISO Arch sin repo Zankouria fallará en
los paquetes propios; copiar las plantillas de disco sin revisar puede borrar un
disco (por eso usan placeholder y no están en presets); el repo Zankouria
copiado del live queda roto tras reiniciar hasta cerrar la cadena de
repositorio/keyring; no hay evidencia end-to-end de arranque instalado.

## Recomendación

Aceptar la integración como base versionada y validada estáticamente, pero
mantener ZK-047/ZK-048/ZK-049/ZK-010 abiertas. Antes de declarar 0.1
instalable: (1) alinear el contrato de perfiles con Agente 1/4, (2) integrar
presets y aviso en la ISO, (3) resolver repo/keyring del sistema instalado,
(4) ejecutar instalación real UEFI y BIOS en QCOW2 con red desconectada y
primer arranque, y (5) añadir pruebas de esas ejecuciones.
