
#!/bin/bash

# Script de lanzamiento para Reqs-Asistant
# Compatible con Debian y Arch Linux

set -e

# Ir siempre a la raíz del proyecto
cd "$(dirname "$(readlink -f "$0")")"

GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}Configurando entorno de Reqs-Asistant...${NC}"

if [ ! -d "venv" ]; then
    echo "Creando entorno virtual..."
    python3 -m venv venv
fi

source venv/bin/activate

if [ -f .env ]; then
    echo "Cargando variables de .env..."
    set -a
    source .env
    set +a
fi

echo "Instalando dependencias..."
pip install --upgrade pip
pip install .

echo -e "${GREEN}¡Listo! Iniciando aplicación...${NC}"

if [ "$1" == "test" ]; then
    echo "Ejecutando pruebas..."
    pytest -q
elif [ "$1" == "web" ] || [ -z "$1" ]; then
    python3 -m reqs_asistant web
else
    python3 -m reqs_asistant "$@"
fi
