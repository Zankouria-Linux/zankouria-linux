# Backlog técnico

Referencia principal para la ejecución. Cada tarea tiene ID estable, prioridad, dependencias y
criterio de aceptación. El estado refleja la reconciliación posterior al PR #2 (2026-12-15,
`main` en `7091227`).

Estados: `NOT STARTED`, `PARTIAL`, `BLOCKED`, `NEEDS VALIDATION`, `COMPLETED`.
Prioridades: `P0` bloqueante, `P1` crítica, `P2` importante, `P3` mejora, `P4` futura.


## Arquitectura de repositorios objetivo

La separación la ejecuta el agente de coordinación. Este backlog la asume como destino y no
crea remotos ni cambia la arquitectura Git.

| Repositorio | Responsabilidad |
|---|---|
| `zankouria-linux` | Integración del sistema, ISO, instalador, arranque, release, documentación de arquitectura, pruebas de sistema y CI de integración |
| `zankouria-packages` | PKGBUILDs, fuentes de paquetes, repositorio, claves, firmas, snapshots, CI de paquetes y pruebas de empaquetado |
| `zankouria-branding` | Activos originales, tema KDE, wallpapers, SDDM, paquetes de marca y documentación visual |

Contrato: branding publica paquetes firmados en el feed de packages; packages publica un
snapshot firmado con manifiesto; linux fija ese snapshot y construye la ISO. No hay importación
directa de fuentes entre repositorios.

Reparto: 37 tareas en `zankouria-linux`, 47 en `zankouria-packages`, 9 en `zankouria-branding` (ZK-020 se asigna a Linux como orquestación primaria, con colaboración de packages y branding).
Cada tarea declara su repositorio primario.

## Alcance de Zankouria 0.1

0.1 incluye M0-M4: fundación, sistema base instalable, repositorios y claves, ISO BIOS/UEFI,
instalador y escritorio KDE. El instalador de referencia es `archinstall`; Calamares es
experimental. Excluye AI/ML, GPU, gaming y estación de desarrollo completa. Esas capacidades
están en M5-M9 y no se anuncian como disponibles. ZK-114 y ZK-118 no bloquean 0.1.

## Coordinación entre repositorios

- ZK-001 no lo ejecuta este agente. Queda a cargo del agente de separación.
- ZK-006 verifica la separación después de que ocurra.
- ZK-007 define el manifiesto y el feed entre repositorios.
- Un cambio de paquete en packages no se copia a linux: se consume desde el snapshot.
- Un cambio de activo en branding se publica como paquete; linux no copia SVG ni PNG.
- Las tareas de branding no bloquean la base salvo ZK-060/ZK-061 en M4.

## Estado observado de la separación

Estado reconciliado en `main` (`709122771ec2adbfb889e0056e06b7f69470766f`, 2026-12-15):

- `zankouria-linux`: `main` = `origin/main` = `7091227`; working tree limpio. PR #1 fusionado en `e3d0647`; PR #2 fusionado en `7091227`.
- Tres repositorios publicados: `zankouria-linux`, `zankouria-packages` y `zankouria-branding`; `dependencies.lock` fija packages en `de681ebb...` y branding en `c91df2d7...`; clones limpios en `deps/`.
- Remotos: `origin` de Linux con fetch HTTPS y push SSH alias `github-zankouria`; clones de `deps/` por HTTPS. No hay tags de release.
- `branding/` ya no está en Linux. `packages/keyring`, `packages/tools`, `packages/core` y `tests/unit` ya no están trackeados en `HEAD`: `1970fc3` los retiró; Gate 1 confirmó que la transferencia histórica es completa y no se reimporta. Se conserva `de681eb` (shebang en tres PKGBUILDs). Restos ignorados: `.asc` público de desarrollo (excluido del contenido publicado) y `__pycache__`.
- Gates 0-3 aprobados históricamente: Gate 0 verificado; Gate 1 y Gate 2 aprobados; Gate 3 aprobado técnicamente con observaciones documentadas. La aprobación histórica de Gates no equivale al cumplimiento de todos los criterios formales de ZK-006 ni cierra M0.
- ZK-001 `PARTIAL` (Gates/publicación fast-forward verificados; faltan tags de release o excepción formal; transporte: fetch HTTPS + push SSH en Linux, clones HTTPS en deps); ZK-006 `PARTIAL` (faltan informe detallado versionado y evidencia de criterios formales de Gate 2); ZK-007 `PARTIAL`; ZK-020 `PARTIAL` (orquestación primaria en Linux, colaboración packages/branding). La rama histórica `zk-020/devtools-chroot` fue integrada por PR #2; el nombre de rama no completa ZK-020.
- CI remota verde: merge de PR #1 en main (`e3d0647`, evento push) run `49343980322`; push PR #2 `49406146301`; pull_request PR #2 `49406186640`; merge PR #2 en main (`7091227`, evento push) run `49463806331`. Cubre validación/paquetes, no ISO/QEMU/estáticos/hardware.
- Inventarios históricos 42/43/49/50 reconciliados en Gate 1 según el resultado histórico aprobado; el informe detallado con mapeo SHA/ramas/rutas está pendiente de conservar/versionar. `main` en `7091227` alcanza 55 commits. El registro previo a la publicación (`26f2057`, ocho documentos sin commit, remoto HTTPS pendiente) queda como antecedente histórico en `PROJECT_STATUS.md` e `IMPLEMENTATION_STATUS.md`.


---

## A. Fundación

### ZK-001: Publicación Git coordinada

**Estado:** PARTIAL | **Prioridad:** P1 | **Subsistema:** Fundación | **Complejidad:** Baja | **Estimación:** 3-6 h
**Repositorio:** `zankouria-linux`

**Descripción:** Coordinar Gate 0 y la publicación de Gates 2-3 solo tras aprobar Gate 1: autenticación y permisos, comparación de `keyring`/`tools` sin reimportar si la historia ya está transferida, publicación de `zankouria-packages` y `zankouria-branding`, y publicación fast-forward de `zankouria-linux` y tags. Los remotos definitivos usan SSH con alias `github-zankouria`; HTTPS requiere STOP y aprobación. No crear otro repositorio, no sobrescribir `main`, no usar force-push, no borrar automáticamente y no ejecutar Gate 2/3 sin aprobación del informe anterior. Este agente no ejecuta Git.
**Justificación:** Evitar dos agentes modificando la misma infraestructura, duplicar contenido o perder historia.
**Dependencias:** Ninguna.
**Notas de dependencia:** Requiere coordinación externa y aprobación histórica de Gate 1 (no son tareas del backlog). El estado de las observaciones de transporte y tags se documenta abajo.
**Archivos afectados:** Ninguno en este workspace hasta ZK-006.
**Implementación esperada:** Tres repositorios publicados con historial, tags y transporte SSH acordado.
**Testing:** ZK-006 valida el resultado desde un clon limpio.
**Acceptance criteria:** Gate 0-3 reportados con evidencia; Gate 1 congela el tip tras el commit de los ocho documentos; publicación fast-forward verificada contra el SHA remoto; sin refs creadas en dry-run; Gate 3 ejecuta CI remota desde clon limpio.
**Evidencia reconciliada (2026-12-15):** tres repositorios publicados; Linux `main` = `origin/main` = `7091227`; PR #1 (`e3d0647`) y PR #2 (`7091227`) fusionados; `dependencies.lock` fija packages en `de681ebb...` y branding en `c91df2d7...`; clones limpios; CI remota verde (`49343980322`, `49406146301`, `49406186640`, `49463806331`). Transporte observado: Linux usa fetch HTTPS y push SSH con alias `github-zankouria`; los clones de `deps/` usan HTTPS. No hay tags de release en los tres repositorios.
**Pendiente para completar:** crear los tags de release exigidos por la implementación esperada o documentar una excepción formal aprobada por el propietario que los considere actividad de release (ZK-154); no asumir automáticamente que ZK-154 resuelve este criterio. Documentar formalmente si el esquema fetch HTTPS + push SSH se acepta como transporte acordado.
**Riesgos:** Divergencia de historiales; pérdida de commits de la auditoría; tags/transporte no formalizados.

### ZK-006: Verificación posterior a la separación de repositorios

**Estado:** PARTIAL | **Prioridad:** P1 | **Subsistema:** Fundación | **Complejidad:** Media | **Estimación:** 12-20 h
**Repositorio:** `zankouria-linux`

