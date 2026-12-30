# Grafo de dependencias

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

Estado de referencia verificado el 2026-12-29 (post-fusión):

- Los tres repositorios están publicados; `zankouria-linux` `main` `14f822a6`,
  `zankouria-packages` `main` `deec668d` y `zankouria-branding` `main` `cdc6cde3`, con CI de
  `main` en verde. `dependencies.lock` (H-01): baseline de `main` con packages `5ea69455`
  (desactualizado; H-01 abierta) y branding `cdc6cde3`; la rama `next/lock-resync` fija
  `deec668d…` (H-01 resuelta en esa rama, pendiente de publicar/fusionar). Si el árbol actual ya
  contiene `deec668d…` en `dependencies.lock`, el resync está aplicado en ese árbol y
  `5ea69455…` es solo el baseline previo de `main`.
- PRs #22–#33 fusionadas (0 abiertas); evidencia QEMU experimental 4/4 BIOS/UEFI
  Archinstall 4.5/Calamares 3.4.3 del ciclo previo sobre ISO experimental no pública; en el
  ciclo post-fusión no se generó ISO nueva (build bloqueado fail-closed INC-04-01..04) ni se
  ejecutó QEMU (BLOCKED); release 0.1 NO-GO por C-01 y 0.1 no finalizada.
- Gate 0 quedó verificado; Gate 1 y Gate 2 fueron aprobados históricamente; Gate 3 fue aprobado
  técnicamente con observaciones documentadas. La evidencia formal detallada está pendiente de
  conservar/verificar (ver [MILESTONES.md](MILESTONES.md)).
- ZK-001, ZK-006, ZK-007 y ZK-020 están `PARTIAL`; ZK-150 está `COMPLETED` para el workflow
  actual. La aprobación histórica de Gates no cierra M0 ni completa automáticamente ZK-006.

La tabla final de este documento es la fuente completa de dependencias formales: está generada
a partir de los campos `**Dependencias:**` de [TASK_BACKLOG.md](TASK_BACKLOG.md). Las notas
narrativas de cada tarea no son aristas del grafo.

## Contrato entre repositorios

Relación contractual de ADR-0016 (no es una dependencia de tarea):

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

Responsabilidades de repositorios:

| Repositorio | Responsabilidad |
|---|---|
| `zankouria-linux` | Orquestación de construcción, chroot, ISO, scripts de integración (`scripts/build-packages.sh`, `scripts/iso-build-inner.sh`), `Makefile`, CI del sistema, pruebas de sistema y documentación de arquitectura. ZK-020 tiene aquí su orquestación primaria. |
| `zankouria-packages` | PKGBUILDs, fuentes, metadatos, dependencias de paquetes, tests, repositorio binario, snapshots, SBOM y firma. Colabora en ZK-020 validando PKGBUILDs/dependencias. |
| `zankouria-branding` | Activos de marca, tema KDE, wallpapers, PKGBUILDs de branding y su validación. Colabora en ZK-020 asegurando los paquetes de marca en el entorno de construcción. |

## Gates de separación

```mermaid
flowchart LR
    G0["Gate 0<br/>verificado"] --> G1["Gate 1<br/>APROBADO histórico"]
    G1 --> G2["Gate 2<br/>APROBADO histórico"]
    G2 --> G3["Gate 3<br/>APROBADO técnico<br/>con observaciones"]
    G3 --> M0C["Cierre M0<br/>ZK-006/ZK-007 + aprobación"]
    G1 -.->|"STOP si otro workspace"| STOP["Workspace canónico"]
```

Los criterios y procedimientos normativos completos de Gate 0-3 están en
[MILESTONES.md](MILESTONES.md), [IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md) y
[REPOSITORY_POLICY.md](REPOSITORY_POLICY.md). El estado histórico aprobado no modifica esas
reglas ni sustituye la evidencia formal pendiente (informe detallado de Gate 1, criterios
formales de Gate 2, observaciones de Gate 3).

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

