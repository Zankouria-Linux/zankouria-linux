# Seguridad del sistema live y primer arranque (M-05)

Este documento describe el hardening aplicado a `iso/profile/airootfs/` y a los
scripts de clave de desarrollo de `zankouria-linux`, y los límites que siguen
abiertos. La ISO sigue siendo **experimental y no-release**: la clave dev es
material de desarrollo y no sustituye la cadena de producción (ZK-030/ZK-007).
El estado de instaladores y paquetes live está en [LIVE_ISO.md](LIVE_ISO.md);
la identidad visual (sin amarillo/dorado en UI ni Calamares) en
[VISUAL_IDENTITY.md](VISUAL_IDENTITY.md).

## Estado anterior (main `0fe7f4f`)

- `customize_airootfs.sh.in` creaba el usuario `zankouria` en `wheel` y le
  borraba la contraseña (`passwd -d`), es decir, usuario live sin contraseña y
  con grupo `wheel`.
- `etc/systemd/system/serial-getty@ttyS0.service.d/autologin.conf` daba shell
  root por consola serie (`agetty --autologin root`); además el perfil releng
  de archiso aporta `getty@tty1.service.d/autologin.conf` con autologin root.
- El perfil releng aporta `/etc/passwd` y `/etc/shadow` con root y contraseña
  vacía, `multi-user.target.wants/sshd.service` y
  `etc/ssh/sshd_config.d/10-archiso.conf` con `PasswordAuthentication yes` y
  `PermitRootLogin yes`.
- `zankouria-dev-key.service.in` se habilitaba en boot y ejecutaba
  `pacman-key --init`/`--populate`/`--add`/`--lsign-key` en cada arranque. Al
  ser `pacman-key --init` una generación de clave local en primer boot, no se
  dejaba keyring persistido en la ISO y se repetía la inicialización en cada
  arranque.
- `etc/pacman.conf` live tenía `LocalFileSigLevel = Optional` (firmas locales
  opcionales) y `[zankouria] SigLevel = Required DatabaseOptional` pese a que
  la base del repo local se firma con `repo-add --sign`.
- `etc/sddm.conf.d/10-zankouria.conf` ya hacía autologin gráfico de
  `zankouria` en Plasma, pero el usuario live no era limitado.
- `customize_airootfs.sh.in` habilitaba `serial-getty@ttyS0.service` y
  `zankouria-dev-key.service`.

## Decisiones de hardening

### Usuario live, contraseñas y autologin

- Usuario live único `zankouria` (UID por defecto), shell `/bin/bash`, grupos
  suplementarios `video,render,audio,storage`; **sin `wheel`** (se elimina con
  `gpasswd -d` si existiera). Home `0700` propiedad de `zankouria`. `bluez`
  de Arch no crea grupo `bluetooth`; el acceso local a `/dev/rfkill` se cubre
  con la ACL `uaccess` del asiento activo (SDDM) y no se añaden grupos extra.
- `root` y `zankouria` tienen la contraseña **bloqueada** (`usermod -p '!'`).
  No hay contraseña universal, vacía ni por defecto. `root` conserva shell
  `/usr/bin/bash` pero no puede autenticarse.
- Autologin **solo gráfico**: SDDM (`/etc/sddm.conf.d/10-zankouria.conf`) con
  `User=zankouria`, `Session=plasma`, `Relogin=false`, y `default.target =
  graphical.target`. El autologin de SDDM (`sddm-autologin`) no requiere la
  contraseña del usuario; la sesión KDE queda limitada a los privilegios del
  usuario live.
- Se elimina el drop-in `serial-getty@ttyS0.service.d/autologin.conf`, se
  quita `systemctl enable serial-getty@ttyS0.service` y se enmascaran
  `serial-getty@ttyS0.service` y `getty@tty1.service`. En
  `customize_airootfs.sh` se borra el `getty@tty1.service.d/autologin.conf`
  heredado de releng y los scripts de login automático de root
  (`/root/.automated_script.sh`, `/root/.zlogin`). No queda autologin root por
  serie, tty1 ni general.
- Sin login de consola: si el generador de systemd u otra unidad intenta un
  getty, las contraseñas bloqueadas impiden autenticar; en tty1/serial además
  está enmascarado.

