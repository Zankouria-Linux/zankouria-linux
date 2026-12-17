# Integración Archinstall 4.5 para Zankouria Linux

Configuración nativa de **Archinstall 4.5** para instalar Zankouria Linux 0.1
sin parchear Archinstall ni usar forks. No hay operaciones destructivas en los
presets: el disco se selecciona en la TUI de Archinstall con confirmación.

- Guía de usuario: [docs/INSTALLATION.md](../../docs/INSTALLATION.md)
- Referencia técnica y auditoría: [docs/ARCHINSTALL.md](../../docs/ARCHINSTALL.md)
- Versión fijada: `archinstall` 4.5-1 (Arch `extra`, 2026-09-29, tag upstream
  `4.5`, commit `78982a6`).

## Archivos

| Ruta | Uso |
|---|---|
| `presets/zankouria-base-kde-uefi.json` | UEFI (`Systemd-boot`) + KDE Plasma + SDDM + branding + NetworkManager |
| `presets/zankouria-base-kde-bios.json` | BIOS (`Grub`) + KDE Plasma + SDDM + branding + NetworkManager |
| `presets/zankouria-minimal-uefi.json` | UEFI mínimo: base + `zankouria-base` + `zankouria-cli`, sin escritorio |
| `presets/zankouria-minimal-bios.json` | BIOS mínimo: base + `zankouria-base` + `zankouria-cli`, sin escritorio |
| `disk-layouts/uefi-gpt-ext4.json` | Plantilla destructiva UEFI GPT (ESP 1 GiB + raíz ext4 30 GiB), dispositivo `/dev/CHANGE_ME` |
| `disk-layouts/bios-mbr-ext4.json` | Plantilla destructiva BIOS MBR (raíz ext4 30 GiB con flag `boot`), dispositivo `/dev/CHANGE_ME` |
| `credentials.example.json` | Plantilla `--creds` con placeholders (sin contraseñas ni hashes reales) |
| `validate.py` | Validación estática; no ejecuta Archinstall ni toca discos |

## Uso rápido

En el live, con Archinstall 4.5 instalado:

```bash
# UEFI
archinstall --config installer/archinstall/presets/zankouria-base-kde-uefi.json

# BIOS
archinstall --config installer/archinstall/presets/zankouria-base-kde-bios.json
```

El preset no incluye disco ni credenciales: completa ambos en la TUI y confirma
el resumen. No uses `--silent` sin revisar antes disco y credenciales. Los
presets instalan una base ligera FOSS-only (sin `multilib`, sin NVIDIA
propietario, sin perfiles AI/ML/Gaming/Local LLM). Los perfiles opcionales se
seleccionan después con `zankouria profile list/show/apply` (Agente 4); el
instalador solo deja un aviso no destructivo en
`/etc/zankouria/perfiles-pendientes.txt`.

## Validación

```bash
python3 installer/archinstall/validate.py
python3 -m unittest discover -s tests/ci -p 'test_archinstall*.py' -v
```

La validación es estática: no se ha probado una instalación real en VM ni
hardware. Ver limitaciones y dependencias en `docs/ARCHINSTALL.md`.
