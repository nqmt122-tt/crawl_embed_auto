
import json
import os
from pathlib import Path
from datetime import datetime
from tqdm import tqdm
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.pipeline_options import PdfPipelineOptions, TesseractOcrOptions
from docling.datamodel.base_models import InputFormat

# ============================================
# 📁 CONFIGURE YOUR PATHS HERE (Match Colab)
# ============================================
PDF_INPUT_DIR = "/content/drive/MyDrive/extract/colab_test_pdfs" # Changed to test folder
OUTPUT_DIR = "/content/drive/MyDrive/extract/docling_output_test"
LIMIT = None
# ============================================

def extract_pdf(pdf_path, output_dir):
    """Extract text from a single PDF using Docling with Vietnamese OCR."""
    pdf_path = Path(pdf_path)
    output_path = Path(output_dir)

    # Check if already processed
    json_path = output_path / f"{pdf_path.stem}.json"
    if json_path.exists():
        return {"skipped": True, "filename": pdf_path.name}

    try:
        # Configure Pipeline for Vietnamese
        pipeline_options = PdfPipelineOptions()
        pipeline_options.do_ocr = True
        pipeline_options.do_table_structure = True
        pipeline_options.table_structure_options.do_cell_matching = True
        
        # Important: Add 'vie' for Vietnamese support
        # Ensure 'tesseract-ocr-vie' is installed in Colab environment
        pipeline_options.ocr_options = TesseractOcrOptions(lang=["vie", "eng"])

        # Initialize Converter with options
        converter = DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
            }
        )
        
        result = converter.convert(str(pdf_path))
        text_content = result.document.export_to_markdown()

        extraction_result = {
            "source_path": str(pdf_path),
            "filename": pdf_path.name,
            "text": text_content,
            "char_count": len(text_content),
            "word_count": len(text_content.split()),
            "extracted_at": datetime.now().isoformat(),
            "ocr_method": "docling_vie"
        }

        os.makedirs(output_path, exist_ok=True)
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(extraction_result, f, ensure_ascii=False, indent=2)

        return {"success": True, "filename": pdf_path.name, "chars": len(text_content)}

    except Exception as e:
        # Log error but don't crash
        if not output_path.exists(): os.makedirs(output_path, exist_ok=True)
        
        error_path = output_path / f"{pdf_path.stem}_error.json"
        with open(error_path, 'w', encoding='utf-8') as f:
            json.dump({"error": str(e), "filename": pdf_path.name}, f)
        return {"error": True, "filename": pdf_path.name, "message": str(e)}

def main():
    if not os.path.exists(PDF_INPUT_DIR):
        print(f"❌ PDF folder not found: {PDF_INPUT_DIR}")
        return

    # Get PDF files
    pdf_dir = Path(PDF_INPUT_DIR)
    output_path = Path(OUTPUT_DIR)
    pdf_files = list(pdf_dir.glob("*.pdf"))

    # Filter already processed
    existing = set(f.stem for f in output_path.glob("*.json"))
    pdf_files = [f for f in pdf_files if f.stem not in existing]

    if LIMIT:
        pdf_files = pdf_files[:LIMIT]

    print(f"\n📄 PDFs to process: {len(pdf_files)}")
    print(f"try to process: {len(pdf_files)}")
    print(f"📁 Output: {OUTPUT_DIR}\n")

    # Process with progress bar
    success = 0
    errors = 0

    for pdf_file in tqdm(pdf_files, desc="Extracting PDFs"):
        result = extract_pdf(pdf_file, OUTPUT_DIR)
        if result.get("success"):
            success += 1
        elif result.get("error"):
            errors += 1
            tqdm.write(f"❌ Error: {result['filename']} - {result.get('message', '')[:50]}")

    print(f"\n✅ Done! {success} successful, {errors} errors")
    print(f"📁 Results saved to: {OUTPUT_DIR}")

if __name__ == "__main__":
    main()
