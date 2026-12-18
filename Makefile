ROOT := $(CURDIR)
SHELL := /bin/bash
PKGS ?= $(if $(ZANKOURIA_PACKAGES_DIR),$(ZANKOURIA_PACKAGES_DIR),$(ROOT)/deps/zankouria-packages)
BRANDING ?= $(if $(ZANKOURIA_BRANDING_DIR),$(ZANKOURIA_BRANDING_DIR),$(ROOT)/deps/zankouria-branding)

.PHONY: help deps check-deps verify-deps validate build-packages build-package build-repository build-iso test test-unit test-contracts test-build-contract test-snapshot-contract test-static test-zk032 test-ci test-image test-coverage test-integration clean status

help:
	@echo "Zankouria Linux 0.1 — objetivos disponibles:"
	@echo "  make deps              Descarga packages y branding en los SHA de dependencies.lock"
	@echo "  make check-deps        Valida dependencies.lock y los checkouts"
	@echo "  make verify-deps       Exige checkouts presentes, limpios y en el SHA fijado"
	@echo "  make validate          Valida PKGBUILDs, scripts y pruebas unitarias"
	@echo "  make build-packages    Construye los nueve paquetes en chroot limpio (sin firmar)"
	@echo "  make build-package PKG=<nombre>  Construye un solo paquete en chroot limpio"
	@echo "  make build-repository  Genera el repositorio y firma (requiere clave dev)"
	@echo "  make build-iso         Construye la ISO en contenedor aislado"
	@echo "  make test              Todas las suites unitarias y de contrato hosted-safe (requiere deps, archiso y gpg)"
	@echo "  make test-contracts    Contratos de builder, snapshot-report, static/ISO, ZK-032 y CI"
	@echo "  make test-build-contract  Pruebas de contrato del builder (dobles, sin contenedor)"
	@echo "  make test-snapshot-contract  Conformance JSON Schema/parser estricto/validador de reporte"
	@echo "  make test-static       Entradas de arranque ISO (requiere perfil releng de archiso)"
	@echo "  make test-zk032        Verificador ZK-032 (fixture sintetica efimera; requiere gpg)"
	@echo "  make test-ci           Contratos CI/aislamiento ISO, imagen builder y cableado Makefile/CI"
	@echo "  make test-image        Builder-image: receta/lock, distribucion OCI pura y transferencia Docker real (skip explicito sin daemon/archivo)"
	@echo "  make test-coverage     Cobertura de pruebas unitarias de packages"
	@echo "  make test-integration  Instalacion/eliminacion en contenedor Arch (Docker; excluido de make test/CI hosted)"
	@echo "  make status            Estado de artefactos y git"
	@echo "  make clean             Elimina out/ y work/"
	@echo "  Build: define ZANKOURIA_ARCH_SNAPSHOT_ID, ZANKOURIA_ARCH_SNAPSHOT_DIR,"
	@echo "         ZANKOURIA_ARCH_SNAPSHOT_LOCK y ZANKOURIA_TRUST_DOMAIN (snapshot D;"
	@echo "         exige verify-arch-snapshot con contrato experimental v1, pin"
	@echo "         config/verify-arch-snapshot.sha256 e inputs exactos) o, solo"
	@echo "         para prueba, ZANKOURIA_ALLOW_ROLLING_EXPERIMENTAL=1"
	@echo "         (NON-REPRODUCIBLE). release-candidate/production-release fallan"
	@echo "         cerrado mientras falte la cadena de confianza (ZK-030/ZK-007)."

deps:
	bash scripts/fetch-dependencies.sh

check-deps:
	bash scripts/fetch-dependencies.sh --check

verify-deps:
	ZANKOURIA_PACKAGES_DIR="$(PKGS)" ZANKOURIA_BRANDING_DIR="$(BRANDING)" bash scripts/fetch-dependencies.sh --verify

validate:
	ZANKOURIA_PACKAGES_DIR="$(PKGS)" ZANKOURIA_BRANDING_DIR="$(BRANDING)" bash scripts/validate-packages.sh

build-packages:
	ZANKOURIA_PACKAGES_DIR="$(PKGS)" ZANKOURIA_BRANDING_DIR="$(BRANDING)" bash scripts/build-packages.sh

build-package:
	@test -n "$(PKG)" || (echo "Uso: make build-package PKG=<nombre>" >&2; exit 1)
	ZANKOURIA_PACKAGES_DIR="$(PKGS)" ZANKOURIA_BRANDING_DIR="$(BRANDING)" \
		ZANKOURIA_ONLY_PACKAGE="$(PKG)" bash scripts/build-packages.sh --package "$(PKG)"

build-repository:
	bash scripts/build-repository.sh

build-iso:
	bash scripts/build-iso.sh

test: verify-deps test-unit test-contracts

test-unit: verify-deps
	$(MAKE) -C "$(PKGS)" test

test-contracts: verify-deps test-build-contract test-snapshot-contract test-static test-zk032 test-ci

test-build-contract:
	python3 -m unittest discover -s tests/build-contract -p 'test_*.py' -v

test-snapshot-contract:
	python3 -m unittest discover -s tests/snapshot-contract -p 'test_*.py' -v

test-static:
	@test -d "$${ARCHISO_RELENG:-/usr/share/archiso/configs/releng}" || { echo "ERROR: test-static requiere el perfil releng de archiso (instala archiso o define ARCHISO_RELENG)" >&2; exit 1; }
	python3 -m unittest discover -s tests/static -p 'test_*.py' -v

test-zk032:
	@command -v gpg >/dev/null 2>&1 || { echo "ERROR: test-zk032 requiere gpg (instala gnupg)" >&2; exit 1; }
	python3 -m unittest discover -s tests/zk032 -p 'test_*.py' -v

test-ci:
	python3 -m unittest discover -s tests/ci -p 'test_*.py' -v

test-image:
	python3 -m unittest discover -s tests/ci -p 'test_builder_image*.py' -v
	python3 -m unittest discover -s tests/ci -p 'test_oci_*.py' -v

test-coverage:
	$(MAKE) -C "$(PKGS)" test-coverage

# Requiere daemon Docker, imagen Arch y artefactos out/packages + out/zankouria-dev-key.env.
# Excluido de make test y del CI hosted: no es determinista y usa red host/dependencias externas.
test-integration:
	@if ! command -v docker >/dev/null 2>&1; then echo "ERROR: test-integration requiere Docker (excluido de CI hosted)" >&2; exit 1; fi
	@if [ ! -f out/zankouria-dev-key.env ] || ! ls out/packages/*.pkg.tar.zst >/dev/null 2>&1; then echo "ERROR: test-integration requiere make build-packages y make build-repository (out/packages y out/zankouria-dev-key.env)" >&2; exit 1; fi
	bash tests/integration/run.sh

status:
	@echo "== Git =="; git status --short | head -20
	@echo "== Dependencias =="; grep -E '^ZANKOURIA_.*_(URL|SHA)=' dependencies.lock 2>/dev/null; \
	for d in deps/zankouria-packages deps/zankouria-branding; do \
		[ -d "$$d/.git" ] && echo "$$d $$(git -C "$$d" rev-parse --short HEAD)"; \
	done
	@echo "== Paquetes =="; find out/packages -name '*.pkg.tar.zst' 2>/dev/null | sort
	@echo "== Repositorio =="; ls -la out/repo/x86_64 2>/dev/null | head -10
	@echo "== ISOs =="; ls -la out/iso 2>/dev/null

clean:
	rm -rf out work
