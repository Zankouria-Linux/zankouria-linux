# Matriz de plataforma

**Fuente única** de las matrices de GPU, NVIDIA, CUDA y frameworks. Los demás documentos
referencian este archivo; no duplican tablas.

Versiones capturadas el **2026-12-13** desde los repositorios de Arch Linux x86_64. No son
decisiones permanentes: CI las regenera en cada release.

## Niveles de evidencia

| Etiqueta | Significado |
|---|---|
| `Verified` | Comprobado en fuente oficial o artefacto, con fecha |
| `Proposed` | Decisión razonada, sin prueba de ejecución |
| `Pending` | Requiere medición, prueba o revisión legal |
| `Experimental` | Funciona parcialmente, sin garantía |
| `Unsupported` | Fuera de alcance |

## 1. NVIDIA por generación

| Gen | Compute capability | Rama | Módulo | Userspace | Gráficos | Compute | Ciclo | Evidencia |
|---|---|---|---|---|---|---|---|---|
| Maxwell | 5.x | 580 | Propietario | Propietario | Sí | CUDA 12.9 build | Pending | Verified (README R580) |
| Pascal | 6.x | 580 | Propietario | Propietario | Sí | CUDA 12.9 build | Pending | Verified (README R580) |
| Volta | 7.0 | 580 | Propietario | Propietario | Sí | CUDA 12.9 build | Pending | Verified (README R580) |
| Turing | 7.5 | 620 | Abierto (recomendado) | Propietario | Sí | CUDA 13.5 | Activa | Verified (README R580 + Arch) |
| Ampere | 8.x | 620 | Abierto | Propietario | Sí | CUDA 13.5 | Activa | Verified |
| Ada | 8.9 | 620 | Abierto | Propietario | Sí | CUDA 13.5 | Activa | Verified |
| Hopper | 9.0 | 580/620 | Ambos válidos | Propietario | No (compute-only) | CUDA 13.5 | DC 2028 (Pending) | Proposed |
| Blackwell | 10.0/12.0 | 620 | Abierto obligatorio | Propietario | Sí | CUDA 13.5 | Activa | Verified (README R580) |
| Kepler y anteriores | ≤3.7 | 470/390 | Propietario | Propietario | EOL | EOL | N/A | Unsupported |

Fuente de la regla de flavors: NVIDIA Linux Driver README 580.159.03, capítulo *Open Linux
Kernel Modules*. "Verified" significa que la regla de arquitectura está documentada; no que
exista prueba física de cada SKU. La lista por producto se obtiene del README del driver y de
PCI IDs.

## 2. Combinaciones múltiples

| GPUs | Stack | Resultado |
|---|---|---|
| Ada + Pascal | 580 propietario | Válido; Ada pierde el módulo abierto |
| Turing + Pascal | 580 propietario | Válido |
| Maxwell + Volta | 580 propietario | Válido |
| Ada + Ampere | 620 abierto | Válido |
| Blackwell + Ada | 620 abierto | Válido |
| Blackwell + Turing | 620 abierto | Válido |
| Blackwell + Maxwell | Ninguno | Sin intersección; bloqueado por el detector |
| Blackwell + Pascal | Ninguno | Sin intersección; bloqueado |
| Kepler + moderna | Ninguno | Unsupported |
| NVIDIA + AMD/Intel | Dos stacks | PRIME/offload; PRIME en matriz aparte |

Regla: un solo stack NVIDIA por máquina. Los flavors son mutuamente excluyentes incluso en el
sistema de archivos. Dos ramas simultáneas no son soportadas porque el userspace es único.

## 3. CUDA: compilar frente a ejecutar

| Gen | CC | NVCC 12.9 | NVCC 13.5 | Runtime 12.x con R580 | Runtime 13.x con R580 | Runtime 13.5 con R620 |
|---|---|---|---|---|---|---|
| Maxwell | 5.x | sm_50 | No | Sí | No | No |
| Pascal | 6.x | sm_60/61 | No | Sí | No | No |
| Volta | 7.0 | sm_70 | No | Sí | No | No |
| Turing | 7.5 | sm_75 | sm_75 | Sí | Sí (MVC) | Sí |
| Ampere | 8.x | Sí | Sí | Sí | Sí (MVC) | Sí |
| Ada | 8.9 | Sí | Sí | Sí | Sí (MVC) | Sí |
| Hopper | 9.0 | Sí | Sí | Sí | Sí (MVC) | Sí |
| Blackwell | 10/12 | Parcial | Sí | N/A | Sí (MVC) | Sí |

Definiciones:

- **Compilar**: la arquitectura debe estar en NVCC y en las bibliotecas del toolkit. CUDA 13
  retiró Maxwell, Pascal y Volta; 12.9 es la última familia que las compila.
