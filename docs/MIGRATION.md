# Migración de identidad

## Alcance

Migración completa de la identidad provisional a Zankouria Linux, ejecutada antes de la
primera release pública. No hay obligaciones de compatibilidad externas.

| Área | Antes | Después |
|---|---|---|
| Nombre | Identidad provisional | Zankouria Linux |
| Paquetes | Prefijo provisional | `zankouria-*` |
| CLI | Comando provisional | `zankouria` |
| Configuración | `/etc/<anterior>` | `/etc/zankouria` |
| Recursos | `/usr/share/<anterior>` | `/usr/share/zankouria` |
| Estado | `/var/lib/<anterior>` | `/var/lib/zankouria` |
| Repositorios | `<anterior>-core` | `zankouria-core` |
| ISO | `<anterior>-linux` | `zankouria-linux` |
| Usuario live | `<anterior>` | `zankouria` |
| Clave de desarrollo | `<anterior>-dev` | `zankouria-dev` |

## Método

1. Rama `feature/zankouria-rebrand`.
2. Renombrado de directorios con `git mv` para preservar historia.
3. Reemplazo controlado en archivos versionados, sin tocar binarios ni recursos externos.
4. Revisión manual de rutas, servicios, unidades systemd, scripts y documentación.
5. Regeneración de clave de desarrollo con la nueva identidad.
6. Rebuild de paquetes, repositorio e ISO.
7. Auditoría de restos del identificador provisional.

## Compatibilidad

- No se conservan alias del comando anterior.
- No se conservan paquetes con el prefijo anterior.
- Los ADR conservan sus identificadores 0001-0014; se añade ADR-0015.
- La arquitectura técnica no cambia.

## Validación

| Comprobación | Estado |
|---|---|
| Búsqueda del identificador provisional en el árbol | Ejecutada, sin resultados |
| Nombres de PKGBUILD | Migrados |
| CLI y módulos | Migrados |
| Rutas de sistema | Migradas |
| Repositorios y base de datos | Migrados |
| ISO | Reconstruida y validada en BIOS/UEFI (QEMU y T480s probado); logs temporales eliminados tras documentar resultados |
| Tema KDE | Renderizado y capturado en Plasma live (QEMU) y validado por el propietario en el T480s probado; SDDM sin validar |

## Limitaciones

- El directorio raíz del workspace puede conservar un nombre distinto de `zankouria-linux`;
  se documenta si el entorno no permite renombrarlo con seguridad.
- La migración no altera claves de producción porque no existen.
- La marca no está registrada; la migración no implica disponibilidad legal.
