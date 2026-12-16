# Build de paquetes en chroot limpio (ZK-020)

`scripts/build-packages.sh` construye los seis paquetes propios con
`mkarchroot` y `makechrootpkg --syncdeps` dentro de un contenedor Arch aislado.
El chroot, las fuentes estageadas y el staging del build viven en un volumen
Docker POSIX (`/var/tmp/zankouria-build`), nunca en un workspace NTFS/FUSE.
El script host no ejecuta `makepkg` ni el pipeline como root; Docker se ejecuta
como el usuario del host y los resultados se copian a `out/` con su UID/GID.

Este documento describe el hardening del builder. **ZK-020 sigue `PARTIAL`**:
no hay snapshot Arch D verificado, `verify-arch-snapshot` no está implementado,
el keyring fijado del snapshot está pendiente (M-02) y no se declara
reproducibilidad de release ni integración A+B en `main`.

## Modos de build y reglas fail-closed

`ZANKOURIA_BUILD_MODE` selecciona uno de cuatro modos. Si se omite, se usa
`snapshot-authenticated` cuando hay variables de snapshot o
`rolling-experimental` solo con `ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1`.

| Modo | Requisitos | Resultado |
|---|---|---|
| `rolling-experimental` | `ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1`; sin variables de snapshot ni `ZANKOURIA_TRUST_DOMAIN`; red host y caché compartida permitidas | Clasificación `NON-REPRODUCIBLE/experimental`; marcador `NON-REPRODUCIBLE-EXPERIMENTAL.txt`; nunca release ni reproducible |
| `snapshot-authenticated` | Variables canónicas de snapshot; `ZANKOURIA_TRUST_DOMAIN` = `zankouria-test` o `zankouria-production`; lock/pacman/contenido válidos; ejecutable `verify-arch-snapshot` en `PATH` que devuelva 0 y genere reporte | Clasificación `snapshot-authenticated`; `--network none`; sin volumen de caché compartido; snapshot `:ro`; verificación registrada |
| `release-candidate` | Todo lo anterior con dominio `zankouria-production`; `offline_bundle.available=true`, `includes_package_files=true`, `bundle_sha256` real; `anchor_descriptor_path`; imagen fijada por `@sha256:<64 hex>` | Clasificación `release-candidate`; no es release firmado ni declara reproducibilidad |
| `release-production` | Como `release-candidate` y además descriptor `release/trust/zankouria-production-root.json` presente | Hoy falla cerrado porque el descriptor/ancla de producción (ZK-030) no existe |

Reglas explícitas:

- `rolling-experimental` no admite variables de snapshot ni `ZANKOURIA_TRUST_DOMAIN`;
  tampoco se puede combinar `ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1` con un modo
  de snapshot/release. Así una variable de entorno no puede elevar ni mezclar
  el nivel de confianza.
- Los modos de snapshot/release exigen `verify-arch-snapshot` en `PATH`. Si el
  verificador no existe, falla, no escribe reporte o el reporte no es JSON
  objeto, el build se detiene antes de invocar Docker y registra `FAILED`.
  `verify-arch-snapshot` es la interfaz D/ZK-032: este repositorio no implementa
  el verificador criptográfico ni simula firmas.
- `snapshot-authenticated` admite `zankouria-test` o `zankouria-production`.
  Los modos `release-*` rechazan `zankouria-test`; nunca se acepta dominio de
  test como producción ni al revés.
- `upstream-arch` identifica repos/paquetes Arch upstream (`[core]`, `[extra]`,
  `archlinux-keyring`); no es un dominio válido para `arch-snapshot.lock` ni
  para `ZANKOURIA_TRUST_DOMAIN` del perfil de snapshot Zankouria.
- En `rolling-experimental`, el `pacman.conf` efectivo del contenedor se
  endurece a `LocalFileSigLevel = Required` y `RemoteFileSigLevel = Required`
  (la imagen Arch trae `LocalFileSigLevel = Optional` por defecto) y se rechaza
  cualquier `TrustAll`, `Never` u `Optional` de paquete activo. Sigue siendo una
  prueba rolling no reproducible.
