# Registro de decisiones de arquitectura (ADR)

Estados permitidos: `Approved`, `Pending`, `Proposed`, `Deprecated`, `Rejected`.
Una ADR solo pasa a `Approved` cuando sus criterios de aceptación se cumplen.

Resumen: **13 Approved** (0001-0007, 0011, 0012, 0015, 0016, 0017, 0018), **5 Pending** (0008, 0009, 0010, 0013, 0014).

> Nota de estado posterior (2026-12-15): estas ADRs conservan el contexto y las decisiones de su
> aprobación. Los Gates 0-3 fueron aprobados históricamente (Gate 3 técnicamente, con
> observaciones documentadas); PR #1 y PR #2 están fusionados en `main` (`7091227`). El estado
> operativo reconciliado está en [PROJECT_STATUS.md](PROJECT_STATUS.md) y
> [MILESTONES.md](MILESTONES.md). Esta nota no modifica ninguna decisión ADR.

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

**Contexto.** El proyecto vivía en un monorepo. El propietario encargó a otro agente separar y publicar `zankouria-linux`, `zankouria-packages` y `zankouria-branding`. La separación externa ya dejó remoto `origin`, rama `main`, `dependencies.lock` con SHA de packages y branding, y clones en `deps/`. Los inventarios de commits reportados difieren: 42, 43 y 49 observados. No se reconcilian con operaciones Git; Gates 1-3 lo verificarán. Quedan restos locales en `packages/` y un `.asc` ignorado.
**Decisión.** Adoptar tres repositorios con responsabilidades y contratos explícitos. `packages/keyring` y `packages/tools` pertenecen a `zankouria-packages`; el agente de repositorios los transfiere y no se duplican en linux. linux conserva solo integración y construcción de ISO:

| Repositorio | Produce | Consume |
|---|---|---|
| `zankouria-branding` | Paquetes de marca firmados, activos, tema, wallpapers, SDDM | Nada del árbol de linux |
| `zankouria-packages` | PKGBUILDs, paquetes, DB firmada, snapshots inmutables y manifiesto firmado | Paquetes de marca publicados por branding |
| `zankouria-linux` | ISO, instalador, arranque, release y pruebas de sistema | Snapshot firmado de packages y paquetes de branding |

**Contrato de artefactos.**
1. Branding construye `zankouria-branding`, `zankouria-wallpapers` y `zankouria-kde-theme`, los firma con `release-branding` y los publica en el feed de packages. No se copian SVG ni PNG a linux.
2. Packages indexa esos paquetes, resuelve dependencias y publica un snapshot inmutable en `snapshots/YYYY-MM-DD/`. Un snapshot no se sobrescribe; una corrección crea otro snapshot.
3. Cada snapshot incluye `snapshot-<id>.json`, su firma `.sig`, la base de datos firmada y los paquetes. El manifiesto contiene, por paquete: nombre, versión, arquitectura, SHA-256 del artefacto, repositorio fuente, commit Git de procedencia, licencia y clasificación FOSS. Incluye además la versión de Arch usada, la fecha, el responsable y el hash del propio manifiesto.
4. Linux fija el snapshot por ID y hash, no por fecha ni por rama. La ISO registra el ID del snapshot y el hash del manifiesto. Si el manifiesto o una firma no verifican, el build falla.

**Residuo de clave de desarrollo.** El archivo `.asc` en `packages/keyring` es una clave pública de desarrollo de la etapa anterior, huella `967386063EEDA65EE59FE65C3DC1B8292B68E75F`, ignorada por Git. No es material privado ni se usa como ancla de confianza. No se elimina ni rota desde aquí; Gate 1 audita y Gate 2 decide su transferencia o retiro. Si en el futuro aparece material privado, se detiene la publicación y se documenta el incidente.

**Reconciliación de historiales.** Gate 1 compara los inventarios 42, 43 y 49 por SHA completo, rutas, ramas y relaciones de ancestro; la reconciliación sigue pendiente y no se cierra por identificar el workspace canónico. Distingue ramas locales, remotos configurados y referencias realmente publicadas. Los cambios documentales pendientes se incluyen en el inventario; no se descartan ni se auto-commitean.

