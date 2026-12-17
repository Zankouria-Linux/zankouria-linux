# Sistema de identidad visual

## Dirección

Obsidiana y plata como base, carmesí como acento funcional, amatista como detalle y oro
restringido a ornamentos. El resultado debe leerse como una estación de trabajo técnica, no
como una ilustración decorativa.

## Tokens

La fuente de verdad es `branding/palette.md` del repositorio
[zankouria-branding](https://github.com/Zankouria-Linux/zankouria-branding). Los tokens semánticos se aplican a KDE, web y
documentación:

- `bg.main`, `bg.secondary`, `surface`, `surface.elevated`.
- `text.primary`, `text.secondary`, `text.disabled`.
- `accent.primary`, `accent.text`, `accent.secondary`.
- `selection.bg`, `selection.text`.
- `success`, `warning`, `error`.
- `border`, `gold.detail`.

## Reglas de composición

1. Fondos oscuros con texto plata; el carmesí no se usa como texto sobre obsidiana.
2. La selección usa carmesí con texto blanco (6.51:1).
3. El foco usa anillo amatista y cambio de forma; nunca solo color.
4. Los estados siempre llevan texto o icono además del color.
5. Evitar transparencias y desenfoques en superficies de trabajo.
6. El wallpaper deja libre el centro-izquierda para iconos y widgets.

## Accesibilidad

Objetivo WCAG 2.2 AA. Contrastes verificados en `branding/palette.md` del repositorio
[zankouria-branding](https://github.com/Zankouria-Linux/zankouria-branding):

- Texto principal: 12.93:1.
- Texto secundario: 8.33:1.
- Enlaces: 5.64:1.
- Texto sobre selección: 6.51:1.
- Acento carmesí: solo relleno decorativo (2.85:1).

Pendiente: revisión con usuarios y simuladores de daltonismo en la fase de pruebas visuales.

## Tipografía y espaciado

- Escala base 4 px; radios 6-12 px; bordes de 1 px.
- Títulos en DejaVu Sans Bold; cuerpo en Noto Sans/DejaVu Sans.
- No se usan fuentes de pago ni se redistribuyen fuentes modificadas.

## Aplicación

| Superficie | Implementación |
|---|---|
| Escritorio | Tema global `org.zankouria.desktop`, esquema `ZankouriaDark` |
| Instalador | `/usr/share/calamares/branding/zankouria/` (paquete `zankouria-branding`, config en `/etc/calamares`) |
| Login | Tema SDDM `zankouria` sobre componentes Breeze |
| Arranque | Etiquetas de arranque de Zankouria en syslinux y systemd-boot |
| Documentación | Repositorio [zankouria-branding](https://github.com/Zankouria-Linux/zankouria-branding) |

## Validación pendiente

Las capturas y la comprobación de renderizado se registran en
[KDE_THEME.md](KDE_THEME.md). No se declara un tema "verificado" hasta probarlo en una sesión
Plasma real.
