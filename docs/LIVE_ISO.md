# ISO live experimental de Zankouria Linux (0.1-alpha)

Guía de la experiencia live de KDE Plasma con los dos instaladores, ambos
integrados como rutas experimentales y ninguno declarado como único:

- **Calamares 3.4.3** (interfaz gráfica, ruta alternativa): entrada de menú
  **Install Zankouria**.
- **Archinstall 4.5** (TUI, ruta de referencia y avanzada): entrada de menú
  **Archinstall (advanced installer)** / `zankouria-archinstall`.

Ningún instalador se inicia automáticamente al arrancar o iniciar sesión:
solo se ejecutan tras abrir su launcher de forma explícita. Ambos están
orientados a producir la misma instalación Base Zankouria (KDE Plasma, SDDM,
NetworkManager/plasma-nm, Bluetooth, Firefox como navegador predeterminado con
asociaciones HTTP/HTTPS/text/html, firmware/microcódigo según hardware,
`zankouria-base`, `zankouria-cli`, `zankouria-profiles`, branding y tema). La
evidencia QEMU experimental 4/4 (BIOS/UEFI con ambos instaladores:
instalación, primer arranque, SDDM/KDE, Welcome y CLI) sobre una ISO experimental no
pública corresponde a la ISO de referencia `8890e14938c0807777c22fceb3feccd46e4072fa9aba457d5d16bf98fad23c05`;
la matriz documenta diferencias justificadas sin declarar paridad total. La validación
física Live inicial reportó Bluetooth FAIL y Firefox ausente; la rama integrada habilita
`bluetooth.service`, añade el diagnóstico `zankouria-diagnose-bluetooth` y Firefox con
asociaciones HTTP/HTTPS/text/html, pendiente de reconstruir y revalidar la ISO. Los perfiles
especializados (Development, AI/ML, Data Engineering, Local LLM, Gaming, GPU)
no se instalan en la base; se consultan y planifican después en el sistema
instalado con `zankouria profile list/show/check/plan/install/installed` (alias
temporal `zankouria profile apply <id>`). `zankouria welcome` muestra la
bienvenida de primer inicio.

Estado: integración completa y validada estáticamente, con evidencia QEMU experimental
4/4 sobre la ISO experimental de referencia `8890e149…` (no pública, no release). La ISO
histórica conservada en `out/iso/zankouria-linux-0.1.0-x86_64.iso` (SHA-256
`0c1f2724…`) es experimental y sirve como rollback histórico. La validación física Live
inicial reportó Bluetooth FAIL y Firefox ausente, corregidos en la rama integrada
pendiente de rebuild/revalidación. No es una ISO de producción, no se firma como release
ni declara reproducibilidad; 0.1 no está finalizada y el release 0.1 es NO-GO por C-01.
La política de seguridad live está en [LIVE_SECURITY.md](LIVE_SECURITY.md).

## 1. Menú y launchers

| Entrada | Archivo | Ejecutable | Configuración |
|---|---|---|---|
| Install Zankouria | `/usr/share/applications/zankouria-install-calamares.desktop` | `/usr/local/bin/zankouria-install-calamares` | `/etc/calamares/settings.conf` instalado por `zankouria-calamares-config` |
| Archinstall (advanced installer) | `/usr/share/applications/zankouria-archinstall.desktop` | `/usr/local/bin/zankouria-archinstall` | `/usr/share/zankouria/archinstall/presets/zankouria-base-kde-{uefi,bios}.json` |

Los `.desktop` también se copian a `/etc/skel/Desktop/` para el escritorio del
usuario live. No existen unidades systemd ni entradas en
`/etc/xdg/autostart` que lancen instaladores.

- **Install Zankouria** abre Calamares (paquete `zankouria-calamares`
  3.4.3-1, binario `/usr/bin/calamares`; `provides=('calamares')`) con la
  configuración `/etc/calamares` de `zankouria-calamares-config` y el branding
  de `zankouria-branding`. Si el usuario no es root, el launcher usa
  `sudo -n /usr/bin/calamares` (sin argumentos) con la regla exacta de
  `sudoers.d/10-zankouria-live` del hardening live; sin contraseña universal ni
  `pkexec` genérico. El launcher no pasa `--automated`, `--silent` ni opciones
  de borrado; el particionado y las confirmaciones son responsabilidad de la
  configuración Calamares.
- **Archinstall** es la alternativa avanzada en modo texto. El launcher
  detecta UEFI (`/sys/firmware/efi`) o BIOS y ejecuta
  `archinstall --config /usr/share/zankouria/archinstall/presets/zankouria-base-kde-<uefi|bios>.json`
  en una terminal (`konsole`). Si no es root usa
  `sudo -n /usr/bin/archinstall --config <preset>` con la regla exacta de
  `sudoers.d/10-zankouria-live` (sin argumentos extra). No usa `--silent` ni
  credenciales prefijadas; el disco y los usuarios se eligen en la TUI de
  Archinstall y se confirman en el resumen.

