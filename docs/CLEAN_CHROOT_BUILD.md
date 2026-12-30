# Build de paquetes en chroot limpio (ZK-020)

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

`scripts/build-packages.sh` construye los diez paquetes propios (siete de `zankouria-packages` —incluido `hardware-probe`— y tres de `zankouria-branding`) con
`mkarchroot` + `arch-nspawn` y `makepkg --syncdeps` ejecutado como usuario no
root dentro de un contenedor Arch aislado, sin flags de omisión de integridad
(`--skipinteg`, `--skippgpcheck`, `--skipchecksums`).
El chroot, las fuentes estageadas y el staging del build viven en un volumen
Docker POSIX (`/var/tmp/zankouria-build`), nunca en un workspace NTFS/FUSE.
El script host no ejecuta `makepkg` ni el pipeline como root; Docker se ejecuta
como el usuario del host y los resultados se copian a `out/` con su UID/GID.

Este documento describe el hardening del builder. **ZK-020 sigue `PARTIAL`**:
no hay un build e2e positivo con un snapshot Arch D real en este cambio, la
cadena de confianza de producción (ZK-030/ZK-007) no existe y no se declara
reproducibilidad de release ni integración A+B en `main`.

## Modos de build y reglas fail-closed

`ZANKOURIA_BUILD_MODE` selecciona uno de estos modos canónicos. Si se omite, se
usa `snapshot-experimental` cuando hay variables de snapshot o
`rolling-experimental` solo con `ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1`.
Los alias heredados `snapshot-authenticated` y `release-production` se aceptan
solo como mapeo a `snapshot-experimental` y `production-release`,
respectivamente, con aviso; no habilitan ningún camino release.

| Modo | Requisitos | Resultado |
|---|---|---|
| `rolling-experimental` | `ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1`; sin variables de snapshot ni `ZANKOURIA_TRUST_DOMAIN`; imagen builder fijada por `builder-image/builder-image.lock.json` verificada (ID/config/layers/plataforma/toolchain) sin fallback; usa red y caché compartida de prueba | Clasificación `NON-REPRODUCIBLE/experimental`; marcador `NON-REPRODUCIBLE-EXPERIMENTAL.txt`; keyring de la imagen fijada; nunca release ni reproducible |
| `snapshot-experimental` | Variables canónicas de snapshot; dominio `zankouria-test` o `zankouria-production`; lock/manifiesto/checksums/DBs/keyring/pacman.conf válidos; `verify-arch-snapshot` con contrato experimental v1, pin versionado y fresco; imagen builder fijada por `builder-image/builder-image.lock.json` verificada (ID/config/layers/plataforma/toolchain) sin fallback; inputs exactos | Clasificación `snapshot-experimental`; `--network none`; sin caché compartida; snapshot/config/lock/inputs `:ro`; reporte experimental `release_ready=false`; no es release |
| `release-candidate` | Falla cerrado **antes** de verificar snapshot o invocar Docker | Cadena de confianza de producción no aprobada (ZK-030, ZK-007); `release_ready=false` no autoriza release |
| `production-release` | Falla cerrado **antes** de verificar snapshot o invocar Docker | Cadena de confianza de producción no aprobada (ZK-030, ZK-007); `release_ready=false` no autoriza producción |

Reglas explícitas:

- `rolling-experimental` no admite variables de snapshot ni
  `ZANKOURIA_TRUST_DOMAIN`; tampoco se puede combinar
  `ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1` con un modo snapshot/release.
- `snapshot-experimental` usa `--network none`, no monta el volumen de caché
  compartida y monta snapshot, `pacman.conf`, lock, `inputs` y
  `build-inputs.json` en solo lectura. La caché es efímera del contenedor.
- `rolling-experimental` conserva de forma explícita y documentada `--network
  host` y el volumen `zankouria-pacman-cache`; es una excepción de prueba
  técnica `NON-REPRODUCIBLE/experimental`, nunca un camino release. Sus
  dependencias y repos son rolling/red, no fijados por snapshot; la imagen
  builder (y su keyring) sigue fijada y verificada por el lock.
- `release-candidate` y `production-release` (y el alias `release-production`)
  fallan cerrado con mensaje explícito que menciona ZK-030 y ZK-007. Ningún
  `release_ready=false` ni reporte experimental puede autorizar producción.
- El contenedor ya **no** usa `--privileged`: se ejecuta con `--cap-drop=ALL`
  y una allowlist explícita de 12 capacidades (`CHOWN`, `DAC_OVERRIDE`,
  `FSETID`, `FOWNER`, `KILL`, `SETGID`, `SETUID`, `SETPCAP`, `SYS_CHROOT`,
  `SYS_ADMIN`, `MKNOD`, `SETFCAP`), `--security-opt=no-new-privileges=true`,
  seccomp por defecto de Docker, `--cgroupns=private` y sin `--device`.
  `mkarchroot`/`arch-nspawn` necesitan `SYS_ADMIN` y remontar
  `/sys/fs/cgroup` en lectura/escritura dentro del cgroup namespace privado
  (lo hace el inner y falla cerrado si no puede). El contenedor root sigue en
  la TCB del builder y no se presenta como frontera de seguridad de release.