**Versionado de fuentes frente a artefactos.** El SHA de un commit Git identifica la receta o el código fuente y no sustituye al SHA-256 del paquete, ni a la firma del snapshot, ni al hash del manifiesto. Un mismo commit puede producir artefactos distintos si cambia el entorno; un artefacto publicado no cambia aunque el commit avance. El manifiesto registra ambos: `source_commit` y `artifact_sha256`.

**Confianza y firmas.** La clave raíz se custodia offline y se distribuye en `zankouria-keyring`. Las subclaves de release firman paquetes y manifiestos. linux importa el keyring desde una fuente autenticada, verifica la firma de la DB, la firma de cada paquete y la firma del manifiesto, y compara los SHA-256. La rotación y revocación se documentan y se prueban antes de publicar. No se usa `TrustAll`.


**Subclaves y cadena de firma.** La raíz certifica únicamente las siguientes subclaves; no se admiten claves independientes:

| Subclave | Firma | Verificación |
|---|---|---|
| `release-packages` | Paquetes `.pkg.tar.zst` y base de datos `zankouria.db` | Linux y pacman con keyring de producción |
| `release-branding` | Paquetes de marca publicados por branding | Packages verifica contra la raíz antes de integrarlos |
| `release-manifest` | Manifiesto de snapshot, checksums y metadatos de release | Linux verifica antes de construir la ISO |
| `release-iso` | ISO y archivo de checksums | Verificación de descarga y release |

El manifiesto incluye el hash y la firma de la DB, y la lista de paquetes de branding con su SHA-256. Packages no acepta un paquete de branding sin firma válida de `release-branding`. Linux no acepta un snapshot sin manifiesto firmado por `release-manifest` y sin DB firmada por `release-packages`.

**Prueba de verificación obligatoria.** Debe fallar ante: paquete sin firma, firma inválida, clave desconocida, manifiesto modificado y base de datos sin firma. La prueba se ejecuta en CI con una clave de test y en el release con la clave de producción.

**Convvivencia de firmas.** La firma del paquete es independiente de la firma de la DB. `repo-add` indexa el paquete y firma la DB con `release-packages`, pero no reemplaza el `.sig` del paquete firmado por `release-branding`. El keyring distribuye la raíz y ambas subclaves certificadas; pacman y las pruebas verifican paquete, DB y manifiesto sin `TrustAll`. Gate 2 comprueba en un chroot limpio que un paquete de branding se instala desde el snapshot final y que su firma sigue siendo válida. Si la firma no se conserva o no verifica, STOP.

**Archivo `.asc` histórico.** La clave pública de desarrollo identificada no se incorpora al keyring activo ni se usa como ancla. Gate 1 comprueba si existen paquetes, DB o artefactos históricos firmados con ella. Si existen, se conserva en un archivo histórico marcado NO CONFIABLE y excluido de la verificación de producción. Si no existen, se conservan huella y procedencia en documentación y el archivo se excluye del contenido publicado. No se elimina localmente antes de Gate 1.

**Transferencia de código.** Antes de extraer se comparan archivos e historia de `packages/keyring`, `packages/tools`, `packages/core` y `tests/unit`. La lectura actual muestra que `1970fc3` retiró esas rutas de linux, que los árboles coinciden entre commits equivalentes (`aa06a80`↔`341219f`, `b4d1115`↔`5796647`, `1cd1fe5`↔`a43403c`; `85719bf`/`9f81171` para el estado inicial) y que la transferencia es completa; solo quedan restos ignorados. `de681eb` añade el shebang a tres PKGBUILDs y debe conservarse sin sobrescribir. Gate 2 documenta el no-op y no ejecuta `git-filter-repo` ni reimporta contenido. Si hubiera que extraer, se hace exclusivamente en clones temporales, documentando los SHA nuevos y sin reescribir el original ni force-push. Ante cualquier divergencia o pérdida potencial de historia: STOP.

**Selección de referencia Git.** Gate 1 elige rama remota y SHA de partida por SHA completo, rutas, ramas, tags y ancestro. Los conteos 42/43/49 no son criterio de selección. Distingue referencias locales, remotos configurados y commits publicados. Los ocho cambios documentales pendientes se incluyen en el inventario, pero el tip no se congela hasta que Garnica1999 los revise y apruebe y se cree el commit; después se repite el inventario sin asumir el SHA.

