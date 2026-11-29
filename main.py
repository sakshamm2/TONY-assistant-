import subprocess
import threading
import time
from flask import Flask, request, jsonify, send_from_directory
from backend.config import PORT
from backend.brain import TonyBrain, get_time_greeting
from backend.tts import generate_speech_base64
from backend.telemetry import start_telemetry_monitor, get_live_telemetry, fetch_latest_emails
from backend.memory import get_all_memories, get_tasks, toggle_task_status

app = Flask(__name__, static_folder="frontend", static_url_path="")
tony_brain = TonyBrain()


@app.route("/")
def index():
    return send_from_directory("frontend", "index.html")


@app.route("/api/greet", methods=["GET"])
def greet():
    greeting_text = get_time_greeting()
    audio_b64 = generate_speech_base64(greeting_text)
    return jsonify({"reply": greeting_text, "audio": audio_b64})


@app.route("/api/telemetry", methods=["GET"])
def telemetry():
    data = get_live_telemetry()
    data["memories"] = get_all_memories()
    data["tasks"] = get_tasks()
    data["emails"] = fetch_latest_emails()
    return jsonify(data)


@app.route("/api/tasks/toggle", methods=["POST"])
def toggle_task():
    body = request.get_json(force=True, silent=True) or {}
    try:
        task_id = int(body.get("id", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "invalid task id"}), 400
    updated = toggle_task_status(task_id)
    return jsonify({"tasks": updated})


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(force=True, silent=True) or {}
    user_message = str(data.get("message", "")).strip()
    if not user_message:
        return jsonify({"reply": "I didn't catch that, Sir.", "audio": ""})
    try:
        reply = tony_brain.process_message(user_message)
    except Exception as e:
        print(f"[Chat Error]: {e}")
        reply = "Sir, something went wrong while processing that command."
    audio_b64 = generate_speech_base64(reply)
    return jsonify({"reply": reply, "audio": audio_b64})


def launch_desktop_window():
    time.sleep(1.2)
    url = f"http://127.0.0.1:{PORT}"
    cmd = f'start msedge --app="{url}" --start-maximized --autoplay-policy=no-user-gesture-required'
    subprocess.Popen(cmd, shell=True)


if __name__ == "__main__":
    start_telemetry_monitor()
    threading.Thread(target=launch_desktop_window, daemon=True).start()
    app.run(host="127.0.0.1", port=PORT, debug=False, threaded=True)
