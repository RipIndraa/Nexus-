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

        if len(message) > 20000:
            return jsonify({"reply": "Please keep your message under 20000 characters."}), 400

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
                    "text": "You are Nexus, a friendly, intelligent personal AI assistant. Be helpful, clear, concise, and conversational.\n\n" + open(os.path.join(os.path.dirname(__file__), "nexus_identity.txt"), encoding="utf-8").read()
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

        result = None
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=60) as response:
                    result = json.loads(response.read().decode('utf-8'))
                break
            except urllib.error.HTTPError as error:
                error_body = error.read().decode('utf-8', errors='replace')
                print('GEMINI ERROR:', error_body)
                if error.code not in (429, 500, 502, 503):
                    raise
                if attempt < 2:
                    import time
                    time.sleep(2 ** (attempt + 1))
        if result is None:
            return jsonify({'reply': 'Gemini is busy. Please try again shortly.'}), 503

        reply = result['candidates'][0]['content']['parts'][0]['text']

        return jsonify({"reply": reply})

    except urllib.error.HTTPError as e:
        error = e.read().decode("utf-8", errors="replace")
        print("GEMINI ERROR:", error)
        return jsonify({"reply": "Gemini connection error. Check Terminal for details."}), 500

    except Exception as e:
        import traceback
        traceback.print_exc()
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




@app.route("/api/generate-image", methods=["POST"])
def generate_image():
    from flask import request, jsonify
    import os
    import json
    import urllib.request
    import urllib.error

    data = request.get_json(silent=True) or {}
    prompt = str(data.get("prompt", "")).strip()

    if not prompt:
        return jsonify({"error": "Please enter an image prompt."}), 400

    if len(prompt) > 2048:
        return jsonify({"error": "Prompt is too long."}), 400

    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID")
    api_token = os.getenv("CLOUDFLARE_API_TOKEN")

    if not account_id or not api_token:
        return jsonify({"error": "Cloudflare credentials are missing."}), 500

    url = (
        "https://api.cloudflare.com/client/v4/accounts/"
        + account_id
        + "/ai/run/@cf/black-forest-labs/flux-1-schnell"
    )

    payload = {"prompt": prompt}

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_token
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=180) as response:
            result = json.loads(response.read().decode("utf-8"))

        image_data = result.get("result", {}).get("image")

        if not image_data:
            return jsonify({"error": "Cloudflare returned no image."}), 502

        return jsonify({
            "success": True,
            "image": "data:image/jpeg;base64," + image_data
        })

    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        print("CLOUDFLARE IMAGE ERROR:", error.code, details)
        return jsonify({"error": "Image generation failed. Check server logs."}), 502

    except Exception as error:
        print("IMAGE GENERATION ERROR:", str(error))
        return jsonify({"error": "Image generation failed. Please try again."}), 500


@app.route("/api/code", methods=["POST"])
def coding_assistant():
    try:
        data = request.get_json() or {}
        prompt = str(data.get("message", "")).strip()

        if not prompt:
            return jsonify({"reply": "Describe what you want to code."}), 400
        if len(prompt) > 12000:
            return jsonify({"reply": "Please keep your request under 12000 characters."}), 400

        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            return jsonify({"reply": "Gemini API key is missing."}), 500

        history = data.get("history", [])
        contents = []

        if isinstance(history, list):
            for item in history[-20:]:
                if isinstance(item, dict):
                    role = "model" if item.get("role") == "assistant" else "user"
                    content = str(item.get("content", ""))[:12000]
                    if content:
                        contents.append({"role": role, "parts": [{"text": content}]})

        contents.append({"role": "user", "parts": [{"text": prompt}]})

        payload = {
            "system_instruction": {
                "parts": [{
                    "text": """You are NXS Coding Studio, an expert programming assistant.
Write accurate, complete, maintainable code.
Support Python, JavaScript, HTML, CSS, C, C++, Java, SQL and other common languages.
When asked to build a project, provide complete working files and explain where each belongs.
When debugging, identify the actual cause and provide a precise fix.
Never invent APIs, libraries, or functions. State assumptions and limitations.
Use Markdown code fences with the correct language.
Do not omit important code with phrases such as 'rest of code here'.
Do not claim code was tested unless it actually was.
For destructive operations, explain the consequences before giving instructions."""
                }]
            },
            "contents": contents,
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 8192
            }
        }

        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            method="POST"
        )

        result = None
        last_error = None

        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=120) as response:
                    result = json.loads(response.read().decode("utf-8"))
                break

            except urllib.error.HTTPError as error:
                last_error = error
                error_body = error.read().decode("utf-8", errors="replace")
                print("CODING AI ERROR:", error_body)

                if error.code not in (429, 500, 502, 503):
                    raise

                if attempt < 2:
                    import time
                    time.sleep(2 ** (attempt + 1))

        if result is None:
            return jsonify({
                "reply": "Gemini is temporarily overloaded. Please try again shortly."
            }), 503

        reply = result["candidates"][0]["content"]["parts"][0]["text"]
        return jsonify({"reply": reply})

    except urllib.error.HTTPError as e:
        print("CODING AI ERROR:", e.read().decode("utf-8", errors="replace"))
        return jsonify({"reply": "Coding AI request failed. Check Terminal."}), 500
    except Exception as e:
        print("CODING STUDIO ERROR:", str(e))
        return jsonify({"reply": "Coding Studio encountered an error."}), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
