# Seguridad y contención del builder de ISO

Este documento describe el estado y el hardening de `scripts/build-iso.sh` y
`scripts/iso-build-inner.sh`. La base endurecida se introdujo en el ciclo
`reproducible-builds-2026-12-16` (rama `next/iso-builder-isolation-hardening`,
PR #12 fusionada); este ciclo (`operational-build-integration-2026-12-16`,
rama `next/iso-builder-hardening-reproducible-deps`) fija la imagen base por
digest, reduce la allowlist de capabilities de 12 a 8, refuerza la verificación
runtime y documenta con sondas reales qué privilegios y red siguen siendo
necesarios.

El builder de ISO sigue siendo **experimental y no-release**: no es un build
reproducible, no usa un snapshot Arch completo ni firmas de release, no firma
la ISO y no se declara como frontera de seguridad de producción. El detalle
de estado inicial, cambios, pruebas, evidencias, riesgos residuales y
recomendación está en el informe del ciclo
(`04-iso-builder-hardening.md`, fuera del repositorio).

## Estado inicial (base fusionada PR #12)

Antes del ciclo `reproducible-builds-2026-12-16`, `scripts/build-iso.sh`
ejecutaba `docker run --privileged --network host -v "$ROOT":/work ...` con
imagen mutable `archlinux:latest`, caché compartida, `.env` sourceado y `chown
-R` silenciado. PR #12 sustituyó `--privileged` por:

- `--cap-drop=ALL` + allowlist de 12 capabilities (`CHOWN, DAC_OVERRIDE,
  FSETID, FOWNER, KILL, SETGID, SETUID, SETPCAP, SYS_CHROOT, SYS_ADMIN,
  MKNOD, SETFCAP`);
- `--security-opt=no-new-privileges=true`, seccomp por defecto,
  `--cgroupns=private`, sin `--device`;
- staging privado por build (`out/iso-builds/build.XXXXXX/inputs`) montado
  `:ro` en `/staging` y salida aislada `/out`;
- validación de `CapEff`/`CapBnd`, `NoNewPrivs`, `Seccomp`, `/dev` y mounts
  `ro` en el inner; extracción de fingerprint sin `source`; sin montar el
  repo original ni `.env`; limpieza con trap y salida publicada con validación
  de formato/nombre/checksum.

Riesgos residuales que quedaban explícitos en esa base:

- `archlinux:latest` seguía siendo una referencia mutable (la imagen se
  exigía localmente, pero no había digest fijado);
- la allowlist de 12 capabilities incluía 4 no usadas por `mkarchiso`;
- `--network host` seguía siendo necesario para `pacman -Sy`/`pacstrap`;
- el contenedor seguía siendo rootful con `CAP_SYS_ADMIN` en la TCB;
- la clave pública de desarrollo se embebe en la ISO, la ISO no se firma y no
  hay reproducibilidad binaria.

## Modelo de amenazas actualizado

### Activos

- Filesystem y dispositivos del host (bloque, KVM, memoria, red).
- Worktree del repositorio: `.git`, `scripts/`, `iso/profile/`, `out/repo`,
  `out/packages`, `out/iso`, `out/logs`, `out/iso-builds`.
- Clave pública de desarrollo `out/zankouria-dev-key.gpg` y el archivo
  `out/zankouria-dev-key.env` (solo se usa la fingerprint). La clave privada
  de desarrollo vive fuera del repositorio (`$HOME/.zankouria-dev-keys`, valor
  de `ZANKOURIA_KEYRING_DIR`) y **nunca** es leída, montada ni pasada al
  contenedor por este flujo. No se generan ni usan claves de producción.
- Red del host y servicios accesibles desde `localhost`/LAN.
- Volúmenes Docker persistentes (se eliminó la caché compartida) y artefactos
  ISO publicados o futuros builds.

### Entradas y ejecución no confiable

- Perfil `iso/profile/` y plantillas `customize_airootfs.sh.in`,
  `zankouria-dev-key.service.in`, entradas de arranque y `pacman.conf`.
- Paquetes de `out/packages` y repositorio firmado de `out/repo`.
- `scripts/iso-build-inner.sh` copiado al staging y montado en
  `/staging/scripts/`.
