
import os
import requests
from flask import Flask, request, jsonify, abort

app = Flask(__name__)

# Limpia espacios y saltos de línea de las variables.
TOKEN = "".join((os.environ.get("TELEGRAM_BOT_TOKEN") or "").split())
SECRET = (os.environ.get("WEBHOOK_SECRET") or "").strip()
RENDER_URL = (os.environ.get("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")


def telegram(method, data):
    if not TOKEN:
        raise RuntimeError("Falta TELEGRAM_BOT_TOKEN")

    url = f"https://api.telegram.org/bot{TOKEN}/{method}"

    response = requests.post(url, json=data, timeout=20)

    if not response.ok:
        # No imprimir la URL: contiene el token privado.
        print("ERROR TELEGRAM:", response.status_code, response.text)
        raise RuntimeError(
            f"Telegram respondió con código {response.status_code}"
        )

    return response.json()


def setup_webhook():
    if not TOKEN:
        print("ERROR: Falta TELEGRAM_BOT_TOKEN en Render.")
        return

    if not SECRET:
        print("ERROR: Falta WEBHOOK_SECRET en Render.")
        return

    if not RENDER_URL.startswith("https://"):
        print("ERROR: RENDER_EXTERNAL_URL debe comenzar con https://")
        return

    webhook_url = RENDER_URL + "/telegram-webhook"

    try:
        result = telegram("setWebhook", {
            "url": webhook_url,
            "secret_token": SECRET
        })
        print("RESULTADO WEBHOOK:", result)

    except Exception as error:
        print("ERROR CONFIGURANDO WEBHOOK:", type(error).__name__, str(error))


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

    received_secret = request.headers.get(
        "X-Telegram-Bot-Api-Secret-Token", ""
    )

    if received_secret != SECRET:
        abort(403)

    update = request.get_json(silent=True) or {}
    message = update.get("message", {})

    if not message or "text" not in message:
        return jsonify(ok=True)

    chat_id = message["chat"]["id"]
    command = message["text"].strip()
    lower_command = command.lower()

    if lower_command == "/start":
        answer = (
            "🔥 POCKET OPTION PRO\n\n"
            "¡Tu bot está conectado!\n\n"
            "/analizar - Solicitar análisis\n"
            "/activos - Ver activos\n"
            "/idioma - Idiomas disponibles\n"
            "/ayuda - Ayuda"
        )

    elif lower_command == "/analizar":
        answer = (
            "🔎 Escribe el activo que quieres analizar.\n"
            "Ejemplo: EUR/USD\n\n"
            "⚠️ El motor de análisis todavía no está conectado."
        )

    elif lower_command == "/activos":
        answer = (
            "Activos normales y OTC.\n"
            "La conexión de datos de mercado todavía está pendiente."
        )

    elif lower_command == "/idioma":
        answer = "Idiomas disponibles: Español, English, Português."

    elif lower_command == "/ayuda":
        answer = "/start\n/analizar\n/activos\n/idioma\n/ayuda"

    elif command.startswith("/"):
        answer = "Comando no reconocido. Escribe /ayuda."

    else:
        answer = (
            "Recibí tu activo: " + command + "\n\n"
            "⚠️ Todavía no puedo analizarlo porque falta conectar "
            "el motor de análisis."
        )

    try:
        send_message(chat_id, answer)
    except Exception as error:
        print("ERROR ENVIANDO MENSAJE:", type(error).__name__)
        return jsonify(ok=False), 500

    return jsonify(ok=True)


# Configura el webhook al iniciar la aplicación.
setup_webhook()
