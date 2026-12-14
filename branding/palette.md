# Paleta de Zankouria Linux

Tokens de marca y tokens semánticos. Los valores son propuestas originales del proyecto;
no son muestras oficiales de ningún videojuego.

## Marca

| Token | Hex | Uso |
|---|---|---|
| Obsidian | `#14121A` | Fondo principal |
| Midnight | `#1E1927` | Superficies |
| Graphite | `#302B38` | Superficies elevadas |
| Crimson | `#A8324C` | Acento primario (rellenos) |
| Ruby | `#C64B65` | Acento de resalte |
| Amethyst | `#856A9F` | Acento secundario |
| Silver | `#D5D7E0` | Texto principal |
| Ivory | `#F0EDF2` | Fondos claros |
| Gold | `#B49A68` | Detalle decorativo |
| Rose | `#B77D95` | Detalle secundario |

## Tokens semánticos (tema oscuro)

| Token | Valor | Uso |
|---|---|---|
| `bg.main` | `#14121A` | Fondo de ventana |
| `bg.secondary` | `#1E1927` | Vistas y paneles |
| `surface` | `#1E1927` | Superficie estándar |
| `surface.elevated` | `#302B38` | Botones, tooltips |
| `text.primary` | `#D5D7E0` | Texto principal |
| `text.secondary` | `#B9A6CF` | Texto secundario (lavanda accesible) |
| `text.disabled` | `#6E667C` | Texto deshabilitado |
| `accent.primary` | `#A8324C` | Selección y foco (relleno) |
| `accent.text` | `#B77D95` | Enlaces y acentos de texto |
| `accent.secondary` | `#856A9F` | Foco y detalles |
| `selection.bg` | `#A8324C` | Fondo de selección |
| `selection.text` | `#FFFFFF` | Texto sobre selección |
| `border` | `#3A3444` | Bordes decorativos |
| `success` | `#5BD6A2` | Estado correcto |
| `warning` | `#F2C14E` | Aviso |
| `error` | `#F26D6D` | Error |
| `gold.detail` | `#B49A68` | Detalle ornamental |

## Tokens semánticos (tema claro)

| Token | Valor | Uso |
|---|---|---|
| `bg.main` | `#F0EDF2` | Fondo |
| `bg.secondary` | `#E3DEE8` | Superficies |
| `text.primary` | `#14121A` | Texto |
| `text.secondary` | `#5A5266` | Texto secundario |
| `accent.primary` | `#A8324C` | Selección |
| `accent.text` | `#8E2A42` | Enlaces |
| `border` | `#CFC8D8` | Bordes |

## Contraste (WCAG 2.2)

| Combinación | Ratio | Uso |
|---|---|---|
| Silver / Obsidian | 12.93:1 | Texto principal |
| Silver / Midnight | 11.95:1 | Texto en superficies |
| Lavender / Obsidian | 8.33:1 | Texto secundario |
| Gold / Obsidian | 6.86:1 | Detalle legible |
| Rose / Obsidian | 5.64:1 | Enlaces |
| White / Crimson | 6.51:1 | Texto sobre selección |
| Ruby / Obsidian | 4.06:1 | Solo texto grande o UI |
| Crimson / Obsidian | 2.85:1 | Solo relleno decorativo |
| Amethyst / Obsidian | 4.03:1 | Foco (con forma, no solo color) |
| Graphite / Ivory | 11.84:1 | Texto en claro |
| Crimson / Ivory | 5.61:1 | Acento en claro |

Reglas:

- Ningún estado se comunica solo por color: siempre texto o icono.
- Crimson no se usa como color de texto sobre fondo oscuro.
- El foco usa anillo Amethyst y un cambio de forma/contraste.
- El texto deshabilitado no se usa para información necesaria.
