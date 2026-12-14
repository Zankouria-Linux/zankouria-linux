# Estado del proyecto

Última auditoría: 2026-12-14. Rama observada: `main`, HEAD `26f2057`. La separación externa añadió commits; no se reconcilia con Git.
Fuentes: workspace, Git, pruebas ejecutadas, ISO construida, capturas y grafo de código.

## Resumen ejecutivo

Zankouria Linux existe como alfa interno arrancable en BIOS, con identidad propia,
seis paquetes firmados con clave de desarrollo, repositorio local, CLI funcional, KDE Plasma
con tema oscuro verificado y documentación fundacional. No es una distribución instalable
validada: UEFI está bloqueado, el instalador Calamares no está empaquetado, la instalación a
disco no se probó y no hay stack AI/ML, GPU ni gaming implementado.

| Indicador | Valor |
|---|---|
| Commits | 49 alcanzables desde `main`; inventarios 42/43 sin reconciliar |
| Archivos versionados | 149 |
| Paquetes propios | 6 |
| ADRs | 18: 13 Approved, 5 Pending |
| Referencias al identificador anterior | 0 en contenido y nombres tracked |
| Pruebas unitarias | 27, pasan |
| Prueba de integración | Instalar, ejecutar, eliminar, reinstalar: pasa |
| ISO | `zankouria-linux-0.1.0-x86_64.iso` |
| SHA-256 | `8e3f80f6df6e8a5483ff8e64377aabe9d3de79f3a5138e78556ecde75f11085a` |
| BIOS QEMU | 7/7 Passed |
| UEFI QEMU | Blocked |
| Instalación a disco | Not Tested |
| CI remota | Workflow configurado, nunca ejecutado |
| Separación de repositorios | Parcial; Gates 0-3 pendientes |

## Evidencia ejecutada

- `python3 -m unittest discover -s tests/unit` (en `zankouria-packages`): 27 pruebas, exit 0.
- `tests/integration/run.sh`: instalación, ejecución, eliminación y reinstalación, exit 0.
- `scripts/test-iso.sh`: 7/7 Passed en QEMU BIOS con KVM.
- Capturas reales en `docs/screenshots/`: escritorio, Dolphin, Konsole, Ajustes y notificación.
- Búsqueda del identificador provisional en archivos versionados: 0 resultados.
- `out/repo/x86_64/zankouria.db.tar.zst` con firmas de paquetes y base de datos.
- La ISO final no tiene firma criptográfica propia; solo checksum.


## Arquitectura objetivo de repositorios

El propietario encargó a otro agente separar y publicar tres repositorios. La separación externa
ya creó los tres repositorios y `zankouria-linux` tiene `main` y `origin`; Gates 0-3 verifican
el resultado. Este agente no ejecuta Git ni modifica el historial.

| Repositorio | Responsabilidad | Estado observado |
|---|---|---|
| `zankouria-linux` | ISO, instalador, arranque, release, docs de arquitectura, pruebas de sistema, CI de integración | Repo actual, remoto `origin`, rama `main` |
| `zankouria-packages` | PKGBUILDs, fuentes, claves, repo, snapshots, SBOM, CI de paquetes | Externo; pin `de681ebb...` en `dependencies.lock`; clon en `deps/` |
| `zankouria-branding` | Activos, tema KDE, wallpapers, SDDM, paquetes de marca, docs visuales | Externo; pin `c91df2d7...`; clon en `deps/` |

Contrato: branding publica paquetes de marca en el feed de packages; packages publica un
snapshot firmado con manifiesto; linux fija el snapshot y construye la ISO. `dependencies.lock`
fija SHAs de repositorio, no checksums ni firmas de artefactos; esa distinción es parte de
ZK-007.

Inventarios reportados: 42 commits en el agente de repositorios, 43 en el agente principal y
49 observados en la lectura actual. La diferencia no se reconcilia con operaciones Git.
Gates 1 y 3 verifican HEAD, ramas, tags, historial, árbol de trabajo, remotos y publicación; el
estado no se considera válido hasta el cierre de M0.


## Cobertura real de las pruebas

### BIOS 7/7

La prueba `tests/boot/README.md` y `scripts/test-iso.py` verifican exactamente:

1. Arranque live por consola serie.
2. `zankouria --version`.
3. `zankouria doctor` imprime estado.
4. `sddm` está activo.
5. `kwin_wayland` está presente.
6. `zankouria-base` está instalado por pacman.
7. El repositorio Zankouria resuelve.

