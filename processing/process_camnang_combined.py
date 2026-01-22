"""
Process content for RAG Phase 2:
1. Camnang Articles (Text + Embedded PDFs)
2. Additional Data Files (PDFs, Text) from local folder

Method:
- For Articles: combine article content + text extracted from linked PDFs.
- For Additional Files: extract text from file.
- Chunk and Embed (Multilingual).
- Store in pgvector.

Usage:
    python process_camnang_combined.py
"""

import sys
import os
import glob
import argparse
import gc
from typing import List, Dict, Optional
import mimetypes
try:
    from docx import Document
except ImportError:
    Document = None

sys.path.insert(0, '/Volumes/Personal/Coding/3/processing')

import psycopg2
from psycopg2.extras import execute_values
from supabase import create_client, Client

from config import (
    SUPABASE_URL, SUPABASE_KEY,
    LOCAL_DB_URL,
    CHUNK_SIZE, CHUNK_OVERLAP,
    PDFS_DIR, ADDITIONAL_DATA_DIR,
    EMBEDDING_MODEL_NAME
)
from utils import (
    clean_for_rag, chunk_by_sentences, generate_embeddings_batch, 
    extract_text_from_pdf, count_words
)

# Connect to DBs
def get_supabase():
    return create_client(SUPABASE_URL, SUPABASE_KEY)

def get_local_db():
    return psycopg2.connect(LOCAL_DB_URL)

# ============================================================================
# Core Logic
# ============================================================================

def get_article_pdfs(article: Dict) -> List[str]:
    """
    Find local PDF files corresponding to the article.
    Based on logic in camnang_crawler: {slug}_{filename}
    """
    url = article.get('url', '')
    if not url:
        return []
        
    slug = url.rstrip('/').split('/')[-1]
    safe_slug = slug.replace('-', '_') # Simple heuristic, crawler uses more complex regex
    
    # Try to find matching files in PDFS_DIR
    # This is a bit loose, ideally we store the PDF filenames in Supabase
    # But for now we scan PDFS_DIR for files starting with slug
    
    # Better approach: check 'pdf_urls' column if it exists, or 'content' for links
    # But crawler saves to JSON, syncing to Supabase might not have included pdf filenames yet?
    # Let's check matching by slug prefix in PDFS_DIR
    
    matched_files = []
    # Normalize slug for matching (crawler replaces non-word chars with _)
    import re
    crawler_safe_slug = re.sub(r'[^\w\-]', '_', slug)[:50]
    
    search_pattern = os.path.join(PDFS_DIR, f"{crawler_safe_slug}_*.pdf")
    matched_files = glob.glob(search_pattern)
    
    return matched_files

