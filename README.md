# Zankouria Linux

Distribución Linux en desarrollo, basada en Arch Linux, especializada en desarrollo de
Inteligencia Artificial y Machine Learning, con entorno profesional de ingeniería de
software, productividad y gaming.

**Estado: alfa interno arrancable en BIOS y UEFI (QEMU y validación física acotada en un
ThinkPad T480s). Existe una ISO de referencia no publicada, tres repositorios públicos y una
base técnica inicial; no hay versión instalable validada ni hardware certificado.**

## Qué es Zankouria

Zankouria Linux es un proyecto independiente que utiliza Arch Linux como upstream. No está
afiliado, patrocinado ni aprobado por el proyecto Arch Linux. Se identifica siempre como
"basada en Arch Linux" y no utiliza sus marcas ni logotipos.

La propuesta no es "Arch con paquetes de IA instalados". Es una capa mantenida encima del
upstream: repositorios propios, snapshots fechados, integración de GPU transparente en
licencias, instalador, herramientas de diagnóstico y una política FOSS auditable.

## Especialización

1. AI/ML: Python, PyTorch, JAX, frameworks de LLM, inferencia y serving.
2. Desarrollo: C/C++, Rust, Go, Java, contenedores, bases de datos, depuración.
3. Productividad: KDE Plasma en Wayland, aplicaciones de escritorio.
4. Gaming: Mesa, Vulkan, Wine, DXVK, VKD3D-Proton, Gamescope, MangoHud, GameMode.

El soporte de hardware es por niveles de evidencia. "Disponible en un repositorio" no
significa "soportado": ver [PLATFORM_MATRIX.md](docs/PLATFORM_MATRIX.md).

## Política FOSS

El núcleo de Zankouria es software libre. La integración oficial de NVIDIA incluye componentes
propietarios y se declara como tal, con inventario y consentimiento explícito. Existen dos
perfiles de instalación:

- `foss-only`: solo componentes con licencia libre verificada.
- `nvidia-official`: añade driver, userspace y compute de NVIDIA, con divulgación previa.

No se presenta el driver NVIDIA como software libre por usar módulos de kernel abiertos.
Ver [FOSS_POLICY.md](docs/FOSS_POLICY.md) y [LICENSE_POLICY.md](docs/LICENSE_POLICY.md).

## Arquitectura

```mermaid
flowchart TB
    A["Arch Linux upstream"] --> B["Snapshots Zankouria"]
    B --> C["Repositorios Zankouria"]
    C --> D["Metapaquetes y perfiles"]
    D --> E["ISO e instalador"]
    C --> F["CLI zankouria"]
    E --> G["Sistema instalado"]
    G --> F
```

