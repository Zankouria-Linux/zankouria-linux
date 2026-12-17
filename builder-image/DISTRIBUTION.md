# Distribución controlada de la imagen builder (experimental, no-release)

Esta nota describe el protocolo local y verificable para transferir el archivo
OCI/docker-save de `zankouria-builder` sin publicar en registry, sin crear
releases y sin claves. El estado es experimental (`release_ready=false`,
`published=false`); no se declara la imagen reproducible byte a byte.

## Opciones evaluadas

| Opción | Ventajas | Límites para el estado actual |
|---|---|---|
| Archivo OCI versionado + SHA-256 y lock en Git | Sin servicio nuevo, offline, bytes exactos, coste nulo, verificable contra el lock versionado | Distribución manual del blob (~1,5 GB); sin atestación firmada propia; el almacenamiento debe ser controlado |
| Registro OCI por digest inmutable | Identidad content-addressed, `pull` por digest, deduplicación, tooling estándar | Requiere elegir registry, credenciales, disponibilidad/retensión y publicar; no autorizado en este ciclo |
| GitHub Releases con asset OCI | Versionado por release y descarga HTTPS desde la organización | Requiere release (prohibido aquí), límite de 2 GB por asset, dependencia de GitHub y sin identidad content-addressed de registry |
| Repositorio de artefactos con checksums autenticados | Retención y control explícitos, checksum autenticado por Git/firma | Requiere servicio/credenciales aún no decididos; mismo protocolo de verificación que la opción 1 |

**Elección actual:** opción 1 (archivo OCI versionado como artefacto local
controlado), usando el lock de Git como autoridad de hashes y digests. La
opción 2 (registry por digest) es el destino razonable cuando el owner elija
registry y cadena de firma/confianza; no se elige ni se usa ahora. El
protocolo de consumidor es compatible con ambas porque verifica por digest de
config/manifiesto y no confía en el tag.

## Protocolo de transferencia

1. **Origen:** el repositorio en el commit aprobado contiene
   `builder-image/builder-image.lock.json`; el archivo OCI exportado con
   `build-image.sh --oci-out` debe estar presente y ser un archivo regular
   (no symlink).
2. **Verificación de origen:** ejecutar
   `python3 builder-image/transfer-image.py verify-archive --archive ARCHIVO`.
   Comprueba el lock estático/definición, SHA-256 y tamaño del archivo,
   `oci-layout`, `index.json`, manifiesto, config, plataforma, labels
   (base-digest, definition-sha256, snapshot, experimental/release-ready),
   entorno, rootfs y digests/tamaños de todas las capas. Falla cerrado si el
   lock, el archivo o cualquier digest no coinciden.
3. **Stage atómico:** `python3 builder-image/transfer-image.py stage
   --archive ARCHIVO --dest DIR` copia a un temporal, fsync, revalida el
   archivo copiado contra el lock, renombra atómicamente a
   `DIR/<nombre-versionado>.docker-archive.tar` y escribe el sidecar
   `.<...>.tar.sha256`. No sobrescribe un artefacto ya existente. El sidecar es
   una comodidad de `sha256sum`; la autoridad sigue siendo el lock.
4. **Transporte:** mover el archivo y su sidecar por el canal controlado
   acordado (copia local, almacenamiento de artefactos). No se usa red desde
   los scripts ni se hace push/pull implícito.
5. **Importación en consumidor limpio:** `docker load -i
   DIR/<nombre-versionado>.docker-archive.tar`. El archivo incluye el tag del
   lock en `manifest.json`, pero la identidad vinculante es el config digest /
   ID de imagen (`sha256:18ac...` en el lock actual), no el tag.
6. **Verificación de consumidor:** `python3 builder-image/transfer-image.py
   verify --archive DIR/<nombre-versionado>.docker-archive.tar --report
   REPORT.json`. Revalida el archivo y el lock y después inspecciona y ejecuta
   la sonda runtime **por image_id/config digest inmutable** (no por tag):
   plataforma, labels, env, usuario, `RootFS`/diffIDs, `Created`,
   `RepoDigests=[]` y toolchain/paquetes exactos (219), usuario builder,
   hashes internos y herramientas requeridas. El tag local es solo advisory:
   si apunta a otro ID, falla cerrado; si falta, la verificación por digest
   sigue siendo concluyente.
7. **Consumo:** `scripts/build-packages.sh` en `snapshot-experimental` ejecuta
   su verificación existente y arranca el contenedor por `image_id` (no por
   tag), sin fallback a `archlinux:latest` ni pull implícito.

## Comandos

```bash
# Verificación offline del archivo (sin Docker)
python3 builder-image/transfer-image.py verify-archive \
  --archive /ruta/zankouria-builder-2026-12-16-v1.docker-archive.tar

# Copia atómica y verificada al destino de transferencia
python3 builder-image/transfer-image.py stage \
  --archive /ruta/zankouria-builder-2026-12-16-v1.docker-archive.tar \
  --dest /ruta/inbound

# Importación en el daemon consumidor (sin red)
docker load -i /ruta/inbound/zankouria-builder-2026-12-16-v1.docker-archive.tar

# Verificación completa del consumidor (archivo + imagen importada por digest + runtime)
python3 builder-image/transfer-image.py verify \
  --archive /ruta/inbound/zankouria-builder-2026-12-16-v1.docker-archive.tar \
  --report /ruta/consumer-verify-report.json
```

## Límites

- No hay firma/atestación criptográfica del archivo ni del lock: la
  autenticidad depende del commit/revisión/aprobación de Git y del canal de
  transporte controlado. El SHA-256 detecta corrupción o sustitución, no
  demuestra autoría.
- `verify-archive` no ejecuta la imagen; la verificación de toolchain en
  runtime corresponde a `verify` (o a `verify-image.py --locked-local-image`).
- No se publica en registry, no se crean releases y no se usan claves. El
  archivo OCI de este ciclo es evidencia local no versionada en Git.
- La reproducibilidad byte a byte del build no está demostrada: el builder
  legacy de Docker introduce metadatos/`created`/mtimes distintos entre dos
  builds aunque el manifiesto de paquetes y el filesystem coincidan. Un digest
  inmutable identifica un artefacto concreto, no prueba reproducibilidad de la
  receta.
- El archivo actual ocupa ~1,53 GB; un registry por digest o almacenamiento de
  artefactos con retención es la evolución natural cuando se autorice publicar.
