# Herramientas ZK-032

Prototipo experimental del verificador offline de snapshots Arch:

- `verify-arch-snapshot`: CLI Python 3 (stdlib) + `gpg` del host. Verifica
  lock, manifiesto, identidad JCS, checksums, DBs `core`/`extra`, keyring
  `archlinux-keyring` fijado y firmas upstream. El sello Zankouria (ZK-030)
  esta pendiente: sin `--allow-pending-zk-030` falla cerrado; con el flag el
  resultado es experimental (`release_ready=false`).

Documentacion completa y propuesta de integracion:
`docs/ZK032_VERIFIER_PROTOTYPE.md`.

Pruebas:

```text
ZK032_DEMO_SNAPSHOT=/tmp/opencode/d-snapshot-demo/snapshot \
  python3 -m unittest discover -s tests/zk032 -v
```
