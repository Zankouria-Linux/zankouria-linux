# Milestones

Los milestones se declaran por evidencia ejecutada, no por documentación. Las tareas están en
[TASK_BACKLOG.md](TASK_BACKLOG.md) y el orden técnico en [DEPENDENCY_GRAPH.md](DEPENDENCY_GRAPH.md).

## Alcance de Zankouria 0.1

0.1 es una base instalable y publicable. No incluye AI/ML, GPU ni gaming.

| Criterio | Verificación |
|---|---|
| BIOS y UEFI | QEMU OVMF y SeaBIOS; hardware real cuando exista. QEMU no certifica hardware |
| Instalación automatizada | `archinstall` desatendido en `qcow2` con NIC desconectada; Calamares fuera de 0.1 |
| Primer arranque | Login, red, KDE, SDDM y `zankouria doctor` |
| Claves y repositorios | Keyring de producción, paquetes y DB firmados, `pacman` desde snapshot; KDE, SDDM y doctor en el instalado |
| Reproducibilidad | Dos builds de ISO y al menos un paquete con checksum idéntico |
| Pruebas | Unitarias, integración, ISO, instalación y recuperación |
| CI | Workflow verde desde un clon limpio |
| Recuperación | Documento y prueba de rollback de kernel, paquete y snapshot |
| Documentación | Sin afirmaciones no verificadas; sin identificador anterior |
| Seguridad | Sin claves privadas en Git/CI; SBOM, manifiesto y cadena de firma verificada |

Si UEFI no está verde, 0.1 no se publica. Secure Boot queda fuera de 0.1. Si no hay pruebas
físicas representativas, 0.1 se etiqueta como versión previa o experimental validada en VM. Calamares no forma
parte de la ISO de 0.1; `archinstall` es el único instalador de referencia. La opción offline
del instalador no sustituye la prueba con la red desconectada.

## Gates de separación y publicación

### Criterios y procedimiento normativo

La separación se ejecuta por gates. Ningún gate se declara verde por documentación: cada uno
requiere evidencia ejecutada por el agente de repositorios.

| Gate | Alcance | Evidencia mínima |
|---|---|---|
| Gate 0 | Autenticación y permisos | Cuenta activa con `repo` y `workflow`; push dry-run en los tres remotos; sin referencias creadas |
| Gate 1 | Inventario, historial y congelación | `pwd -P`, toplevel, HEAD completo, ramas, remotos, tags, worktrees y estado; reconciliación 42/43/49; comparación `keyring`/`tools`; SSH y fast-forward; tip congelado tras el commit |
| Gate 2 | Packages/branding | Extracción solo si falta historia; pruebas locales, firma, snapshot, publicación SSH y prueba desde clon limpio |
| Gate 3 | Publicación de linux y CI remota | `main` y tags publicados; GitHub Actions ejecutada desde clon limpio; tres repositorios validados |
| Cierre M0 | Aprobación | Informes Gate 0-3, ZK-006/ZK-007 y aprobación del propietario |

**Gate 0 — Autenticación y permisos.** Verificar cuenta activa, scopes `repo` y `workflow`, URLs
de los tres remotos y permiso de push con `--dry-run`. Un dry-run no crea ramas ni tags. Registrar
cuenta, fecha y resultado; nunca imprimir tokens.

**Gate 1 — Inventario y congelación.** Ejecutar `pwd -P` y `git rev-parse --show-toplevel` para
confirmar que el workspace inspeccionado es el que contiene los documentos pendientes. Registrar
SHA completo de HEAD, ramas locales y remotas, tags, remotos, `git status --porcelain=v2 --branch`
y `git worktree list --porcelain`. Reconciliar los inventarios 42/43/49 por SHA completo, rutas,
ramas y ancestro; los conteos no son criterio. Incluir los cambios documentales pendientes: no
congelar el tip hasta que Garnica1999 revise y apruebe los ocho documentos y se cree el commit;
después repetir el inventario completo sin asumir el SHA anterior.