- **Imagen builder versionada obligatoria en modos experimentales:**
  `build-packages.sh` consume `builder-image/builder-image.lock.json` y ejecuta
  `builder-image/verify-image.py --locked-local-image` antes de crear el build.
  Se exige la imagen local fijada
  `zankouria-builder:2026-12-16-v1` con ID/digest de config
  `sha256:18ac9b4b33f0adc50eea65e5463bcad46bc09974e45208cae28afeb4433340f1`,
  definición `dd11b88302356d86fd5bf80b03f4bd21a875b7ab8785732323f75429d778d413`,
  plataforma `linux/amd64`, labels, entorno, usuario, 5 layers/diffIDs y los
  219 paquetes/toolchain exactos (`Python 3.14.10`, `pacman 7.1.0.r9.g54d9411-4`,
  `makepkg (pacman) 7.1.0`, `devtools 1:1.5.3-1`) mediante `docker image
  inspect` y un sondeo runtime ejecutado por el `image_id` inmutable. Se
  rechaza pull implícito, cualquier sustitución por otro tag/digest,
  plataforma/arquitectura incorrecta, lock alterado o toolchain distinta; no
  hay fallback automático a `archlinux:latest`. El lock guarda también el
  origen local (`local_only`, `published=false`, `registry_pushed=false`,
  `repo_digests=[]`), el archivo OCI/docker-save local
  (`sha256=96be30d5…`, tamaño 1532210176, manifiesto/config/layers) y los
  hashes de artefactos/herramientas de verificación. Opcionalmente,
  `ZANKOURIA_BUILDER_OCI_ARCHIVE` verifica ese archivo OCI (SHA-256 del tar,
  `oci-layout`, `index.json`, manifiesto/config/layers, plataforma y
  `manifest.json` híbrido). `rolling-experimental` solo se selecciona
  explícitamente con `ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1`, exige la misma
  imagen fijada por lock/verificación y queda marcado
  `NON-REPRODUCIBLE/experimental`; nunca se autoselecciona ni usa
  `archlinux:latest` como default/fallback si falta la imagen fijada. La imagen incluye `python3`; el inner conserva su preflight
  `command -v python3`. Solo se aceptan las URLs de `zankouria-packages` y
  `zankouria-branding` fijadas en `dependencies.lock`; clave dev, lock,
  `pacman.conf` y verificador deben ser archivos regulares (no symlinks). El
  staging copia únicamente el árbol rastreado del commit fijado con
  `git archive --format=tar HEAD`, excluyendo archivos ignorados/no versionados.
- `build-inputs.py` aplica una allowlist cerrada de rutas y `kind` por modo:
  rechaza entradas no declaradas, `kind` incoherente, configs de snapshot en
  rolling o configs obligatorias ausentes en snapshot; la clave dev solo se
  admite en la ruta declarada del paquete `zankouria-keyring`.

## Verificador: contrato experimental común v1 y pin

El builder resuelve el ejecutable en este orden:
`ZANKOURIA_VERIFIER_PATH` si está definido, si no
`tools/zk032/verify-arch-snapshot` del repo, si no `verify-arch-snapshot` en
`PATH`. Exige archivo regular y ejecutable. Calcula su SHA-256 de forma
independiente y lo compara con el pin versionado `config/verify-arch-snapshot.sha256`
(una línea con 64 hex; ausencia, vacío, placeholder, múltiples líneas o
discrepancia = fallo cerrado antes de invocar el verificador). El pin actualizado corresponde al SHA-256 verificado del script endurecido
por el equipo de build en `00c98e5d67d50dd1a956cf62aed0a3c66356b46d`:
`206686d15444bce416463b32263523fdd60d87f74958f64fda5db898ba1f2ee8`.
No se usa auto-hash circular ni el JSON del reporte como pin.

Invocación en `snapshot-experimental` (job experimental explícito):

```bash
verify-arch-snapshot \
  --snapshot-dir "$ZANKOURIA_ARCH_SNAPSHOT_DIR" \
  --snapshot-id "$ZANKOURIA_ARCH_SNAPSHOT_ID" \
  --lock "$ZANKOURIA_ARCH_SNAPSHOT_LOCK" \
  --trust-domain "$ZANKOURIA_TRUST_DOMAIN" \
  --allow-pending-zk-030 \
  --report "$BUILD_PATH/arch-snapshot-verification.json"
```

No se acepta rc=0 con JSON arbitrario. El builder exige conjuntamente:

- exit code 0 y reporte regular no symlink;
- JSON estricto UTF-8 sin BOM, sin claves duplicadas, sin floats/`NaN`/constantes;
- claves exactas de nivel superior: `schema_version`, `result`, `scope`,
  `trust_domain`, `snapshot_id`, `lock_sha256`, `generated_at`, `verification`,
  `release_ready`, `blockers` (sin claves faltantes ni extra);
- `schema_version == 1` entero, `result == "pass"`, `scope == "experimental"`,
  `trust_domain == "upstream-arch"`;
- `verification` exacto con `performed == true`, `verifier` exacto
  (`name == "verify-arch-snapshot"`, `version` no vacía, `sha256` 64 hex igual
  al SHA-256 calculado del archivo verificador y al pin versionado) y `checks`
  exacto con `lock_schema`, `file_hashes`, `package_signatures` y
  `database_integrity` todos `true` booleanos;
- `release_ready == false` booleano (cualquier `release_ready=true` se rechaza);
- `blockers` lista sin duplicados que contiene `ZK-030` y `ZK-007`;
- `snapshot_id` y `lock_sha256` iguales al snapshot/lock actuales;
- `generated_at` RFC3339 UTC `Z` real, no futuro y con antigüedad máxima
  `ZANKOURIA_VERIFIER_MAX_AGE_SECONDS` (entero positivo configurable, defecto
  300 s). No se reutiliza un reporte viejo: cada build usa un directorio nuevo
  y rechaza un reporte preexistente.

