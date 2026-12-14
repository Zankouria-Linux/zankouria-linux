# Registro de decisiones de arquitectura (ADR)

Estados permitidos: `Approved`, `Pending`, `Proposed`, `Deprecated`, `Rejected`.
Una ADR solo pasa a `Approved` cuando sus criterios de aceptación se cumplen.

Resumen: **12 Approved** (0001-0007, 0011, 0012, 0015, 0016, 0017), **5 Pending** (0008, 0009, 0010, 0013, 0014).

---

## ADR-0001: Arch Linux como upstream

**Contexto.** El proyecto necesita base, gestor de paquetes y herramientas de build maduras.
**Decisión.** Arch Linux como upstream; Zankouria mantiene identidad, repos y procesos propios.
**Alternativas.** Debian/Ubuntu (más estable, menos DIY), Fedora (mejor ROCm, menos control del
paquete), LFS (control total, mantenimiento inviable).
**Consecuencias.** Rolling release, AUR disponible como referencia, obligación de gestionar
snapshots y estabilidad propia.
**Licencias.** Los paquetes Arch conservan sus licencias; Zankouria audita el cierre que consume.
**Riesgos.** Cambios upstream rompen el conjunto; ciclo rápido de Python.
**Referencias.** https://wiki.archlinux.org/title/Arch_Build_System
**Aceptación.** Base reproducible en chroot; repos propios firmados; documentación de derivación.
**Estado.** Approved.

---

## ADR-0002: Repositorios por función

**Contexto.** Un único repo mezcla responsabilidades y dificulta el soporte selectivo.
**Decisión.** Repos `core`, `system`, `ai`, `gpu`, `dev`, `gaming`, `desktop`, `nvidia`.
**Alternativas.** Un repo con namespaces; repos por licencia.
**Consecuencias.** Instalación modular; más metadatos que mantener; la licencia no se deduce del
repo.
**Licencias.** La clasificación es por paquete y cierre, no por repositorio.
**Riesgos.** Duplicación de paquetes entre repos; dependencias cruzadas.
**Referencias.** [REPOSITORY_POLICY.md](REPOSITORY_POLICY.md)
**Aceptación.** `pacman.conf` con los ocho repos; instalación selectiva verificada.
**Estado.** Approved.

---

## ADR-0003: Clasificación de licencias por cierre

**Contexto.** La licencia declarada de un metapaquete no describe sus dependencias.
**Decisión.** Clasificación recursiva: FOSS, Proprietary, Mixed, Unknown, Rejected.
**Alternativas.** Clasificar solo por licencia propia; confiar en el campo `license`.
**Consecuencias.** `nvidia-open-dkms` es Mixed por depender de `nvidia-utils`; el perfil FOSS-only
bloquea Mixed y Unknown.
**Licencias.** Ver [FOSS_POLICY.md](FOSS_POLICY.md) y [LICENSE_POLICY.md](LICENSE_POLICY.md).
**Riesgos.** Grafo de dependencias cambiante; falsos negativos si falta metadata.
**Referencias.** SPDX, OSI, REUSE.
**Aceptación.** `zankouria-inventory` calcula el cierre en CI y publica el SBOM.
**Estado.** Approved.

---

## ADR-0004: Integración NVIDIA sobre paquetes de Arch

**Contexto.** Reempaquetar el driver añade carga legal y de mantenimiento.
**Decisión.** Metapaquetes que dependen de paquetes oficiales de Arch; Zankouria aporta detección,
configuración, hooks y recuperación. No se redistribuyen binarios sin permiso verificado.
**Alternativas.** Repositorio NVIDIA propio; instalar desde `.run`; solo Nouveau.
**Consecuencias.** Menos mantenimiento; dependencia de la cadencia de Arch; versión de userspace
fijada por CI.
**Licencias.** Driver y compute propietarios, declarados; módulos abiertos MIT/GPL.
**Riesgos.** Arch retira o cambia paquetes; flags upstream; EULA.
**Referencias.** [NVIDIA_DRIVER_ARCHITECTURE.md](NVIDIA_DRIVER_ARCHITECTURE.md), [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md)
**Aceptación.** Instalación, desinstalación y transición en chroot; verificación de versión.
**Estado.** Approved.