No cubren: instalación a disco, primer arranque instalado, UEFI, audio, red externa, rendimiento,
GPU, Secure Boot ni Calamares. Las capturas de KDE se obtuvieron aparte, con `spectacle`, y no
forman parte del script de arranque.

### 27 pruebas unitarias

| Clase | Casos | Qué cubre |
|---|---|---|
| TestUtil | 6 | Lectura, os-release, ejecución, timeout, tamaños |
| TestSystem | 6 | CPU, memoria, sesión, pacman, GPUs, collect |
| TestRepo | 2 | parseo de pacman.conf y resumen de repo |
| TestDoctor | 5 | firmware, estados, formato, reporte |
| TestGPU | 2 | resumen con y sin NVIDIA |
| TestCLI | 6 | comandos, parser y despacho |

No cubren scripts de build, PKGBUILDs, ISO, Plasma, red, instalación ni porcentaje de cobertura.
`make test-coverage` existe y CI lo ejecuta, pero `coverage` no está instalado localmente y no
se midió el porcentaje. El test de integración es aparte y cubre instalar, ejecutar, eliminar y
reinstalar base y CLI.

### Identidad

Comprobación ampliada sobre el árbol rastreado:

```bash
git grep -anIi '<identificador-anterior>'       # 0 resultados, incluye binarios
git ls-files | grep -i '<identificador-anterior>' # 0 resultados
find out -iname '*<identificador-anterior>*'    # 0 resultados
```

El historial de Git conserva commits anteriores; el árbol actual no contiene el identificador.
La comprobación debe repetirse en los tres repositorios tras la separación.


## Estado de CI

| Nivel | Estado |
|---|---|
| Workflow configurado | `.github/workflows/ci.yml` |
| Pruebas locales ejecutadas | `make validate`, 27 unitarias, integración, BIOS 7/7, capturas |
| Ejecución remota | Nunca ejecutada; Gate 3 |
| CI validada | No; requiere Gate 3 desde clon limpio |
| Bloqueo | Gates 2-3 y ejecución remota |

Tener el YAML no es CI validada. Tampoco lo es ejecutar pruebas locales.


## Identidad del workspace canónico

Verificación de solo lectura ejecutada el 2026-12-14:

| Comprobación | Resultado |
|---|---|
| `pwd -P` | `/mnt/PERSONAL/DOCUMENTOS/Linux/Zankouria Linux` |
| `git rev-parse --show-toplevel` | mismo path; un solo árbol Git |
| HEAD completo | `26f2057228d20a133c823343523d0789abebd7ee` |
| Rama actual | `main`, upstream `origin/main`, ahead/behind `0/0` |
| Ramas locales | `main`; dos ramas heredadas: `02dd461` (nombre con identificador anterior, no publicar) y `feature/zankouria-rebrand` (`601d2a3`) |
| Ramas remotas | solo `origin/main` en `26f2057` |
| Tags | ninguno |
| Worktrees | uno: el path canónico |
| Commits alcanzables | 49 |
| Working tree | ocho documentos modificados, sin staged ni untracked |
| Remoto | `https://github.com/Zankouria-Linux/zankouria-linux.git` |

Los ocho documentos pendientes están exactamente en este árbol. Esto confirma que el workspace
inspeccionado es el canónico. Los clones `deps/zankouria-packages` (`de681ebb`, detached, 8
commits) y `deps/zankouria-branding` (`c91df2d7`, detached, 9 commits) son dependencias
publicadas, no el workspace del agente principal.

### Congelación del tip

El SHA `26f2057228d20a133c823343523d0789abebd7ee` no contiene los ocho documentos modificados.
Gate 1 no congela el tip definitivo hasta que Garnica1999 revise y apruebe los cambios y se cree
el commit. Después se repite el inventario completo; no se asume que el SHA actual sea el
definitivo. El working tree permanece sin commit.

## Comparación de `keyring` y `tools`

Comparación de solo lectura entre el monorepo y `deps/zankouria-packages`:

- En `HEAD` del monorepo, `git ls-files packages/keyring packages/tools` está vacío: el commit
  `1970fc3` retiró ambas rutas al separar los repositorios.
- Restos locales: el `.asc` residual ignorado en `keyring` y `__pycache__` ignorados en `tools`.
  No hay archivos fuente trackeados en el monorepo.
- `deps/zankouria-packages` trackea 12 archivos: un `PKGBUILD` de keyring y once archivos de
  tools; su working tree está limpio.
- Los árboles Git coinciden entre commits equivalentes:

