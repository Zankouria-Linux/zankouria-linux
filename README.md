# Zankouria Linux

Distribución Linux en desarrollo, basada en Arch Linux, orientada a Inteligencia Artificial y
Machine Learning, Data Engineering, Local LLM, desarrollo de software, gaming y productividad.

**Estado: alfa interno arrancable en BIOS y UEFI (QEMU y validación física acotada en un
ThinkPad T480s). Existe una ISO experimental de referencia no publicada, tres repositorios
públicos y una base técnica inicial; no hay versión instalable validada, release firmada ni
hardware certificado. 0.1 no está finalizada.**

> **Actualización post-fusión 2026-12-30 (prevalece sobre el corte 2026-12-29
> conservado debajo como registro).** `zankouria-linux` `main`
> `e81a1204c10a0c500b4505d226d17034164ff97f` integra las PRs #34–#40 fusionadas;
> `zankouria-packages` `main` `167c087b5b4d6f2676de90c86ac2d8d962c4ed51` integra
> #32–#35 y `zankouria-branding` `main`
> `cdc6cde316c9371fb8bc1df8c8d1be3fed9524e6`; 0 PRs abiertas.
> `dependencies.lock` fija packages
> `167c087b5b4d6f2676de90c86ac2d8d962c4ed51` y branding
> `cdc6cde316c9371fb8bc1df8c8d1be3fed9524e6` (H-01 resuelta); el resync
> post-fusión a `167c087b…` está aplicado en este árbol, y `5ea69455…`/`deec668d…`
> son baselines previos documentados en el corte inferior. **0.1 no está
> finalizada**; C-01 sigue **NO-GO** (sin cadena de confianza de producción).

## Qué es Zankouria

Zankouria Linux es un proyecto independiente que utiliza Arch Linux como upstream. No está
afiliado, patrocinado ni aprobado por el proyecto Arch Linux. Se identifica siempre como
"basada en Arch Linux" y no utiliza sus marcas ni logotipos.

La propuesta no es "Arch con paquetes de IA instalados". Es una capa mantenida encima del
upstream: repositorios propios, snapshots fechados, integración de GPU transparente en
licencias, instalador, herramientas de diagnóstico y una política FOSS auditable.

## Especialización

1. AI/ML: Python, PyTorch/TensorFlow en CPU, Jupyter, frameworks y servicios locales.
2. Data Engineering: datos locales, SQL, procesamiento y análisis reproducible.
3. Local LLM: inferencia local con paquetes oficiales, sin modelos incluidos ni descargas
   silenciosas; API solo en localhost por defecto.
4. Desarrollo: C/C++, Rust, Go, Java, contenedores, bases de datos, depuración.
5. Productividad y gaming: KDE Plasma en Wayland, herramientas de escritorio y
   compatibilidad Gaming FOSS-first.

El soporte de hardware es por niveles de evidencia. "Disponible en un repositorio" no
significa "soportado": ver [PLATFORM_MATRIX.md](docs/PLATFORM_MATRIX.md).

## Política FOSS

El núcleo de Zankouria es software libre. El contrato de perfiles v1.0 separa un perfil
**Base** FOSS (`default_enabled: true`, sin drivers GPU ni componentes Mixed/Proprietary), cinco
perfiles de dominio opcionales (`development`, `ai-ml`, `data-engineering`, `local-llm`,
`gaming`) y add-ons GPU separados (`amd-gpu-compute`, `nvidia-gpu-compute`,
`intel-gpu-compute`; `default_enabled: false`, `driver_auto_install: false`). Los paquetes
`Mixed`/`Proprietary` se declaran en el catálogo verificado y exigen inventario y consentimiento
explícito en la CLI (`zankouria profile plan/install`), nunca instalación silenciosa. AUR no se
admite en perfiles activos.