---

## ADR-0005: Un stack NVIDIA por máquina

**Contexto.** Los flavors son mutuamente excluyentes y el userspace es único.
**Decisión.** Calcular la intersección de ramas y flavors sobre todas las GPU. Blackwell exige
abierto; pre-Turing exige propietario; mixtas pre-Turing + Turing/Ada usan 580 propietario;
Blackwell + pre-Turing no tiene stack.
**Alternativas.** Rechazar todas las configuraciones mixtas; instalar dos ramas.
**Consecuencias.** El detector bloquea combinaciones inválidas y explica el motivo.
**Licencias.** Sin cambio: el stack elegido mantiene su clasificación.
**Riesgos.** La matriz depende de la lista por producto de cada driver, además de la arquitectura.
**Referencias.** README R580 `kernel_open.html`; [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md)
**Aceptación.** Fixtures de PCI IDs con los diez casos de la matriz.
**Estado.** Approved.

---

## ADR-0006: CUDA separado y Python en venv

**Contexto.** El driver no habilita frameworks; los wheels traen bibliotecas NVIDIA.
**Decisión.** Driver, CUDA y frameworks son capas separadas. `cuda`/`cudnn` por pacman; frameworks
en venv con `uv` y plantillas por arquitectura. CUDA 13 no compila Maxwell/Pascal/Volta; usar 12.9.
**Alternativas.** PyTorch del sistema; conda como base; wheels empaquetados por Zankouria.
**Consecuencias.** Dos toolkits pueden coexistir; el usuario elige backend; `zankouria env doctor`
reporta build tag y clasifica el entorno como `mixed-vendor`.
**Licencias.** Wheels redistribuidos por terceros, no por Zankouria; se declaran en el inventario.
**Riesgos.** MVC/backward compatibility se confunde con soporte completo.
**Referencias.** CUDA release notes y compatibility matrix; [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md)
**Aceptación.** Plantilla por arco con entrenamiento, inferencia y extensión propia verificados.
**Estado.** Approved.

---

## ADR-0007: DKMS y doble kernel

**Contexto.** Una actualización puede dejar sin módulo o sin arranque.
**Decisión.** `nvidia-open-dkms` por defecto; `linux` y `linux-lts` con headers; firma MOK;
initramfs validado; retención de kernel anterior; snapshot antes de actualizar.
**Alternativas.** Solo módulo precompilado (no cubre LTS); kernel único.
**Consecuencias.** Rebuild en cada kernel; ~200 MB extra; recuperación más simple.
**Licencias.** Sin impacto.
**Riesgos.** DKMS puede fallar; el doble kernel no cubre todos los fallos.
**Referencias.** [NVIDIA_DRIVER_ARCHITECTURE.md](NVIDIA_DRIVER_ARCHITECTURE.md)
**Aceptación.** Prueba de compilación en ambos kernels y arranque tras fallo simulado.
**Estado.** Approved.

---

## ADR-0008: Snapshots propios y canales

**Contexto.** Arch rolling no es estable por sí solo; ALA no es permanente.
**Decisión.** `stable` y `testing` con snapshots fechados, soak de 7 días y gate de CI; retención
propia; ALA solo fallback. Medición con `%CSIZE%`, `%ISIZE%`, `%SIZE%`, `du` y SHA-256 para
deduplicación; base y perfil medidos por separado.
**Alternativas.** Rolling puro; snapshot completo de Arch; solo ALA.
**Consecuencias.** Coste de almacenamiento y ancho de banda; rollback limitado si un binario no
es redistribuible.
**Licencias.** Snapshot FOSS completo; vendor solo con permiso verificado.
**Riesgos.** Tamaño no medido; retención insuficiente; licencia de mirrors.
**Referencias.** [REPOSITORY_POLICY.md](REPOSITORY_POLICY.md)
**Aceptación.** Informe `snapshot-report.json` con tamaño real, deduplicación y retención, más
dos snapshots promovidos y un rollback probado. **No ejecutado.**
**Estado.** Pending.