Al pasar se registra `verification_status=experimental-pass`,
`release_ready=false`, blockers, versión/hash/fecha/hash del reporte y checks en
`manifest.json` y `arch-build-reference.json`; el reporte se conserva en
`out/builds/<id>/arch-snapshot-verification.json` y su hash se revalida tras el
build. El verificador criptográfico real es el prototipo experimental de PR #8
(ZK-032), no una cadena de confianza de producción.

## Inputs de build, staging exacto y `build_inputs_sha256`

Antes de Docker, el host:

1. Ejecuta `fetch-dependencies.sh --verify` (checkouts limpios en los SHA de
   `dependencies.lock`; el lock no se modifica en este cambio).
2. Crea `out/builds/<id>/inputs/` con exactamente:
   - `sources/zankouria-packages/` y `sources/zankouria-branding/` copiados sin
     `.git`; la clave pública dev `zankouria-dev.gpg` se inserta en la ruta del
     PKGBUILD de `zankouria-keyring` como input declarado (si el checkout ya
     tuviera un archivo distinto, falla cerrado);
   - `config/dependencies.lock`;
   - en `snapshot-experimental`: `config/arch-snapshot.lock`,
     `config/pacman.conf`, `verifier/verify-arch-snapshot` (copia del
     verificador pinneado) y `config/verify-arch-snapshot.sha256` (pin).
3. Genera `out/builds/<id>/build-inputs.host.json` (manifiesto host inicial,
   nunca se sobrescribe) con `scripts/build-inputs.py`:
   - `schema_version: 1`, `mode`, `inputs[]` ordenado por ruta con
     `path/kind/sha256/size_bytes` (clasifica `pkgbuild`, `source_archive`,
     `source_file`, `patch`, `dev_public_key`, `dependencies_lock`,
     `snapshot_lock`, `pacman_conf`, `verifier`, `verifier_pin`);
   - `external_inputs`: SHA-256 de `dependencies.lock`, commits fijados de
     packages/branding, imagen builder (`ref` = tag fijado y `digest` =
     `image_id` inmutable verificado por el lock), hashes de los scripts
     del builder, e en snapshot la identidad/hashes de lock, manifiesto,
     checksums, pacman.conf, keyring fijado (paquete/versión/directorio/hashes)
     y verificador (hash, valor esperado del pin y hash del archivo de pin).
4. Verifica el staging exacto (`verify`) antes de Docker y lo pasa al
   contenedor montado read-only en `/inputs` y `/build-inputs.host.json:ro`.

Representación canónica documentada: JSON UTF-8 sin BOM, claves ordenadas,
separadores compactos `(',', ':')`, sin whitespace extra, enteros/cadenas/listas/
objetos, `allow_nan=False`. El SHA-256 del manifiesto host se pasa como
`BUILD_INPUTS_HOST_SHA256`.

Dentro del contenedor, el inner:

- verifica que `/build-inputs.host.json` coincide con
  `BUILD_INPUTS_HOST_SHA256` y que `/inputs` contiene exactamente los archivos
  declarados con hash y tamaño correctos (faltante, extra, alterado o symlink =
  fallo cerrado);
- verifica `verify-tree` de cada árbol fuente copiado a `$SRC_STAGE` y, antes de
  cada paquete, del subárbol del paquete;
- añade `container_inputs` con versiones exactas de toolchain
  (`pacman_version`, `devtools_version`, `makepkg_version`, `gpg_version`,
  `chroot_pacman_version`, `chroot_makepkg_version`), hashes de
  `/etc/makepkg.conf` del contenedor, chroot base y chroot de build, hashes de
  `pacman.conf` fuente/efectivo, `keyring_source`, UID/GID interno de builder,
  política sin sudoers/sin binario sudo, `chroot_no_new_privileges`,
  `dependency_installation` y `source_verification`; finaliza el JSON canónico
  como `stage/build-inputs.json` **en ruta distinta** del manifiesto host,
  calcula `build_inputs_sha256` sobre esos bytes finales (sin incluirse a sí
  mismo, no circular), escribe `build-inputs.sha256` y lo registra en
  `manifest.json` y `arch-build-reference.json`. `build-inputs.host.json`
  (host) y `build-inputs.json`/`build-inputs.sha256` (final) se persisten en
  `out/builds/<id>/`.
- El host post-build verifica de forma separada e inequívoca:
  1. `build-inputs.host.json` conserva el SHA-256 host inicial y el staging
     `/inputs` sigue coincidiendo (`verify --expected-sha256`), sin sobrescribir
     ni comparar el manifiesto final contra el SHA host;
  2. `build-inputs.json` final existe, coincide con `build-inputs.sha256` y con
     `build_inputs_sha256` de `manifest.json`/`arch-build-reference.json`, y
     `verify-final` comprueba que es canónico, que es exactamente
     `build-inputs.host.json` + `container_inputs` y que ambos hashes esperados
     coinciden.
  Cualquier alteración registra `reason=build-inputs-changed` (host/staging) o
  `reason=build-inputs-final-changed` (manifiesto final) y detiene la
  publicación. `finalize` rechaza escribir sobre el manifiesto host.

`build-inputs.json` final no se incluye en su propio digest y `manifest.json`/
hashes de artefactos se generan después; no hay dependencia circular.

## Snapshot, keyring fijado y contrato de contenido

El host valida en `snapshot-experimental` (fallo cerrado):