La integración de NVIDIA incluye componentes propietarios y se declara como tal, con inventario
y consentimiento explícito; no se presenta como software libre por usar módulos de kernel
abiertos. Ver [FOSS_POLICY.md](docs/FOSS_POLICY.md) y [LICENSE_POLICY.md](docs/LICENSE_POLICY.md).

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
| [zankouria-packages](https://github.com/Zankouria-Linux/zankouria-packages) | PKGBUILDs propios, CLI, perfiles, configuración Calamares y pruebas |
| [zankouria-branding](https://github.com/Zankouria-Linux/zankouria-branding) | Identidad visual, tema KDE, wallpapers, branding de SDDM/Calamares |

`dependencies.lock` (H-01): el baseline de `main` fija packages
`5ea69455d2b12e06dc7cd2cdbc0d6fbdeb517785` (H-01 abierta) y branding
`cdc6cde316c9371fb8bc1df8c8d1be3fed9524e6`; la rama de resync `next/lock-resync` fija packages
`deec668d19775bfd3280bd5792daf405415279e2` (H-01 resuelta en esa rama, pendiente de
publicar/fusionar). Si el árbol actual ya contiene `deec668d…` en `dependencies.lock`, el
resync está aplicado en ese árbol y `5ea69455…` es solo el baseline previo de `main`. Estado de
referencia verificado (2026-12-29): `zankouria-linux` `main`
`14f822a61aa301d198d58f95066ddbd00c6fd7c2`, packages `main`
`deec668d19775bfd3280bd5792daf405415279e2`, branding `main`
`cdc6cde316c9371fb8bc1df8c8d1be3fed9524e6`; las 12 PRs del ciclo (#22–#31 en packages y
#32–#33 en linux) están fusionadas y no hay PRs abiertas.

## Implementación (0.1-alpha)

| Componente | Estado |
|---|---|
| Estructura, Makefile y validación | Implementado |
| `zankouria-base` (identidad, hardware base, defaults) | Paquete 0.1.0-2 con dependencias `networkmanager`, `wpa_supplicant`, `bluez`, `bluez-utils`, `plasma-nm`, `bluedevil`, `linux-firmware` y helpers de microcódigo; construido e instalado en live |
| `zankouria-cli` | Paquete con `welcome`, `profile list/show/check/plan/install/installed` (alias temporal `profile apply`), `doctor`, `system info`, `gpu info`, `repo status`; depende de `python`, `python-yaml`, `zankouria-profiles` y `kdialog`; instala autostart de Welcome y `/etc/xdg/plasma-welcomerc` |
| `zankouria-profiles` | Paquete de datos: catálogo verificado, manifiestos, schema y validador/resolutor central en `/usr/share/zankouria/profiles/` |
| Repositorio local firmado (clave dev) | Implementado; faltan claves y repo de producción |
| Branding, wallpapers y tema KDE | Paquetes construidos; render verificado; SDDM sin captura; paleta canónica Zankou sin amarillo/dorado |
| `zankouria-calamares` + `zankouria-calamares-config` | Calamares 3.4.3-1 (`provides=('calamares')`) y configuración `/etc/calamares`; ruta gráfica experimental integrada en la ISO live |
| Perfil mkarchiso + KDE + Archinstall 4.5 / Calamares 3.4.3 | ISO experimental histórica construida (ZK-040); BIOS/UEFI live QEMU y T480s físico validados sobre esa ISO; la evidencia QEMU experimental 4/4 del ciclo previo (BIOS/UEFI, Archinstall/Calamares) corresponde a una ISO experimental no pública y no a una validación post-fusión |
| ISO y pruebas QEMU | ISO histórica experimental de referencia/rollback `out/iso/zankouria-linux-0.1.0-x86_64.iso` (no publicada, sin firma ni reproducibilidad). En el ciclo post-fusión no se generó ISO nueva (build bloqueado fail-closed por INC-04-01..04) y la validación QEMU post-fusión no se ejecutó (BLOCKED) |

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

En el estado post-fusión (con el resync de lock aplicado o pendiente de integrar), `make build-iso`/`make build-packages` quedan bloqueados
fail-closed antes de Docker por INC-04-01: `zankouria-packages` main incorpora el PKGBUILD
`hardware-probe` (PR #31) y el conjunto esperado en linux main todavía enumera los 9 paquetes
previos; `make test-build-contract` falla por la misma causa. No se debilitó ningún gate para
forzar el build.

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
`archlinux:latest` stock no trae `python3` y no se usa como default ni
fallback en ningún modo experimental). Opcionalmente `ZANKOURIA_BUILDER_OCI_ARCHIVE` verifica el archivo
OCI local (SHA-256/manifiesto/config/layers) contra el lock; la imagen es local
y no se publica en registry. Los modos
`release-candidate` y `production-release` fallan cerrado mientras no exista la
cadena de confianza aprobada (ZK-030/ZK-007); `release_ready=false` nunca
autoriza producción. La prueba explícita
`ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1` sigue disponible, exige la misma
imagen builder fijada por lock/digest (nunca `archlinux:latest`) y se marca como
NON-REPRODUCIBLE/experimental por sus repos rolling. `make test-build-contract` ejecuta las pruebas de
contrato del builder con dobles controlados (no es un build real de snapshot).
Para generar un bundle offline de snapshot consumible por
`zankouria-packages` (`validate-offline-bundle --stage hashes`) se usa
`scripts/export-offline-bundle.sh` (contrato offline snapshot v1.0; layout con
`OFFLINE-BUNDLE.json`, `snapshot/` exacto y `config/{pacman.conf,mirrorlist.conf,keyring.conf}`;
no publica ni declara release). Ver
[docs/CLEAN_CHROOT_BUILD.md](docs/CLEAN_CHROOT_BUILD.md).

Estado detallado, bloqueos y registro de pruebas: [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md).

## Estado actual

- Documentación en `docs/` (incluidas guías de [instalación](docs/INSTALLATION.md),
  [Archinstall](docs/ARCHINSTALL.md), [ISO live](docs/LIVE_ISO.md),
  [seguridad live](docs/LIVE_SECURITY.md), [identidad visual](docs/VISUAL_IDENTITY.md) y
  [tema KDE](docs/KDE_THEME.md)) y 18 ADRs (13 aprobadas, 5 pendientes).
- Estado de referencia verificado el 2026-12-29: `zankouria-linux` `main`
  `14f822a61aa301d198d58f95066ddbd00c6fd7c2`, `zankouria-packages` `main`
  `deec668d19775bfd3280bd5792daf405415279e2` y `zankouria-branding` `main`
  `cdc6cde316c9371fb8bc1df8c8d1be3fed9524e6`; CI hosted de `main` en verde en los tres
  repositorios. Gates de separación 0-3 aprobados históricamente, con evidencia formal
  pendiente de conservar/verificar; ZK-001, ZK-006, ZK-007 y ZK-020 permanecen `PARTIAL`.
- `dependencies.lock` (H-01): baseline de `main` con packages
  `5ea69455d2b12e06dc7cd2cdbc0d6fbdeb517785` (H-01 abierta) y branding `cdc6cde3…`; la rama
  de resync `next/lock-resync` fija packages `deec668d…` (H-01 resuelta en esa rama, pendiente
  de publicar/fusionar). Si el árbol actual ya contiene `deec668d…` en `dependencies.lock`, el
  resync está aplicado en ese árbol y `5ea69455…` es solo el baseline previo de `main`.
- Paquetes y repositorio local: nueve paquetes del build (seis de `zankouria-packages`
  —base, keyring, CLI, perfiles, Calamares y configuración Calamares— y tres de
  `zankouria-branding`) firmados con clave de desarrollo; `zankouria-packages` main añade
  además el tooling experimental `license-audit` y `hardware-probe` (PRs #30 y #31 fusionadas),
  no incluido aún en el conjunto esperado del build de paquetes/ISO. Sin claves, snapshots ni
  repo remoto de producción.
- ISO histórica experimental de referencia/rollback ZK-040: SHA-256
  `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122`; BIOS/UEFI live QEMU y
  T480s probado sobre esa ISO; sin firma de ISO ni reproducibilidad demostrada. En el ciclo
  post-fusión **no se generó ISO nueva**: el build quedó bloqueado fail-closed antes de Docker
  por INC-04-01 (deriva `hardware-probe` vs conjunto esperado) e INC-04-02..04, y la
  **validación QEMU post-fusión no se ejecutó (BLOCKED)**.
- Instaladores: Archinstall 4.5 es la ruta de referencia y avanzada; Calamares 3.4.3 está
  integrado como ruta gráfica alternativa experimental con `zankouria-calamares` +
  `zankouria-calamares-config`. Ambos están completos como integración estática/experimental,
  ninguno es declarado único; la evidencia QEMU experimental 4/4 (BIOS/UEFI,
  Archinstall/Calamares, instalación y primer arranque con Welcome/CLI) pertenece al ciclo
  previo sobre una ISO experimental no pública y no sustituye la validación post-fusión.
- PRs del ciclo: #22–#31 en packages y #32–#33 en linux están **MERGED** (autoría
  `Garnica1999`, `merged_by` `Zankouria-Linux`), con **0 PRs abiertas**. Release 0.1 NO-GO por
  C-01 (sin cadena de confianza de producción); 0.1 no está finalizada. M-04 residual en
  seguimiento (docs de perfiles/license-audit/CLI y snapshot fuera de esta reconciliación).
- Perfiles: Base FOSS + perfiles opcionales (`development`, `ai-ml`, `data-engineering`,
  `local-llm`, `gaming`) + add-ons GPU separados; la CLI consume el validador central instalado
  y registra estado en `/var/lib/zankouria/profiles/state.json`; la selección pendiente del
  instalador vive en `/etc/zankouria/profile-selection.json`.
- CI hosted: `make test` cubre unitarias y contratos hosted-safe (builder, snapshot, estáticos
  ISO, ZK-032 y `tests/ci`); no construye ISO, no arranca QEMU, no firma y no certifica
  hardware físico.
- Soporte NVIDIA: arquitectura definida, sin validación física ni integración automática en el
  instalador; el add-on `nvidia-gpu-compute` exige consentimiento explícito.

No se afirma compatibilidad universal de hardware ni estabilidad. La instalación de referencia
de 0.1 es `archinstall`; Calamares se integra en la ISO live como instalador gráfico
alternativo experimental. La evidencia QEMU experimental 4/4 (BIOS/UEFI) del ciclo previo
cubre ambos instaladores sobre una ISO no pública; en el ciclo post-fusión no hubo ISO nueva
ni QEMU (BLOCKED), no hay validación funcional completa en hardware físico ni release firmada,
y el release 0.1 es NO-GO por C-01 (ver [docs/LIVE_ISO.md](docs/LIVE_ISO.md)). No se declara
0.1 finalizada.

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
| [INSTALLATION.md](docs/INSTALLATION.md) | Instalación con Archinstall 4.5 y perfiles |
| [ARCHINSTALL.md](docs/ARCHINSTALL.md) | Integración técnica de Archinstall 4.5 |
| [LIVE_ISO.md](docs/LIVE_ISO.md) | ISO live experimental y launchers Archinstall/Calamares |
| [LIVE_SECURITY.md](docs/LIVE_SECURITY.md) | Hardening live, sudoers, clave dev y primer arranque |
| [BRANDING.md](docs/BRANDING.md) | Identidad, logo y uso de marca |
| [VISUAL_IDENTITY.md](docs/VISUAL_IDENTITY.md) | Paleta canónica Zankou, tokens, contraste y composición |
| [KDE_THEME.md](docs/KDE_THEME.md) | Tema Plasma, SDDM, Welcome y reversión |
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