ZK-049 se asigna a M4 (matriz del sistema instalado y filesystems) y ya no a M3; ZK-040
mantiene la validación live BIOS/UEFI en M3. Esto elimina el ciclo de hitos M3↔M4.

## Camino crítico de 0.1 (vista parcial)

```mermaid
flowchart LR
    ZK001["ZK-001 PARTIAL"] --> ZK006["ZK-006 PARTIAL"]
    ZK006 --> ZK007["ZK-007 PARTIAL"]
    ZK006 --> ZK020["ZK-020 PARTIAL<br/>Linux + packages/branding"]
    ZK020 --> ZK021["ZK-021 PARTIAL"]
    ZK020 --> ZK030["ZK-030 NOT STARTED"]
    ZK021 --> ZK031["ZK-031 NOT STARTED"]
    ZK030 --> ZK031
    ZK031 --> ZK032["ZK-032 NOT STARTED"]
    ZK021 --> ZK040["ZK-040 COMPLETED"]
    ZK040 --> ZK047["ZK-047 PARTIAL"]
    ZK047 --> ZK048["ZK-048 NOT STARTED"]
    ZK040 --> ZK048
    ZK030 --> ZK048
    ZK031 --> ZK048
    ZK032 --> ZK048
    ZK040 --> ZK049["ZK-049 PARTIAL (M4)"]
    ZK048 --> ZK049
    ZK048 --> ZK010["ZK-010 NOT STARTED"]
    ZK047 --> ZK010
    ZK040 --> ZK068["ZK-068 PARTIAL"]
    ZK047 --> ZK068
    ZK020 --> ZK043["ZK-043 Calamares experimental"]
    ZK030 --> ZK043
    ZK040 --> ZK043
    ZK049 --> ZK043
    ZK043 -.-> ZK044["ZK-044 config"]
    ZK044 -.-> ZK045["ZK-045 unpackfs"]
```

El camino de referencia de 0.1 es Archinstall 4.5 offline. Calamares 3.4.3 está integrado
como ruta gráfica experimental (`zankouria-calamares` + `zankouria-calamares-config`) y su
paquete/config ya existen; ADR-0017 no se modifica y no se declara release ni equivalencia
formal total. La evidencia QEMU experimental 4/4 del ciclo previo cubre ambos instaladores
sobre ISO no pública; el ciclo post-fusión no generó ISO nueva ni ejecutó QEMU (BLOCKED).
ZK-060 (Global Theme) no depende de ZK-043 y los perfiles v1.0 (ZK-046) están integrados como
datos experimentales, con 0.1 no finalizada.

## Tabla completa de dependencias formales (93 tareas)