Comparar archivos e historia de `keyring`, `tools`, `core` y `tests/unit` antes de cualquier
extracción. La lectura actual muestra árboles idénticos y que la historia ya fue transferida;
Gate 2 documenta el no-op y no reimporta. Se conserva `de681eb` y no se sobrescriben los
PKGBUILDs con shebang. Si hay divergencia o pérdida potencial de historia: **STOP** y reporte.

Verificar el alias SSH `github-zankouria`, la clave efectiva y la identidad global de
Garnica1999. Confirmar que el ID `19987006` corresponde a Garnica1999 y distinguir autor,
committer y pusher; el push puede autenticarse como la cuenta SSH `Zankouria-Linux` sin exigir
que `.author.login` coincida. Verificar el SHA de `origin/main`, que el tip propuesto sea
fast-forward y que no exista un commit remoto ausente del local. No crear otro repositorio, no
sobrescribir `main` y no usar force-push.

La reconciliación de los inventarios 42/43/49 sigue pendiente hasta relacionar SHA completos,
ramas y ancestros. Identificar el workspace canónico no cierra esta condición.

Si dos agentes están en repositorios físicos distintos, **STOP**. Se identifica el workspace
canónico y se presentan las diferencias; no se mezclan cambios automáticamente.

**Gate 2 — Packages y branding.** No ejecutar Gate 2 hasta aprobación del informe de Gate 1.
Si la comparación de Gate 1 demuestra que la historia ya fue transferida (`keyring`, `tools`,
`core`, `tests/unit`), documentar el no-op y no usar `git-filter-repo` ni reimportar contenido.
Conservar `de681eb` sin sobrescribir los PKGBUILDs. Si faltara historia, extraer solo en clones
temporales, documentar SHA nuevos, no reescribir el original y no usar force-push; STOP ante
cualquier divergencia. Cambiar los remotos definitivos al alias SSH `github-zankouria`; HTTPS
requiere detención y aprobación. Validar construcción, firma, DB, keyring, snapshot y pruebas
locales. Publicar `zankouria-packages` y `zankouria-branding`. Probar `dependencies.lock` desde
un clon limpio con los SHA públicos fijados. Verificar que un paquete de branding conserva su
firma `release-branding` dentro de una DB firmada por `release-packages`, y que el keyring
confía en ambas por certificación de la raíz. Sin `TrustAll`.

**Gate 3 — Linux y CI remota.** No ejecutar hasta aprobación de Gate 2. Publicar `zankouria-linux` y sus tags solo si el remoto usa SSH `github-zankouria` y la publicación es fast-forward. Ejecutar GitHub Actions
desde un clon limpio del remoto. Validar los tres repositorios, referencias publicadas,
artefactos, firmas y manifiesto. La CI remota se exige aquí, no antes de publicar linux: antes de
publicar solo se inspecciona la configuración.

**Cierre de M0.** El propietario aprueba los informes de Gate 0-3. ZK-006 y ZK-007 quedan
completados. Hasta entonces M0 sigue PARTIAL.

### Estado y evidencia histórica (reconciliación post-PR #2)

Los procedimientos anteriores siguen siendo los criterios normativos. La aprobación histórica de
un Gate no modifica su definición ni demuestra por sí sola el cumplimiento de todos los
criterios de ZK-006.

| Gate | Estado histórico | Evidencia disponible | Evidencia o criterio pendiente |
|---|---|---|---|
| Gate 0 | Verificado | Cuenta activa, scopes `repo`/`workflow`, push dry-run en tres remotos sin refs | Sin re-ejecución necesaria |
| Gate 1 | Aprobado históricamente | Auditoría de solo lectura aprobada; inventarios 42/43/49/50 reconciliados según resultado histórico; transferencia completa; workspace, autoría, SSH y fast-forward verificados | Informe detallado con mapeo SHA/ramas/rutas/ancestros y diferencias sin versionar en el repo; conservar/versionar la evidencia |
| Gate 2 | Aprobado históricamente | `make check-deps`/`make deps`/`make validate`; build en copia aislada; 27 tests; cobertura 96% en `zankourialib` | El resumen no demuestra publicación SSH de packages/branding, prueba de `dependencies.lock` desde clon limpio, firma `release-branding` dentro de DB `release-packages`, keyring certificado por raíz ni ausencia de `TrustAll`; conservar/verificar acta formal sin redefinir el Gate |
| Gate 3 | Aprobado técnicamente con observaciones | Merge de PR #1 en main `e3d0647` (run `49343980322`, evento push, SUCCESS); PR #2 fusionado en `7091227` con runs `49406146301`/`49406186640`/`49463806331` SUCCESS | No hay tags de release publicados; validación de tres repositorios, artefactos, firmas y manifiesto no consta completa; conservar/versionar observaciones |
| Cierre M0 | Pendiente | Propietario no ha aprobado el cierre formal; ZK-006 y ZK-007 no están completados | ZK-006 PARTIAL, ZK-007 PARTIAL, tareas de fundación y aprobación del propietario |

