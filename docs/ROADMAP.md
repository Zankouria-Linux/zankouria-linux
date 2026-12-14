# Roadmap

## Fases

| Fase | Alcance | Dependencias | Riesgo principal |
|---|---|---|---|
| 0 | Documentación fundacional | — | Inconsistencias entre documentos |
| 0.1 | Base, branding, repo firmado, CLI, ISO, Calamares | ADR-0001/0002 | `mkarchiso` y Calamares propio |
| 0.2 | Workstation de desarrollo | 0.1 | Toolchain reproducibles |
| 0.3 | AI/ML CPU | 0.2 | Wheels y ABI de Python |
| 0.4 | GPU AMD/Intel/NVIDIA | 0.3 | Hardware físico ausente |
| 0.5 | Gaming FOSS | 0.4 | Wayland y drivers |
| 0.6 | Aceleración AI/ML y serving | 0.4 | Matriz de frameworks |
| 1.0 | Estable y gobernanza | 0.6 | Sostenibilidad y soporte |

## Zankouria 0.1 — Base

Entregables:

1. `zankouria-base`: `os-release`, `/etc/zankouria/`, defaults.
2. Branding: logo, tema, wallpapers con licencia.
3. `zankouria-keyring`: clave pública y rotación documentada.
4. Repositorio binario firmado `core` + `system`.
5. CLI `zankouria`: `doctor`, `gpu info`, `repo status`.
6. Perfil `mkarchiso` con Calamares propio.
7. ISO UEFI/BIOS reproducible.
8. Pruebas en QEMU: arranque, instalación offline, primer boot.

Criterios de aceptación:

- ISO arranca en OVMF y SeaBIOS.
- Instalación completa sin red.
- `pacman -S zankouria-base` desde el repo Zankouria en chroot limpio.
- Firma verificada; SBOM de los paquetes propios.
- `zankouria doctor` sin errores en el sistema instalado.

No incluye: NVIDIA, ROCm, snapshots propios, gaming, kernel propio.

## Zankouria 0.2 — Developer workstation

Python, C/C++, Rust, Go, Java, Git, contenedores, depuración, bases de datos.
Aceptación: perfil `dev` instalable y toolchain verificada.

## Zankouria 0.3 — AI/ML CPU

PyTorch, JAX, TensorFlow, scikit-learn, JupyterLab, Hugging Face, llama.cpp.
Aceptación: plantillas `uv` reproducibles y pruebas de entrenamiento e inferencia en CPU.

## Zankouria 0.4 — GPU

AMD (ROCm), Intel (oneAPI/Level Zero), NVIDIA (open y legacy 580 si la licencia lo permite).
Aceptación: detección por PCI ID, instalación sin conflictos, niveles de evidencia actualizados.
Requiere ADR-0005, 0009, 0010, 0014.

## Zankouria 0.5 — Gaming

Mesa, Vulkan, Wine, DXVK, VKD3D-Proton, Gamescope, MangoHud, GameMode, Lutris, Heroic.
Aceptación: juego FOSS de referencia a 60 fps en hardware probado; límites documentados.

## Zankouria 0.6 — Aceleración

CUDA/ROCm, multi-GPU, serving, cuantización, vLLM. Aceptación: matriz de frameworks verificada
por combinación.

## Zankouria 1.0 — Estable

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

## Pendientes que no bloquean 0.1

| Pendiente | ADR | Criterio de cierre |
|---|---|---|
| Medición de snapshots | 0008 | Informe real de tamaño y retención |
| Formato de DB de detección | 0009 | Generación desde README 620 con hash |
| Texto legal NVIDIA | 0010 | Revisión legal de la Driver License |
| Recuperación E2E | 0013 | Ocho escenarios probados |
| Ciclo de vida 580 | 0014 | Fechas por categoría y permiso de redistribución |

## Próximo milestone inmediato

Documentación (este repositorio) → `zankouria-base` y perfil ISO mínimo → ISO en QEMU → Calamares.
Sin paquetes NVIDIA, sin snapshots propios, sin ISO pública hasta completar las pruebas.

## Referencias

- Arquitectura y flujos: [ARCHITECTURE.md](ARCHITECTURE.md)
- Estados y criterios de ADR: [DECISIONS.md](DECISIONS.md)
- Niveles de evidencia: [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md)
