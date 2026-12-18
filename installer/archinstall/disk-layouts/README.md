# Plantillas de disco (Archinstall 4.5)

Estas plantillas son fragmentos `disk_config` válidos para Archinstall 4.5,
separados de los presets base. **Son destructivas**: declaran `wipe: true` y
están pensadas para un disco dedicado, no para dual-boot ni para discos con
datos.

- `device` es el placeholder `/dev/CHANGE_ME`. Sustitúyelo por el dispositivo
  real solo después de verificarlo (`lsblk`, `ls -l /dev/disk/by-id/`).
- `uefi-gpt-ext4.json`: ESP FAT32 de 1 GiB en `/boot` con flags
  `["esp", "boot"]` + raíz ext4 de 30 GiB. Usar con el preset UEFI
  (`Systemd-boot`) y arranque UEFI. El flag `esp` es obligatorio para
  Archinstall 4.5 (`PartitionModification.is_efi()` exige
  `PartitionFlag.ESP`; `"boot"` por sí solo es `PartitionFlag.BOOT` y provoca
  `Could not detect EFI system partition` al instalar systemd-boot).
- `bios-mbr-ext4.json`: raíz ext4 de 30 GiB con flag `boot` (sin `esp`). Usar
  con el preset BIOS (`Grub`) y arranque BIOS/legacy.
- La raíz de 30 GiB es orientativa; amplíala si vas a instalar perfiles de
  desarrollo, IA o juegos. El espacio no asignado queda libre.
- Si tu disco es más pequeño que la suma de particiones, Archinstall fallará;
  no se encoge automáticamente.
- No ejecutes estas plantillas con `--silent` sin revisar el dispositivo y
  asumir la pérdida de datos. El validador y los tests usan geometría ficticia
  y nunca tocan discos reales. Agente 11 probó en QEMU UEFI el fixture
  equivalente con `flags: ["esp", "boot"]` (instalación completada hasta
  systemd-boot/SDDM/KDE); la plantilla corregida debe revalidarse en QEMU UEFI
  al reconstruir la ISO.

En la ISO live están en `/usr/share/zankouria/archinstall/disk-layouts/`.

Uso avanzado: fusiona el contenido de la plantilla (objeto `disk_config`) en
una copia local del preset, cambia `/dev/CHANGE_ME` y revisa el resumen de
Archinstall antes de confirmar. La ruta recomendada para 0.1 es seleccionar el
disco en la TUI sin usar estas plantillas.