`ZK-001` está PARTIAL (tags de release o excepción formal pendientes; transporte observado:
fetch HTTPS + push SSH en Linux, clones HTTPS en `deps/`). `ZK-006` está PARTIAL por la evidencia
formal pendiente; no se revocan las aprobaciones históricas de Gate 1/2/3.

## M0: Fundación, identidad y separación de repositorios

**Objetivo:** proyecto coherente, con tres repositorios coordinados.
**Estado:** PARTIAL. Rebranding, assets, documentación, paquetes y separación publicados;
Gates 0-3 aprobados históricamente (Gate 3 técnicamente con observaciones), pero con evidencia
formal pendiente de conservar/verificar (ver tabla de Gates). ZK-001 está PARTIAL por tags de
release/excepción formal; ZK-006 está PARTIAL por informe detallado y criterios formales de
Gate 2 sin evidencia suficiente; ZK-007 sigue PARTIAL por el manifiesto/contrato de artefactos.
La documentación post-PR #2 se reconcilió en esta rama. Quedan restos locales ignorados de
`packages/` y un `.asc` de desarrollo auditado y excluido del contenido publicado. El cierre
formal de M0 requiere ZK-006/ZK-007, las tareas de fundación restantes y aprobación del propietario.

**Tareas:** ZK-001, ZK-002, ZK-003, ZK-004, ZK-005, ZK-006, ZK-007.
**Repositorios:** linux, branding y coordinación externa.
**Dependencias:** ninguna.
**Criterios de aceptación:**
- ZK-006 verifica los tres repositorios y el historial.
- Cero referencias al identificador anterior en contenido y nombres tracked.
- Licencias de todos los activos documentadas.
- Manifiesto de artefactos entre repositorios.
- Documentación sin afirmaciones no verificadas.
**Riesgo principal:** divergencia de historiales y publicación de secretos.


## Condiciones para cerrar M0

1. Gate 0 reporta cuenta, scopes y dry-run de los tres remotos sin referencias creadas.
2. Gate 1 reporta identidad física, HEAD completo, ramas, tags, remotos, worktrees y estado; reconcilia 42/43/49 por SHA completo, ramas y ancestro; compara `keyring`/`tools`/`core`/`tests/unit` y confirma la transferencia completa; verifica autoría (ID `19987006` = Garnica1999; autor, committer y pusher separados), SSH y fast-forward de `origin/main`; conserva `de681eb`; congela el tip solo tras el commit de los ocho documentos y repite el inventario.
3. Gate 2 reporta la extracción solo si falta historia o el no-op documentado, los SHA nuevos si aplican, la validación local y la publicación SSH de packages/branding; `dependencies.lock` funciona desde un clon limpio con SHA públicos. No inicia sin aprobación de Gate 1.
4. Gate 3 reporta la publicación fast-forward de linux por SSH, la ejecución real de GitHub Actions desde un clon limpio y la validación final de los tres repositorios. No inicia sin aprobación de Gate 2.
5. ZK-006 verifica `dependencies.lock`, la convivencia de firmas, el `.asc` residual (clave pública, huella `967386063EEDA65EE59FE65C3DC1B8292B68E75F`) y ausencia del identificador anterior.
6. ZK-007 define manifiesto, feed y verificación de firmas; el lock de repositorios no sustituye al manifiesto de artefactos.
7. La documentación no contiene afirmaciones no verificadas ni identificador anterior.
8. El propietario aprueba los informes y cierra M0.

