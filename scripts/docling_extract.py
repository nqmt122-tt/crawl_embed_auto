#!/usr/bin/env python3
"""
PDF extraction using Docling library for OCR and document parsing.
Designed for Vietnamese customs/HS code documents.
Supports parallel processing for faster batch extraction.
"""

import json
import os
from pathlib import Path
from datetime import datetime
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing


def extract_single_pdf(args):
    """
    Worker function for parallel processing.
    Imports inside function to avoid pickling issues.
    """
    pdf_path, output_dir = args
    pdf_path = Path(pdf_path)
    
    # Import inside function for multiprocessing compatibility
    from docling.document_converter import DocumentConverter
    
    # Skip if already processed
    if output_dir:
        output_path = Path(output_dir)
        json_filename = pdf_path.stem + ".json"
        json_path = output_path / json_filename
        if json_path.exists():
            return {"skipped": True, "filename": pdf_path.name}
    
    try:
        converter = DocumentConverter()
        result = converter.convert(str(pdf_path))
        
        # Export to markdown for readable text
        text_content = result.document.export_to_markdown()
        
        # Create result dictionary
        extraction_result = {
            "source_path": str(pdf_path),
            "filename": pdf_path.name,
            "text": text_content,
            "char_count": len(text_content),
            "word_count": len(text_content.split()),
            "extracted_at": datetime.now().isoformat(),
            "ocr_method": "docling"
        }
        
        # Save to JSON if output directory specified
        if output_dir:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)
            
            json_filename = pdf_path.stem + ".json"
            json_path = output_path / json_filename
            
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(extraction_result, f, ensure_ascii=False, indent=2)
        
        return {"success": True, "filename": pdf_path.name, "chars": len(text_content)}
        
    except Exception as e:
        error_result = {
            "source_path": str(pdf_path),
            "filename": pdf_path.name,
            "error": str(e),
            "extracted_at": datetime.now().isoformat()
        }
        
        # Save error to JSON
        if output_dir:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)
            json_path = output_path / f"{pdf_path.stem}_error.json"
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(error_result, f, ensure_ascii=False, indent=2)
        
        return {"error": True, "filename": pdf_path.name, "message": str(e)}


def batch_extract_parallel(pdf_dir: str, output_dir: str, workers: int = 4, limit: int = None):
    """
    Batch extract PDFs using parallel processing.
    
    Args:
        pdf_dir: Directory containing PDF files
        output_dir: Output directory for JSON results
        workers: Number of parallel workers (default: 4)
        limit: Optional limit on number of files to process
    """
    pdf_dir = Path(pdf_dir)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Get all PDFs
    pdf_files = list(pdf_dir.glob("*.pdf"))
    
    # Filter already processed
    existing = set(f.stem for f in output_path.glob("*.json"))
    pdf_files = [f for f in pdf_files if f.stem not in existing and f"{f.stem}_error" not in existing]
    
    if limit:
        pdf_files = pdf_files[:limit]
    
    total = len(pdf_files)
    print(f"📄 PDFs to process: {total} (skipping {len(existing)} already done)")
    print(f"🔧 Using {workers} parallel workers")
    print(f"📁 Output: {output_dir}\n")
    
    if total == 0:
        print("✅ All files already processed!")
        return
    
    # Prepare args for workers
    args_list = [(str(pdf), output_dir) for pdf in pdf_files]
    
    success_count = 0
    error_count = 0
    
    # Use ProcessPoolExecutor for parallel processing
    with ProcessPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(extract_single_pdf, args): args[0] for args in args_list}
        
        for i, future in enumerate(as_completed(futures), 1):
            result = future.result()
            filename = result.get("filename", "unknown")
            
            if result.get("skipped"):
                print(f"[{i}/{total}] ⏭️  Skipped: {filename}")
            elif result.get("error"):
                error_count += 1
                print(f"[{i}/{total}] ❌ Error: {filename} - {result.get('message', '')[:50]}")
            else:
                success_count += 1
                chars = result.get("chars", 0)
                print(f"[{i}/{total}] ✅ Extracted: {filename} ({chars} chars)")
    
    print(f"\n📊 Summary: {success_count} successful, {error_count} errors")


def extract_pdf_with_docling(pdf_path: str, output_dir: str = None):
    """
    Extract text from a single PDF using Docling.
    """
    return extract_single_pdf((pdf_path, output_dir))


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Extract text from PDFs using Docling")
    parser.add_argument("input", help="PDF file or directory")
    parser.add_argument("-o", "--output", help="Output directory for JSON files")
    parser.add_argument("-n", "--limit", type=int, help="Limit number of files to process")
    parser.add_argument("-w", "--workers", type=int, default=4, 
                        help="Number of parallel workers (default: 4)")
    
    args = parser.parse_args()
    
    input_path = Path(args.input)
    
    if input_path.is_file():
        result = extract_single_pdf((str(input_path), args.output))
        print(f"\n--- Result: {result}")
    elif input_path.is_dir():
        batch_extract_parallel(
            input_path, 
            args.output or "./docling_output", 
            workers=args.workers,
            limit=args.limit
        )
    else:
        print(f"Invalid input: {input_path}")
