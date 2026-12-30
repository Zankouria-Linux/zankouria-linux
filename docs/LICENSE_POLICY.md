# Política de licencias y auditoría

## Principio

El campo `license` de pacman y de un PKGBUILD es metadato declarativo. No demuestra que todo
el contenido de un paquete tenga una única licencia ni que sus dependencias estén completas.
La auditoría combina metadatos, artefactos y revisión humana.

## Jerarquía de evidencia

Ante discrepancia, el orden es:

1. `.PKGINFO` extraído del paquete binario.
2. `PKGBUILD`.
3. `.SRCINFO`.
4. Arch Package API.
5. Página oficial del paquete.

Se registran todas las fuentes consultadas con URL y fecha. No se resuelve una discrepancia
por suposición: se documenta y se eleva a revisión.

## Pipeline de auditoría

```mermaid
flowchart LR
    A["Metadatos pacman"] --> D["Clasificación"]
    B["LICENSE y COPYING del paquete"] --> D
    C["scancode / REUSE sobre fuentes"] --> D
    D --> E["SBOM CycloneDX"]
    D --> F["Manifiesto SPDX"]
    E --> G{"¿Unknown o Mixed?"}
    F --> G
    G -->|"Sí"| H["Revisión humana"]
    G -->|"No"| I["Aprobado para publicación"]
    H --> I
    H --> J["Rechazado"]
```

1. Metadatos: `license`, `source`, `maintainer`, dependencias y flags.
2. Extracción de `/usr/share/licenses/*`, `LICENSE`, `COPYING`, `NOTICE` del artefacto.
3. `scancode-toolkit` sobre fuentes cuando Zankouria construye el paquete.
4. Cumplimiento `REUSE` en repositorios propios.
5. SBOM CycloneDX y manifiesto SPDX como **evidencia**, no como certificación automática.
6. Cola de revisión humana para `Mixed`, `Unknown` y cambios de licencia.

## Categorías de salida

`Verified FOSS`, `Verified Proprietary`, `Mixed`, `Unknown`, `Rejected`. La definición y el
efecto sobre los perfiles están en [FOSS_POLICY.md](FOSS_POLICY.md).

## Casos que se auditan aparte

- Bibliotecas estáticas y código vendorizado.
- Firmware sin fuente modificable.
- Dependencias transitivas y virtuales.
- `optdepends` instaladas.
- Wheels de Python y sus bibliotecas NVIDIA incluidas.
- Modelos y datasets.
- Fuentes tipográficas, iconos, temas y wallpapers.
- Scripts de instalación y hooks.

## Registro y publicación

Cada paquete publicado conserva:

| Dato | Ubicación |
|---|---|
| Licencia propia y expresión SPDX | `.PKGINFO` y SBOM |
| Cierre clasificado | SBOM del entorno |
| Fuente de cada dato | Registro de auditoría con URL y fecha |
| Aprobación | Historial de CI y revisión |
| Hash del artefacto | Repositorio y SBOM |

## Herramientas propias

`zankouria-inventory` (propuesto, no implementado en main) generaría el manifiesto del sistema
instalado: licencia por paquete, clasificación del cierre, componentes no libres y excepciones
de firmware. La CLI actual `zankouria doctor` muestra la composición declarada de perfiles y
catálogo (FOSS/Mixed/Proprietary/Unknown) y la excepción de firmware, no la licencia de cada
paquete instalado. La herramienta experimental `license-audit`
(`packages/tools/license-audit/`, PR #30 fusionada en packages main) genera auditoría de
catálogo y SBOM experimental (CycloneDX/SPDX sin formato definitivo aprobado) y no constituye
un gate de release; L-14 sigue abierto por paquetes FOSS con licencia raw ambigua clasificados
`Unknown` fail-closed. Ninguna certifica licencias; solo reportan evidencia.

## Licencias del proyecto

- Código Zankouria: GPL-3.0-or-later (propuesto, pendiente de aprobación).
- Documentación: CC BY-SA 4.0 (propuesto).
- Recursos gráficos: licencia por recurso, registrada.
- Contribuciones: DCO, sin cesión de copyright.

## Referencias

- OSI Open Source Definition: https://opensource.org/osd
- GNU Free Software Definition: https://www.gnu.org/philosophy/free-sw.html
- Open Source AI Definition 1.0: https://opensource.org/ai/open-source-ai-definition
- SPDX: https://spdx.dev/
- REUSE: https://reuse.software/
- Arch Packaging Guidelines: https://wiki.archlinux.org/title/Arch_package_guidelines
