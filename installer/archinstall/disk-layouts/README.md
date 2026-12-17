# Plantillas de disco (Archinstall 4.5)

Estas plantillas son fragmentos `disk_config` válidos para Archinstall 4.5,
separados de los presets base. **Son destructivas**: declaran `wipe: true` y
están pensadas para un disco dedicado, no para dual-boot ni para discos con
datos.

- `device` es el placeholder `/dev/CHANGE_ME`. Sustitúyelo por el dispositivo
  real solo después de verificarlo (`lsblk`, `ls -l /dev/disk/by-id/`).
- `uefi-gpt-ext4.json`: ESP FAT32 de 1 GiB en `/boot` (flag `boot`) + raíz
  ext4 de 30 GiB. Usar con el preset UEFI (`Systemd-boot`) y arranque UEFI.
- `bios-mbr-ext4.json`: raíz ext4 de 30 GiB con flag `boot`. Usar con el
  preset BIOS (`Grub`) y arranque BIOS/legacy.
- La raíz de 30 GiB es orientativa; amplíala si vas a instalar perfiles de
  desarrollo, IA o juegos. El espacio no asignado queda libre.
- Si tu disco es más pequeño que la suma de particiones, Archinstall fallará;
  no se encoge automáticamente.
- No ejecutes estas plantillas con `--silent` sin revisar el dispositivo y
  asumir la pérdida de datos. No se ejecutaron en tests ni en dispositivos
  reales; las pruebas de validador usan geometría ficticia y la validación
  destructiva con disco desechable corresponde a QEMU (Agente 11).

En la ISO live están en `/usr/share/zankouria/archinstall/disk-layouts/`.

Uso avanzado: fusiona el contenido de la plantilla (objeto `disk_config`) en
una copia local del preset, cambia `/dev/CHANGE_ME` y revisa el resumen de
Archinstall antes de confirmar. La ruta recomendada para 0.1 es seleccionar el
disco en la TUI sin usar estas plantillas.