**Descripción:** Dos fases. Gate 1: confirmar `pwd -P` y `git rev-parse --show-toplevel`; registrar HEAD completo, ramas locales/remotas, tags, remotos, `git status --porcelain=v2 --branch` y `git worktree list --porcelain`; reconciliar inventarios históricos por SHA, rutas, ramas y ancestro, sin usar conteos como criterio; incluir los cambios documentales pendientes y no congelar el tip hasta que Garnica1999 apruebe los ocho documentos y se cree el commit; repetir el inventario después sin asumir el SHA. Comparar archivos e historia de `keyring`, `tools`, `core` y `tests/unit`: si la transferencia es completa, Gate 2 documenta no-op y no reimporta; conservar `de681eb` sin sobrescribir PKGBUILDs; si hay divergencia o pérdida potencial de historia: STOP. Verificar alias SSH `github-zankouria`, clave efectiva e identidad global de Garnica1999; confirmar que el ID `19987006` es Garnica1999 y distinguir autor, committer y pusher sin exigir que `.author.login` coincida con la cuenta SSH `Zankouria-Linux`. Verificar SHA de `origin/main` y fast-forward, sin commits remotos ausentes. Si los agentes están en repositorios físicos distintos: STOP. Gate 2/3 requieren aprobación del informe anterior. Gate 3: verificar publicación SSH de Linux, CI remota desde clon limpio y los tres repositorios. Auditar `dependencies.lock`, el `.asc` y artefactos históricos firmados con él, y el identificador anterior.
**Justificación:** La auditoría añadió commits y la separación puede cambiar rutas y commits; no se puede asumir que el estado sigue siendo válido.
**Dependencias:** ZK-001.
**Notas de dependencia:** Requiere coordinación externa (no es tarea del backlog); la dependencia ZK-001 sigue PARTIAL. La aprobación histórica de Gates no exime de cumplir los criterios formales de esta tarea.
**Archivos afectados:** `docs/PROJECT_STATUS.md`, `README.md`, `.github/`, `scripts/`.
**Implementación esperada:** Informe de reconciliación con hashes, ramas, rutas y diferencias.
**Testing:** Clonar cada repositorio y ejecutar `make validate` donde aplique.
**Acceptance criteria:** Gate 1 identifica el workspace canónico, confirma la transferencia completa (`keyring`/`tools`/`core`/`tests/unit`), verifica autoría y SSH y fast-forward, reconcilia los inventarios históricos por SHA completo, ramas y ancestros y congela el tip solo tras el commit; Gate 2 no inicia sin aprobación; Gate 3 valida los tres repositorios y la CI remota desde clon limpio; rama/SHA elegidos por SHA y ancestro; sin reimportar historia ya transferida; `.asc` archivado o excluido según artefactos; sin referencias al identificador anterior.
**Evidencia histórica disponible (2026-12-15):** Gate 1 aprobado históricamente (auditoría de solo lectura; inventarios 42/43/49/50 reconciliados según resultado histórico; workspace canónico, transferencia completa, autoría/SSH/fast-forward); Gate 2 aprobado históricamente (`make check-deps`/`deps`, `make validate`, build en copia aislada, 27 tests, cobertura 96% en `zankourialib`); Gate 3 aprobado técnicamente con observaciones (PR #1 fusionado en `e3d0647`, run `49343980322` SUCCESS, evento push en main). Verificado en el estado actual: `main`=`origin/main`=`7091227`, deps `de681ebb`/`c91df2d7` limpias, transferencia sin reimporte, `.asc` público de desarrollo ignorado/excluido del contenido publicado, 0 referencias tracked al identificador anterior, CI verde en PR #1/#2/main.
**Criterios formales pendientes:** no está versionado el informe detallado de Gates con mapeo completo de SHA/ramas/rutas/ancestros y diferencias; la evidencia resumida de Gate 2 no demuestra publicación SSH de packages/branding, prueba de `dependencies.lock` desde clon limpio, convivencia de firmas `release-branding` dentro de DB firmada por `release-packages`, keyring certificado por raíz ni ausencia de `TrustAll`; Gate 3 mantiene observaciones y no constan tags/validación de artefactos, firmas y manifiesto; `.asc` archivado/excluido requiere conservar el detalle de la auditoría; ZK-001 sigue PARTIAL por tags/transporte; el cierre formal de M0 requiere aprobación del propietario. No se revocan las aprobaciones históricas; se mantiene PARTIAL hasta conservar la evidencia formal o resolver explícitamente la brecha.
**Riesgos:** Pérdida de commits; historiales divergentes; evidencia de Gates no versionada.

### ZK-007: Contrato de artefactos entre repositorios

**Estado:** PARTIAL | **Prioridad:** P1 | **Subsistema:** Fundación | **Complejidad:** Media | **Estimación:** 8-16 h
**Repositorio:** `zankouria-linux`

**Descripción:** `dependencies.lock` fija SHAs de repositorio, pero no es un manifiesto de artefactos. Falta el manifiesto firmado por `release-manifest` con paquetes, versiones, arquitecturas, SHA-256, repositorios fuente, commits de procedencia, firmas, SBOM y hash/signatura de la DB. Debe declarar la cadena de subclaves certificadas por la raíz.
**Justificación:** Sin contrato, linux puede consumir paquetes no probados o versiones distintas de branding.
**Dependencias:** ZK-006.
**Archivos afectados:** `docs/ARCHITECTURE.md`, `docs/REPOSITORY_POLICY.md`, scripts de release.
**Implementación esperada:** Manifiesto publicado por packages y consumido por linux.
**Testing:** Release de prueba con snapshot fijado.
**Acceptance criteria:** La ISO declara snapshot, hash del manifiesto, firma de DB y paquetes de branding verificados contra la raíz; un manifiesto modificado o una DB sin firma abortan el build.
**Riesgos:** Versiones inconsistentes.

### ZK-002: Gobernanza y plantillas comunitarias

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Fundación | **Complejidad:** Media | **Estimación:** 8-16 h
**Repositorio:** `zankouria-linux`

**Descripción:** Crear `GOVERNANCE.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, plantillas de issue y PR.
**Justificación:** El proyecto se declara público pero no tiene reglas de contribución ni canal de seguridad.
**Dependencias:** ZK-006.
**Archivos afectados:** `docs/GOVERNANCE.md`, `docs/CONTRIBUTING.md`, `docs/CODE_OF_CONDUCT.md`, `docs/SECURITY.md`, `.github/ISSUE_TEMPLATE/`, `.github/PULL_REQUEST_TEMPLATE.md` (crear).
**Implementación esperada:** Roles, DCO, proceso de revisión, conducta, reporte privado de vulnerabilidades.
**Testing:** Revisión de enlaces y coherencia con ADR-0015.
**Acceptance criteria:** Un colaborador externo entiende cómo contribuir sin preguntar.
**Riesgos:** Gobernanza copiada sin adaptación; conflicto con la política FOSS.

### ZK-003: Auditoría de licencias de documentación y recursos

**Estado:** PARTIAL | **Prioridad:** P1 | **Subsistema:** Fundación | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-branding`

**Descripción:** Verificar SPDX, autoría, fecha y licencia de cada documento, SVG, PNG, fuente y plantilla; registrar attribution.
**Justificación:** `BRAND_ASSET_LICENSES.md` existe, pero no se auditó el árbol completo ni las fuentes del wordmark.
**Dependencias:** Ninguna.
**Archivos afectados:** `docs/BRAND_ASSET_LICENSES.md`, `branding/LICENSE`, todos los archivos de `docs/` y `branding/`.
**Implementación esperada:** Manifiesto de activos con licencia, autor, fuente y hash.
**Testing:** Script que recorre activos y comprueba que cada uno tiene licencia declarada.
**Acceptance criteria:** Cero activos sin licencia; licencias compatibles con la política FOSS.
**Riesgos:** Uso accidental de una fuente o icono de terceros sin atribución.

### ZK-004: Consistencia documental con el estado real

**Estado:** PARTIAL | **Prioridad:** P1 | **Subsistema:** Fundación | **Complejidad:** Media | **Estimación:** 6-10 h
**Repositorio:** `zankouria-linux`

**Descripción:** Corregir ROADMAP, PROJECT_GOALS, ARCHITECTURE, KDE_THEME y README para que reflejen lo probado, no lo previsto.
**Justificación:** La auditoría detectó afirmaciones de Calamares, AI/GPU y Global Theme que no coinciden con la implementación.
**Dependencias:** ZK-002, ZK-003.
**Archivos afectados:** `README.md`, `docs/ROADMAP.md`, `docs/PROJECT_GOALS.md`, `docs/ARCHITECTURE.md`, `docs/KDE_THEME.md`.
**Implementación esperada:** Cada afirmación con etiqueta Verified, Partial, Pending o Blocked.
**Testing:** Enlaces internos y revisión contra `PROJECT_STATUS.md`.
**Acceptance criteria:** Ningún documento declara implementado algo que no tiene evidencia.
**Evidencia reconciliada (2026-12-15):** actualizados README, PROJECT_STATUS, IMPLEMENTATION_STATUS, MILESTONES, DEPENDENCY_GRAPH, RISK_REGISTER, ROADMAP, PROJECT_GOALS, ARCHITECTURE, IMPLEMENTATION_GUIDE, REPOSITORY_POLICY, KDE_THEME, MIGRATION, VISION y NVIDIA_DRIVER_ARCHITECTURE para el estado post-PR #2 y la exclusión de Calamares de 0.1. Sigue PARTIAL por la revisión final de consistencia de documentos históricos y de arquitectura (por ejemplo AUDIT histórico y decisiones ADR conservadas).
**Riesgos:** Perder detalle técnico al simplificar.

### ZK-005: Lint, formato y política de versiones

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Fundación | **Complejidad:** Media | **Estimación:** 6-12 h
**Repositorio:** `zankouria-linux`

**Descripción:** Añadir `shellcheck`, `ruff` o `flake8`, `yamllint` y convención de commits/tags.
**Justificación:** `validate-packages.sh` omite shellcheck y no hay lint de Python.
**Dependencias:** ZK-006.
**Archivos afectados:** `Makefile`, `.github/workflows/ci.yml`, `scripts/validate-packages.sh`, `pyproject.toml` (crear).
**Implementación esperada:** `make validate` falla con errores de estilo; CI reproduce el mismo comando.
**Testing:** Introducir un error de estilo en una rama temporal y comprobar que falla.
**Acceptance criteria:** Lint integrado y documentado.
**Riesgos:** Reglas ruidosas que bloqueen cambios legítimos.

---

## B. Base
### ZK-010: Validar el sistema instalado y su primer arranque

**Estado:** NOT STARTED | **Prioridad:** P0 | **Subsistema:** Base | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-linux`

**Descripción:** Instalar desde la ISO en disco virtual con `archinstall` (instalador de referencia de 0.1; Calamares queda fuera de alcance) y validar el primer arranque.
**Justificación:** Solo se probó el live. No hay evidencia de que el sistema instalado arranque, tenga red, KDE ni repo.
**Dependencias:** ZK-047, ZK-048.
**Archivos afectados:** `tests/boot/`, `scripts/test-iso.py` (crear flujo de instalación), `docs/IMPLEMENTATION_STATUS.md`.
**Implementación esperada:** Instalación desatendida a `qcow2` y arranque posterior sin intervención.
**Testing:** QEMU con disco virtio, comprobar login, `zankouria doctor`, `pacman -Syu` y apagado.
**Acceptance criteria:** Sistema instalado arranca y pasa las mismas comprobaciones que el live.
**Riesgos:** `archinstall` cambia su esquema JSON; falta de red en el live.

### ZK-011: Ciclo de vida completo de paquetes base

**Estado:** PARTIAL | **Prioridad:** P1 | **Subsistema:** Base | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-packages`

**Descripción:** Probar instalación, actualización, degradación y eliminación de `zankouria-base`, `zankouria-cli` y `zankouria-branding`.
**Justificación:** La integración actual solo cubre base y CLI; no cubre branding ni actualización de versión.
**Dependencias:** ZK-020.
**Archivos afectados:** `tests/integration/run.sh`.
**Implementación esperada:** Matriz de instalación/upgrade/remove con verificación de archivos y `/etc/os-release`.
**Testing:** Contenedor Arch limpio por caso.
**Acceptance criteria:** Todos los casos pasan y no quedan archivos huérfanos.
**Riesgos:** Dependencias de Plasma en el contenedor.

### ZK-012: Defaults de sistema, locale y red

**Estado:** PARTIAL | **Prioridad:** P2 | **Subsistema:** Base | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-packages`

**Descripción:** Definir locale, teclado, zona horaria, hostname, NetworkManager, PipeWire y fuentes por defecto.
**Justificación:** El live usa valores de archiso; no hay perfil instalado reproducible.
**Dependencias:** ZK-011.
**Archivos afectados:** `iso/profile/airootfs/etc/`, `packages/core/zankouria-base/`.
**Implementación esperada:** Configuración común para live e instalado, sin duplicación.
**Testing:** Arranque live e instalado con teclado y red correctos.
**Acceptance criteria:** Configuración idéntica en live e instalado.
**Riesgos:** Diferencias de hardware en red y audio.

### ZK-013: Filesystem, swap y zram

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Base | **Complejidad:** Media | **Estimación:** 8-16 h
**Repositorio:** `zankouria-linux`

**Descripción:** Definir ext4 o Btrfs por defecto, subvolúmenes, swap/zram y política de recuperación.
**Justificación:** El instalador no tiene una política de almacenamiento validada.
**Dependencias:** ZK-010.
**Archivos afectados:** `docs/INSTALLATION.md` (crear), configuración de instalación de referencia `archinstall`/`airootfs`.
**Implementación esperada:** Esquema documentado y probado en QEMU.
**Testing:** Instalación en ext4 y Btrfs mediante el flujo de referencia (`archinstall`); rollback con snapshot.
**Acceptance criteria:** Ambos esquemas arrancan y permiten revertir una actualización.
**Riesgos:** Btrfs y snapshots añaden complejidad de recuperación.

### ZK-014: Usuario, sudo y política de sesión

**Estado:** PARTIAL | **Prioridad:** P1 | **Subsistema:** Base | **Complejidad:** Baja | **Estimación:** 4-8 h
**Repositorio:** `zankouria-linux`

**Descripción:** Validar usuario live sin contraseña, autologin, grupos, sudoers y bloqueo del usuario live en instalado.
**Justificación:** El live crea `zankouria` con contraseña vacía; no se verificó el paso a usuario real.
**Dependencias:** ZK-011.
**Archivos afectados:** `iso/profile/airootfs/root/customize_airootfs.sh.in`, `iso/profile/airootfs/etc/sudoers.d/` (crear).
**Implementación esperada:** Live funcional y usuario instalado con credenciales propias.
**Testing:** QEMU live e instalado.
**Acceptance criteria:** No hay autologin ni password vacío en el sistema instalado.
**Riesgos:** Romper el autologin del live.

### ZK-015: Kernel, initramfs y bootloader

**Estado:** PARTIAL | **Prioridad:** P1 | **Subsistema:** Base | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-linux`

**Descripción:** Fijar `linux` y `linux-lts`, hooks de initramfs, systemd-boot/GRUB y retención de kernel anterior.
**Justificación:** El live usa `mkinitcpio-archiso`; no hay política para el sistema instalado ni doble kernel.
**Dependencias:** ZK-011.
**Archivos afectados:** `iso/profile/`, `packages/core/zankouria-base/`, docs.
**Implementación esperada:** Dos kernels instalados, entradas de arranque y fallback documentado.
**Testing:** Actualización de kernel simulada y arranque del kernel anterior.
**Acceptance criteria:** Un kernel roto no deja el sistema sin arranque.
**Riesgos:** DKMS y NVIDIA posteriores.

---

## C. Empaquetado
### ZK-020: Builds en chroot limpio con devtools

**Estado:** PARTIAL | **Prioridad:** P1 | **Subsistema:** Empaquetado | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-linux`
**Colaboración:** `zankouria-packages` (PKGBUILDs, metadatos y dependencias de paquetes) y `zankouria-branding` (paquetes de marca y su validación en el entorno de construcción).

**Descripción:** Sustituir `makepkg` en host por `makechrootpkg`/`arch-nspawn` con repos fijados, integrando la orquestación en `zankouria-linux` y validando los PKGBUILDs de packages y branding.
**Justificación:** Los paquetes se construyen en el host mediante `scripts/build-packages.sh` de Linux; no es reproducible ni aislado.
**Dependencias:** ZK-006.
**Archivos afectados:** `scripts/build-packages.sh`, `scripts/iso-build-inner.sh`, `Makefile` y CI de `zankouria-linux`; coordinación con PKGBUILDs de `zankouria-packages` y `zankouria-branding`.
**Implementación esperada:** Build limpio y misma salida en dos ejecuciones.
**Testing:** Construir dos veces y comparar checksums.
**Acceptance criteria:** Build funciona sin depender del host.
**Evidencia exploratoria disponible (2026-12-15):** contenedor Arch con `devtools 1.5.3-1`; `mkarchroot` y `makechrootpkg --syncdeps`; construcción de seis paquetes; dos ejecuciones de build; pruebas satisfactorias. Limitaciones registradas: reproducibilidad binaria no demostrada, repositorios Arch rolling sin fijar a snapshots y solución no integrada de forma versionada.
**Pendiente para completar:** integrar el flujo en `scripts/build-packages.sh`, `scripts/iso-build-inner.sh`/`Makefile` y CI de Linux; adaptar/validar PKGBUILDs y dependencias con packages y paquetes de marca con branding; fijar repositorios Arch a snapshots; repetir dos builds limpios y comparar checksums; documentar reproducibilidad (enlaza con ZK-023). No se declara `COMPLETED` por la exploración.
**Riesgos:** `devtools` no instalado; el workspace NTFS requiere `/tmp`; coordinación entre tres repositorios.

### ZK-021: CI de construcción de paquetes

**Estado:** PARTIAL | **Prioridad:** P1 | **Subsistema:** Empaquetado | **Complejidad:** Media | **Estimación:** 6-10 h
**Repositorio:** `zankouria-packages`

**Descripción:** Ejecutar el workflow real, corregir fallos y publicar artefactos.
**Justificación:** El workflow del repo packages existe y ejecuta tests/cobertura/validación en GitHub Actions, pero aún no construye/publica paquetes ni usa el build en chroot limpio de ZK-020.
**Dependencias:** ZK-020.
**Archivos afectados:** `.github/workflows/ci.yml`.
**Implementación esperada:** Workflow verde en `push`.
**Testing:** Ejecución real en el remoto.
**Acceptance criteria:** Build y tests pasan en CI desde un clon limpio.
**Evidencia reconciliada (2026-12-15):** CI de `zankouria-packages` en `de681eb` run `49299813160` SUCCESS (tests/cobertura/validación de PKGBUILDs); CI de `zankouria-branding` en `c91df2d7` run `49299813409` SUCCESS (validación de recursos/PKGBUILDs; no es build de paquetes). Pendiente: construir paquetes en chroot limpio (ZK-020) y publicar artefactos en el workflow de packages.
**Riesgos:** Falta de remoto; límites de GitHub Actions.

### ZK-022: Lint, SBOM y auditoría de licencias por paquete

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Empaquetado | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-packages`

**Descripción:** Integrar `namcap`, `scancode`, `REUSE`, SBOM CycloneDX y bloqueo por licencia Unknown.
**Justificación:** La política FOSS exige auditoría, pero no hay automatización.
**Dependencias:** ZK-020.
**Archivos afectados:** `scripts/validate-packages.sh`, `scripts/sbom.sh` (crear), CI.
**Implementación esperada:** Cada paquete publica SBOM y clasificación de cierre.
**Testing:** Paquete con licencia Unknown debe fallar.
**Acceptance criteria:** No se publica un paquete sin SBOM.
**Riesgos:** Falsos positivos de scanners.

### ZK-023: Builds reproducibles

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Empaquetado | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-packages`

**Descripción:** Verificar `makerepropkg` y fijar fuentes, timestamps y entorno.
**Justificación:** La reproducibilidad está en la visión, sin prueba.
**Dependencias:** ZK-020.
**Archivos afectados:** `scripts/build-packages.sh`, CI.
**Implementación esperada:** Checksum reproducible para `zankouria-base`.
**Testing:** Dos builds en entornos distintos.
**Acceptance criteria:** Al menos un paquete propio es reproducible.
**Riesgos:** Fuentes no fijadas y metadatos variables.

### ZK-024: Promoción y pinning de versiones

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Empaquetado | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-packages`

**Descripción:** Regenerar `depends` exactos desde la API de Arch y promover snapshots.
**Justificación:** Los metapaquetes deberán fijar versiones NVIDIA/Plasma sin edición manual.
**Dependencias:** ZK-021.
**Archivos afectados:** `scripts/`, PKGBUILDs futuros.
**Implementación esperada:** Job que actualiza pines y abre PR.
**Testing:** Simular bump de Arch.
**Acceptance criteria:** Ningún pin escrito a mano en documentación.
**Riesgos:** API de Arch cambia.

### ZK-025: Matriz de pruebas de paquetes

**Estado:** PARTIAL | **Prioridad:** P1 | **Subsistema:** Empaquetado | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-packages`

**Descripción:** Ampliar la integración a branding, wallpapers, tema y conflictos.
**Justificación:** Solo base y CLI tienen prueba de instalación.
**Dependencias:** ZK-011, ZK-020.
**Archivos afectados:** `tests/integration/run.sh`.
**Implementación esperada:** Todos los paquetes instalables en un contenedor limpio.
**Testing:** Contenedor por paquete.
**Acceptance criteria:** Cero conflictos y archivos verificados.
**Riesgos:** Dependencias gráficas pesadas.

---

## D. Repositorios
### ZK-030: Claves de producción y keyring

**Estado:** NOT STARTED | **Prioridad:** P1 | **Subsistema:** Repositorios | **Complejidad:** Alta | **Estimación:** 12-20 h
**Repositorio:** `zankouria-packages`

**Descripción:** Clave raíz OpenPGP offline bajo el mantenedor principal, dos backups cifrados en ubicaciones separadas, generación, huella, subclaves, expiración, recuperación, revocación y rotación documentadas. Subclaves `release-packages`, `release-branding`, `release-manifest` y `release-iso` certificadas por la raíz. Crear `zankouria-keyring` de producción. Ninguna clave privada en Git, Codebase Memory, Graphiti ni runners; la firma de producción se ejecuta fuera de los workflows ordinarios.
**Justificación:** Solo existe una clave dev, importada con `lsign`; no es un ancla de confianza.
**Dependencias:** ZK-020.
**Archivos afectados:** `packages/keyring/zankouria-keyring/`, `repositories/`.
**Implementación esperada:** Clave offline, subclaves, paquete keyring y documentación.
**Testing:** Importar en chroot limpio y verificar paquete y DB.
**Acceptance criteria:** Instalación verifica firmas sin `TrustAll`; keyring confía en `release-packages` y `release-branding` por certificación de la raíz; backup restaurado y revocación probados; workflows sin claves privadas.
**Riesgos:** Pérdida de clave; filtración.

### ZK-031: Hosting y mirrors del repositorio

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Repositorios | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-packages`

**Descripción:** Publicar `[zankouria]` en HTTPS, con mirrors y metadatos.
**Justificación:** El repo solo existe en `file:///opt/zankouria`.
**Dependencias:** ZK-030, ZK-021.
**Archivos afectados:** `iso/profile/pacman.conf`, `docs/REPOSITORY_POLICY.md`.
**Implementación esperada:** URL estable y mirrorlist.
**Testing:** `pacman -Sy` desde una ISO limpia.
**Acceptance criteria:** Instalación y actualización desde red.
**Riesgos:** Coste de ancho de banda; disponibilidad.

### ZK-032: Infraestructura de snapshots

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Repositorios | **Complejidad:** Alta | **Estimación:** 24-40 h
**Repositorio:** `zankouria-packages`

**Descripción:** Medir cierre, almacenar paquetes, deduplicar por SHA-256 y publicar snapshots fechados.
**Justificación:** ADR-0008 sigue pendiente; no hay cifras reales.
**Dependencias:** ZK-031.
**Archivos afectados:** `scripts/snapshot.sh` (crear), `docs/REPOSITORY_POLICY.md`.
**Implementación esperada:** `snapshot-report.json` y retención definida.
**Testing:** Dos snapshots y rollback.
**Acceptance criteria:** Tamaño, retención y rollback medidos.
**Riesgos:** Espacio y licencias de binarios.

### ZK-033: Canales stable/testing y soak

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Repositorios | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-packages`

**Descripción:** Definir promoción testing→stable, soak y gates.
**Justificación:** Sin canal estable no hay promesa de actualizaciones seguras.
**Dependencias:** ZK-032.
**Archivos afectados:** `docs/REPOSITORY_POLICY.md`, scripts repo.
**Implementación esperada:** Repos separados y metadatos de promoción.
**Testing:** Promover un snapshot y revertirlo.
**Acceptance criteria:** Un snapshot fallido no llega a stable.
**Riesgos:** Retrasos de seguridad.

### ZK-034: Verificación de firmas en CI

**Estado:** PARTIAL | **Prioridad:** P1 | **Subsistema:** Repositorios | **Complejidad:** Media | **Estimación:** 6-10 h
**Repositorio:** `zankouria-packages`

**Descripción:** Automatizar la cadena de firma: paquetes, DB y manifiesto; verificar subclaves certificadas por la raíz. Comprobar que un paquete de branding conserva su firma `release-branding` al incorporarse a la DB firmada por `release-packages`, y que el keyring confía en ambas por certificación de la raíz. Probar paquete sin firma, firma inválida, clave desconocida, manifiesto modificado y DB sin firma. Sin `TrustAll`.
**Justificación:** La firma se verificó manualmente; no está en CI.
**Dependencias:** ZK-030, ZK-021.
**Archivos afectados:** `scripts/build-repository.sh`, CI.
**Implementación esperada:** Cualquier fallo de firma rompe el pipeline; la convivencia de firmas se verifica en un chroot limpio.
**Testing:** Los cinco casos negativos, un paquete de branding integrado y un caso positivo.
**Acceptance criteria:** CI falla en los cinco casos; el paquete de branding verifica dentro de la DB; el keyring verifica sin `TrustAll`; pasa con la cadena completa.
**Riesgos:** Claves en CI; usar clave de test.

### ZK-035: Rollback de paquetes, kernel y driver

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Repositorios | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-packages`

**Descripción:** Procedimiento y pruebas para volver a snapshot/kernel/driver anterior.
**Justificación:** La visión exige no dejar la workstation sin arranque.
**Dependencias:** ZK-032, ZK-033, ZK-015.
**Archivos afectados:** docs y scripts de recuperación.
**Implementación esperada:** Rollback local sin red.
**Testing:** Simular kernel y driver roto.
**Acceptance criteria:** Recuperación documentada y probada.
**Riesgos:** Snapshot corrupto.

---

## E. ISO e instalador
### ZK-040: Arreglar el arranque UEFI

**Estado:** COMPLETED (QEMU y T480s físico) | **Prioridad:** P0 | **Subsistema:** ISO | **Complejidad:** Alta | **Estimación:** 16-32 h
**Repositorio:** `zankouria-linux`

**Descripción:** Generar la entrada El Torito UEFI desde la ESP adjunta; en `mkarchiso` 92-1 el orden de `bootmodes` debe ser `bios.syslinux` antes de `uefi.systemd-boot`.
**Justificación:** La ISO debe arrancar en BIOS y UEFI; una distribución pública necesita ambos.
**Dependencias:** ZK-021.
**Archivos afectados:** `iso/profile/profiledef.sh`, `scripts/iso-build-inner.sh`, `tests/static/test_iso_boot_entries.py`, tests boot.
**Implementación esperada:** ISO arranca en OVMF con `-cdrom` y USB emulado.
**Testing:** QEMU OVMF/SeaBIOS y hardware real.
**Acceptance criteria:** Prompt de Zankouria en UEFI y captura de evidencia.
**Evidencia QEMU (2026-12-14):** ISO corregida en `out/iso/zankouria-linux-0.1.0-x86_64.iso`, SHA-256 `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122`, `SOURCE_DATE_EPOCH=1797279028`, UUID `2026-12-14-20-10-28-00`, archiso `92-1`, commit de construcción `e3d06472601ccbe6f137d732809233c63dd74667` (cambios integrados por PR #2 en `7091227`). BIOS normal, BIOS serial-debug (`ttyS0 tty0`), UEFI CD-ROM y UEFI USB emulado alcanzaron el entorno live con SDDM/KWin activos; captura persistente del escritorio KDE en `docs/assets/screenshots/zk040-qemu-kde-desktop.png` (SHA-256 `5784ea14437692f0d92ef4cd600ded14eb10aa386ce762c61ab83ea21e1870f7`). Los logs, comandos y capturas temporales de QEMU fueron eliminados durante la limpieza posterior al merge; no siguen disponibles.
**Evidencia física (2026-12-14):** ThinkPad T480s HW-001, ISO corregida SHA-256 `0c1f2724...`: USB grabada directamente PASS y Ventoy PASS; initramfs cargado, KDE Plasma con tema Zankouria y escritorio principal alcanzado; idioma predeterminado observado inglés (se mantiene). No documentados: versión exacta de Ventoy, modo de firmware y estado de Secure Boot. La validación física aplica exclusivamente al T480s probado; no implica compatibilidad universal.
**Riesgos:** Cambios de archiso; hardware UEFI variado distinto del T480s validado.

### ZK-041: Reproducibilidad de la ISO

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** ISO | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-linux`

**Descripción:** Fijar snapshots, fechas y orden de paquetes; comparar dos builds.
**Justificación:** La ISO actual no demuestra reproducibilidad.
**Dependencias:** ZK-021.
**Archivos afectados:** `scripts/build-iso.sh`, profile.
**Implementación esperada:** Checksum idéntico en dos builds.
**Testing:** Dos builds en contenedores limpios.
**Acceptance criteria:** SHA-256 reproducible.
**Riesgos:** `mksquashfs` y timestamps.

### ZK-042: Firma y metadatos de la ISO

**Estado:** PARTIAL | **Prioridad:** P1 | **Subsistema:** ISO | **Complejidad:** Media | **Estimación:** 6-10 h
**Repositorio:** `zankouria-linux`

**Descripción:** Firmar ISO, publicar checksums, tamaño y procedencia.
**Justificación:** Solo existe `.sha256`; no hay firma ni procedencia.
**Dependencias:** ZK-030.
**Archivos afectados:** `scripts/iso-build-inner.sh`, release docs.
**Implementación esperada:** `.sig`, `.sha256` y metadatos.
**Testing:** Verificar firma desde un clon limpio.
**Acceptance criteria:** Descarga verificable.
**Riesgos:** Clave de release.

### ZK-043: Empaquetar Calamares

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** ISO | **Complejidad:** Alta | **Estimación:** 24-40 h
**Repositorio:** `zankouria-packages`

**Descripción:** PKGBUILD propio de Calamares desde upstream, con dependencias Qt6/KF6. Fuera de la ISO de 0.1.
**Justificación:** No está en los repos de Arch; la ISO 0.1 usa `archinstall` y Calamares sigue experimental.
**Dependencias:** ZK-020, ZK-030, ZK-040, ZK-049.
**Notas de dependencia:** No iniciar hasta que BIOS y UEFI estén verdes y exista repo firmado. Rama experimental fuera de 0.1; no bloquea la ruta archinstall.
**Archivos afectados:** `packages/installer/calamares/` (crear), ISO packages.
**Implementación esperada:** Paquete instalable y firmado.
**Testing:** Instalar en chroot y lanzar en live.
**Acceptance criteria:** Calamares arranca desde la ISO.
**Riesgos:** Complejidad de KF6 y módulos Arch.

### ZK-044: Configuración y branding de Calamares

**Estado:** PARTIAL | **Prioridad:** P2 | **Subsistema:** ISO | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-linux`

**Descripción:** Completar `settings.conf`, branding, módulos, particionado y perfiles.
**Justificación:** Hay configuración inicial, pero no se probó.
**Dependencias:** ZK-043.
**Archivos afectados:** `iso/calamares/`.
**Implementación esperada:** Instalador coherente con la identidad.
**Testing:** Instalación en QEMU.
**Acceptance criteria:** Flujo completo sin bloqueos.
**Riesgos:** Módulos upstream cambian.

### ZK-045: Instalación offline con unpackfs

**Estado:** PARTIAL | **Prioridad:** P2 | **Subsistema:** ISO | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-linux`

**Descripción:** Validar `unpackfs` del squashfs y el arranque del sistema copiado.
**Justificación:** La configuración existe, pero la instalación no se ejecutó.
**Dependencias:** ZK-044.
**Archivos afectados:** `iso/calamares/modules/unpackfs.conf`.
**Implementación esperada:** Instalación sin red y primer arranque.
**Testing:** QEMU sin NIC.
**Acceptance criteria:** Sistema instalado arranca sin red.
**Riesgos:** Tamaño del squashfs y UEFI.

### ZK-046: Perfiles de instalación

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** ISO | **Complejidad:** Media | **Estimación:** 12-20 h
**Repositorio:** `zankouria-packages`

**Descripción:** Perfiles Minimal, AI/ML, Developer, Gaming y Full con metapaquetes.
**Justificación:** La arquitectura los define; no existen.
**Alcance 0.1:** Los perfiles AI/ML, Developer, Gaming y Full no pertenecen al alcance formal de 0.1 (M5-M9) y no bloquean el hito M4/0.1. Cualquier perfil mínimo de 0.1 requeriría una decisión posterior explícita.
**Dependencias:** ZK-047, ZK-048.
**Notas de dependencia:** ZK-045 solo aplica a la variante Calamares experimental fuera de 0.1; no es requisito de la ruta `archinstall`.
**Archivos afectados:** `packages/meta/`, configuración de perfiles del instalador de referencia `archinstall`.
**Implementación esperada:** Un perfil instala solo su stack.
**Testing:** Instalación por perfil en QEMU.
**Acceptance criteria:** Sin duplicación ni dependencias no deseadas.
**Riesgos:** Crecimiento de la ISO.

### ZK-047: Configuración de primer arranque

**Estado:** PARTIAL | **Prioridad:** P1 | **Subsistema:** ISO | **Complejidad:** Media | **Estimación:** 8-16 h
**Repositorio:** `zankouria-linux`

**Descripción:** Usuario, hostname, locale, red, tema y verificación `zankouria doctor`.
**Justificación:** El live aplica tema y usuario; el instalado no tiene flujo validado.
**Dependencias:** ZK-040.
**Notas de dependencia:** Su integración en el sistema instalado se valida en ZK-048/ZK-010. No depende de ZK-045 (Calamares experimental fuera de 0.1).
**Archivos afectados:** `iso/profile/airootfs`, scripts de configuración de primer arranque para la instalación de referencia `archinstall` (Calamares queda fuera de 0.1).
**Implementación esperada:** Primer arranque sin intervención manual.
**Testing:** QEMU instalado.
**Acceptance criteria:** Servicios activos y doctor sin errores.
**Riesgos:** Diferencias live/instalado.

### ZK-048: Prueba automatizada de instalación

**Estado:** NOT STARTED | **Prioridad:** P0 | **Subsistema:** ISO | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-linux`

**Descripción:** Automatizar la instalación de referencia con `archinstall` en QCOW2 con la red realmente desconectada, primer arranque, KDE, SDDM, keyring y repositorio Zankouria. La opción offline del instalador no sustituye la prueba.
**Justificación:** Sin esto no se puede declarar 0.1 instalable. Calamares no es el camino de referencia.
**Dependencias:** ZK-030, ZK-031, ZK-032, ZK-040, ZK-047.
**Notas de dependencia:** No depende de ZK-049: la prueba de instalación usa el arranque base ya validado y el flujo de primer arranque; la matriz ampliada de filesystems se ejecuta después en ZK-049. La cadena M2 ZK-030/ZK-031/ZK-032 es prerrequisito por los criterios de keyring y repositorio de la tarea.
**Archivos afectados:** `tests/boot/`, scripts QEMU.
**Implementación esperada:** Test que instala sin red, arranca y ejecuta doctor.
**Testing:** Ejecución repetible en dos discos limpios.
**Acceptance criteria:** Instalación con NIC desconectada, primer arranque, KDE, SDDM, keyring y repo funcionan; pasa dos veces; Calamares no interviene.
**Riesgos:** QEMU y KVM en CI.

### ZK-049: Matriz de arranque BIOS/UEFI y filesystems

**Estado:** PARTIAL | **Prioridad:** P1 | **Subsistema:** ISO | **Complejidad:** Alta | **Estimación:** 12-20 h
**Repositorio:** `zankouria-linux`

**Descripción:** Probar BIOS, UEFI, ext4 y Btrfs; registrar resultados.
**Justificación:** BIOS, UEFI live en QEMU y el T480s físico tienen evidencia (ZK-040/HW-001); faltan la matriz de instalación con ext4/Btrfs, la validación del sistema instalado y otros equipos. ZK-049 consume el flujo automatizado de ZK-048 y no es prerrequisito de ZK-048. Se asigna a M4 para la matriz del sistema instalado; la validación live BIOS/UEFI de ZK-040 permanece en M3 y así se elimina el ciclo M3↔M4.
**Dependencias:** ZK-040, ZK-048.
**Archivos afectados:** `tests/boot/README.md`, scripts.
**Implementación esperada:** Matriz con Passed/Failed/Blocked.
**Testing:** QEMU OVMF/SeaBIOS.
**Acceptance criteria:** UEFI y BIOS verdes.
**Riesgos:** Firmware y disco.

### ZK-050: Secure Boot en ISO e instalado

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** ISO | **Complejidad:** Muy alta | **Estimación:** 40-80 h
**Repositorio:** `zankouria-linux`

**Descripción:** Estrategia shim/MOK, firma de bootloader y módulos. Fuera de 0.1.
**Justificación:** El usuario masivo no desactiva Secure Boot; se pospone a una versión posterior.
**Dependencias:** ZK-040, ZK-030.
**Archivos afectados:** ISO profile, docs.
**Implementación esperada:** Arranque con Secure Boot o MOK documentado.
**Testing:** OVMF Secure Boot y hardware.
**Acceptance criteria:** Instalación verificada con Secure Boot.
**Riesgos:** Requiere shim firmado o flujo MOK.

---

## F. KDE y branding
### ZK-060: Activar el Global Theme Zankouria

**Estado:** PARTIAL | **Prioridad:** P2 | **Subsistema:** KDE | **Complejidad:** Media | **Estimación:** 8-16 h
**Repositorio:** `zankouria-branding`

**Descripción:** Corregir `org.zankouria.desktop` para que `plasma-apply-lookandfeel` no revierta a Breeze y el selector lo muestre.
**Justificación:** El tema existe, pero el sistema aplica paleta/estilo directamente y Ajustes muestra Breeze.
**Dependencias:** Ninguna.
**Notas de dependencia:** El Global Theme de Plasma no depende de Calamares (ZK-043). Si se reactiva la rama experimental Calamares, su branding (ZK-044) se coordina con esta tarea sin bloquear la ruta 0.1.
**Archivos afectados:** `packages/branding/zankouria-kde-theme/`.
**Implementación esperada:** Tema global seleccionable y aplicado sin pérdida de color.
**Testing:** Aplicar y reiniciar sesión.
**Acceptance criteria:** Ajustes muestra Zankouria Dark; apps oscuras.
**Riesgos:** Formato de look-and-feel de Plasma 6.

### ZK-061: Validar tema SDDM

**Estado:** NEEDS VALIDATION | **Prioridad:** P2 | **Subsistema:** KDE | **Complejidad:** Media | **Estimación:** 4-8 h
**Repositorio:** `zankouria-branding`

**Descripción:** Probar login, autologin y fondo del tema `zankouria`.
**Justificación:** Está configurado, sin captura ni prueba.
**Dependencias:** ZK-060.
**Archivos afectados:** `packages/branding/zankouria-branding/sddm/`.
**Implementación esperada:** Login coherente y funcional.
**Testing:** QEMU y captura.
**Acceptance criteria:** Login usable y branding correcto.
**Riesgos:** Dependencia de Breeze.

### ZK-062: Icono y tema de iconos

**Estado:** PARTIAL | **Prioridad:** P3 | **Subsistema:** KDE | **Complejidad:** Media | **Estimación:** 12-20 h
**Repositorio:** `zankouria-branding`

**Descripción:** Icono de aplicación instalado y evaluación de un set propio.
**Justificación:** El icono existe; las apps usan Breeze.
**Dependencias:** ZK-060.
**Archivos afectados:** `branding/`, `packages/branding/`.
**Implementación esperada:** Iconos coherentes sin fork innecesario.
**Testing:** Capturas de menú y task manager.
**Acceptance criteria:** Icono visible y sin fallbacks.
**Riesgos:** Licencias de iconos.

### ZK-063: Integración GTK

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** KDE | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-branding`

**Descripción:** Configurar `gtk-3.0`/`gtk-4.0` para aplicaciones GTK.
**Justificación:** La identidad oscura debe cubrir apps GTK.
**Dependencias:** ZK-060.
**Archivos afectados:** `/etc/skel/.config/gtk-*` (crear), package.
**Implementación esperada:** Apps GTK oscuras.
**Testing:** Captura de una app GTK.
**Acceptance criteria:** Sin ventanas blancas.
**Riesgos:** Diferencias GTK3/GTK4.

### ZK-064: Decoraciones, panel, splash y bloqueo

**Estado:** PARTIAL | **Prioridad:** P3 | **Subsistema:** KDE | **Complejidad:** Media | **Estimación:** 12-20 h
**Repositorio:** `zankouria-branding`

**Descripción:** Definir panel, decoración, splash y lock screen coherentes.
**Justificación:** El panel es Breeze; no hay splash ni lock propio.
**Dependencias:** ZK-060.
**Archivos afectados:** theme package, skel configs.
**Implementación esperada:** Experiencia de escritorio coherente.
**Testing:** Capturas de cada superficie.
**Acceptance criteria:** Branding consistente.
**Riesgos:** Fragilidad de configs de Plasma.

### ZK-065: Wallpapers en todas las resoluciones

**Estado:** PARTIAL | **Prioridad:** P2 | **Subsistema:** KDE | **Complejidad:** Baja | **Estimación:** 4-8 h
**Repositorio:** `zankouria-branding`

**Descripción:** Verificar metadata y selección 16:9, 16:10 y 21:9 en KDE.
**Justificación:** El paquete incluye imágenes; solo se probó 16:9.
**Dependencias:** ZK-060.
**Archivos afectados:** `packages/branding/zankouria-wallpapers/metadata.json`.
**Implementación esperada:** KDE elige la resolución correcta.
**Testing:** Capturas en tres aspect ratios.
**Acceptance criteria:** Sin deformación.
**Riesgos:** Metadata de wallpaper.

### ZK-066: Validar tema claro

**Estado:** NEEDS VALIDATION | **Prioridad:** P3 | **Subsistema:** KDE | **Complejidad:** Media | **Estimación:** 6-10 h
**Repositorio:** `zankouria-branding`

**Descripción:** Probar `ZankouriaLight` en apps y escritorio.
**Justificación:** Existe el esquema; no se probó.
**Dependencias:** ZK-060.
**Archivos afectados:** `ZankouriaLight.colors`.
**Implementación esperada:** Tema claro legible.
**Testing:** Capturas y contraste.
**Acceptance criteria:** AA en texto.
**Riesgos:** Contraste insuficiente.

### ZK-067: HiDPI, multimonitor y accesibilidad

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** KDE | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-branding`

**Descripción:** Probar escalado, múltiples pantallas, lector de pantalla y navegación por teclado.
**Justificación:** No hay evidencia de accesibilidad real.
**Dependencias:** ZK-060.
**Archivos afectados:** docs, tests manuales.
**Implementación esperada:** Matriz de resultados.
**Testing:** QEMU con escalado y hardware.
**Acceptance criteria:** Sin recortes ni pérdida de foco.
**Riesgos:** Hardware no disponible.

### ZK-068: Branding de instalador y arranque

**Estado:** PARTIAL | **Prioridad:** P2 | **Subsistema:** KDE/Branding | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-linux`

**Descripción:** Integrar logo y paleta en syslinux, systemd-boot, splash y la experiencia de instalación de referencia (`archinstall`); Calamares queda fuera de 0.1.
**Justificación:** Hay assets y etiquetas; los bootloaders ya están integrados y la experiencia de instalación de 0.1 usa `archinstall`. El branding de Calamares solo aplica a la rama experimental fuera de 0.1.
**Dependencias:** ZK-040, ZK-047.
**Notas de dependencia:** ZK-044 solo aplica a la variante experimental de Calamares fuera de 0.1.
**Archivos afectados:** `iso/profile/`; `iso/calamares/branding/` solo si se reactiva la rama experimental.
**Implementación esperada:** Branding coherente en instalación y arranque.
**Testing:** Capturas.
**Acceptance criteria:** Sin texto ni assets provisionales.
**Riesgos:** Formatos de cada bootloader.

---

## G. CLI
### ZK-080: Comando `zankouria env`

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** CLI | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-packages`

**Descripción:** Crear entornos reproducibles con `uv`, plantillas y detección de GPU.
**Justificación:** Es la función diferenciadora documentada; no existe.
**Dependencias:** ZK-011, ZK-101.
**Archivos afectados:** `packages/tools/zankouria-cli/zankourialib/`.
**Implementación esperada:** `env create/list/remove` con lockfile.
**Testing:** Crear entorno y ejecutar una prueba.
**Acceptance criteria:** Entorno reproducible sin tocar Python del sistema.
**Riesgos:** Wheels y red.

### ZK-081: Comando `zankouria gpu detect`

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** CLI | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-packages`

**Descripción:** Detección por PCI ID y recomendación de stack, separada de `gpu info`.
**Justificación:** `gpu info` solo lista sysfs.
**Dependencias:** ZK-110.
**Archivos afectados:** CLI y tests.
**Implementación esperada:** Salida JSON y recomendación.
**Testing:** Fixtures de GPU.
**Acceptance criteria:** Detecta NVIDIA/AMD/Intel sin driver.
**Riesgos:** Base de datos incompleta.

### ZK-082: Estado de repositorio real

**Estado:** PARTIAL | **Prioridad:** P2 | **Subsistema:** CLI | **Complejidad:** Media | **Estimación:** 6-10 h
**Repositorio:** `zankouria-packages`

**Descripción:** Mostrar canal, snapshot, firmas y actualizaciones pendientes.
**Justificación:** `repo status` lee pacman.conf; no hay repo remoto.
**Dependencias:** ZK-031.
**Archivos afectados:** CLI y tests.
**Implementación esperada:** Estado útil en live e instalado.
**Testing:** Mock de repo y repo real.
**Acceptance criteria:** Sin falsos positivos.
**Riesgos:** Formato de pacman.

### ZK-083: Errores, logging y JSON

**Estado:** PARTIAL | **Prioridad:** P3 | **Subsistema:** CLI | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-packages`

**Descripción:** Códigos de salida consistentes, `--json`, logging y mensajes claros.
**Justificación:** La CLI devuelve 0/1/2 pero no tiene formato estructurado.
**Dependencias:** ZK-080.
**Archivos afectados:** CLI.
**Implementación esperada:** Contrato estable.
**Testing:** Casos de error.
**Acceptance criteria:** Documentado y probado.
**Riesgos:** Cambios de interfaz.

### ZK-084: Completions y documentación de CLI

**Estado:** NEEDS VALIDATION | **Prioridad:** P3 | **Subsistema:** CLI | **Complejidad:** Baja | **Estimación:** 4-8 h
**Repositorio:** `zankouria-packages`

**Descripción:** Validar bash/zsh y escribir man page.
**Justificación:** Hay archivos sin prueba.
**Dependencias:** ZK-080.
**Archivos afectados:** `completions/`, `docs/`.
**Implementación esperada:** Completions funcionales y manual.
**Testing:** Shell interactivo.
**Acceptance criteria:** Sin errores de sintaxis.
**Riesgos:** Bajo.

### ZK-085: Pruebas de CLI en sistema instalado

**Estado:** PARTIAL | **Prioridad:** P2 | **Subsistema:** CLI | **Complejidad:** Media | **Estimación:** 6-10 h
**Repositorio:** `zankouria-linux`

**Descripción:** Ejecutar doctor y comandos en el sistema instalado, no solo live.
**Justificación:** Las pruebas actuales corren en host o live.
**Dependencias:** ZK-010.
**Archivos afectados:** tests.
**Implementación esperada:** Suite post-instalación.
**Testing:** QEMU instalado.
**Acceptance criteria:** Todos los comandos funcionan.
**Riesgos:** Entorno sin GPU.

---

## H. Estación de desarrollo
### ZK-090: Metapaquete `zankouria-dev-stack`

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Desarrollo | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-packages`

**Descripción:** Perfil de herramientas de desarrollo.
**Justificación:** La arquitectura lo contempla; no existe.
**Dependencias:** ZK-011.
**Archivos afectados:** `packages/meta/` (crear).
**Implementación esperada:** Instalación por perfil.
**Testing:** Chroot limpio.
**Acceptance criteria:** Toolchain básica disponible.
**Riesgos:** Tamaño y duplicación.

### ZK-091: Toolchain y runtimes

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Desarrollo | **Complejidad:** Media | **Estimación:** 12-20 h
**Repositorio:** `zankouria-packages`

**Descripción:** GCC, Clang, CMake, Ninja, Rust, Go, Java, Node y Python.
**Justificación:** Es una workstation de desarrollo.
**Dependencias:** ZK-090.
**Archivos afectados:** meta y docs.
**Implementación esperada:** Versiones coherentes.
**Testing:** Compilar un proyecto de prueba.
**Acceptance criteria:** Toolchains funcionales.
**Riesgos:** ABI de Python.

### ZK-092: Contenedores y bases de datos

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Desarrollo | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-packages`

**Descripción:** Podman/Buildah, PostgreSQL y Redis compatible.
**Justificación:** Parte del perfil developer.
**Dependencias:** ZK-090.
**Archivos afectados:** meta y docs.
**Implementación esperada:** Servicios opcionales documentados.
**Testing:** Contenedor y conexión a DB.
**Acceptance criteria:** Sin conflictos con el sistema.
**Riesgos:** Permisos y cgroups.

### ZK-093: Pruebas del perfil de desarrollo

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Desarrollo | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-packages`

**Descripción:** Suite que valida toolchain, contenedores y editores.
**Justificación:** Sin prueba no se puede promover el perfil.
**Dependencias:** ZK-091, ZK-092.
**Archivos afectados:** tests.
**Implementación esperada:** Tests por herramienta.
**Testing:** Contenedor y QEMU.
**Acceptance criteria:** Perfil verde.
**Riesgos:** Tiempo de ejecución.

---

## I. AI/ML
### ZK-100: Metapaquete `zankouria-ai-stack` CPU

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** AI/ML | **Complejidad:** Media | **Estimación:** 8-16 h
**Repositorio:** `zankouria-packages`

**Descripción:** Stack CPU con NumPy, SciPy, Pandas, scikit-learn, Jupyter y uv.
**Justificación:** Es la especialización principal; no hay paquetes.
**Dependencias:** ZK-090.
**Archivos afectados:** `packages/meta/`, `packages/ai/` (crear).
**Implementación esperada:** Instalación reproducible en CPU.
**Testing:** Importar y ejecutar un notebook.
**Acceptance criteria:** Stack funciona sin GPU.
**Riesgos:** Tamaño y ABI.

### ZK-101: Plantillas `uv` reproducibles

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** AI/ML | **Complejidad:** Media | **Estimación:** 12-20 h
**Repositorio:** `zankouria-packages`

**Descripción:** Plantillas PyTorch, JAX, TF, LLM y data science con lockfile.
**Justificación:** La política exige venv, no pip global.
**Dependencias:** ZK-100.
**Archivos afectados:** `templates/` (crear), CLI.
**Implementación esperada:** `zankouria env create` usa plantilla.
**Testing:** Crear y reinstalar entorno.
**Acceptance criteria:** Reproducible en otra máquina.
**Riesgos:** Índices de wheels.

### ZK-102: PyTorch CPU

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** AI/ML | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-packages`

**Descripción:** Instalar y validar PyTorch CPU en venv.
**Justificación:** Framework base.
**Dependencias:** ZK-101.
**Archivos afectados:** plantillas, tests.
**Implementación esperada:** Entrenamiento corto e inferencia.
**Testing:** CI CPU.
**Acceptance criteria:** `torch` importa y ejecuta.
**Riesgos:** Wheels y glibc.

### ZK-103: JAX y TensorFlow CPU

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** AI/ML | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-packages`

**Descripción:** Validar JAX y TF CPU con pruebas mínimas.
**Justificación:** Cobertura de frameworks.
**Dependencias:** ZK-101.
**Archivos afectados:** plantillas, tests.
**Implementación esperada:** Dispositivos CPU detectados.
**Testing:** CI.
**Acceptance criteria:** Ejecutan un cálculo.
**Riesgos:** ABI y versiones.

### ZK-104: JupyterLab y Hugging Face

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** AI/ML | **Complejidad:** Media | **Estimación:** 6-10 h
**Repositorio:** `zankouria-packages`

**Descripción:** JupyterLab, transformers, datasets y tokenizers.
**Justificación:** Flujo de trabajo principal.
**Dependencias:** ZK-101.
**Archivos afectados:** plantillas.
**Implementación esperada:** Notebook con modelo pequeño.
**Testing:** CI.
**Acceptance criteria:** Descarga y ejecución controlada.
**Riesgos:** Licencias de modelos.

### ZK-105: llama.cpp y Ollama

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** AI/ML | **Complejidad:** Alta | **Estimación:** 12-24 h
**Repositorio:** `zankouria-packages`

**Descripción:** Evaluar empaquetado y modelos; CPU y Vulkan.
**Justificación:** Inferencia local es parte del stack.
**Dependencias:** ZK-101.
**Archivos afectados:** `packages/ai/` (crear).
**Implementación esperada:** Inferencia reproducible.
**Testing:** Modelo pequeño.
**Acceptance criteria:** Funciona en CPU.
**Riesgos:** Tamaño y licencias de pesos.

### ZK-106: CI de entornos AI y catálogo de licencias

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** AI/ML | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-packages`

**Descripción:** Probar plantillas y registrar licencias de modelos/datasets.
**Justificación:** La política FOSS y el soporte real exigen evidencia.
**Dependencias:** ZK-102, ZK-103.
**Archivos afectados:** CI, docs.
**Implementación esperada:** Matriz por combinación.
**Testing:** Ejecución semanal.
**Acceptance criteria:** Un wheel incompatible bloquea promoción.
**Riesgos:** Ritmo de frameworks.

---

## J. GPU
### ZK-110: Base de datos de detección GPU

**Estado:** PARTIAL | **Prioridad:** P2 | **Subsistema:** GPU | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-packages`

**Descripción:** Generar DB desde PCI IDs y README del driver, con hash y revisión.
**Justificación:** ADR-0009 pendiente; hoy solo se lee sysfs.
**Dependencias:** ZK-011.
**Archivos afectados:** CLI, `data/` (crear).
**Implementación esperada:** DB versionada y fail-closed.
**Testing:** Fixtures.
**Acceptance criteria:** Detecta familia y rama.
**Riesgos:** Formato del README.

### ZK-111: Stack AMD ROCm

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** GPU | **Complejidad:** Muy alta | **Estimación:** 24-40 h
**Repositorio:** `zankouria-packages`

**Descripción:** Meta AMD, ROCm/HIP, detección y pruebas.
**Justificación:** Soporte AMD de primera clase.
**Dependencias:** ZK-110.
**Archivos afectados:** `packages/gpu/` (crear).
**Implementación esperada:** `zankouria gpu setup amd`.
**Testing:** GPU AMD física.
**Acceptance criteria:** PyTorch ROCm ve el dispositivo.
**Riesgos:** gfx targets y kernels.

### ZK-112: Stack Intel oneAPI

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** GPU | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-packages`

**Descripción:** compute-runtime, Level Zero y SYCL.
**Justificación:** Soporte Intel.
**Dependencias:** ZK-110.
**Archivos afectados:** `packages/gpu/`.
**Implementación esperada:** Detección y setup.
**Testing:** GPU Intel física.
**Acceptance criteria:** Nodo Level Zero visible.
**Riesgos:** Sin hardware.

### ZK-113: NVIDIA open driver

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** GPU | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-packages`

**Descripción:** Metapaquete sobre `nvidia-open-dkms` y userspace.
**Justificación:** ADR-0004 aprobada, sin implementación.
**Dependencias:** ZK-110, ZK-030.
**Archivos afectados:** `packages/gpu/`.
**Implementación esperada:** `gpu setup nvidia`.
**Testing:** GPU NVIDIA física.
**Acceptance criteria:** Driver y Vulkan/OpenGL funcionan.
**Riesgos:** Hardware ausente.

### ZK-114: NVIDIA legacy 580

**Estado:** BLOCKED | **Prioridad:** P4 | **Subsistema:** GPU | **Complejidad:** Muy alta | **Estimación:** 40-80 h
**Repositorio:** `zankouria-packages`

**Descripción:** Empaquetar rama 580 con licencia verificada.
**Justificación:** Maxwell/Pascal/Volta.
**Dependencias:** ZK-113, ZK-118.
**Archivos afectados:** `packages/gpu/`.
**Implementación esperada:** Paquetes firmados.
**Testing:** GPU legacy física.
**Acceptance criteria:** Driver funcional y legal.
**Riesgos:** Redistribución y EOL.

### ZK-115: CUDA y frameworks GPU

**Estado:** NOT STARTED | **Prioridad:** P4 | **Subsistema:** GPU | **Complejidad:** Muy alta | **Estimación:** 40-80 h
**Repositorio:** `zankouria-packages`

**Descripción:** Integración CUDA, cuDNN, NCCL y plantillas.
**Justificación:** Compute NVIDIA.
**Dependencias:** ZK-113.
**Archivos afectados:** `packages/gpu/`, plantillas.
**Implementación esperada:** Entornos CUDA reproducibles.
**Testing:** GPU física.
**Acceptance criteria:** Framework ve CUDA.
**Riesgos:** Licencias y matrices.

### ZK-116: DKMS y Secure Boot de módulos

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** GPU | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-packages`

**Descripción:** Compilar contra linux y linux-lts, firmar con MOK y validar.
**Justificación:** ADR-0007.
**Dependencias:** ZK-113, ZK-015.
**Archivos afectados:** hooks y docs.
**Implementación esperada:** Módulo firma y carga.
**Testing:** VM con Secure Boot.
**Acceptance criteria:** Sin fallo de firma.
**Riesgos:** Claves MOK.

### ZK-117: Selección multi-GPU

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** GPU | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-packages`

**Descripción:** Intersección de ramas y flavors para varias GPU.
**Justificación:** ADR-0005.
**Dependencias:** ZK-110.
**Archivos afectados:** CLI.
**Implementación esperada:** Recomendación única válida.
**Testing:** Fixtures mixtas.
**Acceptance criteria:** Bloquea combinaciones inválidas.
**Riesgos:** Datos de producto.

### ZK-118: Revisión legal NVIDIA

**Estado:** BLOCKED | **Prioridad:** P3 | **Subsistema:** GPU | **Complejidad:** Alta | **Estimación:** 16-40 h
**Repositorio:** `zankouria-linux`

**Descripción:** Revisar Driver License y redistribución de 580, CUDA y mirrors.
**Justificación:** Sin dictamen no se publican binarios.
**Dependencias:** ZK-113.
**Archivos afectados:** docs, paquetes.
**Implementación esperada:** Dictamen documentado.
**Testing:** Revisión externa.
**Acceptance criteria:** Decisión legal escrita.
**Riesgos:** Coste y disponibilidad.

---

## K. Gaming
### ZK-130: Metapaquete gaming FOSS

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** Gaming | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-packages`

**Descripción:** Perfil de gaming FOSS.
**Justificación:** Prioridad secundaria definida.
**Dependencias:** ZK-090.
**Archivos afectados:** `packages/gaming/` (crear).
**Implementación esperada:** Instalación por perfil.
**Testing:** Juego FOSS de referencia.
**Acceptance criteria:** Sesión Wayland estable.
**Riesgos:** Drivers.

### ZK-131: Wine, DXVK y VKD3D-Proton

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** Gaming | **Complejidad:** Alta | **Estimación:** 12-20 h
**Repositorio:** `zankouria-packages`

**Descripción:** Stack de compatibilidad.
**Justificación:** Gaming FOSS.
**Dependencias:** ZK-130.
**Archivos afectados:** metas.
**Implementación esperada:** Juego de prueba.
**Testing:** QEMU no certifica GPU.
**Acceptance criteria:** Ejecuta un juego de prueba.
**Riesgos:** Versiones upstream.

### ZK-132: Gamescope, MangoHud y GameMode

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** Gaming | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-packages`

**Descripción:** Herramientas de sesión y rendimiento.
**Justificación:** Experiencia gaming.
**Dependencias:** ZK-130.
**Archivos afectados:** metas.
**Implementación esperada:** Sesión y overlay.
**Testing:** Captura y métricas.
**Acceptance criteria:** Funcionan en Wayland.
**Riesgos:** NVIDIA.

### ZK-133: Launchers FOSS

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** Gaming | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-packages`

**Descripción:** Lutris y Heroic.
**Justificación:** Launchers libres.
**Dependencias:** ZK-130.
**Archivos afectados:** metas.
**Implementación esperada:** Instalación y ejecución.
**Testing:** Lanzar un juego.
**Acceptance criteria:** Sin componentes propietarios.
**Riesgos:** Dependencias.

### ZK-134: Pruebas de gaming y controladores

**Estado:** NOT STARTED | **Prioridad:** P4 | **Subsistema:** Gaming | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-packages`

**Descripción:** Matriz de juegos, mandos, audio y rendimiento.
**Justificación:** Sin pruebas no hay promesa.
**Dependencias:** ZK-131, ZK-132.
**Archivos afectados:** tests.
**Implementación esperada:** Informe reproducible.
**Testing:** Hardware.
**Acceptance criteria:** Juego de referencia a 60 fps.
**Riesgos:** Hardware y drivers.

---

## L. Seguridad
### ZK-140: Escaneo de vulnerabilidades

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Seguridad | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-packages`

**Descripción:** Integrar escaneo de CVEs en paquetes y dependencias.
**Justificación:** Seguridad por diseño.
**Dependencias:** ZK-021.
**Archivos afectados:** CI.
**Implementación esperada:** Informe por release.
**Testing:** CVE conocido.
**Acceptance criteria:** Bloquea críticos sin parche.
**Riesgos:** Falsos positivos.

### ZK-141: Avisos de seguridad y proceso CVE

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Seguridad | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-linux`

**Descripción:** Canal de avisos y plazos de respuesta.
**Justificación:** Distribución pública.
**Dependencias:** ZK-140.
**Archivos afectados:** `docs/SECURITY.md`.
**Implementación esperada:** Política publicada.
**Testing:** Simulación de aviso.
**Acceptance criteria:** Aviso en 72 h.
**Riesgos:** Carga de trabajo.

### ZK-142: Secretos y hardening

**Estado:** PARTIAL | **Prioridad:** P2 | **Subsistema:** Seguridad | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-linux`

**Descripción:** Escaneo de secretos y defaults de seguridad.
**Justificación:** `validate` detecta claves privadas; falta más.
**Dependencias:** ZK-020.
**Archivos afectados:** scripts, CI.
**Implementación esperada:** Sin secretos y sysctl mínimos.
**Testing:** Escaneo.
**Acceptance criteria:** Pipeline falla con secreto.
**Riesgos:** Falsos positivos.

### ZK-143: Backup y rollback probados

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Seguridad | **Complejidad:** Alta | **Estimación:** 12-20 h
**Repositorio:** `zankouria-linux`

**Descripción:** Procedimientos de backup y recuperación.
**Justificación:** Un snapshot no es backup.
**Dependencias:** ZK-035.
**Archivos afectados:** docs.
**Implementación esperada:** Guía y prueba.
**Testing:** Restauración.
**Acceptance criteria:** Recuperación completa.
**Riesgos:** Datos del usuario.

### ZK-144: Respuesta a incidentes y privacidad

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** Seguridad | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-linux`

**Descripción:** Plan de incidentes y política de privacidad.
**Justificación:** Distribución pública.
**Dependencias:** ZK-141.
**Archivos afectados:** docs.
**Implementación esperada:** Documentos publicados.
**Testing:** Revisión.
**Acceptance criteria:** Contacto y plazos.
**Riesgos:** Legal.

### ZK-145: Rotación y revocación de claves

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Seguridad | **Complejidad:** Alta | **Estimación:** 12-20 h
**Repositorio:** `zankouria-packages`

**Descripción:** Procedimiento de rotación, revocación y recuperación.
**Justificación:** Las claves de producción son críticas.
**Dependencias:** ZK-030.
**Archivos afectados:** docs, keyring.
**Implementación esperada:** Simulación de rotación.
**Testing:** Chroot limpio.
**Acceptance criteria:** Clave revocada deja de validar.
**Riesgos:** Pérdida de confianza.

---

## M. CI/CD e infraestructura
### ZK-150: Ejecutar y corregir CI

**Estado:** COMPLETED | **Prioridad:** P1 | **Subsistema:** CI | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-linux`

**Descripción:** Ejecutar workflow en GitHub Actions con runners hospedados en Gate 3, desde un clon limpio del remoto, y corregir fallos. Sin claves privadas de producción. No se exige antes de publicar linux; antes solo se inspecciona la configuración.
**Justificación:** El workflow se ejecutó desde GitHub Actions en el merge de PR #1 en main, PR #2 y `main`, con validación, pruebas unitarias, cobertura, build de paquetes y artefactos en verde; no cubre ISO, QEMU, tests estáticos, hardware ni reproducibilidad.
**Dependencias:** ZK-021.
**Archivos afectados:** `.github/workflows/ci.yml`.
**Implementación esperada:** CI verde.
**Testing:** Push real.
**Acceptance criteria:** Build y tests verdes.
**Evidencia reconciliada (2026-12-15):** runs `49343980322` (merge PR #1 en main `e3d0647`, evento push), `49406146301` (push PR #2), `49406186640` (pull_request PR #2) y `49463806331` (merge PR #2 en main `7091227`, evento push), todos SUCCESS. La CI no sustituye ZK-152, los tests estáticos ISO, QEMU ni las pruebas físicas.
**Riesgos:** La CI no cubre ISO/QEMU/estáticos/firma/reproducibilidad; ver ZK-152.

### ZK-151: Workers y almacenamiento de artefactos

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** CI | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-linux`

**Descripción:** Almacenamiento de artefactos y runners propios solo para pruebas que requieran hardware específico.
**Justificación:** CI pública necesita artefactos; el hardware no cabe en runners hospedados.
**Dependencias:** ZK-150.
**Archivos afectados:** CI, infra.
**Implementación esperada:** Artefactos retenidos.
**Testing:** Descarga.
**Acceptance criteria:** Build reproducible desde artefacto.
**Riesgos:** Coste.

### ZK-152: CI de ISO y arranque

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** CI | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-linux`

**Descripción:** Construir ISO en CI y arrancar en QEMU.
**Justificación:** La ISO solo se probó localmente.
**Dependencias:** ZK-150, ZK-048.
**Archivos afectados:** CI.
**Implementación esperada:** Boot test automático.
**Testing:** Ejecución.
**Acceptance criteria:** ISO y boot verdes.
**Riesgos:** KVM en CI.

### ZK-153: CI de licencias

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** CI | **Complejidad:** Media | **Estimación:** 8-12 h
**Repositorio:** `zankouria-packages`

**Descripción:** Bloquear paquetes con licencia Unknown.
**Justificación:** Política FOSS.
**Dependencias:** ZK-022, ZK-150.
**Archivos afectados:** CI.
**Implementación esperada:** Gate de licencias.
**Testing:** Paquete inválido.
**Acceptance criteria:** No publica.
**Riesgos:** Scanners.

### ZK-154: Automatización de release

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** CI | **Complejidad:** Alta | **Estimación:** 16-24 h
**Repositorio:** `zankouria-linux`

**Descripción:** Tags, artefactos, firmas y notas.
**Justificación:** Publicación mantenible.
**Dependencias:** ZK-033, ZK-042.
**Archivos afectados:** CI, docs.
**Implementación esperada:** Release con un comando.
**Testing:** Release de prueba.
**Acceptance criteria:** Artefactos y firmas correctos.
**Riesgos:** Claves.

### ZK-155: Runners de hardware

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** CI | **Complejidad:** Muy alta | **Estimación:** 40-80 h
**Repositorio:** `zankouria-linux`

**Descripción:** Laboratorio o programa comunitario para GPU.
**Justificación:** QEMU no certifica GPU.
**Dependencias:** ZK-151.
**Archivos afectados:** infra, docs.
**Implementación esperada:** Informes revisados.
**Testing:** Hardware.
**Acceptance criteria:** Primer dispositivo certificado.
**Riesgos:** Coste y disponibilidad.

---

## N. Comunidad
### ZK-160: Sitio web y documentación pública

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** Comunidad | **Complejidad:** Media | **Estimación:** 16-24 h
**Repositorio:** `zankouria-linux`

**Descripción:** Publicar documentación y descargas.
**Justificación:** Distribución pública.
**Dependencias:** ZK-004.
**Archivos afectados:** sitio (crear).
**Implementación esperada:** Documentación navegable.
**Testing:** Enlaces.
**Acceptance criteria:** Sin enlaces rotos.
**Riesgos:** Hosting.

### ZK-161: Canales de soporte

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** Comunidad | **Complejidad:** Baja | **Estimación:** 4-8 h
**Repositorio:** `zankouria-linux`

**Descripción:** Foro, chat o tracker.
**Justificación:** Sin soporte no hay comunidad.
**Dependencias:** ZK-002.
**Archivos afectados:** docs.
**Implementación esperada:** Canales definidos.
**Testing:** Prueba de publicación.
**Acceptance criteria:** Un usuario puede reportar.
**Riesgos:** Moderación.

### ZK-162: Verificación de marca y nombre

**Estado:** NOT STARTED | **Prioridad:** P2 | **Subsistema:** Comunidad | **Complejidad:** Alta | **Estimación:** 8-40 h
**Repositorio:** `zankouria-linux`

**Descripción:** Búsqueda de conflictos y asesoría legal.
**Justificación:** No se afirma disponibilidad legal.
**Dependencias:** Ninguna.
**Archivos afectados:** `TRADEMARK_POLICY.md` (crear).
**Implementación esperada:** Dictamen o lista de riesgos.
**Testing:** Revisión externa.
**Acceptance criteria:** Decisión documentada.
**Riesgos:** Coste y conflicto.

### ZK-163: Notas de release y changelog

**Estado:** NOT STARTED | **Prioridad:** P3 | **Subsistema:** Comunidad | **Complejidad:** Baja | **Estimación:** 4-8 h
**Repositorio:** `zankouria-linux`

**Descripción:** Changelog y notas por versión.
**Justificación:** Comunicación de cambios.
**Dependencias:** ZK-154.
**Archivos afectados:** `CHANGELOG.md` (crear).
**Implementación esperada:** Notas generadas.
**Testing:** Revisión.
**Acceptance criteria:** Cada release tiene notas.
**Riesgos:** Bajo.

### ZK-164: Sucesión y continuidad

**Estado:** NOT STARTED | **Prioridad:** P4 | **Subsistema:** Comunidad | **Complejidad:** Media | **Estimación:** 8-16 h
**Repositorio:** `zankouria-linux`

**Descripción:** Plan de sucesión y accesos.
**Justificación:** El proyecto no debe depender de una persona.
**Dependencias:** ZK-002.
**Archivos afectados:** `docs/GOVERNANCE.md`.
**Implementación esperada:** Roles y accesos documentados.
**Testing:** Revisión.
**Acceptance criteria:** Dos mantenedores pueden operar.
**Riesgos:** Disponibilidad de personas.