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
9. **Separacion de dominios y contrato experimental comun v1**: la
   autenticacion upstream Arch (`upstream-arch`, keyring Arch fijado) se
   reporta con `trust_domain="upstream-arch"`, distinto del dominio del lock
   (`zankouria-production`/`zankouria-test`, validado con `--trust-domain`). El
   prototipo no tiene claves Zankouria y nunca emite un resultado release:
   `result="pass"` solo tras pasar TODAS las comprobaciones obligatorias y
   siempre acompanado de `scope="experimental"`, `release_ready=false` y
   `blockers=["ZK-030","ZK-007"]`. Si existen
   `ARCH-SNAPSHOT.json.sig`/`checksums.sha256.sig` o el manifiesto declara una
   firma Zankouria, falla cerrado porque la verificacion de ancla ZK-030 no
   esta implementada. `--allow-pending-zk-030` se conserva aceptado por
   compatibilidad, pero no es necesario para el pass experimental ni cambia
   `release_ready`.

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

- `--allow-pending-zk-030`: aceptado por compatibilidad con invocaciones
  antiguas; el contrato experimental v1 ya emite pass experimental no-release
  sin exigir el flag.
- `--evaluation-time <RFC3339 UTC Z>`: reloj explicito para auditoria
  historica (se pasa a `gpg --faked-system-time`); por defecto reloj UTC real.
- `--gpg-bin <ruta>`: binario gpg (default `gpg`).
- `--version`: version del prototipo.

Salida: codigo 0 solo cuando `result="pass"` y las cuatro comprobaciones
obligatorias pasan; codigo 1 y motivo en stderr ante cualquier fallo o
preflight invalido. El reporte JSON se escribe fuera del snapshot (se rechaza
`--report` dentro del snapshot) y contiene **exactamente** el contrato
experimental comun v1:

```json
{
  "schema_version": 1,
  "result": "pass",
  "scope": "experimental",
  "trust_domain": "upstream-arch",
  "snapshot_id": "arch-x86_64-<fecha>-<64hex>",
  "lock_sha256": "<sha256 real del lock>",
  "generated_at": "<RFC3339 UTC actual terminado en Z>",
  "verification": {
    "performed": true,
    "verifier": {
      "name": "verify-arch-snapshot",
      "version": "0.2.0-prototype",
      "sha256": "<sha256 real del script verificador>"
    },
    "checks": {
      "lock_schema": true,
      "file_hashes": true,
      "package_signatures": true,
      "database_integrity": true
    }
  },
  "release_ready": false,
  "blockers": ["ZK-030", "ZK-007"]
}
```

Semantica del contrato:

- `verification.performed` es `true` cuando se inicio la comprobacion de lock
  (incluidos fallos de schema/JSON/hash); es `false` solo si el fallo ocurrio
  en preflight (argumentos obligatorios ausentes, `--snapshot-dir` invalido,
  `--trust-domain` desconocido, `--snapshot-id` con formato invalido,
  `--report` dentro del snapshot, etc.). Para mantener siempre el contrato
  valido sin inventar identidades, en fallo se intenta obtener `snapshot_id`
  y `lock_sha256` reales del lock/manifiesto si son legibles; si no, se usan
  los centinelas documentados `snapshot_id="unavailable"` y
  `lock_sha256="0"*64` (no son hashes/IDs reales y solo aparecen en `fail`).
- `verification.checks` refleja el resultado real de cada fase sin ocultar
  fallos parciales: `lock_schema` cubre lock/manifiesto/identidad/ID/cierre y
  coherencia de hashes fijados; `file_hashes` cubre conjunto exacto de
  archivos, `checksums.sha256`, hashes y keyring extraido/listas;
  `database_integrity` cubre DBs, catalogo, paquetes frente a DB y estado
  honesto `unavailable-unsigned` de DBs; `package_signatures` cubre `gpg` con
  keyring fijado y revalidacion post-firma. Cada booleano pasa a `true` solo al
  completar su fase; un fallo posterior deja los anteriores en `true` y los
  restantes en `false`.
