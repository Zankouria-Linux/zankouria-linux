# Roadmap

> **Actualización post-fusión e integración 2026-12-30 (prevalece sobre el corte
> 2026-12-29 conservado debajo como registro histórico).** `zankouria-linux` `main`
> `e81a1204c10a0c500b4505d226d17034164ff97f` y la rama local integrada
> `next/physical-validation-integration` (Bluetooth Live, Firefox/Base, `AGENTS.md`
> y lock final); `zankouria-packages` `main`
> `35fcb1d1fb957dd1196ea45a163f58e02e43f601` (PR #36: Firefox/Base 16, catálogo
> 261, snapshot de perfiles 135, L-14/SBOM+ucodes, Local LLM loopback, doctor/CLI,
> `AGENTS.md`) y `zankouria-branding` `main`
> `a68412bae52b511acaac2afe493018ce8da1a3df` (PR #10, `AGENTS.md`); PRs Linux
> #34–#40, packages #32–#36 y branding #10 fusionadas; 0 PRs abiertas.
> `dependencies.lock` fija packages `35fcb1d1…` y branding `a68412ba…` (H-01
> resuelta); el resync post-fusión está aplicado en este árbol. Snapshot Arch de
> build: `arch-x86_64-2026-12-10-4eaab64d8457111e5bb1fad0d798d206453ef137d6ed548a4930b2c6398fb010`
> (696 paquetes, closure 696/696). ISO experimental de referencia
> `8890e14938c0807777c22fceb3feccd46e4072fa9aba457d5d16bf98fad23c05` (QEMU 4/4
> PASS; validación física Live inicial con Bluetooth FAIL y Firefox ausente,
> corregidos en la rama integrada; instalación/primer arranque físico pendientes);
> ISO antigua `0c1f2724…` como rollback. **0.1 no está finalizada**; C-01 sigue
> **NO-GO**; L-14 en seguimiento fail-closed y M-11 (firmware/microcódigo)
> integrado en Base.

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

Estado de referencia verificado el 2026-12-30 (integración post-fusión): `zankouria-linux`
`main` `e81a1204c10a0c500b4505d226d17034164ff97f` más la rama local
`next/physical-validation-integration`; `zankouria-packages` `main`
`35fcb1d1fb957dd1196ea45a163f58e02e43f601` y `zankouria-branding` `main`
`a68412bae52b511acaac2afe493018ce8da1a3df`; PRs Linux #34–#40, packages #32–#36 y
branding #10 fusionadas (0 abiertas). `dependencies.lock` (H-01 resuelta) fija packages
`35fcb1d1…` y branding `a68412ba…` en la rama integrada. La ISO experimental de referencia
`8890e149…` (QEMU 4/4 PASS) y la antigua `0c1f2724…` (rollback) conviven con la validación
física Live inicial (Bluetooth FAIL y Firefox ausente, corregidos en la rama integrada
pendiente de rebuild) y el snapshot Arch de build
`arch-x86_64-2026-12-10-4eaab64d8457111e5bb1fad0d798d206453ef137d6ed548a4930b2c6398fb010`
(696 paquetes). El catálogo vigente tiene 261 paquetes; Base declara 16 required (15 FOSS +
`linux-firmware` Mixed), microcódigos opcionales y Firefox required. L-14 sigue abierto en
seguimiento fail-closed y M-11 está integrado; C-01 sigue NO-GO y 0.1 no está finalizada.
Gate 0-3 aprueban históricamente con evidencia formal pendiente; ZK-001, ZK-006, ZK-007 y
ZK-020 permanecen `PARTIAL`. Siguiente bloque: fusionar la rama integrada en una única PR,
reconstruir/revalidar la ISO con el snapshot 696, cerrar evidencia formal y contratos
ZK-007/ZK-030..034, L-14, validación física completa y cadena de confianza de producción; no
hay ISO pública firmada/reproducible ni release 0.1.

## Referencias

- Arquitectura y flujos: [ARCHITECTURE.md](ARCHITECTURE.md)
- Estados y criterios de ADR: [DECISIONS.md](DECISIONS.md)
- Niveles de evidencia: [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md)
