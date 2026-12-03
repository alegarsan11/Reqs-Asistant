#!/bin/bash
# Instalación completa de Reqs-Asistant en Debian 11 (bullseye).
#
#   ./install_debian11.sh            # todo: paquetes, Python 3.12, venv, Ollama, modelo, documentos
#
# Variables opcionales:
#   INSECURE=1        (por defecto) descarga sin verificar certificados SSL. INSECURE=0 los verifica.
#   CA_CERT=/ruta.crt certificado raíz de tu proxy/empresa: se instala en el sistema (lo correcto
#                     si hay inspección SSL; con él no hace falta INSECURE).
#   PY_VERSION=3.12.x versión de Python a compilar (por defecto la última 3.12 publicada).
#   SKIP_OLLAMA=1     no instala Ollama.   SKIP_MODEL=1  no descarga el modelo.
#   SKIP_DOCS=1       no descarga la guía pública de FAA/NASA a standards/publicos.
#   REQS_AI_MODEL     modelo a descargar (por defecto el de .env o el de config.py).
#
# AVISO: con INSECURE=1 nada garantiza que lo descargado no se haya alterado por el camino.
# Úsalo solo en una red de confianza (por ejemplo, un proxy corporativo que intercepta SSL).

set -euo pipefail

cd "$(dirname "$(readlink -f "$0")")"

INSECURE="${INSECURE:-1}"
VENV="venv"
PY_FALLBACK="3.12.8"
ARCH_RAW="$(uname -m)"

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[0;33m'
RED='\033[0;31m'
NC='\033[0m'
info() { echo -e "${BLUE}==> $*${NC}"; }
ok()   { echo -e "${GREEN}[OK]${NC} $*"; }
warn() { echo -e "${YELLOW}[AVISO]${NC} $*"; }
fail() { echo -e "${RED}[ERROR]${NC} $*" >&2; exit 1; }

if [ "$(id -u)" -eq 0 ]; then
    SUDO=""
    warn "Se ejecuta como root: el entorno virtual quedará a nombre de root."
else
    command -v sudo >/dev/null || fail "Hace falta sudo (o ejecutar como root)."
    SUDO="sudo"
fi

if [ "$INSECURE" = "1" ]; then
    CURL=(curl -fL -k --retry 3)
    APT_OPTS=(-o Acquire::https::Verify-Peer=false -o Acquire::https::Verify-Host=false)
    PIP_HOSTS=(pypi.org files.pythonhosted.org pypi.python.org)
    warn "Modo INSECURE=1: las descargas NO verifican certificados SSL."
else
    CURL=(curl -fL --retry 3)
    APT_OPTS=()
    PIP_HOSTS=()
fi

# --- 0. Comprobaciones -------------------------------------------------------------------

check_system() {
    if [ -r /etc/os-release ]; then
        # shellcheck source=/dev/null
        . /etc/os-release
        if [ "${ID:-}" != "debian" ] || [ "${VERSION_ID:-}" != "11" ]; then
            warn "Pensado para Debian 11; este sistema es ${PRETTY_NAME:-desconocido}. Sigo igualmente."
        fi
    fi
    case "$ARCH_RAW" in
        x86_64) OLLAMA_ARCH="amd64" ;;
        aarch64|arm64) OLLAMA_ARCH="arm64" ;;
        *) fail "Arquitectura no soportada por Ollama: $ARCH_RAW" ;;
    esac
}

# --- 1. Paquetes del sistema -------------------------------------------------------------

PACKAGES=(
    ca-certificates curl git openssl xz-utils zstd pciutils
    build-essential pkg-config libssl-dev zlib1g-dev libbz2-dev libreadline-dev
    libsqlite3-dev libffi-dev liblzma-dev libncursesw5-dev libgdbm-dev uuid-dev tk-dev
    poppler-utils sqlite3
)

apt_install() {
    $SUDO apt-get "${APT_OPTS[@]}" "$@" update &&
        $SUDO env DEBIAN_FRONTEND=noninteractive \
            apt-get "${APT_OPTS[@]}" "$@" install -y "${PACKAGES[@]}"
}

