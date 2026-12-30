# Builder image versionada (experimental, no-release)

Receta local y verificable de la imagen `zankouria-builder:2026-12-16-v1` para
construir los seis paquetes Zankouria con `scripts/build-packages.sh` en modos
`snapshot-experimental`/`rolling-experimental`. Es una prueba experimental:
`release_ready=false`, blockers ZK-030/ZK-007, sin claves privadas y sin
publicación en registry.

## Composición fijada

- **Base inmutable:** `FROM archlinux@sha256:7ce4d7b3fadf988721f261c0905557907eaa30f6edc3ada279b0515cdfe567bc`
  (`archlinux:latest` local verificado el 2026-12-16; ID local
  `sha256:18430017fe50857a2d2e07ebcd206a371bf3d4e3a381dff8cfd68d4b776432cf`,
  etiqueta `20261206.0.635019`). No se usa un tag móvil en `FROM`.
- **Fuentes de paquetes fijadas:** 219 paquetes + 219 firmas `.sig` del snapshot
  Arch experimental `arch-x86_64-2026-12-10-164d399722f027931044d0aaae22a47af0e2189143a106990ed9160f506951a7`
  (URLs `https://archive.archlinux.org/packages/...` de fecha 2026-12-10,
  verificadas por SHA-256 y firma PGP separada con el keyring fijado
  `archlinux-keyring-20261204-1`). Cierre seleccionado: `base`, `base-devel`,
  `python`, `devtools`, `dbus`, `namcap`, `btrfs-progs`, `libarchive`, `git`,
  `gnupg` y sus dependencias. `sudo` se excluye deliberadamente del conjunto
  instalado; la dependencia de `base-devel` se satisface solo en la transacción
  con `--assume-installed sudo=1.9.17.p2-7`.
- **Versiones claves:** Python `3.14.10-1` (binario 3.14.10), pacman/makepkg
  `7.1.0.r9.g54d9411-4` (`makepkg (pacman) 7.1.0`), devtools `1:1.5.3-1`,
  `base-devel 1-2`, dbus `1.16.6-1`, namcap `3.6.0-3`, btrfs-progs `7.3-1`,
  libarchive `3.8.11-2`, git `2.56.1-1`, gnupg `2.4.9-4`, glibc
  `2.44+r95+ga19add984c22-1`. La lista completa con versión, URL, tamaño,
  SHA-256 de paquete y firma está en `builder-image.lock.json`.
- **Sin repos rolling:** `Containerfile` no ejecuta `pacman -Sy`/`-Syu` ni
  consulta bases de datos de repositorios. Descarga únicamente las rutas
  exactas de `packages.sha256`, verifica SHA-256, crea un keyring temporal en
  `/tmp/builder-gnupg` desde el keyring fijado horneado en la base (cuyos
  hashes también se comprueban), instala con `pacman -U` y borra los temporales
  en la misma capa. Un cambio de mirror rolling no puede alterar paquetes,
  versiones ni composición; solo un cambio de los archivos fijados (que falla
  por SHA-256/firma) o de la imagen base (fijada por digest) podría hacerlo.
- **Entorno controlado:** `LC_ALL=C.UTF-8`, `LANG=C.UTF-8`, `TZ=UTC`,
  `SOURCE_DATE_EPOCH=1796860800` (2026-12-10T00:00:00Z). El build de paquetes
  sobrescribe `SOURCE_DATE_EPOCH` con `-e` del host cuando corresponde.
- **Usuario/directorios:** se crea `builder` no root (uid/gid `65532`, home
  `/home/builder`, shell `/bin/bash`, contraseña bloqueada, sin sudoers ni
  binario `sudo`); directorios `/out`, `/inputs` (root, 0755), `/build`
  (`builder`) y `/home/builder`. El `USER` por defecto de la imagen es `root`
  a propósito: `scripts/build-packages.sh` arranca el contenedor sin `--user` y
  el inner requiere root y la allowlist exacta de capacidades para
  `mkarchroot`/`arch-nspawn`; el trabajo no root se ejecuta como `builder` vía
  `runuser` y las copias del chroot eliminan `sudo/su/doas/pkexec/run0/systemd-run`
  en el builder funcional existente. `su`/`run0`/`systemd-run` pueden existir
  como parte de `util-linux`/`systemd`, pero `root` y `builder` tienen
  contraseña bloqueada, no hay sudoers para `builder`, no se instala polkit y
  las pruebas runtime verifican que los intentos de elevación fallan.
