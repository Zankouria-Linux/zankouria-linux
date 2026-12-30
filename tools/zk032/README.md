# Herramientas ZK-032

Prototipo experimental del verificador offline de snapshots Arch:

- `verify-arch-snapshot`: CLI Python 3 (stdlib) + `gpg` del host. Verifica
  lock, manifiesto, identidad JCS, checksums, DBs `core`/`extra`, keyring
  `archlinux-keyring` fijado y firmas upstream. Emite el contrato experimental
  comun v1 (`schema_version=1`, `result=pass|fail`, `scope=experimental`,
  `trust_domain=upstream-arch`, `snapshot_id`, `lock_sha256`, `generated_at`
  RFC3339 UTC, `verification` con `performed`, `verifier.name/version/sha256`
  real del script y `checks` `lock_schema`/`file_hashes`/`package_signatures`/
  `database_integrity`, `release_ready=false`, `blockers=["ZK-030","ZK-007"]`).
  `pass` solo se emite si todas las comprobaciones obligatorias pasan y sigue
  siendo experimental, nunca release; el sello Zankouria (ZK-030) y ZK-007
  siguen pendientes. `--allow-pending-zk-030` se acepta por compatibilidad.

Documentacion completa, contrato y propuesta de integracion:
`docs/ZK032_VERIFIER_PROTOTYPE.md`.

Pruebas (requieren `gpg` y un snapshot demo experimental; si no existe, las
pruebas de integracion se omiten explicitamente y no simulan exito):

```text
ZK032_DEMO_SNAPSHOT=/ruta/al/fixture/d-snapshot-demo/snapshot \
  python3 -m unittest discover -s tests/zk032 -v
```

El fixture reconstruido por el ciclo `post-approval-consolidation-2026-12-16`
se documenta en `docs/ZK032_VERIFIER_PROTOTYPE.md` (bytes exactos de
archive.archlinux.org verificados contra el manifiesto/checksums de la demo;
no se versiona en Git). Las pruebas nuevas incluyen compatibilidad con el
parser/validador estricto `tools/snapshot-contract/validate_snapshot_report.py`.

## Check de completitud de clausura

`verify-arch-snapshot` verifica integridad, firmas y que el manifiesto sea
coherente con las DBs, pero no comprueba que el cierre seleccionado contenga
todas las dependencias runtime/build de los paquetes Zankouria actuales.
`check-snapshot-closure.py` cubre ese hueco de forma cerrada y sin red/gpg
(incluye la clausura de los PKGBUILD Zankouria y de `firefox` como navegador
predeterminado Base):

```text
tools/zk032/check-snapshot-closure.py \
  --snapshot-dir "$ZANKOURIA_ARCH_SNAPSHOT_DIR" \
  --packages-dir deps/zankouria-packages \
  --branding-dir deps/zankouria-branding \
  --forbid-extra \
  --output out/snapshot-closure.json
```

Lee `ARCH-SNAPSHOT.json` y las DBs `core`/`extra` (verificando sus hashes
contra el manifiesto), resuelve `depends`/`makedepends`/`checkdepends` de
todos los PKGBUILD de packages/branding contra las DBs (nombre exacto o
proveedor ya incluido en la clausura; si no existe, primer proveedor en orden
de DB; ignora paquetes locales `zankouria-*` y no usa `optdepends`) y exige
que cada paquete de la clausura mas las herramientas del
builder (`base`, `base-devel`, `devtools`, `dbus`, `namcap`, `btrfs-progs`,
`libarchive`, `python`, `archlinux-keyring`) y `firefox` (cierre runtime
gtk3 incluido) este declarado en el manifiesto
con fichero y `.sig` cuyo tamano/hash/`%PGPSIG%` coincidan con la DB. Falla con
codigo 1 y reporte JSON si falta un paquete, una dependencia no resuelve, hay
desajustes de manifiesto/ficheros o, con `--forbid-extra`, sobran paquetes.
Es experimental y complementario; no reemplaza la verificacion de firmas del
verificador pinneado. Pruebas: `tests/zk032/test_check_snapshot_closure.py`.
