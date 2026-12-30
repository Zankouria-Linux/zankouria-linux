# Roadmap

> **Actualización post-fusión 2026-12-30 (prevalece sobre el corte 2026-12-29
> conservado debajo como registro).** `zankouria-linux` `main`
> `e81a1204c10a0c500b4505d226d17034164ff97f` integra las PRs #34–#40 fusionadas;
> `zankouria-packages` `main` `167c087b5b4d6f2676de90c86ac2d8d962c4ed51` integra
> #32–#35 y `zankouria-branding` `main`
> `cdc6cde316c9371fb8bc1df8c8d1be3fed9524e6`; 0 PRs abiertas.
> `dependencies.lock` fija packages
> `167c087b5b4d6f2676de90c86ac2d8d962c4ed51` y branding
> `cdc6cde316c9371fb8bc1df8c8d1be3fed9524e6` (H-01 resuelta); el resync
> post-fusión a `167c087b…` está aplicado en este árbol, y `5ea69455…`/`deec668d…`
> son baselines previos documentados en el corte inferior. **0.1 no está
> finalizada**; C-01 sigue **NO-GO** (sin cadena de confianza de producción).

## Fases

| Fase | Alcance | Dependencias | Riesgo principal |
|---|---|---|---|
| 0 | Documentación fundacional | N/A | Inconsistencias entre documentos |
| 0.1 | Base, branding, repo y keyring firmados, CLI, KDE, ISO BIOS/UEFI reproducible, instalación con Archinstall 4.5 (referencia) y Calamares 3.4.3 (experimental) | ADR-0001, ADR-0002, ADR-0017 | `mkarchiso`, Archinstall, Calamares experimental y firma de producción; 0.1 no está finalizada |
| 0.2 | Workstation de desarrollo | 0.1 | Toolchain reproducibles |
| 0.3 | AI/ML CPU | 0.2 | Wheels y ABI de Python |
| 0.4 | GPU AMD/Intel/NVIDIA | 0.3 | Hardware físico ausente |
| 0.5 | Gaming FOSS | 0.4 | Wayland y drivers |
| 0.6 | Aceleración AI/ML y serving | 0.4 | Matriz de frameworks |
| 1.0 | Estable y gobernanza | 0.6 | Sostenibilidad y soporte |

## Zankouria 0.1: Base

Entregables:

1. `zankouria-base`: `os-release`, `/etc/zankouria/`, defaults.
2. Branding: logo, tema, wallpapers con licencia.
3. `zankouria-keyring`: clave pública y rotación documentada.
4. Repositorio binario firmado `core` + `system`.
5. CLI `zankouria`: `doctor`, `gpu info`, `repo status`.
6. Perfil `mkarchiso` con Archinstall 4.5 como ruta de referencia y Calamares 3.4.3 como ruta gráfica experimental integrada (`zankouria-calamares` 3.4.3-1 y `zankouria-calamares-config`).
7. ISO UEFI/BIOS reproducible.
8. Pruebas en QEMU: arranque, instalación offline, primer boot.

Criterios de aceptación:

- ISO arranca en OVMF y SeaBIOS.
- Instalación completa sin red.
- `pacman -S zankouria-base` desde el repo Zankouria en chroot limpio.
- Firma verificada; SBOM de los paquetes propios.
- `zankouria doctor` sin errores en el sistema instalado.

No incluye: NVIDIA, ROCm, gaming ni kernel propio. Calamares se integra como ruta experimental
sin modificar ADR-0017; el alcance formal de 0.1 no se declara completado ni finalizado. La
infraestructura mínima de snapshots/repositorio firmado sí forma parte de M2 y de los criterios
de 0.1.

## Zankouria 0.2: Developer workstation

Python, C/C++, Rust, Go, Java, Git, contenedores, depuración, bases de datos.
Aceptación: perfil `dev` instalable y toolchain verificada.

## Zankouria 0.3: AI/ML CPU

PyTorch, JAX, TensorFlow, scikit-learn, JupyterLab, Hugging Face, llama.cpp.
Aceptación: plantillas `uv` reproducibles y pruebas de entrenamiento e inferencia en CPU.

## Zankouria 0.4: GPU

AMD (ROCm), Intel (oneAPI/Level Zero), NVIDIA (open y legacy 580 si la licencia lo permite).
Aceptación: detección por PCI ID, instalación sin conflictos, niveles de evidencia actualizados.
Requiere ADR-0005, 0009, 0010, 0014.

## Zankouria 0.5: Gaming

Mesa, Vulkan, Wine, DXVK, VKD3D-Proton, Gamescope, MangoHud, GameMode, Lutris, Heroic.
Aceptación: juego FOSS de referencia a 60 fps en hardware probado; límites documentados.

