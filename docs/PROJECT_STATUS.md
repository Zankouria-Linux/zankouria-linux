# Estado del proyecto

Actualizado: 2026-12-15, tras el merge del PR #2.

Estado de referencia en `main`:

- Rama canónica: `main`.
- HEAD: `709122771ec2adbfb889e0056e06b7f69470766f`.
- `origin/main`: `709122771ec2adbfb889e0056e06b7f69470766f`.
- Working tree: limpio.
- PR #1: fusionado en `e3d06472601ccbe6f137d732809233c63dd74667`.
- PR #2: fusionado en `709122771ec2adbfb889e0056e06b7f69470766f`.
- La rama `zk-020/devtools-chroot` (`a89b5e1`) fue integrada por PR #2; su nombre no implica que ZK-020 esté completada.

El estado y los registros históricos previos al merge se conservan en la sección
"Registro histórico de auditoría" al final de este documento.

## Resumen ejecutivo

Zankouria Linux existe como alfa interno arrancable en BIOS y UEFI, con identidad propia,
seis paquetes firmados con clave de desarrollo, repositorio local, CLI funcional, KDE Plasma
con tema oscuro verificado y documentación fundacional. No es una distribución instalable
validada ni una release pública: UEFI está validado en QEMU (CD-ROM y USB) y en el ThinkPad
T480s probado (USB directa y Ventoy); otro hardware físico no está probado. `archinstall` es el
instalador de referencia de 0.1, pero la instalación a disco no se probó. Calamares queda fuera
de 0.1. No hay stack AI/ML, GPU ni gaming implementado.

Los Gates 0-3 tienen aprobación histórica (Gate 3 técnicamente, con observaciones), pero la
evidencia formal detallada de Gate 1/2/3 está pendiente de conservar/verificar. Por ello
ZK-001 (tags de release/transporte) y ZK-006 (informe formal y criterios de Gate 2) permanecen
PARTIAL; ZK-007 permanece PARTIAL por el manifiesto/contrato de artefactos; M0 no está cerrado.

| Indicador | Valor |
|---|---|
| Commits alcanzables desde `main` | 55 (`7091227`); inventarios históricos 42/43/49/50 reconciliados según Gate 1 histórico |
| Archivos versionados | 70 |
| Paquetes propios | 6 |
| ADRs | 18: 13 Approved, 5 Pending |
| Referencias al identificador anterior | 0 en contenido y nombres tracked |
| Pruebas unitarias | 27, pasan |
| Cobertura histórica Gate 2 | 96% en `zankourialib` |
| Prueba de integración | Instalar, ejecutar, eliminar, reinstalar: pasó en local |
| Pruebas estáticas ISO | 10 con `SOURCE_DATE_EPOCH` y `ZANKOURIA_ISO`; sin variables 7 ejecutados + 3 omitidos; no integradas en CI |
| ISO de referencia ZK-040 | `out/iso/zankouria-linux-0.1.0-x86_64.iso` (1,3 GB; conservada localmente; no publicada) |
| SHA-256 ISO | `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122` |
| UUID Archiso | `2026-12-14-20-10-28-00` |
| BIOS QEMU | 7/7 Passed; BIOS normal y serial-debug revalidados en ISO ZK-040 |
| UEFI QEMU | Passed (CD-ROM y USB emulado; live con SDDM/KWin) |
| Hardware físico T480s HW-001 | VALIDATED para la unidad probada (USB directa y Ventoy; initramfs y KDE Plasma con tema Zankouria; idioma inglés) |
| Instalación a disco | Not Tested |
| CI remota | Workflow `ci` verde en merge PR #1, PR #2 y `main`; cubre validación/paquetes, no ISO/QEMU/estáticos/hardware |
| Separación de repositorios | Gates 0-3 aprobados históricamente con evidencia pendiente; ZK-001/ZK-006/ZK-007 PARTIAL |

## Evidencia ejecutada

- `python3 -m unittest discover -s tests/unit` (en `zankouria-packages`): 27 pruebas, exit 0.
- `tests/integration/run.sh`: instalación, ejecución, eliminación y reinstalación, exit 0.
- `scripts/test-iso.sh`: 7/7 Passed en QEMU BIOS con KVM.
- Capturas reales en `docs/screenshots/`: escritorio, Dolphin, Konsole, Ajustes y notificación.
- Captura QEMU/OVMF del escritorio principal KDE de la ISO corregida:
  `docs/assets/screenshots/zk040-qemu-kde-desktop.png` (2026-12-14, 1280x800, SHA-256
  `5784ea14437692f0d92ef4cd600ded14eb10aa386ce762c61ab83ea21e1870f7`).