### Estado actual frente a las condiciones de cierre de M0

- Condiciones 1-4: aprobaciones históricas conservadas (Gate 0 verificado; Gate 1/2 aprobados;
  Gate 3 aprobado técnicamente con observaciones), pero con evidencia formal pendiente de
  conservar/verificar según la tabla de Gates (especialmente Gate 2 y el informe detallado de
  Gate 1).
- Condición 5: ZK-006 permanece PARTIAL; no se cumple el reporte formal versionado de
  inventarios/SHA, `.asc`/convivencia de firmas y la dependencia ZK-001 está PARTIAL.
- Condición 6: ZK-007 permanece PARTIAL; manifiesto, feed y verificación de firmas pendientes.
- Condición 7: reconciliación documental en curso en esta rama; ZK-004 sigue PARTIAL.
- Condición 8: aprobación y cierre formal del propietario pendientes.

## Bloqueos de 0.1 frente a bloqueos futuros

| Bloqueo | 0.1 | Futuro |
|---|---|---|
| Separación de repositorios y Gates 0-3 | No (aprobados históricamente; evidencia formal pendiente de conservar/verificar) | No |
| Evidencia formal de ZK-006 y tags/transporte de ZK-001 | Sí | No |
| Contrato de artefactos ZK-007 | Sí | No |
| Build chroot limpio ZK-020 (orquestación Linux + colaboración packages/branding) y reproducibilidad ZK-023/ZK-041 | Sí | No |
| Compatibilidad en hardware distinto del T480s validado (ZK-049, M4) | Sí | No |
| Instalación ZK-048/ZK-010 | Sí | No |
| Claves de producción ZK-030 | Sí | No |
| Repo remoto y snapshot ZK-031/ZK-032 | Sí | No |
| Firma de ISO ZK-042 | Sí | No |
| CI de paquetes ZK-150 | No (completado para el workflow actual) | No |
| CI de ISO/arranque ZK-152 | Sí para release verificada | No |
| Calamares ZK-043 | No si archinstall pasa | Sí como alternativa |
| NVIDIA 580 ZK-114 | No | Sí |
| Revisión legal NVIDIA ZK-118 | No | Sí |
| GPU, AI/ML, gaming | No | Sí |
| Secure Boot ZK-050 | No | Sí |

ZK-114 y ZK-118 no bloquean M0-M4; su alcance está fuera de 0.1.

## Estado de CI

| Nivel | Estado |
|---|---|
| Workflow configurado | Sí, `.github/workflows/ci.yml` |
| Merge de PR #1 en main `e3d0647` (evento push) | Run `49343980322`, SUCCESS |
| PR #2 push `a89b5e1` | Run `49406146301`, SUCCESS |
| PR #2 pull_request `a89b5e1` | Run `49406186640`, SUCCESS |
| Merge PR #2 en main `7091227` (evento push) | Run `49463806331`, SUCCESS |
| Alcance del workflow | Validación de paquetes, 27 unitarias, cobertura, build de paquetes y artefactos en contenedor Arch |
| Cobertura ausente | No construye ISO, no arranca QEMU, no ejecuta tests estáticos de ISO, no firma artefactos y no ejecuta pruebas físicas ni reproducibilidad |
| Evidencia local/física separada | `make validate`, 27 unitarias, integración, BIOS 7/7, capturas, QEMU BIOS/UEFI y validación física T480s documentada; no forma parte del workflow remoto |

La CI remota de validación/paquetes está verde. No sustituye las pruebas estáticas de ISO
(`tests/static/test_iso_boot_entries.py`, 10 casos aún no enlazados en `Makefile`/CI; requieren
`SOURCE_DATE_EPOCH=1797279028` y `ZANKOURIA_ISO` para ejecutar los 3 casos de ISO, sin esas
variables son 7 ejecutados y 3 omitidos), las pruebas QEMU BIOS/UEFI ni la validación física
del T480s. `ZK-150` está COMPLETED para el workflow actual; `ZK-152` (CI de ISO y arranque)
sigue NOT STARTED.

