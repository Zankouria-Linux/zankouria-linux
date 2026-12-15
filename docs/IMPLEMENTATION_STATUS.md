# Estado de implementación

Actualizado: 2026-12-14. Workspace: `/mnt/PERSONAL/DOCUMENTOS/Linux/Zankouria Linux`.
Rama de trabajo `zk-020/devtools-chroot`, HEAD `e3d06472601ccbe6f137d732809233c63dd74667`;
`main` no se modificó. Cambios locales sin commit; este documento no reconcilia Git.

El estado detallado está en [PROJECT_STATUS.md](PROJECT_STATUS.md); las tareas en
[TASK_BACKLOG.md](TASK_BACKLOG.md); los hitos en [MILESTONES.md](MILESTONES.md).

## Artefactos de la última ISO

| Artefacto | Valor |
|---|---|
| ISO | `/home/carlos/.cache/zk040-iso-build.4O8tgV/out/iso/zankouria-linux-0.1.0-x86_64.iso` (1,3 GB; no publicada) |
| SHA-256 | `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122` |
| UUID Archiso | `2026-12-14-20-10-28-00` |
| Commit de referencia | `e3d06472601ccbe6f137d732809233c63dd74667` |
| Archiso | `92-1` |
| Paquetes | `zankouria-base`, `zankouria-cli`, `zankouria-keyring`, `zankouria-branding`, `zankouria-wallpapers`, `zankouria-kde-theme` |
| Repositorio | `out/repo/x86_64/zankouria.db.tar.zst`, firmado con clave dev |
| Capturas | `docs/screenshots/`; `docs/assets/screenshots/zk040-qemu-kde-desktop.png` |

Los paquetes base y de marca ahora se construyen desde `deps/zankouria-packages` y
`deps/zankouria-branding`, fijados por `dependencies.lock`. Las ISO antiguas
`8e3f80f6...` y `1407d25b...` se conservan como evidencia histórica y no son la referencia
de las pruebas nuevas de ZK-040.

## Evidencia

| Prueba | Estado | Archivo |
|---|---|---|
| 27 pruebas unitarias | Passed en local | `tests/unit/test_cli.py` |
| Instalación/eliminación/reinstalación | Passed en local | `tests/integration/run.sh` |
| BIOS QEMU 7/7 | Passed antes de la separación | `out/logs/boot-test-bios.md` |
| BIOS/UEFI QEMU | Passed en QEMU (normal, serial-debug, CD-ROM y USB; live con SDDM/KWin) | `/home/carlos/.cache/zk040-iso-tests/` |
| ThinkPad T480s HW-001 | Passed físico (USB directa y Ventoy; initramfs y KDE Plasma con tema Zankouria) | Validación del propietario, 2026-12-14; ISO `0c1f2724...` |
| Instalación a disco | Not Tested | Sin flujo automatizado |
| Tema oscuro en apps Qt | Passed | `docs/screenshots/` |
| SDDM | Not Tested | Sin captura |
| KDE Plasma en QEMU | Passed; captura del escritorio principal | `docs/assets/screenshots/zk040-qemu-kde-desktop.png` |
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

### Estado local actual