- `arch-snapshot.lock` estricto (esquema D cerrado, sin claves desconocidas,
  sin placeholders ni huellas ancla; `trust_domain` `zankouria-test` o
  `zankouria-production` e igual a `ZANKOURIA_TRUST_DOMAIN`; `upstream-arch`
  rechazado para el perfil Zankouria);
- `ARCH-SNAPSHOT.json` estricto (`kind=zankouria.arch-snapshot`,
  `architecture=x86_64`, `arch_snapshot_id` y fecha coherentes con el lock,
  `captured_at_utc` UTC), repositorios `core` y `extra` con DBs regulares,
  tamaño y SHA-256 coincidentes;
- keyring fijado del snapshot: `package=archlinux-keyring`, `version`,
  `extracted_directory` relativa segura y `extracted_files` exactamente
  `archlinux.gpg`, `archlinux-trusted`, `archlinux-revoked` con
  `path/sha256/size_bytes`; los archivos reales existen, no son symlinks y
  coinciden en tamaño y SHA-256;
- `checksums.sha256` fija `ARCH-SNAPSHOT.json`, las DBs `core`/`extra` y los
  archivos del keyring con sus hashes; el árbol exacto del snapshot no contiene
  faltantes, extras ni symlinks y cada entrada de checksums tiene su hash real.
  Se permite `checksums.sha256` y, si existiera, `checksums.sha256.sig`;
- `pacman.conf` estricto según la sección siguiente y referencia de keyring en
  el manifiesto.

Dentro del contenedor, el inner vuelve a validar lock/manifiesto/DBs/keyring/
checksums/árbol efectivamente montado en `/arch-snapshot` y compara los hashes
con los pins del host y del staging; cualquier diferencia falla cerrado. El
keyring del snapshot se instala en `/usr/share/pacman/keyrings/archlinux.*` del
contenedor y del chroot y se inicializa/puebla el `GPGDir` con
`pacman-key --gpgdir ... --init` y
`pacman-key --gpgdir ... --populate-from /usr/share/pacman/keyrings --populate archlinux`.
En `snapshot-experimental` no se usa el keyring de la imagen base como ancla.
En `rolling-experimental` sí se usa el keyring rolling de la imagen, marcado
explícitamente `keyring_source=rolling-image-experimental`. El host y el inner
revalidan hashes de lock/manifiesto/checksums/pacman.conf/keyring/reporte e
inputs antes y después del build; un cambio registra
`reason=snapshot-immutability-changed`.

## Productor de bundle offline de snapshot (contrato offline snapshot v1.0)

`scripts/export-offline-bundle.sh` genera el bundle offline autocontenido
definido por el contrato `zankouria offline snapshot contract v1.0`
(contrato interno de build, versión 1.1), alineado con el consumidor
`zankouria-packages/.github/workflows/scripts/clean_chroot_contract.py
validate-offline-bundle --stage hashes`. No publica, no usa red, no crea claves
y no declara release (`release_ready=false`, blockers `ZK-030`/`ZK-007`).

```bash
scripts/export-offline-bundle.sh \
  --snapshot-dir /ruta/snapshot-verificado \
  --lock /ruta/arch-snapshot.lock \
  --pacman-conf /ruta/pacman.conf \
  --trust-domain zankouria-test \
  --output /ruta/nuevo-bundle
```

Layout exacto (sin symlinks ni archivos extra):

```text
<bundle-root>/
  OFFLINE-BUNDLE.json
  arch-snapshot.lock
  snapshot/
    ARCH-SNAPSHOT.json
    checksums.sha256
    repos/...                         # DBs, paquetes y .sig del manifiesto
    keyring/...                       # keyring fijado extraido
  config/
    pacman.conf
    mirrorlist.conf
    keyring.conf
    verification.json                 # solo si verification_report.used=true
```

El productor valida antes de escribir y falla cerrado: exige que el snapshot
tenga el árbol exacto derivado de `ARCH-SNAPSHOT.json` y `checksums.sha256`
(sin `pacman.conf` dentro de `snapshot/`), que el lock esquema D coincida con
`arch_snapshot_id`, `manifest_sha256`, `checksums_sha256` y dominio
(`zankouria-test`/`zankouria-production`; nunca `upstream-arch`), que
`pacman.conf` cumpla la política estricta existente (`Architecture=x86_64`,
`SigLevel`/`LocalFileSigLevel`/`RemoteFileSigLevel`, rutas aisladas, sin
`Include`/`TrustAll`/`Never`/`Optional`, `Server` local de snapshot,
`[zankouria]` con `DatabaseRequired` si existe) y que las DBs referenciadas
estén fijadas en checksums. El lock validado se conserva byte a byte (sus
hashes ya son los reales del snapshot), de modo que la cadena de hashes no
tiene ciclos: `OFFLINE-BUNDLE.json.lock.sha256` fija el lock; el lock fija
manifiesto/checksums; `checksums.sha256` fija el snapshot; `OFFLINE-BUNDLE.json`
fija `config/*` (incluido `verification.json`, que referencia
`lock_sha256`). `OFFLINE-BUNDLE.json` declara además identidad, dominio,
procedencia (`source_kind`, `captured_at_utc`, `snapshot_base_url`,
`generated_at_utc`, `generator`) y `verification_report.used`
(`false` o `true` con reporte experimental v1 validado estructuralmente).
`config/mirrorlist.conf` lista un `Server` local por cada repo de
`pacman.conf`; `config/keyring.conf` fija versión/directorio/hashes/tamaños del
keyring del manifiesto y el `GPGDir` de `pacman.conf`.