- Validación física del propietario en ThinkPad T480s (2026-12-14): USB directa y Ventoy PASS,
  initramfs y KDE Plasma con tema Zankouria, idioma inglés; ISO `0c1f2724...`. No documentados:
  versión exacta de Ventoy, modo de firmware ni Secure Boot; aplica solo al T480s probado.
- Validación QEMU de la ISO corregida: BIOS normal, BIOS serial-debug, UEFI CD-ROM y UEFI USB
  emulado alcanzaron el entorno live con SDDM/KWin activos.
- Pruebas estáticas ISO: 10 casos requieren ejecutarse con
  `SOURCE_DATE_EPOCH=1797279028` y `ZANKOURIA_ISO=out/iso/zankouria-linux-0.1.0-x86_64.iso`:

  ```bash
  SOURCE_DATE_EPOCH=1797279028 \
  ZANKOURIA_ISO="out/iso/zankouria-linux-0.1.0-x86_64.iso" \
  python3 -m unittest discover -s tests/static -p 'test_*.py' -v
  ```

  Sin esas variables el resultado es 7 tests OK y 3 omitidos (no equivalente a 10); no están
  integrados en CI.
- Búsqueda del identificador provisional en archivos versionados: 0 resultados en contenido y
  nombres tracked.
- `out/repo/x86_64/zankouria.db.tar.zst` con firmas de paquetes y base de datos de desarrollo.
- La ISO final no tiene firma criptográfica propia; solo checksum.

Los logs y artefactos temporales de construcción, pruebas y captura (directorios temporales
bajo `~/.cache` y `/tmp` del proyecto) fueron eliminados durante la limpieza posterior al merge.
Los resultados están documentados en este repositorio, la ISO local y la captura versionada; los
logs originales ya no están disponibles.

## Gates de separación: estado histórico y evidencia pendiente

Los criterios y procedimientos normativos completos están en
[MILESTONES.md](MILESTONES.md), [IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md) y
[REPOSITORY_POLICY.md](REPOSITORY_POLICY.md). Las aprobaciones históricas no modifican esos
criterios.

| Gate | Estado histórico | Evidencia disponible | Pendiente de conservar/verificar |
|---|---|---|---|
| Gate 0 | Verificado | Autenticación, permisos y push dry-run en los tres remotos sin crear refs; dos cuentas bajo el mismo responsable | Sin re-ejecución necesaria |
| Gate 1 | Aprobado históricamente | Auditoría de solo lectura aprobada; inventarios 42/43/49/50 reconciliados según resultado histórico; workspace canónico; transferencia completa de `keyring`, `tools`, `core` y `tests/unit`; autoría, SSH y fast-forward verificados | Acta/informe detallado con mapeo completo de SHA, ramas, rutas y diferencias sin versionar en el repo; conservar/versionar (no invalida la aprobación histórica) |
| Gate 2 | Aprobado históricamente | `make check-deps` y `make deps`; `make validate`; build en copia aislada; 27 tests; cobertura 96% en `zankourialib` | El resumen no demuestra publicación SSH de packages/branding, prueba de `dependencies.lock` desde clon limpio, convivencia de firmas `release-branding` en DB `release-packages`, keyring certificado por raíz ni ausencia de `TrustAll`; no se redefinen los criterios del Gate |
| Gate 3 | Aprobado técnicamente con observaciones | Merge de PR #1 en main `e3d0647` (run `49343980322`, evento push, SUCCESS); PR #2 fusionado en `7091227` con runs `49406146301`/`49406186640`/`49463806331` SUCCESS | No existen tags de release; la validación completa de tres repositorios, artefactos, firmas y manifiesto no consta; conservar observaciones |

La aprobación histórica de Gates no equivale al cumplimiento de todos los criterios de
ZK-001/ZK-006 ni cierra M0. `ZK-006` permanece PARTIAL; `ZK-007` pendiente; el cierre formal
requiere aprobación del propietario.

## Estado de CI

