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
física. RDNA4 (gfx1201) requiere wheels y versiones recientes; `zankouria doctor` compara el gfx de
`rocminfo` con `torch.cuda.get_arch_list()`.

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
- `zankouria doctor` informa los backends disponibles y no falla si no hay GPU.

## Gráficos híbridos

| Caso | Estrategia |
|---|---|
| iGPU + dGPU NVIDIA | iGPU para escritorio, dGPU con PRIME/offload |
| iGPU + dGPU AMD | amdgpu maneja ambas; offload por `DRI_PRIME` |
| NVIDIA + AMD dedicadas | dos stacks; selección por variable de entorno |
| Multi-GPU NVIDIA | un único stack; intersección de ramas |

## Passthrough y virtualización

VFIO es posible con IOMMU habilitado. No se certifica ninguna combinación. La documentación
describe requisitos y límites, y `zankouria doctor` reporta IOMMU y grupos.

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
- Informe: `zankouria report --hardware` con datos personales eliminados.
