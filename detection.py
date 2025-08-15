"""
Lightweight heuristic detectors + pluggable hooks.

Notes:
- These are baseline signals to demonstrate end-to-end flow.
- Replace or augment with real models (e.g., XceptionNet/MesoNet for faces/videos,
  anti-spoofing, audio deepfake models, etc.).
"""
import os
import math
import json
import hashlib
from typing import Tuple, Dict

from utils import file_sha256, ext, safe_load_image

def _image_ai_score(path: str) -> Tuple[float, Dict]:
    """Heuristic: EXIF presence, high-frequency ratio, and smoothness."""
    try:
        img = safe_load_image(path)  # returns PIL image in RGB
    except Exception as e:
        return 0.5, {"error": f"image load failed: {e}", "content_hash": file_sha256(path)}

    import numpy as np
    from PIL import ImageStat

    w, h = img.size
    arr = np.asarray(img).astype("float32") / 255.0

    # High frequency estimate via simple Laplacian-like kernel
    import cv2
    lap = cv2.Laplacian((arr * 255).astype("uint8"), cv2.CV_64F)
    hf = float(abs(lap).mean())  # higher may indicate generative textures

    # EXIF presence
    exif = getattr(img, "_getexif", lambda: None)()
    has_exif = bool(exif) if exif else False

    # Simple score combine
    # Normalize hf to [0,1] using rough cap
    hf_norm = min(hf / 10.0, 1.0)
    score = 0.6 * hf_norm + (0.4 * (0.0 if has_exif else 1.0))

    details = {
        "width": w, "height": h,
        "has_exif": has_exif,
        "high_freq_score": hf_norm,
        "content_hash": file_sha256(path)
    }
    return score, details

def _video_ai_score(path: str) -> Tuple[float, Dict]:
    """
    Heuristic: sample a few frames, reuse image score, average.
    """
    import cv2
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        return 0.5, {"error": "video open failed", "content_hash": file_sha256(path)}

    total = 0.0
    samples = 0
    details_frames = []
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    step = max(frame_count // 5, 1)
    idx = 0
    while True and samples < 5:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if not ret:
            break
        # Convert to RGB PIL Image through cv2
        import cv2, numpy as np
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        tmp_path = path + f".frame{samples}.png"
        cv2.imwrite(tmp_path, cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
        s, det = _image_ai_score(tmp_path)
        try:
            os.remove(tmp_path)
        except Exception:
            pass
        total += s
        samples += 1
        details_frames.append(det)
        idx += step

    cap.release()
    if samples == 0:
        return 0.5, {"error": "no frames read", "content_hash": file_sha256(path)}

    score = total / samples
    return score, {"frames_analyzed": samples, "frame_details": details_frames, "content_hash": file_sha256(path)}

def _audio_ai_score(path: str) -> Tuple[float, Dict]:
    """
    Heuristic: spectral flatness + zero-crossing rate using librosa (if available).
    """
    try:
        import librosa
        y, sr = librosa.load(path, sr=None, mono=True)
        if y is None or len(y) == 0:
            raise ValueError("Empty audio")
        zcr = float((librosa.feature.zero_crossing_rate(y)[0]).mean())
        flat = float(librosa.feature.spectral_flatness(y=y).mean())
        # Combine into score
        score = min(1.0, 0.7*flat + 0.3*zcr)
        details = {"zcr": zcr, "spectral_flatness": flat, "sr": sr, "content_hash": file_sha256(path)}
        return score, details
    except Exception as e:
        return 0.5, {"error": f"audio analysis failed: {e}", "content_hash": file_sha256(path)}

def _text_ai_score(path: str) -> Tuple[float, Dict]:
    """
    Heuristic: type-token ratio, average sentence length, punctuation regularity.
    """
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fp:
            txt = fp.read()
    except Exception as e:
        return 0.5, {"error": f"text read failed: {e}", "content_hash": file_sha256(path)}

    import re
    words = re.findall(r"[A-Za-z']+", txt)
    unique = len(set(w.lower() for w in words)) or 1
    total = len(words) or 1
    ttr = unique / total

    sentences = re.split(r"[.!?]+", txt)
    avg_len = sum(len(s.split()) for s in sentences if s.strip()) / (len([s for s in sentences if s.strip()]) or 1)

    commas = txt.count(",")
    periods = txt.count(".")
    punct_reg = 1.0 - (abs(commas - periods) / (commas + periods + 1))

    # AI text often has moderate TTR, consistent sentence length, and regular punctuation.
    # Human text can be messy: very high/low TTR and uneven sentence lengths.
    score = 0.5 * (1.0 - abs(ttr - 0.5)) + 0.3 * (1.0 - abs(avg_len - 18) / 18) + 0.2 * punct_reg
    score = max(0.0, min(1.0, score))

    details = {
        "ttr": ttr, "avg_sentence_len": avg_len, "punct_regularity": punct_reg,
        "content_hash": file_sha256(path)
    }
    return score, details

def detect_content(path: str, content_type: str):
    if content_type == "image":
        score, det = _image_ai_score(path)
    elif content_type == "video":
        score, det = _video_ai_score(path)
    elif content_type == "audio":
        score, det = _audio_ai_score(path)
    elif content_type == "text":
        score, det = _text_ai_score(path)
    else:
        score, det = 0.5, {"error": "unknown type", "content_hash": file_sha256(path)}

    # Map score to label/confidence
    is_ai = score >= 0.6
    confidence = abs(score - 0.5) * 2  # 0..1
    det["model"] = "heuristic_v1"
    det["score"] = score
    return is_ai, confidence, det

def verify_text_likelihood(path: str):
    """Aux function used when verify endpoint doesn't find prior record."""
    if ext(path) in {".txt", ".md"}:
        return detect_content(path, "text")
    else:
        return False, 0.0, {"note": "quick estimate only for text files"}
