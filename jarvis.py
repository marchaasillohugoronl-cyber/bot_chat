#!/usr/bin/env python3
"""
JARVIS - Asistente de voz/texto con Ollama para Arch Linux
Abre programas, ejecuta comandos y responde preguntas.
"""

import subprocess
import os
import sys
import json
import re
import requests
from datetime import datetime

# ─── CONFIGURACIÓN ────────────────────────────────────────────────────────────
OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "llama3.2"          # Cambia a tu modelo preferido (llama3.2, mistral, gemma2, etc.)
JARVIS_NAME = "Jarvis"
USER_NAME = "Jefe"
# ──────────────────────────────────────────────────────────────────────────────

# Mapa de programas: nombre hablado → comando real
PROGRAMAS = {
    # Navegadores
    "brave": "brave",
    "brave browser": "brave",
    "firefox": "firefox",
    "chrome": "google-chrome-stable",
    "chromium": "chromium",
    # Editores
    "code": "code",
    "vscode": "code",
    "visual studio": "code",
    "neovim": "kitty nvim",
    "vim": "vim",
    "nano": "nano",
    "gedit": "gedit",
    # Terminales
    "terminal": "kitty",
    "kitty": "kitty",
    "alacritty": "alacritty",
    "konsole": "konsole",
    # Música
    "spotify": "spotify",
    "rhythmbox": "rhythmbox",
    "cmus": "kitty cmus",
    # Comunicación
    "discord": "discord",
    "telegram": "telegram-desktop",
    "whatsapp": "brave --app=https://web.whatsapp.com",
    # Utilidades
    "explorador": "thunar",
    "archivos": "thunar",
    "thunar": "thunar",
    "calculadora": "galculator",
    "monitor": "htop",
    "htop": "kitty htop",
    "gestor de tareas": "kitty htop",
    # Ofimática
    "libreoffice": "libreoffice",
    "writer": "libreoffice --writer",
    "calc": "libreoffice --calc",
    "impress": "libreoffice --impress",
    # Sistema
    "configuracion": "gnome-control-center",
    "configuración": "gnome-control-center",
    "pantallazos": "flameshot gui",
    "screenshot": "flameshot gui",
}

# Comandos de sistema permitidos
COMANDOS_SISTEMA = {
    "apagar": "shutdown now",
    "reiniciar": "reboot",
    "suspender": "systemctl suspend",
    "bloquear": "loginctl lock-session",
    "actualizar sistema": "pkexec pacman -Syu --noconfirm",
    "limpiar cache": "paccache -r",
    "uso de disco": "df -h",
    "uso de memoria": "free -h",
    "procesos": "ps aux --sort=-%cpu | head -15",
    "temperatura": "sensors 2>/dev/null || echo 'Instala lm_sensors para ver temperatura'",
    "ip": "ip addr show",
    "wifi": "nmcli device wifi list",
    "bateria": "cat /sys/class/power_supply/BAT*/capacity 2>/dev/null || echo 'Sin batería detectada'",
}

COLORES = {
    "reset": "\033[0m",
    "azul": "\033[94m",
    "verde": "\033[92m",
    "rojo": "\033[91m",
    "amarillo": "\033[93m",
    "cyan": "\033[96m",
    "gris": "\033[90m",
    "bold": "\033[1m",
}

def color(texto, c):
    return f"{COLORES.get(c,'')}{texto}{COLORES['reset']}"

def banner():
    print(color("""
    ╔══════════════════════════════════════════╗
    ║   J.A.R.V.I.S  —  Ollama Edition        ║
    ║   Just A Rather Very Intelligent System  ║
    ╚══════════════════════════════════════════╝
    """, "cyan"))
    print(color(f"  Modelo: {MODEL}  |  {datetime.now().strftime('%A %d/%m/%Y %H:%M')}\n", "gris"))

def hablar(texto):
    """Muestra la respuesta con formato Jarvis"""
    print(color(f"\n  {JARVIS_NAME} › ", "cyan") + texto + "\n")

def escuchar():
    """Lee el input del usuario"""
    try:
        entrada = input(color(f"  {USER_NAME} › ", "verde")).strip()
        return entrada
    except (KeyboardInterrupt, EOFError):
        return "salir"