# Debian 11 ya no tiene soporte: los mirrors retiran paquetes de seguridad (404) y quedan
# en archive.debian.org. Se reescriben las fuentes de Debian (con copia .reqs-bak).
use_debian_archive() {
    warn "Los repositorios de Debian 11 fallan: paso a archive.debian.org"
    local file
    for file in /etc/apt/sources.list /etc/apt/sources.list.d/*.list; do
        [ -f "$file" ] || continue
        $SUDO cp -n "$file" "$file.reqs-bak"
        $SUDO sed -i -E \
            -e 's#https?://(deb|security|ftp\.[a-z]+)\.debian\.org/debian-security#http://archive.debian.org/debian-security#g' \
            -e 's#https?://(deb|ftp\.[a-z]+)\.debian\.org/debian([ /])#http://archive.debian.org/debian\2#g' \
            "$file"
    done
}

install_packages() {
    info "Instalando paquetes del sistema..."
    if ! apt_install; then
        use_debian_archive
        # Los ficheros Release del archivo están caducados a propósito.
        apt_install -o Acquire::Check-Valid-Until=false ||
            fail "apt no pudo instalar los paquetes ni desde archive.debian.org"
    fi
    ok "Paquetes del sistema instalados"
}

install_ca_cert() {
    [ -n "${CA_CERT:-}" ] || return 0
    [ -f "$CA_CERT" ] || fail "No existe CA_CERT=$CA_CERT"
    info "Instalando el certificado raíz $CA_CERT en el sistema..."
    $SUDO cp "$CA_CERT" /usr/local/share/ca-certificates/reqs-asistant-ca.crt
    $SUDO update-ca-certificates
    ok "Certificado instalado"
}

# --- 2. Python >= 3.11 -------------------------------------------------------------------

python_ok() {
    command -v "$1" >/dev/null 2>&1 &&
        "$1" -c 'import sys, ssl, sqlite3; sys.exit(sys.version_info < (3, 11))' >/dev/null 2>&1
}

find_python() {
    for candidate in python3.13 python3.12 python3.11 python3; do
        if python_ok "$candidate"; then
            PYTHON="$(command -v "$candidate")"
            return 0
        fi
    done
    return 1
}

latest_python_312() {
    "${CURL[@]}" -s https://www.python.org/ftp/python/ 2>/dev/null |
        grep -o '3\.12\.[0-9]*/' | tr -d / | sort -V | tail -n 1
}

build_python() {
    local version="${PY_VERSION:-}"
    if [ -z "$version" ]; then
        version="$(latest_python_312 || true)"
        version="${version:-$PY_FALLBACK}"
    fi
    local work
    work="$(mktemp -d)"
    info "Debian 11 trae Python 3.9; compilando Python $version (unos minutos)..."
    if ! "${CURL[@]}" -s -o "$work/python.tgz" \
        "https://www.python.org/ftp/python/$version/Python-$version.tgz"; then
        warn "No se pudo descargar $version; pruebo con $PY_FALLBACK"
        version="$PY_FALLBACK"
        "${CURL[@]}" -s -o "$work/python.tgz" \
            "https://www.python.org/ftp/python/$version/Python-$version.tgz"
    fi
    tar -xzf "$work/python.tgz" -C "$work"
    (
        cd "$work/Python-$version"
        ./configure --prefix=/usr/local --with-ensurepip=install --enable-loadable-sqlite-extensions \
            >"$work/configure.log" 2>&1 || { tail -n 30 "$work/configure.log"; exit 1; }
        make -j"$(nproc)" >"$work/make.log" 2>&1 || { tail -n 30 "$work/make.log"; exit 1; }
        # altinstall: no sustituye al python3 del sistema (apt depende de él).
        $SUDO make altinstall >"$work/install.log" 2>&1 || { tail -n 30 "$work/install.log"; exit 1; }
    )
    rm -rf "$work"
    PYTHON="/usr/local/bin/python${version%.*}"
    python_ok "$PYTHON" || fail "Python $version se compiló pero no tiene ssl o sqlite3."
    ok "Python $version instalado en $PYTHON"
}

# --- 3. Entorno virtual y dependencias del proyecto -------------------------------------

