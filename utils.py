import os
import re
import hashlib
from werkzeug.utils import secure_filename

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".avi", ".webm"}
AUDIO_EXT = {".wav", ".mp3", ".flac", ".m4a", ".ogg"}
TEXT_EXT  = {".txt", ".md"}

def ext(path: str) -> str:
    return os.path.splitext(path)[1].lower()

def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fp:
        for chunk in iter(lambda: fp.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def save_upload_secure(file_storage, folder: str):
    os.makedirs(folder, exist_ok=True)
    filename = secure_filename(file_storage.filename or "upload.bin")
    # ensure uniqueness
    base, e = os.path.splitext(filename)
    import uuid
    filename = f"{base}_{uuid.uuid4().hex[:8]}{e}"
    out_path = os.path.join(folder, filename)
    file_storage.save(out_path)
    return out_path, filename

def allowed_content_type(path: str, declared: str) -> bool:
    e = ext(path)
    if declared == "image":
        return e in IMAGE_EXT
    if declared == "video":
        return e in VIDEO_EXT
    if declared == "audio":
        return e in AUDIO_EXT
    if declared == "text":
        return e in TEXT_EXT
    return False

def safe_load_image(path: str):
    from PIL import Image
    return Image.open(path).convert("RGB")
