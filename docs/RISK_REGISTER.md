# Registro de riesgos

Probabilidad e impacto: Alta, Media, Baja. Severidad = combinación de ambas.
Cada riesgo enlaza tareas del [TASK_BACKLOG.md](TASK_BACKLOG.md).

## Técnicos

| ID | Riesgo | Prob. | Impacto | Severidad | Mitigación | Tareas |
|---|---|---|---|---|---|---|
| R-01 | UEFI falla en hardware distinto del ThinkPad T480s validado (QEMU CD-ROM/USB y T480s físico PASS) | Media | Medio | Media | Mantener matriz ZK-049 y pruebas por familia de firmware; no generalizar compatibilidad desde un solo equipo | ZK-049 |
| R-02 | Cambios upstream o dependencias KF6/Qt6 rompen el build de `zankouria-calamares` 3.4.3 | Media | Medio | Media | PKGBUILD versionado y firmado, build en chroot y pruebas; actualizar con revisión y revalidar QEMU | ZK-043, ZK-044 |
| R-03 | Instalación a disco deja sistema no arrancable | Alta | Alto | Crítica | Evidencia QEMU 4/4 BIOS/UEFI (Archinstall 4.5/Calamares 3.4.3) sobre ISO experimental no pública `8890e149…`; validación física Live inicial con Bluetooth FAIL y Firefox ausente corregidos en rama integrada pendiente de rebuild/revalidación; faltan instalación/primer arranque físicos, release firmada y automatización estable | ZK-048, ZK-047, ZK-010 |
| R-04 | Actualización de kernel/driver rompe la GPU | Alta | Alto | Crítica | Doble kernel, snapshot previo y CI de matriz | ZK-015, ZK-035, ZK-116 |
| R-05 | Wheels AI/ML cambian ABI y rompen entornos | Alta | Medio | Alta | Lockfiles, plantillas versionadas y CI semanal | ZK-101, ZK-106 |
| R-06 | Detección GPU incompleta o incorrecta | Media | Alto | Alta | DB generada desde fuente oficial con hash y revisión | ZK-110 |
| R-07 | NVIDIA no puede redistribuirse o cambia licencia | Media | Alto | Crítica | Revisión legal antes de publicar; no mirror sin permiso | ZK-118, ZK-114 |
| R-08 | Rama 580 queda EOL antes de lo previsto | Media | Medio | Media | Política de deprecación y aviso de 6 meses | ZK-114 |
| R-09 | Secure Boot rechaza módulos o ISO | Alta | Alto | Crítica | MOK documentado y pruebas en OVMF/hardware | ZK-050, ZK-116 |
| R-10 | Reproducibilidad no se logra (ZK-020 sigue PARTIAL sin build e2e de release con snapshot D; ZK-023/ZK-041 no iniciados) | Media | Medio | Media | Integrar chroot limpio con repos fijados y snapshots, fechas y entorno; probar temprano | ZK-020, ZK-023, ZK-041 |
| R-11 | Snapshots demasiado grandes o caros | Media | Medio | Media | Medir antes de publicar; retención y deduplicación | ZK-032 |
| R-12 | Firma de producción comprometida | Baja | Muy alto | Crítica | Clave offline, subclaves, rotación y auditoría | ZK-030, ZK-145 |
| R-13 | La CI remota verde no cubre ISO, QEMU, firmas ni reproducibilidad y puede no detectar regresiones de arranque | Media | Medio | Media | Mantener evidencia de arranque separada y automatizar ISO/arranque en ZK-152; no confundir CI de paquetes con certificación física | ZK-150, ZK-152 |
| R-14 | Workspace NTFS rompe builds con `:` en rutas | Media | Medio | Media | Build en `/tmp` del contenedor, documentado | ZK-020 |
| R-15 | Tema global revierte apps a Breeze claro | Alta | Bajo | Media | No autoaplicar lookandfeel; paleta presembrada | ZK-060 |
| R-16 | SDDM no renderiza el tema | Media | Bajo | Media | Prueba y fallback a Breeze | ZK-061 |
| R-17 | ISO crece demasiado con AI/GPU | Media | Medio | Media | Perfiles y paquetes bajo demanda | ZK-046, ZK-100 |
| R-18 | Gaming requiere componentes propietarios | Media | Medio | Alta | Mantener FOSS y opt-in separado | ZK-130, ZK-131 |

## Operativos y de mantenimiento

| ID | Riesgo | Prob. | Impacto | Severidad | Mitigación | Tareas |
|---|---|---|---|---|---|---|
| R-19 | Un solo mantenedor no sostiene el proyecto | Alta | Alto | Crítica | Gobernanza, sucesión y alcance MVP | ZK-002, ZK-164 |
| R-20 | Soporte comunitario desborda al equipo | Alta | Alto | Alta | Documentación, plantillas y canales | ZK-161, ZK-160 |
| R-21 | Upstream Arch cambia paquetes y rompe pines | Alta | Medio | Alta | Snapshot, pinning y CI | ZK-024, ZK-033 |
| R-22 | Falta hardware NVIDIA/Intel para validar | Alta | Alto | Crítica | Programa comunitario o compra de GPU | ZK-155 |
| R-23 | Coste de ancho de banda/mirrors | Media | Medio | Media | R2/mirrors y presupuesto | ZK-031 |

## Legales y de licencia

| ID | Riesgo | Prob. | Impacto | Severidad | Mitigación | Tareas |
|---|---|---|---|---|---|---|
| R-24 | Marca Zankouria no disponible | Media | Alto | Alta | Búsqueda y asesoría legal | ZK-162 |
| R-25 | Activo gráfico sin licencia o inspirado en IP de terceros | Media | Alto | Alta | Auditoría de activos y originalidad documentada | ZK-003 |
| R-26 | Componentes CUDA/cuDNN redistribuidos sin permiso | Media | Alto | Crítica | No redistribuir; revisión legal | ZK-118 |
| R-27 | Firmware propietario incluido en perfil FOSS | Media | Medio | Alta | Registro de excepciones y perfiles | ZK-022 |
| R-28 | Modelos/datasets con licencia incompatible | Media | Medio | Media | Catálogo de licencias | ZK-106 |

## Supply chain

| ID | Riesgo | Prob. | Impacto | Severidad | Mitigación | Tareas |
|---|---|---|---|---|---|---|
| R-29 | Dependencia comprometida o binario sin procedencia | Media | Alto | Crítica | SBOM, firmas y procedencia | ZK-022, ZK-034 |
| R-30 | Secreto o clave en Git | Baja | Muy alto | Crítica | Escaneo y `.gitignore` | ZK-142 |
| R-31 | CVE crítico sin parche en release | Media | Alto | Crítica | Escaneo y bloqueo de promoción | ZK-140, ZK-141 |
| R-32 | Paquete upstream sin mantenimiento | Alta | Medio | Alta | Política de flags y deprecación | ZK-024 |

## Prioridad de tratamiento

1. R-01, R-03, R-12, R-22, R-26: bloquean cualquier beta pública.
2. R-02, R-04, R-05, R-07, R-29: bloquean una release estable.
3. R-19, R-20, R-24, R-25: bloquean la sostenibilidad y la marca.
4. El resto se trata durante M2-M10.