- `result="fail"` ante cualquier error, salida distinta de 0 y `blockers`
  incluye siempre `ZK-030`, `ZK-007` y una entrada `<fase>: <motivo>`.
- `generated_at` se calcula en cada ejecucion y se actualiza al escribir el
  reporte; nunca se reutiliza un JSON previo.
- `verification.verifier.sha256` es el SHA-256 real del script ejecutado; no es
  una autodeclaracion confiable por si sola: el consumidor puede y debe
  recalcularlo sobre `tools/zk032/verify-arch-snapshot`. `--version` expone
  `verify-arch-snapshot 0.2.0-prototype`.
- `lock_sha256` es el SHA-256 de los bytes exactos del lock leido; no se
  incluye el reporte en ningun hash.
- No descarga red. El detalle humano de ejecucion se imprime en stdout
  (resumen y checks); el JSON no anade campos fuera del contrato.

## 4. Pruebas

```text
ZK032_DEMO_SNAPSHOT=/ruta/al/fixture/d-snapshot-demo/snapshot \
  python3 -m unittest discover -s tests/zk032 -v
```

Las pruebas unitarias cubren JCS, fechas/ID, JSON estricto, schema de lock
(incluido campo obligatorio faltante y `root_fingerprint` prohibido), forma del
contrato base, fallback seguro de `snapshot_id` ante JSON duplicado/IDs
invalidos, colision `--report`/lock, parseo de DB con traversal y
compatibilidad estricta con `validate_snapshot_report.py` (`parse_strict_json`
y modo `consume`: claves duplicadas, `--expected-*`, frescura, informe
manipulado y fallos nunca aceptados). Las de integracion copian el snapshot
demo controlado a un directorio temporal por prueba (el original no se
modifica) y ejercitan: positivo completo con gpg + keyring fijado contra el
contrato v1 (`result=pass`, `checks` todos true, `release_ready=false`,
`blockers=["ZK-030","ZK-007"]`, `generated_at` fresco, `lock_sha256` real y
`verifier.sha256` real) validado ademas con el validador estricto en modo
`consume` (`--expected-*`, `--now`), compatibilidad del flag antiguo,
`--evaluation-time`, preflight con `performed=false`, fallos parciales por
fase (lock/JSON/campos, hashes, DB, paquetes y `gpg` ausente), y negativos de
lock/manifiesto con claves duplicadas, lock invalido, DB/manifiesto/checksums/
paquete/`.sig`/keyring alterados (con y sin recomputar checksums/lock),
archivo faltante/extra (manifiesto, checksums, keyring, firma, paquete), ID/
fecha/formula/scope incorrectos, estado de DB firmada falsa, dominio de firma
incorrecto, lista trusted incorrecta, paquete incompleto, afirmacion de firma
Zankouria, `gpg` rechazando paquete/`.sig` alterados a nivel CLI con checks
parciales reales, keyring incorrecto, informe antiguo sobrescrito en exito y
fallo/preflight, `--report` dentro del snapshot o igual al lock, y rechazo de
firmas/claves duplicadas o revocadas. Si el snapshot demo o `gpg` no estan
disponibles, esas pruebas se omiten explicitamente (no simulan exito); los
negativos que no requieren fixture/`gpg` siguen ejecutandose.

Dependencias de prueba: snapshot demo controlado en la ruta que indique
`ZK032_DEMO_SNAPSHOT` (originalmente `/tmp/opencode/d-snapshot-demo/snapshot`,
ya inexistente) y `gpg` del host (probado con GnuPG 2.4.9). No se guardan
copias del snapshot en Git.

### Fixture reconstruido (evidencia, no versionado)