- **Ejecutar**: un cubin precompilado corre si existe runtime compatible y la arquitectura no
  fue retirada. PTX para arquitecturas retiradas no tiene JIT en 13.x.
- **Backward compatibility**: apps 12.x sobre drivers nuevos con su runtime 12.x presente.
- **Minor version compatibility (MVC)**: apps 13.x pueden correr sobre R580 (CUDA 13.0) con
  limitaciones; no habilitan features nuevas.
- **Forward compatibility**: solo paquetes de data center; no existe para GeForce.
- **CUDA 13.5 ↔ R620**: `Proposed`; requiere archivar las notas de release (ADR-0006).

No se usa la expresión "CUDA máximo".

## 4. Frameworks

Esquema obligatorio por release, generado en CI:

| Campo | Origen |
|---|---|
| Versión | Metadatos del wheel o paquete |
| Python | `Requires-Python` o metadatos Arch |
| CUDA build tag | Nombre del wheel (`+cuXXX`) |
| Arquitecturas SASS | `torch.cuda.get_arch_list()`, `nvcc -arch` del build |
| PTX | Inspección del artefacto |
| Runtime y driver mínimo | Documentación del framework |
| Dependencias | Wheel metadata |
| Licencia | METADATA / `.PKGINFO` |
| Estado | Pruebas ejecutadas |

Anclas verificadas en repos (2026-12-13):

| Framework | Presencia | Licencia | Nota |
|---|---|---|---|
| PyTorch | `python-pytorch` 2.15.0 (Arch) | BSD-3-Clause-Modification | Wheels CUDA vía índice oficial |
| TensorFlow | `tensorflow` 2.22.0 (Arch) | Apache-2.0 | GPU vía wheels `[and-cuda]` |
| JAX | No en Arch | Apache-2.0 | pip; plugin CUDA/ROCm |
| ONNX Runtime | No en Arch | MIT | pip |
| llama.cpp | No en Arch | MIT | paquete propio/AUR |
| vLLM | No en Arch | Apache-2.0 | pip |
| TensorRT | No en Arch | Proprietary | NVIDIA |

Una celda de framework solo pasa a `Verified` con: entrenamiento corto, inferencia, compilación
de extensión propia y registro de VRAM/tiempo. `get_arch_list()` es evidencia parcial.

## 5. AMD, Intel y CPU

| Plataforma | Compute | Licencia | Evidencia |
|---|---|---|---|
| AMD RDNA3/RDNA4 | ROCm/HIP | MIT/BSD por componente | Package Available |
| AMD iGPU | Mesa | MIT | Package Available |
| Intel Arc/iGPU | oneAPI, Level Zero, SYCL | MIT/Apache-2.0 | Package Available |
| CPU | PyTorch/JAX/TF/llama.cpp | FOSS | Verified (CI) |

## 6. Paquetes de referencia (Arch x86_64, 2026-12-13)

| Paquete | Versión | Licencia | Depends | Provides / Replaces / Conflicts | Flag |
|---|---|---|---|---|---|
| `nvidia-open-dkms` | 620.85.02-1 | MIT AND GPL-2.0-only | `dkms`, `nvidia-utils=620.85.02` | `NVIDIA-MODULE`, `nvidia-dkms`, `nvidia-open` / `nvidia-dkms` / `NVIDIA-MODULE`, `nvidia-open` | 2026-12-05 |
| `nvidia-open` | 620.85.02-3 | MIT AND GPL-2.0-only | `libglvnd`, `linux`, `nvidia-utils=620.85.02` | `NVIDIA-MODULE` / `nvidia<=580.119.02-2` / `nvidia` | 2026-12-05 |
| `nvidia-open-lts` | 1:620.85.02-2 | MIT AND GPL-2.0-only | `libglvnd`, `linux-lts`, `nvidia-utils=620.85.02` | `NVIDIA-MODULE` / `nvidia-lts<=1:580.119.02-3` / `nvidia-lts` | N/A |
| `nvidia-utils` | 620.85.02-1 | LicenseRef-NVIDIA-Driver-License-Agreement | `egl-gbm`, `egl-wayland`, `egl-wayland2`, `egl-x11`, `libglvnd` | `nvidia-libgl`, `opengl-driver`, `vulkan-driver` / `nvidia-libgl` / `nvidia-libgl` | 2026-12-05 |
| `nvidia-settings` | 620.85.02-1 | GPL-2.0-only | `gtk3`, `jansson`, `libvdpau`, `libxv`, `nvidia-utils` | N/A |: |

Notas verificadas:

