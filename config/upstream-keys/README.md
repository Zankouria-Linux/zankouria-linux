# Claves PGP públicas upstream para verificación de fuentes

## `7FEA3DA6169C77D6.asc` — Adriaan de Groot (Calamares)

- Clave primaria: `00ACD15E25A79FEE028B0EE57FEA3DA6169C77D6`
  (RSA 4096, creada 2016-06-11, expira 2027-02-03 UTC).
- Subclave de firma vigente: `6D0837841C068A233F24127B14B6CC381BC256D6`
  (ed25519, creada 2026-02-03, expira 2027-02-28 UTC); firmó
  `calamares-3.4.3.tar.gz.asc` (2026-09-09).
- Origen: `https://codeberg.org/adridg.gpg`, perfil Codeberg del mantenedor
  citado en `ci/RELEASE.md` upstream; obtenida el 2026-12-29.
- SHA-256 del archivo: `bfb80be9209582d07ede75dcae05f192d21b5e52539d7131d373fcd849c1264a`
  (58944 bytes, ASCII armored, solo clave pública).
- Contraste: `https://keys.openpgp.org/vks/v1/by-fingerprint/00ACD15E25A79FEE028B0EE57FEA3DA6169C77D6`
  confirma la misma huella primaria y la subclave de firma 2026;
  `https://calamares.io/pk-7FEA3DA6169C77D6.txt` es una instantánea antigua
  (sin la subclave 2026) y no permite verificar la firma del release 3.4.3.
- `scripts/build-packages.sh` y `scripts/build-packages-inner.sh` fijan el
  SHA-256 anterior y la huella primaria/subclave; la clave se importa en el
  `GNUPGHOME` de `builder` y en `/build/.gnupg` del chroot antes de
  `makepkg --verifysource` y del build.

Rotación: si upstream renueva la subclave o la clave primaria, actualizar
primero el archivo y su hash en ambos scripts y, si cambia la primaria,
`validpgpkeys` en `packages/calamares/PKGBUILD` (repo `zankouria-packages`).
