#!/usr/bin/env python

import speech_recognition as sr
import subprocess
import os
import sys

# ===== CONFIG =====
MIC_INDEX = 2
WAKE_WORDS = ["linux", "linus", "línux"]

r = sr.Recognizer()

# ===== ESCUCHAR VOZ =====
def escuchar():
    try:
        with sr.Microphone(device_index=MIC_INDEX) as source:
            print(" Ajustando ruido...")
            r.adjust_for_ambient_noise(source, duration=0.8)

            print(" Habla...")
            audio = r.listen(source, timeout=5, phrase_time_limit=6)

        texto = r.recognize_google(audio, language="es-ES")
        texto = texto.lower().strip()

        print(f" Tú: {texto}")
        return texto

    except sr.WaitTimeoutError:
        return ""

    except sr.UnknownValueError:
        print(" No entendí lo que dijiste")
        return ""

    except Exception as e:
        print(f" Error audio: {e}")
        return ""

# ===== OLLAMA =====
def preguntar_ollama(texto):
    try:
        resultado = subprocess.run(
            ["ollama", "run", "llama3", texto],
            capture_output=True,
            text=True
        )
        return resultado.stdout.strip()
    except Exception as e:
        return f"Error con Ollama: {e}"

# ===== EJECUTAR COMANDO SISTEMA =====
def run_cmd(cmd):
    try:
        subprocess.Popen(cmd)
    except Exception as e:
        print(f" Error ejecutando comando: {e}")

# ===== ACCIONES =====
def ejecutar(comando):

    if "firefox" in comando:
        print(" Abriendo Firefox...")
        run_cmd(["firefox"])

    elif any(x in comando for x in ["codigo", "code", "visual"]):
        print(" Abriendo VS Code...")
        run_cmd(["code"])

    elif "terminal" in comando:
        print(" Abriendo terminal...")
        run_cmd(["kitty"])

    elif "frontend" in comando:
        print(" Iniciando frontend...")
        run_cmd(["bash", "-c", "cd ~/proyectos/mi-bot/frontend && npm run dev"])

    elif "backend" in comando:
        print(" Iniciando backend...")
        run_cmd(["bash", "-c", "cd ~/proyectos/mi-bot/backend && python app.py"])

    elif "bot" in comando:
        print(" Ejecutando bot...")
        run_cmd(["bot"])

    elif "salir" in comando:
        print(" Apagando asistente...")
        sys.exit()

    else:
        print(" Pensando...")
        respuesta = preguntar_ollama(comando)
        print(":", respuesta)


# ===== DETECTAR PALABRA CLAVE =====
def activar(comando):
    return any(p in comando for p in WAKE_WORDS)

# ===== LIMPIAR PALABRA CLAVE =====
def limpiar_comando(comando):
    for p in WAKE_WORDS:
        comando = comando.replace(p, "")
    return comando.strip()

# ===== LOOP PRINCIPAL =====
print(" Asistente listo... di 'linux' para activar")

while True:
    comando = escuchar()

    if not comando:
        continue

    if activar(comando):
        comando = limpiar_comando(comando)

        if not comando:
            print(" Te escucho...")
            continue

        ejecutar(comando)

    else:
        print(" Esperando 'linux'...")