La escritura es atómica en un directorio temporal y solo se renombra al destino
tras la autovalidación completa; se rechaza un `--output` existente y no quedan
bundles parciales ante fallo. `provenance.generated_at_utc` es dinámico por
defecto; `--generated-at-utc` permite fijarlo en pruebas de reproducibilidad
(dos bundles con los mismos inputs y timestamp fijo son idénticos byte a byte;
con distinto timestamp solo cambia `OFFLINE-BUNDLE.json` y su hash).
`--verification-report` incluye un reporte experimental v1 previo cuyo
`lock_sha256` coincide con el lock real. El productor no modifica el snapshot,
lock ni `pacman.conf` de entrada. La prueba cruzada contra el consumidor
packages se ejecuta en entorno temporal con
`validate-offline-bundle --bundle-dir ... --expected-snapshot-id ...
--expected-trust-domain ... --allowed-trust-domains ... --stage hashes`.

## Configuración efectiva de pacman en el chroot

`pacman.conf` fuente (snapshot) se valida en el host con:

- `[options]` obligatoria: `Architecture=x86_64`, `SigLevel` global solo
  `Required DatabaseOptional` o `Required DatabaseRequired`,
  `LocalFileSigLevel=Required`, `RemoteFileSigLevel=Required`, `GPGDir`,
  `DBPath`, `CacheDir`, `LogFile`, `HookDir` absolutos, normalizados y aislados
  (sin `/home`, `/mnt`, `/media`, `/root`, `/Users`, sin `..`, sin rutas bajo
  montajes read-only `/arch-snapshot`, `/sources`, `/out`, `/keys`);
- sin `Include`, `RootDir`, `XferCommand`, `CacheServer`, secciones
  desconocidas, placeholders, `TrustAll`, `Never`, `Optional` de paquete,
  `PackageOptional`, `PackageNever`, `PackageTrustAll`, `DatabaseNever` ni
  `DatabaseTrustAll`;
- repositorios permitidos `[core]` y `[extra]` obligatorios y `[zankouria]`
  opcional. `[core]`/`[extra]` usan exactamente
  `SigLevel = Required DatabaseOptional` (la DB upstream no tiene `.sig`; su
  integridad depende del hash fijado en manifiesto/checksums y del verificador).
  `[zankouria]` usa exactamente `Required DatabaseRequired`, nunca
  `DatabaseOptional`. `Server` solo `file:///arch-snapshot/repos/$repo/os/$arch`
  o la ruta literal del repo; sin servidores remotos ni mirrorlists.

El inner escucha el `pacman.conf` montado, valida su hash y la visibilidad de
repos, y tras `mkarchroot`:

0. Valida el hash del `pacman.conf` original montado y del staging contra
   `SNAPSHOT_CONF_SHA256` antes de derivar la copia efectiva en
   `$WORK/pacman.conf`; la derivación (añadir `NoExtract` si falta y el
   endurecimiento rolling) se registra con hash efectivo separado
   (`effective_pacman_conf_sha256`) y no se compara contra el hash original del
   snapshot. Alteraciones del original o del staging siguen fallando cerrado.
1. copia el `pacman.conf` al chroot, conserva el keyring fijado y ejecuta
   `arch-nspawn "$CHROOT_ROOT" pacman-conf` para capturar la configuración
   efectiva real del chroot (`logs/effective-pacman-conf.txt`);
2. valida esa salida con `scripts/check-effective-pacman.py --mode ... --input
   ... --source-conf ...`: comprueba expansión real de `SigLevel`, ausencia de
   políticas debilitadas, repositorios permitidos, `Server` exactos de snapshot,
   rutas aisladas, `mirrorlist`/`Include` no usados y coincidencia de
   Architecture/rutas/repos con la fuente. Devtools `arch-nspawn` añade los
   directorios de repo snapshot a `CacheDir`; el validador permite solo el
   `CacheDir` principal de la fuente más los directorios exactos
   `/arch-snapshot/repos/<repo>` derivados de los `Server` efectivos, y rechaza
   cualquier otra ruta adicional;
3. registra hashes del `pacman.conf` fuente, efectivo del contenedor, efectivo
   del chroot y logs de validación.

En `rolling-experimental`, el `pacman.conf` de la imagen se endurece a
`LocalFileSigLevel=Required` y `RemoteFileSigLevel=Required`, se rechazan
políticas debilitadas y se valida la salida efectiva con el mismo validador en
modo rolling (permite servidores remotos pero no `PackageOptional`/`Never`/
`TrustAll`, y mantiene la advertencia NON-REPRODUCIBLE).

## makepkg, `--verifysource` y build completo sin `--skipinteg`

Versiones verificadas en evidencia real de contenedor (`archlinux:latest`,
imagen local `18430017fe50`):

- `pacman 7.1.0.r9.g54d9411-4`;
- `makepkg (pacman) 7.1.0`, con `--help` mostrando `--verifysource`
  (descarga si hace falta y comprueba integridad; no extrae ni construye);
- `devtools 1:1.5.3-1`.

El inner verifica en tiempo de ejecución que `makepkg --verifysource` existe y
que la primera línea de `makepkg --version` del contenedor coincide con la del
chroot tras `mkarchroot`; si no, falla cerrado. Registra `makepkg_version`,
`pacman_version`, `devtools_version`, `chroot_makepkg_version`,
`chroot_pacman_version`, hashes de `makepkg.conf` y ejecuta, para cada paquete
y **antes** del build en chroot, como usuario `builder` no root (UID distinto
de 0; como root `makepkg` devuelve error 10):