**Transporte y publicación.** Los remotos definitivos usan SSH con alias `github-zankouria`: `git@github-zankouria:Zankouria-Linux/<repo>.git`. El remoto HTTPS actual debe corregirse antes de publicar; una razón técnica para HTTPS exige STOP y aprobación. Consérvase la identidad global de Garnica1999. Se distinguen autor, committer y pusher: los cambios de Garnica1999 pueden quedar atribuidos a Garnica1999 aunque el push se autentique por SSH como `Zankouria-Linux`; el ID `19987006` corresponde a Garnica1999 y no se exige que `.author.login` coincida con la cuenta SSH. `zankouria-linux` ya tiene `origin/main`; antes de publicar se verifica su SHA remoto, que el tip propuesto sea fast-forward y que no falten commits remotos. No se crea otro repositorio, no se sobrescribe `main` y no se usa force-push.

**Gates de publicación.** Gate 0: autenticación y permisos. Gate 1: inventario, historial, SHA, referencias, working tree, comparación `keyring`/`tools`, SSH y fast-forward, congelación del tip solo tras el commit de los ocho documentos y aprobación del informe. Gate 2: no inicia sin aprobación de Gate 1; extracción solo si falta historia, validación local y publicación SSH de `zankouria-packages` y `zankouria-branding`, con prueba de dependencias públicas fijadas por SHA. Gate 3: no inicia sin aprobación de Gate 2; publicación fast-forward de `zankouria-linux` por SSH, ejecución real de GitHub Actions desde un clon limpio y validación final de los tres repositorios. La CI remota de linux no se exige antes de publicar ese repositorio; antes solo se inspecciona la configuración. El cierre de M0 requiere aprobación de los informes y ZK-006/ZK-007.

**Alternativas.** Monorepo; dos repositorios; un repositorio por paquete.
**Consecuencias.** Más coordinación de versiones y CI, menos acoplamiento. `dependencies.lock` fija repositorios, no artefactos: no sustituye checksums, firmas ni manifiesto. Las rutas y commits cambiaron.
**Implicaciones de licencia.** Cada repositorio conserva LICENSE, SPDX y atribución. Activos CC BY-SA 4.0; código GPL-3.0-or-later.
**Riesgos.** Deriva de versiones, duplicación de CI, pérdida de historia, rutas rotas, confianza mal configurada.
**Referencias.** [PROJECT_STATUS.md](PROJECT_STATUS.md), [TASK_BACKLOG.md](TASK_BACKLOG.md), [DEPENDENCY_GRAPH.md](DEPENDENCY_GRAPH.md), [REPOSITORY_POLICY.md](REPOSITORY_POLICY.md).
**Criterios de aceptación.** Gate 1 verifica identidad, HEAD, ramas, tags, historial, árbol de trabajo, remotos, restos locales y el `.asc`; Gate 2 valida la transferencia y las firmas; Gate 3 valida la publicación y CI remota; ZK-006 publica el informe con los inventarios 42/43/49 y la transferencia de keyring/tools; ZK-007 publica un manifiesto con paquetes, versiones, arquitecturas, SHA-256, repositorios fuente, commits, firmas y SBOM; linux construye una ISO usando un snapshot fijado y rechaza un manifiesto inválido.
**Estado.** Approved.

---

## ADR-0017: Alcance de Zankouria 0.1

**Contexto.** La ISO actual demuestra la base, pero AI/ML, GPU y gaming no tienen implementación. UEFI está bloqueado, Calamares no está empaquetado y la CI remota no se validó.
**Decisión.** Zankouria 0.1 comprende M0-M4: fundación, sistema base instalable, repositorios y claves, ISO BIOS/UEFI, instalador y escritorio KDE. BIOS y UEFI son requisitos bloqueantes. Secure Boot queda fuera de 0.1. El único instalador de referencia es `archinstall`; Calamares queda fuera de la ISO de 0.1, continúa experimental y no tiene desarrollo activo hasta completar la base con `archinstall`. La instalación de referencia debe completarse en QCOW2 con la red realmente desconectada, primer arranque, KDE, SDDM, keyring y repositorio Zankouria. Usar la opción offline del instalador no sustituye esa prueba.
**Alternativas.** Incluir AI/ML en 0.1; exigir Calamares; incluir Secure Boot; publicar solo live; posponer UEFI.
**Consecuencias.** 0.1 es una base honesta y verificable. El esfuerzo se concentra en UEFI, instalación, claves y repo. Validar UEFI en QEMU/OVMF no certifica hardware físico. Si no hay pruebas físicas representativas, 0.1 se identifica como versión previa o experimental validada en máquinas virtuales, sin afirmaciones generales de compatibilidad. Una estable posterior exige pruebas físicas.
**Implicaciones de licencia.** Sin componentes NVIDIA propietarios en 0.1; sin modelos ni datasets. Secure Boot fuera de alcance.
**Riesgos.** Expectativa de una distro AI completa; UEFI bloqueado; Calamares fuera.
**Referencias.** [MILESTONES.md](MILESTONES.md), [TASK_BACKLOG.md](TASK_BACKLOG.md), [IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md).
**Criterios de aceptación.** BIOS y UEFI verdes en QEMU/OVMF; instalación offline con red desconectada; primer arranque con KDE, SDDM, keyring y repo; pruebas automatizadas; CI remota verde; recuperación documentada; sin P0/P1 del alcance. ZK-114 y ZK-118 no bloquean 0.1.
**Estado.** Approved.

