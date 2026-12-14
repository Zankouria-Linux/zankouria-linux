#!/usr/bin/env bash
# Exporta los SVG de Zankouria a PNG con rsvg-convert.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
mkdir -p exports

for size in 16 32 48 64 128 256 512 1024; do
    rsvg-convert -w "$size" -h "$size" symbol.svg -o "exports/symbol-${size}.png"
    rsvg-convert -w "$size" -h "$size" app-icon.svg -o "exports/zankouria-icon-${size}.png"
done

rsvg-convert -w 1024 logo-horizontal.svg -o exports/logo-horizontal-1024.png
rsvg-convert -w 512 logo-horizontal.svg -o exports/logo-horizontal-512.png
rsvg-convert -w 256 logo-horizontal.svg -o exports/logo-horizontal-256.png
rsvg-convert -w 1024 logo-vertical.svg -o exports/logo-vertical-1024.png
rsvg-convert -w 1024 logo-mono-light.svg -o exports/logo-mono-light-1024.png
rsvg-convert -w 1024 logo-mono-dark.svg -o exports/logo-mono-dark-1024.png
rsvg-convert -w 1024 logo-crimson.svg -o exports/logo-crimson-1024.png
rsvg-convert -w 1200 installer.svg -o exports/installer-1200.png
rsvg-convert -w 1024 boot.svg -o exports/boot-1024.png

rsvg-convert -w 3840 -h 2160 wallpaper-dark-16x9.svg -o exports/wallpaper-dark-3840x2160.png
rsvg-convert -w 2560 -h 1440 wallpaper-dark-16x9.svg -o exports/wallpaper-dark-2560x1440.png
rsvg-convert -w 1920 -h 1080 wallpaper-dark-16x9.svg -o exports/wallpaper-dark-1920x1080.png
rsvg-convert -w 2560 -h 1600 wallpaper-dark-16x10.svg -o exports/wallpaper-dark-2560x1600.png
rsvg-convert -w 3440 -h 1440 wallpaper-dark-21x9.svg -o exports/wallpaper-dark-3440x1440.png
rsvg-convert -w 3840 -h 2160 wallpaper-alt-16x9.svg -o exports/wallpaper-alt-3840x2160.png
rsvg-convert -w 1920 -h 1080 wallpaper-alt-16x9.svg -o exports/wallpaper-alt-1920x1080.png
rsvg-convert -w 3840 -h 2160 wallpaper-minimal-16x9.svg -o exports/wallpaper-minimal-3840x2160.png
rsvg-convert -w 1920 -h 1080 wallpaper-minimal-16x9.svg -o exports/wallpaper-minimal-1920x1080.png
rsvg-convert -w 3840 -h 2160 wallpaper-light-16x9.svg -o exports/wallpaper-light-3840x2160.png
rsvg-convert -w 1920 -h 1080 wallpaper-light-16x9.svg -o exports/wallpaper-light-1920x1080.png

echo "Exportados $(find exports -name '*.png' | wc -l) PNG"
