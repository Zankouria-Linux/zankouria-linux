# Arquitectura general

## Capas

```mermaid
flowchart TB
    subgraph Upstream
        A1["Arch Linux core/extra/multilib"]
    end
    subgraph Zankouria
        B1["Snapshots fechados"]
        B2["Repositorios Zankouria"]
        B3["Metapaquetes y perfiles"]
        B4["CLI zankouria"]
        B5["ISO + instaladores (Archinstall 4.5 / Calamares experimental)"]
    end
    subgraph Sistema
        C1["KDE Plasma Wayland"]
        C2["Toolchain y contenedores"]
        C3["Stack AI/ML"]
        C4["Gaming"]
    end
    A1 --> B1 --> B2 --> B3
    B3 --> B5 --> C1
    B3 --> C2
    B3 --> C3
    B3 --> C4
    B4 --> C1
    B4 --> C3
```

| Capa | Responsabilidad | Documento |
|---|---|---|
| Base | Herencia de Arch, kernel, firmware | este documento |
| Repositorios | Paquetes propios, upstream admitido, vendor | [REPOSITORY_POLICY.md](REPOSITORY_POLICY.md) |
| Admisión | Gates de licencia, seguridad y compatibilidad | [PACKAGE_POLICY.md](PACKAGE_POLICY.md) |
| GPU | Detección, drivers, cómputo | [GPU_SUPPORT.md](GPU_SUPPORT.md) |
| NVIDIA | Flavors, paquetes, transiciones | [NVIDIA_DRIVER_ARCHITECTURE.md](NVIDIA_DRIVER_ARCHITECTURE.md) |
| AI/ML | Frameworks, entornos, matrices | [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md) |
| Desktop | KDE, Wayland, audio, red | [ROADMAP.md](ROADMAP.md) |
| Instalador | Archinstall 4.5 como ruta de referencia y Calamares 3.4.3 como ruta gráfica experimental integrada; perfiles y recuperación | [INSTALLATION.md](INSTALLATION.md), [ARCHINSTALL.md](ARCHINSTALL.md), [LIVE_ISO.md](LIVE_ISO.md) |
| Herramientas | `zankouria`, diagnóstico, repair | [NVIDIA_DRIVER_ARCHITECTURE.md](NVIDIA_DRIVER_ARCHITECTURE.md) |

## Repositorios de código

| Repo | Contenido |
|---|---|
| `zankouria-linux` | Documentación, ISO, scripts de build y CI |
| `zankouria-packages` | PKGBUILDs propios, CLI y pruebas unitarias |
| `zankouria-branding` | Identidad visual, tema KDE y wallpapers |

`dependencies.lock` en `zankouria-linux` fija los commits de packages y branding.
Los repositorios funcionales de abajo son destinos de paquetes, no repositorios git.

## Repositorios funcionales

`core`, `system`, `ai`, `gpu`, `dev`, `gaming`, `desktop`, `nvidia`. La organización es
funcional y no implica licencia: un paquete del repo `nvidia` puede ser FOSS. Ver
[REPOSITORY_POLICY.md](REPOSITORY_POLICY.md).

## Flujo de construcción

```mermaid
flowchart LR
    S["Fuente / PKGBUILD"] --> C["Chroot limpio"]
    C --> B["Build"]
    B --> T["Pruebas"]
    T --> L["Auditoría de licencias"]
    L --> R["repo-add + firma"]
    R --> N["Snapshot fechado"]
    N --> I["ISO"]
    N --> P["Publicación"]
```

Reglas:

- Builds en chroot limpio con `devtools`; nunca en la máquina del mantenedor.
- Los artefactos se firman; los paquetes upstream conservan la firma de Arch.
- Un paquete sin SBOM o con licencia `Unknown` no llega al repositorio.

## Flujo de actualización

```mermaid
flowchart LR
    A["Arch actualiza"] --> T["testing"]
    T --> G["Gate: matriz kernel x driver x CUDA"]
    G -->|"Falla"| H["Bloqueo y análisis"]
    G -->|"Pasa"| S["stable (soak 7 días)"]
    S --> U["Usuario"]
```

El canal `stable` no es Arch al día: es un snapshot fechado y probado. Ver
[REPOSITORY_POLICY.md](REPOSITORY_POLICY.md) y ADR-0008.

## Flujo de instalación

```mermaid
sequenceDiagram
    participant U as Usuario
    participant C as Instalador (Archinstall 4.5 / Calamares experimental)
    participant D as Detección GPU propuesta (no implementada)
    participant P as pacman
    participant R as Recuperación futura (no implementada)
    U->>C: Inicia instalación base
    C->>P: Instala base, KDE y paquetes Zankouria
    P-->>C: Resultado
    C->>U: Primer arranque: SDDM, KDE, Welcome y CLI
    Note over U,R: El flujo con detección/instalación NVIDIA automática es diseño futuro; la CLI actual solo informa sysfs con `zankouria gpu info`/`doctor`
```

## Componentes propios

| Componente | Función | Estado |
|---|---|---|
| `zankouria-base` | Identidad, `/etc/zankouria/`, dependencias hardware base y helpers de microcódigo | Implementado; paquete `0.1.0-2` en packages |
| `zankouria-cli` | `welcome`, `profile list/show/check/plan/install/installed`, `doctor`, `system info`, `gpu info`, `repo status` | Implementado en packages; alias temporal `profile apply`; faltan `env` y `gpu detect` |
| `zankouria-profiles` | Catálogo verificado, manifiestos, schema y validador/resolutor central en `/usr/share/zankouria/profiles/` | Implementado en packages |
| `zankouria-nvidia-detect` | Detección por PCI ID y DB versionada | Planificado; no existe paquete/CLI en main. La detección actual es `zankouria gpu info`/`zankouria doctor` por sysfs |
| `zankouria-inventory` | Manifiesto de licencias | Planificado; no existe en main. Packages main incluye el tooling experimental `license-audit` (PR #30 fusionada) y `hardware-probe` (PR #31 fusionada), sin gate de release activo |
| `zankouria-nvidia-repair` | Recuperación de driver y arranque | Planificado; no existe en main |
| `zankouria-calamares` | Calamares 3.4.3 upstream (`provides=('calamares')`) + branding/configuración Zankouria | Paquete `3.4.3-1` y `zankouria-calamares-config`; ruta gráfica experimental integrada |

## Decisiones

Las decisiones estructurales están en [DECISIONS.md](DECISIONS.md): ADR-0001 base Arch,
ADR-0002 repositorios, ADR-0004 integración NVIDIA, ADR-0007 kernels, ADR-0008 snapshots.