## 2. Recursos Archinstall en la ISO

`scripts/build-iso.sh` copia `installer/archinstall/` al staging de build y
`scripts/iso-build-inner.sh` lo instala en la ISO en una ruta estable:

```text
/usr/share/zankouria/archinstall/
├── README.md
├── validate.py
├── credentials.example.json
├── presets/zankouria-base-kde-uefi.json
├── presets/zankouria-base-kde-bios.json
├── presets/zankouria-minimal-uefi.json
├── presets/zankouria-minimal-bios.json
├── disk-layouts/README.md
├── disk-layouts/uefi-gpt-ext4.json
└── disk-layouts/bios-mbr-ext4.json
```

La copia es un espejo exacto con rechazo fail-closed de symlinks; el contenido
de los presets es propiedad del repositorio y no se edita en la ISO. El
preset base KDE no contiene `disk_config` ni credenciales, y no instala
perfiles especializados.

## 3. Paquetes incluidos en la ISO live

- Base Arch/KDE/herramientas: `base`, `linux`, `mkinitcpio*`, `systemd`,
  `pacman`, `pacman-mirrorlist`, `sudo`, editores, `python`, `python-yaml`, `uv`,
  `networkmanager`, `wpa_supplicant`, `pipewire*`, `plasma-*`, `sddm`,
  `konsole`, `kdialog`, `dolphin`, `kate`, `breeze*`, fuentes, `mesa`,
  herramientas de disco (`dosfstools`, `e2fsprogs`, `btrfs-progs`, `gptfdisk`,
  `parted`),
  `grub`, `syslinux`, `efibootmgr`, `squashfs-tools`, `rsync` (unpackfs de Calamares).
- Hardware/firmware/microcódigo utilitario live: `linux-firmware`,
  `intel-ucode`, `amd-ucode`, `bluez`, `bluez-utils`, `bluedevil`,
  `plasma-nm`, `pciutils`, `usbutils`, `polkit-kde-agent`.
- Navegador predeterminado: `firefox` (`extra`, `161.0.1-1`, `MPL-2.0`, FOSS;
  dependencia de Base) con `firefox.desktop` en el menú KDE y asociaciones
  `[Default Applications]` en `/etc/xdg/mimeapps.list` y
  `/etc/skel/.config/mimeapps.list` para `text/html`, `application/xhtml+xml`,
  `x-scheme-handler/http` y `x-scheme-handler/https`, más
  `BrowserApplication=firefox.desktop` en `/etc/xdg/kdeglobals`. La ruta
  Calamares hereda estos archivos por `unpackfs` y `finalize-target.sh` verifica
  `firefox`, `firefox.desktop` y las asociaciones; Archinstall incluye
  `firefox` en los cuatro presets y su post-install escribe/verifica las mismas
  asociaciones en el destino (incluidos homes existentes).
- Instaladores Zankouria: `archinstall`, `zankouria-calamares` (3.4.3-1;
  binario `/usr/bin/calamares`; provee `calamares`),
  `zankouria-calamares-config`.
- Paquetes Zankouria Base: `zankouria-base`, `zankouria-cli`,
  `zankouria-profiles`, `zankouria-branding`, `zankouria-wallpapers`,
  `zankouria-kde-theme`. `zankouria-cli` declara `python`, `python-yaml`,
  `zankouria-profiles` y `kdialog` como dependencias e instala el autostart de
  Welcome y `/etc/xdg/plasma-welcomerc`.

El paquete `pacman-mirrorlist` instala `/etc/pacman.d/mirrorlist` con los
`Server = https://` oficiales activos (fastly, geo y el resto de mirrors);
tanto Archinstall como Calamares validan un mirrorlist con servidor HTTPS
activo antes de finalizar el sistema instalado, junto con `SigLevel = Required`
y firmas de DB/paquetes. Los presets Archinstall no reinyectan
`custom_servers` y el post-install deduplica `Server` idénticos como defensa.

`kdialog` (repo oficial `extra`, 26.12.0-1, LGPL-2.0-or-later) se incluye de
forma explícita en la ISO: provee la UI gráfica de Zankouria Welcome en el
sistema destino. En la ruta Calamares, `unpackfs` copia el airootfs live (y
por tanto `kdialog`, `zankouria-cli` y `/etc/xdg/plasma-welcomerc`) al
destino; en Archinstall se instala como dependencia oficial de
`zankouria-cli`, que usa `kdialog` para la ventana de Welcome y solo escribe el
sentinel `~/.local/state/zankouria/welcome-seen` tras cerrar la ventana real.
El paquete también instala `/etc/xdg/plasma-welcomerc` para suprimir Plasma
Welcome Center sin modificar `plasma-welcome`.