| Nivel | Estado |
|---|---|
| Workflow configurado | `.github/workflows/ci.yml` |
| Merge de PR #1 en `main` (`e3d0647`), evento push | Run `49343980322`, SUCCESS |
| PR #2 push de rama (`a89b5e1`), evento push | Run `49406146301`, SUCCESS |
| PR #2 pull_request (`a89b5e1`) | Run `49406186640`, SUCCESS |
| Merge de PR #2 en `main` (`7091227`), evento push | Run `49463806331`, SUCCESS |
| Alcance del job `validate` | `make validate`, pruebas unitarias, cobertura, `make build-packages` y carga de artefactos de paquetes en contenedor Arch |
| Pruebas ISO/estáticas | `tests/static/test_iso_boot_entries.py` contiene 10 pruebas, pero no está enlazado en `Makefile` ni en el workflow actual; requieren `SOURCE_DATE_EPOCH`/`ZANKOURIA_ISO` (sin variables: 7 OK + 3 omitidos) |
| Pruebas QEMU BIOS/UEFI | Validación local separada documentada; no ejecutada por el workflow |
| Pruebas físicas | Validación manual del propietario en ThinkPad T480s; no certificada por CI |

El workflow actual no construye la ISO ni arranca QEMU, no ejecuta los tests estáticos, no
firma artefactos y no certifica el arranque BIOS/UEFI físico ni la reproducibilidad. La
evidencia de arranque y hardware es independiente de los checks de CI.

## Arquitectura de repositorios

Los tres repositorios están publicados y coordinados. `dependencies.lock` fija los commits de
packages y branding consumidos por Linux.

| Repositorio | Responsabilidad | Estado observado |
|---|---|---|
| `zankouria-linux` | Orquestación de construcción/chroot/ISO, `Makefile`, `scripts/build-packages.sh`, `scripts/iso-build-inner.sh`, arranque, release, docs de arquitectura, pruebas de sistema, CI de integración | Repo actual; `main` = `origin/main` = `7091227`; push por SSH alias `github-zankouria`, fetch HTTPS |
| `zankouria-packages` | PKGBUILDs, fuentes, metadatos y dependencias de paquetes, tests, claves, repo binario, snapshots, SBOM, CI de paquetes | Publicado; pin `de681ebb66205984c1d373472afc39f03efcb37a` en `dependencies.lock`; clon `deps/` limpio; CI propia verde en `main` (tests/cobertura/validación) |
| `zankouria-branding` | Activos originales, tema KDE, wallpapers, SDDM, PKGBUILDs de marca, documentación visual y validación de marca | Publicado; pin `c91df2d7b231b699eb3c52b51ef6dfe25606f5e6` en `dependencies.lock`; clon `deps/` limpio; CI propia verde en `main` (validación) |

`ZK-020` tiene orquestación primaria en `zankouria-linux` (scripts/build-packages.sh,
scripts/iso-build-inner.sh, Makefile y CI del sistema), con colaboración de
`zankouria-packages` (PKGBUILDs/dependencias) y `zankouria-branding` (paquetes de marca). No se
atribuyen a packages scripts que residen en Linux.

Observaciones de transporte: en `zankouria-linux` el remoto tiene fetch HTTPS y push SSH alias
`github-zankouria`; los clones fijados en `deps/` usan HTTPS. No existen tags de release en los
tres repositorios.

### Transferencia histórica verificada en Gate 1

- En `HEAD` del monorepo, `git ls-files packages/keyring packages/tools` está vacío: el commit
  `1970fc3` retiró ambas rutas al separar los repositorios.
- `deps/zankouria-packages` trackea 12 archivos en `packages/keyring` y `packages/tools`; su
  working tree está limpio.
- Los árboles Git coinciden entre commits equivalentes:

| Monorepo | Packages | Árbol keyring | Árbol tools |
|---|---|---|---|
| `aa06a80` | `341219f` | `c07a2d1` | `ed8f4fb` |
| `b4d1115` | `5796647` | `34a7013` | `12c8d33` |
| `1cd1fe5` | `a43403c` | `34a7013` | `d886c1f` |

- `de681eb` añade el shebang de bash a tres PKGBUILDs; se conserva sin sobrescribir.
- Transferencia de `packages/core` y `tests/unit`:

| Monorepo | Packages | Árbol `packages/core` | Árbol `tests/unit` |
|---|---|---|---|
| `85719bf` / `aa06a80` | `9f81171` / `341219f` | `6e9f8c1` | `95bafbd` |
| `b4d1115` | `5796647` | `d6e9a08` | `f54c8dc` |
| `1cd1fe5` | `a43403c` | `789e8c9` | `48021b4` |

- `deps/zankouria-packages` contiene cinco archivos trackeados en esas rutas: cuatro de
  `packages/core/zankouria-base` y `tests/unit/test_cli.py`. En el monorepo, `HEAD` no trackea
  ninguna de esas rutas; en disco queda `tests/unit/__pycache__` ignorado.