- Las variables de snapshot no son inferidas ni hay fallback silencioso a
  rolling.

## Entradas fijadas y frente B

`dependencies.lock` es la única fuente de los commits de fuentes. Los commits
fijados actualmente siguen siendo los antiguos (no se actualizó el lock en este
cambio):

- `ZANKOURIA_PACKAGES_SHA=de681ebb66205984c1d373472afc39f03efcb37a`
- `ZANKOURIA_BRANDING_SHA=c91df2d7b231b699eb3c52b51ef6dfe25606f5e6`

`scripts/fetch-dependencies.sh` valida ahora también la forma del archivo:
rechaza claves duplicadas, claves desconocidas y líneas inválidas. Antes de
compilar, el builder ejecuta `fetch-dependencies.sh --verify`, que exige que
ambos checkouts existan en `ZANKOURIA_PACKAGES_DIR` / `ZANKOURIA_BRANDING_DIR`,
tengan el origin del lock, estén limpios y en el SHA exacto. No se modifica
ningún checkout: las fuentes se copian a un staging POSIX temporal.

B corrigió los PKGBUILDs en ramas locales con commits posteriores
(`zankouria-packages` `6625807aa52f37ef6f4db7abe1940af035ddc2ba`,
`zankouria-branding` `9d90ea70ed1cefdf3476e9bafbfa4687f20c5d71`), pero aún no
están fusionados ni fijados en `dependencies.lock`. B hizo los PKGBUILDs
autocontenidos con tarballs versionados y checksums reales; `zankouria-keyring`
sigue usando la clave pública dev externa (`zankouria-dev.gpg`, `SKIP`) hasta
ZK-030.

### Actualizar `dependencies.lock` cuando B aterrice

1. Revisar y fusionar B en `zankouria-packages`/`zankouria-branding`; no usar
   ramas móviles.
2. En un commit revisable de Linux, cambiar solo los SHA de 40 hex en
   `dependencies.lock`; conservar las URL permitidas por
   `fetch-dependencies.sh` (`https://github.com/<org>/<repo>.git`).
3. Ejecutar `make deps`, `make verify-deps`, `make validate`, `make test` y
   `make test-build-contract`.
4. Construir en chroot limpio con un snapshot Arch fijado de D y su verificador
   dos veces y guardar manifiestos/checksums; no declarar reproducibilidad hasta
   comparar.
5. Probar la integración A+B (los PKGBUILDs nuevos ya no necesitan `/branding`
   externo; A mantiene el montaje read-only por compatibilidad con los commits
   fijados antiguos). No presentar el resultado como release mientras no haya
   snapshot D verificado por `verify-arch-snapshot` y ZK-030 resuelva la clave
   de producción.

Los SHA actuales quedan registrados en cada `manifest.json`
(`source_inputs`) y en `out/builds/<id>/manifest.json`.

## Interfaz canónica D → A (snapshot Arch)

En modo snapshot las variables canónicas con prefijo Zankouria son
obligatorias y cualquier ausencia/invalidez falla cerrado (no hay fallback
silencioso a rolling):

- `ZANKOURIA_ARCH_SNAPSHOT_ID`: ID inmutable con formato
  `arch-x86_64-YYYY-MM-DD-<64 hex>`. Alias heredado: `ZANKOURIA_SNAPSHOT_ID`
  (si ambos existen y difieren se rechaza). Se rechazan `latest`, `rolling`,
  `current`, IDs arbitrarios y placeholders.
- `ZANKOURIA_ARCH_SNAPSHOT_DIR`: directorio POSIX del snapshot, montado
  read-only en el contenedor como `/arch-snapshot`. Debe contener
  `ARCH-SNAPSHOT.json`, `checksums.sha256`, `repos/core/os/x86_64/core.db`,
  `repos/extra/os/x86_64/extra.db` y los directorios de repos declarados.
