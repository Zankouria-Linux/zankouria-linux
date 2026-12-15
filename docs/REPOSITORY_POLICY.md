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

La raíz OpenPGP certifica subclaves; no se admiten claves independientes.

| Subclave | Firma |
|---|---|
| `release-packages` | Paquetes y base de datos `zankouria.db` |
| `release-branding` | Paquetes de marca |
| `release-manifest` | Manifiesto de snapshot y checksums |
| `release-iso` | ISO y archivo de checksums |

`zankouria-keyring` distribuye la raíz y las subclaves certificadas. Arch keyring verifica
paquetes upstream. Packages solo integra paquetes de branding con firma válida de
`release-branding`; linux solo acepta snapshots con manifiesto de `release-manifest` y DB de
`release-packages`.

Pruebas negativas obligatorias: paquete sin firma, firma inválida, clave desconocida,
manifiesto modificado y DB sin firma. Cualquiera debe romper la verificación. Se usan claves de
test en CI y la clave de producción fuera de CI.

El `.asc` de desarrollo no se incorpora al keyring activo. Gate 1 decide archivo histórico NO
CONFIABLE o exclusión del contenido publicado según existan artefactos firmados con él.
Secure Boot queda fuera de 0.1; si se implementa, módulos DKMS firmados con MOK y prueba en VM.

**Estado histórico:** Gate 1 aprobó la auditoría de la clave pública de desarrollo (huella
`967386063EEDA65EE59FE65C3DC1B8292B68E75F`); el archivo local permanece ignorado, excluido del
contenido publicado y sin uso como ancla de confianza. El detalle del acta está pendiente de
conservar/versionar.


## Contrato de artefactos y confianza

- `zankouria-branding` publica paquetes de marca firmados.
- `zankouria-packages` integra esos paquetes y publica snapshots inmutables.
- `zankouria-linux` fija el snapshot y construye la ISO.

Cada snapshot incluye manifiesto firmado con nombre, versión, arquitectura, SHA-256, repositorio
fuente, commit de procedencia, licencia, SBOM y hash del manifiesto. El SHA de un commit no
sustituye al checksum ni a la firma. `dependencies.lock` fija repositorios, no artefactos.

## Gates y convivencia de firmas

### Criterios y procedimiento normativo

Gate 0 valida autenticación y permisos; Gate 1 inventario, identidad del workspace, reconciliación 42/43/49 por SHA completo, ramas y
ancestros (pendiente), transferencia completa `keyring`/`tools`/`core`/`tests/unit`, autoría
separada de pusher, SSH, fast-forward y congelación del tip solo tras el commit de los ocho
documentos; Gate 2 no inicia sin aprobación de Gate 1, documenta no-op
si la historia ya está transferida, conserva `de681eb` y publica packages/branding por SSH con prueba de SHA públicos;
Gate 3 no inicia sin aprobación de Gate 2, publica linux fast-forward y ejecuta CI remota desde
clon limpio. La CI remota de linux no se exige antes de publicar ese repositorio. HTTPS requiere
STOP y aprobación; no se crea otro repositorio, no se sobrescribe `main` y no se usa force-push.

La firma de un paquete de branding (`release-branding`) es independiente de la firma de la DB
(`release-packages`). `repo-add` indexa el paquete y firma la DB sin reemplazar el `.sig` del
paquete. El keyring contiene la raíz y ambas subclaves certificadas. Gate 2 prueba en un chroot
limpio que el paquete de branding se instala desde el snapshot final con su firma válida y sin
`TrustAll`. Cualquier discrepancia detiene la publicación; no hay force-push ni borrado
automático.

### Estado y evidencia histórica

- Gate 0 verificado históricamente en solo lectura.
- Gate 1 aprobado históricamente: inventarios 42/43/49/50 reconciliados según resultado
  histórico, transferencia completa verificada, workspace canónico, autoría/SSH/fast-forward y
  tip congelado. El informe detallado con mapeo SHA/ramas/rutas está pendiente de conservar y
  versionar; no se revoca la aprobación histórica.
- Gate 2 aprobado históricamente con evidencia de `make check-deps`/`make deps`/`make
  validate`, build en copia aislada, 27 tests y cobertura 96% en `zankourialib`. **Brecha
  formal:** el resumen disponible no demuestra publicación SSH de packages/branding, prueba de
  `dependencies.lock` desde clon limpio, firma `release-branding` dentro de DB firmada por
  `release-packages`, keyring certificado por la raíz ni ausencia de `TrustAll`. No se
  redefinen los criterios de Gate 2 ni se traslada este requisito a ZK-030/ZK-034; la evidencia
  debe conservarse/verificarse para ZK-006.
- Gate 3 aprobado técnicamente con observaciones: merge de PR #1 en main `e3d0647`, run
  `49343980322` SUCCESS (evento push), PR #2 fusionado en `7091227` con runs verdes
  `49406146301`/`49406186640`/`49463806331`. No hay tags de release; la validación completa de
  tres repositorios, artefactos, firmas y manifiesto no consta y debe conservarse/verificar.
- La aprobación histórica de Gates no cierra M0 ni completa automáticamente ZK-001/ZK-006;
  ZK-006 permanece PARTIAL y ZK-007 sigue pendiente.

## Custodia de claves

La raíz OpenPGP es offline, con backups cifrados y recuperación y revocación documentadas. Las
subclaves de publicación están separadas. La firma de producción se ejecuta fuera de los
workflows; CI no contiene claves privadas. Keyring de desarrollo y keyring de producción son
anclas distintas. Ver ADR-0018.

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
