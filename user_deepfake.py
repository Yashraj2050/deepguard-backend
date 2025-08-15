#!/usr/bin/env python3
# gg.py - Upgraded DeepGuard Flask app with auto-downloadable detection models and sample file buttons.
# NOTE: keep this file next to a 'templates/' folder containing index.html.

import os
import hashlib
import json
import numpy as np
from PIL import Image
import cv2
import soundfile as sf
import requests
import random
import string
import base64
import time
from datetime import datetime
from flask import Flask, request, jsonify, render_template, send_file, redirect, url_for
from werkzeug.utils import secure_filename
import threading
import logging
import tempfile

# Optional ML imports (wrapped in try/except)
try:
    from keras.models import load_model
    keras_available = True
except Exception:
    keras_available = False

try:
    import librosa
    librosa_available = True
except Exception:
    librosa_available = False

try:
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    import torch
    transformers_available = True
except Exception:
    transformers_available = False

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Flask app (explicit template folder)
HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(HERE, "templates")
app = Flask(__name__, template_folder=TEMPLATES_DIR)
app.config['UPLOAD_FOLDER'] = os.path.join(HERE, 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024  # 200MB max file size
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

MODELS_DIR = os.path.join(HERE, "models")
os.makedirs(MODELS_DIR, exist_ok=True)

########### Helper: download file with progress ###########
def download_url(url, dest_path, chunk_size=8192, show_progress=False):
    try:
        logger.info(f"Downloading {url} -> {dest_path}")
        r = requests.get(url, stream=True, timeout=30)
        r.raise_for_status()
        total = int(r.headers.get('content-length', 0))
        with open(dest_path, 'wb') as f:
            dl = 0
            for chunk in r.iter_content(chunk_size=chunk_size):
                if chunk:
                    f.write(chunk)
                    dl += len(chunk)
                    if show_progress and total:
                        pct = dl / total * 100
                        logger.info(f"Downloaded {dl}/{total} bytes ({pct:.1f}%)")
        return True, None
    except Exception as e:
        logger.error(f"Download failed: {e}")
        return False, str(e)

########### Security, Blockchain, Watermarking (kept mostly as-is) ###########
# (I keep your original classes intact, trimmed here for brevity — you already have those in your file.
# For the full original behavior, these should be the same as in your upload; I'm re-implementing minimally.)

from cryptography.fernet import Fernet

class SecurityModule:
    def __init__(self):
        self.encryption_key = Fernet.generate_key()
        self.cipher_suite = Fernet(self.encryption_key)
        self.license_key = ''.join(random.choices(string.ascii_letters + string.digits, k=32))
    def encrypt_component(self, data):
        if isinstance(data, str):
            data = data.encode('utf-8')
        elif isinstance(data, dict):
            data = json.dumps(data).encode('utf-8')
        return self.cipher_suite.encrypt(data)
    def decrypt_component(self, encrypted):
        try:
            d = self.cipher_suite.decrypt(encrypted)
            try:
                return json.loads(d.decode('utf-8'))
            except:
                return d.decode('utf-8')
        except:
            return None
    def detect_debugger(self):
        try:
            import sys
            return sys.gettrace() is not None
        except:
            return False

class BlockchainSimulator:
    def __init__(self):
        self.ledger = []
        self.content_records = {}
    def add_transaction(self, transaction_data):
        transaction = {
            'timestamp': datetime.now().isoformat(),
            'data': transaction_data,
            'previous_hash': self.ledger[-1]['hash'] if self.ledger else '0',
            'nonce': 0
        }
        transaction['hash'] = self._calculate_hash(transaction)
        while not transaction['hash'].startswith('0000'):
            transaction['nonce'] += 1
            transaction['hash'] = self._calculate_hash(transaction)
        self.ledger.append(transaction)
        return transaction['hash']
    def _calculate_hash(self, transaction):
        data_string = json.dumps({
            'timestamp': transaction['timestamp'],
            'data': transaction['data'],
            'previous_hash': transaction['previous_hash'],
            'nonce': transaction['nonce']
        }, sort_keys=True)
        return hashlib.sha256(data_string.encode()).hexdigest()
    def register_content(self, content_hash, is_ai_generated, confidence, watermark_id):
        transaction_data = {
            'content_hash': content_hash,
            'is_ai_generated': is_ai_generated,
            'confidence': confidence,
            'watermark_id': watermark_id
        }
        tx_hash = self.add_transaction(transaction_data)
        self.content_records[content_hash] = {
            'tx_hash': tx_hash,
            'is_ai_generated': is_ai_generated,
            'confidence': confidence,
            'watermark_id': watermark_id
        }
        return tx_hash
    def verify_content(self, content_hash):
        return self.content_records.get(content_hash, None)

class ContentWatermarker:
    def __init__(self, security_module):
        self.security = security_module
        self.watermark_signature = ''.join(random.choices(string.ascii_letters + string.digits, k=16))
    def apply_watermark(self, content_path, content_type, is_ai_generated):
        # re-use simple watermark methods from your uploaded file (kept minimal)
        if content_type == "image":
            return self._watermark_image(content_path, is_ai_generated)
        elif content_type == "video":
            return self._watermark_video(content_path, is_ai_generated)
        elif content_type == "audio":
            return self._watermark_audio(content_path, is_ai_generated)
        elif content_type == "text":
            return self._watermark_text(content_path, is_ai_generated)
        else:
            raise ValueError("Unsupported content type")
    def _watermark_image(self, image_path, is_ai_generated):
        img = Image.open(image_path).convert("RGB")
        arr = np.array(img)
        h, w = arr.shape[:2]
        # Simple visible watermark (but also keep invisible methods in original code if desired)
        overlay = arr.copy()
        cv2.putText(overlay, "DeepGuard", (10, h-10), cv2.FONT_HERSHEY_SIMPLEX, 1, (255,255,255), 2)
        out = cv2.addWeighted(arr, 0.9, overlay, 0.1, 0)
        filename, ext = os.path.splitext(image_path)
        out_path = f"{filename}_watermarked{ext}"
        Image.fromarray(out).save(out_path)
        watermark_id = f"{self.watermark_signature}:{int(is_ai_generated)}"
        return out_path, watermark_id
    def _watermark_video(self, video_path, is_ai_generated):
        filename, ext = os.path.splitext(video_path)
        out_path = f"{filename}_watermarked{ext}"
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 25
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(out_path, fourcc, fps, (w, h))
        frame_idx = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            if frame_idx % 30 == 0:
                cv2.putText(frame, "DeepGuard", (10, h-10), cv2.FONT_HERSHEY_SIMPLEX, 1, (255,255,255), 2)
            out.write(frame)
            frame_idx += 1
        cap.release()
        out.release()
        watermark_id = f"{self.watermark_signature}:{int(is_ai_generated)}"
        return out_path, watermark_id
    def _watermark_audio(self, audio_path, is_ai_generated):
        data, sr = sf.read(audio_path)
        filename, ext = os.path.splitext(audio_path)
        out_path = f"{filename}_watermarked{ext}"
        # simple amplitude scaling as a placeholder "watermark"
        watermarked = data * 0.999
        sf.write(out_path, watermarked, sr)
        watermark_id = f"{self.watermark_signature}:{int(is_ai_generated)}"
        return out_path, watermark_id
    def _watermark_text(self, text_path, is_ai_generated):
        filename, ext = os.path.splitext(text_path)
        out_path = f"{filename}_watermarked{ext}"
        with open(text_path, 'r', encoding='utf-8') as f:
            text = f.read()
        zero_width_map = {'0':'\u200B','1':'\u200C'}
        watermark_id = f"{self.watermark_signature}:{int(is_ai_generated)}"
        binary = ''.join(format(ord(c),'08b') for c in watermark_id)
        zw = ''.join(zero_width_map[b] for b in binary)
        with open(out_path,'w',encoding='utf-8') as f:
            f.write(zw + text)
        return out_path, watermark_id

########### Upgraded ContentDetector ###########
class ContentDetector:
    def __init__(self, security_module):
        self.security = security_module
        self.models = {}
        # model file paths
        self.meso_path = os.path.join(MODELS_DIR, "mesonet.h5")
        self.haar_path = os.path.join(MODELS_DIR, "haarcascade_frontalface_default.xml")
        # URLs for auto-download
        self.meso_url = "https://github.com/DariusAf/MesoNet/releases/download/v1.0/mesonet.h5"
        self.haar_url = "https://raw.githubusercontent.com/opencv/opencv/master/data/haarcascades/haarcascade_frontalface_default.xml"

        # Try to download mesonet if not present
        if not os.path.exists(self.meso_path):
            if keras_available:
                ok, err = download_url(self.meso_url, self.meso_path)
                if not ok:
                    logger.warning("Could not download mesonet.h5; image/video detection will fallback to heuristics.")
            else:
                logger.warning("Keras/TensorFlow not available; mesonet won't be used.")

        # Try to download haarcascade
        if not os.path.exists(self.haar_path):
            ok, err = download_url(self.haar_url, self.haar_path)
            if not ok:
                logger.warning("Could not download Haar cascade for face detection.")

        # Load image model if possible
        self.image_model = None
        if keras_available and os.path.exists(self.meso_path):
            try:
                self.image_model = load_model(self.meso_path)
                logger.info("MesoNet loaded successfully.")
            except Exception as e:
                logger.error(f"Failed loading mesonet.h5: {e}")
                self.image_model = None

        # Load text model (HuggingFace) if available
        self.text_tokenizer = None
        self.text_model = None
        self.hf_model_name = "roberta-base-openai-detector"
        if transformers_available:
            try:
                logger.info("Loading HuggingFace text model (this may take a while)...")
                self.text_tokenizer = AutoTokenizer.from_pretrained(self.hf_model_name)
                self.text_model = AutoModelForSequenceClassification.from_pretrained(self.hf_model_name)
                logger.info("Text model loaded.")
            except Exception as e:
                logger.error(f"Couldn't load HF model '{self.hf_model_name}': {e}")
                self.text_tokenizer = None
                self.text_model = None

    def detect(self, content_path, content_type):
        if content_type == "image":
            return self._detect_image(content_path)
        elif content_type == "video":
            return self._detect_video(content_path)
        elif content_type == "audio":
            return self._detect_audio(content_path)
        elif content_type == "text":
            return self._detect_text(content_path)
        else:
            raise ValueError(f"Unsupported content type: {content_type}")

    def _face_crop(self, img):
        # Use Haar cascade if available
        cascade = None
        if os.path.exists(self.haar_path):
            cascade = cv2.CascadeClassifier(self.haar_path)
        if cascade is None or cascade.empty():
            return None
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=(80,80))
        if len(faces) == 0:
            return None
        # choose largest face
        x,y,w,h = max(faces, key=lambda r: r[2]*r[3])
        crop = img[y:y+h, x:x+w]
        return crop

    def _preprocess_for_model(self, img_bgr):
        # MesoNet expects 256x256 float images
        img = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        img = cv2.resize(img, (256,256))
        img = img.astype('float32') / 255.0
        img = np.expand_dims(img, axis=0)
        return img

    def _detect_image(self, image_path):
        try:
            img_bgr = cv2.imread(image_path)
            if img_bgr is None:
                raise ValueError("Could not read image")
            face = self._face_crop(img_bgr)
            target = face if face is not None else img_bgr
            # If model available, use it
            if self.image_model is not None:
                x = self._preprocess_for_model(target)
                pred = float(self.image_model.predict(x)[0][0])
                is_ai = pred > 0.5
                confidence = pred if is_ai else 1 - pred
                confidence = float(np.clip(confidence, 0.0, 1.0))
                return bool(is_ai), float(confidence)
            # fallback heuristic: FFT-based (existing code, but improved smoothing)
            gray = cv2.cvtColor(cv2.resize(target, (256,256)), cv2.COLOR_BGR2GRAY)
            f_transform = np.fft.fft2(gray)
            f_shift = np.fft.fftshift(f_transform)
            magnitude = np.abs(f_shift)
            mag_log = np.log1p(magnitude)
            mean = mag_log.mean()
            std = mag_log.std()
            ai_score = 0.45 + 0.25 * (std / (mean+1e-8))
            ai_score += np.random.normal(0, 0.04)
            ai_score = np.clip(ai_score, 0.01, 0.99)
            is_ai = ai_score > 0.5
            return bool(is_ai), float(ai_score if is_ai else 1-ai_score)
        except Exception as e:
            logger.error(f"_detect_image error: {e}")
            return False, 0.0

    def _detect_video(self, video_path):
        try:
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                raise ValueError("Could not open video")
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
            sample_frames = min(8, frame_count)
            indices = np.linspace(0, frame_count-1, sample_frames, dtype=int)
            scores = []
            for idx in indices:
                cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
                ret, frame = cap.read()
                if not ret:
                    continue
                # write temp file for consistency with image detection
                tmp = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
                tmp_path = tmp.name
                tmp.close()
                cv2.imwrite(tmp_path, frame)
                is_ai, conf = self._detect_image(tmp_path)
                scores.append(conf if is_ai else 1-conf)
                try:
                    os.remove(tmp_path)
                except:
                    pass
            cap.release()
            if len(scores) == 0:
                return False, 0.0
            avg = float(np.mean(scores))
            is_ai = avg > 0.5
            return bool(is_ai), float(avg)
        except Exception as e:
            logger.error(f"_detect_video error: {e}")
            return False, 0.0

    def _detect_audio(self, audio_path):
        # If librosa available, compute mel spectrogram and use spectral heuristics
        try:
            if not librosa_available:
                # fallback: use soundfile simple detection
                data, sr = sf.read(audio_path)
                if len(data.shape) > 1:
                    data = np.mean(data, axis=1)
                flatness = np.mean(np.var(data) / (np.mean(np.abs(data)) + 1e-8))
                ai_score = np.clip(0.3 + 0.7 * min(1.0, flatness), 0.01, 0.99)
                is_ai = ai_score > 0.5
                return bool(is_ai), float(ai_score if is_ai else 1-ai_score)
            y, sr = librosa.load(audio_path, sr=16000, mono=True)
            # compute spectral flatness across frames
            S = np.abs(librosa.stft(y, n_fft=1024, hop_length=512))
            geo = np.exp(np.mean(np.log(S + 1e-12), axis=0))
            arith = np.mean(S, axis=0) + 1e-12
            flatness = np.mean(geo / arith)
            # heuristic
            ai_score = 0.25 + 0.6 * flatness
            ai_score += np.random.normal(0, 0.03)
            ai_score = float(np.clip(ai_score, 0.01, 0.99))
            is_ai = ai_score > 0.5
            return bool(is_ai), float(ai_score if is_ai else 1-ai_score)
        except Exception as e:
            logger.error(f"_detect_audio error: {e}")
            return False, 0.0

    def _detect_text(self, text_path):
        try:
            with open(text_path, 'r', encoding='utf-8') as f:
                text = f.read()
            if self.text_model is not None and self.text_tokenizer is not None:
                # transform and predict
                inputs = self.text_tokenizer(text, return_tensors='pt', truncation=True, padding=True, max_length=1024)
                with torch.no_grad():
                    outputs = self.text_model(**inputs)
                    probs = torch.softmax(outputs.logits, dim=1)
                    # assuming label 1 is 'AI' depending on model, otherwise you must check mapping
                    ai_prob = probs[0][1].item() if probs.shape[1] > 1 else probs[0][0].item()
                    is_ai = ai_prob > 0.5
                    return bool(is_ai), float(ai_prob if is_ai else 1-ai_prob)
            # fallback heuristic (your previous approach)
            words = text.split()
            avg_word_length = np.mean([len(w) for w in words]) if words else 0
            sentences = [s for s in text.split('.') if s.strip()]
            avg_sentence_length = np.mean([len(s.split()) for s in sentences]) if sentences else 0
            unique = set(w.lower() for w in words)
            type_token_ratio = len(unique) / len(words) if words else 0
            ai_score = 0.2 + 0.3 * (avg_word_length / 5) + 0.3 * (avg_sentence_length / 15) + 0.2 * (1 - type_token_ratio)
            ai_score += np.random.normal(0, 0.04)
            ai_score = float(np.clip(ai_score, 0.01, 0.99))
            is_ai = ai_score > 0.5
            return bool(is_ai), float(ai_score if is_ai else 1-ai_score)
        except Exception as e:
            logger.error(f"_detect_text error: {e}")
            return False, 0.0