- `ZANKOURIA_ARCH_SNAPSHOT_LOCK`: ruta al `arch-snapshot.lock`; obligatoria en
  modo snapshot. Se valida en el host con Python stdlib usando el esquema
  cerrado D:
  - JSON estricto UTF-8 sin BOM, objeto y sin claves duplicadas.
  - Claves permitidas exactamente: `schema_version` (`"1.0"`), `kind`
    (`"zankouria.arch-snapshot.lock"`), `architecture` (`"x86_64"`),
    `arch_snapshot_id`, `manifest_sha256`, `checksums_sha256`,
    `manifest_role` (`"release-manifest"`), `trust_domain`,
    `offline_bundle`; opcionales `snapshot_base_url` y
    `anchor_descriptor_path`. Cualquier clave desconocida o ausente se rechaza.
  - `manifest_sha256` y `checksums_sha256` son objetos
    `{"algorithm":"sha256","value":"<64 hex>"}` exactos.
  - `trust_domain` debe ser `zankouria-test` o `zankouria-production` e igualar
    exactamente `ZANKOURIA_TRUST_DOMAIN`.
  - `offline_bundle` tiene exactamente `available`, `includes_package_files` y
    `bundle_sha256`; si `available=true` exige hash real; `includes_package_files=true`
    con `available=false` es incoherente. Los modos release exigen bundle
    disponible con paquetes y `bundle_sha256`.
  - `anchor_descriptor_path`, si existe, debe ser
    `release/trust/zankouria-production-root.json`; los modos release lo exigen.
  - Se rechazan marcadores `<...>`, `@...@`, `PENDIENTE`, el campo
    `root_fingerprint` (o variantes de huella raíz) en cualquier nivel y fechas
    futuras en modo release. El lock demo D con `<URL_INMUTABLE_APROBADA_O_RUTA_LOCAL>`
    no es un positivo válido.
  - Se registra el SHA-256 del lock (`lock_sha256`) y una copia en
    `pkgmeta/arch-snapshot.lock`.
- `ZANKOURIA_TRUST_DOMAIN`: obligatoria en snapshot/release; valores permitidos
  `zankouria-test` y `zankouria-production`; `upstream-arch` o cualquier otro
  valor se rechaza como incompatible/desconocido. Se copia al contenedor como
  `ZANKOURIA_TRUST_DOMAIN` y se registra en el manifiesto.
- `ZANKOURIA_PACMAN_CONF` (alias `PACMAN_CONF`): `pacman.conf` renderizado del
  snapshot. Si no se especifica, se usa `<snapshot>/pacman.conf`.

### Validación estricta de `pacman.conf` en snapshot

El host valida el texto activo (ignorando comentarios) y el inner comprueba el
hash pin host→contenedor y la visibilidad del snapshot:

- `[options]` obligatoria con `Architecture = x86_64`,
  `LocalFileSigLevel = Required`, `RemoteFileSigLevel = Required`,
  `GPGDir`, `DBPath`, `CacheDir`, `LogFile` y `HookDir` explícitos, absolutos,
  normalizados y aislados. Se rechazan rutas de host (`/home`, `/mnt`, `/media`,
  `/root`, `/Users`), rutas bajo montajes de solo lectura (`/arch-snapshot`,
  `/sources`, `/out`, `/keys`) y `..`. `SigLevel` global solo admite
  `Required DatabaseOptional` o `Required DatabaseRequired`.
- Se rechazan `TrustAll`, `Never`, `Optional` de paquete, `PackageOptional`,
  `PackageNever`, `PackageTrustAll`, `DatabaseNever`, `DatabaseTrustAll` y
  `Include` en cualquier sección; también `RootDir`, `XferCommand`, `CacheServer`
  y secciones no permitidas.
- Repositorios permitidos: `[core]` y `[extra]` obligatorios, `[zankouria]`
  opcional; cualquier otra sección (`multilib`, testing, custom) se rechaza.
- `[core]` y `[extra]` upstream deben usar exactamente
  `SigLevel = Required DatabaseOptional`. Es la política correcta para DBs
  oficiales Arch sin `.sig` upstream (404 verificado): los paquetes exigen firma
  `Required`; la integridad de las DBs depende del hash fijado en el manifiesto
  sellado y de la verificación previa, no de una firma inexistente. No se
  describe `DatabaseOptional` como "DB firmada".
