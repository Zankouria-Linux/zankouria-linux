# ZK-032: prototipo de verificador de snapshots Arch (`verify-arch-snapshot`)

Estado: **prototipo experimental**, no produccion, no cierre de ZK-032.
ZK-032 sigue pendiente de ADR-0008, ZK-030 (sello Zankouria) y del flujo de
captura/medicion/retencion/rollback. Este documento no modifica ADR, backlog ni
contratos formales.

## 1. Que hace

`tools/zk032/verify-arch-snapshot` es un script Python 3 (solo stdlib) que usa
`gpg` del host sobre un `GNUPGHOME` temporal. No usa red, no usa el keyring del
host y no escribe dentro del snapshot. Verifica:

1. **`arch-snapshot.lock`** con esquema cerrado: `schema_version=1.0`,
   `kind=zankouria.arch-snapshot.lock`, `architecture=x86_64`, ID con patron
   `arch-x86_64-YYYY-MM-DD-<64hex>` y fecha real, hashes `manifest_sha256` /
   `checksums_sha256`, `manifest_role=release-manifest`, `trust_domain` igual a
   `--trust-domain`, `anchor_descriptor_path` (si existe) igual a
   `release/trust/zankouria-production-root.json`, `snapshot_base_url` sin
   placeholders y `offline_bundle` consistente. Rechaza `root_fingerprint`,
   cualquier campo `*fingerprint*`/ancla duplicada, campos desconocidos y
   placeholders (`<...>`, `@...@`, `TODO`, `TBD`, `CHANGEME`, etc.).
2. **Correspondencia lock <-> manifiesto/checksums/ID**: SHA-256 de los bytes
   exactos de `ARCH-SNAPSHOT.json` y `checksums.sha256`; `arch_snapshot_id`
   igual en lock, manifiesto y `--snapshot-id`.
3. **Manifiesto estricto**: UTF-8 sin BOM, JSON sin claves duplicadas, sin
   floats/`NaN`/`Infinity`, campos obligatorios y cerrados, fechas RFC 3339 UTC
   reales, `snapshot_date_utc` <= `captured_at_utc`/`access_date_utc`, epochs
   `lastsync`/`lastupdate` coherentes con sus UTC, repositorios exactamente
   `core` y `extra` en orden, sin `db_signature` en v1.
4. **Identidad por contenido**: reconstruye `identity_payload` desde campos
   tipados (`repositories`, `keyring.extracted_files`, `closure`), lo compara
   con la copia embebida `id_formula.identity_payload`, recalcula
   `identity_sha256 = sha256(JCS(identity_payload))` y comprueba
   `arch_snapshot_id = arch-x86_64-<fecha>-<identity_sha256>`.
   `closure_sha256` se recalcula desde `packages[]` ordenado por
   `(name, arch, version)`.
5. **Conjunto exacto de archivos**: `checksums.sha256` debe listar exactamente
   los archivos derivados del manifiesto (manifiesto, DBs, keyring extraido,
   paquetes y `.sig`), sin rutas absolutas, `..`, enlaces simbolicos, archivos
   faltantes ni extra; cada SHA-256 se verifica. Se rechazan formatos raros de
   checksums y rutas duplicadas.
6. **DBs `core`/`extra`**: hashes y tamanos contra manifiesto, parseo de
   `*.db` tar.gz, conteo de catalogo, y por cada paquete `%FILENAME%`,
   `%VERSION%`, `%ARCH%`, `%SHA256SUM%`, `%CSIZE%`, `%PACKAGER%`,
   `%BUILDDATE%` y `base64(%PGPSIG%) == .sig` byte a byte. El estado de firma
   upstream de DB solo admite `unavailable-unsigned` con `http_status=404`,
   URLs comprobadas y nota; se rechaza cualquier declaracion de "DB firmada".
7. **Keyring fijado**: paquete `archlinux-keyring` presente en `packages[]` y
   coherente con `keyring.*`; archivos extraidos exactos
   `archlinux.gpg`/`archlinux-trusted`/`archlinux-revoked` con hash/tamano;
   `trusted_master_fingerprints` igual a `archlinux-trusted`; conteo de
   `archlinux-revoked`; rechazo de firmantes revocados.
8. **Paquetes y firmas upstream**: hash/tamano de cada paquete y `.sig`,
   `%PGPSIG% == .sig`, y verificacion OpenPGP detached con `gpg` usando un
   `GNUPGHOME` temporal poblado solo con el `archlinux.gpg` del snapshot. La
   confianza se fija con `ownertrust` sobre las huellas maestras listadas en
   `archlinux-trusted` (equivalente al bootstrap de `pacman-key`; no se usa
   `TrustAll` ni el keyring del host). Se exige `GOODSIG` + `VALIDSIG` +
   `TRUST_FULLY`/`TRUST_ULTIMATE`, coincidencia de clave primaria, subclave y
   UID con el manifiesto, y ausencia de `BADSIG`/`ERRSIG`/`EXPKEYSIG`/
   `REVKEYSIG`. Tras verificar se rehashea el snapshot para detectar cambios
   durante la ejecucion.
