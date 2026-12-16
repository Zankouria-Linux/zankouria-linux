# Contrato experimental v1 de resultados de `verify-arch-snapshot`

Este directorio define el contrato experimental v1 para el informe JSON que
produce `verify-arch-snapshot` (Agente 3) y que consumen los agentes 4 y 5.
Incluye:

- `snapshot-report.schema.json`: JSON Schema explícito Draft 2020-12.
- `validate_snapshot_report.py`: validador Python solo stdlib (CLI e importable).
- `tests/snapshot-contract/`: conformance tests del contrato y del validador.

> **Alcance experimental.** Este contrato no sustituye ZK-032 ni la verificación
> formal de ZK-007, no autentica criptográficamente al verificador, no usa
> claves ni firmas y no autoriza publicación ni release. `release_ready` es
> siempre `false` en v1; `true` solo podría ser válido en un contrato futuro
> aprobado con otro `schema_version`.

## Contrato v1

Todos los campos son obligatorios, sin defaults. Todos los objetos rechazan
propiedades adicionales (`additionalProperties: false`), incluidas las
anidadas. Los tipos son estrictos: `true`/`false` booleanos, enteros sin
decimales, cadenas no vacías y arrays de cadenas únicas.

El JSON de entrada tampoco puede contener claves duplicadas en ningún objeto
(raíz o anidado). El CLI y el helper `parse_strict_json` rechazan duplicados de
forma fail-closed antes de validar el contrato, con error claro y exit code `1`
(por ejemplo `"result": "fail", "result": "pass"` en la raíz). JSON Schema no
puede detectar claves duplicadas porque opera sobre la instancia ya parseada;
por eso la API debe usar `parse_strict_json` antes de `validate_report`.

| Campo | Tipo / regla |
| --- | --- |
| `schema_version` | entero constante `1` |
| `result` | `"pass"` o `"fail"` |
| `scope` | constante `"experimental"` |
| `trust_domain` | constante `"upstream-arch"` |
| `snapshot_id` | string no vacío (no solo espacios) |
| `lock_sha256` | 64 hex minúsculas `[0-9a-f]{64}` |
| `generated_at` | RFC3339 UTC terminado en `Z`, con fecha/hora válida; obligatorio |
| `verification` | objeto cerrado con `performed`, `verifier`, `checks` |
| `verification.performed` | booleano |
| `verification.verifier` | objeto cerrado `{name, version, sha256}` |
| `verification.verifier.name` | constante `"verify-arch-snapshot"` |
| `verification.verifier.version` | string no vacío |
| `verification.verifier.sha256` | 64 hex minúsculas (digest del ejecutable) |
| `verification.checks` | objeto cerrado con 4 booleanos: `lock_schema`, `file_hashes`, `package_signatures`, `database_integrity` |
| `release_ready` | booleano constante `false` en v1 |
| `blockers` | array de strings no vacíos, únicos (`uniqueItems`) |

Reglas semánticas:

- `result = "pass"` solo es válido si `verification.performed = true`, los
  cuatro `checks` son `true`, `release_ready = false`, `blockers` contiene
  `ZK-030` y `ZK-007`, y todas las identidades/hashes están bien formados.
- `result = "fail"`: el productor **debe** terminar con código de salida
  distinto de cero al emitirlo; el consumidor nunca lo interpreta como éxito.
  En `fail` se permiten `performed`/`checks` en cualquier combinación booleana y
  `blockers` puede ser vacío o no incluir los bloqueos de `pass`.
- `result = "pass"` con `release_ready = true` es inválido en v1.
- `generated_at` es obligatorio para detectar informes antiguos. El productor
  debe emitir el instante UTC real de generación. El consumidor comprueba
  frescura configurable: ventana recomendada y default del validador **300 s**
  (`--max-age-seconds`). Un `generated_at` posterior a `now` se rechaza.
- En JSON Schema `format: date-time` es anotación por defecto; el patrón exige
  la forma UTC `Z` y el validador Python comprueba además que la fecha/hora sea
  real (mes/día/hora válidos).

## Productor (`verify-arch-snapshot`, Agente 3)

- Emite el JSON conforme al schema, con `generated_at` UTC terminado en `Z`.
- Si emite `result = "pass"`, debe haber ejecutado la verificación con los
  cuatro checks en `true` y exit code `0`.
- Si emite `result = "fail"`, debe salir con código distinto de cero. El
  validador no puede observar el exit code del productor; por eso el modo
  consume rechaza todo `result = "fail"`.
- `verifier.sha256` debe ser el SHA-256 real del ejecutable del verificador,
  no un valor inventado. No se usan claves ni criptografía real.

## Consumidor (Agentes 4 y 5)

El JSON no puede autovalidar la identidad del verificador: cualquiera puede
escribir un `verifier.sha256` en el informe. El consumidor debe calcular el
SHA-256 real del ejecutable de forma independiente (por ejemplo con
`sha256sum` sobre el binario o artefacto construido) y pasarlo como
`--expected-verifier-sha256`. También debe pasar `--expected-snapshot-id` y
`--expected-lock-sha256` desde su contexto confiable; se recomienda pasar los
tres. En modo consume, `--expected-verifier-sha256` es obligatorio para aceptar
`result = "pass"`; los otros dos se comparan si se proporcionan.

