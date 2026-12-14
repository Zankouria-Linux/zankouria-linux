# Auditoría de calidad y accesibilidad

Fecha: 2026-12-14. Rama: `feature/zankouria-rebrand`.
Fuentes: grafo de código del proyecto, inspección de archivos, pruebas unitarias y
verificación de contraste WCAG.

## Alcance

- Copywriting y tono de la documentación.
- Accesibilidad de la paleta y del tema oscuro.
- Diseño del logotipo, wallpapers y tema Plasma.
- Código de la CLI, scripts de build y empaquetado.
- Cobertura de pruebas.

## Hallazgos corregidos

| # | Área | Hallazgo | Corrección |
|---|---|---|---|
| 1 | Accesibilidad | El foco usaba carmesí sobre obsidiana (2.85:1), por debajo de 3:1 para UI | Foco a amatista (4.03:1) en el esquema oscuro |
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


## Contraste verificado

| Combinación | Ratio | Resultado |
|---|---|---|
| Silver / Obsidian | 12.93:1 | AA y AAA |
| Lavender / Obsidian | 8.33:1 | AA y AAA |
| Rose / Obsidian | 5.64:1 | AA |
| White / Crimson | 6.51:1 | AA |
| Graphite / Ivory | 11.84:1 | AA y AAA |
| Crimson / Ivory | 5.61:1 | AA |

## Pendiente de verificación real

| Elemento | Estado |
|---|---|
| Renderizado del tema en Plasma 6 | Autostart implementado; captura pendiente |
| Wallpaper en 16:9, 16:10 y 21:9 | Exportado; render en escritorio pendiente |
| Tema SDDM | Configurado; pendiente de captura |
| Tema claro | Disponible; no es el valor por defecto |
| Cobertura porcentual | No medida localmente; CI ejecuta `make test-coverage` |
| HiDPI y multimonitor | No probado |

No se declara el tema como verificado hasta ejecutar la ISO y capturar la sesión.
