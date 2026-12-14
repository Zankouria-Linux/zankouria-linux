# Grafo de dependencias

La separación ya tiene evidencia externa: remoto `origin`, `dependencies.lock` con SHA de
packages y branding, y `deps/`. El grafo asume la arquitectura objetivo; Gates 0-3 verifican el
resultado y no se reconcilia desde aquí.

## Contrato entre repositorios

```mermaid
flowchart LR
    subgraph B["zankouria-branding"]
        B1["Assets y tema"] --> B2["Paquetes de marca"]
    end
    subgraph P["zankouria-packages"]
        P1["PKGBUILDs y fuentes"] --> P2["Repositorio firmado"]
        P2 --> P3["Snapshot + manifiesto + SBOM"]
    end
    subgraph L["zankouria-linux"]
        L1["ISO + instalador"] --> L2["Release y recuperación"]
    end
    B2 -->|"paquetes firmados"| P2
    P3 -->|"snapshot fijado"| L1
    ZK007["ZK-007 contrato"] --> P3
    ZK007 --> L1
```

## Gates de separación

```mermaid
flowchart LR
    G0["Gate 0<br/>auth y permisos"] --> G1["Gate 1<br/>inventario y congelación"]
    G1 --> G2["Gate 2<br/>packages y branding"]
    G2 --> G3["Gate 3<br/>linux y CI remota"]
    G3 --> M0C["Cierre M0<br/>ZK-006/ZK-007"]
    G1 -.->|"STOP si otro workspace"| STOP["Workspace canónico"]
```

Gate 0 verifica autenticación y permisos con dry-run. Gate 1 verifica workspace, autoría (autor/committer/pusher), SSH y
fast-forward, compara `keyring`, `tools`, `core` y `tests/unit`, reconcilia 42/43/49 por SHA
completo, ramas y ancestros (pendiente) y congela el tip solo después de que Garnica1999
apruebe los ocho documentos y se cree el commit. Gate 2 no inicia sin esa
aprobación; si la historia ya está transferida documenta no-op, no reimporta y conserva
`de681eb`; valida y publica packages/branding por SSH y prueba el lock por SHA público. Gate 3 no inicia sin aprobación de
Gate 2; publica linux fast-forward y exige la ejecución real de GitHub Actions desde un clon
limpio. La CI remota no bloquea la publicación de linux; se exige después, en Gate 3.

## Dependencias de milestones

```mermaid
flowchart TD
    M0["M0 Fundación y repos"] --> M2["M2 Claves, repo y snapshots"]
    M0 --> M1["M1 Base instalable"]
    M2 --> M3["M3 ISO BIOS/UEFI"]
    M1 --> M4["M4 Instalador y escritorio"]
    M3 --> M4
    M4 --> M5["M5 Developer"]
    M5 --> M6["M6 AI/ML CPU"]
    M6 --> M7["M7 GPU AMD/Intel"]
    M7 --> M8["M8 NVIDIA"]
    M7 --> M9["M9 Gaming"]
    M4 --> M10["M10 Seguridad y beta"]
    M9 --> M10
    M10 --> M11["M11 Estable"]
```

## Camino crítico de 0.1

```mermaid
flowchart LR
    ZK006["ZK-006 verificación"] --> ZK007["ZK-007 contrato"]
    ZK007 --> ZK020["ZK-020 chroot"]
    ZK020 --> ZK021["ZK-021 CI paquetes"]
    ZK021 --> ZK030["ZK-030 claves"]
    ZK030 --> ZK031["ZK-031 repo remoto"]
    ZK031 --> ZK032["ZK-032 snapshot"]
    ZK032 --> ZK040["ZK-040 UEFI"]
    ZK040 --> ZK049["ZK-049 matriz boot"]
    ZK049 --> ZK048["ZK-048 archinstall offline"]
    ZK047["ZK-047 primer arranque"] --> ZK010["ZK-010 sistema instalado"]
    ZK048 --> ZK010
    ZK043["ZK-043 Calamares experimental"] -.-> ZK044["ZK-044 config"]
    ZK044 -.-> ZK045["ZK-045 unpackfs"]
```

El camino de referencia de 0.1 es `archinstall` offline. Calamares es una rama experimental:
no inicia antes de ZK-040 y ZK-049 verdes y no bloquea la release si archinstall pasa.

## Paralelización por repositorio

| Repositorio | Tareas paralelizables | Secuencia obligatoria |
|---|---|---|
| `zankouria-linux` | ZK-002, ZK-004, ZK-005, ZK-013, ZK-015 | ZK-006 → ZK-007 → ZK-040 → ZK-049 |
| `zankouria-packages` | ZK-022, ZK-023, ZK-025, ZK-030 | ZK-020 → ZK-021 → ZK-030 → ZK-031 → ZK-032 |
| Gates 0-3 | ZK-001, ZK-006, ZK-007, ZK-150 | Gate 0 auth; Gate 1 inventario y congelación; Gate 2 packages/branding; Gate 3 linux y CI remota |
| `zankouria-branding` | ZK-003, ZK-061, ZK-062, ZK-063, ZK-065 | ZK-060 → ZK-061/ZK-063/ZK-065 |
| Entre repos | branding ZK-060 en paralelo con packages ZK-020 | linux consume feed tras ZK-031 |

## Dependencias entre repositorios

| Consumidor | Proveedor | Artefacto | Tarea de contrato |
|---|---|---|---|
| `zankouria-linux` | `zankouria-packages` | Repo firmado, snapshot, SBOM | ZK-007, ZK-031 |
| `zankouria-linux` | `zankouria-branding` | Paquetes de marca | ZK-007, ZK-060 |
| `zankouria-packages` | `zankouria-branding` | Paquetes de tema para metas | ZK-007 |
| `zankouria-branding` | `zankouria-packages` | Firma y publicación en el feed | ZK-030, ZK-031 |

## Tareas que no deben duplicarse

- Las claves y firmas viven en packages. linux solo las consume.
- Los SVG, wallpapers y tema viven en branding. linux no copia activos.
- El perfil ISO y Calamares viven en linux. packages no contiene el perfil.
- Las pruebas de sistema viven en linux. packages aporta pruebas de paquete.
- La documentación de marca vive en branding; la de arquitectura en linux.

## Verificación Mermaid

`mmdc` no está instalado. Los diagramas se validaron estructuralmente por cercas y sintaxis;
el render real queda `NEEDS VALIDATION` hasta disponer de la herramienta. No se afirma que
rendericen.
