"""Entry point for a Hugging Face Gradio Space (the free SDK). The Space runs `python app.py` and expects a web server on
port 7860; this serves the existing Flask page, so the look and the steps are the same as everywhere else.
(On a Docker host, the Dockerfile runs the same app with gunicorn instead.)"""
import os

from naming_radar.webapp import app

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 7860)), threaded=True)
