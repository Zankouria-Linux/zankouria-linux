# Estado de implementación

> **Actualización post-fusión 2026-12-30 (prevalece sobre el corte 2026-12-29
> conservado debajo como registro).** `zankouria-linux` `main`
> `e81a1204c10a0c500b4505d226d17034164ff97f` integra las PRs #34–#40 fusionadas;
> `zankouria-packages` `main` `167c087b5b4d6f2676de90c86ac2d8d962c4ed51` integra
> #32–#35 y `zankouria-branding` `main`
> `cdc6cde316c9371fb8bc1df8c8d1be3fed9524e6`; 0 PRs abiertas.
> `dependencies.lock` fija packages
> `167c087b5b4d6f2676de90c86ac2d8d962c4ed51` y branding
> `cdc6cde316c9371fb8bc1df8c8d1be3fed9524e6` (H-01 resuelta); el resync
> post-fusión a `167c087b…` está aplicado en este árbol, y `5ea69455…`/`deec668d…`
> son baselines previos documentados en el corte inferior. **0.1 no está
> finalizada**; C-01 sigue **NO-GO** (sin cadena de confianza de producción).

Actualizado: 2026-12-29 (reconciliación documental post-fusión).

- Estado de referencia: `zankouria-linux` `main` `14f822a61aa301d198d58f95066ddbd00c6fd7c2`;
  `zankouria-packages` `main` `deec668d19775bfd3280bd5792daf405415279e2`; `zankouria-branding`
  `main` `cdc6cde316c9371fb8bc1df8c8d1be3fed9524e6`; CI hosted de `main` en verde.
- **PRs del ciclo fusionadas:** #22–#31 en packages y #32–#33 en linux (12/12 **MERGED**;
  autoría `Garnica1999`, fusionadas por `Zankouria-Linux`), **0 PRs abiertas**. **0.1 no está
  finalizada** y **release 0.1 NO-GO por C-01**. `dependencies.lock` (H-01): el baseline de
  `main` fija packages `5ea69455d2b12e06dc7cd2cdbc0d6fbdeb517785` (H-01 abierta); la rama de
  resync `next/lock-resync` fija packages `deec668d…` (H-01 resuelta en esa rama, pendiente de
  publicar/fusionar). Si el árbol actual ya contiene `deec668d…` en `dependencies.lock`, el
  resync está aplicado en ese árbol y `5ea69455…` es solo el baseline previo de `main`. Los
  registros de PR #1/#2 y de la base `7091227` se conservan etiquetados como históricos al final
  del documento.
- Instaladores: Archinstall 4.5 (ruta de referencia) y Calamares 3.4.3 experimental
  (`zankouria-calamares` 3.4.3-1 `provides=('calamares')` y `zankouria-calamares-config`),
  ambos integrados en la ISO experimental; la evidencia QEMU experimental del ciclo previo es
  4/4 BIOS/UEFI (instalación, primer arranque, SDDM/KDE, Welcome/sentinel y CLI) sobre una ISO
  experimental no pública. En el ciclo post-fusión no se generó ISO nueva (build bloqueado
  fail-closed por INC-04-01..04) y la validación QEMU post-fusión no se ejecutó (BLOCKED).
  Ninguno se declara único ni release de producción; hardware físico y C-01 pendientes.
- Perfiles: contrato v1.0 y catálogo verificado (254 paquetes) instalados en
  `/usr/share/zankouria/profiles/`; Base + 5 perfiles opcionales + 3 add-ons GPU; CLI con
  `welcome` y `profile list/show/check/plan/install/installed` (alias temporal `profile apply`);
  estado en `/var/lib/zankouria/profiles/state.json`; selección pendiente en
  `/etc/zankouria/profile-selection.json`.
- Paquetes propios: 9 en total (6 en `zankouria-packages` + 3 en `zankouria-branding`).
- Identidad visual: paleta canónica Zankou en `zankouria-branding/branding/palette.md` y
  `docs/VISUAL_IDENTITY.md`; sin amarillo/dorado como acento.

El estado detallado está en [PROJECT_STATUS.md](PROJECT_STATUS.md); las tareas en
[TASK_BACKLOG.md](TASK_BACKLOG.md); los hitos en [MILESTONES.md](MILESTONES.md). Las secciones
de evidencia/PR históricas se mantienen como registro.