- **pacman.conf fijado:** `pacman.conf` usa `SigLevel = Required DatabaseOptional`,
  `LocalFileSigLevel = Required`, `RemoteFileSigLevel = Required`,
  `NoExtract = etc/pacman.conf etc/pacman.d/mirrorlist` y servidores fijados
  `https://archive.archlinux.org/repos/2026/12/10/$repo/os/$arch` (sin
  `Include`/mirrorlist). En modo snapshot el builder monta y usa el
  `pacman.conf` renderizado del snapshot en solo lectura; este archivo es el
  default controlado de la imagen y el fallback de la prueba rolling.

## Uso operativo obligatorio (lock consumido por `scripts/build-packages.sh`)

La imagen construida y retenida localmente es
`zankouria-builder:2026-12-16-v1`, con identidad inmutable
`sha256:18ac9b4b33f0adc50eea65e5463bcad46bc09974e45208cae28afeb4433340f1`
(config digest OCI y `docker image inspect .Id`; no es un digest de registry:
`RepoDigests=[]`). Su definición de receta es
`dd11b88302356d86fd5bf80b03f4bd21a875b7ab8785732323f75429d778d413`
(`Containerfile` + lock canónico sin `build_result`).

`build-packages.sh` en `snapshot-experimental` ya **no** usa
`archlinux:latest`: exige `builder-image/builder-image.lock.json` y ejecuta
`verify-image.py --locked-local-image`, que comprueba de forma independiente:

1. hash de definición/receta y hashes de artefactos del builder (`Containerfile`,
   `pacman.conf`, `packages.sha256`, `build-image.sh`, `verify-image.py`);
2. `docker image inspect` local por el tag fijado (sin pull implícito), con
   `Id == image_id`, plataforma `linux/amd64`, labels (definición, snapshot,
   base, experimental/release-ready=false), `Config.User`/`Env` y
   `RootFS.Layers` (diffIDs) idénticos a los 5 layers fijados;
3. sondeo runtime dentro de la imagen ejecutada por `image_id` inmutable:
   Python `3.14.10` exacto, pacman `7.1.0.r9.g54d9411-4`, makepkg
   `makepkg (pacman) 7.1.0`, devtools `1:1.5.3-1`, los 219 paquetes del lock
   sin faltantes/extras, hashes de `pacman.conf`/`packages.sha256`/
   `/etc/makepkg.conf`, herramientas requeridas y usuario `builder` bloqueado;
4. opcionalmente, si se define `ZANKOURIA_BUILDER_OCI_ARCHIVE`, verifica el
   archivo OCI/docker-save local: SHA-256 y tamaño del tar, `oci-layout`,
   `index.json`, digest/tamaño de manifiesto, config y layers, plataforma,
   labels/env/rootfs y `manifest.json` híbrido de `docker save`.

El lock guarda en `build_result` la identidad de la imagen local, el origen
(`local_only`, `published=false`, `registry_pushed=false`, `repo_digests=[]`),
el archivo OCI local (`sha256=96be30d58882d57126e36c7fdc4f8bc6ad62701d74409ef8eef59a7a86fc64db`,
`size_bytes=1532210176`, manifiesto
`sha256:291ab9a48b024bd3f9a31e85db0856d4b72f9466e2b98ab29aafacc7dedffdf3`,
config `sha256:18ac9b4b...` y descriptores de los 5 layers), hashes de
artefactos (`definition_artifacts`) y herramientas de verificación
(`verification_tools`). El archivo OCI no se publica ni se sube a registry;
el lock referencia el archivo local de evidencia
`agent-04-evidence/zankouria-builder-2026-12-16-v1.docker-archive.tar`.

Si falta la imagen, cambia el ID/config/layers/plataforma/definición/lock,
falla la verificación de toolchain o se intenta sustituir por otro tag (por
ejemplo `archlinux:latest`), el build se detiene explícitamente. No hay
fallback automático a rolling: `rolling-experimental` solo se usa con
`ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1` (o modo explícito equivalente),
exige la misma imagen fijada por lock/digest (nunca `archlinux:latest` ni otra
imagen no fijada) y se marca `NON-REPRODUCIBLE/experimental` por sus repos
rolling, nunca release.