def abrir_programa(nombre):
    """Abre un programa en segundo plano"""
    cmd = PROGRAMAS.get(nombre.lower())
    if cmd:
        try:
            subprocess.Popen(
                cmd.split(),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True
            )
            return True, f"Abriendo {nombre}..."
        except FileNotFoundError:
            return False, f"No encontré el ejecutable '{cmd.split()[0]}'. ¿Está instalado?"
    return False, None

def ejecutar_comando(cmd_texto):
    """Ejecuta un comando del sistema y retorna la salida"""
    try:
        resultado = subprocess.run(
            cmd_texto, shell=True,
            capture_output=True, text=True, timeout=15
        )
        salida = resultado.stdout.strip() or resultado.stderr.strip()
        return salida if salida else "Comando ejecutado sin salida."
    except subprocess.TimeoutExpired:
        return "El comando tardó demasiado y fue cancelado."
    except Exception as e:
        return f"Error al ejecutar: {e}"

def detectar_intencion_local(texto):
    """
    Detecta intenciones sin necesitar a Ollama para comandos simples.
    Retorna (tipo, dato) o (None, None) si no detecta nada.
    """
    t = texto.lower().strip()

    # Salir
    if t in ["salir", "exit", "quit", "adiós", "adios", "bye", "cerrar"]:
        return "salir", None

    # Abrir programa
    for trigger in ["abre ", "abrir ", "ejecuta ", "inicia ", "lanza ", "open "]:
        if t.startswith(trigger):
            prog = t[len(trigger):].strip()
            # Quitar palabras sobrantes
            for w in ["el ", "la ", "los ", "please", "por favor"]:
                prog = prog.replace(w, "").strip()
            return "abrir", prog

    # Comando sistema directo
    for nombre, cmd in COMANDOS_SISTEMA.items():
        if nombre in t:
            return "sistema", nombre

    # Ejecutar comando shell
    if t.startswith("ejecuta comando ") or t.startswith("corre ") or t.startswith("shell "):
        partes = t.split(maxsplit=2)
        if len(partes) >= 2:
            cmd = partes[-1]
            return "shell", cmd

    # Hora y fecha
    if any(w in t for w in ["qué hora", "que hora", "hora es", "fecha"]):
        return "tiempo", None

    return None, None

def preguntar_ollama(prompt, historial):
    """Envía una pregunta a Ollama con contexto del historial"""
    sistema = f"""Eres {JARVIS_NAME}, un asistente de IA personal para Linux (Arch).
Eres conciso, útil y directo. Hablas en español.
Puedes ayudar con: comandos de terminal, programación en Python, bash, configuración de Arch Linux.
Cuando el usuario quiera abrir programas, responde con el formato: ABRIR:<nombre_programa>
Cuando quieras ejecutar un comando, responde: EJECUTAR:<comando>
Nunca seas verboso. Máximo 3 oraciones por respuesta."""

    mensajes_fmt = "\n".join([
        f"{'Usuario' if m['rol'] == 'user' else JARVIS_NAME}: {m['texto']}"
        for m in historial[-6:]  # últimos 6 intercambios
    ])

    prompt_completo = f"{sistema}\n\nHistorial:\n{mensajes_fmt}\nUsuario: {prompt}\n{JARVIS_NAME}:"

    try:
        resp = requests.post(
            OLLAMA_URL,
            json={"model": MODEL, "prompt": prompt_completo, "stream": False},
            timeout=60
        )
        resp.raise_for_status()
        return resp.json().get("response", "").strip()
    except requests.exceptions.ConnectionError:
        return "ERROR_CONEXION"
    except requests.exceptions.Timeout:
        return "ERROR_TIMEOUT"
    except Exception as e:
        return f"ERROR: {e}"

def procesar_respuesta_ollama(respuesta):
    """
    Analiza si Ollama pidió abrir algo o ejecutar un comando.
    Retorna (texto_limpio, accion, dato)
    """
    # Detectar ABRIR:<programa>
    m = re.search(r"ABRIR:(\S+)", respuesta, re.IGNORECASE)
    if m:
        prog = m.group(1).lower()
        texto = re.sub(r"ABRIR:\S+", "", respuesta).strip()
        return texto or f"Abriendo {prog}...", "abrir", prog

    # Detectar EJECUTAR:<comando>
    m = re.search(r"EJECUTAR:(.+?)(?:\n|$)", respuesta, re.IGNORECASE)
    if m:
        cmd = m.group(1).strip()
        texto = re.sub(r"EJECUTAR:.+", "", respuesta).strip()
        return texto, "shell", cmd

    return respuesta, None, None

