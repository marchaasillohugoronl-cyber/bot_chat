#!/bin/bash
# Instalador de Jarvis + Ollama para Arch Linux

set -e
CYAN='\033[96m' VERDE='\033[92m' AMARILLO='\033[93m' ROJO='\033[91m' RESET='\033[0m'

info()  { echo -e "${CYAN}[*] $1${RESET}"; }
ok()    { echo -e "${VERDE}[✓] $1${RESET}"; }
warn()  { echo -e "${AMARILLO}[!] $1${RESET}"; }
error() { echo -e "${ROJO}[✗] $1${RESET}"; exit 1; }

echo -e "${CYAN}"
echo "  ╔════════════════════════════════════╗"
echo "  ║   Instalador JARVIS — Arch Linux   ║"
echo "  ╚════════════════════════════════════╝"
echo -e "${RESET}"

# 1. Ollama
if ! command -v ollama &>/dev/null; then
    info "Instalando Ollama..."
    curl -fsSL https://ollama.com/install.sh | sh
    ok "Ollama instalado"
else
    ok "Ollama ya instalado: $(ollama --version)"
fi

# 2. Activar servicio Ollama
info "Activando servicio Ollama..."
sudo systemctl enable --now ollama
sleep 2
ok "Servicio Ollama activo"

# 3. Descargar modelo
MODEL="llama3.2"
info "Descargando modelo $MODEL (puede tardar varios minutos)..."
ollama pull $MODEL
ok "Modelo $MODEL listo"

# 4. Python y dependencias
info "Verificando Python y dependencias..."
if ! python3 -c "import requests" &>/dev/null; then
    if command -v pip3 &>/dev/null; then
        pip3 install --user requests
    else
        sudo pacman -S --noconfirm python-requests
    fi
fi
ok "Dependencias Python OK"

# 5. Copiar jarvis.py
DESTINO="$HOME/.local/bin/jarvis.py"
mkdir -p "$HOME/.local/bin"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ -f "$SCRIPT_DIR/jarvis.py" ]; then
    cp "$SCRIPT_DIR/jarvis.py" "$DESTINO"
    chmod +x "$DESTINO"
    ok "jarvis.py copiado a $DESTINO"
else
    warn "No encontré jarvis.py en el directorio actual. Cópialo manualmente a $DESTINO"
fi

# 6. Crear lanzador 'jarvis'
LAUNCHER="$HOME/.local/bin/jarvis"
cat > "$LAUNCHER" << 'EOF'
#!/bin/bash
python3 "$HOME/.local/bin/jarvis.py" "$@"
EOF
chmod +x "$LAUNCHER"
ok "Comando 'jarvis' creado en $LAUNCHER"

# 7. Agregar al PATH si no está
if [[ ":$PATH:" != *":$HOME/.local/bin:"* ]]; then
    warn "Agrega esto a tu ~/.bashrc o ~/.zshrc:"
    echo '    export PATH="$HOME/.local/bin:$PATH"'
    echo ""
    read -p "  ¿Quieres que lo agregue automáticamente? [s/N] " resp
    if [[ "$resp" =~ ^[sS]$ ]]; then
        echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.bashrc"
        echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.zshrc" 2>/dev/null || true
        ok "PATH actualizado"
    fi
fi

echo ""
ok "Instalación completa"
echo ""
echo -e "${CYAN}  Para usar Jarvis:${RESET}"
echo "    jarvis"
echo ""
echo -e "${CYAN}  Modelos alternativos (más rápidos):${RESET}"
echo "    ollama pull mistral       # 7B — equilibrado"
echo "    ollama pull gemma2:2b     # 2B — muy rápido"
echo "    ollama pull phi3:mini     # 3B — eficiente"
echo ""
echo -e "${CYAN}  Para cambiar el modelo edita jarvis.py y cambia MODEL=...:${RESET}"
echo "    nano $DESTINO"