## M1: Sistema base instalable

**Objetivo:** sistema instalado que arranca, configura red, usuario y servicios.
**Estado:** PARTIAL. Existen avances parciales en tareas base (ZK-011, ZK-012, ZK-014, ZK-015)
y el live es funcional, pero la instalación automatizada en `qcow2`, el primer arranque
instalado y los criterios del hito siguen sin validar; el hito no está cumplido. Se usa PARTIAL
en lugar de NOT STARTED para no ocultar el trabajo parcial existente.

**Tareas:** ZK-010, ZK-011, ZK-012, ZK-013, ZK-014, ZK-015.
**Repositorios:** linux (integración), packages (base).
**Dependencias:** M0 y M2 para repos.
**Criterios de aceptación:**
- Instalación automatizada en `qcow2` y primer arranque.
- `zankouria doctor` sin errores en instalado.
- Kernel y LTS con entradas de arranque.
- Usuario instalado sin autologin ni contraseña vacía.
**Riesgo:** `archinstall` y UEFI; Calamares fuera de 0.1.

## M2: Repositorios, firmas y snapshots

**Objetivo:** paquetes de Zankouria verificables y reproducibles desde red.
**Estado:** PARTIAL. Repo local con clave de desarrollo. Exploración de ZK-020 validada en
contenedor Arch con `devtools 1.5.3-1`, `mkarchroot` y `makechrootpkg --syncdeps`: seis
paquetes, dos ejecuciones y pruebas, sin integración versionada ni repositorios Arch fijados a
snapshots. ZK-020 tiene orquestación primaria en `zankouria-linux` con colaboración de
`zankouria-packages` (PKGBUILDs/dependencias) y `zankouria-branding` (paquetes de marca).
ZK-021 tiene CI de packages verde para tests/validación (y validación de branding separada),
sin build de paquetes ni publicación de artefactos. Faltan claves, keyring, repositorio remoto,
snapshots y verificación de firmas de producción (ZK-007/ZK-030/ZK-031/ZK-032/ZK-034).

**Tareas:** ZK-020, ZK-021, ZK-030, ZK-031, ZK-032, ZK-033, ZK-034, ZK-035.
**Repositorios:** linux (orquestación de ZK-020), packages (PKGBUILDs, repo, claves, snapshots), branding (paquetes de marca).
**Dependencias:** M0.
**Criterios de aceptación:**
- Clave de producción y keyring.
- `pacman -S` desde repo remoto en chroot limpio.
- Firma inválida rompe CI.
- Snapshot medido y rollback probado.
**Riesgo:** custodia de claves y coste de almacenamiento; reproducibilidad binaria no demostrada.

## M3: Primera ISO pública

**Objetivo:** ISO que arranca en BIOS y UEFI y se puede verificar.
**Estado:** PARTIAL. ZK-040 COMPLETED: BIOS/UEFI live validados en QEMU (CD-ROM y USB) y
ThinkPad T480s físico HW-001 (USB directa y Ventoy, KDE Plasma); captura versionada. Faltan
publicación, firma criptográfica de la ISO (ZK-042), reproducibilidad (ZK-041) y compatibilidad
en hardware distinto del T480s. ZK-049 se traslada íntegramente a M4 para la matriz del sistema
instalado y filesystems; así se elimina el ciclo M3↔M4 sin eliminar sus criterios. La ISO 0.1 no
está lista para release.

**Tareas:** ZK-040, ZK-041, ZK-042.
**Repositorios:** linux, con claves de packages.
**Dependencias:** M2.
**Criterios de aceptación:**
- BIOS y UEFI verdes en QEMU (evidencia live de ZK-040; la matriz instalada queda en ZK-049/M4).
- Checksum y firma publicados.
- Build reproducible al menos una vez.
**Riesgo:** compatibilidad OVMF/archiso y hardware; QEMU no certifica hardware.

## M4: Instalador y escritorio

