# Build de paquetes en chroot limpio (ZK-020)

`scripts/build-packages.sh` construye los seis paquetes propios con
`mkarchroot` y `makechrootpkg --syncdeps` dentro de un contenedor Arch aislado.
El chroot, las fuentes estageadas y el staging del build viven en un volumen
Docker POSIX (`/var/tmp/zankouria-build`), nunca en el workspace NTFS. El
script host no ejecuta `makepkg` ni el pipeline como root; Docker se ejecuta
como el usuario del host y los resultados se copian a `out/` con su UID/GID.

## Entradas fijadas

`dependencies.lock` es la única fuente de los commits de fuentes:

- `ZANKOURIA_PACKAGES_SHA=de681ebb66205984c1d373472afc39f03efcb37a`
- `ZANKOURIA_BRANDING_SHA=c91df2d7b231b699eb3c52b51ef6dfe25606f5e6`

Antes de compilar, el script ejecuta
`scripts/fetch-dependencies.sh --verify`, que exige que ambos checkouts
existan en `ZANKOURIA_PACKAGES_DIR` / `ZANKOURIA_BRANDING_DIR`, tengan el
origin del lock, estén limpios y en el SHA exacto. El build no modifica los
checkouts: copia las fuentes a un staging POSIX temporal.

### Actualizar `dependencies.lock` cuando aterrice el frente B

No actualizar el lock dentro del worktree de A ni usar una rama móvil. Cuando
B publique los PKGBUILDs corregidos:

1. Revisar y fusionar primero B en `zankouria-packages`/`zankouria-branding`.
2. En un commit revisable de Linux, cambiar solo los SHA (40 hex) de
   `dependencies.lock`; conservar las URL permitidas por
   `fetch-dependencies.sh` (`https://github.com/<org>/<repo>.git`).
3. Ejecutar `make deps`, `make verify-deps`, `make validate` y `make test`.
4. Construir en chroot limpio dos veces con un snapshot Arch fijado de D
   (`ZANKOURIA_ARCH_SNAPSHOT_DIR`) y guardar manifiestos/checksums; no
   declarar reproducibilidad hasta comparar ambas ejecuciones.
5. Si cambia el conjunto de paquetes esperados, actualizar la lista
   `EXPECTED_PACKAGES` de `scripts/build-packages.sh` y de
   `scripts/build-packages-inner.sh` en el mismo commit del contrato.

Los SHA actuales quedan registrados también en cada `manifest.json` y en
`out/builds/<id>/manifest.json` (`source_inputs`).

## Snapshot Arch del frente D

Sin snapshot el build falla cerrado. La interfaz para D es:

- `ZANKOURIA_ARCH_SNAPSHOT_DIR`: directorio del snapshot, montado read-only
  en el contenedor como `/arch-snapshot`.
- `ZANKOURIA_PACMAN_CONF` (o alias `PACMAN_CONF`): ruta a `pacman.conf` del
  snapshot; por defecto `<snapshot>/pacman.conf`. También se monta read-only
  en `/arch-pacman.conf`.
- `ZANKOURIA_SNAPSHOT_ID` (opcional): etiqueta de identidad para el manifiesto.

Requisitos del `pacman.conf` de D:

- No contener `TrustAll` ni `SigLevel = Never` activos (el script lo rechaza).
- No incluir `/etc/pacman.d/mirrorlist`; `arch-nspawn` sobrescribe ese archivo
  con los mirrors del host en cada build. Usar `Server =` explícitos, por
  ejemplo repos locales en `file:///arch-snapshot/repos/$repo/os/$arch`
  (arch-nspawn detecta los `file://` y los monta dentro del chroot).
- Usar DB/paquetes firmados que el contenedor builder pueda verificar con su
  `archlinux-keyring` (se registra la versión en el manifiesto). D debe
  incluir en la identidad del snapshot los hashes de DB/keyring; A registra
  el hash de `pacman.conf` y de las DB locales que encuentre en
  `/arch-snapshot`.
- Para instalar `devtools`, `dbus`, `namcap`, `btrfs-progs` y `libarchive` en
  el contenedor se usa ese mismo `pacman.conf`; el snapshot debe contener esos
  paquetes o servirlos desde sus repos fijados.

## Prueba experimental con repos rolling

Mientras D no entregue un snapshot, se permite explícitamente:

```bash
ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1 make build-packages
```

