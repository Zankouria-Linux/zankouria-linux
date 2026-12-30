# Auditoría de calidad y accesibilidad

Fecha: 2026-12-14. Actualizado: 2026-12-17 (paleta canónica Zankou). Rama de origen:
`feature/zankouria-rebrand`.
Fuentes: grafo de código del proyecto, inspección de archivos, pruebas unitarias y
verificación de contraste WCAG; paleta y ratios en
`zankouria-branding/branding/palette.md` y
`zankouria-branding/docs/ZANKOU_DESIGN_SYSTEM.md`.

## Alcance

- Copywriting y tono de la documentación.
- Accesibilidad de la paleta y del tema oscuro.
- Diseño del logotipo, wallpapers y tema Plasma.
- Código de la CLI, scripts de build y empaquetado.
- Cobertura de pruebas.

## Hallazgos corregidos

| # | Área | Hallazgo | Corrección |
|---|---|---|---|
| 1 | Accesibilidad | El foco usaba Crimson sobre Night Ink (2.78:1), por debajo de 3:1 para UI | Foco a Lavender Mist `#B6A6D0` (8.21:1 sobre Night Ink, 6.49:1 sobre Raised Plum) en el esquema oscuro |
| 2 | UI | La geometría del wallpaper ocupaba la zona de iconos del escritorio | Paneles desplazados a la mitad derecha; izquierda despejada |
| 3 | Código | `gpu_devices` deduplicaba por vendor/device y perdía GPU idénticas | Se conserva una entrada por tarjeta (`card0`, `card1`) |
| 4 | Código | `parse_pacman_conf` trataba `[options]` como repositorio | Se ignora la sección de opciones |
| 5 | Código | `_firmware_present()` se evaluaba dos veces por diagnóstico | Se evalúa una vez y se reutiliza |
| 6 | Código | `shutil.disk_usage("/")` sin manejo de error en `collect` | Se captura `OSError` y se informa 0 |
| 7 | Código | `command_exists` no se usaba | Eliminado |
| 8 | Build | Variable `Zankouria_SIGN_KEY` con mayúsculas inconsistentes | Renombrada a `ZANKOURIA_SIGN_KEY` |
| 9 | Pruebas | 5 pruebas para 6 módulos | 27 pruebas, una por rama relevante |
| 10 | Copy | 42 guiones largos y conectores genéricos en documentación | Reemplazados por dos puntos o texto directo |
| 11 | Tema | No existía un Plasma Style Zankouria | Wrapper de Breeze por enlaces, seleccionable como `Zankouria` |
| 12 | Docs | Faltaba ADR de identidad y guías visuales | ADR-0015, BRANDING, VISUAL_IDENTITY, KDE_THEME, licencias y migración |
| 13 | UI | Las apps Qt quedaban en Breeze claro porque `plasma-apply-lookandfeel` revertía el esquema | Paleta completa en `/etc/skel/.config/kdeglobals`; autostart aplica color, estilo y wallpaper sin lookandfeel |


## Contraste verificado (paleta canónica Zankou)

| Combinación | Ratio | Resultado |
|---|---|---|
| Pearl / Night Ink | 15.47:1 | AA y AAA |
| Pearl / Obsidian Plum | 13.88:1 | AA y AAA |
| Silver Mist / Night Ink | 9.21:1 | AA y AAA |
| Silver Mist / Raised Plum | 7.28:1 | AA y AAA |
| Lavender Mist / Night Ink | 8.21:1 | AA y AAA |
| Blossom / Night Ink | 9.15:1 | AA y AAA |
| White / Crimson | 6.64:1 | AA |
| Pearl / Crimson | 5.57:1 | AA |
| Primary Text / Light Canvas | 14.75:1 | AA y AAA |
| Secondary Text / Light Canvas | 5.92:1 | AA |
| Primary Accent / Light Canvas | 5.93:1 | AA |
| Crimson / Night Ink | 2.78:1 | Prohibido como texto; solo relleno |

La tabla completa de tokens y ratios se mantiene en la fuente única
`zankouria-branding/branding/palette.md`; no se usa amarillo ni dorado como acento.

## Pendiente de verificación real

| Elemento | Estado |
|---|---|
| Renderizado del tema en Plasma 6 | Passed; capturas en `docs/screenshots/` |
| Wallpaper en 16:9, 16:10 y 21:9 | Exportado; 16:9 verificado en escritorio |
| Tema SDDM | Configurado; sin captura |
| Tema claro | Disponible; no es el valor por defecto |
| Cobertura porcentual | No medida localmente; CI ejecuta `make test-coverage` |
| HiDPI y multimonitor | No probado |

La evidencia visual del tema corresponde a la ISO histórica experimental y a la sesión live
validada en QEMU/T480s; SDDM sin captura, HiDPI/multimonitor no probados. La ISO experimental
de referencia `8890e149…` tiene QEMU 4/4 y la validación física Live inicial reportó Bluetooth
FAIL y Firefox ausente, corregidos en la rama integrada pendiente de rebuild/revalidación. No
se declara verificación completa del tema en otro hardware ni release 0.1 (C-01 NO-GO).
