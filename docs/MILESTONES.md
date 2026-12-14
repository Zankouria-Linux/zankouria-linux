# Milestones

Los milestones se declaran por evidencia ejecutada, no por documentación. Las tareas están en
[TASK_BACKLOG.md](TASK_BACKLOG.md) y el orden técnico en [DEPENDENCY_GRAPH.md](DEPENDENCY_GRAPH.md).

## Alcance de Zankouria 0.1

0.1 es una base instalable y publicable. No incluye AI/ML, GPU ni gaming.

| Criterio | Verificación |
|---|---|
| BIOS y UEFI | QEMU OVMF y SeaBIOS; hardware real cuando exista |
| Instalación automatizada | Instalación desatendida en `qcow2` sin red, con Calamares o archinstall |
| Primer arranque | Login, red, KDE, SDDM y `zankouria doctor` |
| Claves y repositorios | Keyring de producción, paquetes y DB firmados, `pacman` desde snapshot |
| Reproducibilidad | Dos builds de ISO y al menos un paquete con checksum idéntico |
| Pruebas | Unitarias, integración, ISO, instalación y recuperación |
| CI | Workflow verde desde un clon limpio |
| Recuperación | Documento y prueba de rollback de kernel, paquete y snapshot |
| Documentación | Sin afirmaciones no verificadas; sin identificador anterior |
| Seguridad | Sin claves privadas en Git; SBOM y manifiesto de licencias |

Si UEFI no está verde, 0.1 no se publica como soportada. Si Calamares no se valida de extremo a
extremo, 0.1 puede publicarse con `archinstall` y Calamares marcado como experimental, nunca
como instalador probado.

## M0: Fundación, identidad y separación de repositorios

**Objetivo:** proyecto coherente, con tres repositorios coordinados.
**Estado:** PARTIAL. Rebranding, assets, documentación y paquetes completados. La separación
la ejecuta otro agente; ZK-001 no se ejecuta aquí.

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

## M1: Sistema base instalable

**Objetivo:** sistema instalado que arranca, configura red, usuario y servicios.
**Estado:** NOT STARTED. Solo existe el live.

**Tareas:** ZK-010, ZK-011, ZK-012, ZK-013, ZK-014, ZK-015.
**Repositorios:** linux (integración), packages (base).
**Dependencias:** M0 y M2 para repos.
**Criterios de aceptación:**
- Instalación automatizada en `qcow2` y primer arranque.
- `zankouria doctor` sin errores en instalado.
- Kernel y LTS con entradas de arranque.
- Usuario instalado sin autologin ni contraseña vacía.
**Riesgo:** archinstall/Calamares y UEFI.

## M2: Repositorios, firmas y snapshots

**Objetivo:** paquetes de Zankouria verificables y reproducibles desde red.
**Estado:** PARTIAL. Repo local con clave de desarrollo.

**Tareas:** ZK-020, ZK-021, ZK-030, ZK-031, ZK-032, ZK-033, ZK-034, ZK-035.
**Repositorios:** packages.
**Dependencias:** M0.
**Criterios de aceptación:**
- Clave de producción y keyring.
- `pacman -S` desde repo remoto en chroot limpio.
- Firma inválida rompe CI.
- Snapshot medido y rollback probado.
**Riesgo:** custodia de claves y coste de almacenamiento.

## M3: Primera ISO pública

**Objetivo:** ISO que arranca en BIOS y UEFI y se puede verificar.
**Estado:** PARTIAL. BIOS 7/7; UEFI bloqueado.

**Tareas:** ZK-040, ZK-041, ZK-042, ZK-049.
**Repositorios:** linux, con claves de packages.
**Dependencias:** M2.
**Criterios de aceptación:**
- BIOS y UEFI verdes en QEMU.
- Checksum y firma publicados.
- Build reproducible al menos una vez.
**Riesgo:** compatibilidad OVMF/archiso y hardware.

## M4: Instalador y escritorio

**Objetivo:** instalación completa con Calamares y escritorio operativo.
**Estado:** NOT STARTED. Calamares sin empaquetar; archinstall sin prueba.

**Tareas:** ZK-043, ZK-044, ZK-045, ZK-046, ZK-047, ZK-048, ZK-060, ZK-061, ZK-068.
**Repositorios:** linux (instalador), packages (Calamares y metas), branding (tema y SDDM).
**Dependencias:** M1, M3. ZK-043 no inicia hasta ZK-040 y ZK-049 verdes.
**Criterios de aceptación:**
- Instalación offline y primer arranque.
- KDE, SDDM y tema aplicados.
- Test automatizado de instalación.
**Riesgo:** Calamares y módulos Arch.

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

## Estimación por hito y repositorio

Estimaciones puntuales del backlog, sin contingencia. El rango 637-1106 h se conserva como
envolvente de planificación de M0-M4, que incluye pruebas, revisión e incertidumbre.

| Hito | Linux | Packages | Branding | Total |
|---|---|---|---|---|
| M0 | 43-80 h | 0 | 8-12 h | 51-92 h |
| M1 | 36-60 h | 16-24 h | 0 | 52-84 h |
| M2 | 0 | 104-164 h | 0 | 104-164 h |
| M3 | 50-86 h | 0 | 0 | 50-86 h |
| M4 | 64-100 h | 36-60 h | 12-24 h | 112-184 h |
| **M0-M4 puntual** | **193-326 h** | **156-248 h** | **20-36 h** | **369-610 h** |
| **Envolvente** |  |  |  | **637-1106 h** |

M0 incluye ZK-006 y ZK-007. La diferencia entre la suma puntual y la envolvente es contingencia
de integración, pruebas en hardware y revisiones. No es una estimación del proyecto completo.
