# Seguridad y contención del builder de ISO

Este documento describe el estado y el hardening de `scripts/build-iso.sh` y
`scripts/iso-build-inner.sh`. La base endurecida se introdujo en PR #12 y se
amplió en PR #16; la integración posterior añadió red controlada por proxy
Unix con allowlist, imagen y snapshot fijados por digest/fecha, y verificación
fail-closed de ausencia de cadena de producción.

El builder de ISO sigue siendo **experimental y no-release**: no es un build
reproducible, no firma la ISO y no se declara como frontera de seguridad de
producción. El contenedor sigue siendo rootful con `CAP_SYS_ADMIN` en la TCB.
Los bloqueos previos de composición (10 paquetes con `hardware-probe`), snapshot, PGP
upstream y builder fijado quedaron resueltos en la integración 2026-12-30; el snapshot Arch
de build `arch-x86_64-2026-12-10-4eaab64d8457111e5bb1fad0d798d206453ef137d6ed548a4930b2c6398fb010`
(696 paquetes) pasa closure 696/696. La ISO experimental de referencia `8890e149…` tiene QEMU
4/4 PASS; la validación física Live inicial reportó Bluetooth FAIL y Firefox ausente,
corregidos en la rama integrada pendiente de rebuild/revalidación.

## Estado inicial (base 0a42c840)