- `nvidia-open` y `nvidia-open-dkms` se excluyen mutuamente (conflicto directo y reverso).
- `nvidia-open-lts` es la variante para `linux-lts`.
- `nvidia-utils` es un paquete split que produce `nvidia-open-dkms` y `opencl-nvidia`.
- `nvidia-settings` tiene licencia GPL pero su cierre es `Mixed` por depender de `nvidia-utils`.

## 7. Limitaciones conocidas

- Módulo abierto: inicialización más lenta, S3/S4/RTD3 más lentos, consumo marginal mayor,
  RTD3 solo Ampere+.
- Blackwell exige módulo abierto; no hay propietario.
- Un sistema mixto Blackwell + pre-Turing no tiene stack.
- Los frameworks deben validar arquitecturas por wheel; la matriz se regenera, no se asume.
- Ninguna combinación NVIDIA está `Hardware Tested` en el proyecto.

## 8. Matriz de hardware físico

| ID | Equipo | BIOS/UEFI | GPU Intel UHD 620 | GPU NVIDIA MX150 | Kernel probado | Arranque | Escritorio live | Instalador | Instalación | Estado |
|---|---|---|---|---|---|---|---|---|---|---|
| HW-001 | Lenovo ThinkPad T480s | PASS físico (USB directa y Ventoy); modo de firmware no documentado | Pendiente de confirmar con `lspci -nnk` | Pendiente de confirmar; no asumir presencia | 7.3.8-arch1-1 (ISO corregida) | PASS — initramfs cargado; USB directa y Ventoy | PASS — KDE Plasma con tema Zankouria; idioma inglés | No probado | No probada | VALIDATED (física, 2026-12-14) |

Validación física registrada el **2026-12-14** con la ISO corregida
`zankouria-linux-0.1.0-x86_64.iso` (SHA-256
`0c1f272493c7e33fca4d78383727c2bcb7392da3a85407954304679a0197c122`, UUID
`2026-12-14-20-10-28-00`, archiso `92-1`, commit de referencia
`e3d06472601ccbe6f137d732809233c63dd74667`):

- ThinkPad T480s, USB grabada directamente: **PASS**.
- ThinkPad T480s, Ventoy: **PASS**.
- Carga de initramfs y entrada al escritorio KDE Plasma: **PASS**.
- Tema visual de Zankouria aplicado correctamente.
- Idioma predeterminado observado: inglés; se mantiene así.

La validación aplica exclusivamente a la unidad ThinkPad T480s probada; no afirma
compatibilidad universal con equipos UEFI ni con otros ThinkPad. No están documentados la
versión exacta de Ventoy, el modo de firmware utilizado ni el estado de Secure Boot, ni la GPU
mediante `lspci -nnk`.

El estado no implica compatibilidad universal. La GPU Intel y la MX150 se registran por
separado; cualquier declaración de soporte exige evidencia física del equipo. QEMU no
certifica hardware y la prueba física no sustituye las pruebas virtualizadas.

Estado de validación en QEMU (2026-12-14): **BIOS QEMU PASS** (normal y serial-debug),
**UEFI QEMU CD-ROM PASS** y **UEFI QEMU USB emulado PASS**, todos hasta el entorno live con
SDDM/KWin activos. La captura del escritorio KDE de la ISO corregida en QEMU/OVMF está en
`docs/assets/screenshots/zk040-qemu-kde-desktop.png`.

Esta evidencia corresponde a la ISO histórica experimental `0c1f2724…` y a la ISO experimental
de referencia `8890e149…` (matriz QEMU 4/4 Archinstall/Calamares sobre ISO no pública). La
validación física Live inicial reportó Bluetooth FAIL y Firefox ausente, corregidos en la rama
integrada pendiente de rebuild/revalidación; no constituye validación física completa en
hardware ni release 0.1 (C-01 NO-GO).

## Relación con otros documentos

- Estrategia y limitaciones por fabricante: [GPU_SUPPORT.md](GPU_SUPPORT.md)
- Reglas de flavors, Nouveau y ciclo de vida: [NVIDIA_SUPPORT.md](NVIDIA_SUPPORT.md)
- Paquetes, hooks y recuperación: [NVIDIA_DRIVER_ARCHITECTURE.md](NVIDIA_DRIVER_ARCHITECTURE.md)
- Decisiones y criterios de aceptación: [DECISIONS.md](DECISIONS.md)

## Referencias

- README driver 580: https://download.nvidia.com/XFree86/Linux-x86_64/580.159.03/README/kernel_open.html
- CUDA release notes: https://docs.nvidia.com/cuda/cuda-toolkit-release-notes/
- CUDA compatibility: https://docs.nvidia.com/deploy/cuda-compatibility/
- Paquetes Arch: https://archlinux.org/packages/extra/x86_64/