- Imagen base fijada por digest y paquetes descargados de mirrors Arch
  rolling durante `pacman -Sy`/`pacstrap`, más `mkarchiso`/`arch-chroot`.
- `customize_airootfs.sh` se ejecuta como root dentro del chroot de
  `mkarchiso` (`useradd`, `runuser`, `mkinitcpio`, etc.). Un perfil o paquete
  comprometido puede ejecutar código arbitrario como root dentro del
  contenedor.

### Operaciones privilegiadas necesarias y capabilities

El flujo actual (`pacman -Sy`, `pacstrap`, `arch-chroot`, `mkarchiso` 92-1,
`mksquashfs`, `mkfs.fat`/mtools, `xorriso`) necesita root y 8 capabilities:

| Capability | Uso real |
|---|---|
| `CHOWN` | `pacstrap`/`mkarchiso`/`customize`: chown de archivos y home del usuario live. |
| `DAC_OVERRIDE` | Escribir en `/out` montado por el host (dueño UID/GID del host) y atravesar staging `0700`. |
| `FSETID` | Extracción de paquetes con bits setuid/setgid (p. ej. `passwd`, `su`, `sudo`, `wall`/`write`). |
| `FOWNER` | `chmod`/permisos sobre archivos creados o cedidos durante `useradd`/pacstrap. Sin esta capability se observó `useradd: warning: chmod(/home/zankouria): Operation not permitted`. |
| `SETGID` | `useradd`/`runuser` y cambios de grupo del usuario live. |
| `SETUID` | `useradd`/`runuser` (procesos no root en `customize_airootfs.sh`). |
| `SYS_CHROOT` | `arch-chroot`/`mkarchiso` para entrar al chroot del airootfs. |
| `SYS_ADMIN` | `mount`/`umount`/`unshare --fork --pid` de `pacstrap`/`arch-chroot` (`proc`, `sysfs`, `devtmpfs`, `devpts`, `tmpfs`, bind de `/run`). |

Se eliminaron de la allowlist anterior `KILL`, `SETPCAP`, `MKNOD` y
`SETFCAP`: el perfil fixture mínimo (BIOS/syslinux, `base linux mkinitcpio
mkinitcpio-archiso nbd mkinitcpio-nfs-utils syslinux systemd`) completó
`pacstrap`, `customize_airootfs.sh` (`useradd`/`runuser`/`mkinitcpio -P`) y
`mkarchiso` completo sin ellas; las pruebas aisladas muestran que `mknod` y
`setcap` fallan (`EPERM`) sin `MKNOD`/`SETFCAP`, pero `mkarchiso` 92-1 no los
invoca y los paquetes del fixture no requirieron file capabilities. Si un
perfil futuro invoca `mknod` o `setcap` dentro del contenedor, el build fallará
cerrado y habrá que revisar el perfil, no ampliar la allowlist sin análisis.

No hay alternativa rootless en este host (`podman` ausente; Docker 29.10.2
rechaza `--userns=private`). El contenedor sigue ejecutándose como root UID 0
para `pacstrap`/`arch-chroot`; el host solo recibe la ISO y su `.sha256` con
`chown` explícito a `HOST_UID:HOST_GID` (sin `chown -R`). No se puede ejecutar
`mkarchiso` como usuario no privilegiado sin mounts/chroot/namespaces.

### Dispositivos, mounts, namespaces y red

- **Sin `--privileged` ni `--device`.** `/dev` debe ser `tmpfs` (verificado en
  runtime) y solo puede contener dispositivos de carácter básicos
  (`null`, `zero`, `full`, `random`, `urandom`, `tty`, `console`, `ptmx`,
  `pts/ptmx`) y symlinks permitidos; se rechazan dispositivos de bloque y
  cualquier otro carácter/symlink. No hay `/dev/kvm`, `/dev/mem`, `/dev/port`,
  `/dev/dri`, `/dev/sda` ni `/dev/loop-control`.