9. **Separacion de dominios**: la autenticacion upstream Arch (`upstream-arch`,
   keyring Arch fijado) se reporta aparte del sello Zankouria
   (`zankouria-production`/`zankouria-test`). El prototipo no tiene claves
   Zankouria: sin `--allow-pending-zk-030` **falla cerrado** con
   `pending-zk-030`; con el flag solo emite `result=pass-experimental-pending-zk-030`,
   `release_ready=false` y `verification_status=pending-zk-030`. Si existen
   `ARCH-SNAPSHOT.json.sig`/`checksums.sha256.sig`, falla cerrado porque la
   verificacion de ancla ZK-030 no esta implementada. Nunca presenta un
   resultado experimental como release.

## 2. Canonicalizacion

Se implementa el subconjunto de **RFC 8785 (JCS)** usado por el esquema
(`canonicalization: RFC8785`): claves ordenadas por unidades de codigo UTF-16,
sin espacios, UTF-8, solo `null`/booleanos/enteros/cadenas/listas/objetos,
enteros dentro de `|n| <= 2^53-1`, sin `NaN`/`Infinity`/floats, sin claves
duplicadas y sin BOM. No se inventan hashes: `identity_sha256` y
`closure_sha256` son `SHA-256` de los bytes JCS reconstruidos, y coinciden con
los valores de la demo controlada.

## 3. CLI

```text
tools/zk032/verify-arch-snapshot \
  --snapshot-dir "$ZANKOURIA_ARCH_SNAPSHOT_DIR" \
  --snapshot-id "$ZANKOURIA_ARCH_SNAPSHOT_ID" \
  --lock "$ZANKOURIA_ARCH_SNAPSHOT_LOCK" \
  --trust-domain "$ZANKOURIA_TRUST_DOMAIN" \
  --report "$OUT/arch-snapshot-verification.json"
```

Opciones:

- `--allow-pending-zk-030`: modo experimental no-release; sin este flag el
  sello Zankouria ausente produce fallo cerrado.
- `--evaluation-time <RFC3339 UTC Z>`: reloj explicito para auditoria
  historica (se pasa a `gpg --faked-system-time`); por defecto reloj UTC real.
- `--gpg-bin <ruta>`: binario gpg (default `gpg`).
- `--version`: version del prototipo.

Salida: codigo 0 solo en `pass-experimental-pending-zk-030`; codigo 1 y motivo
en stderr ante cualquier fallo; el reporte JSON de auditoria se escribe fuera
del snapshot (se rechaza `--report` dentro del snapshot). El reporte separa
`seal` (Zankouria), `upstream` (keyring, DBs, firmas por paquete), `snapshot`
(hashes/ID) y `verifier` (version, sha256, version gpg). No descarga red.

## 4. Pruebas

```text
ZK032_DEMO_SNAPSHOT=/tmp/opencode/d-snapshot-demo/snapshot \
  python3 -m unittest discover -s tests/zk032 -v
```

Las pruebas unitarias cubren JCS, fechas/ID, JSON estricto, schema de lock y
parseo de DB con traversal. Las de integracion copian el snapshot demo
controlado a un directorio temporal por prueba (el original no se modifica) y
ejercitan positivo completo con gpg + keyring fijado, fallo cerrado por
`pending-zk-030`, `--evaluation-time`, y negativos: DB/manifiesto/checksums/
firma/paquete/keyring alterados (con y sin recomputar checksums/lock), archivo
faltante/extra, `root_fingerprint` y campos desconocidos en lock, placeholder,
ID/fecha/formula incorrectos, estado de DB firmada falsa, lista trusted
incorrecta, paquete incompleto, afirmacion de firma Zankouria, `gpg` rechazando
paquete/.sig alterados y keyring invalido. Si el snapshot demo o `gpg` no estan
disponibles, esas pruebas se omiten explicitamente (no simulan exito).

Dependencias de prueba: snapshot demo controlado en
`/tmp/opencode/d-snapshot-demo/snapshot` (o `ZK032_DEMO_SNAPSHOT`) y `gpg` del
host (probado con GnuPG 2.4.9). No se guardan copias del snapshot en Git.

## 5. Limitaciones del prototipo

- Sin sello Zankouria real (ZK-030): no se verifica ancla, rol, dominio
  criptografico ni firmas `release-manifest`; solo se marca `pending-zk-030` o
  se falla cerrado.
- Bootstrap del keyring: el paquete `archlinux-keyring` se verifica contra su
  propio `archlinux.gpg` extraido; la raiz de confianza real debe ser el sello
  Zankouria/manifiesto/checksums fijados (y un bootstrap autenticado de Arch).
  El prototipo no resuelve esa dependencia circular; la hace explicita.
- No valida `pacman.conf` pre-renderizado (placeholders, `TrustAll`,
  `Include mirrorlist`, `DatabaseOptional` de `[zankouria]`, `GPGDir`); queda
  para integracion/ZK-032 siguiente.
- Sin prueba de claves expiradas/rotacion con keyrings historicos; solo se
  soporta `--evaluation-time` y rechazo de revocados listados.