def process_content_item(conn, source_url: str, content: str, source_type: str, metadata: Dict):
    """
    Chunk, Embed, and Save content.
    """
    if not content or len(content) < 50:
        return False

    # Chunk
    chunks = chunk_by_sentences(content, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP)
    if not chunks:
        return False
        
    print(f"    📝 {len(chunks)} chunks")
    
    # Embed
    try:
        embeddings = generate_embeddings_batch(chunks)
    except Exception as e:
        print(f"    ❌ Embedding error: {e}")
        return False
        
    # Save
    try:
        cursor = conn.cursor()
        data = [
            (source_url, source_type, metadata.get('source_path', source_url), i, chunk, embedding)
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
        print(f"    ❌ DB Error: {e}")
        conn.rollback()
        return False

# ============================================================================
# Processors
# ============================================================================

def process_camnang_articles(supabase, local_conn, limit=None):
    """Process Camnang articles (merging text + PDFs)."""
    print("\n📦 Processing Camnang Articles...")
    
    # Fetch articles from 'camnang' source
    # We want those that HAVEN'T been processed with 'article_with_pdf' type
    # But checking that in chunks table is hard one-by-one.
    # We'll just fetch all processing candidates from Supabase.
    
    query = supabase.table('articles').select('*').eq('source', 'camnang')
    if limit:
        query = query.limit(limit)
    articles = query.execute().data
    
    print(f"Found {len(articles)} articles.")
    
    cursor = local_conn.cursor()
    cursor.execute("SELECT DISTINCT article_url FROM chunks WHERE source_type = 'article_with_pdf'")
    processed = {row[0] for row in cursor.fetchall()}
    cursor.close()
    
    for i, article in enumerate(articles):
        url = article['url']
        if url in processed:
            continue
            
        print(f"[{i+1}/{len(articles)}] {article.get('title', 'Untitled')[:50]}...")
        
        # 1. Get Article Text
        text_content = clean_for_rag(article.get('content', ''))
        
        # 2. Get PDF Text
        pdf_files = get_article_pdfs(article)
        pdf_text = ""
        for pdf_path in pdf_files:
            print(f"    📄 Found PDF: {os.path.basename(pdf_path)}")
            extracted = extract_text_from_pdf(pdf_path)
            if extracted:
                pdf_text += f"\n\n--- PDF CONTENT ({os.path.basename(pdf_path)}) ---\n{extracted}"
        
        # 3. Combine
        full_content = text_content + "\n" + pdf_text
        
        if len(full_content) < 50:
            print("    ⚠️ Content too short, skipping")
            continue
            
        # 4. Save
        success = process_content_item(
            local_conn, 
            url, 
            full_content, 
            'article_with_pdf',
            {'source_path': url}
        )
        
        if success:
            print("    ✅ Saved combined content")
        
        # Free memory
        del full_content, text_content, pdf_text
        gc.collect()

def process_additional_data(local_conn):
    """Process files in generic data folder."""
    print(f"\n📂 Scanning {ADDITIONAL_DATA_DIR}...")
    
    if not os.path.exists(ADDITIONAL_DATA_DIR):
        print(f"Warning: {ADDITIONAL_DATA_DIR} does not exist.")
        return
        
    # Recursive scan
    files = glob.glob(f"{ADDITIONAL_DATA_DIR}/**/*", recursive=True)
    files = [f for f in files if os.path.isfile(f)]
    
    cursor = local_conn.cursor()
    cursor.execute("SELECT DISTINCT source_path FROM chunks WHERE source_type = 'local_file'")
    processed = {row[0] for row in cursor.fetchall()}
    cursor.close()
    
    for i, filepath in enumerate(files):
        if filepath in processed:
            continue
            
        filename = os.path.basename(filepath)
        # Skip hidden files
        if filename.startswith('.'):
            continue
            
        print(f"[{i+1}/{len(files)}] {filename}...")
        
        # Determine type
        mime, _ = mimetypes.guess_type(filepath)
        content = ""
        
        if filepath.lower().endswith('.pdf'):
            content = extract_text_from_pdf(filepath)
        elif filepath.lower().endswith('.docx'):
            if Document:
                try:
                    doc = Document(filepath)
                    content = "\n".join([p.text for p in doc.paragraphs])
                except Exception as e:
                    print(f"    ❌ DOCX error: {e}")
            else:
                print("    ⚠️ python-docx not installed, skipping .docx")
        elif mime and 'text' in mime:
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
            except Exception as e:
                print(f"    ❌ Read error: {e}")
        else:
            print(f"    ⚠️ Unsupported file type: {filepath}")
            continue
            
        if content:
            success = process_content_item(
                local_conn,
                f"file://{filepath}", # Fake URL
                content,
                'local_file',
                {'source_path': filepath}
            )
            if success:
                print("    ✅ Saved local file")
        
        # Free memory
        del content
        gc.collect()

def process_camnang_pdfs_direct(local_conn):
    """
    Process PDFs directly from PDFS_DIR.
    This handles PDFs that might not be linked to articles or if we want to ensure full coverage.
    """
    print(f"\n📂 Scanning Camnang PDF Directory: {PDFS_DIR}...")
    
    if not os.path.exists(PDFS_DIR):
        print(f"Warning: {PDFS_DIR} does not exist.")
        return

    # Recursive scan
    files = glob.glob(f"{PDFS_DIR}/**/*.pdf", recursive=True)
    
    cursor = local_conn.cursor()
    # Check both 'camnang_pdf' and 'article_with_pdf' to avoid duplicates?
    # But 'article_with_pdf' uses article_url as source_path usually (in my implementation above: {'source_path': url})
    # Wait, in process_camnang_articles, I passed {'source_path': url} metadata.
    # The actual chunks table schema has source_path column.
    
    cursor.execute("SELECT DISTINCT source_path FROM chunks")
    processed_paths = {row[0] for row in cursor.fetchall()}
    cursor.close()
    
    print(f"Found {len(files)} PDFs in directory.")
    
    processed_count = 0
    new_count = 0
    
    for i, filepath in enumerate(files):
        # Check if filepath is already in processed_paths
        if filepath in processed_paths:
            processed_count += 1
            continue
            
        # Also, we might want to skip if it looks like it was part of an article
        # But since I used 'url' as source_path for articles, checking filepath might not catch it.
        # However, for RAG, having the standalone PDF is fine even if duplication exists (one is article context, one is file context).
        # We will proceed with generating 'camnang_pdf' entries.
        
        filename = os.path.basename(filepath)
        print(f"[{i+1}/{len(files)}] {filename}...")
        
        content = extract_text_from_pdf(filepath)
        
        if content:
            success = process_content_item(
                local_conn,
                f"file://{filepath}", # Fake URL
                content,
                'camnang_pdf_file',
                {'source_path': filepath}
            )
            if success:
                print("    ✅ Saved PDF file")
                new_count += 1
        
        # Free memory
        del content
        gc.collect()
        
    print(f"Summary: {new_count} new PDFs processed, {processed_count} skipped.")

def main():
    print(f"Using Embedding Model: {EMBEDDING_MODEL_NAME}")
    
    supabase = get_supabase()
    local_conn = get_local_db()
    
    # 0. Process Camnang PDFs DIRECTLY (Requested Priority)
    try:
        process_camnang_pdfs_direct(local_conn)
    except Exception as e:
        print(f"Error processing camnang PDFs direct: {e}")

    # 1. Process Articles (Combined)
    try:
        process_camnang_articles(supabase, local_conn)
    except Exception as e:
        print(f"Error processing articles: {e}")
        
    # 2. Process Additional Data
    try:
        process_additional_data(local_conn)
    except Exception as e:
        print(f"Error processing additional data: {e}")
        
    local_conn.close()
    print("\nDone!")

if __name__ == "__main__":
    main()