setup_venv() {
    if [ -d "$VENV" ] && ! python_ok "$VENV/bin/python"; then
        warn "El entorno '$VENV' usa un Python anterior a 3.11: lo recreo."
        rm -rf "$VENV"
    fi
    if [ ! -d "$VENV" ]; then
        info "Creando el entorno virtual con $PYTHON..."
        "$PYTHON" -m venv "$VENV"
    fi
    if [ "${#PIP_HOSTS[@]}" -gt 0 ]; then
        # pip lee este fichero en cada uso del venv, también cuando run.sh reinstala.
        {
            echo "[global]"
            echo "trusted-host ="
            for host in "${PIP_HOSTS[@]}"; do echo "    $host"; done
        } >"$VENV/pip.conf"
    else
        rm -f "$VENV/pip.conf"
    fi
    info "Instalando dependencias de Python (Flask, Robot Framework, pytest, ruff)..."
    "$VENV/bin/python" -m pip install --quiet --upgrade pip
    "$VENV/bin/python" -m pip install --quiet -e ".[dev]"
    "$VENV/bin/python" -c 'import flask, pytest, robot, reqs_asistant'
    touch "$VENV/.reqs-installed"
    ok "Dependencias del proyecto instaladas en $VENV"
}

# --- 4. Ollama ---------------------------------------------------------------------------

install_ollama() {
    if command -v ollama >/dev/null 2>&1; then
        ok "Ollama ya está instalado ($(ollama --version 2>/dev/null | tail -n 1))"
    else
        info "Descargando Ollama ($OLLAMA_ARCH)..."
        local base="https://ollama.com/download/ollama-linux-$OLLAMA_ARCH"
        $SUDO mkdir -p /usr/local/lib/ollama
        if "${CURL[@]}" -sI "$base.tar.zst" >/dev/null 2>&1; then
            "${CURL[@]}" --progress-bar "$base.tar.zst" | zstd -d | $SUDO tar -xf - -C /usr/local
        else
            "${CURL[@]}" --progress-bar "$base.tgz" | $SUDO tar -xzf - -C /usr/local
        fi
        command -v ollama >/dev/null || fail "No se encontró el binario de Ollama tras extraerlo."
        ok "Ollama instalado en /usr/local/bin/ollama"
    fi

    if ! id ollama >/dev/null 2>&1; then
        $SUDO useradd -r -s /bin/false -U -m -d /usr/share/ollama ollama
    fi
    for group in render video; do
        if getent group "$group" >/dev/null; then
            $SUDO usermod -a -G "$group" ollama
        fi
    done
    if [ -n "$SUDO" ]; then
        $SUDO usermod -a -G ollama "$(whoami)"
    fi

    $SUDO tee /etc/systemd/system/ollama.service >/dev/null <<EOF
[Unit]
Description=Ollama Service
After=network-online.target

[Service]
ExecStart=/usr/local/bin/ollama serve
User=ollama
Group=ollama
Restart=always
RestartSec=3
Environment="PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

[Install]
WantedBy=default.target
EOF
    if [ -d /run/systemd/system ]; then
        $SUDO systemctl daemon-reload
        $SUDO systemctl enable --now ollama >/dev/null 2>&1
        $SUDO systemctl restart ollama
    else
        warn "systemd no está activo: arranco 'ollama serve' en segundo plano."
        nohup ollama serve >/tmp/ollama.log 2>&1 &
    fi
    wait_ollama || fail "Ollama no responde en http://127.0.0.1:11434"
    ok "Servicio Ollama en marcha"
}

wait_ollama() {
    for _ in $(seq 1 30); do
        curl -s -o /dev/null http://127.0.0.1:11434/api/version && return 0
        sleep 1
    done
    return 1
}

