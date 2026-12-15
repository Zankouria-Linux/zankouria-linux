# Tema KDE Plasma

## Base técnica

Plasma 6 en Arch Linux. El tema no forkëa Breeze: reutiliza el estilo Plasma `default`
(Breeze), las decoraciones Breeze, los iconos `breeze-dark` y el splash de Breeze. Zankouria
aporta esquema de color, tema global, wallpaper y branding de login.

## Componentes

| Componente | Ruta instalada | Paquete |
|---|---|---|
| Esquema oscuro | `/usr/share/color-schemes/ZankouriaDark.colors` | `zankouria-kde-theme` |
| Esquema claro | `/usr/share/color-schemes/ZankouriaLight.colors` | `zankouria-kde-theme` |
| Tema global | `/usr/share/plasma/look-and-feel/org.zankouria.desktop/` | `zankouria-kde-theme` |
| Plasma Style | `/usr/share/plasma/desktoptheme/Zankouria/` (Breeze por enlaces) | `zankouria-kde-theme` |
| Wallpapers | `/usr/share/wallpapers/Zankouria/` | `zankouria-wallpapers` |
| Logos e iconos | `/usr/share/zankouria/branding/`, hicolor | `zankouria-branding` |
| Tema SDDM | `/usr/share/sddm/themes/zankouria/` | `zankouria-branding` |

## Tema global

El paquete incluye `org.zankouria.desktop`, pero el arranque por defecto no lo aplica:
`plasma-apply-lookandfeel` revierte a Breeze en esta versión. El tema global queda
disponible para selección manual. El arranque aplica esquema, Plasma Style y wallpaper.

`contents/defaults` define:

- `ColorScheme=ZankouriaDark`.
- `PlasmaStyle=Zankouria` (Breeze reutilizado por enlaces, sin fork).
- `Icons=breeze-dark`.
- `Wallpaper=Zankouria`.
- Decoración Breeze y cursor Breeze.

El tema claro está disponible como `ZankouriaLight`; no es el valor por defecto.

## Aplicación en el live

El primer inicio aplica el tema con `/etc/xdg/autostart/zankouria-theme.desktop`,
que ejecuta `zankouria-theme-apply` en la sesión del usuario. El script aplica:

```bash
plasma-apply-colorscheme ZankouriaDark
plasma-apply-colorscheme ZankouriaDark
plasma-apply-desktoptheme Zankouria
plasma-apply-wallpaperimage /usr/share/wallpapers/Zankouria/contents/images/1920x1080.png
```

`/etc/skel/.config/kdeglobals` incluye la paleta oscura completa, no solo el nombre del
esquema. Así las aplicaciones Qt arrancan oscuras aunque el autostart falle. `plasmarc` fija
el Plasma Style `Zankouria`. El marcador `~/.config/zankouria-theme.applied`
evita reaplicar en cada inicio.

## SDDM

El tema `zankouria` reutiliza los QML de Breeze mediante enlaces simbólicos y define en
`theme.conf` el fondo, el logo, el color y el reloj. No se copia código de Breeze.

## Instalación y reversión

```bash
sudo pacman -S zankouria-kde-theme zankouria-wallpapers zankouria-branding
plasma-apply-colorscheme ZankouriaDark
plasma-apply-desktoptheme Zankouria
```

Para volver a Breeze:

```bash
plasma-apply-lookandfeel -a org.kde.breezedark.desktop
```

## Estado de pruebas

| Prueba | Estado |
|---|---|
| Instalación de paquetes | Passed |
| Renderizado en Plasma 6 | Passed |
| Esquema oscuro en apps Qt | Passed |
| Wallpaper | Passed |
| Sesión live en ISO corregida | Passed en QEMU y validación física T480s (KDE Plasma con tema Zankouria); captura QEMU versionada |
| SDDM | Not Tested |
| HiDPI y multimonitor | Not Tested |

Capturas en `docs/screenshots/`: escritorio, Dolphin, Konsole, Ajustes y notificación.
La captura de la ISO en QEMU está en `docs/assets/screenshots/zk040-qemu-kde-desktop.png`
(SHA-256 `5784ea14437692f0d92ef4cd600ded14eb10aa386ce762c61ab83ea21e1870f7`). La evidencia
física aplica solo al ThinkPad T480s probado; SDDM y HiDPI siguen sin validar.
