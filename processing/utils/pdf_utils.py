"""
PDF extraction utilities.
Handles both digital and scanned PDFs.
"""

from pypdf import PdfReader
from pdf2image import convert_from_path
from .vietocr_utils import extract_text_vietocr

def extract_text_from_pdf(pdf_path: str) -> str:
    """
    Extract text from PDF. 
    Tries digital extraction first. If text is too short, falls back to OCR.
    """
    text = ""
    try:
        # 1. Try digital extraction
        try:
            reader = PdfReader(pdf_path)
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        except Exception as e:
            print(f"    ⚠️ Digital extraction failed: {e}")

        # Check if we got enough text (simple heuristic)
        if len(text.strip()) > 50:
             return text.strip()
        
        print(f"    ⚠️ Low text count ({len(text)} chars), falling back to OCR...")
        
        # 2. Fallback to OCR (scanned PDF)
        # Convert PDF to images
        try:
            images = convert_from_path(pdf_path)
        except Exception as e:
             print(f"    ❌ PDF to Image conversion failed: {e}")
             return ""

        ocr_text = ""
        
        for i, image in enumerate(images):
            # Vietnamese OCR using VietOCR
            print(f"      Scanning page {i+1}/{len(images)} with VietOCR...")
            page_text = extract_text_vietocr(image)
            ocr_text += page_text + "\n"
            
        return ocr_text.strip()

    except Exception as e:
        print(f"    ❌ PDF Extraction Error: {e}")
        return ""