```bash
runuser -u builder -- env \
  PKGDEST=... LOGDEST=... SRCPKGDEST=... SRCDEST=... BUILDDIR=... \
  makepkg --noconfirm --verifysource
```

No se pasan `--skipinteg`, `--skippgpcheck`, `--skipchecksums` ni equivalentes.
El directorio del PKGBUILD se deja read-only (`chmod -R a-w`) y se revalida su
árbol contra `build-inputs.json` antes y después de `--verifysource`. Los
PKGBUILDs fijados actuales usan `source=()` o la clave dev con `SKIP`; el log de
`makepkg --verifysource` se conserva sin ocultar avisos y el hash de la clave
dev embebida se valida aparte.

**Build completo sin `makechrootpkg`:** se inspeccionó `devtools 1:1.5.3-1` en
el contenedor real y `makechrootpkg` fija
`default_makepkg_args=(--syncdeps --noconfirm --log --holdver --skipinteg)`, sin
opción para quitarlo; por eso **no se usa `makechrootpkg`** en el camino de
construcción. En su lugar, el inner crea una copia limpia del chroot por paquete
(`cp -a --reflink=auto`), añade el usuario no root `builder` con UID/GID interno
distinto del host (default `65532:65532`), configura `/etc/makepkg.conf` de la
copia, elimina los binarios `sudo`/`sudoedit`/`su`/`doas`/`pkexec`/`run0`/
`systemd-run` de la copia y no crea sudoers para `builder`. Las dependencias
declaradas en `.SRCINFO` (`depends`, `makedepends`, `checkdepends`) se obtienen
con `makepkg --printsrcinfo` como `builder` no root, se validan con una lista
blanca de caracteres de paquete y se preinstalan como root en la copia del
chroot con `pacman -Sy --noconfirm --needed` antes de ejecutar el código de
build del PKGBUILD; si esas dependencias reinstalan binarios de elevación (por
ejemplo `polkit` instala `/usr/bin/pkexec`), la limpieza se repite de forma
centralizada inmediatamente después de preinstalar dependencias y antes de
invocar `/chrootbuild`. Después se ejecuta:

```bash
arch-nspawn "$copydir" --no-new-privileges=yes \
  --bind="$pkg_out/pkg:/pkgdest" \
  --bind="$pkg_out/log:/logdest" \
  --bind="$pkg_out/srcpkg:/srcpkgdest" \
  --bind="$pkg_out/src:/srcdest" \
  --bind-ro="$pkg_dir:/startdir" \
  --tmpfs="/tmp:mode=1777,nosuid,nodev,size=50%,nr_inodes=2m" \
  /chrootbuild
```

`/chrootbuild` ejecuta `runuser -u builder -- env HOME=/build SOURCE_DATE_EPOCH=...
PACKAGER=... makepkg --syncdeps --noconfirm --log --holdver`, sin ningún flag de
omisión de integridad. El PKGBUILD se monta read-only en `/startdir`; las
salidas viven en directorios externos enlazados en `/pkgdest`, `/logdest`,
`/srcpkgdest` y `/srcdest`. `arch-nspawn` conserva su manejo de bindings
`file://` del snapshot y keyring fijado; el `makepkg` completo revalida
checksums/firmas dentro del chroot con el keyring fijado. Si `--syncdeps`
detectara una dependencia no preinstalada, no hay `sudo` y el build falla
cerrado. Se registran
`chroot_build_method=arch-nspawn-makepkg-nonroot-sin-flags-de-omision`,
`build_makepkg_conf_sha256`, `preinstalled_deps` y los logs
`deps-<pkg>*`/`build-<pkg>.log`/`makepkg-<pkg>/`. La verificación previa no root
con `makepkg --verifysource` se mantiene como defensa en profundidad y para dar
error temprano antes de crear la copia del chroot.

### Aislamiento del contenedor y reducción de superficie (R2F-03)

- El host monta en el contenedor **solo** el directorio del build actual
  (`-v "$BUILD_PATH:/out"`), no todo `out/`: no se exponen otros builds,
  `out/packages` previos, reportes de otros builds ni el árbol completo del
  workspace. `/inputs`, `/build-inputs.host.json`, snapshot, lock y
  `pacman.conf` se montan además `:ro`; el montaje reescribe además
  `/out/inputs`, `/out/build-inputs.host.json` y
  `/out/arch-snapshot-verification.json` como `:ro` para que la vista
  escribible de `/out` no permita alterar los inputs ni el reporte del
  verificador.
- El usuario `builder` dentro del contenedor/chroot usa UID/GID interno
  `65532:65532` (configurable por `ZANKOURIA_INNER_BUILDER_UID/GID`, validado
  distinto de 0 y distinto de `HOST_UID/HOST_GID`). `HOST_UID/HOST_GID` se
  conservan solo para el `chown` final de artefactos a nombre del usuario host.
  El host crea `$BUILD_PATH` con `umask 022`/`chmod 0755` y `inputs` sin bits de
  escritura de grupo/otros; el inner escribe `/out` como root en el contenedor
  (ruta exacta del build). Al persistir, `finalize_build_output_permissions`
  ajusta ownership `HOST_UID:HOST_GID` y `go-w` **solo** a las rutas
  escribibles: `packages/`, `logs/`, `pkgmeta/` y los archivos raíz
  `manifest.json`, `SHA256SUMS`, `manifest.sha256`, `build-inputs.json`,
  `build-inputs.sha256`, `arch-build-reference.json` y
  `NON-REPRODUCIBLE-EXPERIMENTAL.txt`; no recorre `/out/inputs`,
  `/out/build-inputs.host.json` ni `/out/arch-snapshot-verification.json`, que
  permanecen como montajes `:ro`. Un proceso con UID `65532` no puede
  escribir `/out`, otros builds, `out/packages` ni el manifiesto host, aunque
  escape del chroot.