| Monorepo | Packages | Árbol keyring | Árbol tools |
|---|---|---|---|
| `aa06a80` | `341219f` | `c07a2d1` | `ed8f4fb` |
| `b4d1115` | `5796647` | `34a7013` | `12c8d33` |
| `1cd1fe5` | `a43403c` | `34a7013` | `d886c1f` |

- `de681eb` en packages añade el shebang de bash a `packages/core/zankouria-base/PKGBUILD`,
  `packages/keyring/zankouria-keyring/PKGBUILD` y `packages/tools/zankouria-cli/PKGBUILD`
  (+1 línea cada uno); no existe en el monorepo. Ese cambio debe conservarse y no sobrescribirse.

Transferencia de `packages/core` y `tests/unit`:

| Monorepo | Packages | Árbol `packages/core` | Árbol `tests/unit` |
|---|---|---|---|
| `85719bf` / `aa06a80` | `9f81171` / `341219f` | `6e9f8c1` | `95bafbd` |
| `b4d1115` | `5796647` | `d6e9a08` | `f54c8dc` |
| `1cd1fe5` | `a43403c` | `789e8c9` | `48021b4` |

- `deps/zankouria-packages` contiene cinco archivos trackeados en esas rutas: cuatro de
  `packages/core/zankouria-base` y `tests/unit/test_cli.py`.
- En el monorepo, `HEAD` no trackea ninguna de esas rutas; en disco solo queda
  `tests/unit/__pycache__` ignorado.
- `de681eb` deja `packages/core` en `0844c66` y mantiene `tests/unit` en `48021b4`.
- Conclusión: la transferencia es completa (`keyring`, `tools`, `core` y `tests/unit`) y la
  historia ya fue transferida anteriormente. Gate 2 no ejecuta `git-filter-repo` ni reimporta
  contenido; documenta el no-op. Si aparece cualquier divergencia o pérdida potencial de
  historia: STOP y no se modifica el monorepo ni el repo público.
- El `.asc` residual no está en packages; sigue sujeto a la auditoría de Gate 1 y no se publica.

## Transporte SSH y remoto principal

- Remoto actual de linux: HTTPS `https://github.com/Zankouria-Linux/zankouria-linux.git`. No
  coincide con el transporte acordado; Gate 1 lo registra y Gate 2 debe cambiarlo al alias SSH
  antes de publicar. No existe razón técnica para HTTPS; si se propusiera, STOP y aprobación
  previa.
- Alias `github-zankouria` en `~/.ssh/config`: `HostName github.com`, `User git`,
  `IdentityFile ~/.ssh/id_ed25519_zankouria`, `IdentitiesOnly yes`.
- Clave pública ED25519: fingerprint `SHA256:/ZQHJmZz6yzVHOq+U5LW2M74KN8f84/uKzAzs3WWttI`,
  etiqueta `zankouria-linux`. `ssh -T` autenticó como `Zankouria-Linux`.
- `git ls-remote` por SSH con el alias accedió a los tres repositorios: linux `26f2057`,
  packages `de681ebb`, branding `c91df2d7`.
- Identidad global: `Carlos A. Garnica <cgarnica1999@gmail.com>`. Identidad local del repo:
  `Carlos A. Garnica <19987006+Garnica1999@users.noreply.github.com>`. No se modifica ninguna.

### Autoría, commit y push

- GitHub API: `login=Garnica1999`, `id=19987006`, nombre `Carlos Andres Garnica Salazar`.
- El correo local `19987006+Garnica1999@users.noreply.github.com` corresponde al ID
  `19987006` de Garnica1999.
- Se distinguen tres roles: autor, committer y pusher. Los cambios de Garnica1999 pueden quedar
  atribuidos a Garnica1999; el push por SSH se autentica como la cuenta de publicación
  `Zankouria-Linux`. No se exige que `.author.login` coincida con la cuenta SSH de publicación.
- Gate 1 registra autor, committer y pusher por separado.
- `origin/main` remoto = `26f2057228d20a133c823343523d0789abebd7ee` = `main` local. No hay
  commits remotos ausentes ni commits locales publicados (solo cambios sin commit). Antes de
  publicar, Gate 1 debe repetir `ls-remote` tras el commit y confirmar que el tip propuesto es
  fast-forward; STOP ante divergencia. No se crea otro repositorio, no se sobrescribe `main` y
  no se usa force-push.

