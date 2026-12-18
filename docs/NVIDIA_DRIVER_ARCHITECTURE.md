# Arquitectura del driver NVIDIA

> **Estado: diseño propuesto, no implementado en `main`.** Los paquetes
> `zankouria-nvidia-*`, los comandos propuestos `zankouria-nvidia-detect`,
> `zankouria-nvidia-switch` y `zankouria-nvidia-repair`, los hooks y
> `/var/lib/zankouria/consent/` descritos aquí son trabajo futuro
> (ADR-0004/0007/0010/0013/0014). No existen como paquete ni comando en la CLI actual;
> `zankouria gpu info` y `zankouria doctor` solo detectan GPU/driver por sysfs y no
> validan el driver propietario ni habilitan NVIDIA automáticamente.

## Principio

Zankouria no reempaqueta el driver: compone metapaquetes sobre los paquetes oficiales de Arch y
añade detección, configuración, verificación y recuperación. La redistribución de binarios
NVIDIA no está autorizada hasta verificar la licencia aplicable; ver
[REPOSITORY_POLICY.md](REPOSITORY_POLICY.md).

## Paquetes

| Paquete | Tipo | Depende | Optdepends | Conflictos |
|---|---|---|---|---|
| `zankouria-nvidia-detect` | código MIT | `pciutils` | N/A |: |
| `zankouria-nvidia-driver-open` | meta | `nvidia-open-dkms`, `nvidia-utils`, `dkms` | `nvidia-settings`, `opencl-nvidia`, `lib32-nvidia-utils`, `xorg-server` | `zankouria-nvidia-driver-580` |
| `zankouria-nvidia-driver-580` | meta | `nvidia-580xx-dkms`, `nvidia-580xx-utils`, `dkms` | ídem | `zankouria-nvidia-driver-open`, `nvidia-utils` |
| `zankouria-nvidia-cuda` | meta | `cuda`, `cudnn`, `nccl` | `nvidia-container-toolkit`, `tensorrt` | N/A |
| `zankouria-nvidia-container` | meta | `nvidia-container-toolkit` | N/A |: |

Reglas:

- Solo `provides=zankouria-nvidia-driver` y `conflicts=zankouria-nvidia-driver` se declaran en los metas.
  Los virtuales de Arch (`NVIDIA-MODULE`, `nvidia-dkms`, `nvidia-open`) no se tocan.
- Instalar el driver no instala CUDA. Instalar CUDA no instala frameworks.
- `lib32-nvidia-utils`, `nvidia-settings` y `opencl-nvidia` son opcionales.
- Versiones exactas (`nvidia-utils=X`) fijadas por CI en cada release.

## DKMS frente a módulo precompilado

El sistema usa `nvidia-open-dkms` por defecto. Motivo técnico verificado en los metadatos de
Arch: `nvidia-open` (precompilado para `linux`) y `nvidia-open-lts` (para `linux-lts`)
declaran conflicto mutuo con `nvidia-open-dkms` y entre sí; instalar los tres es imposible.
DKMS cubre ambos kernels con un solo paquete.

Consecuencias:

- Cada actualización de kernel reconstruye el módulo; el fallo de compilación se detecta en
  pre-transacción y no debe dejar el sistema sin driver.
- `linux` y `linux-lts` con headers son obligatorios en el perfil NVIDIA.
- El módulo se firma si Secure Boot está activo (MOK/sbctl).

## Hooks y configuración

| Elemento | Función |
|---|---|
| `/etc/modprobe.d/zankouria-nvidia.conf` | `blacklist nouveau`, parámetros de modo |
| `/etc/modules-load.d/zankouria-nvidia.conf` | carga de `nvidia`, `nvidia_modeset`, `nvidia_uvm`, `nvidia_drm` |
| `nvidia-drm.modeset=1` y `fbdev=1` | KMS para Wayland |
| Hook de initramfs | incluye el módulo en la imagen |
| Hook de verificación | compara versión de userspace y módulo; aborta transacción inconsistente |

La detección del flavor instalado se hace con `modinfo nvidia | grep license`:
`NVIDIA` para propietario, `Dual MIT/GPL` para abierto.

## Transiciones

`zankouria-nvidia-switch <open|580>`:

1. Verifica que todas las GPU presentes admitan el stack destino.
2. Muestra el inventario de licencias que se instalará.
3. Resuelve conflictos y desinstala el stack anterior.
4. Instala el nuevo, regenera initramfs y recarga módulos.
5. Ejecuta verificación de versión y de carga.
6. Si falla, restaura el stack anterior y el initramfs.

Nunca se ejecuta una transición destructiva sin confirmación explícita.

## Instalador (flujo futuro)

1. En el diseño futuro, `zankouria-nvidia-detect` (propuesto, no implementado)
   identificará PCI IDs, familia, rama y flavor.
2. En el trabajo futuro (fuera de 0.1; no integrado en Archinstall 4.5 ni en Calamares
   experimentales actuales), el instalador mostrará recomendación, limitaciones y licencias.
3. El usuario elegirá el add-on `nvidia-gpu-compute` con consentimiento explícito
   (`Mixed`/`Proprietary`); el registro de consentimiento en `/var/lib/zankouria/consent/`
   es parte del diseño futuro.
4. En el diseño futuro, post-install aplicará el meta, blacklist, KMS e initramfs.
5. En el diseño futuro, `zankouria doctor` validará el primer arranque; la CLI actual solo
   detecta GPU/driver por sysfs.

## Recuperación

`zankouria-nvidia-repair` se ejecuta desde TTY, chroot o ISO live. Diagnostica:

| Síntoma | Comprobación | Acción |
|---|---|---|
| Sin módulo | `modinfo nvidia` | Reinstalar stack del snapshot |
| DKMS falló | `dkms status` | Recompilar o cambiar a LTS |
| Mismatch versión | userspace vs módulo | Reinstalar versión exacta |
| Firmware ausente | `dmesg` GSP | Reinstalar `nvidia-utils` |
| Secure Boot | `mokutil --sb-state` | Re-firmar |
| Initramfs | imagen sin módulo | Regenerar |
| Nouveau activo | `lsmod` | Aplicar blacklist |
| Rama incorrecta | DB de detección | Cambiar stack |
| Snapshot dañado | verificación | Snapshot anterior o ISO |
| Sin red | caché/ISO | Repo local del ISO |

Ejecuta en seco por defecto; `--apply` explica cada cambio. No depende de Internet.

## Pruebas

- Compilación DKMS contra `linux` y `linux-lts` en CI.
- Generación y verificación de initramfs.
- Firma de módulo con MOK en VM.
- Detección contra fixtures de PCI IDs.
- Instalación/desinstalación/transición en chroot.
- Niveles de hardware: solo con GPU física; ver [GPU_SUPPORT.md](GPU_SUPPORT.md).

## Decisiones

ADR-0004 (integración), ADR-0005 (mixtas), ADR-0007 (kernels), ADR-0013 (recuperación) en
[DECISIONS.md](DECISIONS.md).
