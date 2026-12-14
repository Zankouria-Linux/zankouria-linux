# Milestones

Los milestones se declaran por evidencia ejecutada, no por documentación. Las tareas están en
[TASK_BACKLOG.md](TASK_BACKLOG.md) y el orden técnico en [DEPENDENCY_GRAPH.md](DEPENDENCY_GRAPH.md).

## M0 — Fundación y migración de identidad

**Objetivo:** proyecto coherente, documentado y con identidad Zankouria.
**Estado:** PARTIAL. Rebranding, assets, documentación base y paquetes completados; falta gobernanza, remoto y consistencia documental.

**Tareas:** ZK-001, ZK-002, ZK-003, ZK-004, ZK-005.
**Dependencias:** ninguna.
**Criterios de aceptación:**
- 0 referencias al identificador anterior en el árbol versionado.
- Remoto público con historial y tag.
- Licencias de todos los activos documentadas.
- Documentación sin afirmaciones no verificadas.
**Riesgo principal:** publicar secretos o prometer más de lo implementado.

## M1 — Sistema base instalable

**Objetivo:** sistema instalado que arranca, configura red, usuario y servicios.
**Estado:** NOT STARTED. Solo existe el live.

**Tareas:** ZK-010, ZK-011, ZK-012, ZK-013, ZK-014, ZK-015.
**Dependencias:** M0, M2 para repos.
**Criterios de aceptación:**
- Instalación automatizada en `qcow2` y primer arranque.
- `zankouria doctor` sin errores en instalado.
- Kernel y LTS con entradas de arranque.
- Usuario instalado sin autologin ni contraseña vacía.
**Riesgo:** archinstall/Calamares y UEFI.

## M2 — Repositorios, firmas y snapshots

**Objetivo:** paquetes de Zankouria verificables y reproducibles desde red.
**Estado:** PARTIAL. Repo local con clave dev.

**Tareas:** ZK-020, ZK-021, ZK-030, ZK-031, ZK-032, ZK-033, ZK-034, ZK-035.
**Dependencias:** M0.
**Criterios de aceptación:**
- Clave de producción y keyring.
- `pacman -S` desde repo remoto en chroot limpio.
- Firma inválida rompe CI.
- Snapshot medido y rollback probado.
**Riesgo:** custodia de claves y coste de almacenamiento.

## M3 — Primera ISO pública

**Objetivo:** ISO que arranca en BIOS y UEFI y se puede verificar.
**Estado:** PARTIAL. BIOS 7/7; UEFI bloqueado.

**Tareas:** ZK-040, ZK-041, ZK-042, ZK-049.
**Dependencias:** M2.
**Criterios de aceptación:**
- BIOS y UEFI verdes en QEMU.
- Checksum y firma publicados.
- Build reproducible al menos una vez.
**Riesgo:** compatibilidad OVMF/archiso y hardware.

## M4 — Instalador y escritorio

**Objetivo:** instalación completa con Calamares y escritorio operativo.
**Estado:** NOT STARTED. Calamares sin empaquetar; archinstall sin prueba.

**Tareas:** ZK-043, ZK-044, ZK-045, ZK-046, ZK-047, ZK-048, ZK-060, ZK-061, ZK-068.
**Dependencias:** M1, M3.
**Criterios de aceptación:**
- Instalación offline y primer arranque.
- KDE, SDDM y tema aplicados.
- Test automatizado de instalación.
**Riesgo:** Calamares y módulos Arch.

## M5 — Estación de desarrollo

**Objetivo:** perfil developer funcional.
**Tareas:** ZK-090, ZK-091, ZK-092, ZK-093.
**Dependencias:** M4.
**Criterios de aceptación:** toolchain, contenedores y DB probados.
**Riesgo:** ABI de Python y tamaño.

## M6 — AI/ML en CPU

**Objetivo:** entorno AI/ML reproducible sin GPU.
**Tareas:** ZK-100, ZK-101, ZK-102, ZK-103, ZK-104, ZK-105, ZK-106.
**Dependencias:** M5.
**Criterios de aceptación:** PyTorch, JAX, TF y Jupyter ejecutan pruebas mínimas.
**Riesgo:** wheels y licencias.

## M7 — GPU AMD e Intel

**Objetivo:** detección y cómputo AMD/Intel.
**Tareas:** ZK-110, ZK-111, ZK-112, ZK-116, ZK-117.
**Dependencias:** M6.
**Criterios de aceptación:** detección por PCI ID y framework ve dispositivo en hardware.
**Riesgo:** hardware y kernels.

## M8 — NVIDIA oficial

**Objetivo:** integración NVIDIA transparente y legal.
**Tareas:** ZK-113, ZK-114, ZK-115, ZK-118.
**Dependencias:** M7, M2.
**Criterios de aceptación:** driver open/legacy según GPU, CUDA en venv, dictamen legal.
**Riesgo:** hardware, licencias y ciclo de vida.

## M9 — Gaming FOSS

**Objetivo:** stack de juego libre coherente.
**Tareas:** ZK-130, ZK-131, ZK-132, ZK-133, ZK-134.
**Dependencias:** M7/M8.
**Criterios de aceptación:** juego FOSS de referencia a 60 fps en hardware probado.
**Riesgo:** drivers y HDR.

## M10 — Seguridad, CI y beta pública

**Objetivo:** proyecto publicable con seguridad y soporte mínimos.
**Tareas:** ZK-140, ZK-141, ZK-142, ZK-143, ZK-144, ZK-145, ZK-150, ZK-151, ZK-152, ZK-153, ZK-154, ZK-155, ZK-160, ZK-161, ZK-162, ZK-163.
**Dependencias:** M1-M9.
**Criterios de aceptación:** CI verde, SBOM, avisos, gobernanza, beta descargable.
**Riesgo:** sostenibilidad y carga de soporte.

## M11 — Versión estable

**Objetivo:** release mantenible con soporte y certificación.
**Tareas:** ZK-050, ZK-155, ZK-164.
**Dependencias:** M10.
**Criterios de aceptación:** soporte documentado, hardware certificado, sucesión.
**Riesgo:** equipo insuficiente.