### Elevación controlada para instaladores (sudoers)

`/etc/sudoers.d/10-zankouria-live` (root:root, `0440`) es la única regla
`NOPASSWD` del live:

```sudoers
Defaults:zankouria env_keep += "DISPLAY WAYLAND_DISPLAY XAUTHORITY XDG_RUNTIME_DIR QT_QPA_PLATFORM"
zankouria ALL=(root) NOPASSWD: /usr/bin/calamares "", \
    /usr/bin/archinstall --config /usr/share/zankouria/archinstall/presets/zankouria-base-kde-uefi.json, \
    /usr/bin/archinstall --config /usr/share/zankouria/archinstall/presets/zankouria-base-kde-bios.json
```

- No hay `NOPASSWD: ALL`, `%wheel`, shell, `pacman`, `bash`, `python`, `env`
  ni `SETENV`; `env_keep` solo conserva variables gráficas de sesión (no
  `LD_PRELOAD`/`PYTHONPATH`).
- Solo los dos binarios instaladores con argumentos exactos (Calamares sin
  argumentos; Archinstall con uno de los dos presets versionados de la ISO)
  pueden elevarse como root desde la sesión local. No hay SSH ni acceso
  remoto.
- **Riesgo aceptado y limitado:** un instalador ejecutado como root puede por
  diseño particionar/instalar el sistema. La superficie se limita al binario y
  argumentos exactos; no se concede root general ni se expone por red.
- Los launchers `/usr/local/bin/zankouria-install-calamares` y
  `/usr/local/bin/zankouria-archinstall` invocan exactamente
  `sudo -n /usr/bin/calamares` (sin `pkexec env`, incompatible con contraseña
  bloqueada y sin regla polkit) y
  `sudo -n /usr/bin/archinstall --config /usr/share/zankouria/archinstall/presets/...`
  sin argumentos extra.
- `visudo -c` se ejecuta en el chroot de build y aborta si la política no es
  válida.

### SSH

- `sshd` no se habilita ni se ofrece. En el chroot de build se elimina el
  symlink `multi-user.target.wants/sshd.service` heredado de releng, se
  ejecuta `systemctl disable sshd.service` y se enmascara `sshd.service` y
  `sshd.socket` (`/etc/systemd/system/... -> /dev/null`).
- `iso/profile/airootfs/etc/ssh/sshd_config.d/10-archiso.conf` sustituye al de
  releng y fija `PasswordAuthentication no`,
  `KbdInteractiveAuthentication no`, `PermitRootLogin no`,
  `PermitEmptyPasswords no`. Si `openssh` no está instalado (no está en
  `packages.x86_64` actual), los archivos quedan inertes; si se añadiera
  `openssh`, el servicio sigue enmascarado y sin autenticación por contraseña.

### Servicios live y primer arranque

- Servicios habilitados explícitamente: **`NetworkManager.service`,
  `bluetooth.service` y `sddm.service`**; `set-default graphical.target`.
  Bluetooth es funcionalidad de producto del live (`bluez`, `bluez-utils`,
  `bluedevil` y firmware de `linux-firmware`): `customize_airootfs.sh` habilita
  `bluetooth.service` y no lo deshabilita ni lo enmascara, de modo que
  `bluedevil` usa D-Bus `org.bluez` (alias `dbus-org.bluez.service`) sin root.
  El servicio conserva `ConditionPathIsDirectory=/sys/class/bluetooth`; sin
  adaptador o módulo (por ejemplo en QEMU) puede quedar `inactive` aunque esté
  `enabled`, comportamiento normal y no fallo de instalación. El sistema
  instalado lo habilita mediante Archinstall/Calamares y `zankouria-base`.
- Se eliminan del live los symlinks/servicios heredados de releng que no
  aplican: `sshd.service`, `iwd.service`, `systemd-networkd.service`,
  `systemd-networkd.socket`, `systemd-networkd-wait-online.service`,
  `ModemManager.service`, `cloud-init.target.wants/`, `pacman-init.service` y
  `etc-pacman.d-gnupg.mount`. `NetworkManager` queda como único gestor de red;
  `systemd-resolved` y `systemd-timesyncd` estándar de releng se conservan.
- No hay servicios de desarrollo, generadores de claves ni importadores de
  claves en boot.
