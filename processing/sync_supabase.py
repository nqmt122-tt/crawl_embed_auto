"""
Sync all articles/PDF metadata from articles.json to Supabase.
Does NOT generate embeddings yet (step 1 of 2).
"""

import json
import sys
from datetime import datetime
from typing import Optional

# Add parent directory to path
sys.path.insert(0, '/Volumes/Personal/Coding/3/processing')

from config import (
    SUPABASE_URL, SUPABASE_KEY,
    ARTICLES_JSON
)
from supabase import create_client, Client

# Use existing table name from crawlers
TABLE_NAME = 'articles'
SOURCE_NAME = 'camnang'


def get_supabase_client() -> Client:
    """Create Supabase client."""
    return create_client(SUPABASE_URL, SUPABASE_KEY)


def load_articles(filepath: str) -> list:
    """Load articles from JSON file."""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_article_to_supabase(supabase: Client, article: dict) -> bool:
    """
    Save article metadata to Supabase.
    """
    try:
        # Prepare data matching the schema
        # Note: 'pdf_files' is a list in JSON, but we might want to store it as text or JSONB if schema supports
        # For now, let's just ensure core fields are there. 
        # The existing schema has: url, title, excerpt, content, thumbnail, source, date
        
        # If schema doesn't have pdf_files column, we might lose it unless we put it in content or a new column
        # Assuming we just want to sync the ARTICLE record finding mechanism
        
        data = {
            'url': article.get('url', ''),
            'title': article.get('title', ''),
            'excerpt': article.get('excerpt', ''),
            'content': article.get('content', ''), # HTML content
            'date': article.get('date_text'), # or 'created_at' if date_text is missing
            'thumbnail': '', # JSON doesn't seem to have thumbnail, maybe extracted from content?
            'source': SOURCE_NAME,
            'uploaded_at': datetime.now().isoformat(),
            
            # Extra fields if table supports them, otherwise ignored or error?
            # 'pdf_files': article.get('pdf_files', []),
        }
        
        # upsert: insert or update if url matches
        supabase.table(TABLE_NAME).upsert(data, on_conflict='url').execute()
        return True
        
    except Exception as e:
        print(f"  ❌ Error saving {article.get('url', 'unknown')}: {e}")
        return False


def main():
    print("=" * 60)
    print("Sync Articles to Supabase")
    print("=" * 60)
    
    # Load articles
    print(f"\n📂 Loading articles from {ARTICLES_JSON}...")
    articles = load_articles(ARTICLES_JSON)
    print(f"   Found {len(articles)} articles")
    
    # Initialize connections
    print("\n🔌 Connecting to Supabase...")
    supabase = get_supabase_client()
    print("   ✅ Connected")
    
    print("\n🚀 Syncing to Supabase...\n")
    
    success_count = 0
    error_count = 0
    
    # Batch processing could be faster but let's do sequential for safety/error handling first
    for i, article in enumerate(articles):
        # Progress every 100
        if i % 100 == 0:
            print(f"[{i}/{len(articles)}] Processing...")
            
        if save_article_to_supabase(supabase, article):
            success_count += 1
        else:
            error_count += 1
            
    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"✅ Synced: {success_count}")
    print(f"❌ Errors: {error_count}")
    print(f"📊 Total: {len(articles)}")

if __name__ == "__main__":
    main()
