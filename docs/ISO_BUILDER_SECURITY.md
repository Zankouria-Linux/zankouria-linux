# Seguridad y contención del builder de ISO

Este documento describe el hardening de `scripts/build-iso.sh` y
`scripts/iso-build-inner.sh` ejecutado en el ciclo
`reproducible-builds-2026-12-16` (rama `next/iso-builder-isolation-hardening`).
El builder de ISO sigue siendo **experimental y no-release**: no es un build
reproducible, no usa snapshots Arch fijados, no firma la ISO y no se declara
como frontera de seguridad de producción. El detalle de estado inicial,
pruebas, evidencias, riesgos residuales y recomendación está en el informe del
ciclo (`03-linux-iso-builder-hardening.md`).

## Estado inicial del builder

Antes de este cambio, `scripts/build-iso.sh` ejecutaba:

```text
docker run --rm --network host --privileged \
  -v "$ROOT":/work \
  -v zankouria-pacman-cache:/var/cache/pacman/pkg \
  -e HOST_UID -e HOST_GID -w /work archlinux:latest \
  bash /work/scripts/iso-build-inner.sh 2>&1 | tee out/logs/iso-build.log
```

`scripts/iso-build-inner.sh` instalaba `archiso base-devel python` con
`pacman -Sy`, copiaba el perfil y los artefactos a `/tmp/zankouria-build`,
sourceaba `out/zankouria-dev-key.env` (archivo de texto en el workspace),
ejecutaba `mkarchiso`, copiaba la ISO a `out/iso` y hacía
`chown -R "$HOST_UID:$HOST_GID" out/iso` con errores silenciados.

Problemas principales:

- `--privileged` otorgaba todas las capabilities (`CapEff=000001ffffffffff`),
  `Seccomp=0`, `NoNewPrivs=0` y ~227 entradas en `/dev`, incluyendo
  dispositivos de bloque y caracteres del host (`/dev/sda`, `/dev/kvm`,
  `/dev/mem`, `/dev/port`, `/dev/kmsg`, `/dev/dri`, `/dev/loop-control`) y
  `cgroup2` en lectura/escritura.
- El repositorio completo estaba montado en lectura/escritura en `/work`: un
  proceso root malicioso o comprometido dentro del contenedor podía alterar
  `.git`, scripts, documentación, `out/packages`, `out/repo` o futuros builds.
- Había red host, volumen compartido persistente de caché pacman y una imagen
  `archlinux:latest` mutable con pull implícito.
- La fingerprint de desarrollo se obtenía con `source` de un archivo del
  workspace; no había verificación de aislamiento del contenedor, ni
  validación de que la salida del contenedor fuera regular/no-symlink, ni
  publicación atómica con checksum verificado en host.
- No había trap de limpieza: matar el cliente SIGTERM podía dejar el
  contenedor en ejecución y el staging en disco.

## Modelo de amenazas

### Activos

- Filesystem del host y dispositivos (bloque, KVM, memoria, red).
- Worktree del repositorio: `.git`, `scripts/`, `iso/profile/`, `out/repo`,
  `out/packages`, `out/iso`, logs y archivos de configuración.
- Clave pública de desarrollo `out/zankouria-dev-key.gpg` y el archivo
  `out/zankouria-dev-key.env`. La clave privada de desarrollo vive fuera del
  repositorio (`$HOME/.zankouria-dev-keys`, valor de `ZANKOURIA_KEYRING_DIR`)
  y **nunca** es leída, montada ni pasada al contenedor por este flujo.
- Red del host y servicios accesibles desde `localhost`/LAN.
- Volúmenes Docker persistentes (se elimina el uso de la caché compartida).
- Artefactos ISO publicados y futuros builds.

### Entradas y ejecución no confiable

- Perfil `iso/profile/` y plantillas `customize_airootfs.sh.in`,
  `zankouria-dev-key.service.in`, entradas de arranque y `pacman.conf`.
- Paquetes de `out/packages` y repositorio firmado de `out/repo`.
- `scripts/iso-build-inner.sh` montado en `/staging/scripts/`.
- Imagen `archlinux:latest` y paquetes Arch rolling obtenidos de mirrors
  durante `pacman -Sy`/`pacstrap`, más el propio `mkarchiso`/`arch-chroot`.
- `customize_airootfs.sh` se ejecuta como root dentro del chroot de `mkarchiso`
  (con `useradd`, `runuser`, `mkinitcpio`, etc.). Un perfil o paquete
  comprometido puede ejecutar código arbitrario como root dentro del
  contenedor.

### Capacidades del adversario dentro del contenedor

Un proceso root comprometido dentro del contenedor puede intentar:

