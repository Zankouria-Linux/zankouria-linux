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

Pruebas:

```text
ZK032_DEMO_SNAPSHOT=/tmp/opencode/d-snapshot-demo/snapshot \
  python3 -m unittest discover -s tests/zk032 -v
```
