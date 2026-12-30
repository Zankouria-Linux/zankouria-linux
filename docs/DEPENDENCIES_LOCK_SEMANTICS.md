# Semántica y gobierno de `dependencies.lock`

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

Estado: propuesta documental alineada con el contrato vigente; no modifica
`dependencies.lock`, `scripts/`, workflows ni `Makefile`, y no declara release
ni reproducibilidad. Los ejemplos ejecutables viven en
`tests/ci/test_dependencies_lock_semantics_examples.py`.

## 1. Semántica recomendada en una frase

`dependencies.lock` es un **lock de revisión completa de repositorios** (commit
exacto, SHA completo, URL oficial, sin ramas ni tags móviles). No es un
manifiesto de artefactos, ni un lock de snapshot Arch, ni un lock de imagen
builder, ni una prueba de reproducibilidad. La composición de build completa se
expresa por capas: `dependencies.lock` fija la procedencia Git; un futuro lock
derivado (`config/build-composition.lock.json`, esquema
`zankouria.build-composition.lock/1.0`) fija huellas canónicas de los inputs de
build y referencias a los locks externos; y los manifiestos de cada build
(`build-inputs.host.json`, `build-inputs.json`, `manifest.json`,
`arch-build-reference.json`) registran los hashes y versiones realmente usados.

Motivos para que `dependencies.lock` pinne la revisión completa y no un
subconjunto de rutas:

- El builder actual ejecuta `git archive HEAD` de cada repositorio y stagea el
  árbol completo rastreado en `config/dependencies.lock` +
  `sources/zankouria-packages/` + `sources/zankouria-branding/`.
- `scripts/fetch-dependencies.sh` valida el SHA a 40 hex, exige checkout
  detached limpio en ese commit y comprueba `origin`; Git entrega commits, no
  subárboles sueltos, de forma portable y auditable.
- El commit completo conserva la trazabilidad de tests, workflows, políticas,
  licencias y documentación revisados en el mismo cambio; separar la detección
  de cambios de build no requiere fingir que el resto del repositorio no existe.
- Un hash de subárbol no debe presentarse como si fuera un commit de repositorio
  ni como integridad de materiales externos (toolchain, snapshot, imagen).

## 2. Alternativas consideradas

| Opción | Ventajas | Costo/riesgo | Veredicto |
|---|---|---|---|
| (a) Revisión completa del repositorio | Procedencia Git exacta, compatible con scripts actuales, simple de auditar, cubre todo el árbol | Un commit solo-CI/docs/tests deja el lock "obsoleto" en revisión; el árbol completo cambia el inventario stageado y el `SOURCE_DATE_EPOCH` por defecto | **Base recomendada para `dependencies.lock`** |
| (b) Solo revisión exacta de fuentes de build | Minimiza cambios de huella de build; separa cambios administrativos | Exige identidad adicional para el commit padre; puede ocultar cambios de tests/scripts relevantes; un SHA de árbol parcial no es un commit checkpoint portable; riesgo de debilitar procedencia | No como sustituto; sí como huellas derivadas en el lock de composición |
| (c) Composición completa de todos los inputs en un solo archivo | Máxima trazabilidad de build si se congela | Mezcla autoridad Git con snapshot Arch externo, toolchain e imagen local; snapshot se elige por build y no está versionado en el repo; falsa equivalencia entre SHA Git y materiales externos | No como único lock; sí como manifiesto por build y artefacto de release futuro |
| (d) Commit del repo + hashes de inputs relevantes por capas | Procedencia Git intacta, detección programática de cambios administrativos vs build, referencias explícitas a locks externos, compatible con lo actual | Requiere especificar formato canónico, doble actualización transitoria y verificación futura en scripts | **Recomendada**: `dependencies.lock` v1 + lock derivado propuesto + manifiestos por build |

No se permite ninguna referencia móvil (`main`, tags mutables, SHAs cortos) ni
se deduce la integridad de paquetes Arch, snapshot o imagen builder a partir del
SHA Git de packages/branding.

## 3. Huellas canónicas de inputs (`zankouria.input-set/1`)

Para que dos implementaciones calculen lo mismo, una huella de conjunto de
archivos se define así:

