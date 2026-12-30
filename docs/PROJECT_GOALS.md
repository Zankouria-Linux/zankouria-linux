# Objetivos del proyecto

Objetivos medibles. Cada uno tiene criterio de aceptación verificable. El estado se actualiza
solo cuando la evidencia existe.

## G1: Documentación fundacional

- Entregable: documentación en `docs/` (35 documentos Markdown) y 18 ADRs.
- Aceptación: referencias cruzadas resueltas, sin contradicciones de licencias, ADRs con sus
  ocho campos y estado correcto.
- Estado: base cumplida; ZK-004 sigue PARTIAL por consistencia documental pendiente de
  documentos históricos/arquitectura tras el PR #2.

## G2: Base Zankouria 0.1

- Entregable: `zankouria-base` (os-release, branding, `/etc/zankouria/`), keyring, repositorios
  `core` y `system` firmados, CLI `zankouria` inicial.
- Aceptación: `pacman -S zankouria-base` desde el repo Zankouria en un chroot limpio; paquetes firmados
  y verificados.
- Estado: parcial; paquetes y repo local firmados con clave de desarrollo; keyring, repo remoto y
  firma de producción pendientes (M2: ZK-030/ZK-031/ZK-032/ZK-034).

## G3: ISO 0.1 (experimental, no finalizada)

- Entregable: perfil `mkarchiso`, ISO híbrida UEFI/BIOS, instalación con Archinstall 4.5
  (ruta de referencia) y Calamares 3.4.3 (ruta gráfica experimental integrada con
  `zankouria-calamares`/`zankouria-calamares-config`; ADR-0017 no se modifica).
- Aceptación: arranque en QEMU con OVMF y con SeaBIOS; instalación offline completa;
  primer arranque con KDE en Wayland; `zankouria doctor` ejecuta sin errores.
- Estado: parcial; ISO histórica experimental (`0c1f2724…`) y BIOS/UEFI live validados en
  QEMU y en el ThinkPad T480s probado (HW-001); la ISO experimental de referencia
  `8890e149…` tiene QEMU experimental 4/4 BIOS/UEFI (instalación y primer arranque con
  Archinstall 4.5 y Calamares 3.4.3). La validación física Live inicial reportó Bluetooth FAIL
  y Firefox ausente, corregidos en la rama integrada pendiente de rebuild/revalidación.
  Faltan validación funcional completa en hardware físico (instalación/primer arranque
  pendientes), release firmada y reproducibilidad; release 0.1 NO-GO por C-01 y 0.1 no se
  declara finalizada.

## G4: Estabilidad de actualizaciones

- Entregable: canales `stable` y `testing`, snapshots fechados, promoción con soak de 7 días
  y CI de compatibilidad.
- Aceptación: una actualización de kernel y NVIDIA se bloquea automáticamente si falla la
  matriz; rollback documentado y probado.
- Estado: ADR-0008 y ADR-0013 pendientes.

## G5: AI/ML en CPU (0.3)

- Entregable: metapaquetes y plantillas `uv` para PyTorch, JAX, scikit-learn, JupyterLab,
  Hugging Face y llama.cpp.
- Aceptación: `zankouria env create --profile pytorch-cpu` produce un entorno reproducible y una
  prueba de entrenamiento e inferencia pasa en CI.
- Estado: planificado.

## G6: GPU (0.4)

- Entregable: integración AMD (ROCm), Intel (oneAPI/Level Zero) y NVIDIA oficial (open;
  legacy 580 cuando la licencia lo permita).
- Aceptación: detección correcta por PCI ID; instalación sin conflictos; niveles de evidencia
  actualizados; pruebas físicas donde exista hardware.
- Estado: arquitectura aprobada, implementación no iniciada.

## G7: Gaming (0.5)

- Entregable: Mesa, Vulkan, Wine, DXVK, VKD3D-Proton, Gamescope, MangoHud, GameMode, Lutris,
  Heroic.
- Aceptación: sesión Wayland con compositor y juego FOSS de referencia a 60 fps en hardware
  probado; documentación de límites.
- Estado: planificado.

## G8: Seguridad de la cadena de suministro

- Entregable: firma de paquetes y repositorios, SBOM por paquete, auditoría de licencias en
  CI, builds reproducibles para paquetes Zankouria.
- Aceptación: un paquete sin SBOM o con licencia `Unknown` no se publica.
- Estado: parcialmente especificado.

## G9: Sostenibilidad

- Entregable: gobernanza, roles, guía de contribución, política de soporte.
- Aceptación: el proyecto puede operar con al menos dos mantenedores sin depender de una
  persona; presupuesto de mantenimiento publicado.
- Estado: pendiente.

## Referencias

- Visión y criterios generales: [VISION.md](VISION.md)
- Fases y aceptación: [ROADMAP.md](ROADMAP.md)
- Evidencia de hardware: [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md)
- Decisiones que condicionan los objetivos: [DECISIONS.md](DECISIONS.md)

## Métricas de seguimiento

| Métrica | Fuente |
|---|---|
| Cobertura de pruebas de matriz | CI |
| Paquetes con licencia verificada | SBOM + auditoría |
| Tiempo de promoción testing → stable | Registro de releases |
| Incidencias de actualización que rompen GPU | Tracker |
| FTE estimado vs real | Informe mensual |
