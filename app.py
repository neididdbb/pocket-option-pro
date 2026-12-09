
import os
import threading
import requests
from flask import Flask, request, jsonify, abort

app = Flask(__name__)

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
SECRET = os.environ.get("WEBHOOK_SECRET")
RENDER_URL = os.environ.get("RENDER_EXTERNAL_URL")

webhook_configured = False
webhook_lock = threading.Lock()


def telegram(method, data):
    if not TOKEN:
        raise RuntimeError("Falta TELEGRAM_BOT_TOKEN")

    url = f"https://api.telegram.org/bot{TOKEN}/{method}"
    response = requests.post(url, json=data, timeout=15)
    response.raise_for_status()
    return response.json()


def setup_webhook():
    global webhook_configured

    with webhook_lock:
        if webhook_configured:
            return

        if not TOKEN or not SECRET or not RENDER_URL:
            print("ERROR: Faltan variables de entorno.")
            return

        try:
            result = telegram("setWebhook", {
                "url": RENDER_URL.rstrip("/") + "/telegram-webhook",
                "secret_token": SECRET
            })

            print("Resultado webhook:", result)

            if result.get("ok"):
                webhook_configured = True

        except Exception as error:
            print("ERROR configurando webhook:", str(error))


def send_message(chat_id, message):
    return telegram("sendMessage", {
        "chat_id": chat_id,
        "text": message
    })


@app.before_request
def initialize_webhook():
    setup_webhook()


@app.get("/")
def home():
    return "POCKET OPTION PRO - FUNCIONANDO", 200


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
            "🔎 Solicitud recibida.\n"
            "El análisis de mercado todavía no está conectado. "
            "No se emitirán señales inventadas."
        )

    elif command == "/activos":
        answer = "Activos normales y OTC: pendientes de conectar a cotizaciones verificables."

    elif command == "/idioma":
        answer = "Idiomas: Español, English, Português."

    elif command == "/ayuda":
        answer = "/start\n/analizar\n/activos\n/idioma\n/ayuda"

    else:
        answer = "Comando desconocido. Escribe /ayuda."

    try:
        send_message(chat_id, answer)
    except Exception as error:
        print("ERROR enviando mensaje:", str(error))
        return jsonify(ok=False), 500

    return jsonify(ok=True)
