# Política de paquetes

## Origen de los paquetes

| Origen | Admisión | Mantenimiento |
|---|---|---|
| Zankouria propio | Auditoría completa y build en chroot | Zankouria |
| Arch upstream | Gates automáticos + revisión si es sensible | Arch |
| AUR / terceros | No es fuente de producción | Usuario |

AUR y repositorios de otras distribuciones se usan como referencia técnica, nunca como
dependencia de build o runtime.

## Gates de admisión

Se audita el cierre de los perfiles soportados, no los 15.000 paquetes de Arch.

Automático, para todo el cierre:

- Firma de Arch verificada.
- Campo `license` no vacío y parseable como expresión SPDX.
- `source` presente.
- Sin scripts `install` que descarguen binarios.
- `maintainer` no vacío.
- No marcado como out-of-date más de 90 días sin respuesta.
- No incluido en la blocklist del proyecto.

Revisión humana obligatoria cuando el paquete pertenece al conjunto sensible: kernel, glibc,
systemd, pacman, bootloaders, python, `nvidia*`, `cuda*`, `cudnn*`.

Blocklist: software propietario no relacionado con la integración NVIDIA, telemetría activada
por defecto y paquetes que descargan componentes propietarios en post-install.

## Versionado y dependencias

- Los metapaquetes Zankouria fijan versiones exactas (`=X`) de sus dependencias críticas.
- CI consulta la API de Arch y regenera los `depends=` en cada release; no hay pines escritos
  a mano en la documentación.
- En el diseño futuro de metas NVIDIA (no implementados en main), los `provides` y `conflicts`
  propios se limitan a los necesarios (`zankouria-nvidia-driver`).
- Los virtuales de upstream no se replican ni se modifican.

## Paquetes marcados out-of-date

Una marca es señal de revisión, no prueba de inseguridad.

| Situación | Acción | Plazo |
|---|---|---|
| Flag nuevo | Alerta y triaje | 5 días hábiles |
| Flag + CVE aplicable | Bloqueo de promoción | inmediato |
| Flag >90 días sin respuesta | Bloqueo de promoción | revisión de mantenedor |
| Flag + regresión CI | Bloqueo | inmediato |
| Flag sin impacto | Se documenta y se promueve | N/A |

El umbral de 90 días mide salud de mantenimiento, no seguridad. Cada release publica el estado
de flags de su cierre (`zankouria repo status`).

## Nombres y estructura

- Paquetes Zankouria: prefijo `zankouria-`.
- Metapaquetes sin contenido propio; solo dependencias y configuración.
- Un paquete declara una responsabilidad; no se mezclan driver, compute y frameworks.
- Los paquetes de terceros conservan su nombre upstream.

## Rebuild y transiciones

| Evento | Efecto |
|---|---|
| Nuevo kernel | Rebuild DKMS y validación de initramfs |
| Nueva versión NVIDIA | Rebuild de metas, pin de userspace, gate de CI |
| Cambio de Python | Rebuild de paquetes Zankouria que lo usen |
| Cambio de licencia | Re-auditoría y posible bloqueo |
| Retirada upstream | Sustitución documentada o deprecación |

## Deprecación

1. Aviso en documentación y changelog.
2. Periodo de convivencia de seis meses cuando sea técnicamente posible.
3. Retirada de `stable`; el paquete queda en el snapshot histórico.
4. Registro de la decisión en [DECISIONS.md](DECISIONS.md).

## Seguridad

- Avisos de seguridad con referencia CVE y versión corregida.
- Los parches de seguridad se promueven sin esperar al soak completo cuando el riesgo lo
  justifica, con registro de la excepción.
- Un paquete con CVE crítico sin parche no se publica en una release nueva.

## Pruebas mínimas por paquete

1. Instalación y desinstalación en chroot limpio.
2. Resolución de dependencias y conflictos.
3. Auditoría de licencias del cierre.
4. SBOM generado (objetivo; `license-audit` es tooling experimental presente en packages main,
   sin formato definitivo aprobado ni gate de release activo; L-14 abierto).
5. Prueba funcional específica cuando exista.

Ver [REPOSITORY_POLICY.md](REPOSITORY_POLICY.md) para publicación y
[LICENSE_POLICY.md](LICENSE_POLICY.md) para la auditoría.