- montar/desmontar/remontar, crear namespaces, hacer `chroot` y `mknod`;
- leer los inputs montados y escribirse en `/out`;
- abusar de la red host y de cualquier dispositivo expuesto en `/dev`;
- agotar CPU/RAM/disco o dejar procesos huérfanos;
- intentar escapar mediante vulnerabilidades de kernel, runc o Docker.

### Qué mitiga este cambio

- **Sin `--privileged`:** `--cap-drop=ALL` y allowlist explícita de 12
  capabilities, `--security-opt=no-new-privileges=true`, seccomp por defecto
  de Docker (`Seccomp=2`), `--cgroupns=private` y sin `--device`.
- **Sin dispositivos del host:** `/dev` conserva solo dispositivos básicos
  (null/zero/full/random/urandom/tty/ptmx/pts); no hay dispositivos de bloque.
- **Sin montar el repo original:** el host preflight valida los inputs y copia
  una copia por build en `out/iso-builds/build.XXXXXX/inputs`; el contenedor
  solo recibe `/staging` (copia, montaje `:ro`), `/out` (staging de salida
  dedicado rw) y `-w /staging`. No se monta `$ROOT`, ni `.git`, ni
  `out/iso`, ni `out/logs`, ni `out/zankouria-dev-key.env`.
- **Contención de la salida:** el host valida que la salida del contenedor
  sean archivos regulares `*.iso` con nombre permitido y checksum
  coincidente, y publica en `out/iso` con copia temporal + `mv -fT`; el
  checksum final se genera en host con nombre base. El checksum del
  contenedor es integridad de transporte frente al propio contenedor, no una
  prueba de autenticidad.
- **Fingerprint sin `source`:** el host extrae `ZANKOURIA_DEV_KEY` de
  `out/zankouria-dev-key.env` con `awk`, exige exactamente una línea y 40/64
  hex; pasa solo `ZANKOURIA_DEV_KEY_FPR` al contenedor. El `.env` no se
  monta ni se sourcea, y la ruta del keyring privado no se expone.
- **Preflight fail-closed:** inputs sensibles deben ser archivos/directorios
  regulares no symlink; se rechaza `out/repo`, `out/packages`, `out/iso` o
  `iso/profile` symlink; la imagen debe existir localmente (`docker image
  inspect`, sin pull implícito).
- **Verificación interna:** `iso-build-inner.sh` verifica al arrancar
  `CapEff`/`CapBnd` exactos, `NoNewPrivs=1`, `Seccomp=2`, ausencia de
  dispositivos de bloque y allowlist de dispositivos de carácter/symlinks en
  `/dev`, y comprueba que los paths de `/staging` estén montados `ro`.
- **Sin volumen de caché compartida:** se elimina
  `zankouria-pacman-cache`; la caché pacman del contenedor es efímera.
- **Limpieza e interrupción:** contenedor con `--name` y trap `EXIT`/`INT`/
  `TERM` que ejecuta `docker rm -f` antes de matar el cliente y borra el
  staging; el contenedor también usa `--rm`. El `docker run` se ejecuta en
  background + `wait` para que las señales disparen el trap de inmediato
  (un `docker run` foreground con `| tee` no salía de forma fiable ante
  SIGTERM).
- **Copia de inputs y montaje `:ro`:** en Docker rootful con
  `CAP_SYS_ADMIN`, un bind `:ro` puede remontarse a `rw` (verificado
  empíricamente con `mount -o remount,rw`). Por eso `:ro` se usa solo como
  defensa en profundidad/verificación inicial y la protección de escritura del
  repo original se basa en no montarlo: solo se monta la copia desechable del
  staging.

### Riesgos residuales y límites explícitos

- El contenedor es **rootful** (Podman rootless no está disponible; Docker no
  acepta `--userns=private` en este host). Root dentro del contenedor y
  `CAP_SYS_ADMIN` siguen en la TCB del builder. Una vulnerabilidad de kernel,
  runc o Docker podría escapar del contenedor; esto no es una frontera de
  seguridad fuerte frente a código no confiable.
- La red del host sigue siendo necesaria para el flujo actual con
  `archlinux:latest` y `pacstrap` contra mirrors Arch rolling (el host no
  tiene red bridge por defecto y `--network bridge` no tiene ruta/DNS). El
  contenedor puede alcanzar `localhost`/LAN del host. El modo offline con
  `--network none` queda como trabajo futuro (imagen builder con digest fijado
  y paquetes preinstalados/cacheados).
- `archlinux:latest` es mutable, no está fijada por digest y los paquetes Arch
  son rolling: no hay reproducibilidad binaria ni garantía de cadena de
  suministro. Solo se evita el pull implícito exigiendo imagen local.
- Si un proceso comprometido remonta `/staging` a rw, puede alterar su copia
  de inputs y producir una ISO manipulada; el host solo verifica formato,
  nombre y checksum de transporte. La ISO resultante no es confiable para
  release sin firma/reproducibilidad y cadena de confianza (ZK-030/ZK-007).