- `de681eb` deja `packages/core` en `0844c66` y mantiene `tests/unit` en `48021b4`.
- Conclusión: la transferencia es completa (`keyring`, `tools`, `core` y `tests/unit`); no se
  reimporta historia ya transferida. Si apareciera divergencia o pérdida potencial de historia:
  **STOP** y no se modifica el monorepo ni el repo público.
- Restos locales ignorados: un `.asc` de clave pública de desarrollo en `packages/keyring`
  (huella `967386063EEDA65EE59FE65C3DC1B8292B68E75F`), no privado y no usado como ancla de
  confianza, y `__pycache__` en `tools`/`tests`. El `.asc` no está en packages ni trackeado; se
  conserva la huella/procedencia y se excluye del contenido publicado. El detalle del acta de
  Gate 1 está pendiente de conservar/versionar.

### Workspace canónico

- Ruta: workspace local del propietario (ruta del equipo omitida); `git rev-parse --show-toplevel` coincide con la raíz del repositorio.
- Clones fijos: `deps/zankouria-packages` (`de681ebb`, detached, limpio) y
  `deps/zankouria-branding` (`c91df2d7`, detached, limpio).
- Identidad Git: configurada por el propietario (nombre y correos omitidos por privacidad); la
  configuración local usaba una identidad noreply de GitHub para la cuenta de autoría.
- Autoría: `Garnica1999` (ID público `19987006`) es autor de commits; la publicación puede
  hacerse por SSH como `Zankouria-Linux`. Se distinguen autor, committer y pusher.
- La rama local `zk-020/devtools-chroot` (`a89b5e1`) se conserva; fue integrada en `main` por
  PR #2. La rama remota homónima no aparece en `git ls-remote --heads origin` tras el merge.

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

No cubren: instalación a disco, primer arranque instalado, audio, red externa, rendimiento,
GPU ni Secure Boot. UEFI y validación física se documentan aparte. Las capturas de KDE se
obtuvieron aparte, con `spectacle`, y no forman parte del script de arranque.

### 27 pruebas unitarias

| Clase | Casos | Qué cubre |
|---|---|---|
| TestUtil | 6 | Lectura, os-release, ejecución, timeout, tamaños |
| TestSystem | 6 | CPU, memoria, sesión, pacman, GPUs, collect |
| TestRepo | 2 | parseo de pacman.conf y resumen de repo |
| TestDoctor | 5 | firmware, estados, formato, reporte |
| TestGPU | 2 | resumen con y sin NVIDIA |
| TestCLI | 6 | comandos, parser y despacho |

No cubren scripts de build, PKGBUILDs, ISO, Plasma, red ni instalación. Gate 2 registró 96% de
cobertura en `zankourialib`; el workflow de CI ejecuta `make test-coverage`. Los 10 tests
estáticos de arranque de ISO (`tests/static/test_iso_boot_entries.py`) requieren
`SOURCE_DATE_EPOCH=1797279028` y `ZANKOURIA_ISO=out/iso/zankouria-linux-0.1.0-x86_64.iso`;
sin variables son 7 OK + 3 omitidos y no están integrados en CI. El test de integración es
aparte y cubre instalar, ejecutar, eliminar y reinstalar base y CLI.

### Identidad

Comprobación sobre el árbol rastreado:

```bash
git grep -anIi '<identificador-anterior>'       # 0 resultados
git ls-files | grep -i '<identificador-anterior>' # 0 resultados
find out -iname '*<identificador-anterior>*'    # 0 resultados
```

El historial de Git conserva commits anteriores; el árbol actual no contiene el identificador.
La comprobación histórica de Gate 1 se hizo sobre los tres repositorios.

## Empaquetado y entorno de compilación

- Los seis paquetes propios se construyeron y validaron con clave de desarrollo.
- Gate 2 validó `make check-deps`/`make deps`, `make validate`, construcción en copia aislada,
  27 tests y cobertura de 96% en `zankourialib`.
- Exploración de ZK-020 (sin integración versionada completa): contenedor Arch, `devtools`
  `1.5.3-1`, `mkarchroot` y `makechrootpkg --syncdeps`; construcción de seis paquetes en dos
  ejecuciones y pruebas satisfactorias. Limitaciones: reproducibilidad binaria no demostrada,
  repositorios Arch rolling sin fijar a snapshots y solución no integrada en scripts/Makefile/CI.
