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
| Commits | 40 |
| Archivos versionados | 149 |
| Paquetes propios | 6 |
| ADRs | 15: 10 Approved, 5 Pending |
| Referencias al identificador anterior | 0 |
| Pruebas unitarias | 27, pasan |
| Prueba de integración | Instalar, ejecutar, eliminar, reinstalar: pasa |
| ISO | `zankouria-linux-0.1.0-x86_64.iso` |
| SHA-256 | `8e3f80f6df6e8a5483ff8e64377aabe9d3de79f3a5138e78556ecde75f11085a` |
| BIOS QEMU | 7/7 Passed |
| UEFI QEMU | Blocked |
| Instalación a disco | Not Tested |
| CI remota | Nunca ejecutada |

## Evidencia ejecutada

- `python3 -m unittest discover -s tests/unit`: 27 pruebas, exit 0.
- `tests/integration/run.sh`: instalación, ejecución, eliminación y reinstalación, exit 0.
- `scripts/test-iso.sh`: 7/7 Passed en QEMU BIOS con KVM.
- Capturas reales en `docs/screenshots/`: escritorio, Dolphin, Konsole, Ajustes y notificación.
- Búsqueda del identificador provisional en archivos versionados: 0 resultados.
- `out/repo/x86_64/zankouria.db.tar.zst` con firmas de paquetes y base de datos.
- La ISO final no tiene firma criptográfica propia; solo checksum.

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

## Inconsistencias entre documentación e implementación

1. `ROADMAP.md` sitúa Calamares en 0.1. No está empaquetado ni probado.
2. `ARCHITECTURE.md` describe componentes AI/GPU como parte del sistema. No existen paquetes.
3. `PROJECT_GOALS.md` mantiene estados de objetivos anteriores a la ISO final.
4. `README.md` presenta el proyecto como documentación completada, pero la gobernanza no existe.
5. `KDE_THEME.md` describe el Global Theme como disponible. El selector sigue mostrando Breeze.
6. `IMPLEMENTATION_STATUS.md` anterior no incluía el estado UEFI/instalador con esta precisión.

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

## Conclusión

El proyecto tiene una base técnica real y una identidad coherente. El siguiente cuello de
botella no es el branding: es convertir el live en un sistema instalable y verificable.
Las tareas P0 son UEFI, instalación automatizada y primer arranque. El resto del backlog
está en [TASK_BACKLOG.md](TASK_BACKLOG.md) y los hitos en [MILESTONES.md](MILESTONES.md).
