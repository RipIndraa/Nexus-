import os
os.environ["SSL_CERT_FILE"] = __import__("certifi").where()
from dotenv import load_dotenv
load_dotenv(override=True)
import os
import json
import urllib.request
import urllib.error

from flask import Flask, render_template, request, jsonify, Response

app = Flask(__name__)

@app.route("/sitemap.xml")
def sitemap():
    return app.send_static_file("sitemap.xml")


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/chat", methods=["POST"])
def chat():
    try:
        data = request.get_json() or {}
        message = data.get("message", "").strip()

        if not message:
            return jsonify({"reply": "I didn't receive a message."})

        if len(message) > 2000:
            return jsonify({"reply": "Please keep your message under 2000 characters."})

        api_key = os.environ.get("GEMINI_API_KEY")

        if not api_key:
            return jsonify({"reply": "Gemini API key is missing."}), 500

        history = data.get("history", [])
        contents = []

        if isinstance(history, list):
            for item in history[-20:]:
                if not isinstance(item, dict):
                    continue
                role = "model" if item.get("role") == "assistant" else "user"
                text = str(item.get("content", ""))[:2000]
                if text:
                    contents.append({"role": role, "parts": [{"text": text}]})

        contents.append({"role": "user", "parts": [{"text": message}]})

        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"

        payload = {
            "system_instruction": {
                "parts": [{
                    "text": "You are Nexus, a friendly, intelligent personal AI assistant. Be helpful, clear, concise, and conversational."
                }]
            },
            "contents": contents,
            "generationConfig": {
                "maxOutputTokens": 300
            }
        }

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key
            },
            method="POST"
        )

        with urllib.request.urlopen(req, timeout=60) as response:
            result = json.loads(response.read().decode("utf-8"))

        reply = result["candidates"][0]["content"]["parts"][0]["text"]

        return jsonify({"reply": reply})

    except urllib.error.HTTPError as e:
        error = e.read().decode("utf-8", errors="replace")
        print("GEMINI ERROR:", error)
        return jsonify({"reply": "Gemini connection error. Check Terminal for details."}), 500

    except Exception as e:
        print("JARVIS ERROR:", str(e))
        return jsonify({"reply": "JARVIS encountered an error. Check Terminal."}), 500




@app.route("/api/voice", methods=["POST"])
def voice():
    try:
        data = request.get_json() or {}
        text = str(data.get("text", "")).strip()

        if not text:
            return jsonify({"error": "No text received."}), 400
        if len(text) > 2000:
            return jsonify({"error": "Text is too long."}), 400

        api_key = os.environ.get("ELEVENLABS_API_KEY")
        if not api_key:
            return jsonify({"error": "ElevenLabs API key is missing."}), 500

        voice_id = "nPczCjzI2devNBz1zQrb"
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128"

        payload = {
            "text": text,
            "model_id": "eleven_multilingual_v2"
        }

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "xi-api-key": api_key
            },
            method="POST"
        )

        with urllib.request.urlopen(req, timeout=60) as response:
            audio_data = response.read()

        return Response(audio_data, mimetype="audio/mpeg")

    except urllib.error.HTTPError as e:
        print("ELEVENLABS ERROR:", e.read().decode("utf-8", errors="replace"))
        return jsonify({"error": "ElevenLabs voice request failed."}), 500
    except Exception as e:
        print("VOICE ERROR:", str(e))
        return jsonify({"error": "Voice generation failed."}), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