def main():
    banner()
    historial = []

    # Verificar Ollama
    try:
        r = requests.get("http://localhost:11434/api/tags", timeout=3)
        modelos = [m["name"] for m in r.json().get("models", [])]
        if modelos:
            print(color(f"  Ollama activo. Modelos: {', '.join(modelos[:4])}", "gris"))
        else:
            print(color("  Ollama activo pero sin modelos. Ejecuta: ollama pull llama3.2", "amarillo"))
    except Exception:
        print(color("  Ollama no detectado. Modo offline — solo comandos locales.", "amarillo"))
        print(color("  Para activarlo: sudo systemctl start ollama", "gris"))

    print(color(f"\n  Comandos: 'abre brave', 'apagar', 'uso de disco', o cualquier pregunta.", "gris"))
    print(color("  Escribe 'salir' para cerrar.\n", "gris"))
    hablar(f"Sistemas en línea. ¿En qué le puedo ayudar, {USER_NAME}?")

    while True:
        entrada = escuchar()
        if not entrada:
            continue

        historial.append({"rol": "user", "texto": entrada})

        # ── INTENCIÓN LOCAL ──────────────────────────────────────────────────
        tipo, dato = detectar_intencion_local(entrada)

        if tipo == "salir":
            hablar("Hasta luego. Sistemas desconectándose.")
            sys.exit(0)

        elif tipo == "tiempo":
            ahora = datetime.now()
            hablar(f"Son las {ahora.strftime('%H:%M')} del {ahora.strftime('%A %d de %B de %Y')}.")
            continue

        elif tipo == "abrir":
            ok, msg = abrir_programa(dato)
            if ok:
                hablar(msg)
            else:
                # Si no está en el mapa, pregunta a Ollama
                if msg:
                    hablar(msg)
                else:
                    respuesta = preguntar_ollama(entrada, historial)
                    hablar(respuesta)
            continue

        elif tipo == "sistema":
            cmd = COMANDOS_SISTEMA[dato]
            print(color(f"  Ejecutando: {cmd}", "gris"))
            salida = ejecutar_comando(cmd)
            hablar(salida)
            historial.append({"rol": "assistant", "texto": salida})
            continue

        elif tipo == "shell":
            confirmacion = input(color(f"  ¿Ejecutar '{dato}'? [s/N] ", "amarillo")).strip().lower()
            if confirmacion in ["s", "si", "sí", "y", "yes"]:
                salida = ejecutar_comando(dato)
                hablar(salida)
                historial.append({"rol": "assistant", "texto": salida})
            else:
                hablar("Comando cancelado.")
            continue

        # ── OLLAMA ───────────────────────────────────────────────────────────
        print(color("  Pensando...", "gris"), end="\r")
        respuesta = preguntar_ollama(entrada, historial)

        if respuesta == "ERROR_CONEXION":
            hablar("No puedo conectarme a Ollama. Verifica: sudo systemctl start ollama")
            continue
        elif respuesta == "ERROR_TIMEOUT":
            hablar("Ollama tardó demasiado. El modelo puede estar cargando, intenta de nuevo.")
            continue
        elif respuesta.startswith("ERROR:"):
            hablar(respuesta)
            continue

        texto, accion, dato = procesar_respuesta_ollama(respuesta)

        if texto:
            hablar(texto)

        if accion == "abrir":
            ok, msg = abrir_programa(dato)
            if msg:
                hablar(msg)
        elif accion == "shell":
            confirmacion = input(color(f"  ¿Ejecutar '{dato}'? [s/N] ", "amarillo")).strip().lower()
            if confirmacion in ["s", "si", "sí", "y", "yes"]:
                salida = ejecutar_comando(dato)
                hablar(salida)

        historial.append({"rol": "assistant", "texto": texto or respuesta})

        # Limitar historial a 20 entradas
        if len(historial) > 20:
            historial = historial[-20:]

if __name__ == "__main__":
    main()