- `[zankouria]`, si existe, debe usar exactamente
  `SigLevel = Required DatabaseRequired`; nunca `DatabaseOptional`/`Optional`.
- `Server` solo admite `file:///arch-snapshot/repos/$repo/os/$arch` (o la ruta
  literal equivalente con el repo y `x86_64`); se rechazan servidores remotos,
  mirrorlists y rutas fuera de `/arch-snapshot/repos`. El snapshot debe exponer
  `repos/<repo>/os/x86_64/<repo>.db` (o el `db_filename` del manifiesto).
- Se rechazan marcadores `@...@`, `<...>` y `<PENDIENTE...>`.

### Lock frente a contenido real y verificador

Antes de invocar Docker, el host comprueba además:

- `sha256(ARCH-SNAPSHOT.json)` coincide con `manifest_sha256` del lock y
  `sha256(checksums.sha256)` con `checksums_sha256`.
- `ARCH-SNAPSHOT.json` es JSON estricto, `kind=zankouria.arch-snapshot`,
  `architecture=x86_64`, `arch_snapshot_id` y `snapshot_date_utc` coherentes con
  el ID, y `captured_at_utc` con formato UTC.
- `repositories` contiene `core` y `extra`; los archivos
  `repos/<repo>/os/x86_64/<db_filename>` existen, no son symlinks que escapen y
  coinciden en tamaño y SHA-256 con el manifiesto.
- `checksums.sha256` tiene formato estricto y fija `ARCH-SNAPSHOT.json` y las
  DBs con los hashes del manifiesto.

Esta comprobación de forma/pin no es el verificador criptográfico D: no verifica
firmas OpenPGP, identidad JCS completa, closure, paquetes ni keyring fijado.
Para `snapshot-authenticated`, `release-candidate` y `release-production` el
builder exige `verify-arch-snapshot` en `PATH` y lo invoca con la interfaz
canónica:

```bash
verify-arch-snapshot \
  --snapshot-dir "$ZANKOURIA_ARCH_SNAPSHOT_DIR" \
  --snapshot-id "$ZANKOURIA_ARCH_SNAPSHOT_ID" \
  --lock "$ZANKOURIA_ARCH_SNAPSHOT_LOCK" \
  --trust-domain "$ZANKOURIA_TRUST_DOMAIN" \
  --report "$BUILD_PATH/arch-snapshot-verification.json"
```

Si el ejecutable falta, devuelve distinto de cero o no genera un JSON objeto en
`--report`, el build falla cerrado y no ejecuta Docker. En las pruebas de
contrato se usa un doble controlado; **el verificador real no está implementado
en este repositorio** (ZK-032/ZK-030 pendientes). El keyring del builder sigue
poblándose con `pacman-key --populate archlinux` de la imagen base: usar el
keyring fijado extraído del snapshot es una brecha pendiente (M-02) que debe
resolver D/ZK-032 junto con el verificador.

### Montaje, visibilidad `file://` e inmutabilidad

El host monta `pacman.conf`, `arch-snapshot.lock` y el directorio del snapshot
como `:ro` en `/arch-pacman.conf`, `/arch-snapshot.lock` y `/arch-snapshot`. En
modos snapshot/release el contenedor se ejecuta con `--network none` y **sin**
el volumen de caché compartida `zankouria-pacman-cache`; la caché es efímera del
contenedor. La caché compartida y `--network host` quedan reservados a
`rolling-experimental`.

La visibilidad de `Server = file:///arch-snapshot/repos/$repo/os/$arch` dentro
del chroot no se asume por el simple `file://`: depende de `arch-nspawn` de
devtools 1.5.3, que detecta los `Server` `file://`, recorta el sufijo
`/<repo>/os/<arch>` y añade el prefijo (`/arch-snapshot/repos/`) como bind-ro
de `systemd-nspawn`. El inner comprueba que `/arch-snapshot` está montado
read-only (`findmnt`/`/proc/self/mountinfo`), que `repos/core/os/x86_64` y
`repos/extra/os/x86_64` existen en el contenedor, que las DBs están presentes y
que el `arch-snapshot.lock` y `pacman.conf` conservan los hashes pin del host.
Si devtools cambia o no se usa el patrón esperado, el build debe fallar; no hay
prueba e2e positiva de snapshot en este cambio (depende de D/ZK-032).

