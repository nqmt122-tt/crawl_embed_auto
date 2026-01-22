"""
Process articles from articles.json.
- Clean HTML content
- Save/update articles in existing Supabase table (using URL as key)
- Chunk text and generate embeddings
- Store chunks in local pgvector (linked by URL)

Uses the EXISTING Supabase articles table schema:
  url, title, excerpt, content, created_at, thumbnail, source, uploaded_at
"""

import json
import sys
from datetime import datetime
from typing import Optional

import psycopg2
from psycopg2.extras import execute_values
from supabase import create_client, Client

# Add parent directory to path
sys.path.insert(0, '/Volumes/Personal/Coding/3/processing')

from config import (
    SUPABASE_URL, SUPABASE_KEY,
    LOCAL_DB_URL,
    CHUNK_SIZE, CHUNK_OVERLAP, ARTICLES_JSON
)
from utils import clean_html, chunk_by_sentences, generate_embeddings_batch, count_words

# Use existing table name from crawlers
TABLE_NAME = 'articles'
SOURCE_NAME = 'camnang'


def get_supabase_client() -> Client:
    """Create Supabase client."""
    return create_client(SUPABASE_URL, SUPABASE_KEY)


def get_local_db_connection():
    """Create local PostgreSQL connection."""
    return psycopg2.connect(LOCAL_DB_URL)


def load_articles(filepath: str) -> list:
    """Load articles from JSON file."""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def get_existing_urls(supabase: Client) -> set:
    """Get all URLs already in Supabase for this source."""
    try:
        # Note: Fetching all might be slow if table is huge. 
        # For now with 4000 args it's okay.
        result = supabase.table(TABLE_NAME).select('url').eq('source', SOURCE_NAME).execute()
        return {row['url'] for row in result.data}
    except:
        return set()


def save_article_to_supabase(supabase: Client, article: dict) -> bool:
    """
    Save article to existing Supabase table schema.
    Returns True if successful.
    """
    try:
        data = {
            'url': article.get('url', ''),
            'title': article.get('title', ''),
            'excerpt': article.get('excerpt', ''),
            'content': article.get('content', ''),
            'date': article.get('date'), # Using 'date' column as per schema check
            'thumbnail': article.get('thumbnail', ''),
            'source': SOURCE_NAME,
            'uploaded_at': datetime.now().isoformat(),
        }
        
        # We don't need the ID back, just success
        supabase.table(TABLE_NAME).upsert(data, on_conflict='url').execute()
        return True
        
    except Exception as e:
        print(f"  Error saving to Supabase: {e}")
        return False


def save_chunks_to_local(conn, article_url: str, chunks: list, embeddings: list, source_type: str = 'article'):
    """Save chunks and embeddings to local pgvector."""
    try:
        cursor = conn.cursor()
        
        # Prepare data for batch insert
        data = [
            (article_url, source_type, article_url, i, chunk, embedding)
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings))
        ]
        
        # Batch insert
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
        print(f"  Error saving chunks: {e}")
        conn.rollback()
        return False


def process_single_article(supabase: Client, local_conn, article: dict, index: int, total: int) -> bool:
    """
    Process a single article through the full pipeline.
    """
    url = article.get('url', 'unknown')
    title = article.get('title', 'Untitled')[:50]
    
    print(f"[{index+1}/{total}] {title}...")
    
    # 1. Save to Supabase (existing schema)
    if not save_article_to_supabase(supabase, article):
        print(f"  ❌ Failed to save to Supabase")
        return False
    
    # 2. Clean HTML content for embedding
    raw_content = article.get('content', '')
    if not raw_content:
        print(f"  ⚠️ No content, skipping embeddings")
        return True
    
    cleaned_text = clean_html(raw_content)
    if not cleaned_text or len(cleaned_text) < 50:
        print(f"  ⚠️ Content too short after cleaning")
        return True
    
    # 3. Chunk text
    chunks = chunk_by_sentences(cleaned_text, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP)
    if not chunks:
        print(f"  ⚠️ No chunks generated")
        return True
    
    print(f"  📝 {len(chunks)} chunks")
    
    # 4. Generate embeddings
    try:
        embeddings = generate_embeddings_batch(chunks)
        print(f"  🧠 Embeddings generated")
    except Exception as e:
        print(f"  ❌ Embedding error: {e}")
        return False
    
    # 5. Save to local pgvector
    if save_chunks_to_local(local_conn, url, chunks, embeddings):
        print(f"  ✅ Saved {len(chunks)} chunks to local DB")
        return True
    else:
        return False


def main():
    """Main processing function."""
    print("=" * 60)
    print("Article Processing Pipeline (Gemini Embeddings)")
    print("=" * 60)
    
    # Load articles
    print(f"\n📂 Loading articles from {ARTICLES_JSON}...")
    articles = load_articles(ARTICLES_JSON)
    print(f"   Found {len(articles)} articles")
    
    # Initialize connections
    print("\n🔌 Connecting to databases...")
    supabase = get_supabase_client()
    local_conn = get_local_db_connection()
    print("   ✅ Connected")
    
    # Check for existing articles in LOCAL DB (to allow resuming embedding)
    print("\n🔍 Checking existing embeddings in Local DB...")
    cursor = local_conn.cursor()
    cursor.execute("SELECT DISTINCT article_url FROM chunks WHERE source_type = 'article'")
    existing_urls = {row[0] for row in cursor.fetchall()}
    cursor.close()
    
    print(f"   Found {len(existing_urls)} articles already embedded")
    
    # Filter to new articles
    new_articles = [a for a in articles if a.get('url') not in existing_urls]
    print(f"   {len(new_articles)} articles to process/embed")
    
    if not new_articles:
        print("\n✅ All articles already processed!")
        return
    
    # Process articles
    print("\n🚀 Processing articles...\n")
    
    success_count = 0
    error_count = 0
    
    for i, article in enumerate(new_articles):
        try:
            if process_single_article(supabase, local_conn, article, i, len(new_articles)):
                success_count += 1
            else:
                error_count += 1
        except KeyboardInterrupt:
            print("\n\n⏹️ Interrupted by user")
            break
        except Exception as e:
            print(f"  ❌ Unexpected error: {e}")
            error_count += 1
    
    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"✅ Success: {success_count}")
    print(f"❌ Errors:  {error_count}")
    print(f"📊 Total processed: {success_count + error_count} / {len(new_articles)}")
    
    # Close connection
    local_conn.close()


if __name__ == "__main__":
    main()