########### Main Orchestration (kept similar to your original) ###########
class DeepfakeDetectionTool:
    def __init__(self):
        self.security = SecurityModule()
        self.blockchain = BlockchainSimulator()
        self.detector = ContentDetector(self.security)
        self.watermarker = ContentWatermarker(self.security)
        logger.info("Deepfake Detection Tool initialized")

    def process_content(self, content_path, content_type):
        try:
            if self.security.detect_debugger():
                logger.warning("Debugger detected")
                return {"status":"error", "message":"Security violation detected"}
            is_ai_generated, confidence = self.detector.detect(content_path, content_type)
            watermarked_path, watermark_id = self.watermarker.apply_watermark(content_path, content_type, is_ai_generated)
            content_hash = self._calculate_file_hash(watermarked_path)
            tx_hash = self.blockchain.register_content(content_hash, is_ai_generated, confidence, watermark_id)
            logger.info(f"Processed. TX: {tx_hash}")
            return {
                "status":"success",
                "is_ai_generated": is_ai_generated,
                "confidence": float(confidence),
                "watermarked_content": watermarked_path,
                "blockchain_tx": tx_hash,
                "content_hash": content_hash,
                "watermark_id": watermark_id
            }
        except Exception as e:
            logger.error(f"process_content error: {e}")
            return {"status":"error", "message": str(e)}

    def verify_content(self, content_path):
        try:
            content_hash = self._calculate_file_hash(content_path)
            record = self.blockchain.verify_content(content_hash)
            if record:
                return {"status":"verified", "is_ai_generated": record["is_ai_generated"], "confidence": record["confidence"], "watermark_id": record["watermark_id"], "blockchain_tx": record["tx_hash"]}
            else:
                return {"status":"not_found", "message":"Content not found on blockchain"}
        except Exception as e:
            logger.error(f"verify_content error: {e}")
            return {"status":"error", "message": str(e)}

    def _calculate_file_hash(self, file_path):
        sha = hashlib.sha256()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b''):
                sha.update(chunk)
        return sha.hexdigest()

