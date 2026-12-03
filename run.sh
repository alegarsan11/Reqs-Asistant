#!/bin/bash

# Script de preparación, comprobación y lanzamiento de Reqs-Asistant
# Compatible con Debian y Arch Linux

set -e

# Ir siempre a la raíz del proyecto
cd "$(dirname "$(readlink -f "$0")")"

VENV="venv"
STAMP="$VENV/.reqs-installed"
PYTHON="${PYTHON:-python3}"

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[0;33m'
RED='\033[0;31m'
NC='\033[0m'

info() { echo -e "${BLUE}$*${NC}"; }
ok()   { echo -e "${GREEN}[OK]${NC} $*"; }
warn() { echo -e "${YELLOW}[AVISO]${NC} $*"; }
fail() { echo -e "${RED}[ERROR]${NC} $*"; }

usage() {
    cat <<'EOF'
Uso: ./run.sh [comando]

  web          Prepara el entorno si hace falta y arranca la interfaz web (por defecto)
  setup        Crea el entorno virtual, instala las dependencias y comprueba el sistema
  check        Comprueba el sistema sin instalar nada
  test         Prepara el entorno si hace falta y ejecuta las pruebas
  help         Muestra esta ayuda
  --ids ID...  Genera las pruebas Robot Framework de los requisitos indicados
  --validate   Revisa los requisitos (todos, o --ids) frente a DO-178C y escribe el informe

La variable PYTHON permite elegir el intérprete (por defecto: python3).
EOF
}

python_is_supported() {
    "$1" -c 'import sys; sys.exit(sys.version_info < (3, 11))' >/dev/null 2>&1
}

dependencies_are_installed() {
    "$VENV/bin/python" -c 'import flask, pytest, robot, reqs_asistant' >/dev/null 2>&1
}

load_env() {
    if [ -f .env ]; then
        info "Cargando variables de .env..."
        set -a
        source .env
        set +a
    fi
}

install_dependencies() {
    if [ ! -d "$VENV" ]; then
        if ! python_is_supported "$PYTHON"; then
            fail "Se necesita Python 3.11 o superior ('$PYTHON' no existe o es anterior)."
            exit 1
        fi
        info "Creando entorno virtual..."
        if ! "$PYTHON" -m venv "$VENV"; then
            fail "No se pudo crear el entorno virtual (en Debian: sudo apt install python3-venv)."
            exit 1
        fi
    fi
    if ! python_is_supported "$VENV/bin/python"; then
        fail "El entorno '$VENV' está roto o usa Python anterior a 3.11. Bórralo y repite."
        exit 1
    fi
    info "Instalando dependencias..."
    "$VENV/bin/python" -m pip install --quiet --upgrade pip
    "$VENV/bin/python" -m pip install --quiet -e ".[dev]"
    touch "$STAMP"
}

prepare() {
    if [ ! -f "$STAMP" ] || [ pyproject.toml -nt "$STAMP" ] || ! dependencies_are_installed; then
        install_dependencies
    fi
    source "$VENV/bin/activate"
}

check_ollama() {
    "$VENV/bin/python" - <<'PY'
import json
import sys
import urllib.request

from reqs_asistant.config import Settings

settings = Settings.from_env()
url = settings.ai_base_url.rstrip("/")
model = settings.ai_model
wanted = model if ":" in model else f"{model}:latest"
try:
    with urllib.request.urlopen(f"{url}/api/tags", timeout=5) as response:
        names = [item["name"] for item in json.load(response)["models"]]
except (OSError, ValueError, KeyError, TypeError) as exc:
    print(f"[ERROR] Ollama no responde en {url} ({exc}). Arráncalo con: ollama serve")
    sys.exit(1)
print(f"[OK] Ollama responde en {url}")
if wanted not in names:
    print(f"[ERROR] Falta el modelo {model}. Descárgalo con: ollama pull {model}")
    sys.exit(1)
print(f"[OK] Modelo {model} disponible")
PY
}

check_system() {
    local status=0
    info "Comprobando el sistema..."

    if [ -f .env ]; then
        ok "Fichero .env presente"
    else
        warn "No hay fichero .env: se usan los valores por defecto"
    fi

    if [ ! -x "$VENV/bin/python" ]; then
        if python_is_supported "$PYTHON"; then
            ok "Python 3.11 o superior disponible"
        else
            fail "Se necesita Python 3.11 o superior"
        fi
        fail "No hay entorno virtual. Ejecuta: ./run.sh setup"
        return 1
    fi

    if python_is_supported "$VENV/bin/python"; then
        ok "Python del entorno virtual compatible"
    else
        fail "El entorno virtual usa Python anterior a 3.11 o está roto"
        return 1
    fi

    if dependencies_are_installed; then
        ok "Dependencias instaladas"
    else
        fail "Faltan dependencias. Ejecuta: ./run.sh setup"
        return 1
    fi

    if ! command -v ollama >/dev/null 2>&1; then
        warn "El comando 'ollama' no está instalado (no hace falta si usas un servidor remoto)"
    fi
    check_ollama || status=1

    return "$status"
}

command_name="${1:-web}"

case "$command_name" in
    help|-h|--help)
        usage
        ;;
    setup)
        load_env
        install_dependencies
        check_system
        ;;
    check)
        load_env
        check_system
        ;;
    test)
        load_env
        prepare
        info "Ejecutando pruebas..."
        pytest -q
        ;;
    web)
        load_env
        prepare
        check_ollama || warn "La web arrancará, pero el chat fallará hasta resolver lo anterior"
        info "Iniciando la interfaz web en http://127.0.0.1:8000"
        python -m reqs_asistant web
        ;;
    *)
        load_env
        prepare
        python -m reqs_asistant "$@"
        ;;
esac