- Responsabilidad ZK-020: orquestación primaria en `zankouria-linux`; colaboración con
  `zankouria-packages` (PKGBUILDs/dependencias) y `zankouria-branding` (paquetes de marca).
  `scripts/build-packages.sh` de Linux sigue usando `makepkg` en host; ZK-020 permanece PARTIAL.
- La reproducibilidad de paquetes (ZK-023) y de ISO (ZK-041) no está demostrada.

## Estado de la ISO y hardware

- ISO de referencia ZK-040 corregida: `out/iso/zankouria-linux-0.1.0-x86_64.iso`, SHA-256
  `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122`, UUID
  `2026-12-14-20-10-28-00`; sin firma criptográfica propia y no publicada.
- El Torito: BIOS `0x00` y UEFI `0xEF` sin emulación.
- QEMU: BIOS normal, BIOS serial-debug (`ttyS0 tty0`), UEFI CD-ROM y UEFI USB emulado alcanzaron
  el entorno live con SDDM/KWin activos. La captura versionada está en
  `docs/assets/screenshots/zk040-qemu-kde-desktop.png`.
- Hardware físico: ThinkPad T480s HW-001, USB directa y Ventoy PASS, KDE Plasma con tema
  Zankouria; validación acotada a la unidad probada. No documentados: versión exacta de Ventoy,
  modo de firmware, estado de Secure Boot y GPU por `lspci -nnk`.
- Instalación a disco, primer arranque instalado, filesystems ext4/Btrfs y compatibilidad en
  otro hardware físico siguen sin validar.

## Componentes

| Componente | Estado | Evidencia |
|---|---|---|
| Estructura del proyecto | COMPLETED | Makefile, paquetes, scripts, docs, tests |
| Rebranding textual | COMPLETED | 0 referencias al identificador anterior en tracked |
| Identidad visual | COMPLETED | SVG, 36 PNG, paleta y capturas |
| `zankouria-base` | COMPLETED | Paquete construido e instalado en live; fuente en packages externo |
| `zankouria-cli` | COMPLETED | 5 comandos; 27 pruebas |
| `zankouria-branding` | COMPLETED | Iconos, SDDM y logos; fuente en branding externo |
| `zankouria-wallpapers` | COMPLETED | 9 imágenes y metadata |
| `zankouria-kde-theme` | PARTIAL | Tema oscuro verificado; Global Theme no se aplica automáticamente |
| `zankouria-keyring` | PARTIAL | Solo clave de desarrollo |
| Repositorio local | PARTIAL | Firma dev; sin hosting ni mirrors de producción |
| Snapshot / manifiesto firmado | NOT STARTED | ZK-007/ZK-032 pendientes |
| ISO BIOS | COMPLETED | 7/7 Passed; BIOS normal/debug en QEMU |
| ISO UEFI | COMPLETED (validación acotada) | QEMU CD-ROM/USB y ThinkPad T480s físico; otros equipos no probados |
| Instalador | PARTIAL | `archinstall` incluido; sin prueba de instalación; Calamares fuera de 0.1 |
| Calamares | NOT STARTED | Experimental, fuera de 0.1 |
| Primer arranque instalado | NOT STARTED | Sin prueba |
| Sistema base instalado | NEEDS VALIDATION | Solo live |
| Seguridad de producción | NOT STARTED | Sin claves de producción, SBOM, Secure Boot ni escaneo |
| Reproducibilidad | NOT STARTED | Sin `makerepropkg` ni build reproducible |
| Separación de repositorios | PARTIAL | Tres repos publicados; Gates 0-3 aprobados históricamente con evidencia pendiente; ZK-001/ZK-006 PARTIAL; ZK-007 pendiente |
| CI/CD | PARTIAL | Workflow `ci` verde en PR/main para validación/paquetes; sin ISO/QEMU/estáticos/firma/reproducibilidad |
| Gobernanza | NOT STARTED | Sin CONTRIBUTING, GOVERNANCE ni CoC |
| Documentación fundacional | COMPLETED | 26 documentos en `docs/` |

## ADRs

| ADR | Decisión | Estado | Implementación |
|---|---|---|---|
| 0001 | Base Arch | Approved | Base funcional |
| 0002 | Repositorios por función | Approved | Parcial: solo repo local con clave dev |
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
| 0016 | Separación de repositorios | Approved | Repos publicados; Gates 0-3 aprobados históricamente; evidencia formal de ZK-006 pendiente; ZK-007 pendiente |
| 0017 | Alcance de 0.1 | Approved | `archinstall` referencia; Calamares fuera de 0.1 |
| 0018 | Custodia de claves y firma | Approved | Pendiente de ceremonia |

