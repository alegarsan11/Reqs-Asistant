#!/bin/bash

# Script de lanzamiento para Reqs-Asistant
# Compatible con Debian y Arch Linux

set -e

# Colores para la salida
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}Configurando entorno de Reqs-Asistant...${NC}"

# Crear entorno virtual si no existe
if [ ! -d "venv" ]; then
    echo "Creando entorno virtual..."
    python3 -m venv venv
fi

# Activar entorno virtual
source venv/bin/activate

# Cargar variables de entorno desde .env si existe
if [ -f .env ]; then
    echo "Cargando variables de .env..."
    export $(grep -v '^#' .env | xargs)
fi

# Instalar/Actualizar dependencias
echo "Instalando dependencias..."
pip install --upgrade pip
pip install .

echo -e "${GREEN}¡Listo! Iniciando aplicación...${NC}"
echo "Uso: ./run.sh [test]"

if [ "$1" == "test" ]; then
    echo "Ejecutando pruebas..."
    pytest -q
else
    streamlit run src/reqs_asistant/web.py
fi