Para el ciclo `post-approval-consolidation-2026-12-16`, el snapshot demo se
reconstruyo aisladamente desde las URLs exactas de
`designs/zk-032-arch-snapshots/evidencias/downloads.log` (archive.archlinux.org)
y los archivos extraidos de `archlinux-keyring-20261204-1-any.pkg.tar.zst`
(`usr/share/pacman/keyrings/archlinux-{gpg,trusted,revoked}`), verificando que
los bytes coinciden con `evidencias/ARCH-SNAPSHOT.json`,
`evidencias/snapshot-checksums.sha256` y `evidencias/container-keyring-hashes.log`.
Es una reconstruccion real de los bytes de la demo (no sintetica), con claves
publicas upstream Arch de verificacion, sin claves privadas ni de produccion.
La ruta usada por este ciclo es el directorio aislado
`agent-05/fixture/d-snapshot-demo/snapshot` (fuera del repo), apuntado con
`ZK032_DEMO_SNAPSHOT`; no se versiona el snapshot.

## 5. Limitaciones del prototipo

- Sin sello Zankouria real (ZK-030) ni cierre ZK-007: `result="pass"` es solo
  experimental (upstream Arch verificado) y siempre mantiene
  `release_ready=false` y `blockers=["ZK-030","ZK-007"]`; no verifica ancla,
  rol, dominio criptografico ni firmas `release-manifest`.
- **Bootstrap circular del keyring**: el paquete `archlinux-keyring` se verifica
  contra su propio `archlinux.gpg` extraido; la raiz de confianza real debe ser
  el sello Zankouria/manifiesto/checksums fijados (y un bootstrap autenticado de
  Arch). El prototipo no resuelve esa dependencia circular; la hace explicita y
  no usa el keyring del host.
- **TOCTOU**: el verificador rehashea manifiesto, checksums, todos los archivos
  y el lock tras las firmas y rechaza cambios, pero hay una ventana inevitable
  entre la lectura/verificacion y el uso posterior por el builder. No es una
  defensa atomica: el snapshot debe montarse en solo lectura y/o en
  almacenamiento inmutable, y el builder debe revalidar hashes/lock antes y
  despues del build. Un atacante con escritura durante la verificacion o entre
  verificacion y build no queda cubierto por completo.
- **Vectores oficiales pendientes**: no hay aun vectores/fixtures oficiales
  versionados de Zankouria/Arch (keyrings historicos, rotaciones, DBs oficiales
  completas ni capturas reproducibles); las pruebas usan el snapshot demo
  controlado de 3 paquetes. Tampoco se prueba expiracion/rotacion con keyrings
  historicos; solo `--evaluation-time` y rechazo de revocados listados.
- No valida `pacman.conf` pre-renderizado (placeholders, `TrustAll`,
  `Include mirrorlist`, `DatabaseOptional` de `[zankouria]`, `GPGDir`); queda
  para integracion/ZK-032 siguiente.
- Snapshot demo: 3 paquetes representativos, no cierre completo; no mide
  retencion/tamano ni implementa captura/mirror/WORM/rollback.
- Verificador es script del repo sin pin de su propio hash en un bundle; el
  reporte incluye su SHA-256 real para trazabilidad, pero el consumidor debe
  recalcularlo; no es un ancla criptografica.
- El reporte JSON del contrato no incluye detalles de firmas/DBs ni version de
  gpg; el resumen es stdout y los checks booleanos. Auditoria profunda requiere
  inspeccionar el snapshot/manifiesto o ampliar el contrato en otra version.
- Endurecimiento del ciclo post-aprobacion: JSON de entrada estricto tambien
  para el fallback de identidad (solo IDs reales; si no, `unavailable`),
  `--report` no puede sobrescribir el lock de entrada, `allowed_tree` no admite
  `checksums.sha256.sig`, la revalidacion post-firma vuelve a recorrer el arbol
  completo (detecta archivos extra/faltantes/enlaces nuevos), `gpg` se ejecuta
  con `LC_ALL=C`/`LANGUAGE=C`/`TZ=UTC` y exige exactamente un `GOODSIG`/`VALIDSIG`.
  El pin externo `config/verify-arch-snapshot.sha256` se actualizo localmente
  al SHA-256 real del script endurecido
  (`206686d15444bce416463b32263523fdd60d87f74958f64fda5db898ba1f2ee8`,
  commit `00c98e5d67d50dd1a956cf62aed0a3c66356b46d`); los consumidores del
  builder deben recalcularlo y la publicacion/re-auditoria de integracion sigue
  pendiente. Cualquier cambio posterior del script invalida ese pin.