## Progreso por subsistema

El porcentaje es una estimación de alcance implementado y probado, no una media de líneas; se
conserva la estimación base sin recalcular el ponderado global.

| Subsistema | Progreso | Cálculo |
|---|---|---|
| Fundación y rebranding | 75% | Estructura, docs y assets completos; faltan gobernanza, lint y ZK-007 |
| Base | 50% | Live funcional; sistema instalado sin validar |
| Empaquetado | 45% | 6 paquetes; exploración ZK-020 parcial; sin integración versionada, SBOM ni reproducibilidad |
| Repositorios | 30% | Repo local firmado con clave dev; sin claves, mirrors ni snapshots de producción |
| ISO e instalador | 45% | BIOS/UEFI QEMU y T480s físico; hardware distinto no probado; ISO sin firma/reproducibilidad; instalación sin probar |
| KDE y branding | 70% | Tema oscuro y captura QEMU; SDDM, iconos y Global Theme parciales |
| CLI | 55% | 5 comandos y tests; falta `env`, `gpu detect` y repo de producción |
| Desarrollo | 0% | Sin perfil ni toolchain |
| AI/ML | 0% | Sin paquetes ni plantillas |
| GPU | 5% | Detección informativa; sin runtimes |
| Gaming | 0% | Sin paquetes |
| Seguridad | 20% | Firma dev; sin claves de producción, SBOM ni Secure Boot |
| CI/CD | 15% | Workflow escrito y verde para validación/paquetes; sin ISO/QEMU/firma/reproducibilidad |
| Comunidad | 10% | Documentación técnica; sin gobernanza pública |
| **Global ponderado** | **30%** | Media ponderada por milestones M0-M11 (estimación base sin recalcular) |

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
| Separación de repositorios y Gates 0-3 | No (aprobados históricamente; evidencia formal pendiente) | No |
| Evidencia formal de ZK-006 y tags/transporte de ZK-001 | Sí | No |
| Contrato de artefactos ZK-007 / manifiesto firmado | Sí | No |
| Build en chroot limpio ZK-020 (Linux + packages/branding) y reproducibilidad ZK-023/ZK-041 | Sí | No |
| Compatibilidad hardware fuera del T480s validado (ZK-049, M4) | Sí | No |
| Instalación ZK-048/ZK-010 | Sí | No |
| Claves y repo ZK-030/ZK-031 | Sí | No |
| Snapshot ZK-032 | Sí | No |
| Firma de ISO ZK-042 | Sí | No |
| CI de ISO/arranque ZK-152 | Sí para release verificada | No |
| Calamares ZK-043 | No si archinstall pasa | Sí |
| Perfiles futuros ZK-046 (AI/ML/Developer/Gaming/Full) | No | Sí (M5-M9) |
| NVIDIA 580 ZK-114 | No | Sí |
| Legal NVIDIA ZK-118 | No | Sí |
| GPU, AI/ML, gaming | No | Sí |
| Secure Boot ZK-050 | No | Sí |

## Instalador de referencia

0.1 usa `archinstall` como camino de referencia. Debe completar instalación offline en QCOW2
con NIC desconectada, primer arranque y validación del sistema. Calamares queda experimental,
fuera de 0.1 y no bloquea la release. Los perfiles futuros ZK-046 no bloquean 0.1. La opción
offline del instalador no sustituye la prueba con red desconectada.

## Decisiones y observaciones para el cierre