---

## ADR-0009: Base de datos de detección de GPU

**Contexto.** No se debe depender de un JSON no documentado del `.run`.
**Decisión.** Generar DB desde `pci.ids`, lista de productos soportados del README del driver y
tabla de compute capability; registrar URL, versión, fecha y hash; fallar cerrado si el parseo
cambia; revisión humana.
**Alternativas.** Parsear solo `pci.ids`; hardcodear por nombre comercial.
**Consecuencias.** Actualización por release de driver; necesita fixtures de prueba.
**Licencias.** Datos de NVIDIA citados, no redistribuidos como binario.
**Riesgos.** Cambios de formato; cobertura incompleta de SKU.
**Referencias.** https://download.nvidia.com/XFree86/Linux-x86_64/
**Aceptación.** DB generada para la rama 620 con hash y revisión; fixtures de 10 GPUs representativas.
**Estado.** Pending.

---

## ADR-0010: Divulgación y consentimiento de componentes propietarios

**Contexto.** El driver NVIDIA completo no es FOSS; la instalación debe ser informada.
**Decisión.** Dos perfiles (`foss-only`, `nvidia-official`), inventario previo, aviso de licencias y
registro en `/var/lib/zankouria/consent/`; el perfil NVIDIA muestra el cierre Mixed.
**Alternativas.** Aceptación implícita al instalar; instalar sin aviso.
**Consecuencias.** Un paso extra en el instalador; trazabilidad.
**Licencias.** Textos de NVIDIA se incluyen sin modificar; no se inventan EULAs.
**Riesgos.** El texto legal de la Driver License no está verificado.
**Referencias.** [FOSS_POLICY.md](FOSS_POLICY.md)
**Aceptación.** Revisión legal del texto y flujo del instalador probado en VM.
**Estado.** Pending.

---

## ADR-0011: Frameworks AI/ML con límites por arquitectura

**Contexto.** La disponibilidad de wheel no implica soporte.
**Decisión.** Matriz generada por CI con versión, Python, CUDA, SASS, PTX, runtime y licencia;
aceptación solo tras entrenamiento, inferencia y extensión propia.
**Alternativas.** Declarar soporte por existencia de wheel; usar solo `get_arch_list()`.
**Consecuencias.** Menos combinaciones certificadas y más honestas.
**Licencias.** Wheels de terceros con bibliotecas NVIDIA; inventariados, no redistribuidos.
**Riesgos.** Ritmo de releases; regresiones silenciosas.
**Referencias.** [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md)
**Aceptación.** Matriz publicada para un release con las pruebas ejecutadas.
**Estado.** Approved.

---

## ADR-0012: Certificación comunitaria de hardware

**Contexto.** Sin laboratorio propio, el soporte físico solo puede validarse con la comunidad.
**Decisión.** Informes con `zankouria report --hardware`, JSON con datos personales eliminados, dos
informes independientes y revisión de mantenedor para `Community Tested`.
**Alternativas.** Certificar por disponibilidad de paquete; no publicar niveles.
**Consecuencias.** Trazabilidad y confianza; carga de revisión.
**Licencias.** Los informes son datos del proyecto; se publican con permiso del autor.
**Riesgos.** Informes falsos o incompletos; sesgo de hardware.
**Referencias.** [GPU_SUPPORT.md](GPU_SUPPORT.md)
**Aceptación.** Esquema JSON, repositorio de informes y primera GPU `Community Tested`.
**Estado.** Approved.

---

