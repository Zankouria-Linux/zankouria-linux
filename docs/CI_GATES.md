# Gates de CI y pruebas (hosted no-release)

Contrato de `Makefile` y `.github/workflows/ci.yml` en `zankouria-linux`.
El CI hosted es validación experimental/no-release: no construye paquetes ni ISO,
no firma, no publica artifacts y no sustituye un build limpio con snapshot Arch.

## `make test` (gate hosted obligatorio)

Ejecuta, tras `verify-deps` (checkouts en los SHA de `dependencies.lock`):

| Componente | Objetivo | Requisito hosted |
|---|---|---|
| Unitarias de `zankouria-packages` | `test-unit` | checkout de packages |
| Contrato del builder de paquetes (dobles) | `test-build-contract` | Python stdlib |
| Contrato del reporte JSON / parser estricto | `test-snapshot-contract` | Python stdlib |
| Entradas de arranque ISO estáticas | `test-static` | perfil releng de `archiso` |
| Verificador ZK-032 con fixture sintético efímero | `test-zk032` | `gpg` (`gnupg`) |
| Contratos CI: imagen builder, aislamiento ISO (docker falso) y wiring | `test-ci` | Python stdlib |

`test-static` falla explícitamente si falta el perfil releng; sin `ZANKOURIA_ISO`
solo se omiten de forma visible las 3 pruebas que inspeccionan una ISO generada.
`test-zk032` falla explícitamente si falta `gpg` para no omitir su fixture.

## Objetivos independientes

- `make validate`: sintaxis bash, `compileall`, unitarias packages, `makepkg --printsrcinfo`
  y escaneo de claves privadas. `shellcheck` es opcional y se reporta como `SKIP` si no está.
- `make test-image`: ejecuta `tests/ci/test_builder_image.py` (receta, lock y digest de
  builder-image; también queda cubierto por `test-ci`/`make test`).
- `make test-coverage`: cobertura de unitarias de packages; el workflow CI lo ejecuta
  como paso separado.
- `make test-integration`: **excluido** de `make test` y del CI hosted. Requiere daemon
  Docker, imagen Arch, red host y artefactos `out/packages` + `out/zankouria-dev-key.env`
  generados con `make build-packages`/`make build-repository`. No se simula en hosted.
- `make build-packages`, `make build-repository`, `make build-iso`: builds reales con
  chroot/Docker/red/privilegios, fuera del gate hosted.

## Workflow hosted

`.github/workflows/ci.yml` (`validate-hosted-nonrelease`) se ejecuta en `push` y
`pull_request` sin filtros de path, con `permissions: {}` y `contents: read`, runner
`ubuntu-latest`, contenedor Arch fijado por digest, checkout fijado por SHA completo con
`persist-credentials: false`, concurrencia por `github.ref` y timeout. Pasos:
`make check-deps deps`, `make validate`, `make test`, `make test-coverage`, como usuario
no root y sin secretos, self-hosted, privilegios ni publicación. Instala `archiso` y
`gnupg` para que `test-static` y `test-zk032` ejecuten sus pruebas obligatorias.
