# Estado del proyecto

Última auditoría: 2026-12-14. Rama: `feature/zankouria-rebrand`.
Fuentes: workspace, Git, pruebas ejecutadas, ISO construida, capturas y grafo de código.

## Resumen ejecutivo

Zankouria Linux existe como alfa interno arrancable en BIOS, con identidad propia,
seis paquetes firmados con clave de desarrollo, repositorio local, CLI funcional, KDE Plasma
con tema oscuro verificado y documentación fundacional. No es una distribución instalable
validada: UEFI está bloqueado, el instalador Calamares no está empaquetado, la instalación a
disco no se probó y no hay stack AI/ML, GPU ni gaming implementado.

| Indicador | Valor |
|---|---|
| Commits | 43 |
| Archivos versionados | 149 |
| Paquetes propios | 6 |
| ADRs | 17: 12 Approved, 5 Pending |
| Referencias al identificador anterior | 0 en contenido y nombres tracked |
| Pruebas unitarias | 27, pasan |
| Prueba de integración | Instalar, ejecutar, eliminar, reinstalar: pasa |
| ISO | `zankouria-linux-0.1.0-x86_64.iso` |
| SHA-256 | `8e3f80f6df6e8a5483ff8e64377aabe9d3de79f3a5138e78556ecde75f11085a` |
| BIOS QEMU | 7/7 Passed |
| UEFI QEMU | Blocked |
| Instalación a disco | Not Tested |
| CI remota | Nunca ejecutada |
| Separación de repositorios | Delegada a otro agente; no ejecutada |

## Evidencia ejecutada

- `python3 -m unittest discover -s tests/unit` (en `zankouria-packages`): 27 pruebas, exit 0.
- `tests/integration/run.sh`: instalación, ejecución, eliminación y reinstalación, exit 0.
- `scripts/test-iso.sh`: 7/7 Passed en QEMU BIOS con KVM.
- Capturas reales en `docs/screenshots/`: escritorio, Dolphin, Konsole, Ajustes y notificación.
- Búsqueda del identificador provisional en archivos versionados: 0 resultados.
- `out/repo/x86_64/zankouria.db.tar.zst` con firmas de paquetes y base de datos.
- La ISO final no tiene firma criptográfica propia; solo checksum.


## Arquitectura objetivo de repositorios

El propietario encargó a otro agente separar y publicar tres repositorios. Este workspace sigue
siendo un monorepo; no se crearon remotos ni ramas. La planificación asume el destino.

| Repositorio | Responsabilidad | Estado |
|---|---|---|
| `zankouria-linux` | ISO, instalador, arranque, release, docs de arquitectura, pruebas de sistema, CI de integración | Objetivo; no separado |
| `zankouria-packages` | PKGBUILDs, fuentes, claves, repo, snapshots, SBOM, CI de paquetes | Objetivo; no separado |
| `zankouria-branding` | Activos, tema KDE, wallpapers, SDDM, paquetes de marca, docs visuales | Objetivo; no separado |

Contrato: branding publica paquetes de marca en el feed de packages; packages publica un
snapshot firmado con manifiesto; linux fija el snapshot y construye la ISO. ZK-006 verificará
el estado después de la separación y ZK-007 definirá el manifiesto.

El workspace tenía 43 commits en el momento de la auditoría. La separación puede reescribir
historia o rutas; por eso el estado no se considera válido hasta ejecutar ZK-006.


## Cobertura real de las pruebas

### BIOS 7/7

La prueba `tests/boot/README.md` y `scripts/test-iso.py` verifican exactamente:

1. Arranque live por consola serie.
2. `zankouria --version`.
3. `zankouria doctor` imprime estado.
4. `sddm` está activo.
5. `kwin_wayland` está presente.
6. `zankouria-base` está instalado por pacman.
7. El repositorio Zankouria resuelve.

No cubren: instalación a disco, primer arranque instalado, UEFI, audio, red externa, rendimiento,
GPU, Secure Boot ni Calamares. Las capturas de KDE se obtuvieron aparte, con `spectacle`, y no
forman parte del script de arranque.

