
import sys
import os
from PIL import Image
from pdf2image import convert_from_path
import torch

try:
    from vietocr.tool.predictor import Predictor
    from vietocr.tool.config import Cfg
except ImportError:
    print("VietOCR not installed")
    sys.exit(1)

# Path directly to the file we found
PDF_PATH = "/Volumes/Personal/Coding/3/websites/camnang/data/pdfs/1376-tb-tchq-ma-hs-day-dien-boc-nhua-fluoropolymer_1376.2018-With-Watermark.pdf"

VIETOCR_MODEL = 'vgg_transformer'
VIETOCR_DEVICE = 'cpu'

def debug_ocr():
    print(f"Checking file: {PDF_PATH}")
    if not os.path.exists(PDF_PATH):
        print("File not found!")
        return

    print("Converting to image...")
    images = convert_from_path(PDF_PATH)
    print(f"Converted {len(images)} pages.")

    print(f"Loading VietOCR model ({VIETOCR_MODEL})...")
    config = Cfg.load_config_from_name(VIETOCR_MODEL)
    config['device'] = VIETOCR_DEVICE
    config['cnn']['pretrained'] = False
    config['predictor']['beamsearch'] = False
    predictor = Predictor(config)
    print("Model loaded.")
    
    # Try Page 1
    print("\n--- Processing Page 1 ---")
    img = images[0]
    
    # Raw prediction
    print("Predicting...")
    text = predictor.predict(img)
    
    print("\n[RESULT START]")
    print(f"'{text}'")
    print("[RESULT END]")
    
    print(f"Length: {len(text)}")
    
if __name__ == "__main__":
    debug_ocr()
