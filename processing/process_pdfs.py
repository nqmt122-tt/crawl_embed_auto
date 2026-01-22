"""
Process PDFs from data/pdfs and additional_ptpl.
- Detect digital vs scanned PDFs
- Extract text using pypdf (digital) or pytesseract (scanned)
- Chunk text and generate embeddings (local)
- Store chunks in local pgvector
"""

import os
import sys
import glob
from typing import List, Tuple
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, '/Volumes/Personal/Coding/3/processing')

from config import (
    LOCAL_DB_URL,
    CHUNK_SIZE, CHUNK_OVERLAP,
    PDFS_DIR, ADDITIONAL_PTPL_DIR
)
    PDFS_DIR, ADDITIONAL_PTPL_DIR
)
from utils import chunk_by_sentences, generate_embeddings_batch, count_tokens, extract_text_from_pdf

import psycopg2
from psycopg2.extras import execute_values
# from pypdf import PdfReader (Moved to utils)
# from pdf2image import convert_from_path (Moved to utils)
# import pytesseract (Removed in favor of VietOCR)
from PIL import Image

# Connect to local DB
def get_local_db_connection():
    return psycopg2.connect(LOCAL_DB_URL)


# extract_text_from_pdf moved to utils/pdf_utils.py


def save_chunks_to_local(conn, pdf_path: str, chunks: list, embeddings: list):
    """Save chunks to local pgvector."""
    try:
        cursor = conn.cursor()
        
        # Use filename as 'article_url' equivalent for now, or relative path
        # Simplest is to use the full relative path from project root
        project_root = '/Volumes/Personal/Coding/3/'
        rel_path = pdf_path.replace(project_root, '')
        
        data = [
            (rel_path, 'pdf', pdf_path, i, chunk, embedding)
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings))
        ]
        
        execute_values(
            cursor,
            """
            INSERT INTO chunks (article_url, source_type, source_path, chunk_index, chunk_content, embedding)
            VALUES %s
            """,
            data,
            template="(%s, %s, %s, %s, %s, %s::vector)"
        )
        
        conn.commit()
        cursor.close()
        return True
    except Exception as e:
        print(f"    ❌ Database Error: {e}")
        conn.rollback()
        return False


def get_processed_pdfs(conn) -> set:
    """Get set of processed PDF paths."""
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT source_path FROM chunks WHERE source_type = 'pdf'")
    results = {row[0] for row in cursor.fetchall()}
    cursor.close()
    return results


def main():
    print("=" * 60)
    print("PDF Processing Pipeline (Local Embeddings)")
    print("=" * 60)
    
    # 1. Find all PDFs
    pdf_files = []
    
    # Camnang PDFs
    print(f"📂 Scanning {PDFS_DIR}...")
    pdf_files.extend(glob.glob(f"{PDFS_DIR}/**/*.pdf", recursive=True))
    
    # Additional PTPL
    print(f"📂 Scanning {ADDITIONAL_PTPL_DIR}...")
    pdf_files.extend(glob.glob(f"{ADDITIONAL_PTPL_DIR}/**/*.pdf", recursive=True))
    
    print(f"Found {len(pdf_files)} PDFs total")
    
    # 2. Connect DB
    conn = get_local_db_connection()
    
    # 3. Check processed
    processed_files = get_processed_pdfs(conn)
    print(f"Found {len(processed_files)} already processed")
    
    new_files = [f for f in pdf_files if f not in processed_files]
    print(f"Processing {len(new_files)} new PDFs...\n")
    
    # 4. Process
    for i, pdf_path in enumerate(new_files):
        filename = os.path.basename(pdf_path)
        print(f"[{i+1}/{len(new_files)}] {filename}...")
        
        # Extract
        text = extract_text_from_pdf(pdf_path)
        if not text or len(text) < 50:
            print("    ⚠️ Skipped (No text extracted)")
            continue
            
        print(f"    📄 Text extracted ({len(text)} chars)")
        
        # Chunk
        chunks = chunk_by_sentences(text, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP)
        print(f"    📝 {len(chunks)} chunks")
        
        if not chunks:
            continue
            
        # Embed (Local)
        # Note: generate_embeddings_batch is imported from utils which handles local model
        try:
            embeddings = generate_embeddings_batch(chunks)
        except Exception as e:
            print(f"    ❌ Embedding failed: {e}")
            continue
            
        # Save
        if save_chunks_to_local(conn, pdf_path, chunks, embeddings):
            print("    ✅ Saved to DB")
            
    conn.close()
    print("\nDone!")

if __name__ == "__main__":
    main()