Gate 0 observó dos cuentas autenticadas en GitHub: `Garnica1999` activa con scopes `repo` y
`workflow`, y `Zankouria-Linux` con `admin:public_key`, `repo` y `workflow`. El push dry-run
confirmó permiso en los tres remotos y no creó ramas ni tags.

## Discrepancias observadas para Gate 1

1. `zankouria-linux` tiene remoto `origin` en HTTPS; la arquitectura exige SSH con alias `github-zankouria`.
2. Los ocho documentos modificados aún no están en el SHA `26f2057`; el commit debe crearse tras la aprobación de Garnica1999.
3. `packages/keyring` y `packages/tools` ya no están trackeados en `HEAD`; los árboles confirman que la historia se transfirió. Solo quedan restos ignorados.
4. El `.asc` residual es una clave pública de desarrollo, huella `967386063EEDA65EE59FE65C3DC1B8292B68E75F`, ignorada por Git. No es material privado ni ancla de confianza. Gate 1 busca artefactos históricos firmados con ella: si existen, se archiva como NO CONFIABLE y se excluye de producción; si no, se conserva huella/procedencia y se excluye del contenido publicado.
5. El workflow de CI fue actualizado para descargar dependencias fijadas; no hay evidencia de ejecución remota. Se exige en Gate 3.
6. Los inventarios 42/43/49 siguen pendientes de reconciliación en Gate 1: deben relacionarse SHA completos, ramas y ancestros. Identificar el workspace canónico no cierra esta condición; los conteos no son criterio.
7. `origin/main` coincide con `main` en `26f2057`; las ramas heredadas locales no están publicadas y no son candidatas sin reconciliación de ancestro.
8. La identidad global es `cgarnica1999@gmail.com`; el repo tiene override local con correo noreply de GitHub. Gate 1 lo registra sin cambiarlo.

## Componentes

| Componente | Estado | Evidencia |
|---|---|---|
| Estructura del proyecto | COMPLETED | Makefile, paquetes, scripts, docs, tests |
| Rebranding textual | COMPLETED | 0 referencias al identificador anterior |
| Identidad visual | COMPLETED | SVG, 36 PNG, paleta y capturas |
| `zankouria-base` | COMPLETED | Paquete construido e instalado en live; fuente en packages externo |
| `zankouria-cli` | COMPLETED | 5 comandos; 27 pruebas |
| `zankouria-branding` | COMPLETED | Iconos, SDDM y logos; fuente en branding externo |
| `zankouria-wallpapers` | COMPLETED | 9 imágenes y metadata |
| `zankouria-kde-theme` | PARTIAL | Tema oscuro verificado; Global Theme no se aplica |
| `zankouria-keyring` | PARTIAL | Solo clave de desarrollo |
| Repositorio local | PARTIAL | Firma dev; sin hosting ni mirrors |
| ISO BIOS | COMPLETED | 7/7 Passed |
| ISO UEFI | BLOCKED | OVMF no carga la ESP híbrida; validación VM no certifica hardware |
| Instalador | PARTIAL | `archinstall` incluido; sin prueba de instalación |
| Calamares | NOT STARTED | Configuración existe; fuera de 0.1, experimental |
| Primer arranque instalado | NOT STARTED | Sin prueba |
| Sistema base instalado | NEEDS VALIDATION | Solo live |
| Seguridad de producción | NOT STARTED | Sin claves, SBOM, Secure Boot ni escaneo |
| Snapshots | NOT STARTED | ADR-0008 pendiente |
| AI/ML | NOT STARTED | Sin paquetes ni perfiles |
| GPU AMD/Intel | NOT STARTED | Solo documentación |
| NVIDIA | NOT STARTED | Solo documentación y detección informativa |
| Gaming | NOT STARTED | Sin paquetes |
| Gobernanza | NOT STARTED | Sin CONTRIBUTING, GOVERNANCE ni CoC |
| Separación de repositorios | PARTIAL | Evidencia externa; Gate 0 verificado; Gates 1-3 pendientes |
| CI/CD | NEEDS VALIDATION | Workflow existe; no se ejecutó |
| Reproducibilidad | NOT STARTED | Sin `makerepropkg` ni artefacto reproducible |
| Documentación fundacional | COMPLETED | 26 documentos en `docs/` |

## ADRs