## ADR-0013: Recuperación de driver y arranque

**Contexto.** Una actualización puede dejar sin GUI o sin arranque.
**Decisión.** `zankouria-nvidia-repair` con diagnóstico, dry-run y `--apply`; funciona desde TTY, chroot
e ISO, sin red; acciones: reinstalar stack, regenerar initramfs, cambiar a LTS, volver a Nouveau,
restaurar snapshot.
**Alternativas.** Depender de reinstalación manual; solo documentación.
**Consecuencias.** Requiere pruebas E2E de ocho escenarios.
**Licencias.** Sin impacto.
**Riesgos.** Falsos positivos del diagnóstico; snapshot dañado.
**Referencias.** [NVIDIA_DRIVER_ARCHITECTURE.md](NVIDIA_DRIVER_ARCHITECTURE.md)
**Aceptación.** Ocho escenarios probados y registrados. **No ejecutado.**
**Estado.** Pending.

---

## ADR-0014: Ciclo de vida de ramas NVIDIA

**Contexto.** La rama 580 soporta Maxwell/Pascal/Volta; 470 está EOL.
**Decisión.** Soportar 580 mientras haya actualizaciones de seguridad; 470 y anteriores no
soportadas; deprecación con aviso de seis meses; retirada de `stable` tras EOL.
**Alternativas.** Soportar todas las ramas; ignorar el ciclo de vida.
**Consecuencias.** Usuarios de Kepler quedan fuera; menos carga.
**Licencias.** Depende del permiso de redistribución de 580, aún no verificado.
**Riesgos.** Fechas por categoría de producto no confirmadas; redistribución no autorizada.
**Referencias.** Matriz de ciclo de vida de NVIDIA; [NVIDIA_SUPPORT.md](NVIDIA_SUPPORT.md)
**Aceptación.** Fechas oficiales por categoría archivadas y licencia de 580 verificada.
**Estado.** Pending.

---

## ADR-0015: Adopción de Zankouria como identidad del proyecto

**Contexto.** La identidad provisional se usó durante el diseño y la primera ISO. El proyecto
elige Zankouria como nombre definitivo antes de cualquier release pública.
**Decisión.** Migrar nombre, paquetes, CLI, rutas, repositorios, ISO, documentación y branding a
Zankouria. Sin alias de compatibilidad. Los ADR 0001-0014 conservan su numeración.
**Alternativas.** Mantener la identidad provisional; posponer el cambio a 1.0; usar un alias
temporal.
**Consecuencias.** Rebuild completo de paquetes e ISO; nueva clave de desarrollo; nueva
documentación visual; la arquitectura técnica no cambia.
**Implicaciones de licencia.** Los recursos visuales son originales y se licencian CC BY-SA 4.0.
No se usa propiedad intelectual de terceros. El nombre no está registrado.
**Riesgos.** Posible conflicto de marca no verificado; el tema KDE requiere prueba de
renderizado; el cambio de identidad puede introducir referencias residuales.
**Referencias.** [BRANDING.md](BRANDING.md), [VISUAL_IDENTITY.md](VISUAL_IDENTITY.md),
[KDE_THEME.md](KDE_THEME.md), [BRAND_ASSET_LICENSES.md](BRAND_ASSET_LICENSES.md),
[MIGRATION.md](MIGRATION.md).
**Criterios de aceptación.** Auditoría sin restos del identificador anterior; paquetes, CLI y
rutas migrados; ISO reconstruida; tema instalado y capturado en Plasma.
**Estado.** Approved.

---

## ADR-0016: Separación en tres repositorios