Detalle en [ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Repositorios

El código vive en tres repositorios públicos:

| Repo | Contenido |
|---|---|
| [zankouria-linux](https://github.com/Zankouria-Linux/zankouria-linux) | Documentación, ISO, scripts de build y CI |
| [zankouria-packages](https://github.com/Zankouria-Linux/zankouria-packages) | PKGBUILDs propios, CLI y pruebas unitarias |
| [zankouria-branding](https://github.com/Zankouria-Linux/zankouria-branding) | Identidad visual, tema KDE y wallpapers |

`dependencies.lock` fija el commit exacto de packages y branding que consume el build.

## Implementación (0.1-alpha)

| Componente | Estado |
|---|---|
| Estructura, Makefile y validación | Implementado |
| `zankouria-base` (identidad, branding) | Paquete construido e instalado en live |
| `zankouria-cli` (doctor, gpu, repo) | Paquete construido y probado (27 tests) |
| Repositorio local firmado (clave dev) | Implementado; faltan claves y repo de producción |
| Branding, wallpapers y tema KDE | Paquetes construidos; render verificado; SDDM sin captura |
| Perfil mkarchiso + KDE + archinstall | ISO corregida construida; BIOS/UEFI QEMU y T480s físico validados; instalación con `archinstall` pendiente |
| Calamares | Integración live preparada (paquete `zankouria-calamares` + `zankouria-calamares-config`, menú Install Zankouria; `kdialog` explícito en la ISO para Welcome en destino Calamares y vía `zankouria-cli` en Archinstall); instalación real en QEMU pendiente |
| ISO y pruebas QEMU | ISO `out/iso/zankouria-linux-0.1.0-x86_64.iso`; BIOS/UEFI QEMU PASS documentado; sin firma criptográfica ni reproducibilidad |

Comandos:

```bash
make check-deps
make deps
make validate
make build-packages
make build-repository
make build-iso
make test
```

`make build-packages` construye los nueve paquetes en chroot limpio con devtools
dentro de un contenedor Arch aislado. El modo `snapshot-experimental` requiere el
snapshot Arch definido por D (`ZANKOURIA_ARCH_SNAPSHOT_ID`,
`ZANKOURIA_ARCH_SNAPSHOT_DIR`, `ZANKOURIA_ARCH_SNAPSHOT_LOCK`,
`ZANKOURIA_TRUST_DOMAIN` y `ZANKOURIA_PACMAN_CONF` renderizado), un verificador
`verify-arch-snapshot` (preferentemente `tools/zk032/verify-arch-snapshot`) cuyo
SHA-256 coincide con el pin versionado `config/verify-arch-snapshot.sha256`, y
un reporte estricto del contrato experimental común v1 (fresh, `result=pass`,
`scope=experimental`, `trust_domain=upstream-arch`, `release_ready=false`,
blockers `ZK-030`/`ZK-007`, checks completos y hashes de verificador/snapshot/lock
coincidentes). El builder estagea inputs exactos con `build_inputs_sha256`
(manifiesto host `build-inputs.host.json` intacto + manifiesto final
`build-inputs.json` con `container_inputs`, verificados por separado), verifica
el árbol/checksums del snapshot y el keyring fijado, valida la configuración
efectiva de pacman dentro del chroot y ejecuta `makepkg --verifysource` como
usuario no root antes de construir cada paquete con `arch-nspawn` +
`makepkg` no root (sin `--skipinteg`/flags equivalentes; no se usa
`makechrootpkg`). El contenedor monta solo el directorio del build actual en
`/out` y se ejecuta sin `--privileged` con allowlist explícita de capacidades,
seccomp por defecto, `no-new-privileges`, cgroup namespace privado y sin
dispositivos del host; el usuario interno `builder` usa UID/GID distinto del
host, sin `sudo`/`su`/sudoers (la limpieza de binarios de elevación se repite
tras instalar dependencias que puedan reinstalar `pkexec`) ni acceso de
escritura a `out/`, evalúa PKGBUILDs solo como `builder` y las dependencias se
preinstalan como root antes del build no root con `--no-new-privileges=yes`. La
persistencia en `/out` ajusta ownership/permisos solo en los caminos
escribibles del build y no atraviesa los montajes `:ro` internos. El contenedor
requiere la imagen builder local fijada por
`builder-image/builder-image.lock.json` (`zankouria-builder:2026-12-16-v1`, ID
`sha256:18ac9b4b33f0adc50eea65e5463bcad46bc09974e45208cae28afeb4433340f1`,
definición `dd11b883…`, plataforma `linux/amd64` y 219 paquetes/toolchain
verificados por `builder-image/verify-image.py --locked-local-image`; la
`archlinux:latest` stock no trae `python3` y ya no es default ni fallback
silencioso). Opcionalmente `ZANKOURIA_BUILDER_OCI_ARCHIVE` verifica el archivo
OCI local (SHA-256/manifiesto/config/layers) contra el lock; la imagen es local
y no se publica en registry. Los modos
`release-candidate` y `production-release` fallan cerrado mientras no exista la
cadena de confianza aprobada (ZK-030/ZK-007); `release_ready=false` nunca
autoriza producción. La prueba explícita
`ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1` sigue disponible y se marca como
NON-REPRODUCIBLE/experimental. `make test-build-contract` ejecuta las pruebas de
contrato del builder con dobles controlados (no es un build real de snapshot).
Para generar un bundle offline de snapshot consumible por
`zankouria-packages` (`validate-offline-bundle --stage hashes`) se usa
`scripts/export-offline-bundle.sh` (contrato offline snapshot v1.0; layout con
`OFFLINE-BUNDLE.json`, `snapshot/` exacto y `config/{pacman.conf,mirrorlist.conf,keyring.conf}`;
no publica ni declara release). Ver
[docs/CLEAN_CHROOT_BUILD.md](docs/CLEAN_CHROOT_BUILD.md).

Estado detallado, bloqueos y registro de pruebas: [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md).

## Estado actual

- Documentación fundacional: 26 documentos en `docs/` y 18 ADRs (13 aprobadas, 5 pendientes).
- Gates de separación 0-3 aprobados históricamente, con evidencia formal detallada pendiente de conservar/verificar. `zankouria-linux` tiene `main`=`origin/main`=`7091227`; `zankouria-packages` y `zankouria-branding` están fijados en `dependencies.lock` en `de681ebb` y `c91df2d7` (no en `7091227`). ZK-001 (tags/transporte) y ZK-006 (evidencia formal de Gates) permanecen `PARTIAL`; ZK-007 `PARTIAL`.
- Paquetes y repositorio local: nueve paquetes firmados con clave de desarrollo; sin claves, snapshots ni repo remoto de producción. ZK-020 `PARTIAL`: exploración devtools validada; integración pendiente en `zankouria-linux` con colaboración de `zankouria-packages` y `zankouria-branding`.
- ISO de referencia ZK-040: SHA-256 `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122`; BIOS/UEFI validados en QEMU y T480s probado; sin instalación a disco, firma de ISO ni reproducibilidad demostrada.
- CI remota: workflow `ci` verde en merge de PR #1, PR #2 y `main` para validación/paquetes; no cubre ISO, QEMU, tests estáticos, hardware, firma ni reproducibilidad.
- Soporte NVIDIA: arquitectura definida, sin validación física ni integración en el instalador de 0.1.

No se afirma compatibilidad universal de hardware, instalación a disco ni estabilidad. La
instalación de referencia de 0.1 es `archinstall`; Calamares se integra en la ISO live como instalador gráfico alternativo y su instalación real sigue pendiente de validación QEMU (ver [docs/LIVE_ISO.md](docs/LIVE_ISO.md)).

## Roadmap

| Versión | Alcance |
|---|---|
| 0.1 | Base Arch, branding, repo y keyring firmados, CLI, KDE, ISO BIOS/UEFI reproducible, instalación con `archinstall` |
| 0.2 | Workstation de desarrollo |
| 0.3 | AI/ML en CPU |
| 0.4 | GPU: AMD, Intel y NVIDIA oficial (open + legacy 580) |
| 0.5 | Gaming y productividad |
| 0.6 | Aceleración AI/ML y serving |
| 1.0 | Estable, documentado y con gobernanza |

Detalle en [ROADMAP.md](docs/ROADMAP.md).

## Documentación

| Documento | Contenido |
|---|---|
| [VISION.md](docs/VISION.md) | Audiencia, principios, no-objetivos |
| [PROJECT_GOALS.md](docs/PROJECT_GOALS.md) | Objetivos medibles |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | Capas, repositorios, flujos |
| [FOSS_POLICY.md](docs/FOSS_POLICY.md) | Clases de licencia y perfiles |
| [LICENSE_POLICY.md](docs/LICENSE_POLICY.md) | Auditoría y evidencias |
| [PLATFORM_MATRIX.md](docs/PLATFORM_MATRIX.md) | Matrices GPU, CUDA y frameworks |
| [NVIDIA_SUPPORT.md](docs/NVIDIA_SUPPORT.md) | Flavors, limitaciones, Nouveau |
| [NVIDIA_DRIVER_ARCHITECTURE.md](docs/NVIDIA_DRIVER_ARCHITECTURE.md) | Paquetes, hooks, recuperación |
| [GPU_SUPPORT.md](docs/GPU_SUPPORT.md) | Estrategia AMD, Intel y CPU |
| [PACKAGE_POLICY.md](docs/PACKAGE_POLICY.md) | Admisión y mantenimiento |
| [REPOSITORY_POLICY.md](docs/REPOSITORY_POLICY.md) | Repos, snapshots, redistribución |
| [DECISIONS.md](docs/DECISIONS.md) | 18 ADRs |
| [ROADMAP.md](docs/ROADMAP.md) | Fases y criterios de aceptación |
| [BRANDING.md](docs/BRANDING.md) | Identidad, logo y uso de marca |
| [VISUAL_IDENTITY.md](docs/VISUAL_IDENTITY.md) | Tokens, contraste y composición |
| [KDE_THEME.md](docs/KDE_THEME.md) | Tema Plasma, SDDM y reversión |
| [BRAND_ASSET_LICENSES.md](docs/BRAND_ASSET_LICENSES.md) | Licencias de recursos |
| [MIGRATION.md](docs/MIGRATION.md) | Migración de identidad |
| [AUDIT.md](docs/AUDIT.md) | Auditoría de calidad y accesibilidad |
| [PROJECT_STATUS.md](docs/PROJECT_STATUS.md) | Estado real y evidencia |
| [TASK_BACKLOG.md](docs/TASK_BACKLOG.md) | Backlog con IDs y criterios |
| [MILESTONES.md](docs/MILESTONES.md) | Hitos y aceptación |
| [DEPENDENCY_GRAPH.md](docs/DEPENDENCY_GRAPH.md) | Dependencias y camino crítico |
| [RISK_REGISTER.md](docs/RISK_REGISTER.md) | Riesgos y mitigaciones |
| [IMPLEMENTATION_GUIDE.md](docs/IMPLEMENTATION_GUIDE.md) | Orden de ejecución y DoD |

## Cómo contribuir

El proyecto está en fase temprana. Las contribuciones útiles hoy son revisión de
documentación, pruebas de hardware y propuestas de política. Antes de abrir cambios:

1. Lee [DECISIONS.md](docs/DECISIONS.md) y respeta las ADRs aprobadas.
2. Toda afirmación técnica debe indicar su nivel de evidencia.
3. No se aceptan binarios propietarios en repositorios de Zankouria.

La guía de contribución y el código de conducta se publicarán antes de la primera beta.

## Licencias del proyecto

- Código de Zankouria: GPL-3.0-or-later (propuesto).
- Documentación: CC BY-SA 4.0 (propuesto).
- Recursos gráficos: licencia propia por recurso, documentada en el repositorio.

Las licencias anteriores están sujetas a aprobación en la fase de gobernanza.