- El contenedor conserva `CAP_SYS_ADMIN` porque `pacstrap`/`arch-chroot`
  necesitan `mount`/`unshare --fork --pid`; no se ha validado un flujo ISO
  productivo completo con el perfil KDE real bajo este perfil en este ciclo
  (solo un perfil mínimo de fixture y sondas reales).
- El perfil `iso/profile` real usa `uefi.systemd-boot` además de
  `bios.syslinux`; el probe end-to-end usó solo BIOS. `mkfs.fat`/mtools/
  `xorriso` son herramientas de usuario y el código de `mkarchiso` 92-1 no usa
  `losetup`/`systemd-nspawn`, pero la ISO UEFI de producción no se generó ni
  arrancó en QEMU en este ciclo.
- No se tocaron `Makefile`, `.github/workflows/ci.yml`, ADR/backlog,
  `scripts/build-packages*`, `scripts/build-inputs.py`,
  `scripts/check-effective-pacman.py`, `scripts/fetch-dependencies.sh`,
  `tools/*` ni `tests/{zk032,snapshot-contract,build-contract}`.

## Operaciones necesarias y sondas reales (Docker 29.10.2)

Entorno de las sondas: Docker Engine 29.10.2, runc 1.6.0, containerd 2.4.3,
driver btrfs, cgroup v2 systemd, seccomp builtin, kernel 7.3.8-1-cachyos,
usuario en grupo `docker`, `podman` ausente, imagen local `archlinux:latest`
ID `sha256:18430017fe50857a2d2e07ebcd206a371bf3d4e3a381dff8cfd68d4b776432cf`.

Operaciones que necesita el flujo ISO actual:

1. `pacman -Sy archiso base-devel python` (requiere red) y `repo-add`.
2. `mkarchiso` 92-1: `pacstrap` + `arch-chroot` en modo offline, que montan
   `proc`, `sysfs`, `devtmpfs`, `devpts`, `tmpfs` (shm y /tmp), bind de `/run`,
   usan `unshare --fork --pid`, `chroot`, `useradd`/`runuser`/`chown` en
   `customize_airootfs.sh`, `mkinitcpio -P`; luego `mksquashfs`, `mkfs.fat` +
   mtools (UEFI), `xorriso` (espacio de usuario). `mkarchiso` 92-1 no invoca
   `systemd-nspawn`, `losetup` ni `--privileged`.

Resultados empíricos (detalle en evidencias del ciclo):

| Perfil | CapEff / seguridad | Resultado de operaciones |
|---|---|---|
| `--privileged` (baseline actual previo) | `000001ffffffffff`; Seccomp 0; NoNewPrivs 0; 227 nodos `/dev` con bloque y `/dev/kvm`, `/dev/mem`, `/dev/port`, `/dev/sda`, `/dev/loop-control`; cgroup rw | Todo permitido; riesgo de host inaceptable. Rechazado. |
| Docker por defecto (sin flags) | `00000000a80425fb`; Seccomp 2; NoNewPrivs 0 | `mount` tmpfs/proc/sysfs/devtmpfs/devpts/bind: EPERM; `unshare --fork --pid`/`--mount`: EPERM; `chroot` y `mknod` OK (caps default); sin bloque en `/dev`. No sirve para `mkarchiso`. |
| `--cap-drop=ALL --cap-add=SYS_ADMIN` solo | `0000000000200000`; NoNewPrivs 1; Seccomp 2 | Mounts y unshare OK; `chroot` falla (falta `SYS_CHROOT`); `mknod` falla; no puede escribir `/out` del host UID 1000 (falta `DAC_OVERRIDE`). Demuestra necesidad de `SYS_CHROOT`/`DAC_OVERRIDE`. |
| Allowlist core-8 (`CHOWN,DAC_OVERRIDE,FSETID,FOWNER,SETGID,SETUID,SYS_CHROOT,SYS_ADMIN`) | `00000000002400db`; NoNewPrivs 1; Seccomp 2 | Mounts tmpfs/proc/sysfs/devtmpfs/devpts/bind OK; unshare pid/mount OK; `chroot` OK; `mknod` EPERM. Perfil más estrecho no usado para el flujo completo; se conserva la allowlist de 12 por paridad con el builder de paquetes. |
| **Allowlist-12 elegida** | `00000000882401fb`; NoNewPrivs 1; Seccomp 2; solo dispositivos básicos sin bloque | Mounts tmpfs/proc/sysfs/devtmpfs/devpts/bind OK; unshare pid/mount OK; `chroot` OK; `mknod` OK; `mkarchiso` mínimo end-to-end OK (BIOS/syslinux, squashfs gzip; 347.078.656 bytes, SHA-256 `9fd67811324412ba5ca88dfd455d1bb5b06a6da64878df5dfecec8b4835e3402`); e2e con `build-iso.sh` + `iso-build-inner.sh` reales OK (ISO fixture 434.110.464 bytes, SHA-256 `970a167b7f205c99aa6305525855de7b1e968bc1bdfd089d588bd2b4ced3c098`, ownership host, checksum OK). |
| Userns/rootless | `docker run --userns=private` → `invalid USER mode`; `--userns=host` funciona sin remap; `podman` ausente; `unshare --user --map-root-user` falla en default/core-8 y no crea frontera rootless del daemon | No hay alternativa rootless disponible en este host. Se recomienda rootless Podman o VM aislada a futuro. |
| Red | `docker network ls`: solo `host`, `none`, red de otro compose; `--network bridge`: sin ruta/DNS (`Could not resolve host`, `Network is unreachable`) | `--network host` es imprescindible para el flujo online actual; se elimina la caché compartida. Futuro: imagen offline/digest + `--network none`. |
| Mounts `:ro` | Probe con allowlist-12: `mount -o remount,rw` sobre bind `:ro` **funciona** y modifica el archivo del host | `:ro` no es frontera de escritura en rootful CAP_SYS_ADMIN. Mitigado montando solo copia de staging desechable, nunca el repo original; probado: contenedor remonta `/staging` y altera copia, el `profiledef.sh` original queda intacto. |

