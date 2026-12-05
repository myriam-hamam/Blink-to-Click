"""Serves the browser version of Blink-to-Click (index.html + script.js + style.css) on http://localhost:5000."""
import os

from flask import Flask, abort, render_template, send_from_directory

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_FILES = {"script.js", "style.css"}  # only these files are served, never the Python sources

app = Flask(__name__, template_folder=BASE_DIR, static_folder=None)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/static/<path:filename>", endpoint="static")
def static_files(filename):
    if filename not in STATIC_FILES:
        abort(404)
    return send_from_directory(BASE_DIR, filename)


if __name__ == "__main__":
    # Debug mode and network access are opt-in: FLASK_DEBUG=1, HOST=0.0.0.0
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", host=os.environ.get("HOST", "127.0.0.1"), port=5000)
