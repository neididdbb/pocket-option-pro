
import os
import requests
from flask import Flask, request, jsonify, abort

app = Flask(__name__)

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
SECRET = os.environ.get("WEBHOOK_SECRET")
RENDER_URL = os.environ.get("RENDER_EXTERNAL_URL")

def telegram(method, data):
    if not TOKEN:
        raise RuntimeError("Falta TELEGRAM_BOT_TOKEN")

    url = f"https://api.telegram.org/bot{TOKEN}/{method}"
    response = requests.post(url, json=data, timeout=20)

    if not response.ok:
        print("ERROR TELEGRAM:", response.text)

    response.raise_for_status()
    return response.json()

def setup_webhook():
    if not TOKEN or not SECRET or not RENDER_URL:
        print("ERROR: Faltan variables de entorno.")
        return

    url = RENDER_URL.rstrip("/") + "/telegram-webhook"

    try:
        result = telegram("setWebhook", {
            "url": url,
            "secret_token": SECRET
        })
        print("RESULTADO WEBHOOK:", result)

    except Exception as error:
        print("ERROR CONFIGURANDO WEBHOOK:", str(error))

def send_message(chat_id, message):
    telegram("sendMessage", {
        "chat_id": chat_id,
        "text": message
    })

@app.get("/")
def home():
    return "POCKET OPTION PRO FUNCIONANDO", 200

@app.get("/health")
def health():
    return jsonify(status="ok")

@app.post("/telegram-webhook")
def webhook():
    if not SECRET:
        abort(503)

    if request.headers.get(
        "X-Telegram-Bot-Api-Secret-Token"
    ) != SECRET:
        abort(403)

    update = request.get_json(silent=True) or {}
    message = update.get("message", {})

    if not message or "text" not in message:
        return jsonify(ok=True)

    chat_id = message["chat"]["id"]
    command = message["text"].strip().lower()

    if command == "/start":
        answer = (
            "🔥 POCKET OPTION PRO\n\n"
            "¡Tu bot está conectado!\n\n"
            "/analizar - Solicitar análisis\n"
            "/activos - Ver activos\n"
            "/idioma - Idiomas\n"
            "/ayuda - Ayuda"
        )
    elif command == "/analizar":
        answer = (
            "🔎 Escribe el activo que quieres analizar.\n"
            "Ejemplo: EUR/USD\n\n"
            "El motor de análisis todavía no está conectado."
        )
    elif command == "/activos":
        answer = "Activos normales y OTC: análisis pendiente."
    elif command == "/idioma":
        answer = "Español, English, Português."
    elif command == "/ayuda":
        answer = "/start\n/analizar\n/activos\n/idioma\n/ayuda"
    else:
        answer = "Comando no reconocido. Escribe /ayuda."

    try:
        send_message(chat_id, answer)
    except Exception as error:
        print("ERROR ENVIANDO MENSAJE:", str(error))
        return jsonify(ok=False), 500

    return jsonify(ok=True)

# Registrar el webhook una sola vez al iniciar la aplicación.
setup_webhook()
