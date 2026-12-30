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
7. **Consumo:** `scripts/build-packages.sh` en `snapshot-experimental` y
   `rolling-experimental` ejecuta su verificación existente y arranca el
   contenedor por `image_id` (no por tag), sin fallback a `archlinux:latest` ni
   pull implícito.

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

## Pruebas de integridad y transferencia

`make test-image` ejecuta dos grupos explícitos y separados:

- `tests/ci/test_builder_image*.py`: contrato estático de receta/lock y
  verificación OCI sintética de Python puro (sin Docker ni red; ejecutable en
  CI hosted). Cubre SHA-256/tamaño del tar, archivo truncado/corrupto, layout
  inválido, miembros faltantes, manifiesto/config/capas alterados incluso
  después de actualizar el SHA-256 del tar, plataforma incorrecta, labels de
  base/definición, lock alterado, stage atómico/sidecar/inmutabilidad y tag
  conflictivo falla cerrado.
- `tests/ci/test_oci_*.py`: prueba Docker real
  `test_oci_transfer_docker.py`. Requiere
  `ZANKOURIA_OCI_TRANSFER_ARCHIVE=/ruta/archivo.tar` (archivo OCI real que
  coincida con el lock) y `docker`/`dockerd` con namespaces rootless
  (`unshare`, `newuidmap`, `newgidmap`). En CI hosted sin daemon Docker ni
  archivo se omite explícitamente con skip, nunca como éxito simulado.
  Localmente:

  ```bash
  ZANKOURIA_OCI_TRANSFER_ARCHIVE=/ruta/archivo.tar \
    python3 -m unittest discover -s tests/ci -p 'test_oci_*.py' -v
  # o: ZANKOURIA_OCI_TRANSFER_ARCHIVE=/ruta/archivo.tar make test-image
  ```

  La prueba ejecuta dos daemons `dockerd` temporales e independientes en el
  mismo host, cada uno con `data-root`/`exec-root`/socket y namespaces
  user/mount/net/pid propios; **no** son dos máquinas ni dos VMs. Verifica:
  `stage` en origen, copia normal (`cp`) + `sha256sum -c` del sidecar,
  `docker load` en un consumidor limpio, inspección por ID/config digest,
  `verify-image.py --locked-local-image` y `transfer-image.py verify`
  independientes, sonda runtime idéntica en origen/consumidor, tag ausente con
  verificación por digest, tag conflictivo apuntando a una imagen extranjera
  con rechazo `rc!=0` en ambos verificadores y archivo alterado rechazado
  `rc!=0`. `make test` y el CI hosted ejecutan `test-ci`
  (`tests/ci/test_*.py`), por lo que incluyen estas pruebas sin modificar el
  workflow: las puras se ejecutan y la Docker real se salta si falta daemon o
  archivo. Opcionalmente `ZANKOURIA_OCI_TRANSFER_EVIDENCE_DIR=/ruta` guarda
  reportes y logs de la prueba real.

## Autenticación del artefacto (pendiente, ZK-030/ZK-007)

La autenticación criptográfica del archivo/lock no está implementada ni se
anticipa en este ciclo: depende de las decisiones ZK-030/ZK-007 y de la cadena
de confianza/release. No se añaden firmas ficticias, claves privadas,
credenciales ni registry. El punto de integración previsto es verificar la
autenticidad del lock/archivo antes de `stage`/importar, manteniendo la
identidad por config digest; cualquier esquema futuro (firma/atestación OCI,
repositorio autenticado) se decidirá allí sin sustituir la verificación por
SHA-256 y digests.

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
