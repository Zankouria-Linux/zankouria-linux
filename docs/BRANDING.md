# Identidad de marca

## Principio

Zankouria Linux tiene una identidad visual original. La inspiración creativa es amplia y
abstracta: dualidad, realidad e ilusión, precisión, oscuridad elegante, Night Ink/plum,
Pearl/plata, lavanda/violeta, carmesí y blossom. No se reproduce ningún personaje,
ilustración, logo, captura, vestuario, símbolo distintivo ni recurso de Neverness to
Everness, Hotta Studio o Perfect World. No existe relación oficial con esos proyectos.

## Símbolo

El símbolo es una Z geométrica construida con dos planos y una banda diagonal carmesí. La
copia desplazada en amatista representa la dualidad; el nodo es un detalle ornamental. El
arte aprobado de los logos se conserva intacto, pero ningún color propio del logo se
traslada a la UI ni se usa como acento de identidad (amarillo y dorado no forman parte de
la identidad visual). No contiene texto ni referencias a personajes.

## Variantes

Los archivos fuente viven en el repositorio
[zankouria-branding](https://github.com/Zankouria-Linux/zankouria-branding); las rutas de la
tabla son relativas a ese repositorio.

| Archivo | Uso |
|---|---|
| `branding/symbol.svg` | Símbolo independiente |
| `branding/logo-horizontal.svg` | Cabecera, web, documentación |
| `branding/logo-vertical.svg` | Presentaciones, splash |
| `branding/logo-mono-light.svg` | Fondo oscuro, una tinta clara |
| `branding/logo-mono-dark.svg` | Fondo claro, una tinta oscura |
| `branding/logo-crimson.svg` | Acento carmesí |
| `branding/app-icon.svg` | Icono de aplicación |
| `branding/installer.svg` | Instalador |
| `branding/boot.svg` | Arranque |

Exportaciones PNG en `branding/exports/` (16 a 1024 px para símbolo e icono; wordmark a 1024,
512 y 256).

## Uso

- Área de respeto mínima: la altura de la letra Z del símbolo.
- Tamaño mínimo del símbolo: 16 px. Por debajo, usar el icono de aplicación.
- No deformar, rotar, recolorear fuera de las variantes ni añadir sombras.
- No colocar el wordmark sobre fondos con poco contraste.
- El símbolo puede usarse solo; el wordmark no se separa del símbolo en la versión principal.

## Tipografía

- Interfaz: Noto Sans / DejaVu Sans (FOSS, disponibles en Arch).
- Wordmark: DejaVu Sans Bold con tracking manual; no se distribuye la fuente modificada.
- Monoespaciada: DejaVu Sans Mono.

## Paleta

Ver [palette.md](https://github.com/Zankouria-Linux/zankouria-branding/blob/main/branding/palette.md),
[ZANKOU_DESIGN_SYSTEM.md](https://github.com/Zankouria-Linux/zankouria-branding/blob/main/docs/ZANKOU_DESIGN_SYSTEM.md)
y [VISUAL_IDENTITY.md](VISUAL_IDENTITY.md). La paleta canónica Zankou (Night Ink, obsidian/raised
plum, Pearl, Silver Mist, Lavender Mist, Amethyst, Deep Violet, Crimson, Scarlet, Blossom y
Canvas/Surface/Surface Secondary/Primary Text/Secondary Text/Border/Primary Accent) y sus tokens
semánticos son la única fuente para temas y documentación; no se introduce dorado ni amarillo
como acento.

## Licencia

Los recursos originales se distribuyen bajo CC BY-SA 4.0. Ver
[BRAND_ASSET_LICENSES.md](BRAND_ASSET_LICENSES.md). El nombre y el logotipo no están
registrados; no se afirma disponibilidad legal de la marca.
