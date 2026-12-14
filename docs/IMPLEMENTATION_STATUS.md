# Estado de implementación

Última auditoría: 2026-12-14. Rama: `feature/zankouria-rebrand`.

Este documento es el tablero operativo. El estado detallado por componente está en
[PROJECT_STATUS.md](PROJECT_STATUS.md); las tareas en [TASK_BACKLOG.md](TASK_BACKLOG.md);
los hitos en [MILESTONES.md](MILESTONES.md).

## Artefactos verificados

| Artefacto | Valor |
|---|---|
| ISO | `out/iso/zankouria-linux-0.1.0-x86_64.iso` (1,3 GB) |
| SHA-256 | `8e3f80f6df6e8a5483ff8e64377aabe9d3de79f3a5138e78556ecde75f11085a` |
| Paquetes | `zankouria-base`, `zankouria-cli`, `zankouria-keyring`, `zankouria-branding`, `zankouria-wallpapers`, `zankouria-kde-theme` |
| Repositorio | `out/repo/x86_64/zankouria.db.tar.zst`, firmado con clave dev |
| Capturas | `docs/screenshots/` desktop, dolphin, konsole, settings, notification |

## Evidencia

| Prueba | Estado | Archivo |
|---|---|---|
| 27 pruebas unitarias | Passed | `zankouria-packages/tests/unit/test_cli.py` |
| Instalación/eliminación/reinstalación | Passed | `tests/integration/run.sh` |
| BIOS QEMU 7/7 | Passed | `out/logs/boot-test-bios.md` |
| UEFI QEMU | Blocked | OVMF no carga la ESP híbrida |
| Instalación a disco | Not Tested | Sin flujo automatizado |
| Tema oscuro en apps Qt | Passed | `docs/screenshots/` |
| SDDM | Not Tested | Sin captura |
| CI remota | Needs validation | Workflow escrito, nunca ejecutado |
| Reproducibilidad | Not Tested | Sin `makerepropkg` |

## Milestones

| Hito | Estado |
|---|---|
| M0 Fundación | PARTIAL/BLOCKED: separación de repositorios delegada; ZK-001 no se ejecuta aquí |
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

## Bloqueadores activos

1. **UEFI:** ZK-040. Sin esto no hay ISO pública.
2. **Calamares:** ZK-043. Sin esto no hay instalador gráfico.
3. **Instalación:** ZK-048. Sin esto no se puede declarar 0.1 instalable.
4. **Claves de producción:** ZK-030. Sin esto no hay repo público confiable.
5. **Hardware GPU:** ZK-155. Sin esto NVIDIA/AMD/Intel quedan en `NEEDS VALIDATION`.
6. **Revisión legal NVIDIA:** ZK-118. Sin esto no se publican binarios.
7. **Separación de repositorios:** ZK-001, ZK-006 y ZK-007. Implementada en tres repositorios públicos; ZK-006 verifica remotos, historiales y CI.

## Repositorios

El código vive en tres repositorios públicos: `zankouria-linux` (este repo), `zankouria-packages`
y `zankouria-branding`. `dependencies.lock` fija los commits exactos de packages y branding;
los builds y el CI usan esos SHA. Ver [DEPENDENCY_GRAPH.md](DEPENDENCY_GRAPH.md).

Los repositorios funcionales de pacman (`core`, `system`, `ai`, `gpu`, `dev`, `gaming`,
`desktop`, `nvidia`) son destinos de paquetes y no repositorios git.

## Próximo milestone

**M0** se cierra con la verificación de repositorios (ZK-006, ZK-007). Después, **M1** y **M2**
en paralelo: repo firmado con clave de producción y sistema instalado que arranca. M3 depende de ambos. El detalle está en [IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md).

## Nota sobre el identificador anterior

La búsqueda del identificador provisional en el árbol versionado devuelve 0 resultados. El directorio antiguo
vacío fuera del workspace no forma parte del proyecto.
