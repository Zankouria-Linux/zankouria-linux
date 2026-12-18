# Soporte NVIDIA

## Posición oficial

NVIDIA es proveedor de primera clase. Se usan los componentes oficiales del fabricante:
módulos de kernel (abiertos o propietarios según la GPU), userspace de NVIDIA y firmware GSP.
Zankouria no reimplementa el driver ni lo patchea.

El soporte se declara por niveles de evidencia, nunca por disponibilidad de paquete. La matriz
completa vive en [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md).

## Flavors de kernel

Fuente: NVIDIA Linux Driver README, capítulo *Open Linux Kernel Modules*
(https://download.nvidia.com/XFree86/Linux-x86_64/580.159.03/README/kernel_open.html).

- El flavor propietario soporta Maxwell, Pascal, Volta, Turing y posteriores **hasta antes de
  Blackwell**.
- El flavor abierto soporta Turing y posteriores; depende de GSP, introducido en Turing.
- Blackwell y posteriores **solo** funcionan con módulos abiertos.
- Los dos flavors son mutuamente excluyentes: no pueden coexistir en el kernel ni en el
  sistema de archivos.
- El userspace es idéntico en ambos flavors.

```mermaid
flowchart TB
    G["GPU NVIDIA"] --> Q{"¿Blackwell o posterior?"}
    Q -->|"Sí"| O["Módulo abierto (obligatorio)"]
    Q -->|"No"| P{"¿Pre-Turing?"}
    P -->|"Sí"| R["Módulo propietario"]
    P -->|"No"| S["Módulo abierto (recomendado)"]
    O --> U["Userspace NVIDIA (propietario)"]
    R --> U
    S --> U
    U --> C["CUDA / Vulkan / OpenGL"]
```

## Limitaciones conocidas del módulo abierto

Documentadas por NVIDIA, no inferidas:

- Inicialización de GPU más lenta; mitigable con `nvidia-persistenced`.
- Latencias mayores al entrar y salir de S3, S4 y RTD3.
- Consumo marginalmente mayor en algunos escenarios.
- RTD3 solo en Ampere y posteriores.

Se documentan en esta guía y en [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md); `zankouria doctor` solo
muestra la detección de GPU/driver por sysfs (y, si hay GPU NVIDIA, que la integración oficial
no está incluida en 0.1), sin validar el driver propietario.

## Selección de flavor y rama

Reglas de [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md). La detección automática versionada por PCI
ID (`zankouria-nvidia-detect`) es trabajo futuro no implementado en main; la CLI actual
(`zankouria gpu info`, `zankouria doctor`) solo identifica GPU/driver por sysfs:

1. Una GPU Blackwell o posterior fuerza módulo abierto.
2. Un sistema con pre-Turing y sin Blackwell puede usar la rama propietaria 580 como stack
   común, aunque tenga GPUs Turing o Ada.
3. Blackwell mezclada con Maxwell, Pascal o Volta no tiene stack compatible.
4. Kepler y anteriores quedan fuera de soporte.
5. El userspace debe coincidir exactamente con la versión del módulo.

La detección no usa nombres comerciales: usa PCI ID, familia y la lista de productos soportados
del driver, con base versionada y hash.

## Nouveau y NVK

Nouveau y Mesa NVK son la alternativa FOSS. Se mantienen en el kernel y en Mesa, y son la
ruta de recuperación cuando el driver oficial falla o no está instalado.

No son equivalentes al driver oficial: no ofrecen CUDA, su rendimiento y gestión de energía
varían por generación y no se declaran soportados para cargas de cómputo. El reclocking se
documenta por generación; no se hacen afirmaciones generales.

## GPU mixtas

Un solo stack NVIDIA por máquina. La intersección de ramas y flavors se calcula sobre todas
las GPU presentes. Tabla de combinaciones en [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md).

NVIDIA + AMD o Intel: dos stacks independientes; PRIME/offload. No es una configuración
"mixta NVIDIA" a efectos de módulos.

## Licencias

| Componente | Licencia | Clase |
|---|---|---|
| Módulos de kernel abiertos | MIT AND GPL-2.0-only | FOSS |
| Módulos de kernel propietarios | NVIDIA | Proprietary |
| Userspace (`nvidia-utils`) | LicenseRef-NVIDIA-Driver-License-Agreement | Proprietary |
| `nvidia-settings` | GPL-2.0-only | FOSS (cierre Mixed) |
| CUDA Toolkit | LicenseRef-NVIDIA-CUDA | Proprietary |
| cuDNN | LicenseRef-NVIDIA-cuDNN | Proprietary |
| NCCL | BSD-3-Clause | FOSS |
| `nvidia-container-toolkit` | Apache-2.0 | FOSS |

El driver completo no es software libre. El add-on `nvidia-gpu-compute` declara componentes
`Mixed`/`Proprietary` y exige consentimiento explícito en la CLI (`zankouria profile plan/install`);
no se activa automáticamente ni instala drivers. Ver [FOSS_POLICY.md](FOSS_POLICY.md) y
`zankouria-packages/profiles/docs/ARCHITECTURE.md`.

## Ciclo de vida

- La rama actual (R620 al momento de esta documentación) se sigue con snapshots propios.
- La rama 580 es la última que soporta Maxwell, Pascal y Volta. Su fecha de fin de soporte
  por categoría de producto está **pendiente de verificar** (ADR-0014).
- Kepler (470 y anteriores) no se soporta.
- Cuando una rama deje de recibir actualizaciones de seguridad, Zankouria la marca `Deprecated`
  durante un periodo de aviso de seis meses y después la retira de `stable`.

## Referencias

- README del driver 580: https://download.nvidia.com/XFree86/Linux-x86_64/580.159.03/README/kernel_open.html
- Repositorio de módulos abiertos: https://github.com/NVIDIA/open-gpu-kernel-modules
- Driver de data center: https://docs.nvidia.com/datacenter/tesla/driver-installation-guide/
- Nouveau: https://nouveau.freedesktop.org/
- NVK: https://docs.mesa3d.org/drivers/nvk.html
