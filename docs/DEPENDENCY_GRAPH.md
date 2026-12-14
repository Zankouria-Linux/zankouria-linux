# Grafo de dependencias

## Camino principal

```mermaid
flowchart TD
    M0["M0 Fundación y rebranding"] --> M2["M2 Repos, claves y snapshots"]
    M0 --> M1["M1 Base instalable"]
    M2 --> M3["M3 ISO BIOS/UEFI"]
    M1 --> M4["M4 Instalador y escritorio"]
    M3 --> M4
    M4 --> M5["M5 Developer"]
    M5 --> M6["M6 AI/ML CPU"]
    M6 --> M7["M7 GPU AMD/Intel"]
    M7 --> M8["M8 NVIDIA"]
    M7 --> M9["M9 Gaming"]
    M8 --> M9
    M4 --> M10["M10 Seguridad y beta"]
    M6 --> M10
    M9 --> M10
    M10 --> M11["M11 Estable"]
```

## Dependencias por tarea

```mermaid
flowchart LR
    ZK001[ZK-001 Git remoto] --> ZK002[ZK-002 Gobernanza]
    ZK001 --> ZK005[ZK-005 Lint]
    ZK002 --> ZK004[ZK-004 Docs]
    ZK003[ZK-003 Licencias] --> ZK004
    ZK020[ZK-020 Chroot] --> ZK021[ZK-021 CI paquetes]
    ZK020 --> ZK022[ZK-022 SBOM]
    ZK020 --> ZK023[ZK-023 Reproducible]
    ZK020 --> ZK025[ZK-025 Tests paquetes]
    ZK021 --> ZK024[ZK-024 Pinning]
    ZK030[ZK-030 Claves] --> ZK031[ZK-031 Hosting]
    ZK030 --> ZK034[ZK-034 Firmas CI]
    ZK031 --> ZK032[ZK-032 Snapshots]
    ZK032 --> ZK033[ZK-033 Canales]
    ZK032 --> ZK035[ZK-035 Rollback]
    ZK021 --> ZK040[ZK-040 UEFI]
    ZK030 --> ZK042[ZK-042 Firma ISO]
    ZK043[ZK-043 Calamares] --> ZK044[ZK-044 Config]
    ZK044 --> ZK045[ZK-045 Offline]
    ZK045 --> ZK047[ZK-047 Primer arranque]
    ZK045 --> ZK048[ZK-048 Instalación auto]
    ZK040 --> ZK049[ZK-049 Matriz boot]
    ZK048 --> ZK010[ZK-010 Sistema instalado]
    ZK047 --> ZK010
    ZK011[ZK-011 Ciclo base] --> ZK012[ZK-012 Defaults]
    ZK011 --> ZK014[ZK-014 Usuario]
    ZK011 --> ZK015[ZK-015 Kernel]
    ZK010 --> ZK013[ZK-013 Filesystem]
    ZK060[ZK-060 Global Theme] --> ZK061[ZK-061 SDDM]
    ZK060 --> ZK063[ZK-063 GTK]
    ZK060 --> ZK065[ZK-065 Wallpapers]
    ZK060 --> ZK067[ZK-067 A11y]
    ZK044 --> ZK068[ZK-068 Branding instalador]
    ZK011 --> ZK090[ZK-090 Dev meta]
    ZK090 --> ZK091[ZK-091 Toolchain]
    ZK090 --> ZK092[ZK-092 Contenedores]
    ZK091 --> ZK093[ZK-093 Tests dev]
    ZK092 --> ZK093
    ZK090 --> ZK100[ZK-100 AI CPU]
    ZK100 --> ZK101[ZK-101 uv]
    ZK101 --> ZK102[ZK-102 PyTorch]
    ZK101 --> ZK103[ZK-103 JAX/TF]
    ZK101 --> ZK104[ZK-104 Jupyter]
    ZK101 --> ZK105[ZK-105 llama]
    ZK102 --> ZK106[ZK-106 CI AI]
    ZK103 --> ZK106
    ZK011 --> ZK110[ZK-110 GPU DB]
    ZK110 --> ZK111[ZK-111 AMD]
    ZK110 --> ZK112[ZK-112 Intel]
    ZK110 --> ZK117[ZK-117 Multi-GPU]
    ZK113[ZK-113 NVIDIA open] --> ZK114[ZK-114 Legacy]
    ZK113 --> ZK115[ZK-115 CUDA]
    ZK113 --> ZK116[ZK-116 DKMS]
    ZK113 --> ZK118[ZK-118 Legal]
    ZK090 --> ZK130[ZK-130 Gaming]
    ZK130 --> ZK131[ZK-131 Wine]
    ZK130 --> ZK132[ZK-132 Gamescope]
    ZK130 --> ZK133[ZK-133 Launchers]
    ZK021 --> ZK140[ZK-140 CVEs]
    ZK030 --> ZK145[ZK-145 Rotación]
    ZK035 --> ZK143[ZK-143 Backup]
    ZK021 --> ZK150[ZK-150 CI real]
    ZK048 --> ZK152[ZK-152 CI ISO]
    ZK022 --> ZK153[ZK-153 CI licencias]
    ZK033 --> ZK154[ZK-154 Release]
    ZK042 --> ZK154
    ZK004 --> ZK160[ZK-160 Web]
    ZK002 --> ZK161[ZK-161 Soporte]
    ZK002 --> ZK164[ZK-164 Sucesión]
```

## Paralelizables

| Bloque | Tareas |
|---|---|
| Fundación | ZK-001, ZK-002, ZK-003, ZK-005 en paralelo; ZK-004 al final |
| Empaquetado | ZK-022, ZK-023, ZK-025 en paralelo tras ZK-020 |
| Repos | ZK-030 y ZK-021 en paralelo; ZK-031, ZK-032 secuenciales |
| Base | ZK-012, ZK-014, ZK-015 en paralelo tras ZK-011 |
| KDE | ZK-061, ZK-063, ZK-065, ZK-067 en paralelo tras ZK-060 |
| AI | ZK-102, ZK-103, ZK-104, ZK-105 en paralelo tras ZK-101 |
| GPU | ZK-111, ZK-112, ZK-117 en paralelo tras ZK-110 |
| Comunidad | ZK-160, ZK-161, ZK-162, ZK-163 en paralelo |

## Secuenciales y críticos

1. ZK-020 → ZK-021 → ZK-030 → ZK-031 → ZK-032.
2. ZK-040 → ZK-049 y ZK-048 → ZK-010.
3. ZK-043 → ZK-044 → ZK-045 → ZK-047/ZK-048.
4. ZK-100 → ZK-101 → ZK-102/103 → ZK-106.
5. ZK-110 → ZK-113 → ZK-116 → ZK-114/115.

El camino crítico hacia una beta pública pasa por M2, M3, M4 y M10. AI/ML y GPU son
paralelizables entre sí una vez existe el sistema instalado.