- **Solo dos bind mounts:** `/staging:ro` (copia privada de inputs por build)
  y `/out:rw` (staging de salida). No se montan `$ROOT`, `.git`, `out/logs`,
  `out/iso`, `out/zankouria-dev-key.env` ni `out/zankouria-dev-key.gpg`
  original (solo su copia en staging). El inner verifica que `/staging` y
  `/out` sean puntos de montaje dedicados, que no haya mounts anidados bajo
  ellos, que los inputs de staging estén `ro`, y que `/sys`,
  `/sys/fs/cgroup` y `/proc/sys` estén `ro`.
- **`:ro` no es frontera de escritura en rootful con `CAP_SYS_ADMIN`:** se
  verificó que el contenedor puede ejecutar `mount -o remount,rw /staging` y
  alterar la copia desechable. Por eso el repo original nunca se monta y la
  salida del contenedor se trata como no confiable (regular, nombre permitido,
  checksum de transporte coincidente, publicación atómica temporal + `mv
  -fT`). El escudo es no montar el repo original, no la opción `:ro`.
- **Namespaces:** `--cgroupns=private`, sin `--userns=private` (no soportado);
  `CAP_SYS_ADMIN` permite mounts/unshare dentro del contenedor, no una
  frontera fuerte frente a código hostil.
- **Red:** se retiene `--network host` porque `iso-build-inner.sh` requiere
  `pacman -Sy --needed archiso base-devel python` y `pacstrap` descarga
  paquetes de mirrors Arch rolling. Sondas en este host: `--network none`
  falla en DNS (`Could not resolve host`); una red bridge dedicada crea
  interfaz y resuelve DNS pero el TCP a los mirrors expira (`Connection timed
  out`), por lo que no sirve para el flujo online; con `--network host` el
  contenedor alcanza `127.0.0.1` del host (verificado con un listener
  temporal), lo que expone servicios locales/LAN. No hay `NET_ADMIN` en el
  contenedor, pero el namespace de red del host sigue compartido.
