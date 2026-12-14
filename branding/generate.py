#!/usr/bin/env python3
"""Genera los SVG originales de la identidad Zankouria.

Los recursos son originales; no se copia arte visual de Neverness to Everness
ni de otras distribuciones. Licencia de los recursos: CC BY-SA 4.0.
"""

from __future__ import annotations

from pathlib import Path

OUT = Path(__file__).resolve().parent

OBSIDIAN = "#14121A"
MIDNIGHT = "#1E1927"
GRAPHITE = "#302B38"
CRIMSON = "#A8324C"
RUBY = "#C64B65"
AMETHYST = "#856A9F"
SILVER = "#D5D7E0"
IVORY = "#F0EDF2"
GOLD = "#B49A68"
ROSE = "#B77D95"

DEFS = f"""
<defs>
  <linearGradient id="silver" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{SILVER}"/>
    <stop offset="1" stop-color="#9EA2B5"/>
  </linearGradient>
  <linearGradient id="crimson" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{RUBY}"/>
    <stop offset="1" stop-color="{CRIMSON}"/>
  </linearGradient>
  <linearGradient id="violet" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{AMETHYST}"/>
    <stop offset="1" stop-color="{CRIMSON}"/>
  </linearGradient>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{OBSIDIAN}"/>
    <stop offset="0.55" stop-color="{MIDNIGHT}"/>
    <stop offset="1" stop-color="#0C0A10"/>
  </linearGradient>
  <linearGradient id="lightbg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{IVORY}"/>
    <stop offset="1" stop-color="#E3DEE8"/>
  </linearGradient>
  <radialGradient id="glow" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0" stop-color="{CRIMSON}" stop-opacity="0.55"/>
    <stop offset="1" stop-color="{CRIMSON}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="glowv" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0" stop-color="{AMETHYST}" stop-opacity="0.5"/>
    <stop offset="1" stop-color="{AMETHYST}" stop-opacity="0"/>
  </radialGradient>
</defs>
"""


def symbol_body(accent: str = "url(#crimson)", ghost: str = AMETHYST,
                silver: str = "url(#silver)", gold: str = GOLD) -> str:
    return f"""<g>
  <path d="M104 120 H408 V176 H196 L332 300 H408 V392 H104 V336 H316 L180 212 H104 Z"
        fill="{ghost}" opacity="0.18" transform="translate(18,14)"/>
  <path d="M86 108 H426 V170 H212 L344 296 H426 V396 H86 V334 H300 L168 208 H86 Z"
        fill="{silver}"/>
  <path d="M212 170 L344 296 H426 V396 H86 V334 H300 L168 208 Z"
        fill="{accent}" opacity="0.92"/>
  <path d="M86 108 H426 V170 H212 L168 208 H86 Z" fill="{silver}"/>
  <line x1="86" y1="424" x2="426" y2="424" stroke="{gold}" stroke-width="4" opacity="0.65"/>
  <circle cx="426" cy="108" r="7" fill="{gold}"/>
</g>"""


def symbol(size: int = 512) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 512 512">
{DEFS}
{symbol_body()}
</svg>
"""


def wordmark(x: int, y: int, main: str = SILVER, sub: str = AMETHYST) -> str:
    return f"""
  <text x="{x}" y="{y}" font-family="DejaVu Sans" font-size="92" font-weight="bold"
        letter-spacing="4" fill="{main}">ZANKOURIA</text>
  <text x="{x + 4}" y="{y + 46}" font-family="DejaVu Sans" font-size="30" font-weight="normal"
        letter-spacing="14" fill="{sub}">LINUX</text>
"""


def logo_horizontal(width: int = 1600, height: int = 512, main: str = SILVER,
                    accent: str = "url(#crimson)", sub: str = AMETHYST,
                    silver: str = "url(#silver)") -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 1600 512">
{DEFS}
<g transform="translate(40,72) scale(0.72)">{symbol_body(accent=accent, silver=silver)}</g>
{wordmark(430, 270, main=main, sub=sub)}
</svg>
"""


def logo_vertical(width: int = 1024, height: int = 1024) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 1024 1024">
{DEFS}
<g transform="translate(256,80)">{symbol_body()}</g>
<text x="512" y="760" text-anchor="middle" font-family="DejaVu Sans" font-size="104" font-weight="bold"
      letter-spacing="6" fill="{SILVER}">ZANKOURIA</text>
<text x="512" y="812" text-anchor="middle" font-family="DejaVu Sans" font-size="30"
      letter-spacing="16" fill="{AMETHYST}">LINUX</text>
</svg>
"""


def app_icon(size: int = 512) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 512 512">
{DEFS}
<rect width="512" height="512" rx="96" fill="{OBSIDIAN}"/>
<rect x="10" y="10" width="492" height="492" rx="88" fill="none" stroke="{GRAPHITE}" stroke-width="2"/>
<g transform="translate(46,46) scale(0.82)">{symbol_body()}</g>
</svg>
"""


