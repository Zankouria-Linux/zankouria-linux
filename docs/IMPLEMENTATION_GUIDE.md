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

## Gates de separación

| Gate | Responsable | Evidencia |
|---|---|---|
| Gate 0 | Agente de repositorios | Cuenta activa, scopes, push dry-run en tres remotos, sin refs creadas |
| Gate 1 | Agente de repositorios | `pwd -P`, toplevel, HEAD completo, ramas, tags, remotos, worktrees, estado; transferencia completa `keyring`/`tools`/`core`/`tests/unit`; autor/committer/pusher; reconciliación 42/43/49; SSH, fast-forward y tip congelado tras el commit de los ocho documentos |
| Gate 2 | Agente de repositorios | Aprobación de Gate 1; extracción solo si falta historia (no-op si ya está transferida; conservar `de681eb`); validación local, publicación SSH de packages/branding, lock por SHA público y convivencia de firmas |
| Gate 3 | Agente de repositorios | Aprobación de Gate 2; publicación fast-forward de linux por SSH y tags, GitHub Actions real desde clon limpio, validación de tres repositorios |
| Cierre M0 | Propietario | Aprobación de informes y ZK-006/ZK-007 |

Si `pwd -P` o `git rev-parse --show-toplevel` muestran repositorios físicos distintos entre
agentes: STOP, identificar el canónico y reportar diferencias sin mezclar cambios. Gate 1 no
congela el tip hasta que Garnica1999 apruebe los ocho documentos y se cree el commit; después
repite el inventario completo. Gate 1 compara `keyring`, `tools`, `core` y `tests/unit`, verifica autor/committer/pusher (ID
`19987006` = Garnica1999), el alias SSH `github-zankouria`, la identidad global y el
fast-forward de `origin/main`; la reconciliación 42/43/49 sigue pendiente por SHA completo,
ramas y ancestros. Gate 2 no inicia sin
aprobación de Gate 1, no reimporta historia ya transferida, no reescribe el repositorio
original, no crea otro repositorio, no sobrescribe `main`, no usa force-push y no borra
automáticamente. HTTPS requiere STOP y aprobación. Gate 3 no inicia sin aprobación de Gate 2;
la CI remota de linux pertenece a Gate 3.

## Custodia de claves

La raíz OpenPGP es offline, bajo el mantenedor principal, con dos backups cifrados en
ubicaciones separadas. Se documentan generación, huella, subclaves, expiración, recuperación,
revocación y rotación. Las subclaves `release-packages`, `release-branding`, `release-manifest`
y `release-iso` están certificadas por la raíz. La firma de producción no corre en GitHub Actions. No se almacenan claves privadas en Git, Codebase Memory, Graphiti ni
runners. Ver ADR-0018.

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
- **Secure Boot:** fuera de 0.1; no se promete.
- **Calamares:** fuera de la ISO 0.1; `archinstall` es el único instalador de referencia.
- **Entorno live:** la entrada «Zankouria Linux install medium» inicia el entorno live,
  no un instalador gráfico. En 0.1 `archinstall` es un instalador CLI; Calamares no está
  incluido en la ISO.
- **NVIDIA:** no publicar paquetes ni mirrors hasta ZK-118.
- **Hardware:** sin GPU física, los estados quedan en `NEEDS VALIDATION`.
- **Claves:** sin keyring de producción no hay repo público. Ver ADR-0018.
- **Hardware:** QEMU/OVMF y SeaBIOS no certifican hardware; si no hay pruebas físicas, 0.1 se etiqueta como previa/experimental validada en VM.

## Criterio de release

Una release solo se publica si:

1. Gates 0-3 aprobados; `make check-deps`, `make deps`, `make validate`, `make test`,
   `make build-packages`, `make build-repository` y `make build-iso` pasan desde un clon limpio.
2. La ISO arranca en BIOS y UEFI; QEMU/OVMF no se presenta como certificación física.
3. Instalación con `archinstall` en QCOW2 con NIC desconectada, primer arranque, KDE, SDDM,
   keyring y repo; paquete de branding verificado dentro de la DB firmada.
4. Las firmas se verifican con el keyring de producción; la firma se ejecuta fuera de CI.
5. El SBOM, el manifiesto de artefactos y el de licencias están adjuntos.
6. Secure Boot no es requisito de 0.1; si se afirma, debe probarse.
7. No hay tareas P0/P1 del alcance abiertas.