## 6. Propuesta de integracion con el builder (consumidor, sin editar su codigo)

1. El builder recibe las cuatro variables canonicas
   `ZANKOURIA_ARCH_SNAPSHOT_DIR`, `ZANKOURIA_ARCH_SNAPSHOT_ID`,
   `ZANKOURIA_ARCH_SNAPSHOT_LOCK`, `ZANKOURIA_TRUST_DOMAIN`. El
   `arch-snapshot.lock` no contiene `root_fingerprint` ni huellas; el lock se
   revisa y publica junto al snapshot, no se genera desde el snapshot en el
   builder.
2. Antes de `pacman`/`mkarchroot`/`makechrootpkg`, el builder invoca
   `tools/zk032/verify-arch-snapshot` con esas entradas y `--report` fuera del
   snapshot (en el directorio de salida del build). El contrato experimental v1
   devuelve `result="pass"` cuando todas las comprobaciones upstream pasan,
   pero con `scope="experimental"`, `release_ready=false` y
   `blockers=["ZK-030","ZK-007"]`: el builder debe tratar ese pass como
   validacion experimental no-release y nunca como autorizacion de release.
3. El builder debe comprobar codigo de salida 0, JSON con el esquema exacto
   v1, `result=="pass"`, `verification.performed==true`, los cuatro
   `verification.checks==true`, `trust_domain=="upstream-arch"`,
   `scope=="experimental"`, `snapshot_id==ZANKOURIA_ARCH_SNAPSHOT_ID`,
   `lock_sha256==sha256(lock)`, `blockers` contienen `ZK-030` y `ZK-007`,
   `release_ready==false`, `generated_at` fresco y valido RFC3339 UTC, y
   recalcular por su cuenta `sha256(tools/zk032/verify-arch-snapshot)` para
   compararlo con `verification.verifier.sha256` (no confiar solo en el JSON).
   Para un release futuro el builder exigira `release_ready==true` y ausencia de
   blockers; hoy siempre fallara ese requisito de release por diseno. Ante
   fallo (`result=="fail"`, salida !=0 o contrato invalido), debe detenerse
   antes de publicar/construir y conservar el reporte; los booleanos parciales
   y `blockers` indican la fase fallida.
4. Montar el snapshot en solo lectura; tras el build revalidar que
   `manifest_sha256`, `checksums_sha256` y el lock no cambiaron (el verificador
   ya rehashea durante su ejecucion; el builder debe repetir la comprobacion
   post-build por la ventana TOCTOU).
5. Registrar en el `arch-build-reference.json` al menos los campos trazables
   disponibles: `arch_snapshot_id`/`snapshot_id`, `lock_sha256`,
   `trust_domain`, `scope`, `generated_at`, `verification.verifier.name/version/sha256`,
   `verification.checks`, `release_ready` y `blockers`; derivar de
   `release_ready`/`blockers` el estado experimental y nunca escribir un estado
   release mientras ZK-030/ZK-007 sigan pendientes.
6. Validar por separado el `pacman.conf` pre-renderizado que use el builder
   (paso aun no cubierto por este prototipo) y no asumir que el verificador lo
   reemplaza.

## 7. Inmutabilidad, disponibilidad y recuperacion (evaluacion)

- **Content-addressed**: `arch_snapshot_id` deriva del contenido (DBs,
  keyring, cierre, fecha) y el lock fija `manifest_sha256`/`checksums_sha256`;
  dos capturas identicas del mismo dia son idempotentes y un contenido distinto
  produce otro ID. Esto permite detectar sustitucion/mezcla, pero el ID no es
  una firma: un atacante que reescriba manifiesto, checksums, ID y lock sin
  sello Zankouria puede recalcular hashes; el contrato experimental lo declara
  honestamente con `release_ready=false` y `blockers=["ZK-030","ZK-007"]`, y el
  builder debe rechazarlo para release. El sello Zankouria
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