- Diagnóstico Bluetooth de solo lectura: `/usr/local/bin/zankouria-diagnose-bluetooth`
  (mismo contenido que `scripts/diagnose-bluetooth.sh`). No usa root, no
  modifica servicios/rfkill/módulos/red y redacta MAC y `Name`/`Alias` del
  adaptador.

### Claves dev, keyring y pacman live

- **Sin clave privada dev en la ISO/live:** `repositories/scripts/make-dev-key.sh`
  genera/usa la clave solo en `$HOME/.zankouria-dev-keys` (fuera del
  repositorio, `0700`), rechaza un `ZANKOURIA_KEYRING_DIR` dentro del repo o
  symlink, y exporta únicamente clave pública (`out/zankouria-dev-key.asc`,
  `.gpg`) y un `.env` `0600`; comprueba que la exportación no contenga
  `PRIVATE KEY`. El script no exporta claves privadas.
- Se elimina `zankouria-dev-key.service.in` y no se habilita ningún servicio
  que ejecute `pacman-key --init`/`--lsign-key` en arranque.
- El keyring live se construye **en el chroot de build** dentro de
  `customize_airootfs.sh`:
  1. `rm -rf /etc/pacman.d/gnupg` e `install -d -m 0700`;
  2. `pacman-key --gpgdir /etc/pacman.d/gnupg --init`,
     `--populate archlinux`, `--add /usr/share/zankouria/keys/zankouria-dev.gpg`
     y `--lsign-key <fingerprint renderizada>` (fail-closed si falla o la
     clave no queda listada);
  3. se mata `gpg-agent` y se borra todo material privado:
     `private-keys-v1.d/`, `S.*`, `secring.gpg`, `openpgp-revocs.d/`,
     `pubring.*~`, `tofu.db`; se verifica que no queden restos privados y que
     la clave dev siga listada.
- Resultado: `/etc/pacman.d/gnupg` contiene `pubring.gpg` + `trustdb.gpg`
  (claves oficiales Arch y clave pública dev con confianza plena), sin ninguna
  clave privada. No hay generación de claves en primer boot ni montaje tmpfs
  de releng que borre el keyring.
- Prueba aislada real (namespace de usuario, sin tocar el host): un keyring
  construido así y sin `private-keys-v1.d` sincroniza una base firmada con
  `pacman -Sy`, rechaza la firma manipulada de la base y rechaza paquetes sin
  `.sig` cuando se exige `DatabaseRequired`/`PackageRequired`.
- `iso/profile/airootfs/etc/pacman.conf` (solo live):
  - `[options]`: `SigLevel = Required DatabaseOptional` (estándar Arch para
    las bases oficiales sin `.sig`), `LocalFileSigLevel = Required`,
    `RemoteFileSigLevel = Required`;
  - `[zankouria]`: `Server = file:///opt/zankouria/repo/$arch`,
    `SigLevel = Required DatabaseRequired` (la base generada por
    `repo-add --sign` está firmada; cada paquete requiere su `.sig`).
  - Sin `TrustAll`, `Never`, `Optional` suelto ni `Optional TrustAll`.
- **Configuración destino:** este `pacman.conf` es solo del live. El
  post-install de Archinstall (`apply-system-config.py`) y
  `zankouria-calamares-config` (`finalize-target.sh`) sanean el
  `/etc/pacman.conf` destino eliminando `[zankouria] file:///...`, la clave
  dev y el keyring live; el sistema instalado no debe heredar esta
  configuración ni `zankouria-keyring`.
- **`iso/profile/pacman.conf` (build):** es del build y no se toca como
  configuración live; solo lo usa `mkarchiso`/`pacstrap` contra el `buildrepo`
  sin firmas (`SigLevel = Optional`), nunca se instala como
  `/etc/pacman.conf` live. Su endurecimiento (o firma de paquetes en build)
  queda como trabajo de build coordinado.
- **Dependencia de build:** `scripts/build-repository.sh` firma la base con
  `repo-add --sign`, pero los paquetes de `out/packages` salen sin `.sig`. Con
  el live fail-closed, instalar paquetes `zankouria-*` desde `[zankouria]`
  requiere que `out/repo/x86_64` incluya `*.pkg.tar.zst.sig` por paquete
  (firma en host con la clave dev fuera del contenedor). El inner de build ya
  copia `*.sig`; si faltan, pacman fallará cerrado (no se debilita `SigLevel`).