1. Seleccionar los blobs regulares rastreados por Git dentro del scope de rutas
   (`git ls-tree -r -z <commit>`), rechazando cerrado symlinks (`120000`) y
   submodules (`160000`).
2. Por cada archivo, construir la entrada:

   ```json
   {"mode":"100644","path":"packages/core/zankouria-base/PKGBUILD","sha256":"<64hex>","size_bytes":1234}
   ```

   `mode` es `100644` o `100755`; `path` es relativo al repo, POSIX; `sha256`
   es el SHA-256 del contenido del blob; `size_bytes` es su tamaño.
3. Ordenar las entradas por `path` (orden de bytes UTF-8).
4. Serializar como JSON UTF-8 sin BOM, claves ordenadas, separadores compactos
   `(',', ':')`, `ensure_ascii=False`, sin flotantes ni `NaN`.
5. La huella es el SHA-256 de esos bytes exactos.

Scopes propuestos:

| Scope | Repositorio | Rutas | Cambia ante |
|---|---|---|---|
| `full_tree` | ambos | todos los archivos rastreados | cualquier commit (incluye CI/docs/tests) |
| `pkgbuilds` | packages | `packages/**/PKGBUILD` | PKGBUILD de packages |
| `package_inputs` | packages | `packages/**` | PKGBUILD, fuentes, `.SRCINFO`, tarballs, `NOTICE`, instaladores del paquete |
| `pkgbuilds` | branding | `packages/branding/**/PKGBUILD` | PKGBUILD de branding |
| `package_inputs` | branding | `packages/branding/**` | PKGBUILD, tarballs, `.SRCINFO`, archivos empaquetados |
| `branding_assets` | branding | `branding/**` | SVG/PNG maestros, `branding/LICENSE`, `palette.md`, `generate.py`, `export.sh` |
| `license_inputs` | ambos | `LICENSE`/`NOTICE`/`COPYING` bajo los roots anteriores | licencia o aviso empaquetado |
| `source_stage` | combinado | árbol completo de ambos repos con prefijos `sources/zankouria-packages/` y `sources/zankouria-branding/` (como los stagea el builder actual) | cualquier archivo rastreado de cualquiera de los dos repos |

`full_tree`/`source_stage` cambian aunque el commit solo toque CI, tests o
documentación; `package_inputs`, `pkgbuilds`, `branding_assets` y
`license_inputs` permiten decidir si el cambio afecta al contenido de los
paquetes o solo a la referencia administrativa.

## 4. Esquema propuesto del lock de composición (no implementado aún)

Nombre propuesto: `config/build-composition.lock.json`. Es un archivo JSON
cerrado, semánticamente separado de `dependencies.lock`; no se crea ni se hace
obligatorio en este cambio. Ejemplo ilustrativo con marcadores (un verificador
estricto debe rechazar placeholders):

```json
{
  "schema_version": "1.0",
  "kind": "zankouria.build-composition.lock",
  "dependencies_lock": {
    "path": "dependencies.lock",
    "sha256": "<64hex>"
  },
  "repositories": {
    "zankouria-packages": {
      "url": "https://github.com/Zankouria-Linux/zankouria-packages.git",
      "commit": "<40hex>",
      "tree": "<40hex>",
      "full_tree_sha256": "<64hex>",
      "pkgbuilds_sha256": "<64hex>",
      "package_inputs_sha256": "<64hex>",
      "license_inputs_sha256": "<64hex>"
    },
    "zankouria-branding": {
      "url": "https://github.com/Zankouria-Linux/zankouria-branding.git",
      "commit": "<40hex>",
      "tree": "<40hex>",
      "full_tree_sha256": "<64hex>",
      "pkgbuilds_sha256": "<64hex>",
      "package_inputs_sha256": "<64hex>",
      "branding_assets_sha256": "<64hex>",
      "license_inputs_sha256": "<64hex>"
    }
  },
  "builder_inputs": {
    "source_stage_sha256": "<64hex>",
    "builder_scripts_sha256": {
      "scripts/build-packages.sh": "<64hex>",
      "scripts/build-packages-inner.sh": "<64hex>",
      "scripts/build-inputs.py": "<64hex>",
      "scripts/check-effective-pacman.py": "<64hex>",
      "scripts/fetch-dependencies.sh": "<64hex>"
    }
  },
  "builder_image": {
    "lock_path": "builder-image/builder-image.lock.json",
    "lock_sha256": "<64hex>",
    "image_tag": "zankouria-builder:2026-12-16-v1",
    "image_id": "sha256:<64hex>",
    "base_image_digest": "sha256:<64hex>",
    "definition_sha256": "<64hex>"
  },
  "snapshot": {
    "binding": "per-build-external",
    "lock_contract": "arch-snapshot.lock/1.0",
    "trust_domains": ["zankouria-test", "zankouria-production"],
    "verifier_pin_path": "config/verify-arch-snapshot.sha256"
  }
}
```

