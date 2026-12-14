# Estado de implementación

Actualizado: 2026-12-14. Workspace: `/mnt/PERSONAL/DOCUMENTOS/Linux/Zankouria Linux`.
Rama `main`, HEAD `26f2057228d20a133c823343523d0789abebd7ee`, upstream `origin/main`.
Ocho documentos modificados en este árbol; este documento no reconcilia Git.

El estado detallado está en [PROJECT_STATUS.md](PROJECT_STATUS.md); las tareas en
[TASK_BACKLOG.md](TASK_BACKLOG.md); los hitos en [MILESTONES.md](MILESTONES.md).

## Artefactos de la última ISO

| Artefacto | Valor |
|---|---|
| ISO | `out/iso/zankouria-linux-0.1.0-x86_64.iso` (1,3 GB) |
| SHA-256 | `8e3f80f6df6e8a5483ff8e64377aabe9d3de79f3a5138e78556ecde75f11085a` |
| Paquetes | `zankouria-base`, `zankouria-cli`, `zankouria-keyring`, `zankouria-branding`, `zankouria-wallpapers`, `zankouria-kde-theme` |
| Repositorio | `out/repo/x86_64/zankouria.db.tar.zst`, firmado con clave dev |
| Capturas | `docs/screenshots/` |

Los paquetes base y de marca ahora se construyen desde `deps/zankouria-packages` y
`deps/zankouria-branding`, fijados por `dependencies.lock`. La ISO anterior es evidencia
previa a la separación; no se reconstruyó en esta fase.

## Evidencia

| Prueba | Estado | Archivo |
|---|---|---|
| 27 pruebas unitarias | Passed en local | `tests/unit/test_cli.py` |
| Instalación/eliminación/reinstalación | Passed en local | `tests/integration/run.sh` |
| BIOS QEMU 7/7 | Passed antes de la separación | `out/logs/boot-test-bios.md` |
| UEFI QEMU | Blocked | OVMF no carga la ESP híbrida |
| Instalación a disco | Not Tested | Sin flujo automatizado |
| Tema oscuro en apps Qt | Passed | `docs/screenshots/` |
| SDDM | Not Tested | Sin captura |
| CI remota | No validada | Workflow actualizado, sin evidencia de ejecución |
| Reproducibilidad | Not Tested | Sin `makerepropkg` |

## CI

| Nivel | Estado |
|---|---|
| Workflow configurado | Sí, `.github/workflows/ci.yml` |
| Equivalente local | Validación, 27 unitarias, integración, BIOS 7/7 y capturas |
| Ejecución remota | Sin evidencia; se exige en Gate 3 |
| CI validada | No; Gate 3 desde clon limpio |

## Repositorios

La separación externa dejó evidencia y Gate 0 quedó verificado en solo lectura:

- `zankouria-linux` en `main` = `origin/main` = `26f2057`; único worktree; un solo remoto.
- Ramas locales `main` y dos ramas heredadas: `02dd461` (nombre con identificador anterior, no
  publicar) y `feature/zankouria-rebrand` (`601d2a3`); solo `origin/main` publicada; sin tags.
- `dependencies.lock` con `zankouria-packages` en `de681ebb...` y `zankouria-branding` en `c91df2d7...`.
- `deps/zankouria-packages` y `deps/zankouria-branding` son clones detached, limpios.
- `deps/zankouria-packages` ya contiene `packages/keyring` y `packages/tools`.
- `branding/` ausente del repo linux.
- Restos locales en `packages/keyring` y `packages/tools`; un `.asc` residual ignorado.
- Inventarios 42, 43 y 49 observados sin reconciliar.
- Gate 0: dos cuentas autenticadas; push dry-run permitido en los tres remotos sin crear refs.
- SSH: alias `github-zankouria` verificado con clave ED25519 y acceso a los tres repos; el remoto actual de linux sigue en HTTPS y debe corregirse antes de publicar.
- `origin/main` = `main` = `26f2057`; publicación futura debe ser fast-forward, sin commits remotos ausentes.
- `keyring`/`tools`/`core`/`tests/unit`: `1970fc3` los retiró de linux; árboles idénticos a commits de packages y transferencia completa confirmada. Gate 2 documenta no-op, no reimporta y conserva `de681eb` (shebang en tres PKGBUILDs). Solo quedan `.asc` y `__pycache__` ignorados.
- Autoría: ID GitHub `19987006` = Garnica1999; distinguir autor, committer y pusher. El push SSH se autentica como Zankouria-Linux sin exigir `.author.login` coincidente.
- Inventarios 42/43/49: reconciliación pendiente por SHA completo, ramas y ancestros; no se cierra por tener el workspace canónico.

Gates pendientes: Gate 1 inventario y congelación (no congelar hasta el commit de los ocho
documentos tras aprobación de Garnica1999; repetir inventario); Gate 2 publicación de
packages/branding; Gate 3 publicación de linux y CI remota. No ejecutar Gate 2 ni Gate 3 hasta
aprobar el informe de Gate 1. `dependencies.lock` fija
repositorios, no es un manifiesto de artefactos ni sustituye checksums o firmas. La convivencia
de firmas `release-branding` / `release-packages` se verifica en Gate 2.

## Milestones

| Hito | Estado |
|---|---|
| M0 Fundación | PARTIAL: Gate 0 verificado; Gates 1-3 pendientes |
| M1 Base instalable | NOT STARTED |
| M2 Repos y firmas | PARTIAL: repo local con clave dev |
| M3 ISO pública | PARTIAL: BIOS verde, UEFI bloqueado |
| M4 Instalador y escritorio | NOT STARTED |
| M5 Developer | NOT STARTED |
| M6 AI/ML CPU | NOT STARTED |
| M7 GPU AMD/Intel | NOT STARTED |
| M8 NVIDIA | NOT STARTED |
| M9 Gaming | NOT STARTED |
| M10 Beta | NOT STARTED |
| M11 Estable | NOT STARTED |

## Bloqueadores de 0.1

1. Gates 1-3 y ZK-006/ZK-007.
2. UEFI ZK-040.
3. Instalación de referencia ZK-048/ZK-010 con `archinstall` offline.
4. Claves de producción ZK-030.
5. Repo remoto y snapshot ZK-031/ZK-032.
6. CI remota ZK-150.

## Fuera de 0.1

- Calamares ZK-043, experimental si `archinstall` pasa.
- NVIDIA 580 ZK-114 y legal ZK-118.
- GPU, AI/ML, gaming, Secure Boot y certificación de hardware.

## Estimaciones

- 93 tareas completas: 1129-1918 h.
- 0.1 directo (sin Calamares): 373-614 h.
- Contingencia propia de 0.1: 208-404 h.
- Envolvente 0.1: 581-1018 h.
- Calamares experimental, presupuesto separado: 56-88 h.
- M0-M4 directo con Calamares: 429-702 h; envolvente con Calamares: 637-1106 h.
- 264-492 h es la diferencia entre el envelope con Calamares y el 0.1 directo, no una
  contingencia de 0.1: incluye las 56-88 h de Calamares.

## Próximo milestone

Cerrar M0 con Gates 0-3, ZK-006 y ZK-007. Después, M1 y M2 en paralelo. No iniciar Calamares
hasta que UEFI y el repo firmado estén verdes.
