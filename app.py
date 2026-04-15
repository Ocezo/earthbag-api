from __future__ import annotations

import re
import uuid
import shutil
import subprocess
from pathlib import Path

from flask import Flask, request, jsonify, send_from_directory
from werkzeug.utils import secure_filename

app = Flask(__name__)

BASE_DIR = Path("/opt/earthbag")
UPLOAD_ROOT = BASE_DIR / "uploads"
RESULT_ROOT = BASE_DIR / "results"
BINARY_PATH = BASE_DIR / "bin" / "image_analyzer"

API_TOKEN = "earthbag_8f4a2d9c_long_secret_2026"

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def parse_scores(stdout: str) -> dict:
    data: dict[str, object] = {}

    patterns = {
        "context_score": r"\[Context Similarity\]\s*Score:\s*([0-9.]+)",
        "derivation_score": r"\[Derivation Analysis\]\s*Score:\s*([0-9.]+)",
        "ai_global_score": r"\[AI Generation Suspicion\]\s*Score:\s*([0-9.]+)",
        "ai_image1_score": r"Image 1:\s*([0-9.]+)\s*->",
        "ai_image2_score": r"Image 2:\s*([0-9.]+)\s*->",
    }

    for key, pattern in patterns.items():
        match = re.search(pattern, stdout, re.MULTILINE)
        if match:
            try:
                data[key] = float(match.group(1))
            except ValueError:
                pass

    return data


@app.post("/analyze")
def analyze():
    token = request.form.get("token", "")
    if token != API_TOKEN:
        return jsonify({"ok": False, "error": "unauthorized"}), 403

    if "image1" not in request.files or "image2" not in request.files:
        return jsonify({"ok": False, "error": "image1 and image2 are required"}), 400

    file1 = request.files["image1"]
    file2 = request.files["image2"]

    if not file1.filename or not file2.filename:
        return jsonify({"ok": False, "error": "empty filename"}), 400

    if not allowed_file(file1.filename) or not allowed_file(file2.filename):
        return jsonify({"ok": False, "error": "unsupported file extension"}), 400

    job_id = f"job_{uuid.uuid4().hex[:12]}"
    upload_dir = UPLOAD_ROOT / job_id
    result_dir = RESULT_ROOT / job_id

    upload_dir.mkdir(parents=True, exist_ok=True)
    result_dir.mkdir(parents=True, exist_ok=True)

    filename1 = secure_filename(file1.filename)
    filename2 = secure_filename(file2.filename)

    path1 = upload_dir / filename1
    path2 = upload_dir / filename2

    file1.save(path1)
    file2.save(path2)

    cmd = [
        str(BINARY_PATH),
        str(path1),
        str(path2),
        str(result_dir),
    ]

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except subprocess.TimeoutExpired:
        shutil.rmtree(upload_dir, ignore_errors=True)
        shutil.rmtree(result_dir, ignore_errors=True)
        return jsonify({"ok": False, "error": "analysis timeout"}), 504
    except Exception as exc:
        shutil.rmtree(upload_dir, ignore_errors=True)
        shutil.rmtree(result_dir, ignore_errors=True)
        return jsonify({"ok": False, "error": f"server error: {exc}"}), 500

    stdout = proc.stdout or ""
    stderr = proc.stderr or ""

    if proc.returncode != 0:
        return jsonify(
            {
                "ok": False,
                "job_id": job_id,
                "returncode": proc.returncode,
                "stdout": stdout,
                "stderr": stderr,
            }
        ), 500

    result_urls = {
        "aligned": f"/results/{job_id}/aligned_image1_to_image2.jpg",
        "mask": f"/results/{job_id}/derivation_change_mask.png",
        "overlay": f"/results/{job_id}/derivation_overlay.jpg",
    }

    payload = {
        "ok": True,
        "job_id": job_id,
        "stdout": stdout,
        "stderr": stderr,
        "result_urls": result_urls,
    }
    payload.update(parse_scores(stdout))

    return jsonify(payload), 200


@app.get("/results/<job_id>/<path:filename>")
def serve_result(job_id: str, filename: str):
    return send_from_directory(RESULT_ROOT / job_id, filename)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)

