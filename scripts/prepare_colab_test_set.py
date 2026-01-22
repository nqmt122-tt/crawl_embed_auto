
import os
import shutil
import json
from pathlib import Path

# Paths
DOCLING_OUTPUT_DIR = Path("/Volumes/Personal/Coding/3/data/extracted/docling_pdf_extracted_colab")
PDF_SOURCE_DIR = Path("/Volumes/Personal/Coding/3/data/data/pdfs")
DEST_DIR = Path("/Volumes/Personal/Coding/3/data/colab_test")

def main():
    if not DOCLING_OUTPUT_DIR.exists():
        print(f"Error: {DOCLING_OUTPUT_DIR} does not exist.")
        return

    # List all JSON files
    json_files = list(DOCLING_OUTPUT_DIR.glob("*.json"))
    print(f"Found {len(json_files)} extracted JSON files.")

    # Sort files by size (ascending) to find "failed" or "empty" extractions first
    # Small JSONs likely contain little text or error messages
    json_files.sort(key=lambda x: x.stat().st_size)

    # Pick top 50
    selected_files = json_files[:50]
    print(f"Selected {len(selected_files)} files for re-testing.")

    count = 0
    for json_file in selected_files:
        # derive PDF name:  file.pdf.json -> file.pdf  OR file.json -> file.pdf ??
        # In the context, example was: 163...KD4.json -> 163...KD4.pdf
        # Let's try matching stem + .pdf
        
        # Check standard naming convention (name.pdf -> name.json or name.pdf.json)
        # Based on previous `ls`, files end in .json. 
        # Example: `198-tb-kd6....json` derived from `198-tb-kd6....pdf`
        
        pdf_name = json_file.stem 
        # If the json filename doesn't end in .pdf, we just add it. 
        # If it was name.pdf.json, stem is name.pdf. 
        # If it was name.json, stem is name.
        # Let's check if the stem ends in .pdf (unlikely for stem, usually just name)
        
        # Actually in the previous `ls` output:
        # `198-tb-kd6-ma-hs-vai-det-thoi-duoc-phu-keo-acrylic_198-TB-KD6.json`
        # PDF was `198-tb-kd6-ma-hs-vai-det-thoi-duoc-phu-keo-acrylic_198-TB-KD6.pdf`
        # So we simply append .pdf to the stem.
        
        pdf_filename = pdf_name
        if not pdf_filename.lower().endswith('.pdf'):
             pdf_filename += ".pdf"
             
        src_pdf = PDF_SOURCE_DIR / pdf_filename
        
        # Fallback: sometimes names might be slightly different or truncated.
        if not src_pdf.exists():
            # Try to find by partial match if exact missing? 
            # Or just skip/report
            print(f"Warning: PDF not found for {json_file.name} -> {pdf_filename}")
            continue
            
        dst_pdf = DEST_DIR / pdf_filename
        shutil.copy2(src_pdf, dst_pdf)
        count += 1
        
    print(f"Successfully copied {count} PDFs to {DEST_DIR}")

if __name__ == "__main__":
    main()