## Artefactos de la última ISO

| Artefacto | Valor |
|---|---|
| ISO histórica experimental (rollback) | `out/iso/zankouria-linux-0.1.0-x86_64.iso` (1,3 GB; conservada localmente; no publicada) |
| SHA-256 | `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122` |
| UUID Archiso | `2026-12-14-20-10-28-00` |
| Commit de referencia de construcción | `e3d06472601ccbe6f137d732809233c63dd74667` (correcciones y validación integradas después por PR #2, `7091227`) |
| Archiso | `92-1` |
| Paquetes (ISO histórica ZK-040) | `zankouria-base`, `zankouria-cli`, `zankouria-keyring`, `zankouria-branding`, `zankouria-wallpapers`, `zankouria-kde-theme`; el estado actual añade `zankouria-profiles`, `zankouria-calamares` y `zankouria-calamares-config`, y packages main incorpora tooling experimental `license-audit` y `hardware-probe` (PRs #30/#31 fusionadas). Requiere reconstruir la ISO para incluir los paquetes actuales; en el ciclo post-fusión el build quedó bloqueado fail-closed por INC-04-01..04 y **no se generó ISO nueva**. |
| ISO experimental del ciclo previo | Evidencia QEMU 4/4 BIOS/UEFI (Archinstall 4.5/Calamares 3.4.3) sobre ISO experimental local no pública ni firmada; no es release de producción ni validación post-fusión. QEMU post-fusión: **NO EJECUTADO (BLOCKED)** por ausencia de ISO nueva. |
| Repositorio | `out/repo/x86_64/zankouria.db.tar.zst`, firmado con clave dev |
| Capturas | `docs/screenshots/`; `docs/assets/screenshots/zk040-qemu-kde-desktop.png` |

Los paquetes base y de marca se construyen desde `deps/zankouria-packages` y
`deps/zankouria-branding`, fijados por `dependencies.lock`: baseline de `main` con packages
`5ea69455…` (H-01 abierta) y branding `cdc6cde3…`; con el resync `next/lock-resync` aplicado,
packages es `deec668d…` (H-01 resuelta en esa rama/árbol y `5ea69455…` es solo el baseline
previo). Las ISO antiguas `8e3f80f6...` y
`1407d25b...` se conservan como evidencia histórica y no son la referencia de las pruebas
nuevas de ZK-040. Los logs y artefactos temporales de construcción/pruebas fueron eliminados
en la limpieza posterior al merge; no se afirma que sigan disponibles.

## Evidencia

| Prueba | Estado | Evidencia persistente/documentada |
|---|---|---|
| 27 pruebas unitarias | Passed en local y Gate 2 | `tests/unit/test_cli.py` |
| Cobertura | 96% en `zankourialib` (Gate 2) | Ejecución histórica de Gate 2; CI ejecuta `make test-coverage` |
| Instalación/eliminación/reinstalación | Passed en local | `tests/integration/run.sh` |
| BIOS QEMU 7/7 | Passed antes de la separación | `out/logs/boot-test-bios.md` |
| BIOS/UEFI QEMU ISO corregida | Passed (normal, serial-debug, CD-ROM y USB; live con SDDM/KWin) | Resultado documentado; logs temporales eliminados en la limpieza; captura PNG versionada |
| ThinkPad T480s HW-001 | VALIDATED físico (USB directa y Ventoy; initramfs y KDE Plasma con tema Zankouria) | Validación del propietario, 2026-12-14; ISO `0c1f2724...`; aplica solo a la unidad probada |
| Instalación a disco | QEMU 4/4 experimental del ciclo previo (BIOS/UEFI Archinstall 4.5/Calamares 3.4.3) | Evidencia QEMU del ciclo previo sobre ISO experimental no pública; QEMU post-fusión BLOCKED (sin ISO nueva, INC-04-01..04); hardware físico y release de producción no validados |
| Primer arranque instalado | QEMU 4/4 experimental del ciclo previo (SDDM/KDE/Welcome/sentinel/CLI) | Evidencia QEMU del ciclo previo con estado 9 disponibles/1 instalado y sentinel 0 B re-mostrando Welcome; QEMU post-fusión no ejecutado; hardware físico no validado |
| Tema oscuro en apps Qt | Passed | `docs/screenshots/` |
| SDDM | Arranque validado en QEMU 4/4 experimental del ciclo previo | Captura del tema SDDM sigue pendiente; QEMU post-fusión BLOCKED; sin hardware físico validado |
| KDE Plasma en QEMU | Passed; captura del escritorio principal | `docs/assets/screenshots/zk040-qemu-kde-desktop.png` |
| CI remota | Ejecutada y verde en merge PR #1, PR #2, `main` (histórico) y `main` post-fusión (2026-12-18) | Runs históricos `49343980322`, `49406146301`, `49406186640`, `49463806331`; CI de `main` post-fusión en verde en linux/packages/branding; el CI hosted ejecuta `make check-deps deps`, `validate`, `test` (incluye contratos hosted-safe y estáticos ISO) y `test-coverage`, sin builds/QEMU/firma |
| Pruebas estáticas ISO | 10 casos en `make test-static`/`make test`; requieren perfil releng de archiso y `SOURCE_DATE_EPOCH=1797279028` + `ZANKOURIA_ISO=out/iso/zankouria-linux-0.1.0-x86_64.iso` para las 3 que inspeccionan ISO (sin variables: 7 OK + 3 omitidos) | `tests/static/test_iso_boot_entries.py` |
| Reproducibilidad | Not Tested | Sin `makerepropkg` ni build reproducible; ZK-023/ZK-041 pendientes |

Comando exacto de las pruebas estáticas ISO (10 tests sin omisiones):

```bash
SOURCE_DATE_EPOCH=1797279028 \
ZANKOURIA_ISO="out/iso/zankouria-linux-0.1.0-x86_64.iso" \
python3 -m unittest discover -s tests/static -p 'test_*.py' -v
```

Sin esas variables el resultado no es equivalente: se ejecutan 7 tests y se omiten 3 por no
disponer de la ISO/UUID esperados.

## CI

| Nivel | Estado |
|---|---|
| Workflow configurado | Sí, `.github/workflows/ci.yml` |
| Merge de PR #1 en main `e3d0647` (evento push) | Run `49343980322`, SUCCESS |
| PR #2 push `a89b5e1` (evento push) | Run `49406146301`, SUCCESS |
| PR #2 pull_request `a89b5e1` | Run `49406186640`, SUCCESS |
| Merge PR #2 en main `7091227` (evento push) | Run `49463806331`, SUCCESS |
| Alcance actual | `make check-deps deps`, `make validate`, `make test` (unitarias + contratos hosted-safe: builder, snapshot, estáticos ISO, ZK-032 y `tests/ci`) y `make test-coverage`; sin builds reales |
| Cobertura de la CI | No construye ISO, no arranca QEMU, no firma artefactos, no cubre reproducibilidad ni pruebas físicas |

La CI hosted ejecuta los contratos estáticos/unitarios, pero no sustituye una prueba QEMU
BIOS/UEFI end-to-end ni la validación física del T480s. Las 3 pruebas de `test-static` que
inspeccionan la ISO generada se omiten explícitamente sin `ZANKOURIA_ISO`; `ZK-150` está
COMPLETED para el workflow actual y `ZK-152` sigue NOT STARTED.

## Repositorios

### Estado local actual

- Estado de referencia (2026-12-29): `zankouria-linux` `14f822a6`, `zankouria-packages`
  `deec668d` y `zankouria-branding` `cdc6cde3`; `dependencies.lock` (H-01): baseline `main`
  con packages `5ea69455` (H-01 abierta) y branding `cdc6cde3`; resync `next/lock-resync` con
  packages `deec668d` (H-01 resuelta en esa rama o aplicada si el árbol actual ya contiene
  `deec668d…`).
- Tres repositorios publicados: `zankouria-linux`, `zankouria-packages` y `zankouria-branding`;
  el registro de `7091227`/`de681ebb`/`c91df2d7` pertenece a hitos históricos.
- Gates 0-3 aprobados históricamente, con evidencia formal pendiente de conservar/verificar:
  Gate 0 verificado; Gate 1 y Gate 2 aprobados; Gate 3 aprobado técnicamente con observaciones.
  La aprobación de Gates no cierra M0.
- Observaciones de transporte: `origin` de Linux tiene fetch HTTPS y push SSH alias
  `github-zankouria`; los clones de `deps/` usan HTTPS. No hay tags de release publicados.
- ZK-001 PARTIAL (tags/transporte), ZK-006 PARTIAL (informe detallado y criterios formales de
  Gate 2 pendientes), ZK-007 PARTIAL.

### Responsabilidades por repositorio

- `zankouria-linux`: orquestación de construcción/chroot/ISO, `scripts/build-packages.sh`,
  `scripts/iso-build-inner.sh`, `Makefile`, CI del sistema y pruebas de sistema. ZK-020 tiene
  aquí su orquestación primaria.
- `zankouria-packages`: PKGBUILDs, fuentes, metadatos, dependencias de paquetes, CLI,
  perfiles/catálogo central, Calamares y su configuración, tests, snapshots y SBOM. Colabora
  en ZK-020 validando PKGBUILDs y dependencias.
- `zankouria-branding`: activos de marca, tema KDE, wallpapers, PKGBUILDs de branding y su
  validación. Colabora en ZK-020 asegurando los paquetes de marca.

### Resultado de Gates (histórico y brechas)

| Gate | Estado histórico | Evidencia resumida | Pendiente real |
|---|---|---|---|
| Gate 0 | Verificado | Cuentas, scopes y push dry-run sin refs | Sin re-ejecución necesaria |
| Gate 1 | Aprobado históricamente | Inventarios 42/43/49/50 reconciliados según resultado histórico; transferencia completa; workspace, autoría, SSH y fast-forward | Acta detallada con mapeo SHA/ramas/rutas/ancestros sin versionar; conservar/versionar |
| Gate 2 | Aprobado históricamente | `make check-deps`/`deps`/`validate`; build en copia aislada; 27 tests; cobertura 96% en `zankourialib` | El resumen no demuestra publicación SSH de packages/branding, lock desde clon limpio, firma `release-branding` dentro de DB `release-packages`, keyring por raíz ni ausencia de `TrustAll`; conservar/verificar sin redefinir criterios |
| Gate 3 | Aprobado técnicamente con observaciones | Merge PR #1 en main `e3d0647` (run `49343980322`, evento push, SUCCESS); PR #2 en `7091227` con runs verdes | Sin tags de release; validación de tres repositorios, artefactos, firmas y manifiesto no consta completa |

`dependencies.lock` fija repositorios, no es un manifiesto de artefactos ni sustituye checksums
o firmas. La convivencia de firmas `release-branding` / `release-packages` con claves de
producción y el manifiesto firmado siguen pendientes del bloque M2/ZK-007/ZK-030/ZK-034; el
requisito formal de Gate 2 establecido por ADR-0016 no se elimina ni se traslada sin decisión
formal.

## Milestones

| Hito | Estado |
|---|---|
| M0 Fundación | PARTIAL: Gates 0-3 aprobados históricamente con evidencia pendiente; ZK-001/ZK-006/ZK-007 PARTIAL; faltan tareas de fundación, cierre formal del propietario y evidencia de Gates |
| M1 Base instalable | PARTIAL: tareas base parciales y live funcional; instalación y primer arranque validados en QEMU 4/4 experimental del ciclo previo (BIOS/UEFI Archinstall/Calamares) sin hardware físico ni release firmada; QEMU post-fusión BLOCKED |
| M2 Repos y firmas | PARTIAL: repo local con clave dev; ZK-020 explorado en chroot sin integración versionada (orquestación Linux + colaboración packages/branding); claves, snapshots y verificación de producción pendientes |
| M3 ISO pública | PARTIAL: ZK-040 completado y HW-001 validado en el T480s probado; publicación, firma de ISO y reproducibilidad pendientes; ZK-049 trasladado a M4 |
| M4 Instalador y escritorio | PARTIAL: Archinstall 4.5 (referencia) y Calamares 3.4.3 experimental integrados; perfiles v1.0, workflows y catálogo de las PRs #22–#33 ya fusionadas; evidencia QEMU experimental 4/4 BIOS/UEFI del ciclo previo con Welcome/CLI; ciclo post-fusión sin ISO nueva ni QEMU (BLOCKED); pendientes hardware físico y release firmada; 0.1 no finalizada |
| M5 Developer | NOT STARTED |
| M6 AI/ML CPU | NOT STARTED |
| M7 GPU AMD/Intel | NOT STARTED |
| M8 NVIDIA | NOT STARTED |
| M9 Gaming | NOT STARTED |
| M10 Beta | NOT STARTED |
| M11 Estable | NOT STARTED |

## Estado de ZK-020 (reconciliado)

`ZK-020` no es `NOT STARTED`, pero tampoco `COMPLETED`: estado **PARTIAL**.

- **Repositorio primario:** `zankouria-linux` (orquestación de `makechrootpkg`, chroot y
  construcción del sistema en `scripts/build-packages.sh`, `scripts/iso-build-inner.sh`,
  `Makefile` y CI).
- **Colaboración:** `zankouria-packages` (adaptar/validar PKGBUILDs y dependencias) y
  `zankouria-branding` (asegurar paquetes de marca en el entorno de construcción).
- **Validado en exploración:** contenedor Arch, `devtools 1.5.3-1`, `mkarchroot` y
  `makechrootpkg --syncdeps`; construcción de seis paquetes; dos ejecuciones de build; pruebas
  satisfactorias.
- **No validado / pendiente:** integración versionada completa en scripts/Makefile/CI de Linux;
  validación coordinada de PKGBUILDs/dependencias y paquetes de marca; fijación de repositorios
  Arch rolling a snapshots; reproducibilidad binaria; evidencia persistente de los dos builds y
  comparación de checksums.
- **Criterio formal:** “Build funciona sin depender del host” se demostró experimentalmente en
  el entorno aislado, pero no como solución integrada y repetible del repositorio. Por eso no
  se marca `COMPLETED`.

## Evidencia ZK-040 (ISO de diagnóstico, 2026-12-14)

- ISO persistente: `out/iso/zankouria-linux-0.1.0-x86_64.iso`.
- SHA-256: `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122`.
- `SOURCE_DATE_EPOCH`: `1797279028` (`2026-12-14T20:10:28Z`), UUID `2026-12-14-20-10-28-00`.
- Commit de referencia de construcción: `e3d06472601ccbe6f137d732809233c63dd74667`; cambios
  de ZK-040 integrados por PR #2 en `7091227`.
- Herramientas: archiso `92-1`, xorriso `1.5.8.pl02`, QEMU `11.1.4`, edk2-ovmf `202611-1`,
  systemd `262.2-1`.
- El Torito: BIOS `0x00` y UEFI `0xEF` sin emulación; UEFI RBA `598016` = inicio de la ESP GPT
  `Appended2` (`2392064 × 512 / 2048`).
- QEMU: BIOS normal, BIOS serial-debug (`ttyS0 tty0`), UEFI CD-ROM y UEFI USB emulado
  alcanzaron el entorno live con SDDM/KWin activos; BIOS/QEMU y UEFI/QEMU son evidencia
  virtual, no prueba de hardware físico.
- Hardware físico (validación del propietario, 2026-12-14): ThinkPad T480s HW-001, USB grabada
  directamente **PASS** y Ventoy **PASS**; initramfs cargado, KDE Plasma con tema Zankouria y
  entrada al escritorio; idioma predeterminado observado inglés (se mantiene). No documentados:
  versión exacta de Ventoy, modo de firmware ni estado de Secure Boot. La validación aplica
  exclusivamente al T480s probado.
- Los logs, comandos y capturas temporales de QEMU/captura fueron eliminados en la limpieza
  post-merge. La evidencia persistente es la ISO local, la captura PNG versionada y los
  resultados documentados.

## Captura del escritorio KDE en QEMU

- Archivo: `docs/assets/screenshots/zk040-qemu-kde-desktop.png`
- Fecha de captura: `2026-12-14` (`2026-12-14T21:41:02Z`)
- SHA-256 del PNG: `5784ea14437692f0d92ef4cd600ded14eb10aa386ce762c61ab83ea21e1870f7`
- ISO: `zankouria-linux-0.1.0-x86_64.iso`, SHA-256
  `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122`, UUID
  `2026-12-14-20-10-28-00`
- QEMU: `11.1.4`; máquina `q35`, KVM, 4096 MiB, 2 vCPU
- Firmware: OVMF/UEFI `/usr/share/edk2/x64/OVMF.4m.fd` (`edk2-ovmf 202611-1`, normal, no Secure Boot)
- Arranque: UEFI CD-ROM desde la ISO corregida
- Resolución: `1280x800`
- Entorno mostrado: escritorio principal de KDE Plasma (Wayland) de la sesión live
  `zankouria`, con panel, iconos y tema visual de Zankouria; no es SDDM, menú de arranque ni
  terminal
- El directorio temporal de captura (PPM, log serie, comando QEMU y JSON) fue eliminado en la
  limpieza; el PNG versionado y su SHA-256 son la evidencia persistente.
- La captura es evidencia visual; no sustituye las pruebas funcionales ni certifica hardware físico.

## Bloqueadores de 0.1

0. **Release 0.1 NO-GO por C-01**: cadena de confianza de producción ausente (keyring dev
   `SKIP`, sin claves/firma/repo de producción, builder `release_ready=false`). **H-01**:
   baseline de `main` con packages `5ea69455…` (abierta) y resync `deec668d…` en la rama
   `next/lock-resync` o aplicado si el árbol actual ya contiene `deec668d…`; **INC-04-01..04**
   bloquean fail-closed el build ISO/packages post-fusión (sin ISO nueva ni QEMU post-fusión), y
   quedan residuales M-04 (docs de perfiles/license-audit/CLI/snapshot) y M-11/L-14 en
   seguimiento.
1. Cierre de evidencia formal de ZK-006 y tags/transporte de ZK-001.
2. Contrato de artefactos y manifiesto firmado ZK-007.
3. Integración versionada de ZK-020 en chroot limpio (Linux + colaboración packages/branding) y
   CI de paquetes ZK-021.
4. Claves de producción ZK-030 y verificación de firmas ZK-034.
5. Repositorio remoto y snapshot ZK-031/ZK-032.
6. Firma de ISO ZK-042 y reproducibilidad ZK-041/ZK-023.
7. Compatibilidad en hardware distinto del T480s validado y matriz instalada ext4/Btrfs ZK-049 (M4).
8. Instalación de referencia ZK-048/ZK-010 con `archinstall` offline y primer arranque.
9. CI de ISO/arranque ZK-152 para pruebas automatizadas de release.

## Alcance experimental actual

- Calamares 3.4.3 (ZK-043/ZK-044/ZK-045) está integrado como ruta gráfica experimental con
  `zankouria-calamares` 3.4.3-1 y `zankouria-calamares-config`; ADR-0017 no se modifica. La
  evidencia QEMU experimental 4/4 del ciclo previo cubre ambos instaladores sobre ISO no
  pública; el ciclo post-fusión no generó ISO nueva ni ejecutó QEMU (BLOCKED); no se declara
  paridad formal total sin revisión de su matriz.
- Perfiles v1.0 (ZK-046) existen como contrato experimental y catálogo verificado instalado en
  `/usr/share/zankouria/profiles/` (Base, Development, AI/ML, Data Engineering, Local LLM,
  Gaming y add-ons GPU); no se instalan por defecto ni se declara 0.1 finalizada.
- NVIDIA 580 ZK-114 y legal ZK-118: pendientes.
- GPU, AI/ML, gaming, Secure Boot y certificación de hardware distinto del T480s validado:
  pendientes.

## Estimaciones

- 93 tareas completas: 1129-1918 h.
- 0.1 directo (sin Calamares): 373-614 h.
- Contingencia propia de 0.1: 208-404 h.
- Envolvente 0.1: 581-1018 h.
- Calamares experimental, presupuesto separado: 56-88 h.
- M0-M4 directo con Calamares: 429-702 h; envolvente con Calamares: 637-1106 h.
- 264-492 h es la diferencia entre el envelope con Calamares y el 0.1 directo, no una
  contingencia de 0.1: incluye las 56-88 h de Calamares.

## Próximo trabajo

R2 final del ciclo previo (2026-12-18) evaluó producto/técnica como APTO CONDICIONADO y
release 0.1 NO-GO por C-01. Las PRs #22–#33 están fusionadas en `main` (0 abiertas). Pasos
inmediatos: (1) publicar/fusionar el resync de `dependencies.lock` a packages `deec668d…`
(H-01) si el árbol aún está en el baseline `5ea69455…`, y mantenerlo revisado; (2) resolver
INC-04-01..04 para desbloquear el build de paquetes/ISO
post-fusión y poder ejecutar QEMU post-fusión; (3) cerrar residuales M-04 en docs de
perfiles/license-audit/CLI/snapshot; (4) resolver residuales de licencias/firmware M-11/L-14 y
formalizar el gate SBOM experimental; (5) cerrar evidencia formal de ZK-001/ZK-006/ZK-007,
cadena de producción ZK-030/ZK-031/ZK-032/ZK-034, reproducibilidad ZK-023/ZK-041 y validación
funcional en hardware físico. M0 solo se cierra tras ZK-006/ZK-007, las tareas de fundación
restantes y la aprobación del propietario. No se declara 0.1 finalizada ni se publica ISO de
producción.

## Registro histórico (base `7091227`)

La información siguiente preserva el estado local y el registro histórico de la auditoría de
separación tal como estaban en la base `7091227`. No describe el estado actual descrito arriba.

### Estado local histórico

- Rama canónica histórica `main`: `e3d06472601ccbe6f137d732809233c63dd74667` (merge del PR #1).
- Rama activa histórica: `zk-020/devtools-chroot`, HEAD
  `e3d06472601ccbe6f137d732809233c63dd74667`, con cambios locales sin confirmar.
- No se consultaron referencias remotas ni se actualizó información de GitHub durante la
  actualización ZK-040.

### Registro histórico de la auditoría de separación

La separación externa dejó evidencia y Gate 0 quedó verificado en solo lectura. Las referencias
a `26f2057`, `main` y `origin/main` en este bloque pertenecen a ese registro histórico y no
representan el estado local actual:

- `zankouria-linux` en `main` = `origin/main` = `26f2057`; único worktree; un solo remoto.
- Ramas locales `main` y dos ramas heredadas: `02dd461` (nombre con identificador anterior, no
  publicar) y `feature/zankouria-rebrand` (`601d2a3`); solo `origin/main` publicada; sin tags.
- `dependencies.lock` con `zankouria-packages` en `de681ebb...` y `zankouria-branding` en `c91df2d7...`.
- `deps/zankouria-packages` y `deps/zankouria-branding` son clones detached, limpios.
- `deps/zankouria-packages` ya contiene `packages/keyring` y `packages/tools`.
- `branding/` ausente del repo Linux.
- Restos locales en `packages/keyring` y `packages/tools`; un `.asc` residual ignorado.
- Inventarios 42, 43 y 49 observados sin reconciliar en esa fotografía.
- Gate 0: dos cuentas autenticadas; push dry-run permitido en los tres remotos sin crear refs.
- SSH: alias `github-zankouria` verificado con clave ED25519 y acceso a los tres repos; el remoto
  histórico de Linux estaba en HTTPS y debía corregirse antes de publicar.
- `origin/main` = `main` = `26f2057`; publicación futura debía ser fast-forward, sin commits
  remotos ausentes.
- `keyring`/`tools`/`core`/`tests/unit`: `1970fc3` los retiró de Linux; árboles idénticos a
  commits de packages y transferencia completa confirmada. Gate 2 documentó no-op, no reimportó
  y conservó `de681eb` (shebang en tres PKGBUILDs). Solo quedaban `.asc` y `__pycache__`
  ignorados.
- Autoría: cuenta GitHub `Garnica1999` (ID público `19987006`); se distinguían autor, committer
  y pusher. El push SSH se autenticaba como Zankouria-Linux sin exigir `.author.login`
  coincidente.
- Inventarios 42/43/49: reconciliación pendiente en el registro histórico; posteriormente Gate 1
  aprobó la reconciliación de los inventarios 42/43/49/50 según resultado histórico.

En el registro histórico de esa auditoría quedaban pendientes: Gate 1 inventario y congelación
(no congelar hasta el commit de los ocho documentos tras aprobación de Garnica1999; repetir
inventario); Gate 2 publicación de packages/branding; Gate 3 publicación de Linux y CI remota.
No ejecutar Gate 2 ni Gate 3 hasta aprobar el informe de Gate 1. `dependencies.lock` fija
repositorios, no es un manifiesto de artefactos ni sustituye checksums o firmas. La convivencia
de firmas `release-branding` / `release-packages` se verifica en Gate 2 (criterio formal
restaurado en REPOSITORY_POLICY.md y MILESTONES.md). Las actas históricas detalladas no están
versionadas en este repositorio.