- Rama canónica `main`: `e3d06472601ccbe6f137d732809233c63dd74667` (merge del PR #1).
- Rama activa de trabajo: `zk-020/devtools-chroot`, HEAD `e3d06472601ccbe6f137d732809233c63dd74667`, con cambios locales sin confirmar.
- No se consultaron referencias remotas ni se actualizó información de GitHub durante la actualización ZK-040.

### Registro histórico de la auditoría de separación

La separación externa dejó evidencia y Gate 0 quedó verificado en solo lectura. Las referencias
a `26f2057`, `main` y `origin/main` en este bloque pertenecen a ese registro histórico y no
representan el estado local actual descrito arriba:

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

En el registro histórico de esa auditoría quedaban pendientes: Gate 1 inventario y congelación
(no congelar hasta el commit de los ocho documentos tras aprobación de Garnica1999; repetir
inventario); Gate 2 publicación de packages/branding; Gate 3 publicación de linux y CI remota.
No ejecutar Gate 2 ni Gate 3 hasta aprobar el informe de Gate 1. `dependencies.lock` fija
repositorios, no es un manifiesto de artefactos ni sustituye checksums o firmas. La convivencia
de firmas `release-branding` / `release-packages` se verifica en Gate 2.

## Milestones

| Hito | Estado |
|---|---|
| M0 Fundación | PARTIAL: Gate 0 verificado; Gates 1-3 pendientes |
| M1 Base instalable | NOT STARTED |
| M2 Repos y firmas | PARTIAL: repo local con clave dev |
| M3 ISO pública | PARTIAL: BIOS/UEFI verdes en QEMU y T480s físico; publicación, firma y reproducibilidad pendientes |
| M4 Instalador y escritorio | NOT STARTED |
| M5 Developer | NOT STARTED |
| M6 AI/ML CPU | NOT STARTED |
| M7 GPU AMD/Intel | NOT STARTED |
| M8 NVIDIA | NOT STARTED |
| M9 Gaming | NOT STARTED |
| M10 Beta | NOT STARTED |
| M11 Estable | NOT STARTED |

## Evidencia ZK-040 (ISO de diagnóstico, 2026-12-14)

- ISO: `/home/carlos/.cache/zk040-iso-build.4O8tgV/out/iso/zankouria-linux-0.1.0-x86_64.iso`
- SHA-256: `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122`
- `SOURCE_DATE_EPOCH`: `1797279028` (`2026-12-14T20:10:28Z`), UUID `2026-12-14-20-10-28-00`
- Commit de referencia: `e3d06472601ccbe6f137d732809233c63dd74667`
- Herramientas: archiso `92-1`, xorriso `1.5.8.pl02`, QEMU `11.1.4`, edk2-ovmf `202611-1`, systemd `262.2-1`
- El Torito: BIOS `0x00` y UEFI `0xEF` sin emulación; UEFI RBA `598016` = inicio de la ESP GPT `Appended2` (`2392064 × 512 / 2048`)
- QEMU: BIOS normal, BIOS serial-debug (`ttyS0 tty0`), UEFI CD-ROM y UEFI USB emulado alcanzaron el entorno live con SDDM/KWin activos; BIOS/QEMU y UEFI/QEMU son evidencia virtual, no prueba de hardware físico.
- Hardware físico (validación del propietario, 2026-12-14): ThinkPad T480s HW-001, USB grabada directamente **PASS** y Ventoy **PASS**; initramfs cargado, KDE Plasma con tema Zankouria y entrada al escritorio; idioma predeterminado observado inglés (se mantiene). No documentados: versión exacta de Ventoy, modo de firmware y estado de Secure Boot. La validación aplica exclusivamente al T480s probado.
- Evidencia local QEMU: `/home/carlos/.cache/zk040-iso-tests/` (logs, comandos y capturas); captura de escritorio en `docs/assets/screenshots/zk040-qemu-kde-desktop.png`.

## Captura del escritorio KDE en QEMU

- Archivo: `docs/assets/screenshots/zk040-qemu-kde-desktop.png`
- Fecha de captura: `2026-12-14` (`2026-12-14T21:41:02Z`)
- SHA-256 del PNG: `5784ea14437692f0d92ef4cd600ded14eb10aa386ce762c61ab83ea21e1870f7`
- ISO: `zankouria-linux-0.1.0-x86_64.iso`, SHA-256 `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122`, UUID `2026-12-14-20-10-28-00`
- QEMU: `11.1.4`; máquina `q35`, KVM, 4096 MiB, 2 vCPU
- Firmware: OVMF/UEFI `/usr/share/edk2/x64/OVMF.4m.fd` (`edk2-ovmf 202611-1`, normal, no Secure Boot)
- Arranque: UEFI CD-ROM desde la ISO corregida
- Resolución: `1280x800`
- Entorno mostrado: escritorio principal de KDE Plasma (Wayland) de la sesión live `zankouria`, con panel, iconos y tema visual de Zankouria; no es SDDM, menú de arranque ni terminal
- Evidencia de captura: `/home/carlos/.cache/zk040-desktop-capture/` (PPM original, PNG, log serie, comando QEMU y `desktop-capture.json`)
- La captura es evidencia visual; no sustituye las pruebas funcionales ni certifica hardware físico.

## Bloqueadores de 0.1

1. Gates 1-3 y ZK-006/ZK-007.
2. Compatibilidad en hardware distinto del T480s validado (ZK-049).
3. Instalación de referencia ZK-048/ZK-010 con `archinstall` offline.
4. Claves de producción ZK-030.
5. Repo remoto y snapshot ZK-031/ZK-032.
6. CI remota ZK-150.

## Fuera de 0.1

- Calamares ZK-043, experimental si `archinstall` pasa.
- NVIDIA 580 ZK-114 y legal ZK-118.
- GPU, AI/ML, gaming, Secure Boot y certificación de hardware distinto del T480s validado.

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
hasta que el repo firmado, la instalación y las pruebas en hardware distinto del T480s estén verdes.
