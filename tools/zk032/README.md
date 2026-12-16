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