Reglas del esquema:

- Validar el SHA-256 del archivo `dependencies.lock` y que los commits/URLs
  coincidan con sus cuatro claves; fallar cerrado si hay divergencia.
- `tree` es el OID de árbol Git del commit; `full_tree_sha256` y los scopes
  derivados se recalculan con `zankouria.input-set/1` desde el commit, no se
  copian de este archivo sin verificar.
- `builder_inputs.source_stage_sha256` refleja el árbol completo actualmente
  stageado (compatibilidad con el builder que usa `git archive HEAD`). Un
  commit solo-CI lo cambia y debe reflejarse en el lock revisado.
- `builder_scripts_sha256` fija los cinco scripts que el builder registra en
  `external_inputs.builder_scripts`; no incluye `dependencies.lock` ni crea
  circularidad.
- `builder_image` es una **referencia verificable**, no una copia de confianza:
  se recalcula `sha256(lock_path)`, se valida el lock de imagen
  (`zankouria.builder-image.lock/1.0`), sus campos `image_id`,
  `base_image_digest` y `definition_sha256`, y en runtime
  `builder-image/verify-image.py --locked-local-image` comprueba la imagen local
  real y su toolchain. Las versiones exactas de toolchain viven en
  `manifest.json.arch_environment` y en los hashes de `build-inputs.json`.
- `snapshot` en el lock fuente usa `binding: "per-build-external"` porque el
  `arch-snapshot.lock` D se aporta por build y no está versionado en el repo.
  Los hashes exactos (`arch_snapshot_id`, `lock_sha256`, `manifest_sha256`,
  `checksums_sha256`, `pacman_conf_sha256`, hashes de keyring y del verificador)
  se verifican en `build-inputs.json.external_inputs.snapshot` y
  `manifest.json`/`arch-build-reference.json`. Si se congela una composición de
  release, se emite un artefacto de composición con `binding: "pinned"` que
  incluye todos esos campos; nunca se derivan de un SHA Git.
- `schema_version`/`kind` son obligatorios; claves desconocidas, duplicadas o
  valores fuera de formato fallan cerrado. `dependencies.lock` mantiene su
  esquema v1 implícito (cuatro claves exactas); un v2 futuro debe declarar
  versión explícita y actualizar el parser en el mismo PR revisado.

## 5. Separación de autoridades

| Artefacto | Autoridad sobre | No autoridad sobre | Verificación actual |
|---|---|---|---|
| `dependencies.lock` | commits completos oficiales de packages/branding | artefactos, toolchain, snapshot, imagen | `fetch-dependencies.sh` (URL allowlist, 40 hex, checkout limpio, HEAD exacto) |
| `config/build-composition.lock.json` (propuesto) | hashes canónicos de inputs de build y referencias a locks | su propia confianza; no sustituye manifiesto por build | pendiente de implementación futura; ejemplos en test nuevo |
| `builder-image/builder-image.lock.json` | receta, 219 paquetes/firmas, toolchain, ID/digest imagen builder local | paquetes Zankouria ni snapshot runtime | `verify-image.py --locked-local-image` / `--oci-archive` |
| `arch-snapshot.lock` (D, externo al repo) | identidad y hashes del snapshot Arch y keyring | paquetes Zankouria ni toolchain del host | `verify-arch-snapshot` + pin `config/verify-arch-snapshot.sha256` |
| `build-inputs.host.json` / `build-inputs.json` / `manifest.json` / `arch-build-reference.json` | composición exacta y salida observada de cada build | validez de otros builds o release | `build-inputs.py verify`/`verify-final`, hashes y `sha256sum -c` |