- El PKGBUILD se valida con `verify-tree`, se deja read-only
  (`chmod -R a-w`) y se evalúa **como `builder` no root** (antes se hacía
  `source ./PKGBUILD` como root en el contenedor); la evaluación usa entorno
  saneado (`env -i`) y `--noprofile --norc`.
- Se eliminan los binarios `sudo`/`sudoedit`/`su`/`doas`/`pkexec`/`run0`/
  `systemd-run` de la copia del chroot y no se crea sudoers para `builder`; la
  limpieza/verificación está centralizada en `sanitize_chroot_elevation`, se
  ejecuta al preparar la copia, **de nuevo después de instalar dependencias**
  (polkit/KDE pueden reinstalar `pkexec`) y otra vez al inicio de
  `chrootdeps`/`chrootbuild`. `/etc/makepkg.conf` de la copia fija
  `PACMAN_AUTH=(/bin/false)` para que `--syncdeps` no pueda elevar privilegios
  por `sudo`/`su`/`doas`; las dependencias se preinstalan como root antes de
  lanzar el `makepkg` no root. Si faltara una dependencia, `--syncdeps` falla
  cerrado. El `arch-nspawn` del build usa `--no-new-privileges=yes` para que
  binarios setuid no eleven privilegios dentro del chroot. Un PKGBUILD no
  confiable sigue ejecutándose como `builder` (no root) en un chroot sin
  `sudo` y sin acceso de escritura al `/out` del contenedor.
- **Perfil de capacidades sin `--privileged`:** el contenedor usa
  `--cap-drop=ALL`, las 12 capacidades de la allowlist del inner,
  `--security-opt=no-new-privileges=true`, seccomp por defecto de Docker y
  `--cgroupns=private`; no se añade `--device`, de modo que `/dev` conserva
  solo los dispositivos básicos por defecto de Docker (sin dispositivos de
  bloque ni `/dev/mem`, `/dev/kmem`, `/dev/port`, `/dev/kmsg`, `/dev/kvm`,
  `/dev/dri`). El inner verifica al arrancar `CapEff`/`CapBnd` exactos,
  `NoNewPrivs=1`, `Seccomp=2` y la lista de `/dev`, remonta `/sys/fs/cgroup`
  `rw` dentro del cgroup namespace privado y registra el resultado en
  `container_inputs`/`manifest.json`; si el perfil no coincide, falla cerrado
  antes de `mkarchroot`.
- **Límites que permanecen:** el contenedor sigue siendo rootful (Podman
  rootless no está disponible y Docker no acepta `--userns=private` en este
  host), `CAP_SYS_ADMIN` es necesaria para mounts/namespaces/btrfs y el
  remontaje de cgroup2, y el root del contenedor permanece en la TCB del
  builder. Un PKGBUILD no confiable no debe considerarse aislado frente a una
  vulnerabilidad del kernel, del runtime de contenedores o del propio root del
  builder. No se declara release ni frontera de seguridad.

## Otras limitaciones y estado

- El pin del verificador corresponde al hash endurecido del build
  (`206686d15444bce416463b32263523fdd60d87f74958f64fda5db898ba1f2ee8`, commit `00c98e5d67d50dd1a956cf62aed0a3c66356b46d`); las pruebas cruzadas reales
  productor→validador y productor→consumidor están en el informe y evidencias
  del ciclo.
- No hay build e2e positivo con snapshot D real: las pruebas de contrato usan
  dobles controlados de Docker/verificador/stat y fixtures de snapshot; las
  comprobaciones reales ejecutadas son versiones de toolchain,
  `makepkg --verifysource` no root/root, `pacman-key`/`pacman-conf`, pruebas
  cruzadas del reporte real y prueba de flujo de chroot con `mkarchroot`/
  `arch-nspawn`/`makepkg` no root en contenedor (ver informe/evidencias).
  La construcción completa de los paquetes con snapshot D sigue pendiente
  de D/ZK-032/ZK-030.
- Inmutabilidad parcial (R2F-04): el host valida el árbol exacto del snapshot
  antes de Docker y el inner lo revalida dentro del contenedor; tras el build el
  host recomprueba lock, manifiesto, checksums, `pacman.conf`, keyring y
  reporte, pero no rehashea cada paquete del snapshot en host (mitigado por
  montaje `:ro` y validación inner).
- **Límite de la imagen fijada:** ni en `snapshot-experimental` ni en
  `rolling-experimental` se usa `archlinux:latest` como default o fallback; el
  build exige la imagen local `zankouria-builder:2026-12-16-v1` con ID
  `sha256:18ac9b4b…` y lock/verificación válidos. Es una imagen experimental
  local (no publicada en registry); el digest de imagen es inmutable para la
  composición construida, pero no equivale a reproducibilidad byte a byte del
  proceso `docker build`. La segunda construcción independiente
  (`sha256:22ce555d…`) produjo contenido/FS y manifiesto de paquetes iguales
  pero ID distinto por `Created`, timestamps de history, IDs de
  contenedor/parent y mtimes de directorios/whiteouts del builder legacy de
  Docker 29.10.2; no hay BuildKit/buildx para reescribir timestamps en este
  host. Se mantiene la receta y se documenta la diferencia; no se declara
  release ni reproducibilidad binaria de la imagen.