Antes y después del build, el host y el inner comparan hashes de
`arch-snapshot.lock`, `ARCH-SNAPSHOT.json`, `checksums.sha256` y `pacman.conf`;
cualquier cambio registra `reason=snapshot-immutability-changed` y detiene la
publicación. El inner escribe `logs/snapshot-immutability.log`.

Limpieza e interrupciones:

- El host nombra el contenedor y registra traps `EXIT/INT/TERM/HUP` que ejecutan
  `docker rm -f` y `docker volume rm -f` del contenedor/volumen temporales.
- El inner registra traps de señal y, en `cleanup_chroot_safe`, desmonta con
  `umount -l` (o `umount`) los montajes bajo `$CHROOT_STAGE` antes de borrar el
  chroot y los subvolúmenes btrfs; deja el resultado en
  `logs/chroot-cleanup.log`. `chroot-cleanup.log` y los logs se conservan en
  `out/builds/<id>/logs`.

### Requisitos para D y paquetes de herramientas

D debe entregar un snapshot POSIX completo, sin placeholders, con `pacman.conf`
renderizado y rutas aisladas, `ARCH-SNAPSHOT.json`/`checksums.sha256`/firmas
según contrato ZK-032/ZK-030, y el repositorio debe proveer `devtools`, `dbus`,
`namcap`, `btrfs-progs`, `libarchive` y su cierre con `.sig` originales (o
mecanismo D aprobado). A los instala con `pacman -Sy --config "$PACMAN_CONF"`
sin red en snapshot/release; si faltan, falla sin fallback a mirrors rolling.
El keyring fijado del snapshot y `verify-arch-snapshot` quedan pendientes de D.

## Alcance de la validación de A (limitación explícita)

A valida forma/coherencia del lock, configuración pacman, pines de contenido
básicos, invoca el verificador obligatorio y registra la referencia de build;
**no implementa el verificador criptográfico**. En el manifiesto y en
`arch-build-reference.json`, cuando el verificador doble/real devuelve 0, el
builder registra `verification_status = "pass"`, `verifier.name =
"verify-arch-snapshot"`, `verifier.sha256` del ejecutable usado,
`verifier.result = "pass"` y `verified_at_utc`; `verifier.version` queda `null`
si el ejecutable no la expone. No se escribe `pass` sin ejecución real del
verificador. No se declara ZK-020 completado, ZK-032 implementado ni
reproducibilidad release.

`arch-build-reference.json` sigue los campos de D §16.3:
`arch_snapshot_id`, `arch_snapshot_lock_sha256`, `manifest_sha256`,
`checksums_sha256`, `pacman_conf_sha256`, `trust_domain`, `architecture`,
`snapshot_date_utc`, `captured_at_utc`, `repositories` (con `db_filename`),
`keyring` (incluidos hashes de firma/trusted/revoked cuando el manifiesto los
trae; `null` si no), `closure`, `verification_status`, `verifier`,
`build_environment` y `verified_at_utc`. `repositories`/`keyring`/`closure` se
copian de `ARCH-SNAPSHOT.json`; no se inventan valores.

## Prueba experimental con repos rolling

Mientras D no entregue un snapshot utilizable y su verificador, se permite
explícitamente:

```bash
ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1 make build-packages
```

Esta ruta usa los repos rolling del contenedor, endurece
`LocalFileSigLevel`/`RemoteFileSigLevel` a `Required` y queda marcada como
`NON-REPRODUCIBLE/experimental` en logs, manifiesto, `out/builds/<id>/` y
`out/packages/NON-REPRODUCIBLE-EXPERIMENTAL.txt`; no tiene
`arch_build_reference` ni claims de snapshot. No es release ni evidencia de
reproducibilidad. Sin snapshot y sin este flag el build falla cerrado.

## Construcción y salida