## 6. Matriz administrativo vs build

| Caso | Rutas típicas | Revisión completa / `source_stage` | Hashes de build que cambian | Acción obligatoria |
|---|---|---|---|---|
| Commit solo-CI | `.github/workflows/**`, `tests/ci/**` de CI | Sí | `full_tree`, `source_stage`; no `pkgbuilds`/`package_inputs`/`branding_assets`/`license_inputs` | Actualizar referencia/lock por PR revisado; sin reconstrucción de paquetes por fuente; ejecutar validación/CI |
| Cambio documentación/política | `README.md`, `docs/**`, docs de repo fuera de roots empaquetados | Sí | `full_tree`, `source_stage` | Igual que solo-CI |
| Cambio PKGBUILD | cualquier `PKGBUILD` bajo `packages/` o `packages/branding/` | Sí | Además `pkgbuilds` y `package_inputs` | Revisar, reconstruir paquete(s) afectado(s) en chroot limpio, regenerar manifiesto/checksums y lock |
| Cambio asset branding | `branding/**` empaquetado o exportado | Sí | `branding_assets`; si se regenera tarball, también `package_inputs` y `pkgbuilds` (`sha256sums`/`.SRCINFO`) | Regenerar tarballs/checksums, `make validate` de branding y reconstruir paquetes afectados |
| Cambio licencia empaquetada | `NOTICE`/`LICENSE` dentro de `packages/**` o `branding/LICENSE` dentro de tarballs | Sí | `license_inputs` y `package_inputs` (y `pkgbuilds` si cambia `sha256sums`) | Revisión legal/compliance, regenerar tarballs si aplica, reconstruir y verificar licencias instaladas |
| Cambio licencia solo documental | mención en `README.md`/docs de política fuera de roots de paquete | Sí | `full_tree`, `source_stage` | Actualizar referencia; sin rebuild |
| Cambio dependencias | `depends`/`makedepends`/`optdepends`/`checkdepends` en PKGBUILD | Sí | `pkgbuilds`, `package_inputs` | Reconstruir y reverificar contra snapshot fijado; si falta dependencia en snapshot/imagen, actualizar lock de snapshot/imagen builder por separado |
| Cambio script empaquetado | script dentro de `packages/**` o dentro de tarball | Sí | `pkgbuilds`/`package_inputs`/`branding_assets` según ruta | Rebuild del paquete afectado |
| Cambio generador de assets no empaquetado | `branding/export.sh`, `branding/generate.py` | Sí | `branding_assets`; no `package_inputs` si no cambian tarballs | Revalidar generación/`make validate`; si cambian tarballs, rebuild |
| Cambio script builder Linux | `scripts/**`, `Makefile`, `.github/workflows/ci.yml` de Linux | Fuera de `dependencies.lock` | `builder_inputs.builder_scripts_sha256` del lock de composición y `build-inputs` externo | PR propio en Linux, tests de contrato, reverificar/build si cambia semántica de salida; no tocar `dependencies.lock` por ello |
| Merge administrativo múltiple | varios repos solo con CI/tests/docs | Sí en cada repo | `full_tree`/`source_stage` de cada uno; hashes de build iguales | Un PR de resync de `dependencies.lock` con todos los SHAs reales; sin rebuild por fuente; ver nota de `SOURCE_DATE_EPOCH` |

Detección programática recomendada (para un futuro verificador en CI):

1. Leer ambos commits fijados y comparar `git diff --name-status <old> <new>`
   por repositorio.
2. Calcular las huellas `zankouria.input-set/1` en ambos commits; clasificar
   `admin_only` si solo cambian `full_tree`/`source_stage`, y `build_relevant`
   si cambia alguno de `pkgbuilds`, `package_inputs`, `branding_assets` o
   `license_inputs`.
3. Listar paquetes afectados por directorios con `PKGBUILD` cuyo subárbol
   cambió; si cambia un campo de dependencias, marcar además revisión de
   snapshot/imagen builder.