### 27 pruebas unitarias

| Clase | Casos | Qué cubre |
|---|---|---|
| TestUtil | 6 | Lectura, os-release, ejecución, timeout, tamaños |
| TestSystem | 6 | CPU, memoria, sesión, pacman, GPUs, collect |
| TestRepo | 2 | parseo de pacman.conf y resumen de repo |
| TestDoctor | 5 | firmware, estados, formato, reporte |
| TestGPU | 2 | resumen con y sin NVIDIA |
| TestCLI | 6 | comandos, parser y despacho |

No cubren scripts de build, PKGBUILDs, ISO, Plasma, red, instalación ni porcentaje de cobertura.
`make test-coverage` existe y CI lo ejecuta, pero `coverage` no está instalado localmente y no
se midió el porcentaje. El test de integración es aparte y cubre instalar, ejecutar, eliminar y
reinstalar base y CLI.

### Identidad

Comprobación ampliada sobre el árbol rastreado:

```bash
git grep -anIi '<identificador-anterior>'       # 0 resultados, incluye binarios
git ls-files | grep -i '<identificador-anterior>' # 0 resultados
find out -iname '*<identificador-anterior>*'    # 0 resultados
```

El historial de Git conserva commits anteriores; el árbol actual no contiene el identificador.
La comprobación debe repetirse en los tres repositorios tras la separación.

## Componentes

| Componente | Estado | Evidencia |
|---|---|---|
| Estructura del proyecto | COMPLETED | Makefile, paquetes, scripts, docs, tests |
| Rebranding textual | COMPLETED | 0 referencias al identificador anterior |
| Identidad visual | COMPLETED | SVG, 36 PNG, paleta y capturas |
| `zankouria-base` | COMPLETED | Paquete construido e instalado en live |
| `zankouria-cli` | COMPLETED | 5 comandos; 27 pruebas |
| `zankouria-branding` | COMPLETED | Iconos, SDDM y logos |
| `zankouria-wallpapers` | COMPLETED | 9 imágenes y metadata |
| `zankouria-kde-theme` | PARTIAL | Tema oscuro verificado; Global Theme no se aplica |
| `zankouria-keyring` | PARTIAL | Solo clave de desarrollo |
| Repositorio local | PARTIAL | Firma dev; sin hosting ni mirrors |
| ISO BIOS | COMPLETED | 7/7 Passed |
| ISO UEFI | BLOCKED | OVMF no carga la ESP híbrida |
| Instalador | PARTIAL | `archinstall` incluido; sin prueba de instalación |
| Calamares | NOT STARTED | Configuración existe; paquete no |
| Primer arranque instalado | NOT STARTED | Sin prueba |
| Sistema base instalado | NEEDS VALIDATION | Solo live |
| Seguridad de producción | NOT STARTED | Sin claves, SBOM, Secure Boot ni escaneo |
| Snapshots | NOT STARTED | ADR-0008 pendiente |
| AI/ML | NOT STARTED | Sin paquetes ni perfiles |
| GPU AMD/Intel | NOT STARTED | Solo documentación |
| NVIDIA | NOT STARTED | Solo documentación y detección informativa |
| Gaming | NOT STARTED | Sin paquetes |
| Gobernanza | NOT STARTED | Sin CONTRIBUTING, GOVERNANCE ni CoC |
| Separación de repositorios | BLOCKED | Delegada a otro agente; ZK-006 pendiente |
| CI/CD | NEEDS VALIDATION | Workflow existe; no se ejecutó |
| Reproducibilidad | NOT STARTED | Sin `makerepropkg` ni artefacto reproducible |
| Documentación fundacional | COMPLETED | 26 documentos en `docs/` |

## ADRs