```bash
make deps

# Snapshot fijado de D (requiere verify-arch-snapshot en PATH; hoy ausente):
ZANKOURIA_BUILD_MODE=snapshot-authenticated \
ZANKOURIA_ARCH_SNAPSHOT_ID=arch-x86_64-... \
ZANKOURIA_ARCH_SNAPSHOT_DIR=/ruta/snapshot \
ZANKOURIA_ARCH_SNAPSHOT_LOCK=/ruta/arch-snapshot.lock \
ZANKOURIA_TRUST_DOMAIN=zankouria-test \
ZANKOURIA_PACMAN_CONF=/ruta/snapshot/pacman.conf \
  make build-packages

# Prueba experimental (rolling, NON-REPRODUCIBLE):
ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1 make build-packages

# Un solo paquete con el mismo mecanismo (no publica en out/packages):
ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1 make build-package PKG=zankouria-kde-theme

# Pruebas de contrato del builder (dobles controlados, sin contenedor real):
make test-build-contract
```

Cada ejecución crea `out/builds/<timestamp>-<modo>/` con:

- `packages/`: los seis `.pkg.tar.zst` (o el paquete individual).
- `logs/`: log del orquestador, `verifier.log`, `mkarchroot.log`,
  `build-<pkg>.log`, logs de makepkg, `namcap-<pkg>.log`, `validation.log`,
  `snapshot-immutability.log`, `chroot-cleanup.log`, `container-packages.txt`
  (solo rolling experimental) y metadatos de entorno.
- `pkgmeta/`: `.PKGINFO`, `.BUILDINFO`, lista de contenido, `.meta` por paquete
  y copia del lock en modo snapshot.
- `manifest.json`, `manifest.sha256`, `SHA256SUMS`; en modo snapshot/release,
  `arch-build-reference.json` y `arch-snapshot-verification.json` (reporte del
  verificador).

Validaciones incluidas: SHA/commit/árbol limpio de fuentes; `.PKGINFO` contra
nombre/versión/arquitectura del PKGBUILD; rutas mínimas esperadas por paquete;
`builddate`, `packager`, licencia; hash de la clave pública dev embebida en
`zankouria-keyring`; `namcap` sobre paquete y PKGBUILD cuando está disponible
(sus hallazgos se registran, no se ocultan); SHA-256 de artefactos y logs;
contrato de modo/clasificación/dominio en `manifest.json`; inmutabilidad del
snapshot antes/después.

Al terminar un build completo de seis paquetes, solo si todas las validaciones
pasan, se reemplaza el contenido de `out/packages/` por ese conjunto y se
copia el manifiesto, el `ARCH_BUILD_REFERENCE.json` cuando exista y el marcador
experimental cuando aplique. Un build fallido o individual no publica parciales
en `out/packages`. El chroot se elimina al final del contenedor (previa
limpieza de montajes bajo el chroot) y el contenedor/volumen Docker temporal se
borra desde el host sin borrar `out/builds/<id>/`.

El build no firma paquetes ni DB: la firma por rol queda fuera del builder
(procedimiento autorizado de release/ZK-034).

## Clave de desarrollo del keyring

En los commits fijados actuales y en los commits locales de B,
`zankouria-keyring` requiere `zankouria-dev.gpg` y su PKGBUILD usa
`sha256sums=('SKIP')`. Para la prueba se usa la clave pública dev
`out/zankouria-dev-key.gpg` (o `ZANKOURIA_DEV_KEY_FILE`). Es material de
desarrollo: no se copian claves privadas al repo ni al contenedor, no se firman
paquetes y el manifiesto la marca `development-public-key-not-for-release`.
ZK-030 debe sustituirla por la clave pública de producción versionada con
checksum real.

## Dependencias pesadas, `--syncdeps` y coordinación con B

B recomienda `--nodeps` para los paquetes de datos/Python porque no tienen
`makedepends`/`checkdepends` y `depends` son runtime. A **mantiene
`makechrootpkg --syncdeps` por requisito de ZK-020**: no se usa `--nodeps` en
el camino de build de A ni se sustituye `makechrootpkg` por `makepkg` en host.
La consecuencia es que `zankouria-branding` y `zankouria-kde-theme` siguen
instalando su cierre runtime pesado (`plasma-desktop`, `breeze`, `sddm`,
GStreamer, etc.; cientos de paquetes) en el chroot aunque solo empaqueten datos.
No se oculta: el coste y la selección del cierre se resolverán con el snapshot
fijado de D y una decisión de B/D sobre la separación de dependencias. La
diferencia `--syncdeps` (A, requisito ZK-020) vs `--nodeps` (recomendación B)
queda documentada y no se presenta `--nodeps` como flujo de release sin
aprobación.