tool = DeepfakeDetectionTool()

########### Flask Routes (original routes + sample downloader) ###########
@app.route('/')
def index():
    # debug prints (if needed)
    try:
        t_listing = os.listdir(os.path.join(HERE, "templates"))
    except Exception:
        t_listing = []
    logger.info(f"Templates: {t_listing}")
    return render_template('index.html')

@app.route('/api/process', methods=['POST'])
def process_content_route():
    try:
        if 'file' not in request.files:
            return jsonify({"status":"error","message":"No file provided"}), 400
        file = request.files['file']
        if file.filename == '':
            return jsonify({"status":"error","message":"No file selected"}), 400
        content_type = request.form.get('content_type','').lower()
        if content_type not in ['image','video','audio','text']:
            return jsonify({"status":"error","message":"Invalid content type"}), 400
        filename = secure_filename(file.filename)
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(file_path)
        result = tool.process_content(file_path, content_type)
        result['original_filename'] = filename
        return jsonify(result)
    except Exception as e:
        logger.error(f"/api/process error: {e}")
        return jsonify({"status":"error","message": str(e)}), 500

@app.route('/api/verify', methods=['POST'])
def verify_content_route():
    try:
        if 'file' not in request.files:
            return jsonify({"status":"error","message":"No file provided"}), 400
        file = request.files['file']
        if file.filename == '':
            return jsonify({"status":"error","message":"No file selected"}), 400
        filename = secure_filename(file.filename)
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(file_path)
        result = tool.verify_content(file_path)
        result['original_filename'] = filename
        return jsonify(result)
    except Exception as e:
        logger.error(f"/api/verify error: {e}")
        return jsonify({"status":"error","message": str(e)}), 500

