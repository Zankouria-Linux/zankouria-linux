# Estado del proyecto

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

Actualizado: 2026-12-29 (reconciliación documental post-fusión; las secciones históricas se
conservan etiquetadas al final).

Estado de referencia verificado:

- `zankouria-linux` `main`: `14f822a61aa301d198d58f95066ddbd00c6fd7c2`; `zankouria-packages`
  `main`: `deec668d19775bfd3280bd5792daf405415279e2`; `zankouria-branding` `main`:
  `cdc6cde316c9371fb8bc1df8c8d1be3fed9524e6`. CI hosted de `main` en verde en los tres
  repositorios.
- **PRs del ciclo fusionadas:** #22–#31 en packages y #32–#33 en linux (12/12 **MERGED**;
  autoría `Garnica1999`, fusionadas por `Zankouria-Linux`); **0 PRs abiertas**. La PR #31
  antigua de linux sigue cerrada sin merge y no se reabre.
- `dependencies.lock` (H-01): baseline de `main` con packages
  `5ea69455d2b12e06dc7cd2cdbc0d6fbdeb517785` (**H-01 abierta**) y branding `cdc6cde3…`
  (coincide); la rama de resync `next/lock-resync` fija packages `deec668d…` (H-01 resuelta en
  esa rama, pendiente de publicar/fusionar). Si el árbol actual ya contiene `deec668d…` en
  `dependencies.lock`, el resync está aplicado en ese árbol y `5ea69455…` es solo el baseline
  previo de `main`.
- **0.1 no está finalizada**, **release 0.1 NO-GO por C-01** (cadena de confianza de
  producción ausente) y **M-04 residual en seguimiento** (esta reconciliación actualiza los
  docs de producto; quedan residuales en docs de perfiles/license-audit/CLI y en el snapshot
  de perfiles). Los registros históricos de PR #1/#2 se conservan en las secciones siguientes.

## Resumen ejecutivo

Zankouria Linux existe como alfa interno arrancable en BIOS y UEFI, con identidad propia
(paleta canónica Zankou sin amarillo/dorado), nueve paquetes propios (seis de
`zankouria-packages` —base, keyring, CLI, profiles, Calamares y configuración Calamares— y tres
de `zankouria-branding`), repositorio local firmado con clave de desarrollo, CLI funcional,
KDE Plasma con tema oscuro verificado y documentación de producto. No es una distribución
instalable validada ni una release pública: UEFI está validado en QEMU (CD-ROM y USB) y en el
ThinkPad T480s probado (USB directa y Ventoy); otro hardware físico no está probado.