En `0a42c840633ffef1354ab218facbd438db5164be` (incluye PR #12 y #16):

- `scripts/build-iso.sh` ejecutaba el contenedor rootful sin `--privileged`,
  con allowlist exacta de 8 capabilities (`CHOWN`, `DAC_OVERRIDE`, `FSETID`,
  `FOWNER`, `SETGID`, `SETUID`, `SYS_CHROOT`, `SYS_ADMIN`), seccomp por
  defecto, `--security-opt=no-new-privileges=true`, `--cgroupns=private`,
  `--network host` obligatorio, imagen por defecto
  `archlinux@sha256:7ce4d7b3fadf988721f261c0905557907eaa30f6edc3ada279b0515cdfe567bc`
  y override `ZANKOURIA_ISO_IMAGE` que aceptaba tags versionados además de
  digests.
- `scripts/iso-build-inner.sh` verificaba `CapEff`/`CapBnd`/`CapPrm`,
  `NoNewPrivs`, `Seccomp`, `/dev` `tmpfs` con allowlist, mounts `ro` y
  `/staging`/`/out` dedicados; ejecutaba `pacman -Sy --noconfirm --needed
  archiso base-devel python` contra mirrors rolling del contenedor y
  `pacstrap` contra `/etc/pacman.d/mirrorlist` rolling para `[core]`/`[extra]`;
  embebía la clave pública dev; no firmaba la ISO.
- Staging privado `0700` con copia de inputs, salida `/out` aislada, validación
  de salida regular/nombre/checksum y publicación atómica; trap `EXIT INT TERM
  HUP` con `docker rm -f`, kill del cliente y borrado de staging.
- Riesgos pendientes: `--network host` compartía el namespace de red del host;
  la imagen por defecto no tenía `python3` y el modelo de red no ofrecía
  allowlist; `pacman -Sy` y `pacstrap` resolvían paquetes rolling; override
  aceptaba tags; contenedor rootful con `CAP_SYS_ADMIN`; ISO sin firma; sin
  reproducibilidad release.

## Modelo de amenazas actualizado

### Activos

- Filesystem y dispositivos del host (bloque, KVM, memoria, red).
- Worktree del repositorio: `.git`, `scripts/`, `iso/profile/`, `out/repo`,
  `out/packages`, `out/iso`, `out/logs`, `out/iso-builds`, `builder-image/`.
- Clave pública de desarrollo `out/zankouria-dev-key.gpg` y el archivo
  `out/zankouria-dev-key.env` (solo se usa la fingerprint). La clave privada
  de desarrollo vive fuera del repositorio (`$HOME/.zankouria-dev-keys`, valor
  de `ZANKOURIA_KEYRING_DIR`) y nunca es leída, montada ni pasada al
  contenedor por este flujo. No hay clave de producción y no se generan ni
  usan claves de producción.
- Red del host, servicios en `localhost`/LAN y el socket del proxy de egress.
- Artefactos ISO publicados o futuros builds.

### Entradas y ejecución no confiable

- Perfil `iso/profile/` y plantillas `customize_airootfs.sh.in`,
  `zankouria-dev-key.service.in`, entradas de arranque y `pacman.conf`.
- Paquetes de `out/packages` y repositorio firmado de `out/repo`.
- `scripts/iso-build-inner.sh` copiado al staging y montado en
  `/staging/scripts/`.
- Imagen fijada por digest/ID, paquetes del snapshot Arch fijado
  `2026/12/10` descargados de `archive.archlinux.org` a través del proxy (o de
  la red host en modo explícito `host-experimental`), y `mkarchiso` 92-1.
- `customize_airootfs.sh` se ejecuta como root dentro del chroot de
  `mkarchiso` (`useradd`, `runuser`, `mkinitcpio`, etc.). Un perfil o paquete
  comprometido puede ejecutar código arbitrario como root dentro del
  contenedor. En modo `proxy` ese código solo puede abrir conexiones al
  socket Unix del proxy con allowlist `archive.archlinux.org:443`; no tiene
  interfaces de red ni ruta por defecto.

### Operaciones privilegiadas necesarias y capabilities

El flujo actual (`pacman`, `pacstrap`, `arch-chroot`, `mkarchiso` 92-1,
`mksquashfs`, `xorriso`, `bsdtar`) necesita root y 8 capabilities en el
contenedor rootful:

| Capability | Uso real |
|---|---|
| `CHOWN` | `pacstrap`/`mkarchiso`/`customize`: chown de archivos y home del usuario live. |
| `DAC_OVERRIDE` | Escribir en `/out` montado por el host (dueño UID/GID del host) y atravesar staging `0700` y el socket del proxy. |
| `FSETID` | Extracción de paquetes con bits setuid/setgid (p. ej. `passwd`, `su`, `sudo`, `wall`/`write`). |
| `FOWNER` | `chmod`/permisos sobre archivos creados o cedidos durante `useradd`/pacstrap. Sin esta capability se observó `useradd: warning: chmod(/home/zankouria): Operation not permitted`. |
| `SETGID` | `useradd`/`runuser` y cambios de grupo del usuario live. |
| `SETUID` | `useradd`/`runuser` (procesos no root en `customize_airootfs.sh`). |
| `SYS_CHROOT` | `arch-chroot`/`mkarchiso` para entrar al chroot del airootfs. |
| `SYS_ADMIN` | `mount`/`umount`/`unshare --fork --pid` de `pacstrap`/`arch-chroot` (`proc`, `sysfs`, `devtmpfs`, `devpts`, `tmpfs`, bind de `/run`). |

En sondeos con la allowlist de 7 capabilities (sin `SYS_ADMIN`) el contenedor
puede ejecutar `chroot`, `mksquashfs`, `xorriso`, `mkfs.fat` y `bsdtar`
(herramientas en espacio de usuario), pero fallan `mount -t tmpfs`,
`unshare -m`, `unshare --fork --pid` y por tanto `pacstrap`/`arch-chroot` en
modo root. En sondeos con 8 capabilities `mount -t tmpfs` y `unshare`
funcionan. `mount -o loop` falla incluso con 8 capabilities porque el
contenedor no expone `/dev/loop-control` ni dispositivos de bloque; el perfil
actual usa `airootfs_image_type="squashfs"` sin loop. Un perfil futuro con
`ext4+squashfs` o loop fallaría cerrado y requeriría revisión, no ampliar
capabilities sin análisis.

### User namespaces y rootless (sondeo)

- Docker 29.10.2 rechaza `--userns=private` (`--userns: invalid USER mode`).
- Con el seccomp por defecto, `unshare -Ur` falla (`Operation not permitted`)
  dentro del contenedor tanto como root con `--cap-drop=ALL` como con
  `--user 65534:65534`, con o sin `no-new-privileges`.
- Con `--security-opt seccomp=unconfined --user 65532:65532 --cap-drop=ALL`,
  `unshare -Ur id` y `unshare -Urnm` con montaje `tmpfs` funcionan. Pero eso
  desactiva el filtro seccomp (`Seccomp=0`), contradice la verificación
  `Seccomp=2` y el rootless de `arch-chroot`/`pacstrap` (`-N`,
  `--map-auto`) necesita una línea en `/etc/subuid`/`/etc/subgid`, que está
  vacía en la imagen (`unshare --map-auto` falla: `no line matching user
  "builder" in /etc/subuid`). Por eso no se adopta como modo por defecto; el
  contenedor sigue siendo rootful con `CAP_SYS_ADMIN`.

Se eliminaron de la allowlist anterior `KILL`, `SETPCAP`, `MKNOD` y
`SETFCAP`: el fixture mínimo completó `pacstrap`, `customize_airootfs.sh`
(`useradd`/`runuser`/`mkinitcpio -P`) y `mkarchiso` completo sin ellas; los
paquetes del fixture no requirieron file capabilities y `mkarchiso` 92-1 no
invoca `mknod`/`setcap`. Si un perfil futuro los invoca, el build fallará
cerrado y habrá que revisar el perfil, no ampliar la allowlist sin análisis.

### Dispositivos, mounts, namespaces y red

- **Sin `--privileged` ni `--device`.** `/dev` debe ser `tmpfs` (verificado en
  runtime) y solo puede contener dispositivos de carácter básicos
  (`null`, `zero`, `full`, `random`, `urandom`, `tty`, `console`, `ptmx`,
  `pts/ptmx`) y symlinks permitidos; se rechazan dispositivos de bloque y
  cualquier otro carácter/symlink. No hay `/dev/kvm`, `/dev/mem`, `/dev/port`,
  `/dev/dri`, `/dev/sda` ni `/dev/loop-control`.
- **Solo dos bind mounts:** `/staging:ro` (copia privada de inputs por build,
  incluida la ruta del socket del proxy) y `/out:rw` (staging de salida). No
  se montan `$ROOT`, `.git`, `out/logs`, `out/iso`, `out/zankouria-dev-key.env`
  ni `out/zankouria-dev-key.gpg` original (solo su copia en staging). El inner
  verifica que `/staging` y `/out` sean puntos de montaje dedicados, que no
  haya mounts anidados bajo ellos, que los inputs de staging estén `ro`, y
  que `/sys`, `/sys/fs/cgroup` y `/proc/sys` estén `ro`.
- **`:ro` no es frontera de escritura en rootful con `CAP_SYS_ADMIN`:** se
  verificó que el contenedor puede ejecutar `mount -o remount,rw /staging` y
  alterar la copia desechable. Por eso el repo original nunca se monta y la
  salida del contenedor se trata como no confiable (regular, nombre permitido,
  checksum de transporte coincidente, publicación atómica temporal + `mv
  -fT`). El escudo es no montar el repo original, no la opción `:ro`.
- **Namespaces:** `--cgroupns=private`; sin `--userns=private`; `CAP_SYS_ADMIN`
  permite mounts/unshare dentro del contenedor, no una frontera fuerte frente a
  código hostil.
- **Red por defecto (`proxy`):** el contenedor corre con `--network none`
  (solo interfaz `lo`, sin ruta por defecto; el inner lo verifica). El host
  inicia un proxy Python sobre socket Unix
  `$STAGE/inputs/egress/proxy.sock` montado read-only en
  `/staging/egress/proxy.sock`, con allowlist exacta
  `archive.archlinux.org:443` para `CONNECT` (cualquier otro host, puerto o
  método recibe 403; error de upstream 502). El inner inicia un relay
  Python local en `127.0.0.1:3128` que conecta al socket Unix y exporta
  `http_proxy`/`https_proxy`; `pacman`, `pacstrap` y `curl` descargan desde
  `https://archive.archlinux.org/repos/2026/12/10/$repo/os/$arch`. El túnel
  `CONNECT` no termina TLS en el host: la verificación TLS y de firmas PGP
  ocurre en el contenedor. Si el proxy no arranca, si la imagen no tiene
  `python3` o si el socket falta, el build falla cerrado; no hay fallback
  automático a red host.
- **Red experimental (`host-experimental`):** solo con opt-in explícito
  `ZANKOURIA_ISO_NETWORK=host-experimental` se usa `--network host`; el host
  emite un aviso, el inner registra el modo y no se verifica aislamiento de
  red. Cualquier otro valor (`none`, `host`, `bridge`) es rechazado. Este modo
  conserva el riesgo alto de acceso a `localhost`/LAN del host y no es el
  default.
- **Por qué falló la red bridge en pruebas previas:** el daemon Docker de este
  host tiene `/etc/docker/daemon.json` con `"iptables": false` y
  `"bridge": "none"`. Sondeos actuales: `--network none` no tiene DNS ni TCP;
  `--network bridge` solo tiene `lo`; una bridge dedicada crea interfaz
  `172.18.0.2`, resuelve DNS con el resolver embebido `127.0.0.11`, pero el
  TCP a mirrors y externo expira porque no hay NAT/masquerade; un listener
  TCP temporal en el gateway `172.18.0.1` no recibió conexión. Una red
  `--internal` no tiene
  ruta por defecto, no resuelve DNS ni alcanza el gateway; `--network host`
  alcanza `127.0.0.1` del host. El proxy Unix evita depender de
  NAT/iptables y no comparte el namespace de red host.

### Secretos y claves

- La fingerprint `ZANKOURIA_DEV_KEY` se extrae de
  `out/zankouria-dev-key.env` con `awk` (sin `source`), exigiendo exactamente
  una línea y 40/64 hex; solo se pasa `ZANKOURIA_DEV_KEY_FPR` al contenedor.
  El `.env` no se copia ni se monta, y la ruta del keyring privado no se
  expone.
- `out/zankouria-dev-key.gpg` debe ser un archivo regular, no symlink y no
  vacío; se copia a staging y se embebe en la ISO como clave pública de
  desarrollo.
- La clave privada de desarrollo nunca se lee ni se monta; no se generan
  claves de producción y no se firma la ISO (`mkarchiso` reporta `GPG key:
  None`, `GPG signer: None` en el log).
- **Ausencia de cadena de producción fail-closed:** `ZANKOURIA_ISO_MODE`
  solo admite `experimental` (default). `release`, `release-candidate` y
  `production-release` fallan cerrados antes de llamar a Docker con el mensaje
  de que falta la cadena/clave de producción (ZK-030/ZK-007). El inner repite
  el rechazo. No existe un modo release que pueda presentar una ISO firmada
  con clave dev como release.

### Imagen, dependencias y reproducibilidad

- **Imagen por defecto fijada por ID/digest local:**
  `sha256:18ac9b4b33f0adc50eea65e5463bcad46bc09974e45208cae28afeb4433340f1`
  (coincide con `build_result.image_id` de
  `builder-image/builder-image.lock.json`, imagen local
  `zankouria-builder:2026-12-16-v1`, no publicada). Se comprueba que exista
  localmente (`docker image inspect`), que el ID inspeccionado sea un
  `sha256:<64hex>` y que coincida con la referencia si se fijó por ID local;
  no hay pull implícito. `ZANKOURIA_ISO_IMAGE` solo admite
  `repo@sha256:<64hex>` o `sha256:<64hex>`; `:latest` y cualquier tag sin
  digest se rechazan.
- La imagen `zankouria-builder` aporta `python3` (necesario para el relay del
  proxy), `base-devel`, `arch-install-scripts`, `curl`, keyring y un
  `pacman.conf` fijado al snapshot 2026-12-10, pero **no** incluye `archiso`,
  `squashfs-tools`, `xorriso` ni `dosfstools`. El inner instala
  `archiso base-devel python` con un `/tmp/zankouria-toolchain-pacman.conf`
  generado con `SigLevel = Required DatabaseOptional` y servidores
  `https://archive.archlinux.org/repos/2026/12/10/$repo/os/$arch` (sin
  mirrorlist rolling). Se registran las versiones (`archiso 92-1`,
  `base-devel 1-2`, `python 3.14.10-1`).
- El perfil de build `iso/profile/pacman.conf` se parchea en el inner: se
  exige exactamente dos líneas `Include = /etc/pacman.d/mirrorlist` (`[core]`
  y `[extra]`) y se sustituyen por el mismo servidor de snapshot; si el conteo
  no es dos o queda un Include, el build falla cerrado. El repositorio
  `[zankouria]` sigue siendo `file:///opt/zankouria/buildrepo/$arch` con
  `SigLevel = Optional` (repo de build sin firmas, flujo dev existente). El
  `pacman.conf` del sistema live (`airootfs/etc/pacman.conf`) no se modifica.
- El snapshot 2026/12/10 se puede sobrescribir explícitamente con
  `ZANKOURIA_ISO_ARCH_SNAPSHOT_DATE=YYYY/MM/DD` (formato validado); el proxy
  solo permite `archive.archlinux.org:443`. No es reproducibilidad binaria:
  sigue dependiendo de la disponibilidad del snapshot externo y de firmas PGP
  de Arch; no hay snapshot local completo ni imagen ISO dedicada publicada.
- **Relación con imagen dedicada de ISO:** se evaluó usar la imagen versionada
  del builder de paquetes como base; aporta el runtime Python y el snapshot
  fijado, pero no las herramientas de archiso. Una imagen específica de ISO
  con `archiso`/herramientas precargadas y digest publicado sería preferible
  para eliminar la instalación en runtime y la dependencia de red; no se creó
  porque `builder-image/*` queda fuera de este flujo y no hay imagen publicada
  con digest. Queda como recomendación.

### Salida, usuario y limpieza

- Directorios `out/` y `out/{iso,logs,iso-builds}` deben ser directorios
  regulares no symlink; el log no puede ser symlink ni no-regular; staging y
  `OUT_STAGE` se crean con modo `0700`; staging egress/proxy también `0700`.
- La salida del contenedor se valida en host: solo `*.iso` regulares (no
  symlink) con nombre `[A-Za-z0-9][A-Za-z0-9._-]*.iso`, `.sha256` regular,
  checksum `[0-9a-f]{64}` coincidente con el archivo, copia temporal y
  `mv -fT` atómico; el checksum final se genera en host con nombre base. El
  inner genera temporal + `mv -fT` de ISO/checksum y `chown` explícito solo de
  ambos archivos.
- El builder usa `--name` y trap `EXIT INT TERM HUP`: `docker rm -f`, kill del
  cliente en background, `wait`, terminación y `wait` del proceso proxy de
  egress, borrado de temporal de publicación y `rm -rf` del staging. En modo
  proxy el socket Unix y el script del proxy viven dentro de `$STAGE`, por lo
  que desaparecen con el staging. Probado con SIGTERM real y con tests de
  proceso proxy residual ausente.
- `docker_args` no usa `--privileged`, `--device`, `--userns=private` ni
  caché compartida; usa `--cap-drop=ALL`, allowlist de 8 capabilities,
  `no-new-privileges`, seccomp por defecto, `cgroupns=private`, `--network
  none` en modo proxy (o `--network host` solo con
  `ZANKOURIA_ISO_NETWORK=host-experimental`) y mounts `/staging:ro` + `/out`.

## Sondas reales (Docker 29.10.2)

Entorno: Docker Engine/Cliente 29.10.2, runc 1.6.0, containerd 2.4.3,
driver btrfs, cgroup v2 systemd, kernel 7.3.8-1-cachyos, `podman` y
`rootlesskit`/`slirp4netns` ausentes, usuario del host en grupo `docker`, kernel
`user.max_user_namespaces=127715`, `/etc/subuid` del host con rango configurado.
Evidencias no versionadas en el repositorio.

| Sonda | Resultado real |
|---|---|
| Causa de red previa | `/etc/docker/daemon.json`: `"iptables": false`, `"bridge": "none"`. `--network none`: DNS falla y TCP `Network is unreachable`. `--network bridge`: solo `lo`. Bridge dedicada: IP `172.18.0.2`, DNS `127.0.0.11` resuelve, TCP externo/mirror expira; listener temporal en gateway `172.18.0.1` sin conexión. `--internal`: sin ruta por defecto, DNS falla, gateway del host inalcanzable. `--network host`: alcanza `127.0.0.1` del host. |
| Red controlada nueva | `build-iso.sh` real + `--network none`: solo `lo`, sin ruta por defecto, socket Unix proxy allowlist `archive.archlinux.org:443`; `pacman` instaló `archiso 92-1` desde snapshot y `pacstrap` descargó 145 paquetes del snapshot 2026-12-10 a través del relay; salida ISO generada. Proxy niega `example.com:443`, método GET y puerto 22 con 403; `curl` a `127.0.0.1` del host no aplica/no hay red. |
| Imagen fijada | `docker image inspect sha256:18ac...` resuelve la imagen local `zankouria-builder` con ID coincidente y sin `RepoDigests`; `docker image inspect archlinux@sha256:7ce4...` sigue disponible como override de digest. Tags (`:latest`, `zankouria-builder:2026-12-16-v1`) rechazados sin llamada a Docker. |
| Runtime final (8 caps) | `CapEff=CapBnd=CapPrm=00000000002400db`, `CapInh=CapAmb=0`, `NoNewPrivs=1`, `Seccomp=2`; `/dev` tmpfs sin bloque; `/staging` ro; `/out` rw; solo mounts `/staging`/`/out`; `/sys`, `/sys/fs/cgroup`, `/proc/sys` ro; red solo `lo`. |
| Capabilities 7 vs 8 (sin/con `SYS_ADMIN`) | Con 7 caps (`00000000000400db`): `mount -t tmpfs` falla (`permission denied`), `unshare -m` y `unshare --fork --pid` fallan (`Operation not permitted`), `chroot` OK, `mksquashfs`/`xorriso`/`mkfs.fat`/`bsdtar` OK en usuarios si están instalados. Con 8 caps: `mount -t tmpfs` y `unshare` OK; `mount -o loop` falla (`failed to set up loop device`, sin `/dev/loop-control`). `pacstrap`/`arch-chroot` root requieren montar API filesystems, por lo que `SYS_ADMIN` no puede eliminarse de la allowlist rootful actual. |
| User namespaces | `--userns=private` rechazado por Docker 29.10.2 (`invalid USER mode`). Seccomp por defecto bloquea `unshare -Ur` incluso como usuario no root. Con `seccomp=unconfined`, `--user 65532`, `--cap-drop=ALL`, `unshare -Ur id` y `unshare -Urnm mount tmpfs` funcionan; `unshare --map-auto` falla porque `/etc/subuid` de la imagen está vacío. No adoptado (desactivaría seccomp y requiere imagen/subuid propios). |
| E2E fixture mínimo por proxy | Perfil temporal BIOS/syslinux (`base linux mkinitcpio mkinitcpio-archiso nbd mkinitcpio-nfs-utils syslinux systemd`), imagen `sha256:18ac...`, 8 caps, `--network none` + proxy: rc=0; ISO 434.110.464 bytes, SHA-256 `244f30b8db0e04fb976078124a434033b34203bf27e2f11575e56518096c8016`; checksum OK; ownership del usuario del host; `CapEff=...2400db`; `archiso 92-1`, `base-devel 1-2`, `python 3.14.10-1`; paquetes del snapshot (p. ej. `linux-7.3.7.arch1-1`, `pacman-7.1.0.r9.g54d9411-4`); `customize_airootfs.sh` uid 0; `mkinitcpio -P` OK; `GPG key: None`, `GPG signer: None`; staging, contenedor y proxy limpios. **No es ISO de producción ni UEFI/KDE.** |
| Modo host explícito | `ZANKOURIA_ISO_NETWORK=host-experimental` aceptado solo con aviso y `--network host`; modos inválidos rechazados sin Docker; sin fallback automático (tests). |
| Relajar release | `ZANKOURIA_ISO_MODE=release|release-candidate|production-release` falla cerrado sin llamar a Docker; default `experimental`. Sin clave de producción. |

## Riesgos residuales, límites y cuantificación

| Riesgo | Estado / severidad | Mitigación actual y límite |
|---|---|---|
| Contenedor rootful con `CAP_SYS_ADMIN` en TCB | **Crítico** si el perfil/paquetes son hostiles; no cuantificable como probabilidad | Sin `--privileged`, allowlist 8 caps, seccomp, no-new-privs, /dev mínimo, mounts mínimos y red sin host; pero root + `CAP_SYS_ADMIN` sigue pudiendo escapar ante vulnerabilidad de kernel/runc/Docker. `SYS_ADMIN` es necesario para `mount`/`unshare` de pacstrap/arch-chroot; rootless userns no es viable con el seccomp/imagen actuales. No es frontera de release; futuro VM aislada o rootless real. |
| Red controlada por proxy | **Medio/bajo** (mejora sustancial frente a red host) | Contenedor `--network none`; solo socket Unix hacia proxy con allowlist `archive.archlinux.org:443`; sin 127.0.0.1/LAN del host; el contenedor root puede usar el proxy solo para ese destino (TLS/PGP se verifican en contenedor). Límite: el host ejecuta el proxy como usuario sin privilegios y el socket vive en staging; un perfil hostil puede abusar de descargas permitidas o intentar DoS del proxy. `host-experimental` conserva riesgo alto y requiere opt-in. |
| `:ro` remontable a `rw` por root con `SYS_ADMIN` | **Alto** sobre integridad de la ISO | Mitigado no montando repo original (solo copia desechable): el host no se corrompe, pero un build comprometido puede alterar su copia y producir una ISO manipulada; el host solo valida nombre/checksum de transporte, no autenticidad. No hay firma ni reproducibilidad. |
| Dependencias snapshot externo / toolchain runtime | **Medio** para reproducibilidad | Snapshot Arch 2026/12/10 fijado en URL y firmas PGP requeridas; sin mirrorlist rolling. Límite: `archive.archlinux.org` es dependencia externa, no hay bundle offline local ni imagen ISO dedicada publicada con archiso precargado; `pacman -Sy` de toolchain en runtime puede fallar si el archivo desaparece; no es bit-reproducible. |
| Imagen por defecto local sin digest de registro | **Medio** para portabilidad | Se fija por ID/digest de contenido local verificado contra `builder-image.lock.json`; no hay pull; un host sin esa imagen falla cerrado. Overrides por digest permitidos; tags prohibidos. Una imagen ISO publicada/firmada por digest sería mejor. |
| ISO sin firma / sin cadena de producción | **Bloqueante para release** | Clave pública dev explícita en ISO, `GPG key: None`, `GPG signer: None`; modos release fallan cerrado; sin clave/cadena de producción (ZK-030/ZK-007) no hay release válido. No se firma ni se presenta como release. |
| DoS de recursos (CPU/RAM/disco) | **Medio** | Sin límites de CPU/RAM/pids dentro del contenedor; no se validó en build KDE completo; no se añadieron límites que puedan romper `mksquashfs`/`xz`. Tamaño E2E fixture 414 MiB y ~2 min en este host. |
| Salida ISO manipulada por build comprometido | **Alto** mientras el perfil/paquetes no sean confiables | Validación de formato/checksum y publicación atómica mitigan corrupción accidental/symlink, no un build malicioso; requiere firma y build aislado/reproducible. |
| Fugas de secretos | **Bajo** en este flujo | `.env` no montado/sourceado; solo fingerprint; clave privada dev fuera del repo y nunca tocada; no se generan claves de producción. Residuo esperado: clave pública dev y paquetes dentro de la ISO. |
| Cobertura de pruebas | **Limitación** | Sondas reales con Docker 29.10.2 y fixture BIOS mínimo; **no** se ejecutó perfil KDE/UEFI real, `mkfs.fat`/systemd-boot productivo, QEMU ni ISO de producción. `shellcheck` no instalado. Sin Podman/rootless ni `slirp4netns`. |

No se tocaron `scripts/build-packages*`, `scripts/build-inputs.py`,
`scripts/check-effective-pacman.py`, `scripts/fetch-dependencies.sh`,
`builder-image/*`, `tools/*`, `Makefile`, `.github/workflows/ci.yml`,
`tests/ci/test_ci_suite_wiring.py`, `tests/build-contract/*`,
`tests/zk032/*`, `tests/snapshot-contract/*`, `dependencies.lock` ni
ADR/backlog.

## Cambios de endurecimiento

Rama histórica `next/iso-builder-isolation-network-toolchain` (base
`0a42c840633ffef1354ab218facbd438db5164be`, integrada en `main`):

- `scripts/build-iso.sh`: imagen por defecto fijada al ID/digest de
  `zankouria-builder` en lock; override solo por digest/ID (tags y `:latest`
  rechazados); verificación de ID local; snapshot Arch fijado
  (`ZANKOURIA_ISO_ARCH_SNAPSHOT_DATE`, default `2026/12/10`); modo de red
  default `proxy` con `--network none`, proxy Python sobre socket Unix en
  staging con allowlist `archive.archlinux.org:443`, arranque fail-closed y
  limpieza del proceso; `host-experimental` solo explícito; modos release
  fail-closed; banner de modo/snapshot/red/clave dev; variables de red,
  snapshot y modo pasadas al inner.
- `scripts/iso-build-inner.sh`: verificación de modo/snapshot/socket;
  `verify_network_isolation` (solo `lo`, sin ruta por defecto y socket
  presente en proxy); relay Python TCP local a socket Unix con entorno de
  proxy; `pacman.conf` de toolchain generado y fijado al snapshot con firmas
  requeridas; parche fail-closed de `iso/profile/pacman.conf` (`[core]`/`[extra]`
  a snapshot, sin mirrorlist rolling); rechazo de modos release; `Seccomp=2`,
  capabilities, mounts y salida como antes; impresión de snapshot/red y
  versiones.
- `docs/ISO_BUILDER_SECURITY.md`: este documento actualizado con modelo de
  amenazas, causa de red, proxy controlado, toolchain fijada, sondeos de
  capabilities/userns, riesgos residuales y límites.
- `tests/ci/test_iso_isolation.py`: contrato de imagen por digest/ID contra
  lock, rechazo de tags, modos de red explícitos, modo host experimental,
  modos release fail-closed, `--network none`/proxy por defecto, verificaciones
  de limpieza de proceso proxy y contrato estático del inner ampliado.
- `tests/ci/test_iso_network_toolchain.py`: nuevo contrato de constantes
  contra `builder-image.lock.json`, proxy Unix embebido (denegación 403 local
  sin red) y relay TCP/Unix embebido, pin de snapshot y fail-closed release.

## Verificación reproducible

```bash
bash -n scripts/build-iso.sh scripts/iso-build-inner.sh
python3 -m unittest discover -s tests/ci -p 'test_iso_isolation.py' -v
python3 -m unittest discover -s tests/ci -p 'test_iso_network_toolchain.py' -v
python3 -m unittest discover -s tests/ci -p 'test_*.py' -v
make deps
make validate
python3 -m unittest discover -s tests/static -p 'test_*.py' -v
```

El E2E fixture por proxy usado para validar este hardening fue una prueba de
aislamiento/red con un perfil temporal BIOS/syslinux y un contenedor efímero;
no fue un build de producto ni generó ISO de producción. La integración 2026-12-30
desbloquea el build (snapshot 696, PGP pinneado, builder fijado y source cache); la ISO
experimental de referencia `8890e149…` (no release, sin firma) tiene QEMU 4/4 y la
validación física Live inicial con Bluetooth FAIL/Firefox ausente corregidos en rama
integrada pendiente de rebuild. C-01 sigue NO-GO y 0.1 no está finalizada.

## Recomendación futura

Para release/producto no se debe confiar en este contenedor rootful como
frontera de seguridad ni como build reproducible. Arquitectura recomendada:

1. VM dedicada y efímera (QEMU/virtiofs con inputs `:ro` y salida controlada,
   sin red o red filtrada) o Podman rootless con user namespaces reales y sin
   `CAP_SYS_ADMIN` en el host inicial; si se usa userns en contenedor, perfil
   seccomp que permita userns, `/etc/subuid` propio y usuario no root.
2. Imagen específica de ISO publicada y fijada por digest con `archiso`,
   `squashfs-tools`, `xorriso`, `dosfstools`, `mtools`, `libisoburn`,
   toolchain y snapshot Arch completo precargados; build con `--network none`
   y bundle local verificado, sin instalar herramientas en runtime.
3. Cadena de confianza ZK-030/ZK-007 aprobada, firma de la ISO con clave de
   producción fuera del contenedor, perfil/paquetes verificados por hash y
   salida reproducible; gate release fail-closed si falta firma, snapshot o
   reproducibilidad.
4. Límites de CPU/RAM/pids y pruebas E2E reales de perfil KDE/UEFI en QEMU
   antes de considerar cualquier estado operativo.
