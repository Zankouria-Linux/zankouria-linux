# Guía de implementación

> **Actualización post-fusión e integración 2026-12-30 (prevalece sobre el corte
> 2026-12-29 conservado debajo como registro histórico).** `zankouria-linux` `main`
> `e81a1204c10a0c500b4505d226d17034164ff97f` y la rama local integrada
> `next/physical-validation-integration` (Bluetooth Live, Firefox/Base, `AGENTS.md`
> y lock final); `zankouria-packages` `main`
> `35fcb1d1fb957dd1196ea45a163f58e02e43f601` (PR #36: Firefox/Base 16, catálogo
> 261, snapshot de perfiles 135, L-14/SBOM+ucodes, Local LLM loopback, doctor/CLI,
> `AGENTS.md`) y `zankouria-branding` `main`
> `a68412bae52b511acaac2afe493018ce8da1a3df` (PR #10, `AGENTS.md`); PRs Linux
> #34–#40, packages #32–#36 y branding #10 fusionadas; 0 PRs abiertas.
> `dependencies.lock` fija packages `35fcb1d1…` y branding `a68412ba…` (H-01
> resuelta); el resync post-fusión está aplicado en este árbol. Snapshot Arch de
> build: `arch-x86_64-2026-12-10-4eaab64d8457111e5bb1fad0d798d206453ef137d6ed548a4930b2c6398fb010`
> (696 paquetes, closure 696/696). ISO experimental de referencia
> `8890e14938c0807777c22fceb3feccd46e4072fa9aba457d5d16bf98fad23c05` (QEMU 4/4
> PASS; validación física Live inicial con Bluetooth FAIL y Firefox ausente,
> corregidos en la rama integrada; instalación/primer arranque físico pendientes);
> ISO antigua `0c1f2724…` como rollback. **0.1 no está finalizada**; C-01 sigue
> **NO-GO**; L-14 en seguimiento fail-closed y M-11 (firmware/microcódigo)
> integrado en Base.

## Principio

Cada tarea termina con evidencia ejecutada. Un documento, un PKGBUILD o una configuración no
son prueba de funcionamiento. Si no se puede ejecutar la prueba, la tarea queda
`NEEDS VALIDATION`.

## Orden recomendado

Estado actual (2026-12-30, integración post-fusión): `zankouria-linux` `main`
`e81a1204c10a0c500b4505d226d17034164ff97f` más la rama integrada
`next/physical-validation-integration`; packages `main`
`35fcb1d1fb957dd1196ea45a163f58e02e43f601` y branding `main`
`a68412bae52b511acaac2afe493018ce8da1a3df`; PRs Linux #34–#40, packages #32–#36 y
branding #10 fusionadas (0 abiertas). `dependencies.lock` (H-01 resuelta) fija packages
`35fcb1d1…` y branding `a68412ba…` en la rama integrada. La ISO experimental de referencia
`8890e14938c0807777c22fceb3feccd46e4072fa9aba457d5d16bf98fad23c05` tiene QEMU experimental
4/4 (BIOS/UEFI, Archinstall 4.5/Calamares 3.4.3) y la validación física Live inicial reportó
Bluetooth FAIL y Firefox ausente, corregidos en la rama integrada pendiente de reconstruir y
revalidar; snapshot Arch de build
`arch-x86_64-2026-12-10-4eaab64d8457111e5bb1fad0d798d206453ef137d6ed548a4930b2c6398fb010`
(696 paquetes; closure 696/696); release 0.1 NO-GO por C-01 (sin cadena de confianza de
producción) y 0.1 no está finalizada. ZK-040 COMPLETED; ZK-150 COMPLETED para el workflow
actual; ZK-020 PARTIAL (build en chroot limpio documentado, sin build e2e de release); ZK-001
PARTIAL (tags/transporte); ZK-006 PARTIAL (evidencia formal de Gates pendiente); ZK-007
PARTIAL. Gates 0-3 aprobados históricamente no cierran M0 ni sustituyen los criterios formales
de ZK-006. 0.1 no se declara finalizada.

1. **Cerrar fundación:** ZK-001, ZK-002, ZK-003, ZK-004, ZK-005, ZK-006, ZK-007.
2. **Asegurar empaquetado:** ZK-020 (orquestación en Linux; colaboración packages/branding),
   ZK-021, ZK-030, ZK-034.
3. **Repositorio real:** ZK-031, ZK-032, ZK-033, ZK-035.
4. **ISO:** ZK-040 (completado), ZK-041, ZK-042.
5. **Instalador y matriz 0.1:** ZK-047, ZK-048, ZK-049 con Archinstall 4.5 como ruta de
   referencia; Calamares 3.4.3 (ZK-043/ZK-044/ZK-045) está integrado como ruta gráfica
   experimental y los perfiles v1.0 (ZK-046) como contrato experimental. ADR-0017 no se
   modifica y 0.1 no se declara finalizada.
6. **Validación instalada:** ZK-010, ZK-011, ZK-014, ZK-015.
7. **Escritorio:** ZK-060, ZK-061, ZK-063, ZK-065, ZK-067.
8. **Developer:** ZK-090, ZK-091, ZK-092, ZK-093.
9. **AI/ML CPU:** ZK-100, ZK-101, ZK-102, ZK-103, ZK-104, ZK-106.
10. **GPU:** ZK-110, ZK-111, ZK-112, ZK-113, ZK-116, ZK-117.
11. **Gaming:** ZK-130, ZK-131, ZK-132, ZK-133.
12. **Beta:** ZK-140, ZK-152, ZK-160, ZK-161, ZK-162.

Las tareas paralelizables están en [DEPENDENCY_GRAPH.md](DEPENDENCY_GRAPH.md).

## Procedimiento por tarea

1. Leer la tarea y sus dependencias.
2. Confirmar el estado actual con evidencia, no con informes.
3. Implementar el cambio mínimo que cumple el criterio de aceptación.
4. Ejecutar las pruebas indicadas y guardar evidencia persistente (log o resumen verificable; los
   temporales pueden eliminarse tras documentar resultados).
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

### Criterios y procedimiento normativo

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

### Estado y evidencia histórica

| Gate | Estado histórico | Evidencia disponible | Pendiente real |
|---|---|---|---|
| Gate 0 | Verificado | Cuenta activa, scopes, push dry-run sin refs | Sin re-ejecución necesaria |
| Gate 1 | Aprobado históricamente | Auditoría de solo lectura; inventarios 42/43/49/50 reconciliados según resultado histórico; transferencia completa; workspace, autoría, SSH y fast-forward | Acta detallada con mapeo SHA/ramas/rutas/ancestros sin versionar; conservar/versionar |
| Gate 2 | Aprobado históricamente | `make check-deps`/`deps`/`validate`; build en copia aislada; 27 tests; cobertura 96% en `zankourialib` | El resumen no demuestra publicación SSH de packages/branding, lock desde clon limpio, firma `release-branding` en DB `release-packages`, keyring por raíz ni ausencia de `TrustAll`; conservar/verificar sin redefinir criterios |
| Gate 3 | Aprobado técnicamente con observaciones | Merge PR #1 en main `e3d0647` (run `49343980322` SUCCESS, evento push); PR #2 en `7091227` con runs `49406146301`/`49406186640`/`49463806331` verdes | Sin tags de release; validación de tres repositorios, artefactos, firmas y manifiesto no consta completa; conservar observaciones |

La aprobación histórica de un Gate no modifica su definición normativa ni completa
automáticamente ZK-001/ZK-006. ZK-006 sigue PARTIAL; ZK-001 sigue PARTIAL por tags/transporte;
el cierre de M0 requiere además ZK-007 y aprobación del propietario.

## Custodia de claves

La raíz OpenPGP es offline, bajo el mantenedor principal, con dos backups cifrados en
ubicaciones separadas. Se documentan generación, huella, subclaves, expiración, recuperación,
revocación y rotación. Las subclaves `release-packages`, `release-branding`, `release-manifest`
y `release-iso` están certificadas por la raíz. La firma de producción no corre en GitHub Actions. No se almacenan claves privadas en Git, Codebase Memory, Graphiti ni
runners. Ver ADR-0018.

## Definition of Done

Una tarea solo se marca completada si:

- El cambio está en Git.
- Las pruebas de la tarea pasan y hay evidencia persistente (log o resumen verificable; los
  temporales pueden eliminarse tras documentar resultados).
- No hay regresiones en la suite existente.
- La documentación afectada está actualizada.
- El criterio de aceptación se cumple de forma verificable.
- Si requiere hardware y no se dispone, está `BLOCKED` o `NEEDS VALIDATION`, no "done".

## Gestión de bloqueos

- **UEFI:** no publicar ISO como soportada hasta cerrar ZK-049 (matriz del sistema instalado y
  filesystems, M4) y la matriz de hardware; ZK-040 está completado para arranque live.
- **Secure Boot:** fuera de 0.1; no se promete.
- **Calamares:** Archinstall 4.5 es la ruta de referencia; Calamares 3.4.3 está integrado
  como ruta gráfica experimental (`zankouria-calamares` 3.4.3-1 `provides=('calamares')` y
  `zankouria-calamares-config`). La ISO experimental de referencia `8890e149…` tiene QEMU
  4/4 con ambos instaladores y Firefox configurado como navegador predeterminado; la
  validación física Live inicial reportó Bluetooth FAIL y Firefox ausente, corregidos en la
  rama integrada pendiente de rebuild. No se declara release ni equivalencia formal total sin
  revisión de su matriz; C-01 sigue NO-GO y 0.1 no está finalizada.
- **Entorno live:** la entrada «Zankouria Linux install medium» inicia el entorno live,
  no un instalador automático. Los launchers **Install Zankouria** (Calamares) y
  **Archinstall (advanced installer)** se abren manualmente; ninguno se ejecuta al arrancar.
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
