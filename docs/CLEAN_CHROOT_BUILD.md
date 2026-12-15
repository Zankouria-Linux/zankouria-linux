# Build de paquetes en chroot limpio (ZK-020)

`scripts/build-packages.sh` construye los seis paquetes propios con
`mkarchroot` y `makechrootpkg --syncdeps` dentro de un contenedor Arch aislado.
El chroot, las fuentes estageadas y el staging del build viven en un volumen
Docker POSIX (`/var/tmp/zankouria-build`), nunca en el workspace NTFS. El
script host no ejecuta `makepkg` ni el pipeline como root; Docker se ejecuta
como el usuario del host y los resultados se copian a `out/` con su UID/GID.

## Entradas fijadas y frente B

`dependencies.lock` es la única fuente de los commits de fuentes. Los commits
fijados actualmente siguen siendo los antiguos (no se actualizó el lock en este
cambio):

- `ZANKOURIA_PACKAGES_SHA=de681ebb66205984c1d373472afc39f03efcb37a`
- `ZANKOURIA_BRANDING_SHA=c91df2d7b231b699eb3c52b51ef6dfe25606f5e6`

B corrigió los PKGBUILDs en ramas locales con commits posteriores
(`zankouria-packages` `6625807aa52f37ef6f4db7abe1940af035ddc2ba`,
`zankouria-branding` `9d90ea70ed1cefdf3476e9bafbfa4687f20c5d71`), pero aún no
están fusionados ni fijados en `dependencies.lock`. B hizo los PKGBUILDs
autocontenidos con tarballs versionados y checksums reales; `zankouria-keyring`
sigue usando la clave pública dev externa (`zankouria-dev.gpg`, `SKIP`) hasta
ZK-030.

Antes de compilar, el script ejecuta
`scripts/fetch-dependencies.sh --verify`, que exige que ambos checkouts
existan en `ZANKOURIA_PACKAGES_DIR` / `ZANKOURIA_BRANDING_DIR`, tengan el
origin del lock, estén limpios y en el SHA exacto. No se modifica ningún
checkout: las fuentes se copian a un staging POSIX temporal.

### Actualizar `dependencies.lock` cuando B aterrice

1. Revisar y fusionar B en `zankouria-packages`/`zankouria-branding`; no usar
   ramas móviles.
2. En un commit revisable de Linux, cambiar solo los SHA de 40 hex en
   `dependencies.lock`; conservar las URL permitidas por
   `fetch-dependencies.sh` (`https://github.com/<org>/<repo>.git`).
3. Ejecutar `make deps`, `make verify-deps`, `make validate` y `make test`.
4. Construir en chroot limpio con un snapshot Arch fijado de D
   (`ZANKOURIA_ARCH_SNAPSHOT_ID/DIR/LOCK`) dos veces y guardar
   manifiestos/checksums; no declarar reproducibilidad hasta comparar.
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

- `ZANKOURIA_ARCH_SNAPSHOT_ID`: ID inmutable del snapshot. Alias
  heredado: `ZANKOURIA_SNAPSHOT_ID` (si ambos existen y difieren se rechaza).
  Se rechazan `latest`, `rolling`, `current` y placeholders.
- `ZANKOURIA_ARCH_SNAPSHOT_DIR`: directorio del snapshot, montado read-only en
  el contenedor como `/arch-snapshot`. Se registra como `snapshot_dir`.
- `ZANKOURIA_ARCH_SNAPSHOT_LOCK`: ruta al `arch-snapshot.lock`; obligatoria en
  modo snapshot. Se valida en el host con Python stdlib (forma y coherencia):
  - JSON válido y objeto (se rechazan claves duplicadas).
  - `arch_snapshot_id` presente e igual a `ZANKOURIA_ARCH_SNAPSHOT_ID`.
  - `manifest_sha256` y `checksums_sha256` en formato objeto
    `{algorithm: "sha256", value: <64 hex>}` o string de 64 hex; se rechaza
    cualquier otro valor.
  - `trust_domain` no vacío.
  - Se rechazan marcadores `<PENDIENTE...>` y `@...@` sin renderizar.
  - Se rechaza el campo `root_fingerprint` (o variantes de huella raíz) en
    cualquier nivel: la única fuente autoritativa del ancla es el descriptor
    de ancla de Linux/E v2; el lock Arch no debe duplicarla.
  - Si están presentes, `architecture` debe ser `x86_64`, `manifest_role`
    `release-manifest` y `kind` `zankouria.arch-snapshot.lock`.
  - Se registra el SHA-256 del lock (`lock_sha256`) y una copia en
    `pkgmeta/arch-snapshot.lock`.
