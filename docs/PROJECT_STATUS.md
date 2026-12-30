# Estado del proyecto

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

Estado de referencia verificado (2026-12-30):

- `zankouria-linux` `main`: `e81a1204c10a0c500b4505d226d17034164ff97f`; la rama
  integrada `next/physical-validation-integration` añade Bluetooth Live, Firefox,
  `AGENTS.md` y el lock final. `zankouria-packages` `main`:
  `35fcb1d1fb957dd1196ea45a163f58e02e43f601` (PR #36 fusionada);
  `zankouria-branding` `main`: `a68412bae52b511acaac2afe493018ce8da1a3df` (PR #10).
  CI hosted de `main` en verde en los tres repositorios.
- **PRs del ciclo fusionadas:** Linux #34–#40, packages #32–#36 y branding #10
  (autoría `Garnica1999`, fusionadas por `Zankouria-Linux`); **0 PRs abiertas**.
  La PR #31 antigua de Linux sigue cerrada sin merge.
- `dependencies.lock` (**H-01 resuelta**): en la rama integrada fija packages
  `35fcb1d1fb957dd1196ea45a163f58e02e43f601` y branding
  `a68412bae52b511acaac2afe493018ce8da1a3df`; el resync post-fusión está aplicado
  en este árbol. `main` de Linux aún conserva el pin anterior hasta fusionar la
  rama integrada.
- **0.1 no está finalizada**, **release 0.1 NO-GO por C-01** (cadena de confianza
  de producción ausente). **L-14** permanece en seguimiento fail-closed (gate
  formalizado y SBOM CycloneDX/SPDX; microcódigos clasificados como Unknown en el
  gate) y **M-11** (firmware/microcódigo) está integrado en el catálogo Base.

## Resumen ejecutivo

Zankouria Linux existe como alfa interno arrancable en BIOS y UEFI, con identidad
propia, diez paquetes propios del build (siete de `zankouria-packages` —base,
keyring, CLI, profiles, Calamares, configuración Calamares y `hardware-probe`— y
tres de `zankouria-branding`), repositorio local firmado con clave de desarrollo,
CLI funcional, KDE Plasma con tema oscuro verificado y documentación de producto.
No es una distribución instalable validada ni una release pública: UEFI está
validado en QEMU y en el ThinkPad T480s probado sobre la ISO histórica; otro
hardware físico no está probado.

Las PRs Linux #34–#40, packages #32–#36 y branding #10 están fusionadas en
`main` (0 abiertas) y el CI hosted está en verde. La rama integrada
`next/physical-validation-integration` combina Bluetooth Live, Firefox/Base,
`AGENTS.md` y el lock final a packages `35fcb1d1…`/branding `a68412ba…`. El
catálogo verificado vigente tiene **261 paquetes**; la Base declara **16 required**
(15 FOSS + `linux-firmware` Mixed como excepción de firmware documentada),
microcódigos `Proprietary` opcionales y **Firefox** `161.0.1-1` (`MPL-2.0`, FOSS)
required con asociaciones HTTP/HTTPS/text/html; el snapshot de perfiles tiene 135
archivos. El snapshot Arch de build es
`arch-x86_64-2026-12-10-4eaab64d8457111e5bb1fad0d798d206453ef137d6ed548a4930b2c6398fb010`
(696 paquetes; closure 696/696). La ISO experimental de referencia
`8890e14938c0807777c22fceb3feccd46e4072fa9aba457d5d16bf98fad23c05` tiene QEMU
experimental 4/4 PASS (BIOS/UEFI, Archinstall 4.5/Calamares 3.4.3); la validación
física Live inicial reportó **Bluetooth FAIL** y ausencia de navegador, corregidos
en la rama integrada (`bluetooth.service` habilitado y diagnóstico de solo lectura;
Firefox en Live/instaladores y asociaciones por defecto), pendientes de reconstruir
y revalidar. La instalación/primer arranque físico y Wi-Fi/GPU/microcódigo quedan
pendientes de prueba/detalle. La ISO antigua `0c1f2724…` y attempt1 `af2de324…` se
conservan como rollback experimental/no-release. Archinstall 4.5 es la ruta de
referencia y Calamares 3.4.3 la ruta gráfica experimental; ninguno se declara único.
No hay validación funcional completa en hardware físico ni release firmada; C-01
sigue NO-GO y 0.1 no está finalizada.

Los Gates 0-3 tienen aprobación histórica (Gate 3 técnicamente, con observaciones),
pero la evidencia formal detallada de Gate 1/2/3 está pendiente de conservar o
verificar. Por ello ZK-001, ZK-006, ZK-007 y ZK-020 permanecen `PARTIAL`; M0 no está
cerrado.

| Indicador | Valor (2026-12-30) |
|---|---|
| Mains de referencia | linux `e81a1204` + rama integrada `next/physical-validation-integration`; packages `35fcb1d1`; branding `a68412ba` |
| PRs del ciclo | Linux #34–#40, packages #32–#36 y branding #10 MERGED; 0 PRs abiertas |
| Lock (H-01) | resuelta: packages `35fcb1d1…` y branding `a68412ba…` en la rama integrada; `main` pendiente de fusionar esa rama |
| Paquetes propios | 10 del build: `zankouria-base`, `zankouria-keyring`, `zankouria-cli`, `zankouria-profiles`, `zankouria-calamares`, `zankouria-calamares-config`, `hardware-probe` (packages) + `zankouria-branding`, `zankouria-wallpapers`, `zankouria-kde-theme` (branding); `license-audit` es tooling |
| Instaladores | Archinstall 4.5 (referencia) y Calamares 3.4.3 experimental integrados; ambos con Firefox y asociaciones por defecto; QEMU ISO experimental 4/4; pendiente rebuild/revalidación física; release NO-GO por C-01 |
| Perfiles | Contrato v1.0 y catálogo de 261 paquetes; Base 16 required (15 FOSS + `linux-firmware` Mixed), microcódigos opcionales; snapshot de perfiles 135 archivos |
| Snapshot Arch de build | `arch-x86_64-2026-12-10-4eaab64d8457111e5bb1fad0d798d206453ef137d6ed548a4930b2c6398fb010` (696 paquetes; closure 696/696) |
| ISO experimental de referencia | `8890e14938c0807777c22fceb3feccd46e4072fa9aba457d5d16bf98fad23c05` (1.868.972.032 B; sidecar `1f2f600e…`; QEMU 4/4 PASS; no publicada, sin firma) |
| ISO antigua rollback / attempt1 | `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122` (histórica ZK-040) / `af2de32487125526514df1cd89f741de4138c658a42fcc71d3840d1a0c8f9ba7` |
| Validación física | Live de ISO `8890e149…`: Bluetooth FAIL y Firefox ausente, corregidos en rama integrada pendiente de rebuild; instalación/primer arranque físico pendientes de prueba; Wi-Fi/GPU/microcódigo pendientes de detalle |
| L-14 / SBOM | Gate fail-closed formalizado; SBOM CycloneDX/SPDX; L-14 abierto en seguimiento (microcódigos Unknown); M-11 integrado en Base |
| Release 0.1 | **NO-GO por C-01**; 0.1 no está finalizada |

## Evidencia ejecutada

- `make deps`, `make check-deps` y `make verify-deps` con packages `35fcb1d1…` y
  branding `a68412ba…`: rc=0; checkouts exactos y limpios.
- `make validate` (rama integrada): rc=0; 210 tests unitarios de packages, PKGBUILDs
  y scripts sin claves privadas; shellcheck no instalado (SKIP).
- `make test` (rama integrada): rc=0; unit 210, build-contract 93,
  snapshot-contract 45, static 10 (3 skipped), zk032 75, ci 213 (4 skipped).
- `tools/zk032/check-snapshot-closure.py` contra snapshot de 696 paquetes:
  positivo `ok=true` 696/696; tests negativos/positivos en `tests/zk032`.
- `installer/archinstall/validate.py` OK (4 presets con Firefox, 2 layouts, creds);
  `tests/ci/test_archinstall_config.py` 47 OK (3 skipped por Archinstall real no
  disponible); `test_live_security.py` y `test_bluetooth_diagnostic.py` OK;
  `verify-image.py --locked-local-image` rc=0 `ok=true` (ID `sha256:18ac9b4b…`).
- Verificación API/Git: mains `e81a1204`/`35fcb1d1`/`a68412ba`, 11 PRs previas y
  nuevas fusionadas, 0 abiertas; ISO `8890e149…` y preservación en
  `out/iso/physical-validation-2026-12-30/` con hashes consistentes (solo lectura).
- Evidencia histórica conservada: prólogo de Gates 0-3, ISO histórica `0c1f2724…`
  (T480s, BIOS/UEFI QEMU) y QEMU experimental 4/4 sobre ISO no pública.

## Gates de separación: estado histórico y evidencia pendiente

| Gate | Estado histórico | Evidencia disponible | Pendiente de conservar/verificar |
|---|---|---|---|
| Gate 0 | Verificado | Autenticación, permisos y push dry-run en los tres remotos sin crear refs; dos cuentas bajo el mismo responsable | Sin re-ejecución necesaria |
| Gate 1 | Aprobado históricamente | Auditoría de solo lectura aprobada; workspace canónico y transferencia completa de keyring/tools/core/tests/unit | Acta/informe detallado con mapeo completo de SHA y rutas; conservar/versionar |
| Gate 2 | Aprobado históricamente | `make check-deps`/`make deps`/`make validate`; build en copia aislada; cobertura histórica | Evidencia formal de publicación, firmas y keyring; no se redefinen criterios |
| Gate 3 | Aprobado técnicamente con observaciones | Merge de PR #1/#2 y runs históricos SUCCESS | Sin tags de release; validación completa y manifiesto pendientes |

La aprobación histórica de Gates no cierra M0 ni ZK-006; `ZK-007` sigue pendiente y
el cierre formal requiere aprobación del propietario.

## Estado de CI

- Workflow `.github/workflows/ci.yml`: `make check-deps deps`, `make validate`,
  `make test` (unitarias + contratos hosted-safe: builder, snapshot, estáticos ISO,
  ZK-032 y `tests/ci`) y `make test-coverage`; sin builds reales, QEMU, firma ni
  publicación.
- Pruebas ISO estáticas: 10 casos; 3 requieren `SOURCE_DATE_EPOCH` y `ZANKOURIA_ISO`
  (sin variables: 7 OK + 3 omitidos).
- Validación física y QEMU son evidencia manual separada; el workflow no las ejecuta.

## Arquitectura de repositorios

| Repositorio | Responsabilidad | Estado verificado (2026-12-30) |
|---|---|---|
| `zankouria-linux` | Orquestación de construcción/chroot/ISO, `Makefile`, scripts de build, arranque, release, docs y pruebas de sistema | `main` `e81a1204`; rama integrada `next/physical-validation-integration` con Ag5/Ag7/Ag13 + lock final |
| `zankouria-packages` | PKGBUILDs, fuentes, CLI, perfiles/catálogo, Calamares, tests, snapshots, SBOM | `main` `35fcb1d1` (PR #36: Firefox/Base/261/135, L-14/SBOM+ucodes, loopback, `AGENTS.md`) |
| `zankouria-branding` | Activos originales, tema KDE, wallpapers, SDDM, PKGBUILDs de marca | `main` `a68412ba` (PR #10, `AGENTS.md`); coincide con el lock |

`dependencies.lock` fija revisiones completas (URLs oficiales); no se usan ramas
móviles. No hay tags de release publicados.

## Empaquetado y entorno de compilación

- El build espera **diez paquetes** (siete PKGBUILDs de packages + tres de
  branding); el builder fijado `zankouria-builder:2026-12-16-v1` (ID
  `sha256:18ac9b4b33f0adc50eea65e5463bcad46bc09974e45208cae28afeb4433340f1`) se
  verifica con `builder-image/verify-image.py --locked-local-image` y no hay
  fallback a `archlinux:latest`.
- El modo `snapshot-experimental` exige snapshot Arch
  `arch-x86_64-2026-12-10-4eaab64d8457111e5bb1fad0d798d206453ef137d6ed548a4930b2c6398fb010`
  (696 paquetes), lock/manifiesto/checksums/keyring, verificador pinneado y clave
  PGP upstream de Calamares; `ZANKOURIA_SOURCE_CACHE` permite estagear fuentes
  pre-descargadas conservando verificación de checksums/firma; Calamares declara
  `options=('!debug')` para producir un único paquete.
- `ZK-020` sigue `PARTIAL`: el camino de build está reparado y probado con dobles y
  closure real, sin build e2e de release ni reproducibilidad binaria demostrada.

## Estado de la ISO y hardware

- **ISO experimental de referencia:** `8890e14938c0807777c22fceb3feccd46e4072fa9aba457d5d16bf98fad23c05`
  (1.868.972.032 B; sidecar `1f2f600e…`; no publicada, sin firma de producción;
  copia preservada en `out/iso/physical-validation-2026-12-30/`). QEMU experimental
  4/4 PASS en BIOS/UEFI con Archinstall 4.5 y Calamares 3.4.3 (instalación, primer
  arranque, SDDM/KDE, Welcome y CLI); 737 paquetes en Live, 8 Zankouria instalados,
  9 paquetes firmados en el repo local (sin keyring dev).
- **Validación física del usuario:** Live de `8890e149…` → **Bluetooth FAIL** y
  **Firefox ausente**; ambos corregidos en la rama integrada (servicio
  `bluetooth.service` habilitado y `zankouria-diagnose-bluetooth`; Firefox en
  Live/Base/presets/Calamares y asociaciones HTTP/HTTPS/text/html), pendientes de
  reconstruir la ISO y revalidar. Instalación física desde cero y primer arranque:
  **pendientes de prueba**; Wi-Fi, GPU y microcódigo: pendientes de detalle.
- **ISO antigua rollback:** `0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122`
  (ZK-040, 1.309.704.192 B; T480s físico y QEMU BIOS/UEFI live históricos);
  attempt1 `af2de324…` preservado como rollback experimental.

## Componentes y bloqueos

| Área | Estado |
|---|---|
| Base e instaladores | Archinstall 4.5 (referencia) y Calamares 3.4.3 (experimental, `provides=('calamares')`); Firefox predeterminado y asociaciones; Bluetooth habilitado en Live con diagnóstico de solo lectura |
| Perfiles y CLI | Contrato v1.0; Base 16 required, catálogo 261 y snapshot de perfiles 135; perfiles opcionales development/ai-ml/data-engineering/local-llm/gaming y add-ons GPU con consentimiento; CLI `welcome`, `profile`, `doctor`, `system info`, `gpu info`, `repo status` |
| L-14 / SBOM | Gate fail-closed y SBOM CycloneDX/SPDX formalizados; L-14 abierto en seguimiento; microcódigos Unknown en el gate; no es gate de release |
| M-11 | `linux-firmware` Mixed required y `intel-ucode`/`amd-ucode` Proprietary opcionales condicionados por CPU en Base |
| Bloqueos abiertos | C-01 (release NO-GO, sin cadena de confianza/repo producción); L-14 abierto; ZK-001/ZK-006/ZK-007/ZK-020 PARTIAL; validación física completa/instalación pendiente; ISO sin firma ni reproducibilidad |
| Deuda documental | Reconciliación de estado 2026-12-30 aplicada en docs de producto principales; histórico conservado bajo secciones etiquetadas; sin etiquetas internas de agentes en docs activos |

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