### Modos del validador

- **`schema`** (por defecto si no se pasa ningún `--expected-*`): valida solo
  estructura y semántica del contrato. Devuelve `0` tanto para un `pass` como
  para un `fail` bien formados. **No** compara identidades esperadas ni
  caducidad, salvo que se pase explícitamente `--now` o `--max-age-seconds`.
  Este modo no es suficiente para aceptar un resultado operativo.
- **`consume`** (por defecto si se pasa cualquier `--expected-*`, o con
  `--mode consume`): exige contrato válido, `result = "pass"`,
  `--expected-verifier-sha256` para `pass`, coincidencia con las expectativas
  proporcionadas y frescura según `--now`/`--max-age-seconds`. Devuelve `0`
  solo si el informe se acepta; un `fail`, un mismatch o un informe caducado
  devuelven distinto de cero.

### Flags

| Flag | Descripción |
| --- | --- |
| `REPORT` (posicional) | ruta al informe JSON |
| `--mode {schema,consume}` | fuerza el modo; si se omite se infiere por flags |
| `--expected-snapshot-id ID` (alias `--expected_snapshot_id`) | snapshot esperado |
| `--expected-lock-sha256 HEX64` (alias `--expected_lock_sha256`) | hash esperado del lock |
| `--expected-verifier-sha256 HEX64` (alias `--expected_verifier_sha256`) | SHA-256 real esperado del ejecutable |
| `--now RFC3339_UTC` | instante actual UTC para frescura; por defecto reloj del sistema |
| `--max-age-seconds N` (alias `--max_age_seconds`) | ventana máxima de antigüedad; default `300`; debe ser `>= 0` |

La frescura acepta `0 <= now - generated_at <= max_age_seconds` (borde
inclusive) y rechaza `generated_at > now`. Los valores esperados y `--now`
deben tener el formato estricto (hash 64 hex minúsculas, timestamp UTC `Z`); si
están mal formados es error de uso (salida `2`).

### Códigos de salida

- `0`: `schema`: contrato válido (incluso `result = "fail"`); `consume`:
  contrato válido, `result = "pass"`, expectativas coincidentes y fresco.
- `1`: informe rechazado: JSON malformado, clave JSON duplicada en cualquier
  objeto, violación de schema/semántica, mismatch de expectativas,
  caducado/futuro o `fail` en modo consume.
- `2`: error de invocación o E/S: archivo ilegible, flag inválido, `--now` o
  expectativa mal formados.

Los errores se imprimen a stderr con prefijo `ERROR:`; un resultado aceptado
imprime una línea `OK:` en stdout.

### Ejemplo válido

```json
{
  "schema_version": 1,
  "result": "pass",
  "scope": "experimental",
  "trust_domain": "upstream-arch",
  "snapshot_id": "arch-2026.12.16",
  "lock_sha256": "1111111111111111111111111111111111111111111111111111111111111111",
  "generated_at": "2026-12-16T04:00:00Z",
  "verification": {
    "performed": true,
    "verifier": {
      "name": "verify-arch-snapshot",
      "version": "0.1.0-experimental",
      "sha256": "2222222222222222222222222222222222222222222222222222222222222222"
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

Uso como consumidor (el hash del verificador debe calcularse fuera del JSON):

```bash
python3 tools/snapshot-contract/validate_snapshot_report.py snapshot-report.json \
  --expected-snapshot-id arch-2026.12.16 \
  --expected-lock-sha256 1111111111111111111111111111111111111111111111111111111111111111 \
  --expected-verifier-sha256 "$(sha256sum /ruta/real/verify-arch-snapshot | awk '{print $1}')" \
  --now 2026-12-16T04:01:00Z
```

Validación solo de schema (no es aceptación operativa):

```bash
python3 tools/snapshot-contract/validate_snapshot_report.py snapshot-report.json
```

Uso importable (usar siempre `parse_strict_json`; `validate_report` recibe un
objeto ya parseado y no puede recuperar duplicados si el llamador usó
`json.loads` normal):

```python
from validate_snapshot_report import parse_strict_json, validate_report

with open("snapshot-report.json", encoding="utf-8") as handle:
    report = parse_strict_json(handle.read())
result = validate_report(
    report,
    expected_snapshot_id="arch-2026.12.16",
    expected_lock_sha256="1" * 64,
    expected_verifier_sha256="2" * 64,
    max_age_seconds=300,
)
if not result.accepted:
    raise SystemExit("\n".join(result.errors))
```

## Conformance tests

```bash
python3 -m unittest discover -s tests/snapshot-contract -v
```

Cubren JSON malformado, claves JSON duplicadas en raíz y anidadas, campos
faltantes/extra/tipos inesperados, reglas de `pass`/`fail`, hashes y
`trust_domain`, identidad del verificador, mismatches esperados,
`release_ready=true`, caducidad y códigos de salida del CLI. No usan claves
reales.