# Ollama (Go) no permite desactivar la verificación SSL. Si el registro presenta un certificado
# que el sistema no conoce (proxy que intercepta SSL), se confía en esa cadena SOLO para el
# servicio de Ollama, mediante SSL_CERT_FILE, sin tocar los certificados del sistema.
trust_registry_chain_for_ollama() {
    local bundle=/etc/ollama/ca-bundle.pem
    info "Confiando en la cadena SSL que presenta registry.ollama.ai (solo para Ollama)..."
    $SUDO mkdir -p /etc/ollama
    {
        cat /etc/ssl/certs/ca-certificates.crt
        openssl s_client -showcerts -servername registry.ollama.ai \
            -connect registry.ollama.ai:443 </dev/null 2>/dev/null |
            sed -n '/-----BEGIN CERTIFICATE-----/,/-----END CERTIFICATE-----/p'
    } | $SUDO tee "$bundle" >/dev/null
    $SUDO mkdir -p /etc/systemd/system/ollama.service.d
    printf '[Service]\nEnvironment="SSL_CERT_FILE=%s"\n' "$bundle" |
        $SUDO tee /etc/systemd/system/ollama.service.d/ssl.conf >/dev/null
    if [ -d /run/systemd/system ]; then
        $SUDO systemctl daemon-reload
        $SUDO systemctl restart ollama
    else
        pkill -f "ollama serve" || true
        SSL_CERT_FILE="$bundle" nohup ollama serve >/tmp/ollama.log 2>&1 &
    fi
    wait_ollama
}

pull_model() {
    local model="${REQS_AI_MODEL:-}"
    if [ -z "$model" ] && [ -f .env ]; then
        model="$(sed -n 's/^REQS_AI_MODEL=//p' .env | tail -n 1 | tr -d '"'"'"'')"
    fi
    if [ -z "$model" ]; then
        model="$("$VENV/bin/python" -c 'from reqs_asistant.config import Settings; print(Settings().ai_model)')"
    fi
    info "Descargando el modelo $model (puede ocupar varios GB)..."
    if ollama pull "$model"; then
        ok "Modelo $model disponible"
        return 0
    fi
    if [ "$INSECURE" = "1" ]; then
        trust_registry_chain_for_ollama
        ollama pull "$model" && { ok "Modelo $model disponible"; return 0; }
    fi
    fail "No se pudo descargar $model. Si hay un proxy con inspección SSL, repite con CA_CERT=/ruta/ca.crt"
}

# --- 5. Documentos públicos de consulta --------------------------------------------------

download_docs() {
    local dir=standards/publicos
    mkdir -p "$dir"
    info "Descargando guía pública (FAA/NASA) a $dir..."
    local -A docs=(
        [faa-ac-20-115d.pdf]="https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_20-115D.pdf"
        [faa-order-8110-49a.pdf]="https://www.faa.gov/documentLibrary/media/Order/FAA_Order_8110.49A.pdf"
        [faa-ar-08-32-requirements-handbook.pdf]="https://www.faa.gov/sites/faa.gov/files/aircraft/air_cert/design_approvals/air_software/AR-08-32.pdf"
        [nasa-tm-2001-210876-mcdc-tutorial.pdf]="https://shemesh.larc.nasa.gov/fm/papers/Hayhurst-2001-tm210876-MCDC.pdf"
    )
    local name
    for name in "${!docs[@]}"; do
        if [ ! -s "$dir/$name" ]; then
            "${CURL[@]}" -s -A "Mozilla/5.0" -o "$dir/$name" "${docs[$name]}" ||
                { warn "No se pudo descargar $name"; rm -f "$dir/$name"; continue; }
        fi
        [ -s "$dir/${name%.pdf}.txt" ] || pdftotext -layout "$dir/$name" "$dir/${name%.pdf}.txt"
    done
    ok "Documentos en $dir (ignorados por git)"
}

# --- Principal ---------------------------------------------------------------------------

main() {
    check_system
    install_packages
    install_ca_cert
    if find_python; then
        ok "Python válido: $PYTHON ($("$PYTHON" --version))"
    else
        build_python
    fi
    setup_venv
    if [ "${SKIP_OLLAMA:-0}" != "1" ]; then
        install_ollama
        [ "${SKIP_MODEL:-0}" = "1" ] || pull_model
    fi
    [ "${SKIP_DOCS:-0}" = "1" ] || download_docs

    echo
    ok "Instalación completa."
    echo "  Comprobar:      ./run.sh check"
    echo "  Arrancar web:   ./run.sh            (http://127.0.0.1:8000)"
    echo "  Pruebas:        ./run.sh test"
    if [ -n "$SUDO" ] && [ "${SKIP_OLLAMA:-0}" != "1" ]; then
        echo "  (Cierra sesión y vuelve a entrar para pertenecer al grupo 'ollama'.)"
    fi
}

main "$@"