4. Rechazar el lock si `dependencies_lock.sha256`, commits, árboles o huellas
   no coinciden, o si `builder_image.lock_sha256`/`snapshot` requeridos no
   verifican.

## 7. Compatibilidad con los scripts actuales y procedimiento

- `scripts/fetch-dependencies.sh` solo admite las cuatro claves
  `ZANKOURIA_*_(URL|SHA)`; agregar campos a `dependencies.lock` rompería el
  contrato actual (`clave no permitida`). Por eso el lock de composición es un
  archivo separado y no se modifica ningún script en este cambio.
- `scripts/build-packages.sh` stagea el árbol completo con `git archive HEAD`,
  copia `dependencies.lock` y calcula `build-inputs.host.json` con todas las
  entradas `sources/**` más `external_inputs` (lock, commits, imagen, scripts
  builder, snapshot). Un commit solo-CI cambia ese manifiesto aunque no cambie
  el contenido de los paquetes.
- Si `SOURCE_DATE_EPOCH` no se define explícitamente, el builder lo deriva del
  mayor timestamp de commit entre packages y branding fijados. Un resync
  administrativo puede cambiar ese epoch por defecto y, con ello, metadatos de
  build; para comparar bytes de builds antiguos/nuevos hay que fijar el mismo
  `SOURCE_DATE_EPOCH` o generar nueva evidencia de build.
- Procedimiento revisable tras cambios en packages/branding:
  1. Fusionar primero el cambio en el repo correspondiente; observar el SHA
     real del merge (nunca predecirlo ni usar una rama).
  2. Abrir PR en Linux que actualice `dependencies.lock` (y, cuando exista, el
     lock de composición) con SHAs completos y URLs oficiales; incluir en la
     descripción la comparación de huellas y la clasificación
     administrativo/build.
  3. Verificar `git cat-file -e <sha>^{commit}`, checkout limpio en ese commit,
     `make check-deps`, `make deps`, `make verify-deps`, `make validate`,
     `make test` y CI hosted.
  4. Si es solo administrativo, no se exige rebuild por contenido; si se va a
     usar como evidencia anclada al nuevo commit, ejecutar build nuevo bajo el
     lock actualizado (o comparar con `SOURCE_DATE_EPOCH` explícito y
     documentar diferencias de manifiesto).
  5. Si es build-relevant, reconstruir los paquetes afectados en chroot limpio
     con snapshot verificado e imagen builder fijada, reverificar fuentes,
     checksums, manifiesto y lock de composición, y no reutilizar artefactos de
     evidencia anteriores como si correspondieran al commit nuevo.
  6. Cambios de imagen builder o snapshot siguen sus procedimientos y locks
     propios; el lock de composición solo referencia sus hashes y falla cerrado
     si no coinciden. Nunca se edita `dependencies.lock` para "arreglar" un
     desajuste de toolchain/snapshot.
  7. Reversiones: nueva PR que fije commits anteriores completos; sin force
     push ni reescritura de locks publicados.

## 8. Ejemplo histórico (#9/#7)