- **`/dev` y superficies del kernel:** se valida `CapEff=CapBnd=CapPrm` exacto
  (`00000000002400db`), `CapInh=CapAmb=0`, `NoNewPrivs=1`, `Seccomp=2`,
  `/dev` `tmpfs` con allowlist y `/sys`, `/sys/fs/cgroup`, `/proc/sys` en
  solo lectura.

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
  None`, `GPG signer: None` en el log). La ausencia de una cadena de firma de
  producción mantiene el flujo en estado explícito **experimental/no-release**;
  no existe un modo release que pueda presentar una ISO firmada con clave dev
  como release. Cualquier gate de release futuro debe fallar cerrado mientras
  falte la cadena ZK-030/ZK-007 y la firma/reproducibilidad externa.

### Imagen, dependencias y reproducibilidad

- Imagen base por defecto fijada por digest inmutable:
  `archlinux@sha256:7ce4d7b3fadf988721f261c0905557907eaa30f6edc3ada279b0515cdfe567bc`
  (ID local `sha256:18430017fe50857a2d2e07ebcd206a371bf3d4e3a381dff8cfd68d4b776432cf`,
  tag `20261206.0.635019`; coincide con la base del lock de
  `builder-image/`). Se comprueba que exista localmente (`docker image
  inspect`); no hay pull implícito. `ZANKOURIA_ISO_IMAGE` permite override
  explícito solo con digest `@sha256:<64hex>` o tag versionado; `:latest` y
  referencias sin tag/digest se rechazan.
- Se verificó que la imagen versionada local `zankouria-builder:2026-12-16-v1`
  (ID `sha256:18ac9b4b...`, receta de Agente 3, sin modificar) puede usarse
  como override explícito para instalar `archiso 92-1`, `base-devel 1-2` y
  `python 3.14.10-1` desde su `pacman.conf` fijado al snapshot 2026-12-10.
  No se usa por defecto: no contiene `mkarchiso` preinstalado, pertenece al
  alcance de paquetes de Agente 3 y el `pacman.conf` del perfil ISO sigue
  usando mirrors rolling. No se ejecutó una ISO completa con esa imagen.
- El inner imprime las versiones instaladas de `archiso`, `base-devel` y
  `python` en el log, pero **no hay reproducibilidad binaria**: `pacman -Sy`
  y `pacstrap` resuelven paquetes Arch rolling en cada build y el perfil fija
  solo `profiledef.sh`, no un snapshot completo. El resultado es experimental
  y no release.

### Salida, usuario y limpieza

- Directorios `out/` y `out/{iso,logs,iso-builds}` deben ser directorios
  regulares no symlink; el log no puede ser symlink ni no-regular; staging y
  `OUT_STAGE` se crean con modo `0700`.
- La salida del contenedor se valida en host: solo `*.iso` regulares (no
  symlink) con nombre `[A-Za-z0-9][A-Za-z0-9._-]*.iso`, `.sha256` regular,
  checksum `[0-9a-f]{64}` coincidente con el archivo, copia temporal y
  `mv -fT` atómico; el checksum final se genera en host con nombre base. El
  inner genera temporal + `mv -fT` de ISO/checksum y `chown` explícito solo de
  ambos archivos.
- El builder usa `--name` y trap `EXIT INT TERM HUP`: `docker rm -f`, kill del
  cliente en background, `wait`, borrado de temporal de publicación y `rm -rf`
  del staging. `docker run` corre en background + `wait` para que las señales
  disparen la limpieza (verificado con SIGTERM real: rc=143, sin contenedor,
  staging ni ISO parcial).
- `docker_args` no usa `--privileged`, `--device`, `--userns=private` ni
  caché compartida; usa `--cap-drop=ALL`, allowlist de 8 capabilities,
  `no-new-privileges`, seccomp por defecto, `cgroupns=private`, `--network
  host` y mounts `/staging:ro` + `/out`.

## Sondas reales del ciclo (Docker 29.10.2)

Entorno: Docker Engine/Cliente 29.10.2, runc 1.6.0, containerd 2.4.3,
driver btrfs, cgroup v2 systemd, kernel 7.3.8-1-cachyos, `podman` ausente,
usuario en grupo `docker`. Evidencias en
`agent-04-evidence/` del ciclo `operational-build-integration-2026-12-16`.

| Sonda | Resultado real |
|---|---|
| Imagen fijada por digest | `docker image inspect archlinux@sha256:7ce4...` → ID `sha256:18430017...`, `RepoDigests` coincide, tag local `archlinux:latest` apunta al mismo ID. |
| Runtime final 8 caps (stub real) | `CapEff=CapBnd=CapPrm=00000000002400db`, `CapInh=CapAmb=0`, `NoNewPrivs=1`, `Seccomp=2`; `id=0`; `/dev` tmpfs sin dispositivos de bloque; `/staging` `ro`; `/out` `rw`; solo mounts `/staging`/`/out`; `/sys`, `/sys/fs/cgroup`, `/proc/sys` `ro`. |
| Allowlist 8 vs 12 | `pacstrap` + `arch-chroot customize` + `mkinitcpio -P` OK sin `KILL`, `SETPCAP`, `MKNOD`, `SETFCAP` (log de probe de 8 caps); con 6 caps (sin `FOWNER`/`FSETID`) aparece `useradd: warning: chmod(/home/zankouria): Operation not permitted`; `mknod`/`setcap` fallan `EPERM` sin `MKNOD`/`SETFCAP`, y `mkarchiso` 92-1 no los necesita. |
| Red | `--network none`: `pacman -Sy` falla DNS; bridge dedicada: DNS resuelve pero TCP a mirrors expira; `--network host`: alcanza `127.0.0.1` del host (listener temporal). `--network host` se mantiene y el riesgo queda documentado. |
| Escritura fuera de staging | Path del repo host no existe dentro del contenedor (`HOST_REPO_PATH_ABSENT_OK`); `/staging` inicialmente `ro`; remontaje rw permitido con `SYS_ADMIN` altera solo la copia de staging y el `profiledef.sh` original del host queda intacto; `.env` ausente en staging/contenedor; sin fuga de `ZANKOURIA_KEYRING_DIR` ni `ZANKOURIA_DEV_KEY=` en log. |
| Salida no confiable | Stub real que produce ISO symlink, checksum inválido o salida ausente: host falla cerrado, no publica ISO, limpia staging y contenedor. |
| Interrupción real | SIGTERM al grupo con `build-iso.sh` final y contenedor real: rc=143, sin contenedor, sin staging y sin ISO en `out/iso`; log escrito. |
| E2E fixture mínimo | `build-iso.sh` + `iso-build-inner.sh` reales con perfil temporal BIOS/syslinux (`base linux mkinitcpio mkinitcpio-archiso nbd mkinitcpio-nfs-utils syslinux systemd`), imagen digest y 8 caps: rc=0; ISO 434.110.464 bytes, SHA-256 `3e18f44788de486715c4ee1eb34d04c70acb1dff6e2c763876804e82e404f407`; checksum OK; ownership host `carlos:carlos`; staging/contenedor limpios; `customize_airootfs.sh` uid 0, `runuser` uid 1000, `mkinitcpio` OK. **No es ISO de producción ni UEFI/KDE.** |
| Imagen builder versionada | Sondeo de instalación con `zankouria-builder:2026-12-16-v1` y red host: `pacman -Sy archiso base-devel python` OK desde snapshot fijado (`archiso 92-1`, `base-devel 1-2`, `python 3.14.10-1`); imagen sin modificar. |

## Riesgos residuales, límites y cuantificación

| Riesgo | Estado / severidad | Mitigación actual y límite |
|---|---|---|
| Contenedor rootful con `CAP_SYS_ADMIN` en TCB | **Crítico** si el perfil/paquetes son hostiles; no cuantificable como probabilidad | Sin `--privileged`, allowlist 8 caps, seccomp, no-new-privs, /dev mínimo y mounts mínimos reducen superficie, pero root + `CAP_SYS_ADMIN` puede escapar ante vulnerabilidad de kernel/runc/Docker. No es frontera de release; futuro VM aislada o rootless real. |
| Red host compartida (`--network host`) | **Alto**: acceso a `localhost`/LAN del host; sin `--network none` viable hoy | Requerida por `pacman -Sy`/`pacstrap` en este host; bridge dedicada sin ruta TCP; mitigar a futuro con imagen offline/precargada y snapshot fijado + red filtrada/VM. |
| `:ro` remontable a `rw` por root con `SYS_ADMIN` | **Alto** sobre integridad de la ISO | Mitigado no montando repo original (solo copia desechable): el host no se corrompe, pero un build comprometido puede alterar su copia y producir una ISO manipulada; host solo valida nombre/checksum de transporte, no autenticidad. No hay firma ni reproducibilidad. |
| Dependencias Arch rolling e imagen builder | **Medio/alto** para reproducibilidad | Imagen base fijada por digest y versión de herramientas registrada; `pacman -Sy`/`pacstrap` y mirrors del perfil siguen móviles; no hay snapshot completo ni build bit-reproducible. `zankouria-builder` opcional no usado por defecto. |
| ISO sin firma / clave dev embebida | **Bloqueante para release** | Clave pública dev explícita en ISO, `GPG key: None`/`GPG signer: None` en log; sin clave de producción no hay release válido; no se firma ni se presenta como release. Gate release formal pendiente (ZK-030/ZK-007). |
| DoS de recursos (CPU/RAM/disco) | **Medio** | Sin límites de CPU/RAM/pids dentro del contenedor; no se validó en build KDE completo; no se añadieron límites que puedan romper `mksquashfs`/`xz`. |
| Salida ISO manipulada por build comprometido | **Alto** mientras el perfil/paquetes no sean confiables | Validación de formato/checksum y publicación atómica mitigan corrupción accidental/simlink, no un build malicioso; requiere firma y build aislado/reproducible. |
| Fugas de secretos | **Bajo** en este flujo | `.env` no montado/sourceado; solo fingerprint; clave privada dev fuera del repo y nunca tocada; no se generan claves de producción. Riesgo residual: la clave pública dev y los paquetes van dentro de la ISO (esperado, no secreto). |
| Cobertura de pruebas | **Limitación** | Sondas reales con Docker 29.10.2 y fixture BIOS mínimo; **no** se ejecutó perfil KDE/UEFI real, `mkfs.fat`/systemd-boot productivo, QEMU ni ISO de producción. `shellcheck` no instalado. No hay Podman rootless/userns-remap en este host. |

No se tocaron `scripts/build-packages*`, `scripts/build-inputs.py`,
`scripts/check-effective-pacman.py`, `scripts/fetch-dependencies.sh`,
`builder-image/*`, `tools/*`, `Makefile`, `.github/workflows/ci.yml`,
`tests/ci/test_ci_suite_wiring.py`, `tests/build-contract/*`,
`tests/zk032/*`, `tests/snapshot-contract/*`, `dependencies.lock` ni
ADR/backlog.

## Cambios de este ciclo

Archivos modificados en la rama
`next/iso-builder-hardening-reproducible-deps` (base
`3e3957f4fe624ec95731ab54807b70aa9ea7f81f`):

- `scripts/build-iso.sh`: imagen base fijada por digest con validación de
  override no mutable (`:latest` prohibido), rechazo fail-closed de imagen
  local ausente sin pull, allowlist reducida a 8 capabilities, validación de
  directorios de salida/log no symlink, staging `0700`, trap `HUP`, limpieza
  de temporal de publicación, salida explícita de versión/clave dev/no
  release, y documentación de red host necesaria.
- `scripts/iso-build-inner.sh`: verificación exacta de
  `CapEff`/`CapBnd`/`CapPrm`, `CapInh`/`CapAmb` cero, `/dev` `tmpfs`,
  allowlist de dispositivos, `/sys`/`/sys/fs/cgroup`/`/proc/sys` `ro`,
  `/staging` y `/out` mountpoints dedicados sin mounts anidados, rechazo de
  inputs symlink, allowlist de 8 caps, copia de salida con temporal + `mv
  -fT` y checksum con nombre base, impresión de versiones de herramientas.
- `docs/ISO_BUILDER_SECURITY.md`: este documento actualizado.
- `tests/ci/test_iso_isolation.py`: allowlist esperada de 8 caps, verificación
  de máscara de bits contra el inner, imagen digest fijada y rechazo de
  `:latest`/sin fijar, override versionado aceptado, clave dev vacía
  rechazada, log symlink rechazado y contrato estático ampliado.

## Verificación reproducible del ciclo

```bash
bash -n scripts/build-iso.sh scripts/iso-build-inner.sh
python3 -m unittest discover -s tests/ci -p 'test_iso_isolation.py' -v
python3 -m unittest discover -s tests/ci -p 'test_*.py' -v
make deps
make validate
python3 -m unittest discover -s tests/static -p 'test_*.py' -v
```

Resultados del ciclo: `bash -n` OK; `tests/ci` 31 tests OK (12 de aislamiento
`test_iso_isolation.py` + 12 de wiring + 7 de `test_builder_image.py`);
`make validate` OK; `make test-contracts` OK; `tests/static` OK (3 skipped por
`ZANKOURIA_ISO` no definido). Evidencias y `SHA256SUMS` en
`agent-04-evidence/` del ciclo; el informe `04-iso-builder-hardening.md`
detalla el commit local, los logs y las limitaciones de las sondas.

No se ejecutó `make build-iso` sobre el perfil KDE de producción ni se
generó/publicó una ISO de producción; las pruebas E2E usaron un perfil fixture
temporal mínimo (BIOS) y contenedores efímeros.

## Recomendación futura

Para release/producto no se debe confiar en este contenedor rootful como
frontera de seguridad ni como build reproducible. Arquitectura recomendada:

1. VM dedicada y efímera (QEMU/virtiofs con inputs `:ro` y salida controlada,
   sin red o red filtrada) o, si se mantiene contenedor, Podman rootless con
   user namespaces reales y sin `CAP_SYS_ADMIN` en el host inicial.
2. Imagen builder inmutable/fijada por digest y snapshot Arch completo con
   `archiso`, paquetes del perfil y dependencias precargados, ejecutable con
   `--network none`; cadena de confianza ZK-030/ZK-007 aprobada.
3. Perfil y paquetes de entrada verificados por hash, salida reproducible y
   firmada fuera del contenedor con clave de producción aprobada, con
   publicación solo tras verificación host; gate release fail-closed si falta
   firma, snapshot o reproducibilidad.
4. Límites de CPU/RAM/pids y pruebas de perfil KDE/UEFI reales en QEMU antes
   de considerar cualquier estado operativo.
