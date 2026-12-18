# Soporte de GPU

## Estrategia

Cada fabricante tiene stack propio, licencias propias y matriz propia. Las tablas completas de
compatibilidad están en [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md); este documento define la
estrategia y los criterios.

Un sistema sin GPU compatible debe seguir siendo útil: el perfil CPU-only es de primera clase.

## AMD

| Componente | Licencia | Papel |
|---|---|---|
| `amdgpu` (kernel) | GPL-2.0 | Driver de kernel y KMS |
| Mesa (`radeonsi`, RADV) | MIT | OpenGL y Vulkan |
| ROCm / HIP | MIT/BSD mayoritario, auditoría por componente | Cómputo |
| `rocm-hip-sdk`, `hip-runtime-amd` | MIT/BSD | Toolchain y runtime |
| `rocclr`, `rocm-opencl` | MIT | OpenCL |
| Firmware `amdgpu` | Binario redistribuible | Requisito de hardware |

Estado: `Package Available` verificado en Arch; funcionalidad por RDNA pendiente de prueba
física. RDNA4 (gfx1201) requiere wheels y versiones recientes; la compatibilidad por arquitectura
debe verificarse manualmente con las herramientas del stack ROCm instalado. La CLI actual
(`zankouria gpu info`, `zankouria doctor`) solo detecta GPU y driver por sysfs; no compara
arquitecturas ROCm, no ejecuta frameworks y no certifica cómputo.

## Intel

| Componente | Licencia | Papel |
|---|---|---|
| `i915` / `xe` | GPL-2.0 | Driver de kernel |
| Mesa (`anv`, `iris`) | MIT | Vulkan y OpenGL |
| `intel-compute-runtime` | MIT | OpenCL y Level Zero |
| `oneAPI` / SYCL | Apache-2.0 / MIT según componente | Cómputo |
| Firmware `i915`/`xe` | Binario redistribuible | Requisito de hardware |

Estado: `Package Available`; sin hardware de prueba en el proyecto. Los wheels XPU de PyTorch
se instalan en venv, no se redistribuyen.

## NVIDIA

Estrategia y limitaciones en [NVIDIA_SUPPORT.md](NVIDIA_SUPPORT.md). Paquetes y recuperación
en [NVIDIA_DRIVER_ARCHITECTURE.md](NVIDIA_DRIVER_ARCHITECTURE.md).

## CPU-only

- PyTorch, JAX, TensorFlow, scikit-learn y llama.cpp en CPU.
- BLAS: OpenBLAS o oneDNN según carga.
- `zankouria doctor` informa la detección de GPU/driver y los manifiestos ICD Vulkan, declara que
  los frameworks AI no están incluidos en Zankouria 0.1 y no falla si no hay GPU.

## Gráficos híbridos

| Caso | Estrategia |
|---|---|
| iGPU + dGPU NVIDIA | iGPU para escritorio, dGPU con PRIME/offload |
| iGPU + dGPU AMD | amdgpu maneja ambas; offload por `DRI_PRIME` |
| NVIDIA + AMD dedicadas | dos stacks; selección por variable de entorno |
| Multi-GPU NVIDIA | un único stack; intersección de ramas |

## Passthrough y virtualización

VFIO es posible con IOMMU habilitado. No se certifica ninguna combinación. La CLI actual no
inspecciona IOMMU ni grupos VFIO; la comprobación se realiza con utilidades del sistema
(p. ej. `lspci -nnk` y sysfs/IOMMU) fuera de `zankouria doctor`.

## Niveles de evidencia

| Nivel | Significado |
|---|---|
| `Package Available` | El artefacto existe y se resuelve |
| `Build Tested` | Compila y se instala en CI |
| `Installation Tested` | Instalación y arranque en VM |
| `Hardware Tested` | Probado en hardware físico |
| `Graphics Verified` | Sesión gráfica, multi-monitor, suspend |
| `Compute Verified` | Framework ejecuta entrenamiento e inferencia |
| `Community Tested` | Dos informes independientes revisados |
| `Experimental` | Funciona parcialmente, sin garantía |
| `Unsupported` | Fuera de alcance |

Ningún nivel se asigna por disponibilidad de paquete. La certificación comunitaria y sus
criterios están en ADR-0012 y en [ROADMAP.md](ROADMAP.md).

## Pruebas por nivel

- Niveles 1-2: contenedores y chroots, sin GPU.
- Niveles 3-4: hardware físico; QEMU no certifica GPU.
- Registro: evidencia en los informes de CI/QEMU/hardware y en la salida de solo lectura de
  `zankouria doctor` y `zankouria gpu info`; no existe un comando `zankouria report --hardware`
  en la CLI actual. El diagnóstico de `doctor` cubre GPU/driver/Vulkan sin certificar cómputo.