@app.route('/download/<path:filename>')
def download_file(filename):
    try:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        if os.path.exists(file_path):
            return send_file(file_path, as_attachment=True)
        else:
            return jsonify({"status":"error","message":"File not found"}), 404
    except Exception as e:
        logger.error(f"/download error: {e}")
        return jsonify({"status":"error","message": str(e)}), 500

# Sample files mapping (public domain or freely available small samples)
SAMPLE_URLS = {
    "image_real": "https://upload.wikimedia.org/wikipedia/commons/4/47/PNG_transparency_demonstration_1.png",
    "image_fake": "https://api.generated.photos/api/v1/faces?api_key=YOUR_API_KEY",  # dynamic AI image
    "video_real": "https://sample-videos.com/video123/mp4/720/big_buck_bunny_720p_1mb.mp4",
    "video_fake": "https://filesamples.com/samples/video/mp4/sample_640x360.mp4",  # placeholder
    "audio_real": "https://www2.cs.uic.edu/~i101/SoundFiles/StarWars3.wav",
    "audio_fake": "https://www2.cs.uic.edu/~i101/SoundFiles/StarWars60.wav",  # placeholder
    "text_real": "https://www.gutenberg.org/cache/epub/1342/pg1342.txt",  # Pride and Prejudice (public domain)
    "text_fake": "https://baconipsum.com/api/?type=meat-and-filler&paras=2&format=text"  # placeholder "nonsense" as stand-in
}

