"""
Process Supabase articles for RAG.
- Fetch articles from Supabase (excluding camnang which has PDFs)
- Clean HTML content for RAG
- Standardize dates to ISO 8601
- Chunk text and generate embeddings
- Store chunks in local pgvector

Usage:
    python process_supabase_articles.py              # Process all
    python process_supabase_articles.py --limit 10   # Process 10 articles
    python process_supabase_articles.py --dry-run    # Preview without saving
"""

import sys
import argparse
from datetime import datetime
from typing import List, Dict, Optional

# Add processing directory to path
sys.path.insert(0, '/Volumes/Personal/Coding/3/processing')

import psycopg2
from psycopg2.extras import execute_values
from supabase import create_client, Client

from config import (
    SUPABASE_URL, SUPABASE_KEY,
    LOCAL_DB_URL,
    CHUNK_SIZE, CHUNK_OVERLAP
)
from utils import (
    clean_for_rag, parse_date_to_iso, count_words,
    chunk_by_sentences, generate_embeddings_batch
)


# Sources to process (Phase 1 - article-only, no PDFs)
PHASE1_SOURCES = ['leanh', 'vinatrain', 'interlink', 'mison', 'hcar']


def get_supabase_client() -> Client:
    """Create Supabase client."""
    return create_client(SUPABASE_URL, SUPABASE_KEY)


def get_local_db_connection():
    """Create local PostgreSQL connection."""
    return psycopg2.connect(LOCAL_DB_URL)


def fetch_unprocessed_articles(supabase: Client, sources: List[str], limit: Optional[int] = None) -> List[Dict]:
    """
    Fetch articles that haven't been processed yet.
    Uses processed_at column to track status.
    """
    query = supabase.table('articles').select('url, title, date, date_source, content, uploaded_at')
    
    # Filter by sources
    query = query.in_('source', sources)
    
    # Filter unprocessed only (important for >1000 items)
    query = query.is_('processed_at', 'null')
    
    # Order by uploaded_at for consistent processing
    query = query.order('uploaded_at', desc=False)
    
    if limit:
        query = query.limit(limit)
    
    result = query.execute()
    return result.data


def get_processed_urls(conn) -> set:
    """Get URLs already processed in local pgvector."""
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT article_url FROM chunks WHERE source_type = 'article'")
    urls = {row[0] for row in cursor.fetchall()}
    cursor.close()
    return urls


def update_supabase_article(supabase: Client, url: str, content_clean: str, 
                            date_iso: Optional[str], word_count: int):
    """Update article in Supabase with cleaned content and parsed date."""
    try:
        data = {
            'content_clean': content_clean,
            'word_count': word_count,
            'processed_at': datetime.now().isoformat(),
        }
        if date_iso:
            data['date_iso'] = date_iso
        
        supabase.table('articles').update(data).eq('url', url).execute()
        return True
    except Exception as e:
        print(f"    ⚠️ Supabase update error: {e}")
        return False


def save_chunks_to_local(conn, article_url: str, chunks: List[str], embeddings: List[List[float]]):
    """Save chunks and embeddings to local pgvector."""
    try:
        cursor = conn.cursor()
        
        data = [
            (article_url, 'article', article_url, i, chunk, embedding)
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
        print(f"    ❌ pgvector error: {e}")
        conn.rollback()
        return False


def process_article(article: Dict, supabase: Client, local_conn, dry_run: bool = False) -> bool:
    """
    Process a single article through the full pipeline.
    Returns True if successful.
    """
    url = article.get('url', '')
    title = article.get('title', 'Untitled')[:60]
    content = article.get('content', '')
    date_str = article.get('date', '')
    date_source = article.get('date_source', '')
    
    # Step 1: Clean content for RAG
    content_clean = clean_for_rag(content)
    
    if not content_clean or len(content_clean) < 50:
        print(f"    ⚠️ Content too short after cleaning ({len(content_clean)} chars)")
        return False
    
    word_count = count_words(content_clean)
    
    # Step 2: Parse date to ISO
    date_iso = parse_date_to_iso(date_str, date_source)
    
    # Step 3: Chunk text
    chunks = chunk_by_sentences(content_clean, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP)
    
    if not chunks:
        print(f"    ⚠️ No chunks generated")
        return False
    
    print(f"    📝 {len(chunks)} chunks, {word_count} words")
    
    if dry_run:
        print(f"    🔍 [DRY RUN] Would save to DB")
        return True
    
    # Step 4: Generate embeddings
    try:
        embeddings = generate_embeddings_batch(chunks)
    except Exception as e:
        print(f"    ❌ Embedding error: {e}")
        return False
    
    # Step 5: Save to local pgvector
    if not save_chunks_to_local(local_conn, url, chunks, embeddings):
        return False
    
    # Step 6: Update Supabase with cleaned content
    update_supabase_article(supabase, url, content_clean, date_iso, word_count)
    
    print(f"    ✅ Saved")
    return True


def main():
    parser = argparse.ArgumentParser(description='Process Supabase articles for RAG')
    parser.add_argument('--limit', type=int, help='Limit number of articles to process')
    parser.add_argument('--dry-run', action='store_true', help='Preview without saving')
    parser.add_argument('--source', type=str, help='Process only specific source')
    args = parser.parse_args()
    
    print("=" * 60)
    print("Phase 1: Supabase Article Processing for RAG")
    print("=" * 60)
    
    # Determine sources to process
    sources = [args.source] if args.source else PHASE1_SOURCES
    print(f"\n📋 Sources: {', '.join(sources)}")
    
    # Initialize connections
    print("\n🔌 Connecting to databases...")
    supabase = get_supabase_client()
    local_conn = get_local_db_connection()
    print("   ✅ Connected")
    
    # Get already processed URLs
    print("\n🔍 Checking existing embeddings...")
    processed_urls = get_processed_urls(local_conn)
    print(f"   Found {len(processed_urls)} already processed")
    
    # Fetch articles
    print(f"\n📂 Fetching articles from Supabase...")
    all_articles = fetch_unprocessed_articles(supabase, sources, limit=None)
    print(f"   Found {len(all_articles)} total articles")
    
    # Filter to unprocessed
    articles = [a for a in all_articles if a.get('url') not in processed_urls]
    print(f"   {len(articles)} articles to process")
    
    if args.limit:
        articles = articles[:args.limit]
        print(f"   Limited to {len(articles)} articles")
    
    if not articles:
        print("\n✅ All articles already processed!")
        local_conn.close()
        return
    
    # Process articles
    print("\n🚀 Processing articles...\n")
    
    success_count = 0
    error_count = 0
    
    for i, article in enumerate(articles):
        title = article.get('title', 'Untitled')[:50]
        print(f"[{i+1}/{len(articles)}] {title}...")
        
        try:
            if process_article(article, supabase, local_conn, args.dry_run):
                success_count += 1
            else:
                error_count += 1
        except KeyboardInterrupt:
            print("\n\n⏹️ Interrupted by user")
            break
        except Exception as e:
            print(f"    ❌ Unexpected error: {e}")
            error_count += 1
    
    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"✅ Success: {success_count}")
    print(f"❌ Errors:  {error_count}")
    print(f"📊 Total:   {success_count + error_count} / {len(articles)}")
    
    if args.dry_run:
        print("\n🔍 This was a DRY RUN - no data was saved")
    
    # Close connection
    local_conn.close()


if __name__ == "__main__":
    main()
