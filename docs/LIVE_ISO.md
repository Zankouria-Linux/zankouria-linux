# ISO live de Zankouria Linux 0.1

Guía de la experiencia live de KDE Plasma con los dos instaladores:

- **Calamares** (interfaz gráfica): entrada de menú **Install Zankouria**.
- **Archinstall 4.5** (TUI, alternativa avanzada): entrada de menú
  **Archinstall (advanced installer)** / `zankouria-archinstall`.

Ningún instalador se inicia automáticamente al arrancar o iniciar sesión:
solo se ejecutan tras abrir su launcher de forma explícita. Ambos producen la
misma instalación Base Zankouria (KDE Plasma, SDDM, NetworkManager/plasma-nm,
Bluetooth, firmware/microcódigo según hardware, `zankouria-base`,
`zankouria-cli`, `zankouria-profiles`, branding y tema). Los perfiles
especializados (Development, AI/ML, Data Engineering, Local LLM, Gaming, GPU)
no se instalan en la base; se planifican después en el sistema instalado con
`zankouria profile list/show/plan/install`.

Estado: integración preparada y validada de forma estática; la ISO
experimental y la instalación real en QEMU corresponden a la fase de
validación end-to-end. No es una ISO de producción ni declara reproducibilidad
de release.

## 1. Menú y launchers

| Entrada | Archivo | Ejecutable | Configuración |
|---|---|---|---|
| Install Zankouria | `/usr/share/applications/zankouria-install-calamares.desktop` | `/usr/local/bin/zankouria-install-calamares` | `/etc/calamares/settings.conf` instalado por `zankouria-calamares-config` |
| Archinstall (advanced installer) | `/usr/share/applications/zankouria-archinstall.desktop` | `/usr/local/bin/zankouria-archinstall` | `/usr/share/zankouria/archinstall/presets/zankouria-base-kde-{uefi,bios}.json` |

Los `.desktop` también se copian a `/etc/skel/Desktop/` para el escritorio del
usuario live. No existen unidades systemd ni entradas en
`/etc/xdg/autostart` que lancen instaladores.

- **Install Zankouria** abre Calamares (paquete `zankouria-calamares`) con la
  configuración `/etc/calamares` de `zankouria-calamares-config`. Si el
  usuario no es root, el launcher usa `sudo -n /usr/bin/calamares` (sin
  argumentos) con la regla exacta de `sudoers.d/10-zankouria-live` del
  hardening live; sin contraseña universal ni `pkexec` genérico. El launcher
  no pasa `--automated`, `--silent` ni opciones de borrado; el particionado y
  las confirmaciones son responsabilidad de la configuración Calamares.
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
- Instaladores Zankouria: `archinstall`, `zankouria-calamares` (binario
  `/usr/bin/calamares`; provee `calamares`), `zankouria-calamares-config`.
- Paquetes Zankouria Base: `zankouria-base`, `zankouria-cli`,
  `zankouria-profiles`, `zankouria-branding`, `zankouria-wallpapers`,
  `zankouria-kde-theme`.

El paquete `pacman-mirrorlist` instala `/etc/pacman.d/mirrorlist` y el hook de
archiso descomenta los `Server = https://` activos; tanto Archinstall como
Calamares validan un mirrorlist con servidor HTTPS activo antes de finalizar
el sistema instalado, junto con `SigLevel = Required` y firmas de DB/paquetes.

`kdialog` (repo oficial `extra`, 26.12.0-1, LGPL-2.0-or-later) se incluye de
forma explícita en la ISO: provee la UI gráfica de Zankouria Welcome en el
sistema destino. En la ruta Calamares, `unpackfs` copia el airootfs live (y
por tanto `kdialog`) al destino; en Archinstall se instala como dependencia
oficial de `zankouria-cli` (Agente 8), que usa `kdialog` para la ventana de
Welcome sin sentinel si no puede mostrarse.

No se incluyen `zankouria-keyring` (solo desarrollo), claves privadas,
paquetes completos de perfiles AI/ML/Data/Local LLM/Gaming ni drivers GPU
propietarios automáticos. La ISO no se presenta como imagen de release.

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
Los instaladores deben aplicar esta misma semántica en su post-instalación
(Calamares `zankouria-calamares-config`; Archinstall `custom_commands` del
preset). La configuración de seguridad live (usuarios, autologin, sudoers,
SSH, claves y `SigLevel`) es responsabilidad del hardening live.

## 5. Verificación estática

Las pruebas de composición de la ISO están en
`tests/ci/test_iso_installers_composition.py` y se ejecutan con:

```bash
make test-ci
```

Comprueban lista de paquetes, ausencia de perfiles completos y secretos,
launchers sin autostart, ruta de presets Archinstall en build y AI rootfs,
ausencia de `iso/calamares` legado, política de firmas y el saneo del
`pacman.conf` instalado. La validación real de arranque/instalación en QEMU
(BIOS/UEFI) corresponde a la fase end-to-end; no se declara instalación
validada solo por estas pruebas estáticas.