**Digest inmutable vs reproducibilidad byte a byte:** el ID
`sha256:18ac9b4b...` identifica la imagen construida y fijada; fija la
composición y permite verificar la imagen real usada. No demuestra que dos
`docker build` produzcan el mismo ID: el builder legacy de Docker 29.10.2
introdujo `Created`, timestamps de history, IDs de contenedor/parent y mtimes
de directorios/whiteouts distintos en la segunda construcción
(`sha256:22ce555d...`), aunque el manifiesto de paquetes y el sistema de
archivos coincidían. Se mantiene la receta sin cambiar; para reproducibilidad
byte a byte haría falta BuildKit/buildx con timestamps reescritos, no
disponible en este host.

## Archivos

| Archivo | Uso |
|---|---|
| `Containerfile` | Receta con base por digest, hashes, instalación offline fijada, usuario `builder`, entorno y labels. |
| `builder-image.lock.json` | Lock/manifiesto: base digest, snapshot, keyring, toolchain, 219 paquetes+hashes+URLs, argumentos, entorno, usuario, hashes de definición, `build_result` con imagen/OCI/hashes de artefactos y `verification_tools`. |
| `packages.sha256` | 438 líneas `sha256sum` de paquetes y `.sig` relativas a la base ALA de paquetes. |
| `pacman.conf` | Configuración pacman fijada/endurecida descrita arriba. |
| `build-image.sh` | Construcción local `docker build --no-cache --network host` (con mirror HTTP local si se pasa `--snapshot-dir`), verificación y export opcional `docker save`. Nunca hace push. |
| `verify-image.py` | Verificación estática de receta/lock/definición/hashes/OCI; verificación runtime completa (`--image`), verificación operativa de imagen local fijada (`--locked-local-image`) y verificación de archivo OCI (`--oci-archive`). Es un verificador del host, no se copia dentro de la imagen; construye los needles de detección de claves privadas por concatenación para no activar el escáner literal de `scripts/validate-packages.sh`. |
| `transfer-image.py` | Helper local de distribución verificable: `verify-archive` (sin Docker), `stage` (copia atómica con sidecar SHA-256, sin sobrescribir) y `verify` (archivo + imagen importada verificada por config digest/ID y sonda runtime de toolchain; tag local solo advisory y conflictivo falla cerrado). No publica ni usa red/claves. |
| `DISTRIBUTION.md` | Comparativa de opciones de distribución y protocolo local verificable (opción actual: archivo OCI versionado + lock en Git; registry por digest como evolución futura condicionada a decisión del owner; sin publicación). |

## Distribución y transferencia local verificable

El protocolo vigente para transferir el archivo OCI entre entornos usa el lock
de Git como autoridad y verifica la identidad por config digest/ID, nunca por
tag. No se publica en registry ni se crean releases. Resumen:

```bash
python3 builder-image/transfer-image.py verify-archive --archive ARCHIVO.tar
python3 builder-image/transfer-image.py stage --archive ARCHIVO.tar --dest DIR
# en consumidor limpio: docker load -i DIR/zankouria-builder-2026-12-16-v1.docker-archive.tar
python3 builder-image/transfer-image.py verify --archive DIR/zankouria-builder-2026-12-16-v1.docker-archive.tar
```

`verify-archive` valida lock/definición/hashes/OCI (manifiesto, config, capas,
plataforma, labels de base y definición). `verify` añade la inspección de la
imagen local por `image_id`/config digest, la sonda runtime exacta de
toolchain/paquetes y el rechazo de un tag local conflictivo. Detalles,
comparativa de opciones y límites en `builder-image/DISTRIBUTION.md`.
La verificación existente `verify-image.py --locked-local-image` se mantiene
sin cambios para el contrato de `scripts/build-packages.sh`.

`make test-image` ejecuta la cobertura pura de contrato/lock/distribución OCI
(`tests/ci/test_builder_image*.py`, sin Docker, también en CI hosted) y la
prueba Docker real (`tests/ci/test_oci_transfer_docker.py`, dos daemons
aislados temporales en el mismo host, no dos máquinas/VMs). La prueba real
requiere `ZANKOURIA_OCI_TRANSFER_ARCHIVE=/ruta/archivo.tar` y daemon Docker
local; en hosted se omite explícitamente sin simular éxito; `make test`/CI la
descubren vía `tests/ci/test_*.py`. La autenticación criptográfica del
artefacto sigue pendiente de ZK-030/ZK-007 (sin claves ni firmas añadidas);
ver `DISTRIBUTION.md`.