> Este apartado conserva un ejemplo histórico de aplicación (#9/#7); no describe el estado
> post-fusión actual. Estado de H-01 en la integración 2026-12-30: `dependencies.lock` fija
> packages `35fcb1d1…` y branding `a68412ba…` (H-01 resuelta); `5ea69455…`, `deec668d…` y
> `cdc6cde3…` son baselines previos documentados en el corte histórico. Ver
> [PROJECT_STATUS.md](PROJECT_STATUS.md).

Estado medido con clones locales en el worktree del ciclo:

- Linux `main` `c8a80cc6a81659f2553c4cbaaf50dd89a139af36`; `dependencies.lock`
  SHA-256 `aef608a08b223f80aa56a7ead151fce5b148a2f024d95b2169a552857dfb3b88`
  fija packages `401b8352a083303215c0d7085ab617fb47eef102` y branding
  `5160e04c3f2d8d91f605bd1aa1dde5e10dcb0cd6`.
- packages `main` `0d3dc7c635009a52de967b0387ff0d07a886a8f2` (PR #9): el diff
  `401b8352..0d3dc7c6` solo modifica `.github/workflows/ci.yml` (4 líneas) y
  añade `tests/ci/test_ci_governance.py` (149 líneas). El subárbol `packages/`
  es idéntico (`d7492ea76ff92bc9eeac919b80eeaeb3f38ecbd7` en ambos); las
  huellas `pkgbuilds` (`5b45a433…`), `package_inputs` (`2f3891d9…`) y
  `license_inputs` (`058cf36c…`) son iguales. `full_tree` cambia
  (`c549ec71…` → `23981193…`).
- branding `main` `5e2d9e1bcc8a682345ac0365b412a5e726a4509a` (PR #7): el diff
  `5160e04c..5e2d9e1b` solo modifica `.github/workflows/ci.yml` (4 líneas) y
  añade `tests/ci/test_ci_governance.py` (148 líneas). `packages/branding/`
  (`14fefa3b…`), `branding/` (`0aa8a0e9…`) y `branding/LICENSE`
  (`fb995ef4…`) son idénticos; `pkgbuilds` (`b5dcc45a…`), `package_inputs`
  (`e0751fbf…`), `branding_assets` (`a1791f39…`) y `license_inputs`
  (`66336af5…`) son iguales. `full_tree` cambia (`8b995850…` → `42eb0852…`).

Clasificación: ambos son cambios **solo-CI/administrativos**; no cambian
PKGBUILDs, fuentes empaquetadas, assets de branding, licencias ni dependencias.
No requieren reconstrucción de paquetes por contenido. Sin embargo, la
referencia de `dependencies.lock` de Linux está obsoleta respecto de los mains
actuales y debe actualizarse mediante una PR revisada que fije
`0d3dc7c635009a52de967b0387ff0d07a886a8f2` y
`5e2d9e1bcc8a682345ac0365b412a5e726a4509a`. Con el builder actual, ese resync
cambia el manifiesto de inputs stageado (2 archivos nuevos y 2 workflows
modificados; `build-inputs.host` ilustrativo `0830d330…` → `2301c854…`) y el
`SOURCE_DATE_EPOCH` por defecto (máximo de timestamps de commit:
`1797453761` → `1797513747`, +59986 s). Por tanto, la evidencia de un build
anterior sigue anclada a los commits antiguos; si se requiere evidencia nueva
para los commits resincronizados, debe ejecutarse un build nuevo (o fijar
explícitamente el mismo `SOURCE_DATE_EPOCH` y documentar las diferencias del
manifiesto).

## 9. Ejemplos verificables

`tests/ci/test_dependencies_lock_semantics_examples.py` es autocontenido
(Python stdlib + `git` local, sin red ni contenedores), crea repositorios
temporales y comprueba con las reglas anteriores: commit solo-CI, cambio de
PKGBUILD, cambio de asset branding con regeneración de tarball, cambio de
licencia empaquetada vs documental, cambio de dependencia, script empaquetado
vs generador no empaquetado, cambio de documentación y merge administrativo
múltiple; también verifica rechazo de symlinks en scopes y que el hash de árbol
completo cambia aunque los hashes de build no. Ejecución:

```bash
python3 -m unittest discover -s tests/ci \
  -p 'test_dependencies_lock_semantics_examples.py' -v
```

## 10. Límites y riesgos

- El lock de composición es una propuesta documental: no existe aún el archivo
  ni un verificador integrado en `build-packages.sh`; su adopción requiere PR
  futuro con scripts, tests y compatibilidad explícita.
- `dependencies.lock` sigue siendo la única autoridad que los scripts actuales
  consumen; los hashes derivados no sustituyen firmas, checksums de paquetes ni
  el manifiesto de release.
- El builder actual hashea el árbol completo y deriva `SOURCE_DATE_EPOCH` de los
  commits: un cambio administrativo no es invisible para `build-inputs`.
- `arch-snapshot.lock` sigue siendo un input externo por build y la imagen
  builder es local/experimental (`release_ready=false`); nada de esto constituye
  reproducibilidad de release ni cierre de ZK-020/ZK-030/ZK-032/ZK-007.
- SHA-1 de Git se usa como identidad de commit del ecosistema actual; no se
  presenta como resistencia criptográfica a colisiones de largo plazo ni como
  prueba de integridad de materiales externos.
