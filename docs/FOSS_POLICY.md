# Política FOSS

## Alcance

Aplica a todo componente distribuido por Zankouria: paquetes, metapaquetes, scripts, imágenes ISO,
herramientas, documentación, recursos gráficos, modelos y datasets.

## Clases de licencia

| Clase | Definición | Admisión en perfiles |
|---|---|---|
| `FOSS` (`Verified FOSS`) | Licencia aprobada por OSI en el paquete y en todo su cierre obligatorio | Permitido |
| `Proprietary` (`Verified Proprietary`) | Licencia propia no libre, verificada y documentada | Bloqueado salvo add-on explícito con inventario y consentimiento |
| `Mixed` | Licencia propia libre, con dependencia obligatoria no libre | Bloqueado salvo add-on/perfil explícito con inventario y consentimiento |
| `Unknown` | Licencia no determinada o metadatos insuficientes | Bloqueado siempre |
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
4. La clasificación del entorno no se reduce a una palabra: se emite la composición real
   (FOSS/Mixed/Proprietary/Unknown) y la excepción de firmware si aplica; `FOSS-only` solo puede
   indicarse si no hay Mixed/Proprietary/Unknown y el firmware se declara como excepción.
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

## Perfiles de instalación y consentimiento

El contrato operativo de perfiles v1.0 (`zankouria-packages/profiles/README.md`,
`profiles/docs/CATALOG.md`) materializa la política en datos verificados:

- **Base** (`profiles/base/profile.yaml`, `default_enabled: true`): sistema mínimo
  FOSS sin drivers GPU ni stacks especializados. En el baseline de `main` (catálogo de
  254 paquetes) el manifiesto declara 9 paquetes FOSS y no incluye
  `Mixed`/`Proprietary`/`Unknown` en el manifiesto; el firmware queda como dependencia
  de `zankouria-base` documentado como excepción de firmware. La ampliación M-11
  (catálogo de 260 paquetes) incorpora al manifiesto Base `linux-firmware` como
  `Mixed` `required` (dependencia real de `zankouria-base`, excepción de firmware no
  FOSS) y `intel-ucode`/`amd-ucode` como `Proprietary` opcionales condicionados por CPU
  (máximo uno en hardware físico, ninguno en invitados virtualizados). El catálogo de
  261 paquetes añade `firefox` (`extra`, `161.0.1-1`, `MPL-2.0`, FOSS) como `required`
  de Base para el navegador web predeterminado en Live e instalado (16 required: 15
  FOSS + `linux-firmware` Mixed) con asociaciones HTTP/HTTPS/text/html por defecto. No
  hay otros `Mixed`/`Proprietary`/`Unknown` en Base y la excepción se declara en el
  inventario y en la composición real, nunca como FOSS. La capa de instalación/escritorio
  añade KDE Plasma, branding, red/Bluetooth y firmware como partners de hardware
  explícitos.
- **Perfiles de dominio opcionales** (`development`, `ai-ml`, `data-engineering`,
  `local-llm`, `gaming`; todos `default_enabled: false`): usan solo paquetes del
  catálogo verificado; si incluyen `Mixed`/`Proprietary` lo declaran en
  `warnings` y `requires_explicit_consent`.
- **Add-ons GPU separados** (`amd-gpu-compute`, `nvidia-gpu-compute`,
  `intel-gpu-compute`; `kind: gpu-compute`, `default_enabled: false`,
  `driver_auto_install: false`): nunca se auto-seleccionan por detectar hardware.
  `nvidia-gpu-compute` declara `Mixed`/`Proprietary` y exige consentimiento
  explícito; no se presenta como FOSS por usar módulos de kernel abiertos.
- La CLI `zankouria` muestra el inventario no libre en `profile check`/`plan`,
  exige confirmación explícita en `profile install` (prompts o
  `--accept-mixed`/`--accept-proprietary`) y no instala nada en silencio. Los
  nombres históricos `foss-only`/`nvidia-official` de ADR-0010 se corresponden
  con esta separación Base FOSS + add-on NVIDIA con consentimiento.
- El catálogo verificado (`profiles/catalog/verified-packages.yaml`) solo admite
  paquetes reales de repos oficiales Arch (`core`/`extra`/`multilib`) o Zankouria
  (`zankouria`); AUR no se admite en perfiles activos y `Unknown` falla cerrado.
  `upstream` queda reservado a propuestas recomendadas/opcionales futuras, nunca
  `required`.

No existe instalación que instale componentes propietarios en silencio.

## Excepción de firmware

`linux-firmware` y los firmware de GPU son binarios redistribuibles sin código fuente
modificable. Zankouria los consume del upstream de Arch y los declara como **excepción de
firmware** en el inventario: no son FOSS, no se presentan como tales y su ausencia se documenta
como causa de hardware no funcional. La instalación Base de escritorio los incluye (vía
`zankouria-base` y la ruta de instalador) para que WiFi, Bluetooth y GPU funcionen. En la
ampliación M-11, `linux-firmware` (`Mixed`) se declara en el manifiesto y catálogo Base como
`required` con la excepción documentada, y `intel-ucode`/`amd-ucode` (`Proprietary`) son
opcionales condicionados por CPU: como máximo uno en hardware físico y ninguno en invitados
virtualizados. El perfil Base ligero de `main` no los declara como paquetes FOSS y cualquier
add-on/entorno que los requiera debe mostrar la excepción; la Base nunca se presenta como
FOSS-only. No se instalan drivers GPU propietarios automáticamente.

## Modelos y datasets

Se evalúan con la Open Source AI Definition 1.0. Un modelo con pesos descargables pero sin
código de entrenamiento, datos ni permisos de redistribución se clasifica `Verified
Proprietary` u `Open Weights`, nunca `Open Source AI`. Los modelos y datasets no viajan en la
ISO; se documentan en el catálogo del proyecto con licencia, procedencia, hash y versión.

## Aplicación y consecuencias

- Un paquete `Unknown` o `Rejected` no se publica.
- Un cambio de licencia upstream se detecta en la auditoría de release y bloquea la promoción
  hasta revisión.
- La documentación de cada perfil publica su inventario no libre; la matriz humana y
  evidencia de fuentes está en `zankouria-packages/profiles/docs/CATALOG.md`.
- El catálogo verificado y el validador central viven en
  `zankouria-packages/profiles/` y se instalan en `/usr/share/zankouria/profiles/`
  mediante `zankouria-profiles`; la CLI no duplica reglas.
- Ver [LICENSE_POLICY.md](LICENSE_POLICY.md) para el procedimiento de auditoría y
  [PACKAGE_POLICY.md](PACKAGE_POLICY.md) para la admisión de paquetes.