| ADR | Decisión | Estado | Implementación |
|---|---|---|---|
| 0001 | Base Arch | Approved | Base funcional |
| 0002 | Repositorios por función | Approved | Parcial: solo repo local |
| 0003 | Clasificación por cierre | Approved | No automatizada |
| 0004 | Integración NVIDIA | Approved | No implementada |
| 0005 | Stack único por máquina | Approved | No implementada |
| 0006 | CUDA y Python | Approved | No implementada |
| 0007 | DKMS y doble kernel | Approved | No implementada |
| 0008 | Snapshots y canales | Pending | No medido |
| 0009 | Detección GPU | Pending | Detección básica por sysfs |
| 0010 | Divulgación y consentimiento | Pending | No implementado |
| 0011 | Frameworks AI/ML | Approved | No implementado |
| 0012 | Certificación de hardware | Approved | No implementado |
| 0013 | Recuperación | Pending | No implementado |
| 0014 | Ciclo de vida legacy | Pending | No implementado |
| 0015 | Identidad Zankouria | Approved | Completado |
| 0016 | Separación de repositorios | Approved | Externa; Gates 0-3 |
| 0017 | Alcance de 0.1 | Approved | Definido en MILESTONES |
| 0018 | Custodia de claves y firma | Approved | Pendiente de ceremonia |

## Inconsistencias entre documentación e implementación

1. `ROADMAP.md` sitúa Calamares en 0.1. No está empaquetado ni probado.
2. `ARCHITECTURE.md` describe componentes AI/GPU como parte del sistema. No existen paquetes.
3. `PROJECT_GOALS.md` mantiene estados de objetivos anteriores a la ISO final.
4. `README.md` presenta el proyecto como documentación completada, pero la gobernanza no existe.
5. `KDE_THEME.md` describe el Global Theme como disponible. El selector sigue mostrando Breeze.
6. `IMPLEMENTATION_STATUS.md` anterior no incluía el estado UEFI/instalador con esta precisión.
7. El monorepo actual no coincide con la arquitectura objetivo de tres repositorios.

El código y las pruebas ejecutadas son la evidencia usada para este estado, no las afirmaciones
de los documentos.

## Progreso por subsistema

El porcentaje es una estimación de alcance implementado y probado, no una media de líneas.

| Subsistema | Progreso | Cálculo |
|---|---|---|
| Fundación y rebranding | 75% | Estructura, docs y assets completos; falta gobernanza, remoto y lint |
| Base | 50% | Live funcional; sistema instalado sin validar |
| Empaquetado | 45% | 6 paquetes; sin chroot limpio, SBOM ni reproducibilidad |
| Repositorios | 30% | Repo local firmado; sin hosting, mirrors ni snapshots |
| ISO e instalador | 45% | BIOS 7/7; UEFI bloqueado; sin instalación probada |
| KDE y branding | 70% | Tema oscuro verificado; SDDM, iconos y Global Theme pendientes |
| CLI | 55% | 5 comandos y tests; falta `env`, `gpu detect` y repo real |
| Desarrollo | 0% | Sin perfil ni toolchain |
| AI/ML | 0% | Sin paquetes ni plantillas |
| GPU | 5% | Detección informativa; sin runtimes |
| Gaming | 0% | Sin paquetes |
| Seguridad | 20% | Firma dev; sin claves de producción, SBOM ni Secure Boot |
| CI/CD | 15% | Workflow escrito; nunca ejecutado |
| Comunidad | 10% | Documentación técnica; sin gobernanza pública |
| **Global ponderado** | **30%** | Media ponderada por milestones M0-M11 |


## Criterios de Zankouria 0.1

0.1 incluye M0-M4 y excluye AI/ML, GPU y gaming. Los criterios verificables están en
[MILESTONES.md](MILESTONES.md): BIOS/UEFI, instalación automatizada, primer arranque, keyring y
repo firmados, reproducibilidad, pruebas, CI y recuperación documentada. Mientras UEFI o la
instalación no estén verdes, 0.1 no se publica como soportada.


## Estimaciones

- 1129-1918 h: las 93 tareas de toda la hoja de ruta, no M0-M4.
- 373-614 h: trabajo directo de 0.1 con `archinstall`, sin Calamares.
- 208-404 h: contingencia propia de 0.1 (integración/QEMU, hardware/UEFI, revisión y claves).
- 581-1018 h: envolvente de 0.1 (trabajo directo + contingencia propia).
- 56-88 h: Calamares experimental, presupuesto separado y fuera de 0.1.
- 429-702 h: trabajo directo de M0-M4 incluyendo Calamares.
- 637-1106 h: envolvente M0-M4 con Calamares (581-1018 + 56-88).
- 264-492 h no es contingencia de 0.1: es la diferencia entre el envelope con Calamares y el
  trabajo directo de 0.1, e incluye las 56-88 h de Calamares.