| Tema | Estado/Decisión |
|---|---|
| Código residual | `keyring`, `tools`, `core` y `tests/unit` ya transferidos; sin reimportar ni ejecutar `git-filter-repo`; restos ignorados solo se auditan |
| `.asc` residual | Clave pública de desarrollo, no privada; auditada por Gate 1 y excluida del contenido publicado; no se usa como ancla de confianza |
| Custodia | Raíz OpenPGP offline, dos backups cifrados separados, subclaves certificadas por la raíz, firma de producción fuera de CI (ZK-030/ZK-145) |
| CI | GitHub Actions hospedado para pruebas y builds; sin claves privadas; no certifica ISO/QEMU/estáticos/hardware; runners propios solo para hardware |
| UEFI | BIOS y UEFI bloqueantes; Secure Boot fuera de 0.1; QEMU no certifica hardware |
| Instalador | `archinstall` único de referencia; Calamares fuera de 0.1, experimental y sin desarrollo activo |
| Git | Gate 1 eligió rama/SHA por SHA completo, rutas, ramas, tags y ancestro; inventarios históricos 42/43/49/50 reconciliados según aprobación histórica |
| Transferencia | Historia ya transferida; Gate 2 documentó no-op. Cualquier extracción futura solo en clones temporales y con STOP ante divergencia |
| SSH | Remotos definitivos `git@github-zankouria:Zankouria-Linux/<repo>.git`; estado observado: push SSH alias en Linux, fetch HTTPS en Linux y clones HTTPS en `deps/`; sin tags de release |
| Publicación | Fast-forward obligatorio; sin nuevo repo, sin sobrescribir `main`, sin force-push |
| Gates | Gate 0 verificado; Gate 1/2 aprobados históricamente; Gate 3 aprobado técnicamente con observaciones; criterios formales restaurados en MILESTONES/IMPLEMENTATION_GUIDE/REPOSITORY_POLICY; evidencia pendiente de conservar/verificar |
| Documentación | Reconciliación documental en rama `docs/post-merge-status-reconciliation`; ZK-004 sigue PARTIAL por revisión final de consistencia documental |
| Inventarios | 42/43/49/50 reconciliados según resultado histórico de Gate 1; informe detallado sin versionar; commit actual `main` `7091227` con 55 commits alcanzables |
| CI remota | Ejecutada y verde en merge PR #1, PR #2 y `main`; no cubre ISO/QEMU/estáticos/firma/reproducibilidad |
| Firmas | `release-branding` y `release-packages` conviven en la misma DB; keyring de producción y verificación en CI pendientes (ZK-030/ZK-034); requisito formal de Gate 2 no se transfiere ni se elimina |
| Workspace | Workspace local del propietario (ruta del equipo omitida); un worktree; STOP si otro agente usa otro repo físico |
| Estimaciones | 0.1 directo 373-614 h; contingencia propia 208-404 h; envolvente 0.1 581-1018 h; Calamares aparte 56-88 h; envolvente con Calamares 637-1106 h |

## Deuda documental y seguimiento

- `docs/AUDIT.md` es una auditoría histórica fechada en `feature/zankouria-rebrand`; se
  conserva sin reescribir.
- `docs/DECISIONS.md` conserva las ADRs aprobadas; la nota de estado posterior no modifica
  decisiones. Cualquier cambio de ADR requiere proceso formal separado.
- `ZK-004` sigue PARTIAL por revisión final de consistencia documental; este documento y la
  rama de reconciliación corrigen los estados de tareas, Gates e hitos sin borrar registros de
  auditoría.

## Registro histórico de auditoría

La información siguiente preserva el estado y las auditorías previas al PR #2 tal como estaban
documentadas en la base `7091227`. No describe el estado actual; se conserva para trazabilidad.

### Estado histórico al 2026-12-14

- Última auditoría histórica: 2026-12-14. Rama de trabajo: `zk-020/devtools-chroot`, HEAD
  `e3d06472601ccbe6f137d732809233c63dd74667`; `main` no se modificó en esa fotografía. Había
  cambios locales sin commit; ese documento histórico no reconciliaba Git.
- Fuentes: workspace, Git, pruebas ejecutadas, ISO construida, capturas y grafo de código.
- Repositorio principal: `zankouria-linux`. Rama canónica histórica `main`:
  `e3d06472601ccbe6f137d732809233c63dd74667`, merge del PR #1 (`Merge pull request #1 from
  Zankouria-Linux/gate3/publish-zankouria-linux-d8820af`).
- Workspace histórico: workspace local del propietario (ruta omitida); rama activa
  `zk-020/devtools-chroot`; HEAD `e3d06472601ccbe6f137d732809233c63dd74667`; existían
  modificaciones locales sin staging. Los clones `deps/zankouria-packages` (`de681ebb`,
  detached, 8 commits) y `deps/zankouria-branding` (`c91df2d7`, detached, 9 commits) eran
  dependencias publicadas, no el workspace del agente principal.
- Fotografía histórica: el working tree contenía cambios locales y untracked de tareas previas
  y ZK-040; no se realizaron commits, merges ni pushes durante esa actualización.

### Transporte SSH y remoto principal (histórico)

- Remoto histórico de Linux: HTTPS `https://github.com/Zankouria-Linux/zankouria-linux.git`; se
  registró como pendiente de cambiar al alias SSH antes de publicar.
- Alias `github-zankouria` configurado para autenticación SSH con GitHub mediante una clave
  ED25519 dedicada; se omiten las rutas locales de configuración.
