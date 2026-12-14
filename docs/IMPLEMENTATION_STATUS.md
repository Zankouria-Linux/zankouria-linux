# Estado de implementación

Actualizado: 2026-12-14. Rama: `feature/zankouria-rebrand`.

## Estado general

Fase de implementación de Zankouria 0.1 (alfa interno). La documentación fundacional está cerrada;
este documento registra qué se construyó, qué se probó y qué está bloqueado.

| Área | Estado |
|---|---|
| Documentación fundacional | Completada |
| Estructura del proyecto | Completada |
| `zankouria-base` | Implementado |
| `zankouria-cli` | Implementado; 27 pruebas |
| Branding y tema KDE | Paquetes implementados; render verificado |
| Repositorio local y firmas dev | Implementado |
| Perfil mkarchiso | Implementado |
| ISO y pruebas QEMU | BIOS 7/7 Passed; UEFI Blocked |
| Calamares | Bloqueado: no está en los repos de Arch |
| Firmware propietario | Excluido por política FOSS; limitación documentada |

## Entorno de build

- Host: CachyOS, sin permisos elevados usados.
- Construcción de paquetes: `makepkg` como usuario, sin instalar dependencias en el host.
- Construcción de ISO: contenedor Docker `archlinux:latest` con `--network host` y
  `--privileged` (necesario para loop devices y mounts de `mkarchiso`).
- Claves de desarrollo: fuera del repositorio, en `~/.zankouria-dev-keys`.

## Política de firmas

| Tipo | Clave | Uso |
|---|---|---|
| Desarrollo | Generada localmente, descartable | Testing de 0.1 |
| Testing | Pendiente de definir | Pre-beta |
| Producción | Pendiente de proceso independiente | Beta y posteriores |

La clave de desarrollo **no** es un ancla de confianza de producción. Se importa localmente en
la ISO de desarrollo con `pacman-key --lsign-key` y se documenta como tal.

## Incidencias resueltas durante el build

| Incidencia | Causa | Solución |
|---|---|---|
| `zankouria-base` no instalaba | `/etc/os-release` existía sin dueño y pacman aborta por conflicto | Se escribe desde `post_install`; el paquete provee `/usr/share/zankouria/os-release` |
| `mkarchiso` rechazaba bootmodes | `uefi.grub` y `uefi.systemd-boot` son incompatibles; `bios.syslinux.mbr` obsoleto | `uefi.systemd-boot` + `bios.syslinux`, con `syslinux` en la lista |
| `pacman` no sincronizaba `[zankouria]` | DB firmada con clave dev ausente en el chroot de build | Repo de build sin firmas; la ISO embebe el repo firmado y verifica en live |
| `makepkg` fallaba en `zankouria-keyring` | `.asc` interpretado como firma de fuente | Clave exportada en binario `.gpg` |
| `mkarchiso` usaba un `pacman.conf` anterior | Cachea `work/iso.pacman.conf` entre ejecuciones | Se limpia `work/` al inicio de cada build |

| Chroot de `pacstrap` fallaba con `Invalid argument` | Workspace en NTFS: pacman crea rutas con `:` (epoch) | Build en `/tmp` del contenedor; solo la ISO se copia al workspace |

| Initramfs sin hook `archiso` (shell de emergencia) | Faltaba `mkinitcpio-archiso` en la lista de paquetes | Se añade el paquete y `mkinitcpio -P` en customize |

| Login de root fallaba con `no shell` | Releng usa `/usr/bin/zsh`, no instalado en el perfil | `usermod -s /usr/bin/bash root` en customize |

## Artefactos

| Artefacto | Valor |
|---|---|
| ISO | `out/iso/zankouria-linux-0.1.0-x86_64.iso` (1,3 GB) |
| SHA-256 | `8e3f80f6df6e8a5483ff8e64377aabe9d3de79f3a5138e78556ecde75f11085a` |
| Paquetes | `zankouria-base`, `zankouria-cli`, `zankouria-keyring`, `zankouria-branding`, `zankouria-wallpapers`, `zankouria-kde-theme` |
| Repositorio | `out/repo/x86_64/zankouria.db.tar.zst` firmado |

## Resultados de pruebas (2026-12-14)

| Prueba | Estado | Evidencia |
|---|---|---|
| Validación de PKGBUILDs y Python | Passed | `make validate` |
| Construcción de paquetes | Passed | `out/logs/build-packages.log` |
| Firma de paquetes y repo | Passed | `out/repo/x86_64/*.sig` |
| Instalación/eliminación/reinstalación | Passed | `tests/integration/run.sh` |
| Arranque BIOS en QEMU | Passed | `out/logs/boot-test-bios.md` |
| Live + CLI + doctor + sddm + KWin | Passed | `out/logs/boot-test-bios.md` |
| pacman + repo Zankouria en live | Passed | `out/logs/boot-test-bios.md` |
| Arranque UEFI en QEMU | Blocked | OVMF no carga la ESP híbrida de mkarchiso 92 (CD ni USB) |
| Instalación con archinstall | Not Tested | Requiere flujo interactivo en disco virtual |
| Calamares | Blocked | No existe paquete en los repos de Arch |

## Limitaciones conocidas

- El ISO no incluye `linux-firmware` por política FOSS-only; WiFi/Bluetooth/GPU físicas pueden no funcionar.
- La ISO usa archinstall; Calamares queda para 0.2.
- El arranque UEFI requiere investigar la ESP híbrida de archiso 92 o probar en hardware real.
- La clave de desarrollo no es un ancla de confianza de producción.

## Bloqueos conocidos

1. **Calamares**: no existe paquete en los repos oficiales de Arch (verificado). Para 0.1 se
   incluye `archinstall` como instalador funcional y la configuración de Calamares queda en
   `iso/calamares/` lista para empaquetar en 0.2.
2. **Firmware**: el perfil FOSS-only excluye `linux-firmware`; WiFi/Bluetooth/GPU físicas
   pueden no funcionar en hardware real. En QEMU no aplica.
3. **QEMU gráfico**: las pruebas validan arranque e instalación, no rendimiento gráfico ni GPU.

## Estructura implementada

```text
packages/core/zankouria-base/       identidad y branding
packages/tools/zankouria-cli/       CLI en Python (stdlib)
packages/keyring/zankouria-keyring/ keyring de desarrollo (no producción)
repositories/scripts/          generación de clave dev
scripts/                       build, validación, ISO, QEMU
iso/profile/                   perfil mkarchiso
iso/calamares/                 configuración de Calamares (no empaquetado)
branding/                      logo, wallpaper, paleta, licencia
tests/unit/                    pruebas de la CLI
tests/integration/, tests/boot/ documentación de pruebas pendientes
```

## Construcción

```bash
make validate            # scripts, Python, PKGBUILDs, claves privadas
make build-packages      # makepkg, sin instalar nada
bash repositories/scripts/make-dev-key.sh
make build-repository    # repo-add --sign
make build-iso           # contenedor archlinux, mkarchiso
```

Registro de pruebas: se completa tras cada build. Estados: `Passed`, `Failed`, `Blocked`,
`Not Tested`.