### Permisos y archivos

`customize_airootfs.sh` fuerza en el chroot: `/etc/shadow` `0400` root:root,
`/root` `0700`, `/etc/sudoers` `0440`, `/etc/sudoers.d` `0750` y regla
`0440`, `/etc/pacman.d/gnupg` `0700`, clave pública dev `0644`, home live
`0700`, `/etc/ssh/sshd_config.d/10-archiso.conf` `0644`; borra
`/opt/zankouria/buildrepo` del live. `profiledef.sh` mantiene los permisos de
`/etc/shadow`, `/root` y `customize_airootfs.sh`.

## Primer arranque live esperado

1. Arranque BIOS/UEFI con `default.target=graphical.target`.
2. SDDM inicia sesión gráfica como `zankouria` en Plasma (sin contraseña,
   autologin local limitado); no hay login root, shell serial ni SSH.
3. El usuario live no puede usar `sudo -i`, `su`, `pacman` ni comandos de
   desarrollo; solo lanzar manualmente `Install Zankouria` (Calamares) o
   `Archinstall (instalador avanzado)` mediante las reglas exactas anteriores.
4. No hay claves privadas dev ni servicio generador en el sistema live.

## Automatización QEMU

- No habrá prompt `root@zankouria` por serial ni SSH; los scripts que asumían
  autologin root serial (`scripts/test-iso.py` actual) deben adaptarse. La
  consola serie solo muestra logs de arranque (getty enmascarado).
- El acceso live es la sesión gráfica KDE autologueada (consola VNC/display
  con inyección de teclado). Desde la sesión, los instaladores se abren con
  sus launchers; no se añade usuario/contraseña de prueba ni contraseña
  universal. Las pruebas de instalación y primer arranque se realizan en las
  VMs desechables de validación QEMU sin debilitar el perfil de producción.
- Si un launcher necesita otra ruta/argumentos exactos, debe reflejarse en
  `interface-handoff.md` y en la regla sudoers antes de cerrar el ciclo.

## Limitaciones y riesgos residuales

- La validación base de este documento es estática + prueba aislada de
  keyring/firmas pacman en namespace de usuario; la evidencia QEMU experimental
  4/4 del ciclo previo (BIOS/UEFI, Archinstall/Calamares, ISO no pública)
  comprobó SDDM autologin con usuario bloqueado, KDE, ambos launchers y Welcome
  en VM desechable. La ISO experimental de referencia `8890e149…` tiene QEMU 4/4 PASS
  (BIOS/UEFI, Archinstall/Calamares); la validación física Live inicial reportó Bluetooth
  FAIL y Firefox ausente, corregidos en la rama integrada (servicio habilitado y
  diagnóstico de solo lectura) pendientes de rebuild/revalidación; sin release ni
  validación funcional completa en hardware físico (0.1 NO-GO por C-01 y 0.1 no está
  finalizada).
- El keyring live confía en la clave pública dev (material de desarrollo, no
  ancla de producción); no hay repo firmado de producción ni cadena ZK-030.
- Los paquetes de `out/repo` necesitan `.sig` (ver dependencia de build);
  hasta entonces la instalación de paquetes `zankouria-*` desde el repo live
  falla cerrado por diseño, no por debilidad de firmas.
- `iso/profile/pacman.conf` de build sigue con `SigLevel = Optional` para el
  `buildrepo` sin firmas; es solo build y no se copia al live. Endurecerlo o
  firmar el repo de build requiere coordinación de build.
- El usuario live bloqueado depende de que SDDM `sddm-autologin` use
  `pam_permit` para autenticar sin contraseña (comportamiento estándar del
  paquete SDDM); si una versión futura de SDDM/PAM lo cambiara, habría que
  revisar el mecanismo sin introducir contraseñas universales.
- La regla sudoers concede ejecución root de los instaladores (riesgo
  inherente al instalador). Cualquier cambio de ruta/argumentos en los
  launchers live romperá la coincidencia exacta (fallo cerrado) hasta
  actualizar la regla.
- Sin `shellcheck` en el entorno; `bash -n` y tests estáticos cubren sintaxis y
  contrato.
