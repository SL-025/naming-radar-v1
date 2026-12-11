"""Entry point for a Hugging Face Gradio Space. The Space runs `python app.py` and expects a web server on port 7860; this serves
the existing Flask page, so the look and the steps are the same as everywhere else.

A Space that was given ZeroGPU hardware stops any app that declares no GPU function ("No @spaces.GPU function detected").
The placeholder below satisfies that check and is never called; the app itself uses no GPU. Off Hugging Face the import
fails quietly and nothing changes."""
import os

try:
    import spaces

    @spaces.GPU
    def _gpu_placeholder():
        return None
except Exception:  # noqa: BLE001 - not on Hugging Face, or no spaces package
    pass

from naming_radar.webapp import app

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 7860)), threaded=True)
