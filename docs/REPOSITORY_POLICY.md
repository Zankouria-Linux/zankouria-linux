# Política de repositorios

## Repositorios funcionales

| Repo | Contenido | Licencia esperada |
|---|---|---|
| `core` | Base Zankouria, keyring, CLI, branding | FOSS |
| `system` | Integración de sistema, hooks, configuración | FOSS |
| `ai` | Metapaquetes y plantillas AI/ML | FOSS (cierre puede ser Mixed) |
| `gpu` | Integración de cómputo y detección | Mixta |
| `dev` | Toolchain y contenedores | FOSS |
| `gaming` | Stack de juego FOSS | FOSS |
| `desktop` | KDE, temas, aplicaciones | FOSS |
| `nvidia` | Metapaquetes de integración NVIDIA | FOSS propio, cierre Mixed |

La organización es funcional. No implica licencia: un paquete de `nvidia` puede ser FOSS y un
metapaquete de `ai` puede tener cierre `Mixed`. La clasificación está en
[FOSS_POLICY.md](FOSS_POLICY.md).

## Alcance de soporte

| Nivel | Contenido | Soporte |
|---|---|---|
| A | Cierre de perfiles oficiales | Probado, snapshot propio |
| B | Resto de repos Arch, si el usuario los añade | No probado |
| C | AUR y terceros | No soportado |

Zankouria no afirma que añadir paquetes de nivel B mantenga la estabilidad del conjunto probado.

## Canales

```mermaid
flowchart LR
    A["Arch upstream"] --> T["testing"]
    T --> S["stable"]
    S --> U["Usuarios"]
    T -->|"falla gate"| X["Bloqueado"]
```

- `testing`: snapshot semanal, sin promesa de estabilidad.
- `stable`: snapshot promovido tras 7 días de soak y matriz CI verde.

## Snapshots

Un snapshot es un conjunto fechado de paquetes, con firmas y metadatos propios.

Reglas:

- Zankouria conserva sus builds, fuentes, metadatos, checksums, firmas y SBOM.
- Los paquetes upstream se consumen con su firma original; no se re-firman.
- Arch Linux Archive es fallback de emergencia, no dependencia.
- La retención y el tamaño se determinan por medición; no se publican cifras sin medir.

### Medición de tamaño

Tres métricas distintas, con fuentes distintas:

| Métrica | Fuente | Campo | Uso |
|---|---|---|---|
| Comprimido descargable | sync DB `/var/lib/pacman/sync/*.db` | `%CSIZE%` | tamaño del repo/snapshot |
| Contenido instalado declarado | sync DB | `%ISIZE%` | estimación de instalación |
| Ocupación real en disco | filesystem | `du -sx --block-size=1`, `du -sb --apparent-size` | capacidad requerida |
| Instalado local | local DB `/var/lib/pacman/local/*/desc` | `%SIZE%` | verificación cruzada |

`%SIZE%` de la base local no es `%ISIZE%`; no se leen como equivalentes. En Btrfs, la
ocupación con extents compartidos se mide con `btrfs filesystem du`.

Procedimiento (diseñado, no ejecutado):

1. Chroot limpio con `mkarchroot` y `pacman.conf` fijado a la fecha del snapshot.
2. Medición de la base.
3. Instalación del perfil desde `profiles/<versión>.txt`.
4. Medición del conjunto completo; incremento del perfil = total − base.
5. Cierre real con `pacman -Qq` dentro del chroot.
6. Deduplicación por SHA-256 del artefacto: duplicado real = mismo hash; ahorro =
   suma de copias − una copia por hash.
7. Informe `snapshot-report.json` y Markdown como artefacto de CI.

ADR-0008 permanece `Pending` hasta ejecutar la medición.

## Firma

- Repositorios Zankouria firmados con clave del proyecto; `zankouria-keyring` la distribuye.
- Arch keyring se incluye para verificar paquetes upstream.
- Rotación y revocación documentadas antes de la primera beta.
- Secure Boot: módulos DKMS firmados con MOK; el flujo se prueba en VM.

## Redistribución

| Modalidad | Requisito | Estado |
|---|---|---|
| Consumir desde Arch | Ninguno adicional | Aprobado |
| Meta que depende de Arch | Ninguno adicional | Aprobado |
| Copia en mirrors Zankouria | Permiso del titular | Pending para NVIDIA |
| PKGBUILD propio desde `.run` | Licencia del driver verificada | Pending |

No existe contrato de redistribución con Arch Linux. Cada paquete conserva su licencia y Zankouria
no reempaqueta binarios propietarios sin autorización demostrable.

Consecuencia: si una versión NVIDIA desaparece upstream y no está en la caché local, el
rollback a esa versión exacta no está garantizado. Se documenta como limitación.

## Rollback

- Paquetes Zankouria y upstream: snapshot fechado.
- NVIDIA: pin de versión y caché local; sin mirror autorizado, no hay garantía.
- Kernel y driver: ver [NVIDIA_DRIVER_ARCHITECTURE.md](NVIDIA_DRIVER_ARCHITECTURE.md).
- La recuperación local (ISO o entrada de arranque previa) tiene prioridad sobre la red.

## Referencias

- Arch repositories: https://wiki.archlinux.org/title/Official_repositories
- Arch Linux Archive: https://wiki.archlinux.org/title/Arch_Linux_Archive
- `repo-add`: https://man.archlinux.org/man/repo-add.8
