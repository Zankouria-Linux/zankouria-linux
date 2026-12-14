# Política FOSS

## Alcance

Aplica a todo componente distribuido por Zankouria: paquetes, metapaquetes, scripts, imágenes ISO,
herramientas, documentación, recursos gráficos, modelos y datasets.

## Clases de licencia

| Clase | Definición | Perfil `foss-only` |
|---|---|---|
| `Verified FOSS` | Licencia aprobada por OSI en el paquete y en todo su cierre obligatorio | Permitido |
| `Verified Proprietary` | Licencia propia no libre, verificada y documentada | Bloqueado |
| `Mixed` | Licencia propia libre, con dependencia obligatoria no libre | Bloqueado |
| `Unknown` | Licencia no determinada o metadatos insuficientes | Bloqueado |
| `Rejected` | Licencia incompatible, redistribución prohibida o sin permiso demostrable | Bloqueado |

## Regla recursiva de cierre

La clasificación de un paquete no es la de su licencia propia. Se calcula sobre el cierre de
dependencias obligatorias:

```text
closure(p) = aggregate(own(p), closure(d) para cada d en depends(p))

aggregate:
  Unknown      si own(p) o cualquier closure(d) es Unknown
  Rejected     si own(p) o cualquier closure(d) es Rejected
  Proprietary  si own(p) no es libre
  Mixed        si own(p) es libre y alguna closure(d) no lo es
  FOSS         en el resto
```

Reglas de aplicación:

1. `optdepends` cuentan solo si están instaladas.
2. Las dependencias virtuales se resuelven con el paquete concreto que las satisface.
3. Un metapaquete con licencia propia libre y dependencias propietarias se clasifica `Mixed`.
   Nunca hereda `FOSS`.
4. La clasificación del entorno no se reduce a una palabra: se emite `FOSS-only: sí/no` más
   el inventario de componentes no libres.
5. El cálculo se ejecuta en CI sobre el cierre real y se publica en el SBOM. No se cachea a
   mano.

## Casos verificados

| Componente | Licencia propia | Cierre | Motivo |
|---|---|---|---|
| `nvidia-open-dkms` | MIT AND GPL-2.0-only | Mixed | depende de `nvidia-utils` |
| `nvidia-open` | MIT AND GPL-2.0-only | Mixed | depende de `nvidia-utils` |
| `nvidia-open-lts` | MIT AND GPL-2.0-only | Mixed | depende de `nvidia-utils` |
| `nvidia-utils` | LicenseRef-NVIDIA-Driver-License-Agreement | Proprietary | userspace propietario |
| `nvidia-settings` | GPL-2.0-only | Mixed | depende de `nvidia-utils` |
| `nccl` | BSD-3-Clause | FOSS | N/A |
| `nvidia-container-toolkit` | Apache-2.0 | FOSS | N/A |
| `cuda` | LicenseRef-NVIDIA-CUDA | Proprietary | toolkit propietario |
| `cudnn` | LicenseRef-NVIDIA-cuDNN | Proprietary | biblioteca propietaria |

Los módulos de kernel abiertos no convierten el driver NVIDIA completo en software libre: el
userspace, el firmware GSP y el toolkit tienen licencias propias. Ver
[NVIDIA_SUPPORT.md](NVIDIA_SUPPORT.md) y [PLATFORM_MATRIX.md](PLATFORM_MATRIX.md).

## Perfiles de instalación

| Perfil | Comportamiento |
|---|---|
| `foss-only` | Bloquea `Mixed`, `Verified Proprietary`, `Unknown` y `Rejected`; no instala driver NVIDIA oficial |
| `nvidia-official` | Muestra inventario no libre, exige confirmación registrada y permite driver y compute NVIDIA |

No existe instalación que instale componentes propietarios en silencio.

## Excepción de firmware

`linux-firmware` y los firmware de GPU son binarios redistribuibles sin código fuente
modificable. Zankouria los consume del upstream de Arch y los declara como **excepción de firmware**
en el inventario: no son FOSS, no se presentan como tales y su ausencia se documenta como
causa de hardware no funcional. El perfil `foss-only` los incluye solo si el usuario acepta la
excepción explícitamente; el perfil por defecto los requiere para que WiFi, Bluetooth y GPU
funcionen.

## Modelos y datasets

Se evalúan con la Open Source AI Definition 1.0. Un modelo con pesos descargables pero sin
código de entrenamiento, datos ni permisos de redistribución se clasifica `Verified
Proprietary` u `Open Weights`, nunca `Open Source AI`. Los modelos y datasets no viajan en la
ISO; se documentan en el catálogo del proyecto con licencia, procedencia, hash y versión.

## Aplicación y consecuencias

- Un paquete `Unknown` o `Rejected` no se publica.
- Un cambio de licencia upstream se detecta en la auditoría de release y bloquea la promoción
  hasta revisión.
- La documentación de cada perfil publica su inventario no libre.
- Ver [LICENSE_POLICY.md](LICENSE_POLICY.md) para el procedimiento de auditoría y
  [PACKAGE_POLICY.md](PACKAGE_POLICY.md) para la admisión de paquetes.