Esta ruta usa los repos rolling del contenedor y queda marcada como
`NON-REPRODUCIBLE/experimental` en logs, manifiesto, `out/builds/<id>/` y
`out/packages/NON-REPRODUCIBLE-EXPERIMENTAL.txt`. No es release ni evidencia
de reproducibilidad. Sin snapshot y sin este flag el build falla cerrado.

## Construcción y salida

```bash
make deps

# Snapshot fijado de D (ruta release):
ZANKOURIA_ARCH_SNAPSHOT_DIR=/ruta/snapshot make build-packages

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
- `pkgmeta/`: `.PKGINFO`, `.BUILDINFO`, lista de contenido y `.meta` por paquete.
- `manifest.json`, `manifest.sha256`, `SHA256SUMS`.

Validaciones incluidas: SHA/commit/árbol limpio de fuentes; `.PKGINFO` contra
nombre/versión/arquitectura del PKGBUILD; rutas mínimas esperadas por paquete;
`builddate`, `packager`, licencia; hash de la clave pública dev embebida en
`zankouria-keyring`; `namcap` sobre paquete y PKGBUILD cuando está disponible
(sus hallazgos se registran, no se ocultan); SHA-256 de artefactos y logs.

Al terminar un build completo de seis paquetes, solo si todas las validaciones
pasan, se reemplaza el contenido de `out/packages/` por ese conjunto y se
copia el manifiesto y el marcador experimental cuando aplique. Un build
fallido o individual no publica parciales en `out/packages`. El chroot se
elimina al final del contenedor (y el volumen Docker temporal se borra desde
el host) sin borrar `out/builds/<id>/`.

El build no firma paquetes ni DB: la firma por rol queda fuera del builder
(procedimiento autorizado de release/ZK-034).

## Clave de desarrollo del keyring

En los commits fijados actuales, `zankouria-keyring` requiere
`zankouria-dev.gpg` y su PKGBUILD usa `sha256sums=('SKIP')`. Para la prueba se
usa la clave pública dev `out/zankouria-dev-key.gpg` (o
`ZANKOURIA_DEV_KEY_FILE`). Es material de desarrollo: no se copian claves
privadas al repo ni al contenedor, no se firman paquetes y el manifiesto la
marca `development-public-key-not-for-release`. B debe corregir el PKGBUILD
para declarar la fuente/hash cuando corresponda.

## Dependencias pesadas y limitaciones conocidas

`zankouria-branding` y `zankouria-kde-theme` declaran en `depends()` paquetes
de escritorio (`breeze`, `sddm`, `plasma-desktop`). Con
`makechrootpkg --syncdeps` (comportamiento estándar de devtools) se instala
ese cierre runtime completo en el chroot de build: cientos de paquetes
(incluido GStreamer), aunque el PKGBUILD solo empaquete archivos de datos.
Esto no se oculta ni se sustituye por `makepkg --nodeps`: el build funciona en
el volumen POSIX y consume tiempo/disco. B debería evaluar separar
dependencias o declarar solo lo necesario; hasta entonces el costo es real.

Otras limitaciones:

- El contenedor usa `archlinux:latest` (imagen configurable con
  `ZANKOURIA_BUILDER_IMAGE`); C/D deben fijar digest/snapshot para release.
- `arch-nspawn` sobrescribe `mirrorlist` en cada ejecución; por eso el
  snapshot D no debe depender de ese archivo.
- Los PKGBUILDs fijados leen activos fuera de `source=()` (`$startdir/../../../branding`
  y `zankourialib`/completions); A estagea el checkout completo y monta
  `/branding` solo para los paquetes de branding. B debe hacerlos
  autocontenidos.
- `makechrootpkg` usa `--skipinteg` por defecto dentro del chroot; las fuentes
  se verifican antes con `makepkg --verifysource` en el host del contenedor.
  Los PKGBUILDs con `source=()` o `SKIP` muestran el aviso de devtools y quedan
  documentados.
- La prueba experimental usa repos rolling y no demuestra reproducibilidad
  binaria ni release; hace falta snapshot D y reparar B.
- El CI actual de Linux invoca `make build-packages` en un contenedor sin
  Docker ni snapshot; C debe actualizar el job (runner privilegiado con
  snapshot D o marcar el build CI como no-release) sin ocultar el fallo
  cerrado por defecto.
