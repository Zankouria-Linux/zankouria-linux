# Sistema de identidad visual

## Dirección

Sistema Visual Zankou: Night Ink y plum como base, Pearl y Silver Mist para texto,
lavanda/violeta como acentos de interacción y Crimson/Scarlet/Blossom para selección,
estado activo y avisos. El resultado debe leerse como una estación de trabajo técnica,
no como una ilustración decorativa.

Amarillo y dorado no forman parte de la identidad: no se usan como color principal,
secundario, acento, estado ni detalle en temas, UI, wallpapers, documentación o
Calamares. Los logos aprobados se conservan intactos; el arte propio de un logo no se
traslada a la UI ni autoriza a introducir dorado/amarillo como acento.

## Fuente de verdad y tokens

La fuente de verdad de la paleta instalada es `branding/palette.md` del repositorio
[zankouria-branding](https://github.com/Zankouria-Linux/zankouria-branding); la guía
amplia de roles, accesibilidad y ejemplos es
[ZANKOU_DESIGN_SYSTEM.md](https://github.com/Zankouria-Linux/zankouria-branding/blob/main/docs/ZANKOU_DESIGN_SYSTEM.md).
Los tokens semánticos se aplican a KDE, web y documentación:

- `bg.main`, `bg.secondary`, `surface`, `surface.elevated`.
- `text.primary`, `text.secondary`, `text.disabled`.
- `accent.primary`, `accent.secondary`, `accent.active`, `accent.visited`.
- `state.error`, `state.warning`, `state.success`, `state.active.fill`.
- `selection.bg`, `selection.bg.alt`, `selection.text`, `selection.text.muted`.
- `focus`, `hover`, `border`, `border.subtle`, `border.control`.

### Paleta canónica Dark (Night Ink)

| Token | Hex | Uso |
|---|---|---|
| Night Ink | `#14131B` | Fondo principal (`bg.main`) |
| Obsidian Plum | `#201D29` | Superficies oscuras (`surface`/`bg.secondary`) |
| Raised Plum | `#2C2638` | Superficies elevadas (`surface.elevated`) |
| Pearl | `#ECEAF2` | Texto principal (`text.primary`) |
| Silver Mist | `#B9B5C6` | Texto secundario (`text.secondary`) |
| Lavender Mist | `#B6A6D0` | Acento lavanda, foco, enlaces visitados (`accent.secondary`/`focus`) |
| Amethyst | `#75608F` | Acento violeta, detalles y bordes de componente |
| Deep Violet | `#493651` | Elementos profundos, selección alterna, `border.subtle` |
| Crimson | `#A92D4B` | Acento primario, selección y relleno de acciones |
| Scarlet | `#C44260` | Estados activos/pressed y hover (`state.active.fill`) |
| Blossom | `#DCA8C2` | Texto activo, enlaces, hover y avisos (`accent.active`/`state.warning`) |

### Paleta canónica Light (Canvas)

| Token | Hex | Uso |
|---|---|---|
| Light Canvas | `#F4F1F7` | Fondo principal (`bg.main`) |
| Surface | `#FFFFFF` | Vistas y superficies base (`surface`) |
| Surface Secondary | `#ECE7F1` | Superficies secundarias (`bg.secondary`) |
| Primary Text | `#211D29` | Texto principal (`text.primary`) |
| Secondary Text | `#62596E` | Texto secundario (`text.secondary`) |
| Border | `#D7D0E1` | Bordes y separadores decorativos (no única señal de control) |
| Primary Accent | `#A92D4B` | Selección, enlaces, foco y acciones primarias (`accent.primary`) |

Estados derivados: `state.error` `#F293A8` (Dark) / `#94213D` (Light),
`state.warning` `#DCA8C2` (Dark) / `#7D2A50` (Light, sin amarillo/dorado),
`state.success` `#86D6B8` (Dark) / `#1E6152` (Light), `border.control` `#62596E`
(Light). No existe `gold.detail` ni ningún token dorado/amarillo.

## Reglas de composición

1. Fondos oscuros con texto Pearl o Silver Mist; Crimson y Amethyst no se usan como
   texto sobre fondos oscuros (Crimson/Night Ink = 2.78:1: solo relleno con texto blanco).
2. La selección usa Crimson `#A92D4B` con texto blanco `#FFFFFF` (6.64:1).
3. El foco usa anillo Lavender Mist `#B6A6D0` en Dark o Crimson `#A92D4B` en Light y
   cambio de forma/contraste; nunca solo color.
4. Los estados siempre llevan texto o icono además del color; el aviso usa rosa/plum,
   nunca amarillo/dorado.
5. Evitar transparencias y desenfoques en superficies de trabajo.
6. El wallpaper deja libre el centro-izquierda para iconos y widgets.
7. Los logos aprobados se conservan intactos y no se redibujan; su arte no se copia a
   temas, QML, wallpapers, Konsole, SDDM ni Calamares.

## Accesibilidad

Objetivo WCAG 2.2 AA. Contrastes verificados en `branding/palette.md` del repositorio
[zankouria-branding](https://github.com/Zankouria-Linux/zankouria-branding):

- Texto principal Dark: Pearl/Night Ink 15.47:1; Pearl/Obsidian Plum 13.88:1.
- Texto secundario Dark: Silver Mist/Night Ink 9.21:1; Silver Mist/Raised Plum 7.28:1.
- Acento/foco Dark: Lavender Mist/Night Ink 8.21:1; Blossom/Night Ink 9.15:1.
- Texto sobre selección: White/Crimson 6.64:1; Pearl/Crimson 5.57:1.
- Texto principal Light: Primary Text/Light Canvas 14.75:1; Secondary Text/Light Canvas 5.92:1.
- Enlaces/acento Light: Primary Accent/Light Canvas 5.93:1; Deep Violet/Surface Secondary 8.95:1.
- Crimson/Night Ink 2.78:1: prohibido como texto; solo relleno decorativo/primario.

Pendiente: revisión con usuarios y simuladores de daltonismo en la fase de pruebas visuales.

## Tipografía y espaciado

- Escala base 4 px; radios 6-12 px; bordes de 1 px.
- Títulos en DejaVu Sans Bold; cuerpo en Noto Sans/DejaVu Sans.
- No se usan fuentes de pago ni se redistribuyen fuentes modificadas.

## Aplicación

| Superficie | Implementación |
|---|---|
| Escritorio | Tema global `org.zankouria.desktop`, esquemas `ZankouriaDark` y `ZankouriaLight` |
| Instalador | `/usr/share/calamares/branding/zankouria/` (paquete `zankouria-branding`); configuración `/etc/calamares` (paquete `zankouria-calamares-config`) |
| Login | Tema SDDM `zankouria` sobre componentes Breeze |
| Arranque | Etiquetas de arranque de Zankouria en syslinux y systemd-boot |
| Bienvenida | `zankouria welcome` con `kdialog`; `plasma-welcomerc` suprime Plasma Welcome Center |
| Documentación | Repositorio [zankouria-branding](https://github.com/Zankouria-Linux/zankouria-branding) |

## Validación pendiente

Las capturas y la comprobación de renderizado se registran en
[KDE_THEME.md](KDE_THEME.md). No se declara un tema "verificado" hasta probarlo en una sesión
Plasma real.
