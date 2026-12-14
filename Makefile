ROOT := $(shell pwd)
SHELL := /bin/bash

.PHONY: help validate build-packages build-repository build-iso test test-unit test-coverage test-integration clean status

help:
	@echo "Zankouria Linux 0.1 — objetivos disponibles:"
	@echo "  make validate          Valida PKGBUILDs, scripts y pruebas unitarias"
	@echo "  make build-packages    Construye los paquetes Zankouria (sin firmar)"
	@echo "  make build-repository  Genera el repositorio y firma (requiere clave dev)"
	@echo "  make build-iso         Construye la ISO en contenedor aislado"
	@echo "  make test              Pruebas unitarias"
	@echo "  make test-integration  Instalación y eliminación en contenedor Arch"
	@echo "  make status            Estado de artefactos y git"
	@echo "  make clean             Elimina out/ y work/"

validate:
	bash scripts/validate-packages.sh

build-packages:
	bash scripts/build-packages.sh

build-repository:
	bash scripts/build-repository.sh

build-iso:
	bash scripts/build-iso.sh

test: test-unit

test-unit:
	python3 -m unittest discover -s tests/unit -v

test-coverage:
	python3 -m coverage run --source=packages/tools/zankouria-cli/zankourialib -m unittest discover -s tests/unit
	python3 -m coverage report -m

test-integration:
	bash tests/integration/run.sh

status:
	@echo "== Git =="; git status --short | head -20
	@echo "== Paquetes =="; find out/packages -name '*.pkg.tar.zst' 2>/dev/null | sort
	@echo "== Repositorio =="; ls -la out/repo/x86_64 2>/dev/null | head -10
	@echo "== ISOs =="; ls -la out/iso 2>/dev/null

clean:
	rm -rf out work