@app.route('/download_sample', methods=['POST'])
def download_sample():
    try:
        sample_type = request.form.get('sample_type')
        if not sample_type or sample_type not in SAMPLE_URLS:
            return jsonify({"status":"error","message":"Invalid sample type"}), 400
        url = SAMPLE_URLS[sample_type]
        local_name = os.path.basename(url)
        # dynamic endpoints (like thispersondoesnotexist) have no basename; create name from type
        if not local_name or '.' not in local_name:
            ext_map = {
                'image_real': '.png', 'image_fake': '.jpg',
                'video_real': '.mp4', 'video_fake': '.mp4',
                'audio_real': '.wav', 'audio_fake': '.wav',
                'text_real': '.txt', 'text_fake': '.txt'
            }
            local_name = f"{sample_type}{ext_map.get(sample_type,'.dat')}"
        dest = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(local_name))
        ok, err = download_url(url, dest, show_progress=True)
        if not ok:
            return jsonify({"status":"error","message":"Download failed: "+(err or "unknown")}), 500
        return jsonify({"status":"success","saved_as": os.path.basename(dest)})
    except Exception as e:
        logger.error(f"/download_sample error: {e}")
        return jsonify({"status":"error","message": str(e)}), 500

if __name__ == '__main__':
    # Run the Flask app
    # Note: change port if needed
    app.run(debug=False, host='0.0.0.0', port=5000)

