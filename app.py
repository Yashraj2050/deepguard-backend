import os
import uuid
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from adapter import detect_with_user_or_fallback
from detection import verify_text_likelihood
from watermark import watermark_file
from blockchain import log_content, verify_content, ensure_storage
from utils import save_upload_secure, allowed_content_type

# Flask app
app = Flask(__name__)
CORS(app)

UPLOADS = os.environ.get("UPLOAD_DIR", "uploads")
PROCESSED = os.environ.get("PROCESSED_DIR", "processed")
os.makedirs(UPLOADS, exist_ok=True)
os.makedirs(PROCESSED, exist_ok=True)
ensure_storage()

@app.get("/healthz")
def healthz():
    return {"ok": True, "service": "DeepGuard API", "version": "1.0.0"}

@app.post("/api/process")
def api_process():
    f = request.files.get("file")
    content_type = request.form.get("content_type", "").strip().lower()

    if not f:
        return jsonify({"status": "error", "message": "No file provided"}), 400
    if content_type not in {"image", "video", "audio", "text"}:
        return jsonify({"status": "error", "message": "Invalid content_type"}), 400

    # Save upload
    saved_path, safe_name = save_upload_secure(f, UPLOADS)
    if not allowed_content_type(saved_path, content_type):
        return jsonify({"status": "error", "message": f"Uploaded file doesn't match declared type: {content_type}"}), 400

    # Detect (lightweight heuristics + hooks for real models)
    is_ai, confidence, details = detect_with_user_or_fallback(saved_path, content_type)

    # Watermark output (returns new path)
    watermarked_path = watermark_file(saved_path, content_type, details.get("content_hash"))

    # Log to "blockchain" (local sqlite/json registry; optional web3 if configured)
    tx_id = log_content(saved_path, is_ai, confidence, details)

    # Move/rename watermarked file to PROCESSED for download
    wm_name = os.path.basename(watermarked_path)
    final_path = os.path.join(PROCESSED, wm_name)
    if os.path.abspath(final_path) != os.path.abspath(watermarked_path):
        try:
            os.replace(watermarked_path, final_path)
        except Exception:
            # fallback copy
            import shutil
            shutil.copy(watermarked_path, final_path)

    return jsonify({
        "status": "success",
        "is_ai_generated": bool(is_ai),
        "confidence": float(confidence),
        "blockchain_tx": tx_id,
        "watermarked_content": wm_name,
        "details": details
    })

@app.post("/api/verify")
def api_verify():
    f = request.files.get("file")
    if not f:
        return jsonify({"status": "error", "message": "No file provided"}), 400
    saved_path, _ = save_upload_secure(f, UPLOADS)

    # Check registry for prior processing
    found, record = verify_content(saved_path)
    if found:
        return jsonify({
            "status": "verified",
            "is_ai_generated": record.get("is_ai_generated"),
            "confidence": record.get("confidence"),
            "blockchain_tx": record.get("tx_id"),
            "details": record
        })
    else:
        # For text, we can still give a quick likelihood estimate as a convenience
        is_ai, conf, details = verify_text_likelihood(saved_path)
        return jsonify({
            "status": "not_found",
            "message": "Content not found in chain/registry. It may not have been processed by DeepGuard.",
            "quick_estimate": {"is_ai_generated": is_ai, "confidence": conf, "details": details}
        })

@app.post("/download_sample")
def download_sample():
    # Create small sample files to test pipeline
    sample_type = request.form.get("sample_type", "text_fake")
    sample_map = {
        "text_fake": ("sample_ai.txt", "This paragraph is an example of AI-generated text with consistent tone and structure to demo DeepGuard.\n"),
        "text_real": ("sample_real.txt", "I just typed this quickly by hand to simulate a real human note with slightly messy style.\n"),
        "image_fake": ("sample_fake.png", None),
        "image_real": ("sample_real.png", None),
        "audio_fake": ("sample_fake.wav", None),
        "audio_real": ("sample_real.wav", None),
        "video_fake": ("sample_fake.mp4", None),
        "video_real": ("sample_real.mp4", None),
    }
    fname, content = sample_map.get(sample_type, ("sample.txt", "Hello from DeepGuard\n"))
    out_path = os.path.join(UPLOADS, fname)

    # Generate trivial text samples; for binary types, write minimal placeholders
    if fname.endswith(".txt"):
        with open(out_path, "w", encoding="utf-8") as fp:
            fp.write(content or "Sample\n")
    else:
        # Minimal binary placeholder
        with open(out_path, "wb") as fp:
            fp.write(b"\x00" * 256)

    return jsonify({"status": "success", "saved_as": fname})

@app.get("/download/<path:filename>")
def download_processed(filename):
    return send_from_directory(PROCESSED, filename, as_attachment=True)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