## Reconstrucción y verificación local

Requisitos: Docker local con la imagen base `archlinux@sha256:7ce4...`
disponible (se rechaza pull implícito), `python3`, `curl` en el host y, si se
usa `--snapshot-dir`, un snapshot extendido con `ARCH-SNAPSHOT.json` y
`checksums.sha256` verificados.

```bash
# Verificación estática (falla si lock/Containerfile/hashes no coinciden)
python3 builder-image/verify-image.py --snapshot-dir /ruta/a/snapshot-extended

# Verificación operativa obligatoria de la imagen local fijada (ID/config/layers/
# plataforma/toolchain) y del archivo OCI local opcional
python3 builder-image/verify-image.py --locked-local-image \
  --report /tmp/builder-image-locked-report.json
python3 builder-image/verify-image.py --locked-local-image \
  --oci-archive /ruta/zankouria-builder-2026-12-16-v1.docker-archive.tar

# Build local desde snapshot local (mirror HTTP 127.0.0.1 temporal, sin red externa)
builder-image/build-image.sh \
  --snapshot-dir /ruta/a/snapshot-extended \
  --tag zankouria-builder:2026-12-16-v1 \
  --report /tmp/builder-image-report.json \
  --oci-out /tmp/zankouria-builder-2026-12-16-v1.docker-archive.tar

# Alternativa sin snapshot local: descarga URLs fijadas de ALA 2026-12-10
# verificadas por SHA-256 dentro del build (requiere red a archive.archlinux.org)
builder-image/build-image.sh --tag zankouria-builder:2026-12-16-v1
```

`build-image.sh` ejecuta `docker build --no-cache --network host --platform
linux/amd64` con `SOURCE_DATE_EPOCH`, `DEFINITION_SHA256` y `PACKAGE_MIRROR`
como build args; después ejecuta `verify-image.py --image TAG` y, si se pide,
exporta con `docker save` y escribe el `.sha256` vecino. El script no publica
la imagen, no usa claves privadas y no crea claves de producción. El keyring
temporal del build se crea y elimina dentro del mismo `RUN`; no queda material
privado en la imagen.

El campo `definition.definition_sha256` del lock es
`sha256(bytes(Containerfile) || b"\n" || json_canónico(lock sin build_result ni
definition.definition_sha256))` con JSON UTF-8 ordenado y separadores `,`/`:`
(`ensure_ascii=False`). `build_result` queda fuera para permitir registrar el
resultado local sin cambiar la identidad de la receta. El label
`org.zankouria.builder-image.definition-sha256` de la imagen se pasa como build
arg y `verify-image.py` lo compara con la receta.

## Límites y advertencias

- **Un digest de entrada no demuestra por sí solo reproducibilidad de la
  imagen.** Fijar base + paquetes + hashes restringe los insumos, pero el
  proceso `docker build` (builder legacy de Docker 29.10.2 sin buildx/BuildKit
  en este host) registra `Created` y metadatos/history con tiempos de
  construcción; dos builds independientes pueden diferir en ID aunque el
  contenido de paquetes y la definición sean iguales. La comparación de dos
  builds y sus causas se documenta en el informe del ciclo. No se declara la
  imagen como reproducible por bytes ni release.
- `scripts/build-packages.sh` consume este lock y verifica la imagen real antes
  de cada build `snapshot-experimental`; no modifica `scripts/build-iso.sh`, el
  pin/contrato de `verify-arch-snapshot`, `dependencies.lock`, `Makefile` ni
  CI. La imagen preinstala las herramientas fijadas que el builder funcional
  instalaría desde el snapshot; el inner sigue usando el `pacman.conf` montado
  y su keyring fijado.
- El snapshot extendido es un fixture experimental del ciclo
  `post-approval-consolidation-2026-12-16`, no un snapshot de producción ni un
  cierre ZK-032 formal. `release-candidate`/`production-release` siguen
  fallando cerrado (ZK-030/ZK-007). ALA no se asume permanente; las URLs y
  hashes están fijados, sin fallback silencioso.
- La imagen se ejecuta como root por contrato del builder funcional; el
  aislamiento frente a código hostil no es una frontera de seguridad de release
  (el contenedor root sigue en la TCB). `builder` es no root, con contraseña
  bloqueada, sin sudoers y sin binario `sudo`; `su` puede fallar por
  autenticación y no se empaqueta polkit.