- La cifra anterior de 369-610 h era intermedia y no modelaba la exclusión de Calamares; no se usa como base.

## Clasificación de bloqueos

| Bloqueo | 0.1 | Futuro |
|---|---|---|
| Gates 0-3 y separación de repositorios | Sí | No |
| UEFI ZK-040 | Sí | No |
| Instalación ZK-048/ZK-010 | Sí | No |
| Claves y repo ZK-030/ZK-031 | Sí | No |
| Snapshot ZK-032 | Sí | No |
| CI remota ZK-150 | Sí para publicar | No |
| Calamares ZK-043 | No si archinstall pasa | Sí |
| NVIDIA 580 ZK-114 | No | Sí |
| Legal NVIDIA ZK-118 | No | Sí |
| GPU, AI/ML, gaming | No | Sí |
| Secure Boot ZK-050 | No | Sí |

## Instalador de referencia

0.1 usa `archinstall` como camino de referencia. Debe completar instalación offline en QCOW2,
primer arranque y validación del sistema. Calamares queda experimental y no bloquea 0.1.


## Decisiones aprobadas para el cierre

| Tema | Decisión |
|---|---|
| Código residual | `keyring` y `tools` ya transferidos (árboles coincidentes); sin reimportar ni ejecutar `git-filter-repo`; restos ignorados solo se auditan |
| `.asc` residual | Clave pública de desarrollo, no privada; no se elimina ni rota aquí; Gate 1 audita |
| Custodia | Raíz OpenPGP offline, dos backups cifrados separados, subclaves certificadas por la raíz, firma de producción fuera de CI |
| CI | GitHub Actions hospedado para pruebas y builds; sin claves privadas; runners propios solo para hardware |
| UEFI | BIOS y UEFI bloqueantes; Secure Boot fuera de 0.1; QEMU no certifica hardware |
| Instalador | `archinstall` único de referencia; Calamares fuera de 0.1, experimental y sin desarrollo activo |
| Git | Gate 1 elige rama/SHA por SHA completo, rutas, ramas, tags y ancestro; los conteos 42/43/49 no son criterio |
| Transferencia | Historia ya transferida; Gate 2 documenta no-op. Cualquier extracción futura solo en clones temporales y con STOP ante divergencia |
| SSH | Remotos definitivos `git@github-zankouria:Zankouria-Linux/<repo>.git`; HTTPS actual requiere corrección en Gate 2, no aprobación tácita |
| Publicación | Fast-forward obligatorio de `origin/main`; sin nuevo repo, sin sobrescribir `main`, sin force-push |
| Documentos pendientes | No congelar el tip hasta revisión y commit de los ocho documentos; repetir inventario |
| Inventarios | 42/43/49 siguen pendientes hasta relacionar SHA completos, ramas y ancestros; no se cierran por tener workspace canónico |
| Autoría | Distinguir autor, committer y pusher; `19987006` = Garnica1999; no exigir `.author.login` igual a la cuenta SSH `Zankouria-Linux` |
| Transferencia completa | `keyring`, `tools`, `core` y `tests/unit` verificados; conservar `de681eb` sin sobrescribir PKGBUILDs |
| Hardware | QEMU/OVMF y SeaBIOS validan arranque; si no hay pruebas físicas, 0.1 se etiqueta experimental en VM |
| Gates | Gate 0 auth/permisos; Gate 1 inventario y congelación; Gate 2 packages/branding; Gate 3 linux y CI remota |
| CI remota | No se exige antes de publicar linux; evidencia en Gate 3 desde clon limpio |
| Firmas | `release-branding` y `release-packages` conviven en la misma DB; keyring confía en ambas por la raíz; sin `TrustAll` |
| Workspace | Canónico en `/mnt/PERSONAL/DOCUMENTOS/Linux/Zankouria Linux`; un worktree; STOP si otro agente usa otro repo físico |
| Estimaciones | 0.1 directo 373-614 h; contingencia propia 208-404 h; envolvente 0.1 581-1018 h; Calamares aparte 56-88 h; envolvente con Calamares 637-1106 h |

## Conclusión

El proyecto tiene una base técnica real y una identidad coherente. El siguiente cuello de
botella no es el branding: es convertir el live en un sistema instalable y verificable.
Las tareas P0 son UEFI, instalación automatizada y primer arranque. El resto del backlog
está en [TASK_BACKLOG.md](TASK_BACKLOG.md) y los hitos en [MILESTONES.md](MILESTONES.md).