**Objetivo:** instalación completa con `archinstall`, primer arranque y escritorio operativo. Calamares queda fuera de 0.1.
**Estado:** PARTIAL. Existen avances parciales (ZK-047, ZK-060, ZK-068, ZK-085; ZK-061
NEEDS VALIDATION; ZK-049 PARTIAL), pero `archinstall` está incluido en la ISO sin prueba de
instalación y el primer arranque instalado sigue sin validar; los criterios del hito no se
cumplen. Se usa PARTIAL en lugar de NOT STARTED para no ocultar el trabajo parcial.

**Tareas:** ZK-047, ZK-048, ZK-049, ZK-060, ZK-061, ZK-068, ZK-085.
**Fuera de 0.1:** ZK-043, ZK-044, ZK-045 (Calamares experimental) y ZK-046 (perfiles AI/ML, Developer, Gaming y Full, fases posteriores M5-M9).
**Repositorios:** linux (instalador), packages (metas), branding (tema y SDDM).
**Dependencias:** M1, M3.
**Criterios de aceptación:**
- Instalación en QCOW2 con NIC desconectada usando `archinstall`.
- Primer arranque, KDE, SDDM, keyring, repo y `zankouria doctor`.
- Test automatizado de instalación.
- Matriz ZK-049 de arranque BIOS/UEFI y filesystems ext4/Btrfs del sistema instalado.
- Calamares no está en la ISO de 0.1.
**Riesgo:** archinstall y módulos Arch; Calamares y perfiles futuros fuera de alcance 0.1.

## M5: Estación de desarrollo

No forma parte de 0.1.
**Tareas:** ZK-090, ZK-091, ZK-092, ZK-093.
**Dependencias:** M4.
**Criterios:** toolchain, contenedores y DB probados.

## M6: AI/ML en CPU

No forma parte de 0.1.
**Tareas:** ZK-100, ZK-101, ZK-102, ZK-103, ZK-104, ZK-105, ZK-106.
**Dependencias:** M5.
**Criterios:** PyTorch, JAX, TF y Jupyter ejecutan pruebas mínimas en CPU.

## M7: GPU AMD e Intel

No forma parte de 0.1.
**Tareas:** ZK-110, ZK-111, ZK-112, ZK-116, ZK-117.
**Dependencias:** M6.
**Criterios:** detección por PCI ID y framework ve dispositivo en hardware físico.

## M8: NVIDIA oficial

No forma parte de 0.1.
**Tareas:** ZK-113, ZK-114, ZK-115, ZK-118.
**Dependencias:** M7 y M2.
**Criterios:** driver open/legacy según GPU, CUDA en venv, dictamen legal.

## M9: Gaming FOSS

No forma parte de 0.1.
**Tareas:** ZK-130, ZK-131, ZK-132, ZK-133, ZK-134.
**Dependencias:** M7/M8.
**Criterios:** juego FOSS de referencia a 60 fps en hardware probado.

## M10: Seguridad, CI y beta pública

**Tareas:** ZK-140, ZK-141, ZK-142, ZK-143, ZK-144, ZK-145, ZK-150, ZK-151, ZK-152, ZK-153, ZK-154, ZK-155, ZK-160, ZK-161, ZK-162, ZK-163.
**Criterios:** CI verde, SBOM, avisos, gobernanza y beta descargable.

## M11: Versión estable

**Tareas:** ZK-050, ZK-155, ZK-164.
**Criterios:** soporte documentado, hardware certificado y sucesión.

## Matriz de tareas por repositorio y hito

Cada tarea aparece una sola vez. La suma coincide con el backlog de 93 tareas. La matriz asigna
ZK-020 a Linux por su orquestación primaria (con colaboración de packages/branding), ZK-049 a M4
para la matriz del sistema instalado y mantiene ZK-046 en M4 como tarea futura fuera de 0.1.