---

## ADR-0018: Custodia de claves y firma de producción

**Contexto.** La firma actual usa una clave de desarrollo. Publicar un repo o ISO con esa clave sería un fallo de confianza. No debe haber claves privadas en Git, Codebase Memory, Graphiti ni runners.
**Decisión.** Usar una clave raíz OpenPGP offline bajo responsabilidad inicial del mantenedor principal, con dos copias de seguridad cifradas en ubicaciones separadas. Documentar generación, huella, subclaves, expiración, recuperación, revocación y rotación. No se introduce un esquema de múltiples custodios en esta etapa. Las subclaves de publicación están separadas de la raíz. La firma de producción se ejecuta en un procedimiento independiente de los workflows ordinarios; GitHub Actions con runners hospedados se usa para pruebas, validaciones y builds sin claves privadas de producción. Los runners propios se reservan para pruebas que requieran hardware específico. Ninguna clave privada se almacena en Git, Codebase Memory, Graphiti o CI.
**Cadena de firma.** La raíz certifica las subclaves y no se aceptan claves independientes: `release-packages` firma paquetes y la base de datos `zankouria.db`; `release-branding` firma los paquetes de marca; `release-manifest` firma el manifiesto de snapshot, checksums y metadatos; `release-iso` firma la ISO y su archivo de checksums. Packages solo integra paquetes de branding cuya firma verifique contra la raíz y registra su SHA-256 en el manifiesto. Linux solo construye desde un snapshot con manifiesto válido de `release-manifest` y DB válida de `release-packages`. La verificación debe fallar ante paquete sin firma, firma inválida, clave desconocida, manifiesto modificado y DB sin firma; se prueba con clave de test en CI y con la clave de producción fuera de CI. El detalle operativo está en ADR-0016 y en [REPOSITORY_POLICY.md](REPOSITORY_POLICY.md).
**Convvivencia de firmas.** La subclave `release-branding` firma cada paquete de marca; `release-packages` firma la DB que lo indexa. Ambas están certificadas por la raíz y el keyring confía en ambas. La firma del paquete no se sustituye al agregarlo a la DB. Gate 2 verifica en un chroot limpio que el paquete de branding conserva su firma y se instala desde el snapshot final, sin `TrustAll`. Si la firma se pierde o no verifica, se detiene la publicación.

**Alternativas.** Una sola clave para todo; clave en CI; KMS externo; firma manual por release.
**Consecuencias.** La firma es más lenta y manual, pero la raíz no toca runners. La rotación y revocación deben probarse.
**Implicaciones de licencia.** Sin impacto en licencias de software; los artefactos firmados conservan su licencia.
**Riesgos.** Pérdida de la raíz, backups incompletos, firma con clave equivocada, exposición en un runner.
**Referencias.** [REPOSITORY_POLICY.md](REPOSITORY_POLICY.md), [TASK_BACKLOG.md](TASK_BACKLOG.md), [IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md).
**Criterios de aceptación.** Ceremonia documentada con huella; raíz offline; dos backups cifrados en ubicaciones separadas; expiración y rotación definidas; restauración y revocación probadas; subclaves `release-packages`, `release-branding`, `release-manifest` y `release-iso` certificadas por la raíz; workflows sin secretos; primer snapshot firmado y verificado.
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
| 0018 | Custodia de claves y firma | Approved |
