# Guía de implementación

## Principio

Cada tarea termina con evidencia ejecutada. Un documento, un PKGBUILD o una configuración no
son prueba de funcionamiento. Si no se puede ejecutar la prueba, la tarea queda
`NEEDS VALIDATION`.

## Orden recomendado

1. **Cerrar fundación:** ZK-001, ZK-002, ZK-003, ZK-004, ZK-005.
2. **Asegurar empaquetado:** ZK-020, ZK-021, ZK-030, ZK-034.
3. **Repositorio real:** ZK-031, ZK-032, ZK-033, ZK-035.
4. **ISO:** ZK-040, ZK-042, ZK-049.
5. **Instalador:** ZK-043, ZK-044, ZK-045, ZK-047.
6. **Validación instalada:** ZK-010, ZK-048, ZK-011, ZK-014, ZK-015.
7. **Escritorio:** ZK-060, ZK-061, ZK-063, ZK-065, ZK-067.
8. **Developer:** ZK-090, ZK-091, ZK-092, ZK-093.
9. **AI/ML CPU:** ZK-100, ZK-101, ZK-102, ZK-103, ZK-104, ZK-106.
10. **GPU:** ZK-110, ZK-111, ZK-112, ZK-113, ZK-116, ZK-117.
11. **Gaming:** ZK-130, ZK-131, ZK-132, ZK-133.
12. **Beta:** ZK-140, ZK-150, ZK-152, ZK-160, ZK-161, ZK-162.

Las tareas paralelizables están en [DEPENDENCY_GRAPH.md](DEPENDENCY_GRAPH.md).

## Procedimiento por tarea

1. Leer la tarea y sus dependencias.
2. Confirmar el estado actual con evidencia, no con informes.
3. Implementar el cambio mínimo que cumple el criterio de aceptación.
4. Ejecutar las pruebas indicadas y guardar log.
5. Actualizar `PROJECT_STATUS.md` y la tarea solo si la evidencia existe.
6. Commit pequeño con el ID: `feat(ZK-020): builds en chroot limpio`.
7. Si falla una prueba externa, dejar la tarea `NEEDS VALIDATION` y documentar el bloqueo.

## Convenciones

- Español técnico en documentación; nombres de paquetes, comandos y APIs en su idioma original.
- Prefijo `zankouria-` para paquetes propios.
- Sin referencias al identificador provisional.
- Sin secretos en Git; claves en `~/.zankouria-*` o almacén externo.
- Commits atómicos, mensajes con ID de tarea.
- Scripts con `set -euo pipefail` y `bash -n`.
- Python 3.14, solo stdlib en la CLI salvo justificación.
- No añadir dependencias sin pass de licencia y mantenimiento.

## Estrategia de pruebas

| Nivel | Herramienta | Requisito |
|---|---|---|
| Unitario | `unittest` | Toda rama nueva con lógica |
| Cobertura | `coverage` en CI | No bajar del umbral acordado |
| Integración | contenedor Arch | Instalar, actualizar, eliminar |
| Paquete | chroot limpio | Firma y metadata |
| ISO | QEMU BIOS/UEFI | Arranque y live |
| Instalación | QEMU disco | Primer arranque |
| GPU | hardware físico | No sustituible por QEMU |
| Accesibilidad | contraste y teclado | WCAG 2.2 AA |

## Definition of Done

Una tarea solo se marca completada si:

- El cambio está en Git.
- Las pruebas de la tarea pasan y hay log.
- No hay regresiones en la suite existente.
- La documentación afectada está actualizada.
- El criterio de aceptación se cumple de forma verificable.
- Si requiere hardware y no se dispone, está `BLOCKED` o `NEEDS VALIDATION`, no "done".

## Gestión de bloqueos

- **UEFI:** no publicar ISO como soportada hasta ZK-040 y ZK-049.
- **Calamares:** no prometer instalador gráfico hasta ZK-043 y ZK-048.
- **NVIDIA:** no publicar paquetes ni mirrors hasta ZK-118.
- **Hardware:** sin GPU física, los estados quedan en `NEEDS VALIDATION`.
- **Claves:** sin keyring de producción no hay repo público.

## Criterio de release

Una release solo se publica si:

1. `make check-deps`, `make deps`, `make validate`, `make test`, `make build-packages`, `make build-repository`,
   `make build-iso` pasan desde un clon limpio.
2. La ISO arranca en BIOS y UEFI.
3. La instalación y el primer arranque están automatizados.
4. Las firmas se verifican con el keyring público.
5. El SBOM y el manifiesto de licencias están adjuntos.
6. No hay tareas P0 abiertas para ese release.
