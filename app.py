
import os
import re
import requests
from flask import Flask, request, jsonify, abort

app = Flask(__name__)

TOKEN = "".join(
    (os.environ.get("TELEGRAM_BOT_TOKEN") or "").split()
)
SECRET = (os.environ.get("WEBHOOK_SECRET") or "").strip()
API_KEY = "".join(
    (os.environ.get("TWELVE_DATA_API_KEY") or "").split()
)

# Guarda qué usuario solicitó un análisis.
waiting_for_asset = {}


def telegram(method, data):
    if not TOKEN:
        raise RuntimeError("Falta el token de Telegram")

    url = f"https://api.telegram.org/bot{TOKEN}/{method}"
    response = requests.post(url, json=data, timeout=20)
    response.raise_for_status()
    return response.json()


def send_message(chat_id, message):
    telegram("sendMessage", {
        "chat_id": chat_id,
        "text": message
    })


def ema(values, period):
    if len(values) < period:
        return []

    multiplier = 2 / (period + 1)
    result = [sum(values[:period]) / period]

    for price in values[period:]:
        result.append(
            (price - result[-1]) * multiplier + result[-1]
        )

    return result


def calculate_rsi(values, period=14):
    if len(values) <= period:
        return None

    changes = [
        values[i] - values[i - 1]
        for i in range(1, len(values))
    ]

    recent = changes[-period:]
    gains = [max(change, 0) for change in recent]
    losses = [max(-change, 0) for change in recent]

    average_gain = sum(gains) / period
    average_loss = sum(losses) / period

    if average_loss == 0:
        return 100.0

    rs = average_gain / average_loss
    return 100 - (100 / (1 + rs))


def analyze_asset(symbol):
    if not API_KEY:
        return "Falta configurar TWELVE_DATA_API_KEY en Render."

    try:
        response = requests.get(
            "https://api.twelvedata.com/time_series",
            params={
                "symbol": symbol,
                "interval": "1min",
                "outputsize": 60,
                "apikey": API_KEY
            },
            timeout=20
        )

        data = response.json()

        if not response.ok or data.get("status") == "error":
            return (
                "No pude obtener los datos de ese activo.\n"
                "Revisa el símbolo o los límites de tu cuenta Twelve Data.\n"
                + str(data.get("message", "Error de datos"))
            )

        candles = data.get("values", [])

        if len(candles) < 35:
            return "No hay suficientes velas para analizar este activo."

        # Twelve Data entrega primero la vela más reciente.
        candles.reverse()

        closes = [float(candle["close"]) for candle in candles]

        ema12_values = ema(closes, 12)
        ema26_values = ema(closes, 26)

        if not ema12_values or not ema26_values:
            return "No hay suficientes datos para calcular indicadores."

        ema12 = ema12_values[-1]
        ema26 = ema26_values[-1]
        rsi = calculate_rsi(closes)

        macd_values = [
            fast - slow
            for fast, slow in zip(
                ema12_values[-len(ema26_values):],
                ema26_values
            )
        ]

        signal_values = ema(macd_values, 9)

        if not signal_values:
            return "No hay suficientes datos para calcular MACD."

        macd = macd_values[-1]
        macd_signal = signal_values[-1]
        price = closes[-1]

        if ema12 > ema26 and rsi >= 55 and macd > macd_signal:
            direction = "🟢 POSIBLE COMPRA"
            explanation = "Los indicadores muestran tendencia alcista."
        elif ema12 < ema26 and rsi <= 45 and macd < macd_signal:
            direction = "🔴 POSIBLE VENTA"
            explanation = "Los indicadores muestran tendencia bajista."
        else:
            direction = "🟡 ESPERAR"
            explanation = "Los indicadores no coinciden suficientemente."

        last_time = candles[-1].get("datetime", "No disponible")

        return (
            f"📊 POCKET OPTION PRO\n\n"
            f"Activo: {symbol}\n"
            f"Precio de cierre: {price}\n"
            f"Última vela: {last_time}\n"
            f"Temporalidad: 1 minuto\n\n"
            f"RSI: {rsi:.2f}\n"
            f"EMA 12: {ema12:.6f}\n"
            f"EMA 26: {ema26:.6f}\n"
            f"MACD: {macd:.6f}\n"
            f"Señal MACD: {macd_signal:.6f}\n\n"
            f"{direction}\n"
            f"{explanation}\n\n"
            f"⚠️ Análisis técnico experimental, no garantiza resultados. "
            f"Los datos pueden diferir de Pocket Option."
        )

    except requests.RequestException:
        return "No pude conectar con Twelve Data. Inténtalo más tarde."
    except (ValueError, KeyError, TypeError):
        return "Hubo un problema leyendo los datos del mercado."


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
        "X-Telegram-Bot-Api-Secret-Token", ""
    ) != SECRET:
        abort(403)

    update = request.get_json(silent=True) or {}
    message = update.get("message", {})

    if not message or "text" not in message:
        return jsonify(ok=True)

    chat_id = message["chat"]["id"]
    text = message["text"].strip()
    command = text.lower()

    if command == "/start":
        answer = (
            "🔥 POCKET OPTION PRO\n\n"
            "Bot conectado.\n\n"
            "/analizar - Analizar un activo\n"
            "/activos - Ver activos\n"
            "/idioma - Idiomas\n"
            "/ayuda - Ayuda"
        )

    elif command == "/analizar":
        waiting_for_asset[chat_id] = True
        answer = (
            "🔎 ¿Qué activo quieres analizar?\n\n"
            "Ejemplo: EUR/USD\n"
            "Por ahora solo pares normales, no OTC."
        )

    elif command == "/activos":
        answer = (
            "Pares Forex normales compatibles con Twelve Data.\n"
            "Ejemplos: EUR/USD, GBP/USD, USD/JPY."
        )

    elif command == "/idioma":
        answer = "Idiomas disponibles: Español, English, Português."

    elif command == "/ayuda":
        answer = "/start\n/analizar\n/activos\n/idioma\n/ayuda"

    elif chat_id in waiting_for_asset:
        if not re.fullmatch(r"[A-Za-z]{3}/?[A-Za-z]{3}", text):
            answer = (
                "Escribe un par de divisas válido, por ejemplo EUR/USD."
            )
        else:
            symbol = text.upper().replace("/", "")
            symbol = symbol[:3] + "/" + symbol[3:]
            waiting_for_asset.pop(chat_id, None)
            answer = analyze_asset(symbol)

    else:
        answer = "Escribe /analizar para elegir un activo."

    try:
        send_message(chat_id, answer)
    except Exception as error:
        print("ERROR ENVIANDO MENSAJE:", type(error).__name__)
        return jsonify(ok=False), 500

    return jsonify(ok=True)