def wallpaper(width: int, height: int, variant: str = "dark") -> str:
    light = variant == "light"
    minimal = variant == "minimal"
    alt = variant == "alt"
    bg = "url(#lightbg)" if light else "url(#bg)"
    line = GRAPHITE if light else SILVER
    accent = CRIMSON if light else RUBY
    violet = AMETHYST
    gold = GOLD
    cx = width * 0.72
    cy = height * 0.45
    r1 = min(width, height) * 0.55
    r2 = min(width, height) * 0.38
    grid = "" if minimal else f"""
  <g stroke="{line}" stroke-opacity="{0.08 if light else 0.10}" stroke-width="1">
    {''.join(f'<line x1="{x}" y1="0" x2="{x}" y2="{height}"/>' for x in range(0, width, 96))}
    {''.join(f'<line x1="0" y1="{y}" x2="{width}" y2="{y}"/>' for y in range(0, height, 96))}
  </g>"""
    glow = "" if minimal else f"""
  <circle cx="{cx:.0f}" cy="{cy:.0f}" r="{r1:.0f}" fill="url(#glow)" opacity="{0.55 if not light else 0.25}"/>
  <circle cx="{cx - width*0.18:.0f}" cy="{cy + height*0.18:.0f}" r="{r2:.0f}" fill="url(#glowv)" opacity="{0.45 if not light else 0.22}"/>"""
    panels = f"""
  <g fill="none" stroke="{line}" stroke-opacity="{0.35 if light else 0.45}" stroke-width="2">
    <path d="M{width*0.58:.0f} {height*0.18:.0f} L{width*0.82:.0f} {height*0.18:.0f} L{width*0.94:.0f} {height*0.42:.0f} L{width*0.70:.0f} {height*0.42:.0f} Z"/>
    <path d="M{width*0.56:.0f} {height*0.58:.0f} L{width*0.80:.0f} {height*0.58:.0f} L{width*0.68:.0f} {height*0.82:.0f} L{width*0.44:.0f} {height*0.82:.0f} Z"/>
  </g>
  <path d="M{width*0.82:.0f} {height*0.18:.0f} L{width*0.70:.0f} {height*0.42:.0f}"
        stroke="{accent}" stroke-width="4" opacity="0.85"/>
  <path d="M{width*0.56:.0f} {height*0.58:.0f} L{width*0.68:.0f} {height*0.82:.0f}"
        stroke="{violet}" stroke-width="3" opacity="0.8"/>
  <circle cx="{width*0.82:.0f}" cy="{height*0.18:.0f}" r="6" fill="{gold}" opacity="0.8"/>
  <circle cx="{width*0.68:.0f}" cy="{height*0.82:.0f}" r="6" fill="{gold}" opacity="0.8"/>"""
    streak = "" if minimal else f"""
  <path d="M0 {height*0.72:.0f} L{width} {height*0.34:.0f}" stroke="{accent}" stroke-width="1.5" opacity="0.25"/>"""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
{DEFS}
<rect width="{width}" height="{height}" fill="{bg}"/>
{glow}
{grid}
{panels}
{streak}
</svg>
"""


def write(name: str, content: str) -> None:
    (OUT / name).write_text(content, encoding="utf-8")


def main() -> None:
    write("symbol.svg", symbol(512))
    write("logo-horizontal.svg", logo_horizontal())
    write("logo-vertical.svg", logo_vertical())
    write("logo-mono-light.svg", logo_horizontal(main=IVORY, accent=IVORY, sub=SILVER))
    write("logo-mono-dark.svg", logo_horizontal(main=OBSIDIAN, accent=OBSIDIAN, sub=GRAPHITE))
    write("logo-crimson.svg", logo_horizontal(main=SILVER, accent=CRIMSON, sub=ROSE))
    write("app-icon.svg", app_icon())
    write("installer.svg", logo_horizontal(1200, 384))
    write("boot.svg", logo_horizontal(1024, 328))
    write("wallpaper-dark-16x9.svg", wallpaper(3840, 2160, "dark"))
    write("wallpaper-dark-16x10.svg", wallpaper(2560, 1600, "dark"))
    write("wallpaper-dark-21x9.svg", wallpaper(3440, 1440, "dark"))
    write("wallpaper-alt-16x9.svg", wallpaper(3840, 2160, "alt"))
    write("wallpaper-minimal-16x9.svg", wallpaper(3840, 2160, "minimal"))
    write("wallpaper-light-16x9.svg", wallpaper(3840, 2160, "light"))
    print("SVG generados en", OUT)


if __name__ == "__main__":
    main()
