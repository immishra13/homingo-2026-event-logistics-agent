#!/usr/bin/env python3
"""Web UI: paste WhatsApp chat text (or upload a .txt export), preview the
parsed logistics rows, and download the .xlsx sheet.

Run:
    python app.py
Then open http://127.0.0.1:5000
"""

from __future__ import annotations

import io
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_file

from event_logistics import parse_chat, rows_to_bytes

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # 2 MB of chat text is plenty

SAMPLE_PATH = Path(__file__).parent / "sample_chat.txt"


def _chat_text_from_request():
    """Accept chat text from a pasted textarea, a JSON body, or an upload."""
    if request.files.get("file"):
        upload = request.files["file"]
        return upload.read().decode("utf-8", errors="replace")
    data = request.get_json(silent=True) or {}
    if data.get("text"):
        return data["text"]
    return request.form.get("text", "")


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/sample")
def sample():
    return SAMPLE_PATH.read_text(encoding="utf-8"), 200, {
        "Content-Type": "text/plain; charset=utf-8"
    }


@app.route("/api/parse", methods=["POST"])
def api_parse():
    text = _chat_text_from_request()
    if not text.strip():
        return jsonify({"error": "No chat text provided."}), 400
    rows = parse_chat(text)
    return jsonify({"count": len(rows), "rows": rows})


@app.route("/api/download", methods=["POST"])
def api_download():
    text = _chat_text_from_request()
    if not text.strip():
        return jsonify({"error": "No chat text provided."}), 400
    rows = parse_chat(text)
    xlsx_bytes = rows_to_bytes(rows)
    return send_file(
        io.BytesIO(xlsx_bytes),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="logistics-sheet.xlsx",
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