`linux-firmware` es un meta paquete: resuelve los splits por fabricante
(`linux-firmware-intel`, `-atheros`, `-broadcom`, `-realtek`, `-mediatek`,
etc.) que aportan el firmware Bluetooth (`intel/ibt-*`, `rtl_bt/*`,
`brcm/*.hcd`, `ar3k/*`, MediaTek). No se listan splits sueltos en
`packages.x86_64`; el meta garantiza el set por defecto.

No se incluyen `zankouria-keyring` (solo desarrollo), claves privadas,
paquetes completos de perfiles AI/ML/Data/Local LLM/Gaming ni drivers GPU
propietarios automáticos. La ISO no se presenta como imagen de release.

### Bluetooth en live

La ISO incluye `bluez`, `bluez-utils`, `bluedevil` y el firmware del meta
`linux-firmware`. `customize_airootfs.sh` habilita `bluetooth.service` (sin
enmascararlo ni deshabilitarlo): KDE Plasma usa `bluedevil` sobre el bus de
sistema `org.bluez` y el alias `dbus-org.bluez.service`, sin root y sin abrir
SSH, consola ni red. El servicio conserva
`ConditionPathIsDirectory=/sys/class/bluetooth`; en QEMU sin adaptador puede
quedar `inactive` aunque esté `enabled`, mientras que en hardware real el
módulo `btusb` y el firmware se cargan al aparecer el adaptador. El sistema
instalado habilita `bluetooth.service` mediante Archinstall/Calamares.

Diagnóstico de solo lectura (sin root, sin modificar estado; redacta MAC y
`Name`/`Alias`): `/usr/local/bin/zankouria-diagnose-bluetooth` (mismo script
versionado en `scripts/diagnose-bluetooth.sh`). Recoge paquetes, servicio y
D-Bus, módulos/sysfs, rfkill, `lspci`/`lsusb`, `bluetoothctl`, firmware y logs;
no inicia servicios, no desbloquea rfkill ni empareja dispositivos.

## 4. Repositorio Zankouria en live y en el sistema instalado

El live instala los paquetes Zankouria desde el repositorio local firmado de
la ISO:

```ini
[zankouria]
Server = file:///opt/zankouria/repo/$arch
SigLevel = Required DatabaseOptional
```

Esa ruta solo existe en el medio live. El sistema instalado **no debe quedar
apuntando** a `file:///opt/zankouria/repo/$arch`: no existe todavía un
repositorio Zankouria de producción con URL y clave definidas (ZK-030/ZK-031),
y no se inventan URLs ni se debilita `SigLevel`. La ISO live provee:

```bash
/usr/local/bin/zankouria-sanitize-installed-pacman <raiz-instalada>
```

El helper elimina de forma idempotente la sección `[zankouria]` cuando su
`Server` es el `file:///opt/zankouria/...` del live, conserva `[options]`,
`[core]` y `[extra]` sin tocar su política de firmas, falla cerrado si
encuentra un `[zankouria]` remoto o inesperado, y escribe
`/etc/zankouria/repo-status.txt` en el destino explicando que los paquetes
Zankouria instalados permanecen pero no hay repo de producción configurado.
Los instaladores aplican esta misma semántica en su post-instalación
(Calamares `zankouria-calamares-config`; Archinstall `custom_commands` del
preset). La configuración de seguridad live (usuarios, autologin, sudoers,
SSH, claves y `SigLevel`) está documentada en [LIVE_SECURITY.md](LIVE_SECURITY.md).
La selección inicial de perfiles queda en `/etc/zankouria/profile-selection.json`
con `status: "empty"` y `source: "calamares"` o `"archinstall"`; el registro de
estado de la CLI vive en `/var/lib/zankouria/profiles/state.json`. El build de
la ISO es experimental/no-release (`make build-iso`, `scripts/build-iso.sh`).

## 5. Verificación estática

Las pruebas de composición de la ISO están en
`tests/ci/test_iso_installers_composition.py` y se ejecutan con:

```bash
make test-ci
```

Comprueban lista de paquetes (incluido `firefox` y asociaciones de navegador
predeterminado HTTP/HTTPS/text/html), ausencia de perfiles completos y secretos,
launchers sin autostart, ruta de presets Archinstall en build y AI rootfs,
ausencia de la ruta Calamares legada, política de firmas y el saneo del
`pacman.conf` instalado. La validación real de arranque/instalación en QEMU
(BIOS/UEFI) corresponde a la fase end-to-end sobre la ISO de referencia `8890e149…`;
la validación física Live inicial reportó Bluetooth FAIL y Firefox ausente, corregidos
en la rama integrada pendiente de rebuild/revalidación. No se declara instalación
validada solo por estas pruebas estáticas.