- La imagen builder incluye `python3` desde el arranque; la imagen stock
  `archlinux:latest` (ID histórico `18430017fe50`; el tag local actual tampoco
  lo trae) no se usa en ningún modo experimental. Tanto `snapshot-experimental`
  como `rolling-experimental` exigen el lock/verificación de imagen; el inner
  conserva el preflight `command -v python3` como defensa en profundidad. En
  rolling los repos Arch siguen siendo rolling/red y el resultado se clasifica
  `NON-REPRODUCIBLE/experimental`. No se ha ejecutado un build e2e de snapshot D en este carril.
- Estado actual (2026-12-30): `dependencies.lock` (H-01 resuelta) fija packages
  `35fcb1d1fb957dd1196ea45a163f58e02e43f601` y branding
  `a68412bae52b511acaac2afe493018ce8da1a3df` en la rama integrada
  `next/physical-validation-integration`; el conjunto esperado es de diez paquetes:
  `zankouria-base`, `zankouria-wallpapers`, `zankouria-branding`, `zankouria-kde-theme`,
  `zankouria-profiles`, `zankouria-cli`, `zankouria-keyring`, `zankouria-calamares`,
  `zankouria-calamares-config` y `hardware-probe` (Calamares declara `options=('!debug')`).
- Snapshot Arch de build:
  `arch-x86_64-2026-12-10-4eaab64d8457111e5bb1fad0d798d206453ef137d6ed548a4930b2c6398fb010`
  (696 paquetes; closure 696/696; manifest SHA-256 `e912ac02…`, checksums `7790af24…`).
  Los bloqueos previos de composición, snapshot, PGP upstream y builder fijado están
  resueltos en la rama integrada y verificados con pruebas de contrato. La ISO experimental
  de referencia `8890e149…` tiene QEMU 4/4 PASS y la validación
  física Live inicial reportó Bluetooth FAIL y Firefox ausente, corregidos en la rama
  integrada pendiente de reconstruir y revalidar la ISO. Los registros de
  `de681ebb`/`c91df2d7` son históricos.
- La clave dev `out/zankouria-dev-key.gpg` (o `ZANKOURIA_DEV_KEY_FILE`) es
  material de desarrollo (`development-public-key-not-for-release`); no se
  copian claves privadas ni se firman paquetes.
- El workflow hosted de Linux sigue siendo validación no-release; no ejecuta
  Docker/build real.

## Construcción, salida y pruebas

```bash
make deps
make validate
make test
make test-build-contract

# Verificación operativa local de la imagen builder fijada (OCI opcional)
python3 builder-image/verify-image.py --locked-local-image
python3 builder-image/verify-image.py --locked-local-image \
  --oci-archive /ruta/zankouria-builder-2026-12-16-v1.docker-archive.tar

# Snapshot experimental (no-release; pin, verificador e imagen fijada requeridos):
ZANKOURIA_BUILD_MODE=snapshot-experimental \
ZANKOURIA_ARCH_SNAPSHOT_ID=arch-x86_64-... \
ZANKOURIA_ARCH_SNAPSHOT_DIR=/ruta/snapshot \
ZANKOURIA_ARCH_SNAPSHOT_LOCK=/ruta/arch-snapshot.lock \
ZANKOURIA_TRUST_DOMAIN=zankouria-test \
ZANKOURIA_PACMAN_CONF=/ruta/snapshot/pacman.conf \
  make build-packages

# Prueba experimental rolling (NON-REPRODUCIBLE):
ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1 make build-packages
```

Salida en `out/builds/<timestamp>-<modo>/`:

- `packages/`, `logs/`, `pkgmeta/` (incluye `arch-snapshot.lock` en snapshot);
- `manifest.json`, `manifest.sha256`, `SHA256SUMS`;
- `build-inputs.host.json` (manifiesto host verificado, intacto),
  `build-inputs.json` (final con `container_inputs`),
  `build-inputs.sha256`, y `build_inputs_sha256`/`build_inputs_host_sha256` en
  `manifest.json`;
- en `snapshot-experimental`: `arch-snapshot-verification.json`,
  `arch-build-reference.json`, `logs/builder-image-verification.log` (salida
  JSON de `verify-image.py --locked-local-image`), reporte conservado y
  metadata de verificación (`experimental-pass`, `release_ready=false`,
  blockers `ZK-030`/`ZK-007`).

`make test-build-contract` ejecuta pruebas positivas/negativas de contrato con
dobles controlados (sin contenedor real), incluido un camino exitoso simulado
que reproduce `inner finalize` → copia a `/out` → postcheck host con manifiesto
host y final separados y `verify-final`, más negativos de manifiesto final/host
alterado; también cubre: modos, release bloqueado, contrato
experimental v1 del reporte (rc0+JSON inválido, claves extra/duplicadas,
campos inválidos, checks falsos, `release_ready=true`, id/lock erróneos,
`generated_at` viejo/futuro, verificador/pin inválidos), pin ausente/vacío/
placeholder, staging de inputs faltante/extra/alterado/symlink, árbol/keyring
del snapshot, `pacman.conf` fuente y efectivo, y reglas estáticas del inner.
Las pruebas reales de toolchain/`makepkg --verifysource` se documentan en el
informe de evidencias; no se presentan como build e2e de snapshot.