| ADR | Decisión | Estado | Implementación |
|---|---|---|---|
| 0001 | Base Arch | Approved | Base funcional |
| 0002 | Repositorios por función | Approved | Parcial: solo repo local |
| 0003 | Clasificación por cierre | Approved | No automatizada |
| 0004 | Integración NVIDIA | Approved | No implementada |
| 0005 | Stack único por máquina | Approved | No implementada |
| 0006 | CUDA y Python | Approved | No implementada |
| 0007 | DKMS y doble kernel | Approved | No implementada |
| 0008 | Snapshots y canales | Pending | No medido |
| 0009 | Detección GPU | Pending | Detección básica por sysfs |
| 0010 | Divulgación y consentimiento | Pending | No implementado |
| 0011 | Frameworks AI/ML | Approved | No implementado |
| 0012 | Certificación de hardware | Approved | No implementado |
| 0013 | Recuperación | Pending | No implementado |
| 0014 | Ciclo de vida legacy | Pending | No implementado |
| 0015 | Identidad Zankouria | Approved | Completado |
| 0016 | Separación de repositorios | Approved | Delegada; ZK-006 |
| 0017 | Alcance de 0.1 | Approved | Definido en MILESTONES |

## Inconsistencias entre documentación e implementación

1. `ROADMAP.md` sitúa Calamares en 0.1. No está empaquetado ni probado.
2. `ARCHITECTURE.md` describe componentes AI/GPU como parte del sistema. No existen paquetes.
3. `PROJECT_GOALS.md` mantiene estados de objetivos anteriores a la ISO final.
4. `README.md` presenta el proyecto como documentación completada, pero la gobernanza no existe.
5. `KDE_THEME.md` describe el Global Theme como disponible. El selector sigue mostrando Breeze.
6. `IMPLEMENTATION_STATUS.md` anterior no incluía el estado UEFI/instalador con esta precisión.
7. El monorepo actual no coincide con la arquitectura objetivo de tres repositorios.

El código y las pruebas ejecutadas son la evidencia usada para este estado, no las afirmaciones
de los documentos.

## Progreso por subsistema

El porcentaje es una estimación de alcance implementado y probado, no una media de líneas.

| Subsistema | Progreso | Cálculo |
|---|---|---|
| Fundación y rebranding | 75% | Estructura, docs y assets completos; falta gobernanza, remoto y lint |
| Base | 50% | Live funcional; sistema instalado sin validar |
| Empaquetado | 45% | 6 paquetes; sin chroot limpio, SBOM ni reproducibilidad |
| Repositorios | 30% | Repo local firmado; sin hosting, mirrors ni snapshots |
| ISO e instalador | 45% | BIOS 7/7; UEFI bloqueado; sin instalación probada |
| KDE y branding | 70% | Tema oscuro verificado; SDDM, iconos y Global Theme pendientes |
| CLI | 55% | 5 comandos y tests; falta `env`, `gpu detect` y repo real |
| Desarrollo | 0% | Sin perfil ni toolchain |
| AI/ML | 0% | Sin paquetes ni plantillas |
| GPU | 5% | Detección informativa; sin runtimes |
| Gaming | 0% | Sin paquetes |
| Seguridad | 20% | Firma dev; sin claves de producción, SBOM ni Secure Boot |
| CI/CD | 15% | Workflow escrito; nunca ejecutado |
| Comunidad | 10% | Documentación técnica; sin gobernanza pública |
| **Global ponderado** | **30%** | Media ponderada por milestones M0-M11 |


## Criterios de Zankouria 0.1

0.1 incluye M0-M4 y excluye AI/ML, GPU y gaming. Los criterios verificables están en
[MILESTONES.md](MILESTONES.md): BIOS/UEFI, instalación automatizada, primer arranque, keyring y
repo firmados, reproducibilidad, pruebas, CI y recuperación documentada. Mientras UEFI o la
instalación no estén verdes, 0.1 no se publica como soportada.

## Conclusión

El proyecto tiene una base técnica real y una identidad coherente. El siguiente cuello de
botella no es el branding: es convertir el live en un sistema instalable y verificable.
Las tareas P0 son UEFI, instalación automatizada y primer arranque. El resto del backlog
está en [TASK_BACKLOG.md](TASK_BACKLOG.md) y los hitos en [MILESTONES.md](MILESTONES.md).