**Contexto.** El proyecto vive en un monorepo. El propietario encargó a otro agente separar y publicar `zankouria-linux`, `zankouria-packages` y `zankouria-branding`. La auditoría añadió commits y el estado deberá verificarse después de la separación.
**Decisión.** Adoptar tres repositorios con contratos explícitos. `zankouria-linux` posee integración del sistema, perfil ISO, instalador, arranque, release, documentación de arquitectura y pruebas de sistema. `zankouria-packages` posee PKGBUILDs, fuentes de paquetes, repositorio, firmas, snapshots, CI de paquetes y pruebas de empaquetado. `zankouria-branding` posee activos originales, tema KDE, wallpapers, SDDM, recetas de paquetes de marca y documentación visual. Branding publica paquetes firmados en el feed de packages; linux consume un snapshot firmado y un manifiesto de release. No hay importación directa de fuentes entre repositorios.
**Alternativas.** Monorepo; dos repositorios (linux y packages); un repositorio por paquete.
**Consecuencias.** Más coordinación de versiones y CI, menos acoplamiento. Las rutas y los commits actuales cambiarán; ZK-006 verificará la separación y ZK-007 definirá el contrato.
**Implicaciones de licencia.** Cada repositorio conserva LICENSE, SPDX y atribución. Activos de marca bajo CC BY-SA 4.0. Código bajo GPL-3.0-or-later.
**Riesgos.** Deriva de versiones, duplicación de CI, pérdida de historia, rutas rotas.
**Referencias.** [PROJECT_STATUS.md](PROJECT_STATUS.md), [TASK_BACKLOG.md](TASK_BACKLOG.md), [DEPENDENCY_GRAPH.md](DEPENDENCY_GRAPH.md).
**Criterios de aceptación.** Los tres repositorios existen con historial; ZK-001 no lo ejecuta este agente; ZK-006 comprueba árbol, remotos, CI y ausencia del identificador anterior; ZK-007 publica un manifiesto que fija snapshot de paquetes, versión de branding y checksums.
**Estado.** Approved.

---

## ADR-0017: Alcance de Zankouria 0.1

**Contexto.** La ISO actual demuestra la base, pero AI/ML, GPU y gaming no tienen implementación. Presentarlos como parte de 0.1 sería falso.
**Decisión.** Zankouria 0.1 comprende M0-M4: fundación, sistema base instalable, repositorios y claves, ISO BIOS/UEFI, instalador y escritorio KDE. AI/ML, GPU y gaming quedan en M6-M9 y no se anuncian como disponibles.
**Alternativas.** Incluir AI/ML en 0.1; publicar solo live sin instalador; posponer UEFI.
**Consecuencias.** 0.1 es una base honesta y verificable. El esfuerzo se concentra en instalación, claves y UEFI.
**Implicaciones de licencia.** Sin componentes NVIDIA propietarios en 0.1; sin modelos ni datasets.
**Riesgos.** Expectativa de una distro AI completa; comunicación debe ser explícita.
**Referencias.** [MILESTONES.md](MILESTONES.md), [TASK_BACKLOG.md](TASK_BACKLOG.md), [IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md).
**Criterios de aceptación.** Se cumplen los criterios de 0.1 de MILESTONES.md y no hay tareas P0/P1 abiertas del alcance.
**Estado.** Approved.

---

## Tabla resumen



| ADR | Decisión | Estado |
|---|---|---|
| 0001 | Base Arch | Approved |
| 0002 | Repositorios por función | Approved |
| 0003 | Clasificación por cierre | Approved |
| 0004 | Integración NVIDIA | Approved |
| 0005 | Stack único por máquina | Approved |
| 0006 | CUDA y Python | Approved |
| 0007 | DKMS y doble kernel | Approved |
| 0008 | Snapshots y canales | Pending |
| 0009 | Detección GPU | Pending |
| 0010 | Divulgación y consentimiento | Pending |
| 0011 | Frameworks AI/ML | Approved |
| 0012 | Certificación de hardware | Approved |
| 0013 | Recuperación | Pending |
| 0014 | Ciclo de vida legacy | Pending |
| 0015 | Identidad Zankouria | Approved |
| 0016 | Separación de repositorios | Approved |
| 0017 | Alcance de 0.1 | Approved |