Las 12 PRs del ciclo (#22–#33) se fusionaron en `main` (packages #22–#31, linux #32–#33) con
0 abiertas; el CI hosted de `main` está en verde. `dependencies.lock` (H-01): baseline de
`main` en packages `5ea69455…` frente a packages main `deec668d…`, con resync propuesto en la
rama `next/lock-resync` (`deec668d…`; H-01 resuelta en esa rama, pendiente de
publicar/fusionar). Si el árbol actual ya contiene `deec668d…` en `dependencies.lock`, el
resync está aplicado en ese árbol y `5ea69455…` es solo el baseline previo de `main`. La
evidencia QEMU experimental **4/4** (BIOS/UEFI con Archinstall
4.5 y Calamares 3.4.3: instalación, primer arranque, SDDM/KDE, Welcome y CLI) pertenece al
ciclo previo sobre una ISO experimental no pública, no a una validación post-fusión. En el
ciclo post-fusión no se generó ISO nueva: el build oficial queda bloqueado fail-closed antes
de Docker por INC-04-01 (el conjunto esperado en linux main no incluye `hardware-probe` de
packages main), junto con INC-04-02..04; la validación QEMU post-fusión no se ejecutó
(BLOCKED) y la ISO histórica `0c1f2724…` se conserva como rollback experimental/no-release.
Archinstall 4.5 es la ruta de instalación de referencia y Calamares 3.4.3 está integrado como
ruta gráfica experimental (`zankouria-calamares` 3.4.3-1 con `provides=('calamares')` y
`zankouria-calamares-config`); ninguno se declara único. No hay validación funcional completa
en hardware físico ni release firmada; el release 0.1 es **NO-GO por C-01**. El contrato
experimental de perfiles v1.0 y su catálogo verificado
se instalan en `/usr/share/zankouria/profiles/`, con perfiles opcionales (Development, AI/ML,
Data Engineering, Local LLM, Gaming) y add-ons GPU separados; la CLI `zankouria` implementa
`welcome`, `profile list/show/check/plan/install/installed` (alias temporal `profile apply`),
`doctor`, `system info`, `gpu info` y `repo status`, con estado en
`/var/lib/zankouria/profiles/state.json` y selección pendiente en
`/etc/zankouria/profile-selection.json`. No hay stacks GPU/AI/ML/gaming instalados por defecto
ni drivers propietarios automáticos.

Los Gates 0-3 tienen aprobación histórica (Gate 3 técnicamente, con observaciones), pero la
evidencia formal detallada de Gate 1/2/3 está pendiente de conservar/verificar. Por ello
ZK-001, ZK-006, ZK-007 y ZK-020 permanecen `PARTIAL`; M0 no está cerrado.

| Indicador | Valor (2026-12-29) |
|---|---|
| Mains de referencia | linux `14f822a6`; packages `deec668d`; branding `cdc6cde3` (lock H-01: baseline main `5ea69455` abierto; resync `deec668d` en rama `next/lock-resync`, o aplicado si el árbol ya lo contiene) |
| PRs del ciclo | 12 fusionadas: #22–#31 packages y #32–#33 linux (autoras `Garnica1999`, fusionadas por `Zankouria-Linux`); 0 abiertas |
| Paquetes propios | 9 del build: `zankouria-base`, `zankouria-keyring`, `zankouria-cli`, `zankouria-profiles`, `zankouria-calamares`, `zankouria-calamares-config` (packages) + `zankouria-branding`, `zankouria-wallpapers`, `zankouria-kde-theme` (branding); packages main añade tooling experimental `license-audit` y `hardware-probe` (PRs #30/#31 fusionadas) |
| Instaladores | Archinstall 4.5 (referencia) y Calamares 3.4.3 experimental; evidencia QEMU 4/4 BIOS/UEFI del ciclo previo en ISO experimental no pública; QEMU post-fusión BLOCKED; release NO-GO por C-01 |
| Perfiles | Contrato v1.0 instalado en `/usr/share/zankouria/profiles/`; Base + 5 perfiles opcionales + 3 add-ons GPU; catálogo verificado de 254 paquetes |
| ADRs | 18: 13 Approved, 5 Pending |
| Referencias al identificador anterior | 0 en contenido y nombres tracked |
| Pruebas | Unitarias de CLI y contratos hosted-safe (`make test`/`make test-ci`); sin QEMU ni instalación a disco como prueba CI |
| ISO histórica experimental de referencia/rollback ZK-040 | `out/iso/zankouria-linux-0.1.0-x86_64.iso` (no publicada, sin firma ni reproducibilidad); en el ciclo post-fusión no se generó ISO nueva (build bloqueado fail-closed INC-04-01..04) |
| SHA-256 ISO histórica | `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122` |
| BIOS/UEFI QEMU live | Validados en ISO histórica ZK-040 (BIOS normal/serial-debug; UEFI CD-ROM/USB; live con SDDM/KWin); QEMU post-fusión no ejecutado |
| Hardware físico T480s HW-001 | VALIDATED para la unidad probada (USB directa y Ventoy; KDE Plasma con tema Zankouria) sobre ISO `0c1f2724…` |
| Instalación a disco / primer arranque instalado | QEMU 4/4 experimental del ciclo previo (BIOS/UEFI Archinstall 4.5/Calamares 3.4.3: instalación, primer arranque, SDDM/KDE, Welcome, CLI) en ISO experimental no pública; QEMU post-fusión BLOCKED; hardware físico y release de producción no validados |
| CI hosted | `make test` cubre unitarias y contratos hosted-safe (builder, snapshot, estáticos ISO, ZK-032 y `tests/ci`); no construye ISO, no QEMU, no firma |
| Separación de repositorios | Gates 0-3 aprobados históricamente con evidencia pendiente; ZK-001/ZK-006/ZK-007/ZK-020 PARTIAL |
| Release 0.1 | **NO-GO por C-01** (cadena de confianza de producción ausente: keyring dev `SKIP`, sin claves/firma/repo de producción); 0.1 no finalizada |
| Bloqueos/riesgos abiertos | C-01 (release NO-GO); H-01 (baseline main con `5ea69455`; resync `deec668d` en rama `next/lock-resync` pendiente de publicar/fusionar, o aplicado si el árbol ya lo contiene); INC-04-01..04 (build ISO post-fusión bloqueado; sin ISO nueva); M-04 residual en docs fuera de esta reconciliación (perfiles/license-audit/CLI/snapshot); M-11/L-14 licencias/firmware/SBOM en seguimiento; hardware físico no validado funcionalmente |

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
- R2 final del ciclo previo (2026-12-18): 12 PRs abiertas entonces; suites combinadas
  reproducidas (packages 197 unitarias / 283 CI; linux 178 CI; snapshot 133 archivos byte a
  byte); evidencia QEMU experimental 4/4 BIOS/UEFI Archinstall/Calamares con Welcome/sentinel
  y limpieza L-04. Evaluación R2: producto/técnica APTO CONDICIONADO, release 0.1 NO APTO por
  C-01.
- Verificación post-fusión (2026-12-29): las 12 PRs #22–#33 están MERGED (0 abiertas) y los
  CI de `main` están en verde; `dependencies.lock` (H-01) parte del baseline `5ea69455…` en
  `main` y la rama `next/lock-resync` fija `deec668d…` (H-01 resuelta en esa rama o aplicada si
  el árbol actual ya contiene `deec668d…`); el build ISO/packages post-fusión queda bloqueado fail-closed
  antes de Docker por INC-04-01 (y INC-04-02..04) y no se generó ISO nueva ni se ejecutó QEMU
  post-fusión (BLOCKED); ISO histórica `0c1f2724…` intacta como rollback.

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
| Alcance actual del CI hosted | `make check-deps deps`, `make validate`, `make test` (unitarias + contratos hosted-safe: builder, snapshot, estáticos ISO, ZK-032, `tests/ci`) y `make test-coverage`; sin builds reales ni publicación |
| Pruebas ISO/estáticas | `tests/static/test_iso_boot_entries.py` (10 pruebas) se ejecuta en `make test-static`/`make test`; requiere perfil releng de archiso y `SOURCE_DATE_EPOCH`/`ZANKOURIA_ISO` para las 3 que inspeccionan ISO (sin variables: 7 OK + 3 omitidos) |
| Pruebas QEMU BIOS/UEFI | Validación local separada documentada; no ejecutada por el workflow |
| Pruebas físicas | Validación manual del propietario en ThinkPad T480s; no certificada por CI |

El workflow actual no construye la ISO ni arranca QEMU, no firma artefactos y no certifica
el arranque BIOS/UEFI físico ni la reproducibilidad. La evidencia de arranque y hardware es
independiente de los checks de CI.

## Arquitectura de repositorios

Los tres repositorios están publicados y coordinados. `dependencies.lock` fija los commits de
packages y branding consumidos por Linux.

| Repositorio | Responsabilidad | Estado observado |
|---|---|---|
| `zankouria-linux` | Orquestación de construcción/chroot/ISO, `Makefile`, `scripts/build-packages.sh`, `scripts/iso-build-inner.sh`, arranque, release, docs de arquitectura, pruebas de sistema, CI de integración | Repo actual; `main` `14f822a61aa301d198d58f95066ddbd00c6fd7c2` (post-fusión #32/#33), CI verde; push por SSH alias `github-zankouria`, fetch HTTPS |
| `zankouria-packages` | PKGBUILDs, fuentes, metadatos y dependencias de paquetes, tests, claves, repo binario, snapshots, SBOM, CI de paquetes | Publicado; `main` `deec668d19775bfd3280bd5792daf405415279e2` (post-fusión #22–#31), CI verde; lock H-01: baseline main `5ea69455…`, resync `deec668d…` en rama o aplicado si el árbol lo contiene |
| `zankouria-branding` | Activos originales, tema KDE, wallpapers, SDDM, PKGBUILDs de marca, documentación visual y validación de marca | Publicado; `main` `cdc6cde316c9371fb8bc1df8c8d1be3fed9524e6`, CI verde; coincide con el lock |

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
- Clones fijos: con el baseline de `main`, `dependencies.lock` fija
  `deps/zankouria-packages` (`5ea69455`, pin desactualizado H-01) y `deps/zankouria-branding`
  (`cdc6cde3`); con el resync `next/lock-resync` aplicado, packages pasa a `deec668d`. Si el
  árbol actual ya contiene `deec668d…` en `dependencies.lock`, ese es el pin vigente y
  `5ea69455…` es solo el baseline previo. Los registros de `de681ebb`/`c91df2d7` en las
  secciones siguientes son hitos históricos.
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

- Los nueve paquetes propios (seis de packages y tres de branding) se construyen con clave de desarrollo; no hay firmas ni repo de producción.
- Gate 2 validó `make check-deps`/`make deps`, `make validate`, construcción en copia aislada,
  27 tests y cobertura de 96% en `zankourialib`.
- Exploración de ZK-020 (sin integración versionada completa): contenedor Arch, `devtools`
  `1.5.3-1`, `mkarchroot` y `makechrootpkg --syncdeps`; construcción de paquetes en dos
  ejecuciones y pruebas satisfactorias (seis en el registro histórico; el conjunto actual del
  builder es de nueve). Limitaciones: reproducibilidad binaria no demostrada,
  repositorios Arch rolling sin fijar a snapshots y solución no integrada en scripts/Makefile/CI.
- Responsabilidad ZK-020: orquestación primaria en `zankouria-linux`; colaboración con
  `zankouria-packages` (PKGBUILDs/dependencias) y `zankouria-branding` (paquetes de marca).
  `scripts/build-packages.sh` de Linux sigue usando `makepkg` en host; ZK-020 permanece PARTIAL.
- La reproducibilidad de paquetes (ZK-023) y de ISO (ZK-041) no está demostrada.

## Estado de la ISO y hardware

- ISO histórica experimental de referencia/rollback ZK-040:
  `out/iso/zankouria-linux-0.1.0-x86_64.iso`, SHA-256
  `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122`, UUID
  `2026-12-14-20-10-28-00`; sin firma criptográfica propia y no publicada. Se conserva intacta
  como rollback histórico; no es una ISO post-fusión.
- El Torito: BIOS `0x00` y UEFI `0xEF` sin emulación.
- QEMU sobre la ISO histórica: BIOS normal, BIOS serial-debug (`ttyS0 tty0`), UEFI CD-ROM y
  UEFI USB emulado alcanzaron el entorno live con SDDM/KWin activos. La captura versionada está
  en `docs/assets/screenshots/zk040-qemu-kde-desktop.png`.
- Ciclo post-fusión (2026-12-29): **no se generó ISO nueva** (build bloqueado fail-closed antes
  de Docker por INC-04-01 y por INC-04-02..04: snapshot sin deps Calamares, clave PGP upstream
  de Calamares ausente y rolling sin python3) y la **validación QEMU post-fusión no se ejecutó
  (BLOCKED)**. La matriz BIOS/UEFI × Archinstall/Calamares sobre la ISO nueva queda NO
  EJECUTADA; la evidencia QEMU 4/4 citada corresponde al ciclo previo sobre ISO experimental no
  pública.
- Hardware físico: ThinkPad T480s HW-001, USB directa y Ventoy PASS, KDE Plasma con tema
  Zankouria; validación acotada a la unidad probada sobre la ISO histórica `0c1f2724…`. No
  documentados: versión exacta de Ventoy, modo de firmware, estado de Secure Boot y GPU por
  `lspci -nnk`; la validación funcional completa de GPU/Wi-Fi/BT/microcódigo en hardware físico
  no está realizada.
- Instalación a disco en hardware físico, filesystems ext4/Btrfs y compatibilidad en otro
  hardware físico siguen sin validar; la instalación a disco en QEMU solo tiene evidencia
  experimental del ciclo previo, no post-fusión.

## Componentes

| Componente | Estado | Evidencia |
|---|---|---|
| Estructura del proyecto | COMPLETED | Makefile, paquetes, scripts, docs, tests |
| Rebranding textual | COMPLETED | 0 referencias al identificador anterior en tracked |
| Identidad visual | COMPLETED | SVG, 36 PNG, paleta y capturas |
| `zankouria-base` | COMPLETED | Paquete 0.1.0-2 con hardware base y helpers de microcódigo; fuente en packages |
| `zankouria-cli` | COMPLETED (mejoras fusionadas en PRs #22/#23) | Comandos `welcome`, `profile list/show/check/plan/install/installed` (alias temporal `profile apply`), `doctor [--json]`, `system info`, `gpu info`, `repo status`; manejo SIGINT/SIGTERM y sentinel Welcome estricto en PR #22; diagnóstico ampliado en PR #23 |
| `zankouria-profiles` | COMPLETED (snapshot final en PR #23 fusionada) | Catálogo verificado (254 paquetes), schema, manifiestos, validador central y snapshot combinado de 133 archivos con perfiles/workflows de PRs #24–#28 fusionadas |
| `zankouria-calamares` / `zankouria-calamares-config` | COMPLETED experimental | Calamares 3.4.3-1 `provides=('calamares')` y configuración `/etc/calamares`; ruta gráfica experimental |
| `zankouria-branding` | COMPLETED | Iconos, SDDM y logos; fuente en branding externo |
| `zankouria-wallpapers` | COMPLETED | 9 imágenes y metadata |
| `zankouria-kde-theme` | PARTIAL | Esquemas Dark/Light y tema global; tema oscuro verificado; Global Theme no se aplica automáticamente |
| `zankouria-keyring` | PARTIAL | Solo clave de desarrollo |
| Repositorio local | PARTIAL | Firma dev; sin hosting ni mirrors de producción |
| Snapshot / manifiesto firmado | NOT STARTED | ZK-007/ZK-032 pendientes |
| ISO BIOS | COMPLETED | 7/7 Passed; BIOS normal/debug en QEMU |
| ISO UEFI | COMPLETED (validación acotada) | QEMU CD-ROM/USB y ThinkPad T480s físico; otros equipos no probados |
| Instaladores | PARTIAL (experimental) | Archinstall 4.5 (referencia) y Calamares 3.4.3 (experimental) integrados; evidencia QEMU 4/4 BIOS/UEFI del ciclo previo (instalación/primer arranque/Welcome/CLI) en ISO experimental no pública; QEMU post-fusión BLOCKED; pendiente release firmada |
| Primer arranque instalado | VALIDATED en QEMU experimental (ciclo previo) | 4/4 escenarios BIOS/UEFI del ciclo previo con SDDM/KDE/Welcome/sentinel/CLI sobre ISO experimental no pública; QEMU post-fusión no ejecutado; hardware físico no validado |
| Sistema base instalado | PARTIAL | Live y sistema instalado en QEMU 4/4 experimental del ciclo previo; QEMU post-fusión BLOCKED; hardware físico y release de producción pendientes (C-01) |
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
| 0017 | Alcance de 0.1 | Approved | ADR no modificada; `archinstall` es referencia y Calamares queda integrado como ruta experimental sin declarar 0.1 finalizada |
| 0018 | Custodia de claves y firma | Approved | Pendiente de ceremonia |

## Progreso por subsistema

El porcentaje es una estimación de alcance implementado y probado, no una media de líneas; se
conserva la estimación base sin recalcular el ponderado global.

| Subsistema | Progreso | Cálculo |
|---|---|---|
| Fundación y rebranding | 75% | Estructura, docs y assets completos; faltan gobernanza, lint y ZK-007 |
| Base | 65% | Live funcional y sistema instalado validado en QEMU 4/4 experimental del ciclo previo; QEMU post-fusión BLOCKED; hardware físico y release pendientes |
| Empaquetado | 55% | 9 paquetes del build (packages + branding) y tooling experimental en packages main; builder en chroot limpio documentado con bloqueo post-fusión INC-04-01; sin SBOM formal ni reproducibilidad |
| Repositorios | 30% | Repo local firmado con clave dev; sin claves, mirrors ni snapshots de producción |
| ISO e instalador | 65% | BIOS/UEFI live y T480s físico sobre ISO histórica; QEMU 4/4 experimental del ciclo previo con Archinstall/Calamares (instalación/primer arranque/Welcome); ciclo post-fusión sin ISO nueva (INC-04-01..04) y QEMU BLOCKED; hardware distinto no probado; ISO sin firma/reproducibilidad; release NO-GO C-01 |
| KDE y branding | 70% | Tema oscuro y captura QEMU; SDDM, iconos y Global Theme parciales |
| CLI | 70% | `welcome`, `profile list/show/check/plan/install/installed`, `doctor`, `system info`, `gpu info`, `repo status` y tests; faltan `env`, `gpu detect` y repo de producción |
| Desarrollo | 15% | Perfil experimental y catálogo en `/usr/share/zankouria/profiles/`; toolchain instalable por la CLI |
| AI/ML | 15% | Perfil experimental y catálogo; sin plantillas/workflows verificados ni frameworks instalados por defecto |
| GPU | 5% | Detección informativa; sin runtimes |
| Gaming | 15% | Perfil experimental y catálogo; multilib explícito; sin validación en hardware real |
| Seguridad | 20% | Firma dev; sin claves de producción, SBOM ni Secure Boot |
| CI/CD | 15% | Workflow escrito y verde para validación/paquetes; sin ISO/QEMU/firma/reproducibilidad |
| Comunidad | 10% | Documentación técnica; sin gobernanza pública |
| **Global ponderado** | **30%** | Media ponderada por milestones M0-M11 (estimación base sin recalcular) |

## Estimaciones

- 1129-1918 h: las 93 tareas de toda la hoja de ruta, no M0-M4.
- 373-614 h: trabajo directo de 0.1 con `archinstall`, sin Calamares.
- 208-404 h: contingencia propia de 0.1 (integración/QEMU, hardware/UEFI, revisión y claves).
- 581-1018 h: envolvente de 0.1 (trabajo directo + contingencia propia).
- 56-88 h: Calamares experimental, presupuesto histórico separado (hoy integrado como ruta experimental).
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

## Instaladores

Archinstall 4.5 es la ruta de referencia y Calamares 3.4.3 está integrado como ruta gráfica
experimental con `zankouria-calamares` (3.4.3-1, `provides=('calamares')`) y
`zankouria-calamares-config`; ninguno se declara único. La evidencia QEMU experimental del
ciclo previo cubre 4/4 escenarios BIOS/UEFI (Archinstall 4.5 y Calamares 3.4.3: instalación,
primer arranque, SDDM/KDE, Welcome/sentinel y CLI sobre ISO experimental no pública), con
matriz de diferencias justificadas sin declarar paridad total; en el ciclo post-fusión no se
generó ISO nueva (INC-04-01..04) y la validación QEMU post-fusión no se ejecutó (BLOCKED). Los
perfiles v1.0 existen como contrato experimental y catálogo instalado; los perfiles y add-ons
GPU no se instalan automáticamente. No hay validación funcional completa en hardware físico ni
release firmada; release 0.1 **NO-GO por C-01** y 0.1 no se declara finalizada.
## Decisiones y observaciones para el cierre

| Tema | Estado/Decisión |
|---|---|
| Código residual | `keyring`, `tools`, `core` y `tests/unit` ya transferidos; sin reimportar ni ejecutar `git-filter-repo`; restos ignorados solo se auditan |
| `.asc` residual | Clave pública de desarrollo, no privada; auditada por Gate 1 y excluida del contenido publicado; no se usa como ancla de confianza |
| Custodia | Raíz OpenPGP offline, dos backups cifrados separados, subclaves certificadas por la raíz, firma de producción fuera de CI (ZK-030/ZK-145) |
| CI | GitHub Actions hospedado para pruebas y builds; sin claves privadas; no certifica ISO/QEMU/estáticos/hardware; runners propios solo para hardware |
| UEFI | BIOS y UEFI bloqueantes; Secure Boot fuera de 0.1; QEMU no certifica hardware |
| Instaladores | Archinstall 4.5 es la ruta de referencia; Calamares 3.4.3 integrado como ruta gráfica experimental (`zankouria-calamares`/`zankouria-calamares-config`); evidencia QEMU experimental 4/4 BIOS/UEFI del ciclo previo sobre ISO no pública; ciclo post-fusión sin ISO nueva ni QEMU (BLOCKED); ninguno declarado único; release 0.1 NO-GO por C-01 y 0.1 no finalizada |
| Git | Gate 1 eligió rama/SHA por SHA completo, rutas, ramas, tags y ancestro; inventarios históricos 42/43/49/50 reconciliados según aprobación histórica |
| Transferencia | Historia ya transferida; Gate 2 documentó no-op. Cualquier extracción futura solo en clones temporales y con STOP ante divergencia |
| SSH | Remotos definitivos `git@github-zankouria:Zankouria-Linux/<repo>.git`; estado observado: push SSH alias en Linux, fetch HTTPS en Linux y clones HTTPS en `deps/`; sin tags de release |
| Publicación | Fast-forward obligatorio; sin nuevo repo, sin sobrescribir `main`, sin force-push |
| Gates | Gate 0 verificado; Gate 1/2 aprobados históricamente; Gate 3 aprobado técnicamente con observaciones; criterios formales restaurados en MILESTONES/IMPLEMENTATION_GUIDE/REPOSITORY_POLICY; evidencia pendiente de conservar/verificar |
| Documentación | Docs de producto reconciliados con el estado post-fusión (2026-12-29): PRs #22–#33 MERGED, 0 abiertas, mains post-fusión, H-01 condicional según el lock presente (baseline `5ea69455` o resync `deec668d`), build/QEMU bloqueados y política FOSS Base con excepción M-11 (firmware/microcódigo); paleta canónica Zankou; test `test_docs_consistency` valida el estado real; residuales M-04 en docs de perfiles/license-audit/CLI/snapshot quedan en seguimiento; ZK-004 sigue PARTIAL |
| Inventarios | 42/43/49/50 reconciliados según resultado histórico de Gate 1; informe detallado sin versionar; estado de referencia `main` `14f822a6` (2026-12-29) |
| CI remota | Ejecutada y verde en merge PR #1, PR #2 y `main` (incluidos los mains post-fusión); no cubre ISO/QEMU/estáticos/firma/reproducibilidad |
| Firmas | `release-branding` y `release-packages` conviven en la misma DB; keyring de producción y verificación en CI pendientes (ZK-030/ZK-034); requisito formal de Gate 2 no se transfiere ni se elimina |
| Workspace | Workspace local del propietario (ruta del equipo omitida); un worktree; STOP si otro agente usa otro repo físico |
| Estimaciones | 0.1 directo 373-614 h; contingencia propia 208-404 h; envolvente 0.1 581-1018 h; Calamares aparte 56-88 h; envolvente con Calamares 637-1106 h |

## Deuda documental y seguimiento

- `docs/AUDIT.md` conserva la fecha original de la auditoría (2026-12-14) y actualizó su tabla
  de contraste a la paleta canónica Zankou el 2026-12-17.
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

El proyecto tiene una base técnica real y una identidad coherente actualizada a la paleta
canónica Zankou. Las 12 PRs del ciclo (#22–#33) están fusionadas en `main` (0 abiertas) y el
CI hosted de `main` está en verde; las suites combinadas del ciclo previo (packages 197
unitarias/283 CI; linux 178 CI; snapshot 133 archivos byte a byte) quedaron reproducidas por
R2. La CLI, los perfiles v1.0, su catálogo y el diagnóstico ampliado están integrados en
`main`; los perfiles y add-ons GPU no se instalan automáticamente. La evidencia QEMU
experimental 4/4 cubre instalación y primer arranque BIOS/UEFI con Archinstall 4.5 y Calamares
3.4.3 sobre una ISO experimental no pública del ciclo previo. En el ciclo post-fusión no se
generó ISO nueva (build bloqueado fail-closed antes de Docker por INC-04-01..04) y la
validación QEMU post-fusión no se ejecutó (BLOCKED).

Gates 0-3 cuentan con aprobación histórica (Gate 3 técnicamente, con observaciones), pero la
evidencia formal detallada está pendiente de conservar/verificar; ZK-001, ZK-006, ZK-007 y
ZK-020 permanecen PARTIAL. Quedan abiertos C-01 (release 0.1 **NO-GO**), H-01 (baseline de
`main` con packages `5ea69455…` frente a main `deec668d…`; resync `deec668d…` en la rama
`next/lock-resync` pendiente de publicar/fusionar, o aplicado si el árbol actual ya contiene
`deec668d…` en `dependencies.lock`), INC-04-01..04 (build ISO post-fusión bloqueado), M-04
residual en docs de perfiles/license-audit/CLI/snapshot, M-11/L-14 (licencias/firmware/SBOM) y
la validación funcional en hardware físico. No se declara 0.1 finalizada ni instalable
validada. El backlog está en [TASK_BACKLOG.md](TASK_BACKLOG.md) y los hitos en
[MILESTONES.md](MILESTONES.md).