Allowlist de 12 capabilities usada en host e inner: `CHOWN`, `DAC_OVERRIDE`,
`FSETID`, `FOWNER`, `KILL`, `SETGID`, `SETUID`, `SETPCAP`, `SYS_CHROOT`,
`SYS_ADMIN`, `MKNOD`, `SETFCAP`.

## Cambios y pruebas

Archivos modificados/creados en la rama
`next/iso-builder-isolation-hardening`:

- `scripts/build-iso.sh`: preflight de inputs regulares/no-symlink, extracción
  segura de fingerprint, comprobación de imagen local sin pull implícito,
  allowlist de capabilities junto con `no-new-privileges`, seccomp por
  defecto, `cgroupns=private`, staging privado de inputs montado `:ro` en
  `/staging`, salida aislada `/out`, sin caché compartida ni repo `/work`,
  ejecución en background con `wait`, trap de limpieza `docker rm -f` +
  borrado de staging, validación de salida regular/checksum/publicación
  atómica y checksum final con nombre base.
- `scripts/iso-build-inner.sh`: verificación fail-closed de `CapEff`/`CapBnd`,
  `NoNewPrivs=1`, `Seccomp=2`, dispositivos de `/dev` y allowlist; validación
  de `HOST_UID`/`HOST_GID`/`ZANKOURIA_DEV_KEY_FPR` sin `source`; comprobación
  de mounts `ro` de `/staging`; salida y checksum con nombre base; `chown`
  explícito solo de la ISO y su `.sha256` generados (sin `chown -R` ni
  silenciar errores).
- `tests/ci/test_iso_isolation.py`: 8 pruebas estáticas/unitarias con doble de
  Docker y fixture temporal: allowlist y flags sin `--privileged`, mounts
  mínimos (solo `/staging` copia `:ro` y `/out`), ausencia de montajes del repo
  original/caché/`.env`, parseo de `.env` sin ejecución, fallos de Docker,
  salidas symlink/checksum inválido/ausentes rechazadas, limpieza en
  SIGTERM/interrupción, publicación con checksum/ownership y contrato estático
  del inner.
- `docs/ISO_BUILDER_SECURITY.md`: este documento.

Comandos de verificación en el ciclo:

```bash
bash -n scripts/build-iso.sh scripts/iso-build-inner.sh
python3 -m unittest discover -s tests/ci -p 'test_iso_isolation.py' -v
python3 -m unittest discover -s tests/ci -p 'test_ci_suite_wiring.py' -v
make validate   # si las dependencias fijadas están disponibles
```

No se ejecutó `make build-iso` sobre el perfil KDE de producción ni se generó
una ISO de producción; las pruebas reales usaron perfiles/fixtures temporales
mínimos y contenedores efímeros, sin publicar artefactos.

## Recomendación futura

Para release/producto no se debe confiar en este contenedor rootful como
frontera de seguridad. Arquitectura recomendada:

1. VM dedicada y efímera (QEMU/virtiofs con inputs `:ro` y salida controlada,
   sin red o red filtrada) o, si se mantiene contenedor, Podman rootless con
   user namespaces reales y sin `CAP_SYS_ADMIN` en el host inicial.
2. Imagen builder fijada por digest y construida desde snapshot Arch inmutable
   con `archiso`/herramientas y paquetes precargados, ejecutable con
   `--network none`; cadena de confianza ZK-030/ZK-007 aprobada.
3. Perfil y paquetes de entrada verificados por hash, salida reproducible y
   firmada fuera del contenedor, con publicación solo tras verificación host.
