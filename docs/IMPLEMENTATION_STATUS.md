# Estado de implementación

> **Actualización post-fusión e integración 2026-12-30 (prevalece sobre el corte
> 2026-12-29 conservado debajo como registro histórico).** `zankouria-linux` `main`
> `e81a1204c10a0c500b4505d226d17034164ff97f` y la rama local integrada
> `next/physical-validation-integration` (Bluetooth Live, Firefox/Base, `AGENTS.md`
> y lock final); `zankouria-packages` `main`
> `35fcb1d1fb957dd1196ea45a163f58e02e43f601` (PR #36: Firefox/Base 16, catálogo
> 261, snapshot de perfiles 135, L-14/SBOM+ucodes, Local LLM loopback, doctor/CLI,
> `AGENTS.md`) y `zankouria-branding` `main`
> `a68412bae52b511acaac2afe493018ce8da1a3df` (PR #10, `AGENTS.md`); PRs Linux
> #34–#40, packages #32–#36 y branding #10 fusionadas; 0 PRs abiertas.
> `dependencies.lock` fija packages `35fcb1d1…` y branding `a68412ba…` (H-01
> resuelta); el resync post-fusión está aplicado en este árbol. Snapshot Arch de
> build: `arch-x86_64-2026-12-10-4eaab64d8457111e5bb1fad0d798d206453ef137d6ed548a4930b2c6398fb010`
> (696 paquetes, closure 696/696). ISO experimental de referencia
> `8890e14938c0807777c22fceb3feccd46e4072fa9aba457d5d16bf98fad23c05` (QEMU 4/4
> PASS; validación física Live inicial con Bluetooth FAIL y Firefox ausente,
> corregidos en la rama integrada; instalación/primer arranque físico pendientes);
> ISO antigua `0c1f2724…` como rollback. **0.1 no está finalizada**; C-01 sigue
> **NO-GO**; L-14 en seguimiento fail-closed y M-11 (firmware/microcódigo)
> integrado en Base.

Actualizado: 2026-12-30 (integración post-fusión; histórico conservado al final).

- **Estado de referencia:** `zankouria-linux` `main`
  `e81a1204c10a0c500b4505d226d17034164ff97f` (rama integrada
  `next/physical-validation-integration` con Bluetooth Live, Firefox/Base,
  `AGENTS.md` y lock final); `zankouria-packages` `main`
  `35fcb1d1fb957dd1196ea45a163f58e02e43f601`; `zankouria-branding` `main`
  `a68412bae52b511acaac2afe493018ce8da1a3df`; CI hosted de `main` en verde.
- **PRs del ciclo:** Linux #34–#40, packages #32–#36 y branding #10 **MERGED**
  (autoría `Garnica1999`, fusionadas por `Zankouria-Linux`); **0 PRs abiertas**.
  **0.1 no está finalizada** y **release 0.1 NO-GO por C-01**. `dependencies.lock`
  (**H-01 resuelta**) fija packages `35fcb1d1…` y branding `a68412ba…` en la rama
  integrada; `main` de Linux aún conserva el pin anterior hasta fusionarla.
- **Instaladores:** Archinstall 4.5 (referencia) y Calamares 3.4.3 experimental
  (`zankouria-calamares` 3.4.3-1 `provides=('calamares')` y
  `zankouria-calamares-config`), con Firefox en Live/Base/presets y asociaciones
  HTTP/HTTPS/text/html; ninguno se declara único. La ISO experimental de referencia
  `8890e14938c0807777c22fceb3feccd46e4072fa9aba457d5d16bf98fad23c05` tiene QEMU
  4/4 PASS (BIOS/UEFI Archinstall/Calamares). La validación física Live inicial
  reportó Bluetooth FAIL y Firefox ausente, corregidos en la rama integrada
  (`bluetooth.service` habilitado, `zankouria-diagnose-bluetooth`, Firefox y
  asociaciones), pendientes de rebuild/revalidación; instalación/primer arranque
  físico pendientes de prueba; Wi-Fi/GPU/microcódigo pendientes de detalle.
- **Perfiles:** catálogo de **261 paquetes**, Base **16 required** (15 FOSS +
  `linux-firmware` Mixed), microcódigos opcionales, Firefox `161.0.1-1` (`MPL-2.0`,
  FOSS) required; snapshot de perfiles 135 archivos; contrato v1.0 en
  `/usr/share/zankouria/profiles/`; 5 perfiles opcionales + 3 add-ons GPU.
- **Paquetes propios:** diez paquetes del build (siete de `zankouria-packages` incluyendo
  `hardware-probe` + tres de `zankouria-branding`); `license-audit` es tooling.
  Snapshot Arch de build:
  `arch-x86_64-2026-12-10-4eaab64d8457111e5bb1fad0d798d206453ef137d6ed548a4930b2c6398fb010`
  (696 paquetes; closure 696/696). L-14/SBOM formalizado fail-closed (L-14 abierto
  en seguimiento); M-11 firmware/microcódigo integrado en Base.
- **ISO/rollback:** antigua `0c1f2724…` (ZK-040) y attempt1 `af2de324…` preservados
  como rollback experimental; sin publicación, firma de producción ni
  reproducibilidad declarada.

## Artefactos de la última ISO

| Artefacto | Valor |
|---|---|
| ISO experimental de referencia | `out/iso/iso-build-recovery-2026-12-30/zankouria-linux-0.1.0-x86_64.iso` (1.868.972.032 B; copia preservada en `out/iso/physical-validation-2026-12-30/`) |
| SHA-256 | `8890e14938c0807777c22fceb3feccd46e4072fa9aba457d5d16bf98fad23c05` (sidecar `1f2f600e…`) |
| Composición de referencia | linux temp `91247577…`/`7c10ffa1…`; packages temp `231da449…`; branding `cdc6cde3…`; 10 paquetes, 737 en Live, 8 Zankouria instalados, repo local 9 paquetes firmados sin keyring dev |
| QEMU | 4/4 PASS BIOS/UEFI (Archinstall 4.5 y Calamares 3.4.3; instalación, primer arranque, SDDM/KDE, Welcome/CLI) |
| Validación física | Live: Bluetooth FAIL y Firefox ausente, corregidos en rama integrada pendiente de rebuild; instalación/primer arranque físico pendientes de prueba; Wi-Fi/GPU/microcódigo pendientes de detalle |
| ISO histórica rollback | `out/iso/zankouria-linux-0.1.0-x86_64.iso`; SHA-256 `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122` |
| Snapshot Arch de build | `arch-x86_64-2026-12-10-4eaab64d8457111e5bb1fad0d798d206453ef137d6ed548a4930b2c6398fb010` (696 paquetes) |
| Repositorio local | `out/repo/x86_64/zankouria.db.tar.zst` firmado con clave dev; sin repo de producción |

`dependencies.lock` en la rama integrada fija packages `35fcb1d1…` y branding
`a68412ba…` (URLs oficiales, commits completos). Sin claves, snapshots ni repo
remoto de producción; no hay ISO firmada ni reproducibilidad declarada.

## Evidencia

| Prueba | Estado | Evidencia persistente/documentada |
|---|---|---|
| `make deps` / `check-deps` / `verify-deps` | Passed (35fcb1d1/a68412ba) | logs de evidencia de integración |
| `make validate` | Passed (rc=0) | 210 tests unit packages, PKGBUILDs, sin claves privadas; shellcheck SKIP |
| `make test` | Passed (rc=0) | unit 210; build-contract 93; snapshot 45; static 10 (3 skip); zk032 75; ci 213 (4 skip) |
| Closure snapshot 696 | Passed | `check-snapshot-closure.py --forbid-extra`: ok=true 696/696 |
| Archinstall / Live | Passed | `validate.py` OK; 47 tests (3 skip); `test_live_security` y `test_bluetooth_diagnostic` OK |
| QEMU ISO referencia | Passed 4/4 | BIOS/UEFI Archinstall 4.5/Calamares 3.4.3; ISO experimental no pública |
| Validación física | Parcial/incidencias | Live: Bluetooth FAIL y Firefox ausente corregidos en rama integrada; instalación/primer arranque pendientes; Wi-Fi/GPU/microcódigo pendientes de detalle |
| Hardware T480s histórico | VALIDATED acotado | ISO `0c1f2724…`, USB/Ventoy, KDE Plasma; solo esa unidad |
| Reproducibilidad | Not Tested | Sin `makerepropkg` ni build reproducible; ZK-023/ZK-041 pendientes |

## CI

`make check-deps deps`, `make validate`, `make test` (unitarias + contratos
hosted-safe: builder, snapshot, estáticos ISO, ZK-032 y `tests/ci`) y
`make test-coverage`; el workflow no construye ISO, no arranca QEMU, no firma ni
publica, y no sustituye la validación física.

## Repositorios

- `zankouria-linux` (orquestación de build/ISO, scripts, `Makefile`, CI y docs):
  `main` `e81a1204`; rama integrada `next/physical-validation-integration`.
- `zankouria-packages` (PKGBUILDs, CLI, perfiles/catálogo, Calamares, tests,
  snapshots y SBOM): `main` `35fcb1d1`; catálogo 261, Base 16 required, snapshot
  de perfiles 135, L-14/SBOM, loopback Local LLM, `AGENTS.md`.
- `zankouria-branding` (branding, tema KDE, wallpapers, SDDM, PKGBUILDs):
  `main` `a68412ba` (PR #10, `AGENTS.md`); coincide con el lock.
- Gates 0-3 aprobados históricamente con evidencia formal pendiente; sin tags de
  release publicados; ZK-001/ZK-006/ZK-007/ZK-020 `PARTIAL`.

## Milestones y bloqueadores de 0.1

- M1 Base instalable y M4 Instalador/escritorio siguen `PARTIAL`: Live funcional y
  QEMU 4/4 experimental; hardware físico completo y release firmada pendientes.
- Bloqueos abiertos: **C-01** (release 0.1 **NO-GO** sin cadena de confianza/repo
  producción); **L-14** abierto en seguimiento fail-closed; ZK-001/ZK-006/ZK-007/
  ZK-020 `PARTIAL`; validación física completa e instalación desde cero pendientes;
  ISO experimental sin firma ni reproducibilidad.
- Próximo trabajo: reconstruir ISO desde la rama integrada con snapshot 696 y
  revalidar QEMU/física; cerrar evidencia formal, contratos de artefactos
  ZK-007/030/031/032/034 y residuales documentales/licencias. C-01 sigue NO-GO y
  0.1 no se declara finalizada ni instalable validada.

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
