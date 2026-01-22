"""
VietOCR utility for Vietnamese text extraction.
Wraps the vietocr library for easy use in the pipeline.
"""

import sys
from PIL import Image
import torch
import numpy as np

# Try to import vietocr
try:
    from vietocr.tool.predictor import Predictor
    from vietocr.tool.config import Cfg
except ImportError:
    print("⚠️ VietOCR not found. Please install: pip install vietocr")
    Predictor = None
    Cfg = None

sys.path.append('/Volumes/Personal/Coding/3/processing')
from config import VIETOCR_MODEL, VIETOCR_DEVICE

# Global predictor cache
_PREDICTOR = None

def get_predictor():
    """
    Get or initialize the VietOCR predictor.
    """
    global _PREDICTOR
    if _PREDICTOR is None:
        if Predictor is None:
            raise ImportError("VietOCR library not installed")
            
        print(f"    ⏳ Loading VietOCR model ({VIETOCR_MODEL})...")
        
        # Configure VietOCR
        config = Cfg.load_config_from_name(VIETOCR_MODEL)
        config['device'] = VIETOCR_DEVICE
        config['cnn']['pretrained'] = False
        config['predictor']['beamsearch'] = False
        
        _PREDICTOR = Predictor(config)
        print("    ✅ VietOCR model loaded")
        
    return _PREDICTOR

def extract_text_vietocr(image) -> str:
    """
    Extract text from a PIL Image using VietOCR.
    """
    try:
        predictor = get_predictor()
        # VietOCR expects PIL image
        text = predictor.predict(image)
        return text
    except Exception as e:
        print(f"    ❌ VietOCR Error: {e}")
        return ""

def batch_extract_text(images) -> list:
    """
    Extract text from a list of images.
    """
    predictor = get_predictor()
    results = []
    for img in images:
        try:
            res = predictor.predict(img)
            results.append(res)
        except:
            results.append("")
    return results