- Clave pública ED25519: fingerprint público
  `SHA256:/ZQHJmZz6yzVHOq+U5LW2M74KN8f84/uKzAzs3WWttI`, etiqueta `zankouria-linux`.
  `ssh -T` autenticó como `Zankouria-Linux`.
- `git ls-remote` histórico por SSH con el alias accedió a los tres repositorios: Linux
  `26f2057`, packages `de681ebb`, branding `c91df2d7`.
- Identidad Git global y local del propietario configuradas (nombre y correos omitidos por
  privacidad); la configuración local usaba un correo noreply de GitHub. No se modifica ninguna.

### Autoría, commit y push (histórico)

- Cuenta GitHub de autoría: login público `Garnica1999`, ID público `19987006` (nombre civil y
  correo local omitidos por privacidad). La identidad local usaba el correo noreply de GitHub
  asociado a la cuenta.
- Se distinguían autor, committer y pusher. Los cambios de Garnica1999 podían quedar atribuidos
  a Garnica1999; el push por SSH se autenticaba como `Zankouria-Linux`, sin exigir que
  `.author.login` coincidiera con la cuenta SSH de publicación.
- Gate 0 observó dos cuentas autenticadas en GitHub (cuenta personal de autoría y cuenta de
  publicación/organización); se verificaron los permisos necesarios y el push dry-run confirmó
  permiso en los tres remotos sin crear ramas ni tags. No se publican los scopes detallados de
  los tokens.
- `origin/main` histórico = `26f2057228d20a133c823343523d0789abebd7ee` = `main` local en
  `26f2057`; no había commits remotos ausentes ni commits locales publicados (solo cambios sin
  commit). Antes de publicar se exigía repetir `ls-remote` tras el commit y confirmar
  fast-forward; STOP ante divergencia. No se crea otro repositorio, no se sobrescribe `main` y
  no se usa force-push.

### Discrepancias observadas para Gate 1 (histórico)

Se conservan como registro de la auditoría previa a la publicación; no son el estado actual:

1. `zankouria-linux` tenía remoto `origin` en HTTPS; la arquitectura exigía SSH con alias
   `github-zankouria`.
2. Los ocho documentos modificados aún no estaban en el SHA `26f2057`; el commit debía crearse
   tras la aprobación de Garnica1999.
3. `packages/keyring` y `packages/tools` ya no estaban trackeados en `HEAD`; los árboles
   confirmaban la transferencia de historia; solo quedaban restos ignorados.
4. El `.asc` residual era clave pública de desarrollo, huella
   `967386063EEDA65EE59FE65C3DC1B8292B68E75F`, ignorada por Git, no material privado ni ancla
   de confianza; Gate 1 debía buscar artefactos históricos firmados con ella y archivarla como
   NO CONFIABLE o excluirla de producción.
5. El workflow de CI se había actualizado para descargar dependencias fijadas; no había
   evidencia de ejecución remota en esa fotografía; se exigía en Gate 3.
6. Los inventarios 42/43/49 seguían pendientes de reconciliación en Gate 1 por SHA completo,
   ramas y ancestros; los conteos no eran criterio.
7. `origin/main` coincidía con `main` en `26f2057`; las ramas heredadas locales no estaban
   publicadas y no eran candidatas sin reconciliación de ancestro.
8. La identidad Git global era distinta del override local con correo noreply de GitHub;
   Gate 1 lo registró sin cambiarlo (valores personales omitidos por privacidad).

## Conclusión

El proyecto tiene una base técnica real y una identidad coherente. El PR #2 integró las
correcciones BIOS/UEFI, la captura KDE y el registro de validación física acotada del T480s.
Los Gates 0-3 cuentan con aprobación histórica (Gate 3 técnicamente, con observaciones), pero la
evidencia formal detallada está pendiente de conservar/verificar; ZK-001 y ZK-006 permanecen
PARTIAL, y ZK-007 sigue pendiente. El siguiente cuello de botella técnico es cerrar la evidencia
pendiente de ZK-006/ZK-007 y el contrato de artefactos, seguido del build en chroot limpio
ZK-020 (orquestado en `zankouria-linux` con colaboración de packages/branding) y su integración
en CI ZK-021; la instalación offline con `archinstall`, ZK-049 y el primer arranque siguen
pendientes para 0.1. El backlog está en [TASK_BACKLOG.md](TASK_BACKLOG.md) y los hitos en
[MILESTONES.md](MILESTONES.md).
