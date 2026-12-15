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
        B5["ISO + instalador (archinstall en 0.1)"]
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
| Instalador | `archinstall` en 0.1; Calamares experimental fuera de 0.1; perfiles y recuperación | [IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md) |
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
    participant C as Instalador (archinstall en 0.1)
    participant D as zankouria-nvidia-detect
    participant P as pacman
    participant R as zankouria-nvidia-repair
    U->>C: Inicia instalación
    C->>D: Detecta GPU (PCI ID)
    D-->>C: Rama y flavor recomendados
    C->>U: Muestra inventario y licencias
    U-->>C: Acepta perfil
    C->>P: Instala metas y configuración
    P-->>C: Resultado
    C->>R: Verificación post-install
    R-->>U: Estado y limitaciones
```

## Componentes propios

| Componente | Función | Estado |
|---|---|---|
| `zankouria-base` | Identidad, `/etc/zankouria/`, defaults | Implementado en live; fuente en packages |
| `zankouria` CLI | doctor, gpu, env, repo | Implementado (5 comandos, 27 pruebas); faltan `env` y `gpu detect` |
| `zankouria-nvidia-detect` | Detección por PCI ID y DB versionada | Detección básica por sysfs; DB pendiente |
| `zankouria-inventory` | Manifiesto de licencias | Planificado |
| `zankouria-nvidia-repair` | Recuperación de driver y arranque | Planificado |
| `zankouria-calamares` | Instalador con branding propio | Experimental, fuera de 0.1; sin paquete |

## Decisiones

Las decisiones estructurales están en [DECISIONS.md](DECISIONS.md): ADR-0001 base Arch,
ADR-0002 repositorios, ADR-0004 integración NVIDIA, ADR-0007 kernels, ADR-0008 snapshots.