| Tarea | Dependencias formales | Hito | Repositorio primario |
|---|---|---|---|
| ZK-001 | Ninguna | M0 | linux |
| ZK-006 | ZK-001 | M0 | linux |
| ZK-007 | ZK-006 | M0 | linux |
| ZK-002 | ZK-006 | M0 | linux |
| ZK-003 | Ninguna | M0 | branding |
| ZK-004 | ZK-002, ZK-003 | M0 | linux |
| ZK-005 | ZK-006 | M0 | linux |
| ZK-010 | ZK-047, ZK-048 | M1 | linux |
| ZK-011 | ZK-020 | M1 | packages |
| ZK-012 | ZK-011 | M1 | packages |
| ZK-013 | ZK-010 | M1 | linux |
| ZK-014 | ZK-011 | M1 | linux |
| ZK-015 | ZK-011 | M1 | linux |
| ZK-020 | ZK-006 | M2 | linux |
| ZK-021 | ZK-020 | M2 | packages |
| ZK-022 | ZK-020 | M2 | packages |
| ZK-023 | ZK-020 | M2 | packages |
| ZK-024 | ZK-021 | M2 | packages |
| ZK-025 | ZK-011, ZK-020 | M2 | packages |
| ZK-030 | ZK-020 | M2 | packages |
| ZK-031 | ZK-030, ZK-021 | M2 | packages |
| ZK-032 | ZK-031 | M2 | packages |
| ZK-033 | ZK-032 | M2 | packages |
| ZK-034 | ZK-030, ZK-021 | M2 | packages |
| ZK-035 | ZK-032, ZK-033, ZK-015 | M2 | packages |
| ZK-040 | ZK-021 | M3 | linux |
| ZK-041 | ZK-021 | M3 | linux |
| ZK-042 | ZK-030 | M3 | linux |
| ZK-043 | ZK-020, ZK-030, ZK-040, ZK-049 | M4 | packages |
| ZK-044 | ZK-043 | M4 | linux |
| ZK-045 | ZK-044 | M4 | linux |
| ZK-046 | ZK-047, ZK-048 | M4 | packages |
| ZK-047 | ZK-040 | M4 | linux |
| ZK-048 | ZK-030, ZK-031, ZK-032, ZK-040, ZK-047 | M4 | linux |
| ZK-049 | ZK-040, ZK-048 | M4 | linux |
| ZK-050 | ZK-040, ZK-030 | M11 | linux |
| ZK-060 | Ninguna | M4 | branding |
| ZK-061 | ZK-060 | M4 | branding |
| ZK-062 | ZK-060 | M10 | branding |
| ZK-063 | ZK-060 | M10 | branding |
| ZK-064 | ZK-060 | M10 | branding |
| ZK-065 | ZK-060 | M10 | branding |
| ZK-066 | ZK-060 | M10 | branding |
| ZK-067 | ZK-060 | M10 | branding |
| ZK-068 | ZK-040, ZK-047 | M4 | linux |
| ZK-080 | ZK-011, ZK-101 | M5 | packages |
| ZK-081 | ZK-110 | M7 | packages |
| ZK-082 | ZK-031 | M2 | packages |
| ZK-083 | ZK-080 | M5 | packages |
| ZK-084 | ZK-080 | M5 | packages |
| ZK-085 | ZK-010 | M4 | linux |
| ZK-090 | ZK-011 | M5 | packages |
| ZK-091 | ZK-090 | M5 | packages |
| ZK-092 | ZK-090 | M5 | packages |
| ZK-093 | ZK-091, ZK-092 | M5 | packages |
| ZK-100 | ZK-090 | M6 | packages |
| ZK-101 | ZK-100 | M6 | packages |
| ZK-102 | ZK-101 | M6 | packages |
| ZK-103 | ZK-101 | M6 | packages |
| ZK-104 | ZK-101 | M6 | packages |
| ZK-105 | ZK-101 | M6 | packages |
| ZK-106 | ZK-102, ZK-103 | M6 | packages |
| ZK-110 | ZK-011 | M7 | packages |
| ZK-111 | ZK-110 | M7 | packages |
| ZK-112 | ZK-110 | M7 | packages |
| ZK-113 | ZK-110, ZK-030 | M8 | packages |
| ZK-114 | ZK-113, ZK-118 | M8 | packages |
| ZK-115 | ZK-113 | M8 | packages |
| ZK-116 | ZK-113, ZK-015 | M7 | packages |
| ZK-117 | ZK-110 | M7 | packages |
| ZK-118 | ZK-113 | M8 | linux |
| ZK-130 | ZK-090 | M9 | packages |
| ZK-131 | ZK-130 | M9 | packages |
| ZK-132 | ZK-130 | M9 | packages |
| ZK-133 | ZK-130 | M9 | packages |
| ZK-134 | ZK-131, ZK-132 | M9 | packages |
| ZK-140 | ZK-021 | M10 | packages |
| ZK-141 | ZK-140 | M10 | linux |
| ZK-142 | ZK-020 | M10 | linux |
| ZK-143 | ZK-035 | M10 | linux |
| ZK-144 | ZK-141 | M10 | linux |
| ZK-145 | ZK-030 | M10 | packages |
| ZK-150 | ZK-021 | M10 | linux |
| ZK-151 | ZK-150 | M10 | linux |
| ZK-152 | ZK-150, ZK-048 | M10 | linux |
| ZK-153 | ZK-022, ZK-150 | M10 | packages |
| ZK-154 | ZK-033, ZK-042 | M10 | linux |
| ZK-155 | ZK-151 | M10 | linux |
| ZK-160 | ZK-004 | M10 | linux |
| ZK-161 | ZK-002 | M10 | linux |
| ZK-162 | Ninguna | M10 | linux |
| ZK-163 | ZK-154 | M10 | linux |
| ZK-164 | ZK-002 | M11 | linux |