Otras limitaciones:

- En modos snapshot/release, el keyring del builder/chroot sigue siendo el de la
  imagen base (`pacman-key --populate archlinux`), no el keyring fijado del
  snapshot; pendiente M-02/ZK-032. `/arch-snapshot` se monta read-only, por lo
  que `GPGDir`, `DBPath`, `CacheDir`, `LogFile` y `HookDir` deben ser rutas
  escribibles aisladas del contenedor, nunca bajo `/arch-snapshot`.
- `archlinux:latest` es el valor por defecto de `ZANKOURIA_BUILDER_IMAGE` para
  rolling/snapshot-authenticated; los modos `release-*` exigen `@sha256:<64 hex>`
  y C/D deben fijar la imagen en release.
- `arch-nspawn` sobrescribe `mirrorlist` y reescribe `CacheDir` en cada
  ejecución; por eso el `pacman.conf` del snapshot no usa `Include`/mirrorlist y
  el snapshot/release no comparte volumen de caché.
- Los commits antiguos fijados en `dependencies.lock` leen activos fuera de
  `source=()`; A estagea el checkout completo y monta `/branding` solo lectura
  para los paquetes de branding. Los commits locales de B ya usan tarballs
  autocontenidos; al actualizar el lock esa dependencia desaparece.
- `makechrootpkg` usa `--skipinteg` por defecto dentro del chroot; las fuentes
  se verifican antes con `makepkg --verifysource` en el host del contenedor.
  Los PKGBUILDs con `source=()` o `SKIP` muestran el aviso de devtools y quedan
  documentados.
- La prueba experimental usa repos rolling y no demuestra reproducibilidad
  binaria ni release; hace falta snapshot D, verificador `verify-arch-snapshot`
  y keyring fijado.
- El workflow `.github/workflows/ci.yml` de Linux es una validación hosted
  no-release: runner `ubuntu-latest` con contenedor `archlinux` fijado por
  digest, ejecuta como builder no root `make check-deps deps`,
  `make validate`, `make test` (incluye `test-build-contract`) y
  `make test-coverage`; no invoca `make build-packages`, Docker ni snapshot, no
  usa secretos/claves ni publica artifacts/releases. El build limpio real se
  ejecuta en local o en un runner self-hosted con devtools + snapshot D
  verificado (interfaz A/D); C provee `clean-chroot-build.yml` en
  packages/branding que invoca Linux y exige ese runner, sin duplicarlo aquí.
  La imagen fijada por digest es rolling: el job hosted es no reproducible y
  no se presenta como paridad.
- C ya está alineado con la interfaz canónica ID/DIR/LOCK en los workflows
  endurecidos de packages/branding (commits
  `b32f00bc41ad8c9df3b01679c88987944c8f9b36` y
  `f1350991c03ad73c7ac88ef0f610246e2dc7c3f0`), usando
  `ZANKOURIA_ARCH_SNAPSHOT_ID`, `ZANKOURIA_ARCH_SNAPSHOT_DIR`,
  `ZANKOURIA_ARCH_SNAPSHOT_LOCK` y `ZANKOURIA_TRUST_DOMAIN`; C debe tener en
  cuenta que A ahora exige que `ZANKOURIA_TRUST_DOMAIN` coincida con el lock,
  que `verify-arch-snapshot` exista para cualquier modo snapshot/release y que
  `zankouria-test` nunca se acepte en modos release. Mantiene el guard de
  devtools y su limitación de alcance: el workflow de clean-chroot vive en
  packages/branding pero construye el lock de Linux (no valida el commit del
  PR/rama de packages/branding), exige runner self-hosted y no publica
  artifacts/releases; no debe presentarse como release ni como paridad CI
  hosted.