| Tarea | Repositorio | Hito | Estimación |
|---|---|---|---|
| ZK-001 | linux | M0 | 3-6 h |
| ZK-002 | linux | M0 | 8-16 h |
| ZK-003 | branding | M0 | 8-12 h |
| ZK-004 | linux | M0 | 6-10 h |
| ZK-005 | linux | M0 | 6-12 h |
| ZK-006 | linux | M0 | 12-20 h |
| ZK-007 | linux | M0 | 8-16 h |
| ZK-010 | linux | M1 | 16-24 h |
| ZK-011 | packages | M1 | 8-12 h |
| ZK-012 | packages | M1 | 8-12 h |
| ZK-013 | linux | M1 | 8-16 h |
| ZK-014 | linux | M1 | 4-8 h |
| ZK-015 | linux | M1 | 8-12 h |
| ZK-020 | linux | M2 | 8-12 h |
| ZK-021 | packages | M2 | 6-10 h |
| ZK-022 | packages | M2 | 16-24 h |
| ZK-023 | packages | M2 | 16-24 h |
| ZK-024 | packages | M2 | 8-12 h |
| ZK-025 | packages | M2 | 8-12 h |
| ZK-030 | packages | M2 | 12-20 h |
| ZK-031 | packages | M2 | 16-24 h |
| ZK-032 | packages | M2 | 24-40 h |
| ZK-033 | packages | M2 | 16-24 h |
| ZK-034 | packages | M2 | 6-10 h |
| ZK-035 | packages | M2 | 16-24 h |
| ZK-082 | packages | M2 | 6-10 h |
| ZK-040 | linux | M3 | 16-32 h |
| ZK-041 | linux | M3 | 16-24 h |
| ZK-042 | linux | M3 | 6-10 h |
| ZK-049 | linux | M4 | 12-20 h |
| ZK-043 | packages | M4 | 24-40 h |
| ZK-044 | linux | M4 | 16-24 h |
| ZK-045 | linux | M4 | 16-24 h |
| ZK-046 | packages | M4 | 12-20 h |
| ZK-047 | linux | M4 | 8-16 h |
| ZK-048 | linux | M4 | 16-24 h |
| ZK-060 | branding | M4 | 8-16 h |
| ZK-061 | branding | M4 | 4-8 h |
| ZK-068 | linux | M4 | 8-12 h |
| ZK-085 | linux | M4 | 6-10 h |
| ZK-080 | packages | M5 | 16-24 h |
| ZK-083 | packages | M5 | 8-12 h |
| ZK-084 | packages | M5 | 4-8 h |
| ZK-090 | packages | M5 | 8-12 h |
| ZK-091 | packages | M5 | 12-20 h |
| ZK-092 | packages | M5 | 8-12 h |
| ZK-093 | packages | M5 | 8-12 h |
| ZK-100 | packages | M6 | 8-16 h |
| ZK-101 | packages | M6 | 12-20 h |
| ZK-102 | packages | M6 | 8-12 h |
| ZK-103 | packages | M6 | 8-12 h |
| ZK-104 | packages | M6 | 6-10 h |
| ZK-105 | packages | M6 | 12-24 h |
| ZK-106 | packages | M6 | 16-24 h |
| ZK-081 | packages | M7 | 8-12 h |
| ZK-110 | packages | M7 | 16-24 h |
| ZK-111 | packages | M7 | 24-40 h |
| ZK-112 | packages | M7 | 16-24 h |
| ZK-116 | packages | M7 | 16-24 h |
| ZK-117 | packages | M7 | 16-24 h |
| ZK-113 | packages | M8 | 16-24 h |
| ZK-114 | packages | M8 | 40-80 h |
| ZK-115 | packages | M8 | 40-80 h |
| ZK-118 | linux | M8 | 16-40 h |
| ZK-130 | packages | M9 | 8-12 h |
| ZK-131 | packages | M9 | 12-20 h |
| ZK-132 | packages | M9 | 8-12 h |
| ZK-133 | packages | M9 | 8-12 h |
| ZK-134 | packages | M9 | 16-24 h |
| ZK-062 | branding | M10 | 12-20 h |
| ZK-063 | branding | M10 | 8-12 h |
| ZK-064 | branding | M10 | 12-20 h |
| ZK-065 | branding | M10 | 4-8 h |
| ZK-066 | branding | M10 | 6-10 h |
| ZK-067 | branding | M10 | 16-24 h |
| ZK-140 | packages | M10 | 16-24 h |
| ZK-141 | linux | M10 | 8-12 h |
| ZK-142 | linux | M10 | 8-12 h |
| ZK-143 | linux | M10 | 12-20 h |
| ZK-144 | linux | M10 | 8-12 h |
| ZK-145 | packages | M10 | 12-20 h |
| ZK-150 | linux | M10 | 8-12 h |
| ZK-151 | linux | M10 | 16-24 h |
| ZK-152 | linux | M10 | 16-24 h |
| ZK-153 | packages | M10 | 8-12 h |
| ZK-154 | linux | M10 | 16-24 h |
| ZK-155 | linux | M10 | 40-80 h |
| ZK-160 | linux | M10 | 16-24 h |
| ZK-161 | linux | M10 | 4-8 h |
| ZK-162 | linux | M10 | 8-40 h |
| ZK-163 | linux | M10 | 4-8 h |
| ZK-050 | linux | M11 | 40-80 h |
| ZK-164 | linux | M11 | 8-16 h |