## Ciclos y consistencia

- Las dependencias formales del backlog no contienen ciclos; la corrección ZK-048/ZK-049 se
  mantiene (`ZK-040 → ZK-048 → ZK-049`, `ZK-047 → ZK-048 → ZK-010`), con ZK-049 en M4.
- ZK-007 → ZK-020 se retiró del grafo porque no existe en los campos formales ni en los
  criterios aprobados de ZK-020 (que depende de ZK-006).
- ZK-060 ya no depende de ZK-043 (Calamares experimental); el Global Theme es independiente.
- Las conexiones condicionales a Calamares (`ZK-044`/`ZK-045` en notas de ZK-046 y ZK-068) no
  son aristas formales.
- No hay dependencias a tareas inexistentes ni autorreferencias; los 93 IDs coinciden con el
  backlog y la matriz de [MILESTONES.md](MILESTONES.md).

## Paralelización por repositorio

| Repositorio | Tareas paralelizables | Secuencia obligatoria |
|---|---|---|
| `zankouria-linux` | ZK-002, ZK-004, ZK-005, ZK-013, ZK-015, ZK-020 | ZK-006 → ZK-007 / ZK-020 → ZK-047/ZK-048 → ZK-049/ZK-010 |
| `zankouria-packages` | ZK-022, ZK-023, ZK-025, ZK-030; colaboración en ZK-020 | ZK-020 → ZK-021 → ZK-030 → ZK-031 → ZK-032 |
| Gates 0-3 | ZK-001, ZK-006, ZK-150 | Gate 0 verificado; Gates 1-3 aprobados históricamente con evidencia pendiente; ZK-150 completado para workflow actual |
| `zankouria-branding` | ZK-003, ZK-061, ZK-062, ZK-063, ZK-065; colaboración en ZK-020 | ZK-060 → ZK-061/ZK-063/ZK-065 |
| Entre repos | branding ZK-060 en paralelo con packages; ZK-020 coordina Linux/packages/branding | Linux consume feed tras ZK-031/ZK-032 |

## Dependencias entre repositorios

| Consumidor | Proveedor | Artefacto | Tarea de contrato |
|---|---|---|---|
| `zankouria-linux` | `zankouria-packages` | Repo firmado, snapshot, SBOM | ZK-007, ZK-031, ZK-032 |
| `zankouria-linux` | `zankouria-branding` | Paquetes de marca | ZK-007, ZK-060 |
| `zankouria-packages` | `zankouria-branding` | Paquetes de tema para metas | ZK-007 |
| `zankouria-branding` | `zankouria-packages` | Firma y publicación en el feed | ZK-030, ZK-031 |

## Tareas que no deben duplicarse

- Las claves y firmas viven en packages. Linux solo las consume.
- Los SVG, wallpapers y tema viven en branding. Linux no copia activos.
- El perfil ISO, `archinstall` y la rama experimental Calamares viven en Linux; packages no
  contiene el perfil.
- Las pruebas de sistema viven en Linux. Packages aporta pruebas de paquete.
- La documentación de marca vive en branding; la de arquitectura en Linux.
- La orquestación de `makechrootpkg`/chroot/ISO (ZK-020) vive en Linux; packages y branding
  mantienen PKGBUILDs y validación de paquetes.

## Verificación Mermaid

`mmdc` no está instalado. Los diagramas se validaron estructuralmente por cercas y sintaxis;
el render real queda `NEEDS VALIDATION` hasta disponer de la herramienta. No se afirma que
rendericen.
