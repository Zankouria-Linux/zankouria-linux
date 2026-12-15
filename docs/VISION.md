# Visión

## Propósito

Zankouria Linux existe para ofrecer una estación de trabajo de AI/ML que no obligue al usuario a
improvisar la integración entre sistema operativo, drivers, runtimes de cómputo y entornos
de Python. La especialización es el desarrollo de AI/ML; el desarrollo de software general,
la productividad y el gaming son capacidades secundarias que deben funcionar sin degradar
la principal.

## Audiencia

| Perfil | Necesidad principal |
|---|---|
| Investigadores y estudiantes | Entornos reproducibles, Jupyter, GPU cuando exista |
| Ingenieros ML | PyTorch/JAX, serving, profiling, datos |
| Desarrolladores | Toolchain, contenedores, depuración |
| Usuarios de escritorio | Sistema coherente, Wayland, actualizaciones previsibles |
| Jugadores | Vulkan, Wine/Proton, herramientas de rendimiento |

## Principios

1. **FOSS first**: el núcleo y las herramientas propias son software libre.
2. **Transparencia de licencias**: lo propietario se declara, se inventaría y no se disfraza.
3. **Evidencia antes que promesa**: cada combinación de hardware tiene nivel de evidencia.
4. **Estabilidad operativa**: las actualizaciones de kernel, driver y frameworks se prueban
   antes de promoverse.
5. **Modularidad**: repositorios y perfiles independientes; instalar gaming no instala CUDA.
6. **Reproducibilidad**: builds en chroot limpio, artefactos firmados y trazables.
7. **Mantenibilidad**: no se forkëa upstream sin necesidad demostrable.
8. **Sin lock-in**: estándares abiertos, herramientas reemplazables.

## No-objetivos

- No competir con Ubuntu o Fedora en cobertura masiva de hardware durante la fase 0.x.
- No mantener un kernel propio antes de la versión 1.0.
- No reemplazar `pacman` ni el sistema de paquetes de Arch.
- No redistribuir binarios propietarios sin base legal verificada.
- No prometer compatibilidad de juegos comerciales ni de hardware no probado.
- No ofrecer soporte de plataformas de 32 bits ni arquitecturas distintas de x86_64.

## Criterios de éxito

| Horizonte | Criterio |
|---|---|
| Documentación | Documentos y ADRs coherentes; 18 ADRs (13 aprobadas, 5 pendientes con criterio de cierre) |
| 0.1 | ISO reproducible que arranca en QEMU UEFI y BIOS e instala sin red |
| 0.2 | Toolchain de desarrollo instalable por perfil |
| 0.3 | PyTorch/JAX CPU funcionando desde plantilla |
| 0.4 | AMD, Intel y NVIDIA (open y legacy 580) con niveles de evidencia explícitos |
| 1.0 | Repositorios estables, snapshots medidos, gobernanza publicada |

Los criterios no se consideran cumplidos hasta que exista evidencia ejecutada y registrada
en [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md) o en los informes de CI.