## Estimación por hito y repositorio

Estimaciones puntuales del backlog, sin contingencia. El rango 637-1106 h se conserva como
envolvente de planificación de M0-M4, que incluye pruebas, revisión e incertidumbre.

| Hito | Linux | Packages | Branding | Total |
|---|---|---|---|---|
| M0 | 43-80 h | 0 | 8-12 h | 51-92 h |
| M1 | 36-60 h | 16-24 h | 0 | 52-84 h |
| M2 | 8-12 h | 150-234 h | 0 | 158-246 h |
| M3 | 38-66 h | 0 | 0 | 38-66 h |
| M4 total (incluye Calamares experimental y perfiles futuros ZK-046) | 82-130 h | 36-60 h | 12-24 h | 130-214 h |
| M4 0.1 (archinstall, sin Calamares ni perfiles futuros) | 50-82 h | 0 | 12-24 h | 62-106 h |
| **M0-M4 puntual (incluye experimental)** | **207-348 h** | **202-318 h** | **20-36 h** | **429-702 h** |
| **M0-M4 0.1 (sin Calamares ni perfiles futuros)** | **179-308 h** | **174-270 h** | **20-36 h** | **373-614 h** |
| **Envolvente** |  |  |  | **637-1106 h** |

M0 incluye ZK-006 y ZK-007. El trabajo puntual de 0.1, con `archinstall` y sin Calamares, es
373-614 h. La cifra 369-610 h era intermedia y no modelaba la exclusión de Calamares; no se usa
como base. Incluyendo Calamares experimental, M0-M4 suma 429-702 h. La diferencia hasta
637-1106 h es contingencia, no una tarea duplicada:

| Contingencia de 0.1 | Horas |
|---|---|
| Integración, QEMU y matriz de pruebas | 100-180 h |
| Hardware y depuración UEFI/BIOS | 40-80 h |
| Revisión, documentación y coordinación | 32-64 h |
| Upstream y gestión de claves | 36-80 h |
| **Contingencia propia de 0.1** | **208-404 h** |

| Reconciliación del envelope | Horas |
|---|---|
| Trabajo directo 0.1 (archinstall) | 373-614 h |
| Contingencia propia de 0.1 | 208-404 h |
| **Envolvente 0.1** | **581-1018 h** |
| Calamares experimental, presupuesto separado | 56-88 h |
| **Envolvente M0-M4 con Calamares** | **637-1106 h** |

La diferencia 264-492 h no es una contingencia de 0.1: es la distancia entre el envelope que
incluye Calamares (637-1106) y el trabajo directo de 0.1 (373-614), y equivale a
208-404 h de contingencia propia más 56-88 h de Calamares. Calamares es esfuerzo excluido de
0.1, por eso se presupuesta aparte y no se suma a la contingencia de 0.1.

El total de 1129-1918 h corresponde a las 93 tareas de toda la hoja de ruta, no a M0-M4.
No es una estimación del proyecto completo ni una fecha de finalización.
