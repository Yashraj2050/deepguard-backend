"""
Adapter: if the user's deepfake.py exposes usable functions, call them.
Fallback to heuristic detectors otherwise.
Expected (any of):
- analyze(file_path: str, content_type: str) -> dict
- detect(file_path: str, content_type: str) -> dict
- process_content(file_path: str, content_type: str) -> dict
Return dict should ideally include:
  { "is_ai_generated": bool, "confidence": float, "details": {...} }
"""
from typing import Tuple, Dict
import importlib
import traceback

from detection import detect_content as _heuristic_detect

def _try_user_module():
    try:
        mod = importlib.import_module("user_deepfake")
        return mod
    except Exception:
        return None

def _call_if_exists(mod, fname, *args, **kwargs):
    fn = getattr(mod, fname, None)
    if callable(fn):
        return fn(*args, **kwargs)
    return None

def detect_with_user_or_fallback(path: str, content_type: str):
    mod = _try_user_module()
    if mod:
        for name in ["analyze", "detect", "process_content"]:
            try:
                out = _call_if_exists(mod, name, path, content_type)
                if isinstance(out, dict) and "is_ai_generated" in out:
                    is_ai = bool(out.get("is_ai_generated", False))
                    conf = float(out.get("confidence", 0.0))
                    details = out.get("details", {})
                    details["source"] = f"user_deepfake.{name}"
                    return is_ai, conf, details
            except Exception as e:
                # continue to next
                err = traceback.format_exc()
                last_err = err
        # If module exists but no usable function found, fall back:
    # Fallback
    is_ai, conf, details = _heuristic_detect(path, content_type)
    details["source"] = "heuristic_fallback"
    return is_ai, conf, details