- `ZANKOURIA_PACMAN_CONF` (alias `PACMAN_CONF`): `pacman.conf` renderizado del
  snapshot. Si no se especifica, se usa `<snapshot>/pacman.conf`. Debe ser un
  archivo real; no puede contener marcadores `@...@` (p. ej.
  `@PINNED_GPGDIR@`, `@ARCH_SNAPSHOT_DIR@`) ni `<PENDIENTE...>`, ni `TrustAll`
  o `SigLevel Never` activos, ni `Include /etc/pacman.d/mirrorlist`
  (`arch-nspawn` sobrescribe el mirrorlist del chroot en cada ejecución).

### Requisitos para D y pacman.conf renderizado

D debe entregar un `pacman.conf` ya renderizado, sin placeholders, con rutas
válidas dentro del contenedor builder (`/arch-snapshot/...`) y directorios
aislados para `GPGDir`, `DBPath`, `CacheDir`, `LogFile` y `HookDir` (por
ejemplo, bajo `/arch-snapshot` o rutas efímeras exclusivas del contenedor). El
snapshot/repos debe proveer `devtools`, `dbus`, `namcap`, `btrfs-progs` y
`libarchive` (o un mecanismo aprobado equivalente), porque A los instala en el
contenedor usando ese mismo `pacman.conf`. Para repos upstream `[core]` y
`[extra]` se mantiene `SigLevel = Required DatabaseOptional` (las DBs
oficiales no tienen `.sig` upstream) con hashes fijados por D; nunca
`TrustAll` ni `Optional` a secas para paquetes.

A hace una copia efectiva de `pacman.conf` y añade `NoExtract = etc/pacman.conf
etc/pacman.d/mirrorlist` si falta, para que `pacstrap` no pise la configuración
sembrada con `mkarchroot -f`. El manifiesto registra `pacman_conf_sha256` del
archivo entregado por D y `effective_pacman_conf_sha256` de la copia usada.

### Alcance de la validación de A (limitación explícita)

A solo valida **forma y coherencia** del lock (`arch-snapshot.lock`) y la
configuración `pacman.conf`; registra `arch_snapshot_id`, `lock_sha256`,
`manifest_sha256`, `checksums_sha256`, `pacman_conf_sha256`, `trust_domain`,
`snapshot_dir` en `manifest.json` (`arch_snapshot`). No afirmar verificación
criptográfica: **A no verifica firmas, checksums de contenido ni identidad de
contenido**. Esa verificación completa (`verify-arch-snapshot`) queda pendiente
de ZK-032/ZK-030. En el manifiesto y en `arch-build-reference.json` el objeto
`verifier` queda con `result = "not-run"`, `version`/`sha256` nulos y
`verification.performed = false`; los valores de hashes/firmas no se inventan.

En modo snapshot, el manifiesto incluye además:

- `arch_build_reference` y el archivo `arch-build-reference.json` en la raíz
  del build (y `ARCH_BUILD_REFERENCE.json` al publicar), con los campos de
  D (§16.3): ID, hashes del lock/manifiesto/checksums, `pacman_conf_sha256`,
  `trust_domain`, arquitectura, fecha/captura, `repositories`, `keyring`,
  `closure` y `build_environment`. Los campos de contenido (`repositories`,
  `keyring`, `closure`, fechas) se copian de `ARCH-SNAPSHOT.json` si existe en
  el snapshot; si no existe o no se puede leer se dejan vacíos/nulos y se
  registra el error, sin inventar valores. `builder`, `devtools_version`,
  `pacman_version`, `gpg_version` e `image_digest` se toman del entorno real
  del contenedor/imagen.
- Clasificación `snapshot-lock-shape-validated`, `verification_status =
  "not-verified-by-a"`.
- No hay todavía un snapshot positivo real de D; las pruebas de este cambio
  son negativas de forma/coherencia y una ejecución rolling experimental.

## Prueba experimental con repos rolling

Mientras D no entregue un snapshot utilizable, se permite explícitamente:

```bash
ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1 make build-packages
```

Esta ruta usa los repos rolling del contenedor y queda marcada como
`NON-REPRODUCIBLE/experimental` en logs, manifiesto, `out/builds/<id>/` y
`out/packages/NON-REPRODUCIBLE-EXPERIMENTAL.txt`; no tiene `arch_build_reference`
ni claims de snapshot. No es release ni evidencia de reproducibilidad. Sin
snapshot y sin este flag el build falla cerrado.

## Construcción y salida

```bash
make deps

# Snapshot fijado de D (ruta futura; hoy no hay snapshot positivo real):
ZANKOURIA_ARCH_SNAPSHOT_ID=arch-x86_64-... \
ZANKOURIA_ARCH_SNAPSHOT_DIR=/ruta/snapshot \
ZANKOURIA_ARCH_SNAPSHOT_LOCK=/ruta/arch-snapshot.lock \
  make build-packages

# Prueba experimental (rolling, NON-REPRODUCIBLE):
ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1 make build-packages

# Un solo paquete con el mismo mecanismo (no publica en out/packages):
ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1 make build-package PKG=zankouria-kde-theme
```

