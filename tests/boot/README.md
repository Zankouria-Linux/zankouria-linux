# Pruebas de arranque

`make build-iso` genera la ISO; `scripts/test-iso.sh` la arranca en QEMU.

Comprobaciones previstas y estado:

| Prueba | Método | Estado |
|---|---|---|
| Arranque UEFI | OVMF + ISO | Not Tested |
| Arranque BIOS | SeaBIOS + ISO | Not Tested |
| Live environment | systemd graphical.target en serial | Not Tested |
| KDE | `systemctl is-active sddm` vía serial | Not Tested |
| `zankouria doctor` | ejecución en live | Not Tested |
| pacman y repo Zankouria | `pacman -Si zankouria-base` | Not Tested |
| Instalación | archinstall en disco virtual | Not Tested |
| Primer arranque instalado | QEMU | Not Tested |

QEMU valida arranque e instalación; no certifica GPU, firmware ni rendimiento.