## Zankouria 0.6: Aceleración

CUDA/ROCm, multi-GPU, serving, cuantización, vLLM. Aceptación: matriz de frameworks verificada
por combinación.

## Zankouria 1.0: Estable

Snapshots medidos, repositorios completos, gobernanza, soporte, certificación comunitaria.
Requiere ADR-0008, 0013 y 0014 cerradas.

## Estimación de mantenimiento

Referencia: 40 h/semana = 1 FTE. Estimación sin datos operativos propios.

| Rol | Beta (FTE) | Estable (FTE) |
|---|---|---|
| NVIDIA actual | 0.15 | 0.20 |
| Legacy 580 | 0.10 | 0.15 |
| Kernel | 0.06 | 0.10 |
| AI/ML | 0.20 | 0.30 |
| Repos y snapshots | 0.12 | 0.20 |
| CI/CD | 0.12 | 0.20 |
| Instalador y desktop | 0.10 | 0.12 |
| Seguridad (guardia) | 0.05 | 0.15 |
| Soporte | 0.25 | 0.50 |
| Documentación y admin | 0.05 | 0.10 |
| **Total** | **1.1-1.2** | **1.8-2.5** |

## Decisiones pendientes de cierre fuera del alcance mínimo de 0.1

La infraestructura mínima de snapshots ZK-032 y el repo firmado ZK-030/ZK-031 sí pertenecen a
M2/0.1. Las siguientes decisiones quedan pendientes de medición o revisión más amplia:

| Pendiente | ADR | Criterio de cierre |
|---|---|---|
| Medición y retención de snapshots (más allá de la infraestructura mínima) | 0008 | Informe real de tamaño y retención |
| Formato de DB de detección | 0009 | Generación desde README 620 con hash |
| Texto legal NVIDIA | 0010 | Revisión legal de la Driver License |
| Recuperación E2E | 0013 | Ocho escenarios probados |
| Ciclo de vida 580 | 0014 | Fechas por categoría y permiso de redistribución |

## Próximo milestone inmediato

Estado de referencia verificado el 2026-12-29 (post-fusión): mains `zankouria-linux`
`14f822a6`, `zankouria-packages` `deec668d` y `zankouria-branding` `cdc6cde3`; PRs #22–#33
fusionadas (0 abiertas). `dependencies.lock` (H-01): baseline de `main` con packages
`5ea69455` (H-01 abierta); la rama `next/lock-resync` fija `deec668d…` (H-01 resuelta en esa
rama, pendiente de publicar/fusionar). Si el árbol actual ya contiene `deec668d…` en
`dependencies.lock`, el resync está aplicado en ese árbol y `5ea69455…` es solo el baseline
previo de `main`. La ISO histórica experimental
`0c1f2724…` integra KDE Plasma, Archinstall 4.5 y Calamares 3.4.3 experimental; la evidencia
QEMU experimental 4/4 (BIOS/UEFI, Archinstall/Calamares, instalación/primer arranque/Welcome)
pertenece al ciclo previo sobre una ISO experimental no pública. En el ciclo post-fusión no se
generó ISO nueva (build bloqueado fail-closed INC-04-01..04) ni se ejecutó QEMU (BLOCKED). La
CLI `zankouria` cubre `welcome`, `profile list/show/check/plan/install/installed`, `doctor`,
`system info`, `gpu info` y `repo status`, y el catálogo/perfiles viven instalados en
`/usr/share/zankouria/profiles/`. Gates 0-3 siguen aprobados históricamente con evidencia
formal detallada pendiente de conservar/verificar; ZK-001, ZK-006, ZK-007 y ZK-020 permanecen
`PARTIAL`. Siguiente bloque: publicar/fusionar el resync del lock (H-01) si el árbol sigue en
el baseline `5ea69455…`, resolver INC-04-01..04 para
desbloquear build/QEMU post-fusión, cerrar residuales M-04 en docs fuera de esta
reconciliación y de licencias/firmware M-11/L-14, cerrar evidencia formal y contrato de
artefactos ZK-007, claves y repo de producción ZK-030/ZK-031/ZK-032/ZK-034, y validación
funcional en hardware físico. El release 0.1 es NO-GO por C-01; 0.1 no se declara finalizada
ni instalable validada; no hay ISO pública firmada/reproducible.

## Referencias

- Arquitectura y flujos: [ARCHITECTURE.md](ARCHITECTURE.md)
- Estados y criterios de ADR: [DECISIONS.md](DECISIONS.md)
- Niveles de evidencia: [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md)