- Snapshot demo: 3 paquetes representativos, no cierre completo; no mide
  retencion/tamano ni implementa captura/mirror/WORM/rollback.
- Verificador es script del repo sin pin de su propio hash en un bundle; el
  reporte incluye su SHA-256 para trazabilidad, no como ancla.

## 6. Propuesta de integracion con el builder (Agente 3, sin editar su codigo)

1. El builder recibe las cuatro variables canonicas
   `ZANKOURIA_ARCH_SNAPSHOT_DIR`, `ZANKOURIA_ARCH_SNAPSHOT_ID`,
   `ZANKOURIA_ARCH_SNAPSHOT_LOCK`, `ZANKOURIA_TRUST_DOMAIN`. El
   `arch-snapshot.lock` no contiene `root_fingerprint` ni huellas; el lock se
   revisa y publica junto al snapshot, no se genera desde el snapshot en el
   builder.
2. Antes de `pacman`/`mkarchroot`/`makechrootpkg`, el builder invoca
   `tools/zk032/verify-arch-snapshot` con esas entradas, `--report` en el
   directorio de salida del build y sin `--allow-pending-zk-030`: mientras
   ZK-030 no exista, el paso falla cerrado y el build no debe presentarse como
   release. Solo un job experimental explicito puede pasar
   `--allow-pending-zk-030` y debe registrar el resultado como experimental
   (`verification_status=pending-zk-030`, `release_ready=false`).
3. El builder debe comprobar codigo de salida 0, `report.result == "pass"` solo
   cuando exista sello Zankouria verificado (post-ZK-030), y
   `report.release_ready == true`; hoy `release_ready` siempre es false. Ante
   fallo, debe detenerse antes de publicar/construir y conservar el reporte.
4. Montar el snapshot en solo lectura; tras el build revalidar que
   `manifest_sha256`, `checksums_sha256` y el lock no cambiaron (el verificador
   ya rehashea durante su ejecucion; el builder debe repetir la comprobacion
   post-build).
5. Copiar al `arch-build-reference.json` los campos trazables del reporte:
   `arch_snapshot_id`, `manifest_sha256`, `checksums_sha256`,
   `closure_sha256`, `lock.sha256`, `trust_domain`, `verifier.name/version/sha256`,
   `verifier.gpg_version`, estado `pending-zk-030`/`release_ready`, y resumenes
   de firmas/DBs; nunca escribir `verification_status=pass` mientras el sello
   ZK-030 este pendiente.
6. Validar por separado el `pacman.conf` pre-renderizado que use el builder
   (paso aun no cubierto por este prototipo) y no asumir que el verificador lo
   reemplaza.

## 7. Inmutabilidad, disponibilidad y recuperacion (evaluacion)

- **Content-addressed**: `arch_snapshot_id` deriva del contenido (DBs,
  keyring, cierre, fecha) y el lock fija `manifest_sha256`/`checksums_sha256`;
  dos capturas identicas del mismo dia son idempotentes y un contenido distinto
  produce otro ID. Esto permite detectar sustitucion/mezcla, pero el ID no es
  una firma: un atacante que reescriba manifiesto, checksums, ID y lock sin
  sello Zankouria puede recalcular hashes; hoy el prototipo solo lo impide en
  modo release fallando cerrado por `pending-zk-030`. El sello Zankouria
  (`release-manifest`, ZK-030) es la garantia de autenticidad.
- **WORM/append-only**: el prototipo no implementa almacenamiento; solo
  verifica. La inmutabilidad operativa exige directorios append-only por ID,
  publicacion atomica (temp + rename), prohibicion de sobrescribir/reutilizar
  ID y custodia de replicas; sin eso la verificacion detecta cambios, pero no
  los previene.
- **Retencion**: ADR-0008 sigue `Pending`; no se fijan cifras. Debe conservarse
  todo snapshot referenciado por un pin/release/ISO publicado y medir
  tamanos/deduplicacion antes de decidir politica.
- **Recuperacion offline**: el verificador funciona sin red con el bundle
  local completo; si falta un archivo o el bundle esta incompleto, falla
  cerrado. No incluye descarga/fallback ni reconstruccion desde ALA; la
  recuperacion debe traer bytes exactos desde replica propia o ALA, verificar
  hashes/firmas y recien entonces publicar en un directorio nuevo con nuevo
  pin, conservando el anterior.
- **Revalidacion**: es determinista y reutilizable (mismos hashes/ID/closure);
  puede ejecutarse antes de build, en CI y post-build/auditoria. Requiere
  registrar version/hash del verificador y de gpg (`tools.json`) para
  reproducibilidad; el reporte incluye ambos.
- **ALA no permanente vs garantia propia**: ALA no tiene SLA y puede mover
  paquetes al Historical Archive de Internet Archive (sin snapshots `/repos`
  por fecha); el prototipo no asume disponibilidad futura de ALA. La garantia
  de reproducibilidad recae en un almacen propio inmutable (mirror/WORM) con
  los bytes necesarios y su pin; ALA queda como fallback de emergencia
  verificado por hash/firma, nunca como dependencia silenciosa.