Cada ejecución crea `out/builds/<timestamp>-<modo>/` con:

- `packages/`: los seis `.pkg.tar.zst` (o el paquete individual).
- `logs/`: log del orquestador, `mkarchroot.log`, `build-<pkg>.log`, logs de
  makepkg, `namcap-<pkg>.log`, `validation.log`, `chroot-cleanup.log`,
  `container-packages.txt` (solo rolling experimental) y metadatos de entorno.
- `pkgmeta/`: `.PKGINFO`, `.BUILDINFO`, lista de contenido, `.meta` por paquete
  y copia del lock en modo snapshot.
- `manifest.json`, `manifest.sha256`, `SHA256SUMS` y, en modo snapshot,
  `arch-build-reference.json`.

Validaciones incluidas: SHA/commit/árbol limpio de fuentes; `.PKGINFO` contra
nombre/versión/arquitectura del PKGBUILD; rutas mínimas esperadas por paquete;
`builddate`, `packager`, licencia; hash de la clave pública dev embebida en
`zankouria-keyring`; `namcap` sobre paquete y PKGBUILD cuando está disponible
(sus hallazgos se registran, no se ocultan); SHA-256 de artefactos y logs.

Al terminar un build completo de seis paquetes, solo si todas las validaciones
pasan, se reemplaza el contenido de `out/packages/` por ese conjunto y se
copia el manifiesto, el `ARCH_BUILD_REFERENCE.json` cuando exista y el marcador
experimental cuando aplique. Un build fallido o individual no publica parciales
en `out/packages`. El chroot se elimina al final del contenedor (y el volumen
Docker temporal se borra desde el host) sin borrar `out/builds/<id>/`.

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

- El contenedor usa `archlinux:latest` (imagen configurable con
  `ZANKOURIA_BUILDER_IMAGE`); se registra el digest disponible en el manifiesto,
  pero C/D deben fijar imagen/snapshot para release.
- `arch-nspawn` sobrescribe `mirrorlist` y reescribe `CacheDir` en cada
  ejecución; por eso el `pacman.conf` del snapshot no debe depender de
  `mirrorlist`.
- Los commits antiguos fijados en `dependencies.lock` leen activos fuera de
  `source=()`; A estagea el checkout completo y monta `/branding` solo lectura
  para los paquetes de branding. Los commits locales de B ya usan tarballs
  autocontenidos; al actualizar el lock esa dependencia desaparece.
- `makechrootpkg` usa `--skipinteg` por defecto dentro del chroot; las fuentes
  se verifican antes con `makepkg --verifysource` en el host del contenedor.
  Los PKGBUILDs con `source=()` o `SKIP` muestran el aviso de devtools y quedan
  documentados.
- La prueba experimental usa repos rolling y no demuestra reproducibilidad
  binaria ni release; hace falta snapshot D y verificación `verify-arch-snapshot`.
- El workflow `.github/workflows/ci.yml` de Linux es una validación hosted
  no-release: runner `ubuntu-latest` con contenedor `archlinux` fijado por
  digest, ejecuta como builder no root `make check-deps deps`,
  `make validate`, `make test` y `make test-coverage`; no invoca
  `make build-packages`, Docker ni snapshot, no usa secretos/claves ni publica
  artifacts/releases. El build limpio real se ejecuta en local o en un runner
  self-hosted con devtools + snapshot D (interfaz A/D); C provee
  `clean-chroot-build.yml` en packages/branding que invoca Linux y exige ese
  runner, sin duplicarlo aquí. La imagen fijada por digest es rolling: el job
  hosted es no reproducible/no-release y no se presenta como paridad.
- C ya está alineado con la interfaz canónica ID/DIR/LOCK en los workflows
  endurecidos de packages/branding (commits
  `b32f00bc41ad8c9df3b01679c88987944c8f9b36` y
  `f1350991c03ad73c7ac88ef0f610246e2dc7c3f0`), usando
  `ZANKOURIA_ARCH_SNAPSHOT_ID`, `ZANKOURIA_ARCH_SNAPSHOT_DIR`,
  `ZANKOURIA_ARCH_SNAPSHOT_LOCK` y `ZANKOURIA_TRUST_DOMAIN`. Mantiene el guard
  de devtools y su limitación de alcance: el workflow de clean-chroot vive en
  packages/branding pero construye el lock de Linux (no valida el commit del
  PR/rama de packages/branding), exige runner self-hosted y no publica
  artifacts/releases; no debe presentarse como release ni como paridad CI
  hosted.
